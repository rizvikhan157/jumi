"""Jumi Network permission book (beast slice 48) - local policy only.

This is the permission ledger a future Jumi-to-Jumi transport must consult
before any shared project, file or calendar access. It is deliberately NOT
a network implementation: no sockets, no pairing transport, no sync, no
disk surface. Everything lives in RAM in this process, keyed by plain
Jumi identifiers the host supplies.

Rules enforced here (the v1 lock, Layer 5):

  * Default = No Access. `can_access` is False until an explicit grant
    exists; an approved shared project alone grants nothing.
  * Grants are explicit and narrow: one grantor, one grantee Jumi, one
    resource (project / file / calendar), named actions (read/write),
    optional expiry.
  * Every permission is revocable by its grantor, and revoking a shared
    project also revokes the owner's project grants for it.
  * Every decision is auditable: grant, revoke, access allowed/denied and
    project lifecycle events append a content-free audit record (ids and
    resource names only, never file contents or memory text).

The model cannot reach this ledger. Like the tool approval ledger in
`security.py`, it is trusted runtime code; a future transport may only
*ask* it, never write policy through a model proposal.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any, Callable


class ResourceKind(str, Enum):
    PROJECT = "project"
    FILE = "file"
    CALENDAR = "calendar"


_ALLOWED_ACTIONS = ("read", "write")
_PROJECT_PENDING = "pending"
_PROJECT_ACTIVE = "active"
_PROJECT_DECLINED = "declined"
_PROJECT_REVOKED = "revoked"


def _clean_id(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()


def _coerce_kind(value: Any) -> ResourceKind | None:
    if isinstance(value, ResourceKind):
        return value
    if isinstance(value, str):
        try:
            return ResourceKind(value.strip().lower())
        except ValueError:
            return None
    return None


def _clean_actions(value: Any) -> tuple[str, ...] | None:
    if isinstance(value, str):
        items: tuple[Any, ...] = (value,)
    elif isinstance(value, (list, tuple, set, frozenset)):
        items = tuple(value)
    else:
        return None
    cleaned: list[str] = []
    for item in items:
        if not isinstance(item, str):
            return None
        action = item.strip().lower()
        if action not in _ALLOWED_ACTIONS:
            return None
        if action not in cleaned:
            cleaned.append(action)
    if not cleaned:
        return None
    return tuple(a for a in _ALLOWED_ACTIONS if a in cleaned)


def _finite_positive(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


@dataclass(frozen=True)
class NetworkGrant:
    grant_id: str
    grantor: str
    grantee: str
    kind: ResourceKind
    resource_id: str
    actions: tuple[str, ...]
    created_at: float
    expires_at: float | None = None
    revoked: bool = False

    def is_active(self, now: float) -> bool:
        if self.revoked:
            return False
        return self.expires_at is None or now < self.expires_at

    def as_dict(self) -> dict[str, Any]:
        return {
            "grant_id": self.grant_id,
            "grantor": self.grantor,
            "grantee": self.grantee,
            "kind": self.kind.value,
            "resource_id": self.resource_id,
            "actions": list(self.actions),
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "revoked": self.revoked,
        }


@dataclass(frozen=True)
class NetworkAuditEvent:
    """One content-free audit record. Ids only - never payload text."""

    seq: int
    kind: str
    actor: str = ""
    grantee: str = ""
    resource_kind: str = ""
    resource_id: str = ""
    grant_id: str = ""
    project_id: str = ""
    at: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "kind": self.kind,
            "actor": self.actor,
            "grantee": self.grantee,
            "resource_kind": self.resource_kind,
            "resource_id": self.resource_id,
            "grant_id": self.grant_id,
            "project_id": self.project_id,
            "at": self.at,
        }


@dataclass(frozen=True)
class SharedProject:
    project_id: str
    owner_jumi: str
    peer_jumi: str
    status: str = _PROJECT_PENDING
    created_at: float = 0.0
    # Group projects (slice 139 completion): extra registered participants
    # beyond the single pairwise peer. Registration alone grants nothing;
    # can_collaborate still requires an explicit active PROJECT grant.
    participants: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "owner_jumi": self.owner_jumi,
            "peer_jumi": self.peer_jumi,
            "status": self.status,
            "created_at": self.created_at,
            "participants": list(self.participants),
        }


class NetworkPermissionLedger:
    """RAM-only permission book for Jumi-to-Jumi resource access.

    Default deny is structural: with no matching active grant every check
    fails, including for a participant in an approved shared project.
    """

    def __init__(
        self,
        clock: Callable[[], float] | None = None,
        audit_cap: int = 1000,
    ) -> None:
        self._clock = clock or time.monotonic
        self._audit_cap = max(1, int(audit_cap))
        self._grants: dict[str, NetworkGrant] = {}
        self._projects: dict[str, SharedProject] = {}
        self._audit: list[NetworkAuditEvent] = []
        self._grant_seq = 0
        self._audit_seq = 0

    def _stamp(self, now: float | None) -> float:
        return float(self._clock()) if now is None else float(now)

    def _record(
        self,
        kind: str,
        *,
        actor: str = "",
        grantee: str = "",
        resource_kind: str = "",
        resource_id: str = "",
        grant_id: str = "",
        project_id: str = "",
        at: float,
    ) -> None:
        self._audit_seq += 1
        self._audit.append(
            NetworkAuditEvent(
                seq=self._audit_seq,
                kind=kind,
                actor=actor,
                grantee=grantee,
                resource_kind=resource_kind,
                resource_id=resource_id,
                grant_id=grant_id,
                project_id=project_id,
                at=at,
            )
        )
        while len(self._audit) > self._audit_cap:
            del self._audit[0]

    def grant(
        self,
        grantor: Any,
        grantee: Any,
        kind: Any,
        resource_id: Any,
        actions: Any = ("read",),
        *,
        ttl_seconds: Any = None,
        now: float | None = None,
    ) -> str:
        """Create one explicit grant. Returns its id, or "" if invalid.

        Fail-closed like the memory stores: a self-grant, an unknown
        resource kind, an unknown action or a non-positive TTL creates
        nothing.
        """
        from_owner = _clean_id(grantor)
        to_jumi = _clean_id(grantee)
        resource = _clean_id(resource_id)
        parsed_kind = _coerce_kind(kind)
        parsed_actions = _clean_actions(actions)
        if not from_owner or not to_jumi or from_owner == to_jumi:
            return ""
        if parsed_kind is None or not resource or parsed_actions is None:
            return ""
        ttl: float | None = None
        if ttl_seconds is not None:
            ttl = _finite_positive(ttl_seconds)
            if ttl is None:
                return ""
        stamp = self._stamp(now)
        self._grant_seq += 1
        grant_id = f"grant-{self._grant_seq}"
        self._grants[grant_id] = NetworkGrant(
            grant_id=grant_id,
            grantor=from_owner,
            grantee=to_jumi,
            kind=parsed_kind,
            resource_id=resource,
            actions=parsed_actions,
            created_at=stamp,
            expires_at=(stamp + ttl) if ttl is not None else None,
        )
        self._record(
            "grant",
            actor=from_owner,
            grantee=to_jumi,
            resource_kind=parsed_kind.value,
            resource_id=resource,
            grant_id=grant_id,
            at=stamp,
        )
        return grant_id

    def import_grant(
        self,
        grantor: Any,
        grantee: Any,
        kind: Any,
        resource_id: Any,
        actions: Any = ("read",),
        *,
        ttl_seconds: Any = None,
        now: float | None = None,
    ) -> str:
        """Slice 58: import one mirrored PROJECT grant from a peer.

        The receiving side of a signed `grant` envelope. Fails closed
        (returns "") unless the kind is PROJECT, grantor/grantee are
        distinct non-empty ids, the actions are valid and any TTL is
        positive - the caller (the flow) additionally checks both
        ids are the flow's participants and that the pairing binding
        verified. The mirror row gets a LOCAL grant id; the flow
        records the remote->local mapping so a later `revoke_grant`
        envelope revokes exactly this row. Audited content-free as
        `grant_imported`. No other ledger semantics change: the
        mirror is an ordinary grant from here on (revocable by its
        grantor, checked by `can_collaborate` like any other).
        """
        from_owner = _clean_id(grantor)
        to_jumi = _clean_id(grantee)
        resource = _clean_id(resource_id)
        parsed_kind = _coerce_kind(kind)
        parsed_actions = _clean_actions(actions)
        if not from_owner or not to_jumi or from_owner == to_jumi:
            return ""
        if parsed_kind is not ResourceKind.PROJECT or not resource or parsed_actions is None:
            return ""
        ttl: float | None = None
        if ttl_seconds is not None:
            ttl = _finite_positive(ttl_seconds)
            if ttl is None:
                return ""
        stamp = self._stamp(now)
        self._grant_seq += 1
        grant_id = f"grant-{self._grant_seq}"
        self._grants[grant_id] = NetworkGrant(
            grant_id=grant_id,
            grantor=from_owner,
            grantee=to_jumi,
            kind=parsed_kind,
            resource_id=resource,
            actions=parsed_actions,
            created_at=stamp,
            expires_at=(stamp + ttl) if ttl is not None else None,
        )
        self._record(
            "grant_imported",
            actor=from_owner,
            grantee=to_jumi,
            resource_kind=parsed_kind.value,
            resource_id=resource,
            grant_id=grant_id,
            project_id=resource,
            at=stamp,
        )
        return grant_id

    def get_grant(self, grant_id: Any) -> NetworkGrant | None:
        """One grant row by local id, or None (slice 58 mirror lookup)."""
        return self._grants.get(_clean_id(grant_id))

    def revoke(self, grant_id: Any, by: Any, *, now: float | None = None) -> bool:
        """Revoke one grant. Only its grantor may revoke it."""
        gid = _clean_id(grant_id)
        actor = _clean_id(by)
        current = self._grants.get(gid)
        if current is None or current.revoked or actor != current.grantor:
            return False
        stamp = self._stamp(now)
        self._grants[gid] = replace(current, revoked=True)
        self._record(
            "revoke",
            actor=actor,
            grantee=current.grantee,
            resource_kind=current.kind.value,
            resource_id=current.resource_id,
            grant_id=gid,
            at=stamp,
        )
        return True

    def can_access(
        self,
        grantee: Any,
        kind: Any,
        resource_id: Any,
        action: Any = "read",
        *,
        now: float | None = None,
    ) -> bool:
        """Default-deny access check. Every check is audited."""
        who = _clean_id(grantee)
        resource = _clean_id(resource_id)
        parsed_kind = _coerce_kind(kind)
        wanted = action.strip().lower() if isinstance(action, str) else ""
        stamp = self._stamp(now)
        allowed = False
        if who and resource and parsed_kind is not None and wanted in _ALLOWED_ACTIONS:
            allowed = any(
                g.is_active(stamp)
                and g.grantee == who
                and g.kind is parsed_kind
                and g.resource_id == resource
                and wanted in g.actions
                for g in self._grants.values()
            )
        self._record(
            "access_allowed" if allowed else "access_denied",
            actor=who,
            grantee=who,
            resource_kind=parsed_kind.value if parsed_kind is not None else "",
            resource_id=resource,
            at=stamp,
        )
        return allowed

    def grants_for(
        self,
        *,
        grantor: Any = None,
        grantee: Any = None,
        kind: Any = None,
        resource_id: Any = None,
        active_only: bool = True,
        now: float | None = None,
    ) -> list[NetworkGrant]:
        wanted_grantor = _clean_id(grantor) if grantor is not None else None
        wanted_grantee = _clean_id(grantee) if grantee is not None else None
        wanted_resource = _clean_id(resource_id) if resource_id is not None else None
        parsed_kind = _coerce_kind(kind) if kind is not None else None
        if grantor is not None and not wanted_grantor:
            return []
        if grantee is not None and not wanted_grantee:
            return []
        if resource_id is not None and not wanted_resource:
            return []
        if kind is not None and parsed_kind is None:
            return []
        stamp = self._stamp(now)
        out: list[NetworkGrant] = []
        for grant in self._grants.values():
            if active_only and not grant.is_active(stamp):
                continue
            if wanted_grantor is not None and grant.grantor != wanted_grantor:
                continue
            if wanted_grantee is not None and grant.grantee != wanted_grantee:
                continue
            if parsed_kind is not None and grant.kind is not parsed_kind:
                continue
            if wanted_resource is not None and grant.resource_id != wanted_resource:
                continue
            out.append(grant)
        return out

    # -- shared projects -------------------------------------------------
    # Lifecycle only. Becoming "active" records the peer's approval; it
    # creates no data access by itself. Collaboration still needs an
    # explicit project grant checked by `can_collaborate`.

    def create_project(
        self,
        project_id: Any,
        owner_jumi: Any,
        peer_jumi: Any,
        *,
        now: float | None = None,
    ) -> SharedProject | None:
        pid = _clean_id(project_id)
        owner = _clean_id(owner_jumi)
        peer = _clean_id(peer_jumi)
        if not pid or not owner or not peer or owner == peer:
            return None
        if pid in self._projects:
            return None
        stamp = self._stamp(now)
        project = SharedProject(
            project_id=pid,
            owner_jumi=owner,
            peer_jumi=peer,
            status=_PROJECT_PENDING,
            created_at=stamp,
        )
        self._projects[pid] = project
        self._record(
            "project_invite",
            actor=owner,
            grantee=peer,
            resource_kind=ResourceKind.PROJECT.value,
            resource_id=pid,
            project_id=pid,
            at=stamp,
        )
        return project

    def project(self, project_id: Any) -> SharedProject | None:
        return self._projects.get(_clean_id(project_id))

    def register_group_participants(
        self, project_id: Any, owner_jumi: Any, members: Any,
        *, now: float | None = None,
    ) -> bool:
        """Register pinned group members as participants of an active project.

        Creates the project active (peer_jumi empty: no single pairwise
        peer) or merges members into an existing pending/active project
        owned by the same owner. Registration alone grants nothing:
        can_collaborate still requires an explicit active grant. A
        revoked/declined project or a different owner fails closed.
        """
        pid = _clean_id(project_id)
        owner = _clean_id(owner_jumi)
        if not pid or not owner or not isinstance(members, (list, tuple)):
            return False
        cleaned: list[str] = []
        for raw in members:
            member = _clean_id(raw)
            if not member or member == owner:
                return False
            if member not in cleaned:
                cleaned.append(member)
        if not cleaned:
            return False
        stamp = self._stamp(now)
        current = self._projects.get(pid)
        if current is None:
            self._projects[pid] = SharedProject(
                project_id=pid, owner_jumi=owner, peer_jumi="",
                status=_PROJECT_ACTIVE, created_at=stamp,
                participants=tuple(cleaned),
            )
            self._record(
                "group_project_registered", actor=owner,
                grantee=cleaned[0],
                resource_kind=ResourceKind.PROJECT.value,
                resource_id=pid, project_id=pid, at=stamp,
            )
            return True
        if current.owner_jumi != owner:
            return False
        if current.status not in (_PROJECT_PENDING, _PROJECT_ACTIVE):
            return False
        merged = tuple(dict.fromkeys((*current.participants, *cleaned)))
        self._projects[pid] = replace(
            current, status=_PROJECT_ACTIVE, participants=merged,
        )
        self._record(
            "group_project_registered", actor=owner,
            grantee=cleaned[0],
            resource_kind=ResourceKind.PROJECT.value,
            resource_id=pid, project_id=pid, at=stamp,
        )
        return True

    def unregister_group_participant(
        self, project_id: Any, owner_jumi: Any, member_jumi: Any,
        *, now: float | None = None,
    ) -> bool:
        """Owner-only removal of one registered group participant."""
        pid = _clean_id(project_id)
        owner = _clean_id(owner_jumi)
        member = _clean_id(member_jumi)
        current = self._projects.get(pid)
        if (
            current is None or not member
            or current.owner_jumi != owner
            or member not in current.participants
        ):
            return False
        stamp = self._stamp(now)
        self._projects[pid] = replace(
            current,
            participants=tuple(m for m in current.participants if m != member),
        )
        self._record(
            "group_participant_removed", actor=owner, grantee=member,
            resource_kind=ResourceKind.PROJECT.value,
            resource_id=pid, project_id=pid, at=stamp,
        )
        return True

    def approve_project(
        self, project_id: Any, by: Any, *, now: float | None = None
    ) -> SharedProject | None:
        """Peer approval moves pending -> active. Grants nothing."""
        pid = _clean_id(project_id)
        actor = _clean_id(by)
        current = self._projects.get(pid)
        if current is None or current.status != _PROJECT_PENDING:
            return None
        if actor != current.peer_jumi:
            return None
        stamp = self._stamp(now)
        updated = replace(current, status=_PROJECT_ACTIVE)
        self._projects[pid] = updated
        self._record(
            "project_approve",
            actor=actor,
            grantee=current.owner_jumi,
            resource_kind=ResourceKind.PROJECT.value,
            resource_id=pid,
            project_id=pid,
            at=stamp,
        )
        return updated

    def decline_project(
        self, project_id: Any, by: Any, *, now: float | None = None
    ) -> SharedProject | None:
        pid = _clean_id(project_id)
        actor = _clean_id(by)
        current = self._projects.get(pid)
        if current is None or current.status != _PROJECT_PENDING:
            return None
        if actor != current.peer_jumi:
            return None
        stamp = self._stamp(now)
        updated = replace(current, status=_PROJECT_DECLINED)
        self._projects[pid] = updated
        self._record(
            "project_decline",
            actor=actor,
            grantee=current.owner_jumi,
            resource_kind=ResourceKind.PROJECT.value,
            resource_id=pid,
            project_id=pid,
            at=stamp,
        )
        return updated

    def revoke_project(
        self, project_id: Any, by: Any, *, now: float | None = None
    ) -> SharedProject | None:
        """Owner closes the project and revokes its project grants.

        Grants the owner made to the peer for this project resource are
        revoked (each audited). Grants made by the peer are left to the
        peer's own revoke - this ledger only ever revokes the caller's.
        """
        pid = _clean_id(project_id)
        actor = _clean_id(by)
        current = self._projects.get(pid)
        if current is None or actor != current.owner_jumi:
            return None
        if current.status == _PROJECT_REVOKED:
            return current
        if current.status not in (_PROJECT_PENDING, _PROJECT_ACTIVE):
            return None
        stamp = self._stamp(now)
        for grant in list(self._grants.values()):
            if (
                not grant.revoked
                and grant.grantor == actor
                and grant.kind is ResourceKind.PROJECT
                and grant.resource_id == pid
            ):
                self._grants[grant.grant_id] = replace(grant, revoked=True)
                self._record(
                    "revoke",
                    actor=actor,
                    grantee=grant.grantee,
                    resource_kind=grant.kind.value,
                    resource_id=grant.resource_id,
                    grant_id=grant.grant_id,
                    project_id=pid,
                    at=stamp,
                )
        updated = replace(current, status=_PROJECT_REVOKED)
        self._projects[pid] = updated
        self._record(
            "project_revoke",
            actor=actor,
            grantee=current.peer_jumi,
            resource_kind=ResourceKind.PROJECT.value,
            resource_id=pid,
            project_id=pid,
            at=stamp,
        )
        return updated

    def can_collaborate(
        self,
        project_id: Any,
        jumi_id: Any,
        action: Any = "read",
        *,
        now: float | None = None,
    ) -> bool:
        """True only for an active project participant holding a grant.

        Both halves are required: the project must be active with this
        Jumi as owner or peer, AND an explicit project grant must allow
        the action. Approval alone never suffices.
        """
        pid = _clean_id(project_id)
        who = _clean_id(jumi_id)
        stamp = self._stamp(now)
        current = self._projects.get(pid)
        participant = (
            current is not None
            and current.status == _PROJECT_ACTIVE
            and who
            and who in (current.owner_jumi, current.peer_jumi)
            or (
                current is not None
                and current.status == _PROJECT_ACTIVE
                and who in current.participants
            )
        )
        if not participant:
            self._record(
                "access_denied",
                actor=who,
                grantee=who,
                resource_kind=ResourceKind.PROJECT.value,
                resource_id=pid,
                project_id=pid,
                at=stamp,
            )
            return False
        return self.can_access(who, ResourceKind.PROJECT, pid, action, now=stamp)

    def audit_events(self) -> list[NetworkAuditEvent]:
        return list(self._audit)

    # -- slice 52: host-supplied sharing snapshots -------------------------
    # The ledger itself is still RAM (`has_network_surface` below stays
    # False, and no transport arrives with persistence). A host snapshot
    # through `shared_books.py` preserves grants, projects, audit and
    # sequence counters verbatim; malformed state fails closed.

    def export_state(self) -> dict[str, Any]:
        return {
            "audit_cap": self._audit_cap,
            "grant_seq": self._grant_seq,
            "audit_seq": self._audit_seq,
            "grants": [g.as_dict() for g in self._grants.values()],
            "projects": [pr.as_dict() for pr in self._projects.values()],
            "audit": [a.as_dict() for a in self._audit],
        }

    @classmethod
    def import_state(
        cls, state: Any, clock: Callable[[], float] | None = None
    ) -> "NetworkPermissionLedger":
        if not isinstance(state, dict):
            raise ValueError("bad_ledger_state")
        try:
            audit_cap = int(state["audit_cap"])
            grant_seq = int(state["grant_seq"])
            audit_seq = int(state["audit_seq"])
            raw_grants = state["grants"]
            raw_projects = state["projects"]
            raw_audit = state["audit"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("bad_ledger_state") from exc
        if audit_cap < 1 or grant_seq < 0 or audit_seq < 0:
            raise ValueError("bad_ledger_state")
        if not all(isinstance(x, list) for x in (raw_grants, raw_projects, raw_audit)):
            raise ValueError("bad_ledger_state")
        grants: dict[str, NetworkGrant] = {}
        for raw in raw_grants:
            if not isinstance(raw, dict):
                raise ValueError("bad_ledger_state")
            kind = _coerce_kind(raw.get("kind"))
            actions = _clean_actions(raw.get("actions"))
            expires = raw.get("expires_at")
            if kind is None or actions is None:
                raise ValueError("bad_ledger_state")
            if expires is not None:
                expires = float(expires)
                if not math.isfinite(expires):
                    raise ValueError("bad_ledger_state")
            try:
                grant = NetworkGrant(
                    grant_id=str(raw["grant_id"]),
                    grantor=str(raw["grantor"]),
                    grantee=str(raw["grantee"]),
                    kind=kind,
                    resource_id=str(raw["resource_id"]),
                    actions=actions,
                    created_at=float(raw["created_at"]),
                    expires_at=expires,
                    revoked=bool(raw.get("revoked", False)),
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("bad_ledger_state") from exc
            if not grant.grant_id or grant.grant_id in grants:
                raise ValueError("bad_ledger_state")
            grants[grant.grant_id] = grant
        projects: dict[str, SharedProject] = {}
        for raw in raw_projects:
            if not isinstance(raw, dict):
                raise ValueError("bad_ledger_state")
            status = raw.get("status")
            if status not in (
                _PROJECT_PENDING, _PROJECT_ACTIVE,
                _PROJECT_DECLINED, _PROJECT_REVOKED,
            ):
                raise ValueError("bad_ledger_state")
            pid = str(raw.get("project_id", ""))
            if not pid or pid in projects:
                raise ValueError("bad_ledger_state")
            raw_participants = raw.get("participants", [])
            if not isinstance(raw_participants, list):
                raise ValueError("bad_ledger_state")
            cleaned_participants: list[str] = []
            for raw_member in raw_participants:
                member = _clean_id(raw_member)
                if not member:
                    raise ValueError("bad_ledger_state")
                if member not in cleaned_participants:
                    cleaned_participants.append(member)
            try:
                projects[pid] = SharedProject(
                    project_id=pid,
                    owner_jumi=str(raw["owner_jumi"]),
                    peer_jumi=str(raw["peer_jumi"]),
                    status=status,
                    created_at=float(raw.get("created_at", 0.0)),
                    participants=tuple(cleaned_participants),
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("bad_ledger_state") from exc
        audit: list[NetworkAuditEvent] = []
        for raw in raw_audit:
            if not isinstance(raw, dict):
                raise ValueError("bad_ledger_state")
            try:
                audit.append(
                    NetworkAuditEvent(
                        seq=int(raw["seq"]),
                        kind=str(raw.get("kind", "")),
                        actor=str(raw.get("actor", "")),
                        grantee=str(raw.get("grantee", "")),
                        resource_kind=str(raw.get("resource_kind", "")),
                        resource_id=str(raw.get("resource_id", "")),
                        grant_id=str(raw.get("grant_id", "")),
                        project_id=str(raw.get("project_id", "")),
                        at=float(raw.get("at", 0.0)),
                    )
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("bad_ledger_state") from exc
        ledger = cls(clock=clock, audit_cap=audit_cap)
        ledger._grants = grants
        ledger._projects = projects
        ledger._audit = audit
        ledger._grant_seq = grant_seq
        ledger._audit_seq = audit_seq
        return ledger

    def has_network_surface(self) -> bool:
        """Explicit, testable statement: no transport lives here."""
        return False
