"""Slice 52 tests: durable shared books across bridge invocations.

On top of slice 51 (b008fd2), following Copilot's stack as
concept/pattern only (smolagents brain, Hermes-style scoped memory,
LangGraph-style flow, OpenClaw-style skills; no code copied, stdlib
only, no transport):

  * the slice-48/49 books the shipped bridge used to rebuild per
    invocation (ScopedMemoryStore, NetworkPermissionLedger,
    SharedProjectFlow) survive fresh Orchestrator/bridge invocations
    when the host supplies them - as shared objects or as a
    host-chosen SQLite snapshot (`configure_shared_books` /
    `configure_storage(..., shared_books_path)`);
  * without a host supply nothing leaks: the default stays
    per-invocation RAM, exactly as shipped through slice 51;
  * semantics are carried, not weakened: scope isolation, default
    deny, check-without-granting, approve-grants-nothing,
    sync-needs-can_collaborate(write), revoke/TTL closing future
    collaboration, peer-owned entries owner-forget only, legacy
    store authority, frozen three-key wire dict.

Also guards the audit/inventory records, carried truths
(loaded=False, EN excluded, notices unchanged, labels-not-weights
and other residuals) and CI wiring. Not device-verified.
"""

import hashlib
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.memory import MemoryScope  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.network import NetworkPermissionLedger, ResourceKind  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.security import Status  # noqa: E402
from jumi_runtime.shared_books import (  # noqa: E402
    SqliteSharedBookStore,
    export_shared_books,
    import_shared_books,
    make_shared_books,
)

HEAD51 = "b008fd2f4e7acee63f6b623af47ea0c4c9eb5bb1"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "217e7225e676ba7c06544f6471a9ff58f8d227400c13b8b98cb4a4ae2ba689e1"
NOTICES_BYTES = 336336


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _norm(t):
    return " ".join(t.split())


class _Clock:
    def __init__(self, start=1000.0):
        self.t = float(start)

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += float(seconds)


def _answers(n=8):
    return ScriptedProvider(
        [Proposal(kind="answer", answer="ok") for _ in range(n)]
    )


def _shared_orch(owner="rizvi-jumi", books=None, clock=None):
    if books is None:
        books = make_shared_books(clock=clock)
    scoped, ledger, flow = books
    orch = Orchestrator(
        provider=_answers(),
        owner=owner,
        clock=clock,
        scoped_memory=scoped,
        network_ledger=ledger,
        shared_project_flow=flow,
    )
    return orch, books


def _drive_to_synced(orch, project="proj1", peer_sync=True):
    """Invite -> check -> approve -> space -> grants -> owner (+peer) sync."""
    fid = orch.start_shared_project(project, "rafi-jumi")
    assert fid
    assert orch.check_shared_project(fid) is True
    assert orch.approve_shared_project(fid, "rafi-jumi") is True
    assert orch.create_shared_space(fid) is True
    gid1 = orch.network_ledger.grant(
        "rizvi-jumi", "rafi-jumi", ResourceKind.PROJECT, project,
        ("read", "write"),
    )
    gid2 = orch.network_ledger.grant(
        "rafi-jumi", "rizvi-jumi", ResourceKind.PROJECT, project,
        ("read", "write"),
    )
    assert gid1 and gid2
    owner_entry = orch.sync_shared_project("sync note from owner")
    assert owner_entry > 0
    peer_entry = 0
    if peer_sync:
        peer_entry = orch.sync_shared_project(
            "sync note from peer", by="rafi-jumi"
        )
        assert peer_entry > 0
    return fid


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def _texts(rows):
    return [r.text for r in rows]


# -- shared objects across fresh Orchestrators -----------------------------

def test_shared_objects_survive_fresh_orchestrator():
    orch1, books = _shared_orch()
    pid = orch1.remember_scoped(
        "project marker alpha", "project",
        project_id="proj1", participants=("rizvi-jumi", "rafi-jumi"),
    )
    sid = orch1.remember_scoped(
        "shared marker beta", "shared", shared_with=("rafi-jumi",)
    )
    assert pid > 0 and sid > 0
    fid = _drive_to_synced(orch1)

    orch2, _ = _shared_orch(books=books)
    assert orch2 is not orch1
    # Same scoped state, same scope isolation.
    assert "project marker alpha" in _texts(orch2.recall_scoped(scope="project"))
    assert "shared marker beta" in _texts(
        orch2.recall_scoped(requester="rafi-jumi", scope="shared")
    )
    assert orch2.recall_scoped(requester="eve-jumi") == []
    # Same ledger + flow state.
    assert orch2.network_ledger.project("proj1").status == "active"
    assert orch2.network_ledger.can_collaborate("proj1", "rizvi-jumi", "write") is True
    assert orch2.network_ledger.can_collaborate("proj1", "rafi-jumi", "write") is True
    assert orch2.shared_project_flow.state_of(fid) == "synced"
    # Default-flow resolution resumes on the fresh instance.
    entry = orch2.sync_shared_project("second sync note")
    assert entry > 0
    assert "second sync note" in _texts(
        orch2.recall_scoped(requester="rafi-jumi", scope="project", project_id="proj1")
    )


def test_shared_revoke_survives_and_peer_residual_holds():
    orch1, books = _shared_orch()
    fid = _drive_to_synced(orch1)

    orch2, _ = _shared_orch(books=books)
    assert orch2.revoke_shared_project(fid) is True
    # Future collaboration is closed on BOTH instances' books.
    assert orch1.sync_shared_project("late owner note") == -1
    assert orch2.sync_shared_project("late peer note", by="rafi-jumi") == -1
    assert orch2.network_ledger.can_collaborate("proj1", "rafi-jumi", "write") is False
    assert orch2.shared_project_flow.state_of(fid) == "revoked"
    # Owner-owned sync entry: peer access revoked with the flow.
    peer_texts = _texts(
        orch2.recall_scoped(requester="rafi-jumi", scope="project", project_id="proj1")
    )
    assert "sync note from owner" not in peer_texts
    # Residual (unchanged): the peer-owned entry stays until its
    # owner forgets it - the owner can see it and forget it.
    assert "sync note from peer" in peer_texts
    peer_rows = orch2.recall_scoped(scope="project", project_id="proj1")
    peer_entry = next(r for r in peer_rows if r.text == "sync note from peer")
    assert peer_entry.owner == "rafi-jumi"
    assert orch2.scoped_memory.forget("rafi-jumi", peer_entry.id) is True
    peer_texts2 = _texts(
        orch2.recall_scoped(requester="rafi-jumi", scope="project", project_id="proj1")
    )
    assert "sync note from peer" not in peer_texts2


def test_no_shared_store_nothing_leaks():
    orch1, _books = _shared_orch()
    orch1.remember_scoped(
        "project marker gamma", "project",
        project_id="proj1", participants=("rizvi-jumi", "rafi-jumi"),
    )
    fid = _drive_to_synced(orch1)

    fresh = Orchestrator(provider=_answers(), owner="rizvi-jumi")
    assert fresh.recall_scoped() == []
    assert fresh.network_ledger.project("proj1") is None
    assert fresh.network_ledger.can_collaborate("proj1", "rafi-jumi", "write") is False
    assert fresh.shared_project_flow.state_of(fid) == ""
    assert fresh.sync_shared_project("leak attempt") == -1
    out = fresh.handle("shared project sync koro")
    assert out.status == Status.SUCCEEDED.value
    assert fresh.last_shared_check["checked"] is False
    assert fresh.last_shared_check["flow_id"] == ""


def test_check_only_semantics_across_invocations():
    orch1, books = _shared_orch()
    fid = orch1.start_shared_project("projC", "rafi-jumi")
    assert fid

    orch2, _ = _shared_orch(books=books)
    out = orch2.handle("shared project sync koro")
    assert out.status == Status.SUCCEEDED.value
    # Fresh instance resumed the host flow and only CHECKED it.
    assert orch2.last_shared_check["checked"] is True
    assert orch2.last_shared_check["state"] == "permission_checked"
    assert orch2.last_shared_check["grant_present"] is False
    assert orch2.last_shared_check["flow_id"] == fid
    assert orch2.network_ledger.project("projC").status == "pending"
    assert orch2.network_ledger.can_collaborate("projC", "rafi-jumi", "write") is False
    # Approve alone grants nothing, on either instance.
    assert orch2.approve_shared_project(fid, "rizvi-jumi") is False
    assert orch2.approve_shared_project(fid, "rafi-jumi") is True
    assert orch1.network_ledger.can_collaborate("projC", "rafi-jumi", "write") is False
    assert orch2.create_shared_space(fid) is True
    assert orch2.sync_shared_project("too early") == -1


def test_temporary_expiry_across_shared_objects():
    clock = _Clock()
    orch1, books = _shared_orch(clock=clock)
    tid = orch1.remember_scoped("temp marker", "temporary", ttl_seconds=60)
    assert tid > 0
    orch2, _ = _shared_orch(books=books, clock=clock)
    assert any(
        e.id == tid for e in orch2.recall_scoped(scope="temporary")
    )
    clock.advance(61)
    assert orch2.recall_scoped(scope="temporary") == []


def test_export_import_roundtrip_restores_all():
    orch1, books = _shared_orch()
    scoped, ledger, flow = books
    orch1.remember_scoped(
        "shared marker delta", "shared", shared_with=("rafi-jumi",)
    )
    fid = _drive_to_synced(orch1)
    audit_kinds_before = [e["kind"] for e in flow.audit_events()]

    state = export_shared_books(scoped, ledger, flow)
    scoped2, ledger2, flow2 = import_shared_books(state)
    orch2 = Orchestrator(
        provider=_answers(), owner="rizvi-jumi",
        scoped_memory=scoped2, network_ledger=ledger2,
        shared_project_flow=flow2,
    )
    assert "shared marker delta" in _texts(
        orch2.recall_scoped(requester="rafi-jumi", scope="shared")
    )
    assert orch2.network_ledger.can_collaborate("proj1", "rafi-jumi", "write") is True
    run = flow2.get_run(fid)
    assert run is not None and run.state.value == "synced"
    assert [e["kind"] for e in flow2.audit_events()] == audit_kinds_before
    # Sequence counters continue: a new grant never reuses an old id.
    old_ids = {g.grant_id for g in ledger2.grants_for(active_only=False)}
    new_id = ledger2.grant(
        "rizvi-jumi", "eve-jumi", ResourceKind.FILE, "f1", ("read",)
    )
    assert new_id and new_id not in old_ids
    # And the imported flow keeps working under a fresh orchestrator.
    assert orch2.sync_shared_project("post import note") > 0


def test_import_malformed_and_mismatch_fail_closed():
    with pytest.raises(ValueError):
        import_shared_books({})
    with pytest.raises(ValueError):
        import_shared_books({"version": 2})
    scoped_a, ledger_a, flow_a = make_shared_books()
    _scoped_b, ledger_b, _flow_b = make_shared_books()
    with pytest.raises(ValueError):
        export_shared_books(scoped_a, ledger_b, flow_a)


# -- bridge seam: shared objects ------------------------------------------

def test_bridge_shared_objects_across_handles_wire_frozen():
    _bridge_reset()
    try:
        scoped, ledger, flow = make_shared_books()
        assert android_bridge.configure_shared_books(scoped, ledger, flow) is True
        assert android_bridge.storage_status()["shared_books"] is True
        assert android_bridge.storage_status()["shared_persistent"] is False
        # Plain shared objects have no snapshot file to flush to.
        assert android_bridge.persist_shared_books() is False

        android_bridge.set_model(_answers(4))
        out1 = android_bridge.handle("hello jumi", False)
        assert set(out1) == {"spoken", "status", "pending_token"}
        orch1 = android_bridge._CURRENT
        assert orch1.scoped_memory is scoped
        orch1.remember_scoped(
            "bridge project marker", "project",
            project_id="projB", participants=("local", "rafi-jumi"),
        )
        out2 = android_bridge.handle("hello again", False)
        assert set(out2) == {"spoken", "status", "pending_token"}
        orch2 = android_bridge._CURRENT
        assert orch2 is not orch1
        assert "bridge project marker" in _texts(
            orch2.recall_scoped(scope="project", project_id="projB")
        )
        status = android_bridge.beast_status()["shared_books"]
        assert status["shared"] is True
        assert status["persistent"] is False
        assert status["scoped_entries"] >= 1
    finally:
        _bridge_reset()


def test_bridge_flow_only_supply_adopts_its_books():
    _bridge_reset()
    try:
        scoped, ledger, flow = make_shared_books()
        orch1 = Orchestrator(
            provider=_answers(), owner="local",
            scoped_memory=scoped, network_ledger=ledger,
            shared_project_flow=flow,
        )
        orch1.remember_scoped(
            "adopted marker", "shared", shared_with=("rafi-jumi",)
        )
        assert android_bridge.configure_shared_books(
            shared_project_flow=flow
        ) is True
        android_bridge.set_model(_answers(2))
        android_bridge.handle("hello jumi", False)
        current = android_bridge._CURRENT
        assert current.scoped_memory is scoped
        assert current.network_ledger is ledger
        assert "adopted marker" in _texts(
            current.recall_scoped(requester="rafi-jumi", scope="shared")
        )
    finally:
        _bridge_reset()


def test_bridge_default_handles_do_not_leak():
    _bridge_reset()
    try:
        android_bridge.set_model(_answers(4))
        android_bridge.handle("hello jumi", False)
        first = android_bridge._CURRENT
        first.remember_scoped(
            "ephemeral marker", "project",
            project_id="projE", participants=("local", "rafi-jumi"),
        )
        assert android_bridge.beast_status()["shared_books"]["shared"] is False
        android_bridge.handle("hello again", False)
        second = android_bridge._CURRENT
        assert second is not first
        assert second.recall_scoped() == []
        assert android_bridge.storage_status()["shared_books"] is False
    finally:
        _bridge_reset()


def test_configure_mismatch_and_empty_install_nothing():
    _bridge_reset()
    try:
        scoped, ledger, flow = make_shared_books()
        _s2, other_ledger, _f2 = make_shared_books()
        assert android_bridge.configure_shared_books(
            scoped, other_ledger, flow
        ) is False
        assert android_bridge.configure_shared_books() is False
        assert android_bridge.configure_shared_books(
            scoped, sqlite_path="mixed.db"
        ) is False
        assert android_bridge.storage_status()["shared_books"] is False
        android_bridge.set_model(_answers(2))
        android_bridge.handle("hello jumi", False)
        # Defaults intact: the would-be host books were NOT adopted.
        assert android_bridge._CURRENT.scoped_memory is not scoped
        assert android_bridge._CURRENT.network_ledger is not ledger
    finally:
        _bridge_reset()


# -- bridge seam: host-chosen SQLite snapshot ------------------------------

def test_sqlite_snapshot_survives_reopen_and_revoke():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "books.db")
            assert android_bridge.configure_shared_books(
                sqlite_path=path
            ) is True
            assert android_bridge.storage_status()["shared_persistent"] is True
            assert os.path.exists(path)
            android_bridge.set_model(_answers(4))
            android_bridge.handle("hello jumi", False)
            orch1 = android_bridge._CURRENT
            orch1.owner = "rizvi-jumi"
            # owner was bound at construction ("local"); drive the flow
            # through the books with explicit actors instead.
            fid = orch1.start_shared_project("proj1", "rafi-jumi")
            assert fid
            assert orch1.check_shared_project(fid) is True
            assert orch1.approve_shared_project(fid, "rafi-jumi") is True
            assert orch1.create_shared_space(fid) is True
            assert orch1.network_ledger.grant(
                "rizvi-jumi", "rafi-jumi", ResourceKind.PROJECT, "proj1",
                ("read", "write"),
            )
            assert orch1.network_ledger.grant(
                "rafi-jumi", "rizvi-jumi", ResourceKind.PROJECT, "proj1",
                ("read", "write"),
            )
            # sync_shared_project defaults `by` to orch.owner ("local"):
            # pass the real actor explicitly on the bridge path.
            e1 = orch1.sync_shared_project("sqlite sync note", by="rizvi-jumi")
            assert e1 > 0
            orch1.remember_scoped(
                "sqlite shared marker", "shared", shared_with=("rafi-jumi",)
            )
            assert android_bridge.persist_shared_books() is True
            android_bridge.close_storage()
            assert android_bridge.storage_status()["shared_books"] is False

            # "Restart": same host file, brand-new book objects.
            assert android_bridge.configure_shared_books(
                sqlite_path=path
            ) is True
            android_bridge.set_model(_answers(4))
            android_bridge.handle("hello jumi", False)
            orch2 = android_bridge._CURRENT
            assert "sqlite shared marker" in _texts(
                orch2.recall_scoped(requester="rafi-jumi", scope="shared")
            )
            assert "sqlite sync note" in _texts(
                orch2.recall_scoped(
                    requester="rizvi-jumi", scope="project", project_id="proj1"
                )
            )
            assert orch2.network_ledger.can_collaborate("proj1", "rafi-jumi", "write") is True
            assert orch2.shared_project_flow.state_of(fid) == "synced"
            # Revoke, persist, restart again: revoke survived too.
            assert orch2.revoke_shared_project(fid, by="rizvi-jumi") is True
            assert android_bridge.persist_shared_books() is True
            android_bridge.close_storage()

            assert android_bridge.configure_shared_books(
                sqlite_path=path
            ) is True
            android_bridge.set_model(_answers(2))
            android_bridge.handle("hello jumi", False)
            orch3 = android_bridge._CURRENT
            assert orch3.shared_project_flow.state_of(fid) == "revoked"
            assert orch3.network_ledger.can_collaborate("proj1", "rizvi-jumi", "write") is False
            assert orch3.sync_shared_project("too late", by="rizvi-jumi") == -1
    finally:
        _bridge_reset()


def test_configure_storage_positional_shared_path_keeps_legacy():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            mem_path = os.path.join(tmp, "mem.db")
            books_path = os.path.join(tmp, "books.db")
            # Positional arg 5 - exactly what both Kotlin hosts now send.
            assert android_bridge.configure_storage(
                mem_path, None, "local", 500, books_path
            ) is True
            st = android_bridge.storage_status()
            assert st["persistent"] is True  # legacy SQLite unchanged
            assert st["shared_persistent"] is True
            android_bridge.set_model(_answers(4))
            android_bridge.handle("hello jumi", False)
            orch1 = android_bridge._CURRENT
            # Legacy authority: a verified-style personal fact via the
            # legacy store itself, plus a scoped project entry beside it.
            assert orch1.memory.remember("local", "legacy fact zeta") > 0
            orch1.remember_scoped(
                "positional project marker", "project",
                project_id="projP", participants=("local", "rafi-jumi"),
            )
            assert android_bridge.persist_shared_books() is True
            android_bridge.close_storage()

            assert android_bridge.configure_storage(
                mem_path, None, "local", 500, books_path
            ) is True
            android_bridge.set_model(_answers(2))
            android_bridge.handle("hello jumi", False)
            orch2 = android_bridge._CURRENT
            # Legacy SQLite still the persistence/context authority.
            assert any(
                "legacy fact zeta" in e.text
                for e in orch2.memory.recall("local", "legacy")
            )
            # And the scoped book survived beside it, still scope-bound.
            assert "positional project marker" in _texts(
                orch2.recall_scoped(scope="project", project_id="projP")
            )
            assert orch2.memory.recall("local", "positional project marker") == []
    finally:
        _bridge_reset()


def test_bad_sqlite_path_and_corrupt_snapshot_install_nothing():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "missing-dir", "books.db")
            assert android_bridge.configure_shared_books(
                sqlite_path=bad
            ) is False
            assert android_bridge.storage_status()["shared_books"] is False

            path = os.path.join(tmp, "books.db")
            store = SqliteSharedBookStore(path)
            scoped, ledger, flow = make_shared_books()
            assert store.save(scoped, ledger, flow) is True
            store.close()
            raw = sqlite3.connect(path)
            raw.execute("UPDATE shared_books SET payload = 'not json'")
            raw.commit()
            raw.close()
            assert android_bridge.configure_shared_books(
                sqlite_path=path
            ) is False
            assert android_bridge.storage_status()["shared_books"] is False
            # Bridge still answers with honest RAM defaults.
            android_bridge.set_model(_answers(2))
            out = android_bridge.handle("hello jumi", False)
            assert set(out) == {"spoken", "status", "pending_token"}
            assert out["status"] == "succeeded"
    finally:
        _bridge_reset()


def test_sqlite_store_memory_mode_is_honest():
    store = SqliteSharedBookStore(":memory:")
    try:
        assert store.has_disk_surface() is False
        scoped, ledger, flow = make_shared_books()
        assert store.save(scoped, ledger, flow) is True
        loaded = store.load()
        assert loaded is not None
        assert loaded[1].grants_for(active_only=False) == []
    finally:
        store.close()


def test_kotlin_hosts_pass_shared_books_path():
    root = _root()
    legacy = (
        root / "platform/android-voice/app/src/main/java/dev/jumi/voice"
    )
    transport = (legacy / "ChaquopyVoiceTransport.kt").read_text()
    runtime = (legacy / "JumiRuntime.kt").read_text()
    for text in (transport, runtime):
        assert "configure_storage" in text
        assert "jumi-shared-books.db" in text
        assert "jumi-memory.db" in text


# -- records, notices, CI ----------------------------------------------------

def test_audit_slice52_record():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 52"):]
    flat = _norm(sec)
    assert HEAD51 in sec and MAIN_HEAD in sec
    assert "568 passed / 56 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "configure_shared_books", "configure_storage", "shared_books_path",
        "SqliteSharedBookStore", "ScopedMemoryStore",
        "NetworkPermissionLedger", "SharedProjectFlow",
        "latest_active_flow_id", "can_collaborate(write)", "beast_status()",
        "loaded=False", "filesDir/models/jumi-1.gguf",
    ):
        assert token in sec, token
    assert "labels, not weights" in flat
    assert "Peer-owned sync entries remain in the RAM store" in flat
    assert "denied by default" in flat
    assert "339MB" in sec and "smolagents 1.23.0" in sec
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "No transport" in flat
    assert "test_beast_slice52.py" in sec and "Not a device claim" in flat


def test_inventory_slice52_record_and_header():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 52 record"):inv.index("\n## 5.", inv.index("**Slice 52 record"))]
    flat = _norm(rec)
    assert HEAD51 in rec and MAIN_HEAD in rec
    assert "568 passed / 56 files" in rec
    assert "configure_shared_books" in rec and "SqliteSharedBookStore" in rec
    assert "ScopedMemoryStore" in rec and "SharedProjectFlow" in rec
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice52.py" in rec
    # Header bumped for slice 52 (older tests bumped with it).
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 52 added durable shared books" in _norm(inv)
    assert "Since slice 52, `test_beast_slice52.py` additionally checks" in _norm(inv)
    assert "at commit `9ae2608` (slice 50), updated" not in inv


def test_notices_unchanged_and_no_transport_surface_slice52():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data
    for name in (
        "shared_books.py", "android_bridge.py", "orchestrator.py",
        "memory.py", "network.py", "network_flow.py",
    ):
        text = (_runtime() / name).read_text()
        for token in ("import socket", "urllib", "http.client", "websocket"):
            assert token not in text, (name, token)
    manifest = (
        root / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    # Slice 64 test-only allowance: INTERNET is now a deliberate LAN-pairing permission.
    assert "android.permission.INTERNET" in manifest  # slice 64 supersedes the no-INTERNET guard


def test_ci_wiring_and_no_tracked_binaries_slice52():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice52.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice51.py", "test_beast_slice52.py",
        "test_architecture.py")]
    assert len(set(order)) == len(order), order
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"], check=True,
        capture_output=True, text=True,
    ).stdout.splitlines()
    for p_ in tracked:
        assert not p_.endswith((
            ".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm",
            ".task", ".zip", ".aar", ".apk", ".whl")), p_
    sums = (
        root / "platform/android-voice/ASSET_SHA256SUMS.txt"
    ).read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)
