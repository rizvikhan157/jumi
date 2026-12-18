"""Slice 62: enforced default-deny Permission Gateway.

One gateway every agent, tool and peer-Jumi action must pass at execution
time (not only in UI). Rizvi's order (15 Dec 2026): make the privacy
promise technically real - no agent, tool or peer Jumi accesses data
without passing this same gateway; revocation blocks immediately; the
audit log holds ids and reason codes only, never private content.

Stdlib-only, in-RAM book like its slice-48/49 neighbours. Persistence is
not invented here: a host may snapshot the gateway beside the shared
books via `shared_books.py`. Slice 63: that snapshot store can encrypt
its payload with AES-256-GCM (`cryptography`) under a host-held key when
the host supplies one; with no key the legacy plain payload remains
readable. The gateway itself never writes disk and never sees the key.

Rules, all fail-closed:
  * default deny: no matching active grant -> denied.
  * microphone and contacts have no grant pathway at all.
  * peer / shared-project subjects can never reach personal memory.
  * peer write/delete/share need a matching grant AND explicit
    confirmation at check time.
  * file/project/calendar checks for peer subjects also consult the
    live slice-48 ledger at execution time, so a ledger revocation is
    immediate - grants are never cached as allows.
  * unknown/malformed scopes deny and never enter the audit log raw:
    malformed values are audited as "" with a reason code only.
  * the local owner (subject == owner_id, kind "local") is the
    principal: allowed as `owner_local`, still audited. Approval alone
    still grants nothing - a peer needs an explicit grant record.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

RESOURCES = ("file", "folder", "memory", "project", "microphone", "contacts", "calendar", "browser")
CAPABILITIES = ("read", "write", "execute", "share", "delete")
SUBJECT_KINDS = ("local", "peer", "project")
DURATIONS = ("once", "session", "timed", "persistent")
MEMORY_SCOPES = ("personal", "project", "shared", "temporary")

_NO_GRANT_PATHWAY = ("microphone", "contacts")
_LEDGER_RESOURCES = {"file": "file", "project": "project", "calendar": "calendar"}
_CONFIRM_CAPABILITIES = ("write", "delete", "share")
_SAFE_ID_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-. :@"
)


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _safe_id(value: Any) -> str:
    """An id safe to write to the audit log, or "" - never raw input."""
    text = _clean(value)
    if not text or len(text) > 128:
        return ""
    if any(ch not in _SAFE_ID_CHARS for ch in text):
        return ""
    return text


def _enum(value: Any, allowed: tuple[str, ...]) -> str:
    text = _clean(value).lower()
    return text if text in allowed else ""


@dataclass
class GatewayGrant:
    grant_id: str
    grantor: str
    subject: str
    subject_kind: str
    resource: str
    resource_id: str = ""
    capabilities: tuple[str, ...] = ("read",)
    duration: str = "persistent"
    memory_scope: str = ""
    project_id: str = ""
    created_at: float = 0.0
    expires_at: float | None = None
    session_seq: int = 0
    consumed: bool = False
    revoked: bool = False

    def status_at(self, stamp: float, session_seq: int) -> str:
        if self.revoked:
            return "revoked"
        if self.duration == "once" and self.consumed:
            return "once_consumed"
        if self.duration == "session" and self.session_seq != session_seq:
            return "session_ended"
        if (
            self.duration == "timed"
            and self.expires_at is not None
            and stamp >= float(self.expires_at)
        ):
            return "expired"
        return "active"

    def is_active(self, stamp: float, session_seq: int) -> bool:
        return self.status_at(stamp, session_seq) == "active"

    def as_dict(self) -> dict[str, Any]:
        return {
            "grant_id": self.grant_id,
            "grantor": self.grantor,
            "subject": self.subject,
            "subject_kind": self.subject_kind,
            "resource": self.resource,
            "resource_id": self.resource_id,
            "capabilities": list(self.capabilities),
            "duration": self.duration,
            "memory_scope": self.memory_scope,
            "project_id": self.project_id,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "session_seq": self.session_seq,
            "consumed": self.consumed,
            "revoked": self.revoked,
        }


@dataclass
class GatewayDecision:
    allowed: bool
    reason_code: str
    grant_id: str = ""


@dataclass
class GatewayAuditEvent:
    seq: int
    kind: str
    allowed: bool
    reason_code: str
    grant_id: str = ""
    subject: str = ""
    subject_kind: str = ""
    resource: str = ""
    capability: str = ""
    resource_id: str = ""
    memory_scope: str = ""
    project_id: str = ""
    at: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "kind": self.kind,
            "allowed": self.allowed,
            "reason_code": self.reason_code,
            "grant_id": self.grant_id,
            "subject": self.subject,
            "subject_kind": self.subject_kind,
            "resource": self.resource,
            "capability": self.capability,
            "resource_id": self.resource_id,
            "memory_scope": self.memory_scope,
            "project_id": self.project_id,
            "at": self.at,
        }


def _matches(grant: GatewayGrant, *, subject: str, subject_kind: str, resource: str,
             capability: str, resource_id: str, memory_scope: str, project_id: str) -> bool:
    if grant.subject != subject or grant.subject_kind != subject_kind:
        return False
    if grant.resource != resource or capability not in grant.capabilities:
        return False
    if grant.resource_id and grant.resource_id != resource_id:
        return False
    if resource == "memory" and grant.memory_scope != memory_scope:
        return False
    if grant.project_id or project_id:
        if grant.project_id != project_id:
            return False
    return True


_REASON_PRECEDENCE = ("revoked", "expired", "once_consumed", "session_ended")


class PermissionGateway:
    """Default-deny gateway. Every decision is audit-logged, content-free."""

    def __init__(
        self,
        owner_id: Any = "local",
        ledger: Any = None,
        clock: Callable[[], float] | None = None,
        audit_cap: int = 1000,
    ) -> None:
        self.owner_id = _clean(owner_id) or "local"
        # Slice 63 Patch D: book-attachment mode. True (supplied /
        # adopted gateways) = enforced in scoped store + flow books.
        # False (bridge auto/restored mirror-mode gateways) = the
        # gateway still judges tools/confirmations and mirrors ledger
        # grants for the permission UI, but does not re-decide the
        # books, whose slice-48 ledger + visibility rules stay the
        # shipped authority there. Set by the host/bridge, never
        # persisted in gateway state.
        self.attach_to_books = True
        self._ledger = ledger
        self._clock = clock or time.monotonic
        self._audit_cap = max(1, int(audit_cap))
        self._grants: dict[str, GatewayGrant] = {}
        self._audit: list[GatewayAuditEvent] = []
        self._grant_seq = 0
        self._audit_seq = 0
        self._session_seq = 1

    # -- plumbing -----------------------------------------------------------

    def _now(self, now: float | None) -> float:
        return float(self._clock()) if now is None else float(now)

    def set_ledger(self, ledger: Any) -> None:
        self._ledger = ledger

    def _record(self, kind: str, allowed: bool, reason: str, *, grant_id: str = "",
                subject: str = "", subject_kind: str = "", resource: str = "",
                capability: str = "", resource_id: str = "", memory_scope: str = "",
                project_id: str = "", at: float = 0.0) -> None:
        self._audit_seq += 1
        self._audit.append(GatewayAuditEvent(
            seq=self._audit_seq, kind=kind, allowed=allowed, reason_code=reason,
            grant_id=_safe_id(grant_id), subject=_safe_id(subject),
            subject_kind=_enum(subject_kind, SUBJECT_KINDS),
            resource=_enum(resource, RESOURCES),
            capability=_enum(capability, CAPABILITIES),
            resource_id=_safe_id(resource_id),
            memory_scope=_enum(memory_scope, MEMORY_SCOPES) if memory_scope else "",
            project_id=_safe_id(project_id), at=at,
        ))
        while len(self._audit) > self._audit_cap:
            del self._audit[0]

    def audit_events(self) -> list[dict[str, Any]]:
        return [e.as_dict() for e in self._audit]

    def get_grant(self, grant_id: Any) -> GatewayGrant | None:
        return self._grants.get(_clean(grant_id))

    def list_grants(self, *, now: float | None = None) -> list[dict[str, Any]]:
        """Content-free grant rows for the owner's own permission UI.

        Ids, enums and status only - never memory text, file content or
        audit free text. `resource_id`/`project_id` are the safe ids the
        owner granted, already reduced by `_safe_id` when recorded.
        """
        stamp = self._now(now)
        rows: list[dict[str, Any]] = []
        for grant in self._grants.values():
            rows.append({
                "grant_id": grant.grant_id,
                "subject": _safe_id(grant.subject),
                "subject_kind": grant.subject_kind,
                "resource": grant.resource,
                "resource_id": _safe_id(grant.resource_id),
                "capabilities": list(grant.capabilities),
                "duration": grant.duration,
                "memory_scope": grant.memory_scope,
                "project_id": _safe_id(grant.project_id),
                "status": grant.status_at(stamp, self._session_seq),
                "expires_at": grant.expires_at,
            })
        return rows

    def counts(self, *, now: float | None = None) -> dict[str, int]:
        stamp = self._now(now)
        active = sum(1 for g in self._grants.values()
                     if g.is_active(stamp, self._session_seq))
        revoked = sum(1 for g in self._grants.values()
                      if g.status_at(stamp, self._session_seq) == "revoked")
        return {"grants": len(self._grants), "active": active,
                "revoked": revoked, "audit_entries": len(self._audit)}

    def end_session(self) -> None:
        self._session_seq += 1
        self._record("end_session", True, "session_ended",
                     at=self._now(None))

    # -- slice 68: owner-local session allow -------------------------------
    # grant() intentionally refuses subject == grantor, and check()
    # always allows the local owner principal, so an owner "allow for
    # this session" cannot ride the peer-grant path. It is recorded
    # here as a real, revocable session grant for the owner alone:
    # the orchestrator consults has_active_session_allow() to skip a
    # confirmation prompt for the exact mapped tool scope only.
    # end_session() expires it (session_seq mismatch) and revoke()
    # blocks it immediately. No pathway is created for any other
    # subject, resource without a pathway, or personal-scope leak.

    def grant_session_allow(self, *, resource: Any = "memory",
                            capability: Any = "read", resource_id: Any = "",
                            memory_scope: Any = "", project_id: Any = "",
                            now: float | None = None) -> str:
        stamp = self._now(now)
        resource_e = _enum(resource, RESOURCES)
        cap_e = _enum(capability, CAPABILITIES)
        scope_e = _enum(memory_scope, MEMORY_SCOPES) if _clean(memory_scope) else ""

        def deny(reason: str) -> str:
            self._record("grant", False, reason, subject=self.owner_id,
                         subject_kind="local", resource=resource_e,
                         resource_id=_safe_id(resource_id),
                         memory_scope=scope_e,
                         project_id=_safe_id(project_id), at=stamp)
            return ""

        if not resource_e or not cap_e:
            return deny("malformed_scope")
        if resource_e in _NO_GRANT_PATHWAY:
            return deny("no_grant_pathway")
        if cap_e != "read":
            # Slice 68 owner refinement: session reuse covers only
            # routine, reversible on-device reads already inside the
            # granted scope. Consequential scopes (write/share/delete/
            # execute) always get their own exact prompt.
            return deny("consequential_prompt_required")
        if resource_e == "memory" and not scope_e:
            return deny("malformed_scope")
        self._grant_seq += 1
        grant_id = f"gw-{self._grant_seq}"
        self._grants[grant_id] = GatewayGrant(
            grant_id=grant_id,
            grantor=self.owner_id,
            subject=self.owner_id,
            subject_kind="local",
            resource=resource_e,
            resource_id=_clean(resource_id),
            capabilities=(cap_e,),
            duration="session",
            memory_scope=scope_e,
            project_id=_clean(project_id),
            created_at=stamp,
            expires_at=None,
            session_seq=self._session_seq,
        )
        self._record(
            "grant", True, "granted", grant_id=grant_id,
            subject=self.owner_id, subject_kind="local",
            resource=resource_e, capability=cap_e,
            resource_id=_safe_id(resource_id), memory_scope=scope_e,
            project_id=_safe_id(project_id), at=stamp,
        )
        return grant_id

    def has_active_session_allow(self, *, resource: Any = "memory",
                                 capability: Any = "read", resource_id: Any = "",
                                 memory_scope: Any = "", project_id: Any = "",
                                 now: float | None = None) -> bool:
        stamp = self._now(now)
        resource_e = _enum(resource, RESOURCES)
        cap_e = _enum(capability, CAPABILITIES)
        if not resource_e or not cap_e or resource_e in _NO_GRANT_PATHWAY:
            return False
        if cap_e != "read":
            return False
        scope_e = _enum(memory_scope, MEMORY_SCOPES) if _clean(memory_scope) else ""
        for grant in self._grants.values():
            if grant.duration != "session":
                continue
            if not grant.is_active(stamp, self._session_seq):
                continue
            if _matches(
                grant, subject=self.owner_id, subject_kind="local",
                resource=resource_e, capability=cap_e,
                resource_id=_clean(resource_id), memory_scope=scope_e,
                project_id=_clean(project_id),
            ):
                return True
        return False

    # -- grant / revoke -----------------------------------------------------

    def grant(self, grantor: Any, subject: Any, subject_kind: Any = "peer",
              resource: Any = "file", resource_id: Any = "",
              capabilities: Any = ("read",), duration: Any = "persistent",
              ttl_seconds: Any = None, memory_scope: Any = "", project_id: Any = "",
              *, now: float | None = None) -> str:
        stamp = self._now(now)
        grantor_clean = _clean(grantor)
        subject_clean = _clean(subject)
        kind_e = _enum(subject_kind, SUBJECT_KINDS)
        resource_e = _enum(resource, RESOURCES)
        duration_e = _enum(duration, DURATIONS)
        scope_e = _enum(memory_scope, MEMORY_SCOPES) if _clean(memory_scope) else ""
        caps: tuple[str, ...] = ()
        if isinstance(capabilities, (list, tuple, set, frozenset)):
            caps = tuple(dict.fromkeys(
                c for c in (_enum(c, CAPABILITIES) for c in capabilities) if c))
            caps_ok = bool(caps) and len(caps) == len(
                [c for c in capabilities if isinstance(c, str)])
        else:
            caps_ok = False

        def deny(reason: str) -> str:
            self._record("grant", False, reason, subject=subject_clean,
                         subject_kind=kind_e, resource=resource_e,
                         resource_id=_safe_id(resource_id),
                         memory_scope=scope_e, project_id=_safe_id(project_id),
                         at=stamp)
            return ""

        if grantor_clean != self.owner_id:
            return deny("grantor_denied")
        if not subject_clean or subject_clean == grantor_clean:
            return deny("malformed_scope")
        if not kind_e or not resource_e or not duration_e or not caps_ok:
            return deny("malformed_scope")
        if kind_e == "local" and subject_clean != self.owner_id:
            return deny("malformed_scope")
        if resource_e in _NO_GRANT_PATHWAY:
            return deny("no_grant_pathway")
        if resource_e == "memory":
            if not scope_e:
                return deny("malformed_scope")
            if scope_e == "personal" and kind_e in ("peer", "project"):
                return deny("personal_memory_blocked")
        ttl: float | None = None
        if duration_e == "timed":
            if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, (int, float)):
                return deny("malformed_scope")
            ttl = float(ttl_seconds)
            if ttl != ttl or ttl in (float("inf"), float("-inf")) or ttl <= 0:
                return deny("malformed_scope")
        elif ttl_seconds is not None:
            return deny("malformed_scope")
        self._grant_seq += 1
        grant_id = f"gw-{self._grant_seq}"
        self._grants[grant_id] = GatewayGrant(
            grant_id=grant_id,
            grantor=grantor_clean,
            subject=subject_clean,
            subject_kind=kind_e,
            resource=resource_e,
            resource_id=_clean(resource_id),
            capabilities=caps,
            duration=duration_e,
            memory_scope=scope_e,
            project_id=_clean(project_id),
            created_at=stamp,
            expires_at=(stamp + ttl if ttl is not None else None),
            session_seq=(self._session_seq if duration_e == "session" else 0),
        )
        self._record(
            "grant", True, "granted", grant_id=grant_id, subject=subject_clean,
            subject_kind=kind_e, resource=resource_e,
            capability=(caps[0] if caps else ""),
            resource_id=_safe_id(resource_id), memory_scope=scope_e,
            project_id=_safe_id(project_id), at=stamp,
        )
        return grant_id

    # -- checked access -----------------------------------------------------

    def check(
        self,
        subject: Any,
        subject_kind: Any = "peer",
        resource: Any = "file",
        capability: Any = "read",
        resource_id: Any = "",
        memory_scope: Any = "",
        project_id: Any = "",
        confirmed: Any = False,
        *,
        now: float | None = None,
    ) -> GatewayDecision:
        stamp = self._now(now)
        subject_clean = _clean(subject)
        kind_e = _enum(subject_kind, SUBJECT_KINDS)
        resource_e = _enum(resource, RESOURCES)
        cap_e = _enum(capability, CAPABILITIES)
        scope_raw = _clean(memory_scope)
        scope_e = _enum(scope_raw, MEMORY_SCOPES) if scope_raw else ""
        rid_clean = _clean(resource_id)
        proj_clean = _clean(project_id)

        def deny(reason: str, grant_id: str = "") -> GatewayDecision:
            self._record(
                "check", False, reason, grant_id=grant_id, subject=subject_clean,
                subject_kind=kind_e, resource=resource_e, capability=cap_e,
                resource_id=rid_clean, memory_scope=scope_e,
                project_id=proj_clean, at=stamp,
            )
            return GatewayDecision(False, reason, grant_id)

        if not subject_clean or not kind_e or not resource_e or not cap_e:
            return deny("malformed_scope")
        if kind_e == "local" and subject_clean != self.owner_id:
            return deny("malformed_scope")
        if resource_e in _NO_GRANT_PATHWAY:
            return deny("no_grant_pathway")
        if resource_e == "memory":
            if not scope_e:
                return deny("malformed_scope")
            if scope_e == "personal" and kind_e in ("peer", "project"):
                return deny("personal_memory_blocked")
        if kind_e == "local":
            self._record(
                "check", True, "owner_local", subject=subject_clean,
                subject_kind=kind_e, resource=resource_e, capability=cap_e,
                resource_id=rid_clean, memory_scope=scope_e,
                project_id=proj_clean, at=stamp,
            )
            return GatewayDecision(True, "owner_local", "")
        if cap_e in _CONFIRM_CAPABILITIES and confirmed is not True:
            return deny("confirmation_required")
        matches = [
            g for g in self._grants.values()
            if _matches(
                g, subject=subject_clean, subject_kind=kind_e, resource=resource_e,
                capability=cap_e, resource_id=rid_clean, memory_scope=scope_e,
                project_id=proj_clean,
            )
        ]
        active = [g for g in matches if g.is_active(stamp, self._session_seq)]
        if not active:
            reason = "no_matching_grant"
            statuses = {g.status_at(stamp, self._session_seq) for g in matches}
            for candidate in _REASON_PRECEDENCE:
                if candidate in statuses:
                    reason = candidate
                    break
            return deny(reason)
        chosen = active[0]
        if self._ledger is not None and resource_e in _LEDGER_RESOURCES:
            ledger_resource = rid_clean or proj_clean
            if not ledger_resource:
                return deny("ledger_denied", chosen.grant_id)
            try:
                ledger_ok = self._ledger.can_access(
                    subject_clean,
                    _LEDGER_RESOURCES[resource_e],
                    ledger_resource,
                    "read" if cap_e == "read" else "write",
                    now=stamp,
                )
            except Exception:  # noqa: BLE001 - ledger fault fails closed
                ledger_ok = False
            if not ledger_ok:
                return deny("ledger_denied", chosen.grant_id)
        if chosen.duration == "once":
            chosen.consumed = True
        self._record(
            "check", True, "allowed", grant_id=chosen.grant_id,
            subject=subject_clean, subject_kind=kind_e, resource=resource_e,
            capability=cap_e, resource_id=rid_clean, memory_scope=scope_e,
            project_id=proj_clean, at=stamp,
        )
        return GatewayDecision(True, "allowed", chosen.grant_id)

    def check_memory(
        self,
        requester: Any,
        memory_scope: Any,
        capability: Any = "read",
        project_id: Any = "",
        confirmed: Any = False,
        *,
        now: float | None = None,
        subject_kind: Any = None,
    ) -> GatewayDecision:
        who = _clean(requester)
        if subject_kind is not None:
            kind = _enum(subject_kind, SUBJECT_KINDS) or "bogus"
        else:
            kind = "local" if who == self.owner_id else "peer"
        return self.check(
            who, kind, "memory", capability, memory_scope=memory_scope,
            project_id=project_id, confirmed=confirmed, now=now,
        )

    # -- immediate revocation ------------------------------------------------

    def revoke(self, grant_id: Any, by: Any, *, now: float | None = None) -> bool:
        stamp = self._now(now)
        gid = _clean(grant_id)
        actor = _clean(by)
        grant = self._grants.get(gid)
        if actor != self.owner_id:
            self._record("revoke", False, "revoke_denied", grant_id=gid,
                         subject=actor, at=stamp)
            return False
        if grant is None:
            self._record("revoke", False, "unknown_grant", grant_id=gid,
                         subject=actor, at=stamp)
            return False
        grant.revoked = True
        self._record("revoke", True, "revoked", grant_id=gid, subject=actor,
                     subject_kind=grant.subject_kind, resource=grant.resource,
                     resource_id=grant.resource_id,
                     memory_scope=grant.memory_scope,
                     project_id=grant.project_id, at=stamp)
        return True

    # -- snapshot (host persistence only; never writes disk itself) ---------

    def export_state(self) -> dict[str, Any]:
        return {
            "version": 1,
            "owner_id": self.owner_id,
            "session_seq": self._session_seq,
            "grant_seq": self._grant_seq,
            "audit_seq": self._audit_seq,
            "grants": [g.as_dict() for g in self._grants.values()],
            "audit": [e.as_dict() for e in self._audit],
        }

    @classmethod
    def import_state(
        cls,
        state: Any,
        ledger: Any = None,
        clock: Callable[[], float] | None = None,
        audit_cap: int = 1000,
    ) -> "PermissionGateway":
        def bad() -> ValueError:
            return ValueError("bad_gateway_state")

        if not isinstance(state, dict) or state.get("version") != 1:
            raise bad()
        owner = _clean(state.get("owner_id"))
        session_seq = state.get("session_seq")
        grant_seq = state.get("grant_seq")
        audit_seq = state.get("audit_seq")
        grants_raw = state.get("grants")
        audit_raw = state.get("audit")
        for number in (session_seq, grant_seq, audit_seq):
            if isinstance(number, bool) or not isinstance(number, int) or number < 0:
                raise bad()
        if not owner or session_seq < 1:
            raise bad()
        if not isinstance(grants_raw, list) or not isinstance(audit_raw, list):
            raise bad()
        grants: dict[str, GatewayGrant] = {}
        for row in grants_raw:
            if not isinstance(row, dict):
                raise bad()
            gid = _safe_id(row.get("grant_id"))
            subject = _clean(row.get("subject"))
            grantor = _clean(row.get("grantor"))
            kind_e = _enum(row.get("subject_kind"), SUBJECT_KINDS)
            resource_e = _enum(row.get("resource"), RESOURCES)
            duration_e = _enum(row.get("duration"), DURATIONS)
            scope_raw = _clean(row.get("memory_scope"))
            scope_e = _enum(scope_raw, MEMORY_SCOPES) if scope_raw else ""
            caps_raw = row.get("capabilities")
            if not gid or gid in grants or not subject or not grantor:
                raise bad()
            if not kind_e or not resource_e or not duration_e:
                raise bad()
            if resource_e == "memory" and not scope_e:
                raise bad()
            if not isinstance(caps_raw, list) or not caps_raw:
                raise bad()
            caps = tuple(_enum(c, CAPABILITIES) for c in caps_raw)
            if any(not c for c in caps):
                raise bad()
            created = row.get("created_at")
            expires = row.get("expires_at")
            g_session = row.get("session_seq")
            if isinstance(created, bool) or not isinstance(created, (int, float)):
                raise bad()
            if expires is not None and (
                isinstance(expires, bool) or not isinstance(expires, (int, float))
            ):
                raise bad()
            if isinstance(g_session, bool) or not isinstance(g_session, int) or g_session < 0:
                raise bad()
            for flag in ("consumed", "revoked"):
                if not isinstance(row.get(flag), bool):
                    raise bad()
            grants[gid] = GatewayGrant(
                grant_id=gid, grantor=grantor, subject=subject,
                subject_kind=kind_e, resource=resource_e,
                resource_id=_clean(row.get("resource_id")),
                capabilities=caps, duration=duration_e, memory_scope=scope_e,
                project_id=_clean(row.get("project_id")),
                created_at=float(created),
                expires_at=(float(expires) if expires is not None else None),
                session_seq=g_session,
                consumed=row["consumed"], revoked=row["revoked"],
            )
        events: list[GatewayAuditEvent] = []
        for row in audit_raw:
            if not isinstance(row, dict):
                raise bad()
            seq = row.get("seq")
            kind = _clean(row.get("kind"))
            reason = _clean(row.get("reason_code"))
            if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
                raise bad()
            if kind not in ("grant", "check", "revoke", "end_session"):
                raise bad()
            if not isinstance(row.get("allowed"), bool) or not reason or len(reason) > 64:
                raise bad()
            at = row.get("at")
            if isinstance(at, bool) or not isinstance(at, (int, float)):
                raise bad()
            events.append(GatewayAuditEvent(
                seq=seq, kind=kind, allowed=row["allowed"], reason_code=reason,
                grant_id=_safe_id(row.get("grant_id")),
                subject=_safe_id(row.get("subject")),
                subject_kind=_enum(row.get("subject_kind"), SUBJECT_KINDS),
                resource=_enum(row.get("resource"), RESOURCES),
                capability=_enum(row.get("capability"), CAPABILITIES),
                resource_id=_safe_id(row.get("resource_id")),
                memory_scope=(
                    _enum(row.get("memory_scope"), MEMORY_SCOPES)
                    if _clean(row.get("memory_scope")) else ""
                ),
                project_id=_safe_id(row.get("project_id")), at=float(at),
            ))
        gateway = cls(owner_id=owner, ledger=ledger, clock=clock, audit_cap=audit_cap)
        gateway._session_seq = int(session_seq)
        gateway._grant_seq = int(grant_seq)
        gateway._audit_seq = int(audit_seq)
        gateway._grants = grants
        gateway._audit = events[-gateway._audit_cap:]
        return gateway

    def has_network_surface(self) -> bool:
        """No sockets, no relay: persistence is the host's snapshot seam."""
        return False

    def has_disk_surface(self) -> bool:
        """Never writes disk itself; `shared_books.py` snapshots state."""
        return False
