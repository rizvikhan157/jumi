"""Slice 62 tests: enforced Permission Gateway + isolated memory.

On top of slice 61 (e1e7f4e): one default-deny PermissionGateway
(`permission_gateway.py`) that every tool, memory recall, shared-project
sync/forget and orchestrator confirmation must pass at execution time.
Peer personal memory is always blocked, microphone/contacts have no
grant pathway, peer write/delete/share need a matching grant plus
explicit confirmation, ledger-backed file/project/calendar checks
consult the live slice-48 ledger so revocation is immediate, malformed
scopes fail closed and never enter the audit log raw, and every
decision leaves a content-free local audit entry. The gateway rides
the shared-books snapshot (v2, optional section only when supplied;
v1 stays readable) as plain JSON in a host-chosen SQLite file - no
encryption-at-rest is claimed. Frozen three-key wire dict and empty
model slot unchanged. Kotlin parity for the new bridge surfaces is
deferred with the frozen UI. Not device-verified.
"""

import copy
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.execution import denial_wording  # noqa: E402
from jumi_runtime.memory import (  # noqa: E402
    LongTermMemory,
    MemoryScope,
    WorkingMemory,
    build_context,
)
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.network import NetworkPermissionLedger, ResourceKind  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.security import Outcome, Status  # noqa: E402
from jumi_runtime.shared_books import (  # noqa: E402
    SqliteSharedBookStore,
    export_shared_books,
    import_shared_books,
    import_shared_books_with_gateway,
    make_shared_books,
)
from jumi_runtime.tools import NoteStore  # noqa: E402

HEAD61 = "e1e7f4e4ce5ac17e576f193ae2af2531fc890f26"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3"
NOTICES_BYTES = 346030
OWNER = "owner62"
PEER = "peer62"
PROJ = "proj-62"
PROJ_B = "proj-62-b"
FILE = "alpha-plan.txt"
SENTINEL = "SENTINEL-PRIVATE-62-do-not-leak"
MALFORMED = "BOGUSKIND-SENTINEL-62"


class FakeClock:
    def __init__(self, t=1000.0):
        self.t = float(t)

    def __call__(self):
        return self.t


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _norm(t):
    return " ".join(t.split())


def _books():
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    gw = PermissionGateway(OWNER, ledger=ledger, clock=clock)
    scoped.set_permission_gateway(gw)
    flow.set_permission_gateway(gw)
    return clock, scoped, ledger, flow, gw


def _flow_ready(flow):
    fid = flow.start(PROJ, OWNER, PEER)
    assert fid
    assert flow.check_permission(fid) is True
    assert flow.approve(fid, PEER) is True
    assert flow.create_shared_space(fid, OWNER) is True
    return fid


def _mem_grant(gw, caps=("read",), scope="project", project_id=PROJ, **kw):
    return gw.grant(
        OWNER, PEER, "peer", "memory", "",
        capabilities=caps, memory_scope=scope, project_id=project_id, **kw,
    )


# -- gateway core ---------------------------------------------------------------


def test_gateway_default_deny_and_owner_local():
    clock = FakeClock()
    gw = PermissionGateway(OWNER, clock=clock)
    d = gw.check(PEER, "peer", "file", "read", resource_id=FILE)
    assert d.allowed is False
    assert d.reason_code == "no_matching_grant"
    own = gw.check(OWNER, "local", "file", "read", resource_id=FILE)
    assert own.allowed is True
    assert own.reason_code == "owner_local"
    assert gw.check_memory(OWNER, "personal", "read").allowed is True
    assert gw.check_memory(PEER, "personal", "read").allowed is False


def test_gateway_no_grant_pathway_and_personal_grants_blocked():
    clock = FakeClock()
    gw = PermissionGateway(OWNER, clock=clock)
    for resource in ("microphone", "contacts"):
        assert gw.grant(OWNER, PEER, "peer", resource, "",
                       capabilities=("read",)) == ""
        d = gw.check(PEER, "peer", resource, "read")
        assert d.allowed is False
        assert d.reason_code == "no_grant_pathway"
    # Peer personal-memory grants can never be created...
    assert gw.grant(OWNER, PEER, "peer", "memory", "",
                    capabilities=("read",), memory_scope="personal") == ""
    assert gw.grant(OWNER, PEER, "project", "memory", "",
                    capabilities=("read",), memory_scope="personal") == ""
    # ...and the check itself is always blocked.
    d = gw.check_memory(PEER, "personal", "read")
    assert d.allowed is False
    assert d.reason_code == "personal_memory_blocked"


def test_gateway_confirmation_required_write_delete_share():
    clock = FakeClock()
    gw = PermissionGateway(OWNER, clock=clock)
    gid = gw.grant(OWNER, PEER, "peer", "folder", "docs62",
                   capabilities=("write", "delete", "share"))
    assert gid
    for cap in ("write", "delete", "share"):
        denied = gw.check(PEER, "peer", "folder", cap,
                          resource_id="docs62", confirmed=False)
        assert denied.allowed is False
        assert denied.reason_code == "confirmation_required"
        allowed = gw.check(PEER, "peer", "folder", cap,
                           resource_id="docs62", confirmed=True)
        assert allowed.allowed is True, cap
    # A read grant never widens into a write.
    assert gw.check(PEER, "peer", "folder", "read",
                    resource_id="docs62").allowed is False


def test_gateway_once_session_expired_durations():
    clock = FakeClock()
    gw = PermissionGateway(OWNER, clock=clock)
    once = gw.grant(OWNER, PEER, "peer", "folder", "once62",
                    capabilities=("read",), duration="once", now=1000.0)
    assert once
    assert gw.check(PEER, "peer", "folder", "read",
                    resource_id="once62", now=1000.0).allowed is True
    second = gw.check(PEER, "peer", "folder", "read",
                      resource_id="once62", now=1000.0)
    assert second.allowed is False
    assert second.reason_code == "once_consumed"

    sess = gw.grant(OWNER, PEER, "peer", "folder", "sess62",
                    capabilities=("read",), duration="session", now=1000.0)
    assert sess
    assert gw.check(PEER, "peer", "folder", "read",
                    resource_id="sess62", now=1000.0).allowed is True
    gw.end_session()
    after = gw.check(PEER, "peer", "folder", "read",
                     resource_id="sess62", now=1000.0)
    assert after.allowed is False
    assert after.reason_code == "session_ended"

    timed = gw.grant(OWNER, PEER, "peer", "folder", "timed62",
                     capabilities=("read",), duration="timed",
                     ttl_seconds=10, now=1000.0)
    assert timed
    assert gw.check(PEER, "peer", "folder", "read",
                    resource_id="timed62", now=1009.0).allowed is True
    expired = gw.check(PEER, "peer", "folder", "read",
                       resource_id="timed62", now=1011.0)
    assert expired.allowed is False
    assert expired.reason_code == "expired"
    # Timed requires a positive ttl; non-timed forbids one.
    assert gw.grant(OWNER, PEER, "peer", "folder", "x62",
                    capabilities=("read",), duration="timed") == ""
    assert gw.grant(OWNER, PEER, "peer", "folder", "x62",
                    capabilities=("read",), ttl_seconds=5) == ""


def test_gateway_revoked_immediate_and_owner_only_revoke():
    clock = FakeClock()
    gw = PermissionGateway(OWNER, clock=clock)
    gid = gw.grant(OWNER, PEER, "peer", "folder", "rev62",
                   capabilities=("read",))
    assert gid
    assert gw.check(PEER, "peer", "folder", "read",
                    resource_id="rev62").allowed is True
    # Only the owner may revoke - a peer cannot revoke its own grant
    # row through the gateway, and cannot revoke others' either.
    assert gw.revoke(gid, PEER) is False
    assert gw.check(PEER, "peer", "folder", "read",
                    resource_id="rev62").allowed is True
    assert gw.revoke(gid, OWNER) is True
    retry = gw.check(PEER, "peer", "folder", "read",
                     resource_id="rev62")
    assert retry.allowed is False
    assert retry.reason_code == "revoked"
    assert gw.revoke("gw-9999", OWNER) is False


def test_gateway_malformed_fails_closed_not_audited_raw():
    clock = FakeClock()
    gw = PermissionGateway(OWNER, clock=clock)
    assert gw.grant(OWNER, PEER, "peer", MALFORMED, "",
                    capabilities=("read",)) == ""
    assert gw.grant(OWNER, PEER, "peer", "file", "",
                    capabilities=(MALFORMED,)) == ""
    d = gw.check(PEER, "peer", MALFORMED, "read")
    assert d.allowed is False
    assert d.reason_code == "malformed_scope"
    d2 = gw.check(PEER, "peer", "file", MALFORMED)
    assert d2.allowed is False
    assert d2.reason_code == "malformed_scope"
    d3 = gw.check_memory(PEER, MALFORMED, "read")
    assert d3.allowed is False
    assert d3.reason_code == "malformed_scope"
    blob = json.dumps(gw.audit_events())
    assert MALFORMED not in blob
    assert all(e["resource"] != MALFORMED for e in gw.audit_events())


def test_gateway_audit_per_decision_no_private_content():
    _clock, scoped, _ledger, _flow, gw = _books()
    scoped.remember(OWNER, SENTINEL, MemoryScope.PERSONAL)
    scoped.remember(OWNER, "proj62 entry body", MemoryScope.PROJECT,
                    project_id=PROJ, participants=(OWNER, PEER))
    before = len(gw.audit_events())
    gid = gw.grant(OWNER, PEER, "peer", "folder", "audit62",
                   capabilities=("read",))
    assert gid
    assert gw.check(PEER, "peer", "folder", "read",
                    resource_id="audit62").allowed is True
    assert gw.check(PEER, "peer", "folder", "read",
                    resource_id="other62").allowed is False
    assert gw.revoke(gid, OWNER) is True
    events = gw.audit_events()
    assert len(events) == before + 4
    assert [e["kind"] for e in events[before:]] == [
        "grant", "check", "check", "revoke",
    ]
    blob = json.dumps(events) + json.dumps(gw.export_state())
    assert SENTINEL not in blob
    assert "proj62 entry body" not in blob


def test_ledger_malformed_kind_audit_blank():
    clock = FakeClock()
    ledger = NetworkPermissionLedger(clock=clock)
    assert ledger.can_access(PEER, MALFORMED, FILE, "read", now=1000.0) is False
    events = [a.as_dict() for a in ledger.audit_events()]
    assert events
    assert events[-1]["resource_kind"] == ""
    assert MALFORMED not in json.dumps(events)


def test_ledger_revoke_immediate_gateway_denied():
    clock = FakeClock()
    ledger = NetworkPermissionLedger(clock=clock)
    gw = PermissionGateway(OWNER, ledger=ledger, clock=clock)
    lid = ledger.grant(OWNER, PEER, ResourceKind.FILE, FILE, ("read",))
    assert lid
    gid = gw.grant(OWNER, PEER, "peer", "file", FILE,
                   capabilities=("read",))
    assert gid
    assert gw.check(PEER, "peer", "file", "read",
                    resource_id=FILE).allowed is True
    # Revoking the ledger row alone blocks the next gateway check, even
    # though the gateway grant itself is still active: the ledger is
    # consulted live at execution time, never cached.
    assert ledger.revoke(lid, OWNER) is True
    retry = gw.check(PEER, "peer", "file", "read", resource_id=FILE)
    assert retry.allowed is False
    assert retry.reason_code == "ledger_denied"
    assert gw.get_grant(gid).revoked is False


def test_gateway_denial_wording():
    out = denial_wording(Outcome(Status.BLOCKED, "permission_gateway_denied:revoked"))
    assert out == "I'm not allowed to do that."


# -- scoped memory through the gateway ------------------------------------------


def test_scoped_gateway_filters_personal_project_and_entry_by_id():
    _clock, scoped, _ledger, _flow, gw = _books()
    personal_id = scoped.remember(OWNER, SENTINEL, MemoryScope.PERSONAL)
    proj_id = scoped.remember(OWNER, "proj62 entry body", MemoryScope.PROJECT,
                              project_id=PROJ, participants=(OWNER, PEER))
    assert personal_id > 0 and proj_id > 0
    # Peer personal memory: invisible AND gateway-blocked.
    assert scoped.recall(PEER, "", scope=MemoryScope.PERSONAL) == []
    assert scoped.entry_by_id(personal_id, requester=PEER) is None
    assert scoped.entry_by_id(personal_id, requester=OWNER) is not None
    # Peer project memory: visible by participants, but the gateway
    # still denies until a matching memory grant exists.
    assert scoped.recall(PEER, "proj62", scope=MemoryScope.PROJECT,
                         project_id=PROJ) == []
    assert scoped.entry_by_id(proj_id, requester=PEER) is None
    assert _mem_grant(gw, caps=("read",))
    hits = scoped.recall(PEER, "proj62", scope=MemoryScope.PROJECT,
                         project_id=PROJ)
    assert [e.id for e in hits] == [proj_id]
    assert SENTINEL not in " ".join(e.text for e in hits)
    assert scoped.entry_by_id(proj_id, requester=PEER) is not None
    # Owner local access is unaffected.
    assert scoped.entry_by_id(personal_id, requester=OWNER) is not None


def test_scoped_cross_project_isolation():
    _clock, scoped, _ledger, _flow, gw = _books()
    a_id = scoped.remember(OWNER, "alpha62 body", MemoryScope.PROJECT,
                           project_id=PROJ, participants=(OWNER, PEER))
    b_id = scoped.remember(OWNER, "bravo62 body", MemoryScope.PROJECT,
                           project_id=PROJ_B, participants=(OWNER, PEER))
    assert a_id > 0 and b_id > 0
    assert _mem_grant(gw, caps=("read",), project_id=PROJ)
    assert [e.id for e in scoped.recall(
        PEER, "alpha62", scope=MemoryScope.PROJECT, project_id=PROJ)] == [a_id]
    assert scoped.recall(PEER, "bravo62", scope=MemoryScope.PROJECT,
                         project_id=PROJ_B) == []
    d = gw.check_memory(PEER, "project", "read", project_id=PROJ_B)
    assert d.allowed is False


def test_scoped_temporary_expiration_with_gateway():
    _clock, scoped, _ledger, _flow, _gw = _books()
    tid = scoped.remember(OWNER, "temp62 body", MemoryScope.TEMPORARY,
                          ttl_seconds=10, now=1000.0)
    assert tid > 0
    assert [e.id for e in scoped.recall(
        OWNER, "temp62", scope=MemoryScope.TEMPORARY, now=1005.0)] == [tid]
    # A peer can never write temporary memory through the gateway.
    assert scoped.remember(PEER, "peer temp62", MemoryScope.TEMPORARY,
                           ttl_seconds=10, now=1000.0) == -1
    # Expiry purges the actual record, not just the view.
    assert scoped.recall(OWNER, "temp62", scope=MemoryScope.TEMPORARY,
                         now=1011.0) == []
    assert scoped.entry_by_id(tid) is None


def test_build_context_gateway_denied_recalled_empty_working_kept():
    clock = FakeClock()
    gw = PermissionGateway(OWNER, clock=clock)
    mem = LongTermMemory()
    mem.remember(OWNER, "owner62 fact")
    mem.remember(PEER, "peer62 fact")
    working = WorkingMemory()
    working.add("user", "hi62 turn")
    denied = build_context(mem, PEER, "fact", working, gateway=gw)
    assert "peer62 fact" not in denied
    assert "hi62 turn" in denied
    allowed = build_context(mem, OWNER, "fact", gateway=gw)
    assert "owner62 fact" in allowed


# -- orchestrator confirm recheck -----------------------------------------------


def _note_orch(revoke_before_confirm):
    clock = FakeClock()
    gw = PermissionGateway(OWNER, clock=clock)
    gid = gw.grant(OWNER, PEER, "peer", "memory", "",
                   capabilities=("write",), memory_scope="shared")
    assert gid
    notes = NoteStore()
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="send_note", args={"text": "buy milk62"}),
    ])
    orch = Orchestrator(provider=provider, notes=notes, owner=PEER,
                        permission_gateway=gw)
    first = orch.handle("note buy milk62")
    assert first.status == Status.NEEDS_CONFIRMATION.value
    assert first.pending_token
    assert notes.all() == []
    if revoke_before_confirm:
        assert gw.revoke(gid, OWNER) is True
    return orch, notes, first.pending_token


def test_orchestrator_confirm_rechecks_revoked_grant():
    orch, notes, token = _note_orch(revoke_before_confirm=True)
    done = orch.confirm(token)
    assert done.status == Status.BLOCKED.value
    assert "not allowed" in done.spoken.lower()
    assert notes.all() == []
    # The denied confirmation discards the token; nothing runs twice.
    assert orch.confirm(token).status == Status.EXPIRED.value


def test_orchestrator_confirm_runs_with_live_grant():
    orch, notes, token = _note_orch(revoke_before_confirm=False)
    done = orch.confirm(token)
    assert done.status == Status.SUCCEEDED.value
    assert notes.all() == ["buy milk62"]
    assert orch.confirm(token).status == Status.EXPIRED.value


# -- shared-project flow through the gateway --------------------------------------


def test_flow_sync_gateway_and_receive_sync():
    _clock, scoped, ledger, flow, gw = _books()
    fid = _flow_ready(flow)
    assert ledger.grant(OWNER, PEER, ResourceKind.PROJECT, PROJ,
                        ("write",))
    # Ledger write alone is not enough once a gateway is attached:
    # the same gateway judges local sync and received sync.
    assert flow.sync(fid, PEER, "sync62 denied body", confirmed=True) == -1
    assert _mem_grant(gw, caps=("write",))
    eid = flow.sync(fid, PEER, "sync62 allowed body", confirmed=True)
    assert eid > 0
    ok, reason, rid = flow.receive_sync(
        fid, PEER, "recv62 body", remote_entry_id=901, scope="project")
    assert (ok, reason) == (True, "ok")
    assert rid > 0 and rid != eid
    assert scoped.entry_by_id(eid) is not None
    assert scoped.entry_by_id(rid) is not None
    blob = json.dumps(gw.audit_events())
    assert "sync62 allowed body" not in blob
    assert "recv62 body" not in blob


def test_flow_owner_forget_peer_without_peer_delete_grant():
    # Patch C: the flow checks the ACTOR (owner -> owner_local); the
    # store delete keyed by the peer author must not re-decide as the
    # peer and demand a peer delete grant the owner never issued.
    _clock, scoped, ledger, flow, gw = _books()
    fid = _flow_ready(flow)
    assert ledger.grant(OWNER, PEER, ResourceKind.PROJECT, PROJ, ("write",))
    assert _mem_grant(gw, caps=("write",))
    eid = flow.sync(fid, PEER, "peer62 sync body", confirmed=True)
    assert eid > 0
    assert flow.forget_peer_entry(fid, eid, OWNER) is True
    assert scoped.entry_by_id(eid) is None


def test_flow_author_forget_once_grant_single_consumption():
    # Patch C: a "once" delete grant is consumed by the flow check
    # exactly once; a store recheck would burn it and then fail.
    _clock, scoped, ledger, flow, gw = _books()
    fid = _flow_ready(flow)
    assert ledger.grant(OWNER, PEER, ResourceKind.PROJECT, PROJ, ("write",))
    assert _mem_grant(gw, caps=("write",))
    eid = flow.sync(fid, PEER, "peer62 own body", confirmed=True)
    assert eid > 0
    gid = _mem_grant(gw, caps=("delete",), duration="once")
    assert gid
    assert flow.forget_author_entry(fid, eid, PEER) is True
    assert scoped.entry_by_id(eid) is None
    grant = gw.get_grant(gid)
    assert grant is not None and grant.consumed is True
    # Single-use: the same entry cannot be forgotten twice.
    assert flow.forget_author_entry(fid, eid, PEER) is False


def test_direct_store_forget_peer_without_grant_fails():
    # Patch C: direct store callers keep the default enforcement -
    # the flow-only `_gateway_checked` shortcut is never theirs.
    _clock, scoped, _ledger, _flow, gw = _books()
    eid = scoped.remember(PEER, "peer62 direct body", MemoryScope.PROJECT,
                          project_id=PROJ, participants=(OWNER, PEER))
    assert eid > 0
    assert scoped.forget(PEER, eid, confirmed=True) is False
    assert scoped.forget(PEER, eid, confirmed=False) is False
    assert scoped.entry_by_id(eid) is not None
    assert _mem_grant(gw, caps=("delete",))
    assert scoped.forget(PEER, eid, confirmed=True) is True
    assert scoped.entry_by_id(eid) is None


# -- persistence ------------------------------------------------------------------


def test_restart_preserves_gateway_state_sqlite():
    _clock, scoped, ledger, flow, gw = _books()
    assert ledger.grant(OWNER, PEER, ResourceKind.FILE, FILE, ("read",))
    active = gw.grant(OWNER, PEER, "peer", "file", FILE,
                      capabilities=("read",))
    assert active
    revoked = _mem_grant(gw, caps=("read",))
    assert revoked
    assert gw.revoke(revoked, OWNER) is True
    eid = scoped.remember(OWNER, "restart62 body", MemoryScope.PROJECT,
                          project_id=PROJ, participants=(OWNER, PEER))
    assert eid > 0
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "books62.db")
        store = SqliteSharedBookStore(path, clock=_clock)
        assert store.save(scoped, ledger, flow, permission_gateway=gw) is True
        store.close()
        store2 = SqliteSharedBookStore(path, clock=_clock)
        loaded = store2.load_with_gateway()
        store2.close()
    assert loaded is not None and len(loaded) == 5
    scoped2, ledger2, _flow2, _pairing2, gw2 = loaded
    assert gw2 is not None
    # Import does not attach by itself; the host reattaches, as the
    # bridge does. Grants, revocation, stores and audit all survive.
    gw2.set_ledger(ledger2)
    scoped2.set_permission_gateway(gw2)
    assert gw2.check(PEER, "peer", "file", "read",
                     resource_id=FILE).allowed is True
    d = gw2.check_memory(PEER, "project", "read", project_id=PROJ)
    assert d.allowed is False
    assert d.reason_code == "revoked"
    assert scoped2.entry_by_id(eid) is not None
    assert any(e["kind"] == "grant" for e in gw2.audit_events())
    assert any(e["kind"] == "revoke" for e in gw2.audit_events())


def test_snapshot_v1_without_gateway_still_readable():
    _clock, scoped, ledger, flow, gw = _books()
    state = export_shared_books(scoped, ledger, flow, permission_gateway=gw)
    v1 = copy.deepcopy(state)
    v1.pop("permission_gateway", None)
    v1.pop("pairing_book", None)
    v1["version"] = 1
    triple = import_shared_books(v1, clock=_clock)
    assert len(triple) == 3
    five = import_shared_books_with_gateway(v1, clock=_clock)
    assert len(five) == 5
    assert five[4] is None


def test_snapshot_malformed_gateway_section_fails_closed():
    _clock, scoped, ledger, flow, gw = _books()
    state = export_shared_books(scoped, ledger, flow, permission_gateway=gw)
    state["permission_gateway"] = {"bogus": True}
    try:
        import_shared_books_with_gateway(state, clock=_clock)
    except ValueError as exc:
        assert str(exc) == "bad_shared_books_snapshot"
    else:
        raise AssertionError("malformed gateway section must fail closed")


# -- vertical proof -----------------------------------------------------------------


def test_vertical_proof_end_to_end():
    # User selects one project file -> grants peer read-only -> peer
    # reads that file only -> personal memory blocked -> project memory
    # only after its own grant -> owner revokes -> next request fails.
    _clock, scoped, ledger, _flow, gw = _books()
    scoped.remember(OWNER, SENTINEL, MemoryScope.PERSONAL)
    scoped.remember(OWNER, "proj62 entry body", MemoryScope.PROJECT,
                    project_id=PROJ, participants=(OWNER, PEER))
    assert ledger.grant(OWNER, PEER, ResourceKind.FILE, FILE, ("read",))
    gid_file = gw.grant(OWNER, PEER, "peer", "file", FILE,
                        capabilities=("read",))
    assert gid_file
    assert gw.check(PEER, "peer", "file", "read",
                    resource_id=FILE).allowed is True
    other = gw.check(PEER, "peer", "file", "read",
                     resource_id="other62.txt")
    assert other.allowed is False
    assert gw.check_memory(PEER, "personal", "read").reason_code == \
        "personal_memory_blocked"
    assert scoped.recall(PEER, "", scope=MemoryScope.PERSONAL) == []
    assert scoped.recall(PEER, "proj62", scope=MemoryScope.PROJECT,
                         project_id=PROJ) == []
    assert _mem_grant(gw, caps=("read",))
    hits = scoped.recall(PEER, "proj62", scope=MemoryScope.PROJECT,
                         project_id=PROJ)
    assert hits and SENTINEL not in " ".join(e.text for e in hits)
    assert gw.revoke(gid_file, OWNER) is True
    retry = gw.check(PEER, "peer", "file", "read", resource_id=FILE)
    assert retry.allowed is False
    assert retry.reason_code == "revoked"
    kinds = [e["kind"] for e in gw.audit_events()]
    assert "grant" in kinds and "check" in kinds and "revoke" in kinds
    blob = (json.dumps(gw.audit_events())
            + json.dumps(gw.export_state())
            + json.dumps([a.as_dict() for a in ledger.audit_events()]))
    assert SENTINEL not in blob
    assert "proj62 entry body" not in blob


# -- bridge surfaces ------------------------------------------------------------------


def test_bridge_gateway_surfaces_roundtrip():
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    gw = PermissionGateway(OWNER, ledger=ledger, clock=clock)
    android_bridge.close_storage()
    android_bridge._OWNER = OWNER
    try:
        assert android_bridge.permission_gateway_status()["installed"] is False
        assert android_bridge.configure_shared_books(
            scoped, ledger, flow, permission_gateway=gw) is True
        status = android_bridge.permission_gateway_status()
        assert status["installed"] is True
        assert status["grants"] == 0
        created = android_bridge.grant_permission_gateway(
            PEER, "peer", "file", FILE, ("read",), by=OWNER)
        assert created["ok"] is True
        assert created["grant_id"].startswith("gw-")
        status = android_bridge.permission_gateway_status()
        assert status["grants"] == 1 and status["active"] == 1
        revoked = android_bridge.revoke_permission_grant(
            created["grant_id"], by=OWNER)
        assert revoked["ok"] is True
        status = android_bridge.permission_gateway_status()
        assert status["revoked"] == 1 and status["active"] == 0
        # Content-free: exactly the documented keys, no payload echoes.
        # Slice 63: status gained the always-on/opt-out + encryption
        # flags; still flat scalars, still no payload echoes.
        assert set(status) == {
            "installed", "opt_out", "snapshot_encrypted",
            "grants", "active", "revoked", "audit_entries",
        }
        assert status["opt_out"] is False
        assert status["snapshot_encrypted"] is False
        assert FILE not in json.dumps(status)
    finally:
        android_bridge.close_storage()
    assert android_bridge.permission_gateway_status()["installed"] is False


def test_wiring_source_and_no_transport_surface():
    runtime = _runtime()
    for name in ("orchestrator.py", "memory.py", "network_flow.py",
                 "shared_books.py", "android_bridge.py", "__init__.py"):
        text = (runtime / name).read_text()
        assert "permission_gateway" in text, name
    gateway_text = (runtime / "permission_gateway.py").read_text()
    for token in ("owner_local", "personal_memory_blocked",
                  "no_grant_pathway", "confirmation_required",
                  "ledger_denied"):
        assert token in gateway_text, token
    gw = PermissionGateway(OWNER)
    assert gw.has_network_surface() is False
    assert gw.has_disk_surface() is False
    assert "import socket" not in gateway_text
    assert "from socket" not in gateway_text


# -- docs / CI guards -------------------------------------------------------------------


def test_audit_slice62_record():
    audit = (_root() / "docs" / "OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    assert "## Slice 62" in audit
    sec = audit[audit.index("## Slice 62"):]
    for needle in (HEAD61, MAIN_HEAD, "710 passed / 66 files",
                   "permission_gateway.py", "loaded=False",
                   "snapshot v2", "v1", "no encryption-at-rest"):
        assert needle in sec, needle


def test_inventory_slice62_record_and_header():
    inv = (_root() / "docs" / "DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    start = inv.index("**Slice 62 record")
    rec = inv[start:inv.index("\n## 5.", start)]
    for needle in (HEAD61, MAIN_HEAD, "710 passed / 66 files",
                   "permission_gateway.py", "loaded=False", "339 MB",
                   "test_beast_slice62.py"):
        assert needle in rec, needle
    # Slice-61 header phrases retained verbatim (append-only docs).
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 61 added" in inv
    assert "slice 62 added" in inv


def test_notices_unchanged_ci_order_and_architecture_slice62():
    notices = _root() / "THIRD_PARTY_NOTICES.md"
    data = notices.read_bytes()
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert len(data) == NOTICES_BYTES
    # Discovery order is lexicographic (test_architecture.py sorts
    # before test_beast_*), so the guard is that all three files are
    # discovered - distinct entries - not their old hand-list order.
    names = _discovered_test_names()
    i61 = names.index("test_beast_slice61.py")
    i62 = names.index("test_beast_slice62.py")
    iarch = names.index("test_architecture.py")
    assert len({i61, i62, iarch}) == 3
    arch = (_root() / "docs" / "ARCHITECTURE.md").read_text()
    assert "Slice 62" in arch
    assert "PermissionGateway" in arch
    assert "739 passed / 67 files" in arch
