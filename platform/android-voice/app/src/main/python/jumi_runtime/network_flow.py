"""Shared-project state-machine flow (beast slice 49) - local policy only.

The LangGraph-style flow named for Jumi Network, as an explicit state
machine over the slice-48 foundations:

    invite -> permission check -> approve? -> create shared space -> sync

with decline, expiry and owner-revoke as terminal branches. Plain Python
state/node/decision only: no LangGraph package, no code copied from any
project (pattern only, stdlib only).

The slice-48 ledger owns project lifecycle and grants (approval alone
grants nothing; sync needs an active project AND a write grant). The
slice-48 scoped store owns the shared space: space creation and every
sync write a PROJECT-scoped entry for exactly owner + peer. Transitions
append content-free audit records (ids/actors/states, never entry text),
on top of the ledger audit. Every step defaults to deny: out-of-order,
expired, wrong-actor or ungranted calls change nothing.

Non-goals, same as slice 48: no transport, no pairing, no identity
verification, no remote sync, no disk surface. This flow drives the
local books a future transport must consult; it is not that transport.
The model cannot reach it.

Residual: revoking removes the peer from the owner's own flow entries.
Entries the peer wrote under their own ownership stay in the scoped
store until their author forgets them through the scoped store's
owner-only forget, or the flow owner forgets that one peer sync
entry through the slice-56 host surface (`forget_peer_entry`); the
ledger revoke still closes future collaboration because every
later sync check fails.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any, Callable

from .memory import MemoryScope
from .network import ResourceKind


class FlowState(str, Enum):
    INVITED = "invited"
    PERMISSION_CHECKED = "permission_checked"
    APPROVED = "approved"
    SHARED_SPACE_CREATED = "shared_space_created"
    SYNCED = "synced"
    DECLINED = "declined"
    EXPIRED = "expired"
    REVOKED = "revoked"


_TERMINAL = frozenset({FlowState.DECLINED, FlowState.EXPIRED, FlowState.REVOKED})


def _clean_id(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()


def _finite_positive(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float('inf'), float('-inf')) or number <= 0:
        return None
    return number


@dataclass(frozen=True)
class SharedProjectFlowRun:
    flow_id: str
    project_id: str
    owner_jumi: str
    peer_jumi: str
    state: FlowState = FlowState.INVITED
    created_at: float = 0.0
    expires_at: float | None = None
    updated_at: float = 0.0
    grant_present: bool | None = None
    space_entry_id: int = 0
    entry_ids: tuple[int, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "flow_id": self.flow_id,
            "project_id": self.project_id,
            "owner_jumi": self.owner_jumi,
            "peer_jumi": self.peer_jumi,
            "state": self.state.value,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "updated_at": self.updated_at,
            "grant_present": self.grant_present,
            "space_entry_id": self.space_entry_id,
            "entry_ids": list(self.entry_ids),
        }


class SharedProjectFlow:
    """State machine driving one shared project through the local books.

    Order is enforced: invite, permission check, approve, space, sync.
    Decline (peer), expiry (TTL) and revoke (owner) terminate the flow
    from the states documented per method. Every failing call is a no-op
    returning False / -1 / "" - default deny, never a half-transition.
    """

    def __init__(self, ledger, memory_store, clock=None, audit_cap=1000, permission_gateway=None) -> None:
        if ledger is None or memory_store is None:
            raise TypeError("SharedProjectFlow needs a ledger and a memory store")
        self._ledger = ledger
        self._memory = memory_store
        self._clock = clock or time.monotonic
        self._audit_cap = max(1, int(audit_cap))
        self._runs: dict[str, SharedProjectFlowRun] = {}
        self._entry_owners: dict[str, dict[int, str]] = {}
        # Slice 58 transport mirrors (additive, exported with the flow
        # state): remote grant id -> local mirror grant id, and
        # (flow_id, remote entry id) -> local mirror entry id. The
        # remote ids are the SENDER-side ids carried in envelopes;
        # local ids stay this book's own grant-<seq>/entry counters.
        self._mirror_grants: dict[str, str] = {}
        self._mirror_entries: dict[tuple[str, int], int] = {}
        self._audit: list[dict[str, Any]] = []
        self._seq = 0
        self._audit_seq = 0
        # Slice 62: opt-in gateway. None keeps slices 53-60 behaviour
        # byte-identical; supplied, sync/create/forget paths also pass
        # the gateway (fail-closed on any gateway fault).
        self._permission_gateway = permission_gateway

    def set_permission_gateway(self, gateway) -> None:
        """Attach the slice-62 gateway (host-supplied, opt-in)."""
        self._permission_gateway = gateway

    @property
    def permission_gateway(self):
        return getattr(self, "_permission_gateway", None)

    def _gateway_memory_allowed(self, actor, scope, capability, project_id, confirmed, stamp) -> bool:
        gateway = getattr(self, "_permission_gateway", None)
        if gateway is None:
            return True
        try:
            decision = gateway.check_memory(
                actor, scope, capability,
                project_id=project_id or "", confirmed=confirmed, now=stamp,
            )
            return bool(decision.allowed)
        except Exception:  # noqa: BLE001 - gateway fault fails closed
            return False

    def _forget_after_gateway_check(self, author, entry_id, stamp) -> bool:
        """Delete via the store after the flow's actor-correct check.

        The flow has just gateway-checked the ACTOR (owner for
        owner-forget-peer, author for author-forget) with explicit
        confirmation. The store delete is keyed by the entry author,
        so asking the store to re-decide would judge the wrong
        principal (and burn a "once" grant twice). Foreign stores
        without the slice-62 kwarg fall back to the plain call.
        """
        try:
            return bool(self._memory.forget(
                author, entry_id, now=stamp, confirmed=True,
                _gateway_checked=True,
            ))
        except TypeError:
            return bool(self._memory.forget(
                author, entry_id, now=stamp, confirmed=True,
            ))

    def _stamp(self, now):
        return float(self._clock()) if now is None else float(now)

    def _record(self, kind, run, actor, at):
        self._audit_seq += 1
        self._audit.append({
            "seq": self._audit_seq,
            "kind": kind,
            "flow_id": run.flow_id,
            "project_id": run.project_id,
            "actor": actor,
            "state": run.state.value,
            "at": at,
        })
        while len(self._audit) > self._audit_cap:
            del self._audit[0]

    def _save(self, run):
        self._runs[run.flow_id] = run
        return run

    def _revoke_memory_access(self, run, stamp):
        owners = self._entry_owners.get(run.flow_id, {})
        for entry_id, entry_owner in list(owners.items()):
            if entry_owner == run.owner_jumi:
                self._memory.revoke_access(
                    run.owner_jumi, entry_id, run.peer_jumi, now=stamp
                )

    def _apply_expiry(self, run, stamp):
        if run.state in _TERMINAL:
            return run
        if run.expires_at is None or run.expires_at > stamp:
            return run
        updated = replace(
            run, state=FlowState.EXPIRED, updated_at=stamp
        )
        self._ledger.revoke_project(
            run.project_id, run.owner_jumi, now=stamp
        )
        self._revoke_memory_access(updated, stamp)
        self._save(updated)
        self._record("expired", updated, run.owner_jumi, stamp)
        return updated

    def _live(self, flow_id, stamp):
        run = self._runs.get(_clean_id(flow_id))
        if run is None:
            return None
        return self._apply_expiry(run, stamp)

    def start(self, project_id, owner_jumi, peer_jumi, *, ttl_seconds=None, now=None):
        """Invite a peer. Returns the flow id, or "" fail-closed."""
        pid = _clean_id(project_id)
        owner = _clean_id(owner_jumi)
        peer = _clean_id(peer_jumi)
        if not pid or not owner or not peer or owner == peer:
            return ""
        ttl = None
        if ttl_seconds is not None:
            ttl = _finite_positive(ttl_seconds)
            if ttl is None:
                return ""
        stamp = self._stamp(now)
        project = self._ledger.create_project(pid, owner, peer, now=stamp)
        if project is None:
            return ""
        self._seq += 1
        run = SharedProjectFlowRun(
            flow_id=f"flow-{self._seq}",
            project_id=pid,
            owner_jumi=owner,
            peer_jumi=peer,
            state=FlowState.INVITED,
            created_at=stamp,
            expires_at=(stamp + ttl) if ttl is not None else None,
            updated_at=stamp,
        )
        self._entry_owners[run.flow_id] = {}
        self._save(run)
        self._record("invite_sent", run, owner, stamp)
        return run.flow_id

    def check_permission(self, flow_id, *, now=None):
        """INVITED to PERMISSION_CHECKED. Records whether an explicit
        project grant exists today; grants nothing by itself."""
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None or run.state is not FlowState.INVITED:
            return False
        grants = self._ledger.grants_for(
            grantor=run.owner_jumi,
            grantee=run.peer_jumi,
            kind=ResourceKind.PROJECT,
            resource_id=run.project_id,
            active_only=True,
            now=stamp,
        )
        updated = replace(
            run,
            state=FlowState.PERMISSION_CHECKED,
            grant_present=bool(grants),
            updated_at=stamp,
        )
        self._save(updated)
        self._record("permission_checked", updated, run.owner_jumi, stamp)
        return True

    def approve(self, flow_id, by, *, now=None):
        """PERMISSION_CHECKED to APPROVED, peer only. Grants nothing."""
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None or run.state is not FlowState.PERMISSION_CHECKED:
            return False
        if _clean_id(by) != run.peer_jumi:
            return False
        approved = self._ledger.approve_project(
            run.project_id, run.peer_jumi, now=stamp
        )
        if approved is None:
            return False
        updated = replace(
            run, state=FlowState.APPROVED, updated_at=stamp
        )
        self._save(updated)
        self._record("approved", updated, run.peer_jumi, stamp)
        return True

    def decline(self, flow_id, by, *, now=None):
        """INVITED or PERMISSION_CHECKED to DECLINED, peer only."""
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None:
            return False
        if run.state not in (FlowState.INVITED, FlowState.PERMISSION_CHECKED):
            return False
        if _clean_id(by) != run.peer_jumi:
            return False
        declined = self._ledger.decline_project(
            run.project_id, run.peer_jumi, now=stamp
        )
        if declined is None:
            return False
        updated = replace(
            run, state=FlowState.DECLINED, updated_at=stamp
        )
        self._save(updated)
        self._record("declined", updated, run.peer_jumi, stamp)
        return True

    def create_shared_space(self, flow_id, by, *, now=None):
        """APPROVED to SHARED_SPACE_CREATED, owner only.

        Writes the PROJECT-scoped space entry (owner + peer participants)
        into the scoped store. Fails closed if the ledger project is not
        active or the store refuses the entry.
        """
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None or run.state is not FlowState.APPROVED:
            return False
        if _clean_id(by) != run.owner_jumi:
            return False
        project = self._ledger.project(run.project_id)
        if project is None or project.status != "active":
            return False
        # Slice 62: creating the shared space also passes the gateway.
        if not self._gateway_memory_allowed(
            run.owner_jumi, "project", "write", run.project_id, True, stamp
        ):
            self._record("create_space_failed", run, run.owner_jumi, stamp)
            return False
        entry_id = self._memory.remember(
            run.owner_jumi,
            f"Shared space for project {run.project_id}",
            MemoryScope.PROJECT,
            project_id=run.project_id,
            participants=(run.owner_jumi, run.peer_jumi),
            now=stamp,
        )
        if entry_id == -1:
            self._record("create_space_failed", run, run.owner_jumi, stamp)
            return False
        self._entry_owners[run.flow_id][entry_id] = run.owner_jumi
        updated = replace(
            run,
            state=FlowState.SHARED_SPACE_CREATED,
            space_entry_id=entry_id,
            updated_at=stamp,
        )
        self._save(updated)
        self._record("shared_space_created", updated, run.owner_jumi, stamp)
        return True

    def sync(self, flow_id, by, text, *, now=None, confirmed=False):
        """Write one PROJECT entry. Returns its id, or -1 fail-closed.

        Requires the shared space to exist and `can_collaborate(write)`
        in the ledger: active project, participant actor, explicit
        write grant. Approval or space creation alone never suffices.
        """
        stamp = self._stamp(now)
        actor = _clean_id(by)
        run = self._live(flow_id, stamp)
        if run is None or not actor:
            return -1
        if run.state not in (
            FlowState.SHARED_SPACE_CREATED,
            FlowState.SYNCED,
        ):
            self._record("sync_denied", run, actor, stamp)
            return -1
        if not self._ledger.can_collaborate(
            run.project_id, actor, "write", now=stamp
        ):
            self._record("sync_denied", run, actor, stamp)
            return -1
        # Slice 62: same gateway for local sync and received sync.
        # Peer writes need a matching grant + explicit confirmation.
        if not self._gateway_memory_allowed(
            actor, "project", "write", run.project_id, confirmed, stamp
        ):
            self._record("sync_denied", run, actor, stamp)
            return -1
        entry_id = self._memory.remember(
            actor,
            text,
            MemoryScope.PROJECT,
            project_id=run.project_id,
            participants=(run.owner_jumi, run.peer_jumi),
            now=stamp,
        )
        if entry_id == -1:
            self._record("sync_failed", run, actor, stamp)
            return -1
        self._entry_owners[run.flow_id][entry_id] = actor
        # Slice 60: an author's own sync entry also registers an
        # identity mirror row (author-side id -> same local id), so
        # a peer's owner-forget envelope resolves through the
        # mirror map exactly like an author forget does on the
        # receiving book - no same-id guessing anywhere.
        self._mirror_entries[(run.flow_id, entry_id)] = entry_id
        updated = replace(
            run,
            state=FlowState.SYNCED,
            entry_ids=run.entry_ids + (entry_id,),
            updated_at=stamp,
        )
        self._save(updated)
        self._record("synced", updated, actor, stamp)
        return entry_id

    def revoke(self, flow_id, by, *, now=None):
        """Owner closes any non-terminal flow. Terminal and synced
        project grants are revoked in the ledger; the peer loses access
        to the owner's flow entries in the scoped store."""
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None or run.state in _TERMINAL:
            return False
        if _clean_id(by) != run.owner_jumi:
            return False
        self._ledger.revoke_project(run.project_id, run.owner_jumi, now=stamp)
        updated = replace(
            run, state=FlowState.REVOKED, updated_at=stamp
        )
        self._revoke_memory_access(updated, stamp)
        self._save(updated)
        self._record("revoked", updated, run.owner_jumi, stamp)
        return True

    def forget_peer_entry(self, flow_id, entry_id, by, *, now=None):
        """Slice 56: the flow owner forgets ONE peer-written sync entry.

        Owner-only and fail-closed: `by` must be this run's
        `owner_jumi`, the id must be registered in this flow's
        entry book as a peer-authored entry (only `sync` registers
        peer entries; the owner-written space entry is registered
        to the owner and stays out of reach here), and the stored
        entry itself must still be a PROJECT entry of this project
        authored by the peer. The deletion itself goes through the
        scoped store's existing owner-only `forget` primitive,
        keyed by the entry's recorded author - this method adds
        no store-level authority, it only gates *who may ask* for
        that one registered peer entry. Flow state, ledger grants
        and every other entry are untouched; a forgotten id is
        also dropped from the run's entry lists so snapshots stay
        consistent.
        """
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None:
            return False
        if _clean_id(by) != run.owner_jumi:
            return False
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            return False
        owners = self._entry_owners.get(run.flow_id, {})
        if owners.get(entry_id) != run.peer_jumi:
            return False
        lookup = getattr(self._memory, "entry_by_id", None)
        if callable(lookup):
            try:
                entry = lookup(entry_id, now=stamp)
            except Exception:  # noqa: BLE001 - book fault fails closed
                return False
            if (
                entry is None
                or getattr(entry, "owner", "") != run.peer_jumi
                or getattr(entry, "scope", None) is not MemoryScope.PROJECT
                or getattr(entry, "project_id", "") != run.project_id
            ):
                return False
        if not self._gateway_memory_allowed(
            run.owner_jumi, "project", "delete", run.project_id, True, stamp
        ):
            return False
        if not self._forget_after_gateway_check(run.peer_jumi, entry_id, stamp):
            return False
        remaining = dict(self._entry_owners.get(run.flow_id, {}))
        remaining.pop(entry_id, None)
        self._entry_owners[run.flow_id] = remaining
        for key in [k for k, v in self._mirror_entries.items() if v == entry_id and k[0] == run.flow_id]:
            del self._mirror_entries[key]
        updated = replace(
            run,
            entry_ids=tuple(e for e in run.entry_ids if e != entry_id),
            updated_at=stamp,
        )
        self._save(updated)
        self._record("peer_entry_forgotten", updated, run.owner_jumi, stamp)
        return True

    def forget_author_entry(self, flow_id, entry_id, by, *, now=None):
        """Slice 60: the author forgets ONE own sync entry (local books).

        Symmetric to slice-56 `forget_peer_entry`: `by` must be the
        entry's recorded author, the id must be registered in this
        flow's entry book to that author (the shared-space entry is
        registered to the owner but stays out of reach here), and
        the stored entry must still be a PROJECT entry of this
        project authored by `by`. Deletion goes through the scoped
        store's existing owner-only `forget` primitive keyed by the
        author, so this adds no store authority. Any flow state is
        allowed (cleanup after revoke, exactly like slice 56);
        grants and flow state are untouched, and the forgotten id
        leaves the entry book, the run's entry list and the mirror
        map together.
        """
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None:
            return False
        actor = _clean_id(by)
        if not actor:
            return False
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            return False
        if entry_id == run.space_entry_id:
            return False
        owners = self._entry_owners.get(run.flow_id, {})
        if owners.get(entry_id) != actor:
            return False
        lookup = getattr(self._memory, "entry_by_id", None)
        if callable(lookup):
            try:
                entry = lookup(entry_id, now=stamp)
            except Exception:  # noqa: BLE001 - book fault fails closed
                return False
            if (
                entry is None
                or getattr(entry, "owner", "") != actor
                or getattr(entry, "scope", None) is not MemoryScope.PROJECT
                or getattr(entry, "project_id", "") != run.project_id
            ):
                return False
        if not self._gateway_memory_allowed(
            actor, "project", "delete", run.project_id, True, stamp
        ):
            return False
        if not self._forget_after_gateway_check(actor, entry_id, stamp):
            return False
        remaining = dict(self._entry_owners.get(run.flow_id, {}))
        remaining.pop(entry_id, None)
        self._entry_owners[run.flow_id] = remaining
        for key in [k for k, v in self._mirror_entries.items() if v == entry_id and k[0] == run.flow_id]:
            del self._mirror_entries[key]
        updated = replace(
            run,
            entry_ids=tuple(e for e in run.entry_ids if e != entry_id),
            updated_at=stamp,
        )
        self._save(updated)
        self._record("entry_forgotten", updated, actor, stamp)
        return True


    # -- slice 58: receiver side of signed-envelope transport -------------
    # Each method re-runs the shipped state/participant/gate checks on
    # THIS book set. Importing an envelope never skips a gate: sync
    # still needs can_collaborate(write) here, grants still import
    # PROJECT-only through the ledger, forget still re-checks the
    # stored entry's author/scope/project. Returns are
    # (ok, reason, local_value) tuples; reasons are content-free.

    def find_run(self, project_id, jumi_a, jumi_b, *, now=None):
        # Local-run resolution for a received envelope: the sender's
        # flow_id is only a hint, so the run is found by (project,
        # the {owner, peer} participant pair) on this side.
        pid = _clean_id(project_id)
        a = _clean_id(jumi_a)
        b = _clean_id(jumi_b)
        if not pid or not a or not b or a == b:
            return None
        stamp = self._stamp(now)
        for flow_id in list(self._runs.keys()):
            run = self._live(flow_id, stamp)
            if (
                run is not None
                and run.project_id == pid
                and {run.owner_jumi, run.peer_jumi} == {a, b}
            ):
                return run
        return None

    def registered_entry_owner(self, flow_id, entry_id):
        """Recorded author of one registered entry, or "" (slice 60)."""
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            return ""
        return self._entry_owners.get(_clean_id(flow_id), {}).get(entry_id, "")

    def mirror_local_id(self, flow_id, remote_entry_id):
        """Local mirror id for a sender-side entry id, or 0 (slice 60)."""
        if isinstance(remote_entry_id, bool) or not isinstance(remote_entry_id, int):
            return 0
        return self._mirror_entries.get((_clean_id(flow_id), remote_entry_id), 0)

    def mirror_remote_id(self, flow_id, local_entry_id):
        """Sender-side id mirrored to one local entry id, or 0 (slice 60)."""
        if isinstance(local_entry_id, bool) or not isinstance(local_entry_id, int):
            return 0
        clean = _clean_id(flow_id)
        matches = [
            remote
            for (fid, remote), local in self._mirror_entries.items()
            if fid == clean and local == local_entry_id
        ]
        # A received entry also carries the identity row registered
        # by the shared sync path; the true author-side id is the
        # non-identity row when one exists.
        non_identity = [m for m in matches if m != local_entry_id]
        if len(non_identity) == 1:
            return non_identity[0]
        if not non_identity and len(matches) == 1:
            return matches[0]
        return 0

    def receive_invite(self, project_id, owner_jumi, peer_jumi, *, now=None):
        stamp = self._stamp(now)
        pid = _clean_id(project_id)
        owner = _clean_id(owner_jumi)
        peer = _clean_id(peer_jumi)
        existing = self.find_run(pid, owner, peer, now=stamp)
        if existing is not None:
            return True, "ok", existing.flow_id
        flow_id = self.start(pid, owner, peer, now=stamp)
        if not flow_id:
            return False, "invite_denied", ""
        run = self._live(flow_id, stamp)
        if run is not None:
            self._record("invite_received", run, owner, stamp)
        return True, "ok", flow_id

    def receive_check(self, flow_id, by, *, now=None):
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        actor = _clean_id(by)
        if run is None:
            return False, "no_local_flow", ""
        if actor not in (run.owner_jumi, run.peer_jumi):
            return False, "wrong_actor", run.flow_id
        if run.state in _TERMINAL:
            return False, "state_denied", run.flow_id
        if run.state is FlowState.INVITED:
            self.check_permission(run.flow_id, now=stamp)
            run = self._live(run.flow_id, stamp) or run
        self._record("check_received", run, actor, stamp)
        return True, "ok", run.flow_id

    def receive_check_result(self, flow_id, by, present, *, now=None):
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        actor = _clean_id(by)
        if run is None:
            return False, "no_local_flow", ""
        if actor not in (run.owner_jumi, run.peer_jumi):
            return False, "wrong_actor", run.flow_id
        self._record("check_result_received", run, actor, stamp)
        return True, "ok", run.flow_id

    def receive_approve(self, flow_id, by, *, now=None):
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None:
            return False, "no_local_flow", ""
        if _clean_id(by) != run.peer_jumi:
            return False, "wrong_actor", run.flow_id
        if run.state in (
            FlowState.APPROVED,
            FlowState.SHARED_SPACE_CREATED,
            FlowState.SYNCED,
        ):
            return True, "ok", run.flow_id
        if run.state is not FlowState.PERMISSION_CHECKED:
            return False, "state_denied", run.flow_id
        if not self.approve(run.flow_id, run.peer_jumi, now=stamp):
            return False, "state_denied", run.flow_id
        run = self._live(run.flow_id, stamp) or run
        self._record("approve_received", run, run.peer_jumi, stamp)
        return True, "ok", run.flow_id

    def receive_decline(self, flow_id, by, *, now=None):
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None:
            return False, "no_local_flow", ""
        if _clean_id(by) != run.peer_jumi:
            return False, "wrong_actor", run.flow_id
        if run.state is FlowState.DECLINED:
            return True, "ok", run.flow_id
        if run.state not in (FlowState.INVITED, FlowState.PERMISSION_CHECKED):
            return False, "state_denied", run.flow_id
        if not self.decline(run.flow_id, run.peer_jumi, now=stamp):
            return False, "state_denied", run.flow_id
        run = self._live(run.flow_id, stamp) or run
        self._record("decline_received", run, run.peer_jumi, stamp)
        return True, "ok", run.flow_id

    def receive_create_space(self, flow_id, by, *, now=None):
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None:
            return False, "no_local_flow", ""
        if _clean_id(by) != run.owner_jumi:
            return False, "wrong_actor", run.flow_id
        if run.state in (FlowState.SHARED_SPACE_CREATED, FlowState.SYNCED):
            return True, "ok", run.flow_id
        if run.state is not FlowState.APPROVED:
            return False, "state_denied", run.flow_id
        if not self.create_shared_space(run.flow_id, run.owner_jumi, now=stamp):
            return False, "state_denied", run.flow_id
        run = self._live(run.flow_id, stamp) or run
        self._record("create_received", run, run.owner_jumi, stamp)
        return True, "ok", run.flow_id

    def receive_grant(
        self, flow_id, grantor, grantee, actions, *,
        remote_grant_id="", now=None,
    ):
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None:
            return False, "no_local_flow", ""
        from_jumi = _clean_id(grantor)
        to_jumi = _clean_id(grantee)
        if {from_jumi, to_jumi} != {run.owner_jumi, run.peer_jumi} or from_jumi == to_jumi:
            return False, "foreign_grant", run.flow_id
        if run.state not in (
            FlowState.APPROVED,
            FlowState.SHARED_SPACE_CREATED,
            FlowState.SYNCED,
        ):
            return False, "grant_denied", run.flow_id
        local_id = self._ledger.import_grant(
            from_jumi, to_jumi, ResourceKind.PROJECT, run.project_id,
            actions, now=stamp,
        )
        if not local_id:
            return False, "grant_denied", run.flow_id
        remote = _clean_id(remote_grant_id)
        if remote:
            self._mirror_grants[remote] = local_id
        run = self._live(run.flow_id, stamp) or run
        self._record("grant_received", run, from_jumi, stamp)
        return True, "ok", local_id

    def receive_sync(self, flow_id, by, text, *, remote_entry_id=None, scope=None, now=None):
        # Only PROJECT-scope bodies ever traverse (slice-57 invariant
        # 5): anything else is refused here even before the shipped
        # sync gate runs. The gate itself (state + can_collaborate
        # write on THIS book) still decides.
        stamp = self._stamp(now)
        parsed = scope if isinstance(scope, MemoryScope) else None
        if parsed is None and isinstance(scope, str):
            try:
                parsed = MemoryScope(scope.strip().lower())
            except ValueError:
                parsed = None
        if parsed is not None and parsed is not MemoryScope.PROJECT:
            return False, "bad_scope", -1
        if parsed is None and scope is not None:
            return False, "bad_scope", -1
        run = self._live(flow_id, stamp)
        if run is None:
            return False, "no_local_flow", -1
        # Host envelope import is the explicit confirmation (slice 62);
        # the gateway + ledger still decide whether the write lands.
        entry_id = self.sync(run.flow_id, by, text, now=stamp, confirmed=True)
        if entry_id == -1:
            return False, "sync_denied", -1
        if isinstance(remote_entry_id, int) and not isinstance(remote_entry_id, bool) and remote_entry_id > 0:
            self._mirror_entries[(run.flow_id, remote_entry_id)] = entry_id
        run = self._live(run.flow_id, stamp) or run
        self._record("sync_received", run, _clean_id(by), stamp)
        return True, "ok", entry_id

    def receive_revoke(self, flow_id, by, *, now=None):
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None:
            return False, "no_local_flow", ""
        if _clean_id(by) != run.owner_jumi:
            return False, "wrong_actor", run.flow_id
        if run.state is FlowState.REVOKED:
            return True, "ok", run.flow_id
        if run.state in _TERMINAL:
            return False, "state_denied", run.flow_id
        if not self.revoke(run.flow_id, run.owner_jumi, now=stamp):
            return False, "state_denied", run.flow_id
        run = self._live(run.flow_id, stamp) or run
        self._record("revoke_received", run, run.owner_jumi, stamp)
        return True, "ok", run.flow_id

    def receive_revoke_grant(self, flow_id, remote_grant_id, by, *, now=None):
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None:
            return False, "no_local_flow", ""
        remote = _clean_id(remote_grant_id)
        local_id = self._mirror_grants.get(remote, "")
        if not remote or not local_id:
            return False, "unknown_grant", run.flow_id
        grant = None
        getter = getattr(self._ledger, "get_grant", None)
        if callable(getter):
            grant = getter(local_id)
        if grant is None:
            return False, "unknown_grant", run.flow_id
        if grant.grantor != _clean_id(by):
            return False, "revoke_denied", run.flow_id
        if grant.revoked:
            return True, "ok", run.flow_id
        if not self._ledger.revoke(local_id, _clean_id(by), now=stamp):
            return False, "revoke_denied", run.flow_id
        run = self._live(run.flow_id, stamp) or run
        self._record("revoke_grant_received", run, _clean_id(by), stamp)
        return True, "ok", run.flow_id

    def receive_forget(self, flow_id, by, remote_entry_id, *, now=None):
        # Mirror of slice-56 forget over transport: the author may
        # forget their own mirrored entry anywhere, and the flow
        # owner may forget a peer-authored mirrored entry - but the
        # stored entry is always re-checked (author/scope/project,
        # registered sync entry, never the space entry) and deleted
        # through the store's owner-only forget primitive.
        stamp = self._stamp(now)
        run = self._live(flow_id, stamp)
        if run is None:
            return False, "no_local_flow", -1
        actor = _clean_id(by)
        if not actor:
            return False, "wrong_actor", -1
        if isinstance(remote_entry_id, bool) or not isinstance(remote_entry_id, int) or remote_entry_id <= 0:
            return False, "entry_id_required", -1
        # Slice 60: the body always carries the AUTHOR-side entry id
        # and the mirror map is the only addressing authority - a
        # remote id with no mirror row here is unknown, never a
        # guess at a local id (ids are per-book sequences).
        local_id = self.mirror_local_id(run.flow_id, remote_entry_id)
        if not local_id:
            return False, "unknown_entry", -1
        lookup = getattr(self._memory, "entry_by_id", None)
        entry = lookup(local_id, now=stamp) if callable(lookup) else None
        if entry is None:
            return False, "unknown_entry", -1
        author = getattr(entry, "owner", "")
        allowed = author == actor or (actor == run.owner_jumi and author == run.peer_jumi)
        owners = self._entry_owners.get(run.flow_id, {})
        if (
            not allowed
            or getattr(entry, "scope", None) is not MemoryScope.PROJECT
            or getattr(entry, "project_id", "") != run.project_id
            or local_id == run.space_entry_id
            or owners.get(local_id) != author
        ):
            return False, "foreign_entry", -1
        if not self._gateway_memory_allowed(
            actor, "project", "delete", run.project_id, True, stamp
        ):
            return False, "forget_denied", -1
        if not self._forget_after_gateway_check(author, local_id, stamp):
            return False, "forget_denied", -1
        remaining_owners = dict(self._entry_owners.get(run.flow_id, {}))
        remaining_owners.pop(local_id, None)
        self._entry_owners[run.flow_id] = remaining_owners
        for key in [k for k, v in self._mirror_entries.items() if v == local_id and k[0] == run.flow_id]:
            del self._mirror_entries[key]
        updated = replace(
            run,
            entry_ids=tuple(e for e in run.entry_ids if e != local_id),
            updated_at=stamp,
        )
        self._save(updated)
        kind = (
            "peer_entry_forgotten"
            if actor == run.owner_jumi and author == run.peer_jumi
            else "entry_forgotten"
        )
        self._record(kind, updated, actor, stamp)
        return True, "ok", local_id

    def get_run(self, flow_id, *, now=None):
        """Current snapshot after lazy expiry, or None for unknown ids."""
        stamp = self._stamp(now)
        return self._live(flow_id, stamp)

    def state_of(self, flow_id, *, now=None):
        """Current state value after lazy expiry, or "" if unknown."""
        run = self.get_run(flow_id, now=now)
        return run.state.value if run is not None else ""

    def audit_events(self):
        return [dict(event) for event in self._audit]

    def latest_active_flow_id(self, *, now=None):
        """Flow id of the most recently started non-terminal run, or "".

        Slice 52: a fresh Orchestrator sharing this flow (host-supplied
        books) has no per-instance `_active_flow_id` from an earlier
        invocation, so the check-only route resolves the host's latest
        active run instead of inventing one. Explicit flow ids always
        win in the orchestrator; this only fills the empty default.
        Expiry is applied lazily, exactly as in `get_run`.
        """
        stamp = self._stamp(now)
        latest = ""
        for flow_id in list(self._runs.keys()):
            run = self._live(flow_id, stamp)
            if run is not None and run.state not in _TERMINAL:
                latest = run.flow_id
        return latest

    # -- slice 52: host-supplied sharing snapshots -------------------------
    # The flow itself is still RAM (`has_transport_surface` below stays
    # False). Export/import preserve runs, entry ownership, audit and
    # sequence counters; the flow always wraps the ledger + scoped
    # store it is imported over. Malformed state fails closed.

    def export_state(self):
        return {
            "audit_cap": self._audit_cap,
            "seq": self._seq,
            "audit_seq": self._audit_seq,
            "runs": [run.as_dict() for run in self._runs.values()],
            "entry_owners": {
                fid: {str(eid): owner for eid, owner in owners.items()}
                for fid, owners in self._entry_owners.items()
            },
            "mirror_grants": dict(self._mirror_grants),
            "mirror_entries": {
                f"{fid}:{eid}": local
                for (fid, eid), local in self._mirror_entries.items()
            },
            "audit": [dict(event) for event in self._audit],
        }

    @classmethod
    def import_state(cls, state, ledger, memory_store, clock=None):
        if not isinstance(state, dict):
            raise ValueError("bad_flow_state")
        try:
            audit_cap = int(state["audit_cap"])
            seq = int(state["seq"])
            audit_seq = int(state["audit_seq"])
            raw_runs = state["runs"]
            raw_owners = state["entry_owners"]
            raw_audit = state["audit"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("bad_flow_state") from exc
        if audit_cap < 1 or seq < 0 or audit_seq < 0:
            raise ValueError("bad_flow_state")
        if not isinstance(raw_runs, list) or not isinstance(raw_audit, list):
            raise ValueError("bad_flow_state")
        if not isinstance(raw_owners, dict):
            raise ValueError("bad_flow_state")
        runs = {}
        for raw in raw_runs:
            if not isinstance(raw, dict):
                raise ValueError("bad_flow_state")
            try:
                state_value = FlowState(raw["state"])
                expires = raw.get("expires_at")
                run = SharedProjectFlowRun(
                    flow_id=str(raw["flow_id"]),
                    project_id=str(raw["project_id"]),
                    owner_jumi=str(raw["owner_jumi"]),
                    peer_jumi=str(raw["peer_jumi"]),
                    state=state_value,
                    created_at=float(raw.get("created_at", 0.0)),
                    expires_at=None if expires is None else float(expires),
                    updated_at=float(raw.get("updated_at", 0.0)),
                    grant_present=raw.get("grant_present"),
                    space_entry_id=int(raw.get("space_entry_id", 0)),
                    entry_ids=tuple(int(x) for x in raw.get("entry_ids", ())),
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("bad_flow_state") from exc
            if not run.flow_id or run.flow_id in runs:
                raise ValueError("bad_flow_state")
            if run.grant_present is not None and not isinstance(
                run.grant_present, bool
            ):
                raise ValueError("bad_flow_state")
            runs[run.flow_id] = run
        entry_owners = {}
        for fid, owners in raw_owners.items():
            if not isinstance(fid, str) or not isinstance(owners, dict):
                raise ValueError("bad_flow_state")
            converted = {}
            for eid, owner in owners.items():
                try:
                    converted[int(eid)] = str(owner)
                except (TypeError, ValueError) as exc:
                    raise ValueError("bad_flow_state") from exc
            entry_owners[fid] = converted
        audit = []
        for event in raw_audit:
            if not isinstance(event, dict):
                raise ValueError("bad_flow_state")
            audit.append(dict(event))
        mirror_grants: dict[str, str] = {}
        raw_mirror_grants = state.get("mirror_grants", {})
        if not isinstance(raw_mirror_grants, dict):
            raise ValueError("bad_flow_state")
        for remote, local in raw_mirror_grants.items():
            if not isinstance(remote, str) or not isinstance(local, str):
                raise ValueError("bad_flow_state")
            mirror_grants[remote] = local
        mirror_entries: dict[tuple[str, int], int] = {}
        raw_mirror_entries = state.get("mirror_entries", {})
        if not isinstance(raw_mirror_entries, dict):
            raise ValueError("bad_flow_state")
        for key, local in raw_mirror_entries.items():
            if not isinstance(key, str) or ":" not in key:
                raise ValueError("bad_flow_state")
            fid, _, eid_text = key.rpartition(":")
            try:
                mirror_entries[(fid, int(eid_text))] = int(local)
            except (TypeError, ValueError) as exc:
                raise ValueError("bad_flow_state") from exc
        flow = cls(ledger, memory_store, clock=clock, audit_cap=audit_cap)
        flow._runs = runs
        flow._entry_owners = entry_owners
        flow._mirror_grants = mirror_grants
        flow._mirror_entries = mirror_entries
        flow._seq = seq
        flow._audit_seq = audit_seq
        flow._audit = audit
        return flow

    def has_transport_surface(self) -> bool:
        """Explicit, testable statement: no transport lives here."""
        return False
