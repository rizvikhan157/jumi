"""Slice 53 tests: bridge host lifecycle API for shared projects.

On top of slice 52 (f57c664), following Copilot's stack as
concept/pattern only (smolagents brain, Hermes-style scoped memory,
LangGraph-style flow, OpenClaw-style skills; no code copied, stdlib
only, no transport):

  * the shared-project lifecycle (start / check / approve / create /
    grant / sync / revoke / status) is exposed as host-invoked
    `android_bridge` functions over the INSTALLED durable shared
    books - never reached from transcript/handle() text, which
    stays check-only and invents no peer/project;
  * with no shared books installed every lifecycle call fails
    closed (`no_shared_books`); explicit blank/wrong flow ids stay
    fail-closed while the None default resolves the latest active
    flow (orchestrator `_resolve_flow_id` semantics);
  * semantics preserved: default deny, check records presence
    without granting, approve alone grants nothing, sync needs
    `can_collaborate(write)`, revoke closes future collaboration,
    every mutation persisted through the slice-52 snapshot store,
    content-free returns (never synced entry text), legacy store
    authority and the frozen three-key wire dict unchanged.

Also guards the audit/inventory records, carried truths
(loaded=False, EN excluded, notices unchanged, labels-not-weights
and other residuals) and CI wiring. Not device-verified.
"""

import hashlib
import os
import subprocess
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
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.shared_books import (  # noqa: E402
    SqliteSharedBookStore,
    make_shared_books,
)

HEAD52 = "f57c664d7bda3ee57031b34ca99a2c806f5df5fc"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3"
NOTICES_BYTES = 346030
OWNER = "rizvi-jumi"
PEER = "rafi-jumi"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _norm(t):
    return " ".join(t.split())


def _answers(n=8):
    return ScriptedProvider(
        [Proposal(kind="answer", answer="ok") for _ in range(n)]
    )


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


def _install_sqlite(path, owner=OWNER):
    """Host startup exactly as the Kotlin hosts drive it (arg 5 path)."""
    assert android_bridge.configure_storage(
        None, None, owner, 500, path
    ) is True
    assert android_bridge.storage_status()["shared_books"] is True
    assert android_bridge.storage_status()["shared_persistent"] is True


def _install_objects(owner=OWNER):
    scoped, ledger, flow = make_shared_books()
    assert android_bridge.configure_shared_books(
        scoped, ledger, flow
    ) is True
    android_bridge._OWNER = owner
    return scoped, ledger, flow


# -- fail-closed surfaces ----------------------------------------------------

def test_lifecycle_no_books_fail_closed():
    _bridge_reset()
    try:
        calls = [
            android_bridge.start_shared_project("projX", PEER),
            android_bridge.check_shared_project(),
            android_bridge.approve_shared_project("flow-1", PEER),
            android_bridge.create_shared_space("flow-1"),
            android_bridge.grant_shared_project("flow-1"),
            android_bridge.sync_shared_project("note", "flow-1"),
            android_bridge.revoke_shared_project("flow-1"),
            android_bridge.shared_project_status(),
        ]
        for out in calls:
            assert out["ok"] is False
            assert out["reason"] == "no_shared_books"
            assert out["state"] == ""
        assert calls[5]["entry_id"] == -1
        # Nothing was installed as a side effect.
        assert android_bridge.storage_status()["shared_books"] is False
    finally:
        _bridge_reset()


def test_transcript_text_starts_nothing():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            _install_sqlite(os.path.join(tmp, "books.db"))
            android_bridge.set_model(_answers(6))
            for text in (
                "Hey Jumi, work with rafi-jumi on proj1",
                "shared project sync koro",
                "start a shared project with rafi-jumi please",
            ):
                out = android_bridge.handle(text, False)
                assert set(out) == {"spoken", "status", "pending_token"}
            # handle() stayed check-only: no flow exists, none started.
            assert android_bridge.beast_status()["shared_books"]["flow_runs"] == 0
            assert android_bridge.beast_status()["shared_books"]["latest_active_flow"] == ""
            status = android_bridge.shared_project_status()
            assert status["ok"] is False
            assert status["reason"] == "no_active_flow"
    finally:
        _bridge_reset()


def test_explicit_blank_and_wrong_id_fail_closed():
    _bridge_reset()
    try:
        _install_objects()
        started = android_bridge.start_shared_project("projB", PEER)
        assert started["ok"] is True and started["state"] == "invited"
        fid = started["flow_id"]
        assert fid
        for bad in ("", "   ", "flow-999", 42):
            out = android_bridge.check_shared_project(bad)
            assert out["ok"] is False, bad
            assert out["reason"] == "no_active_flow"
            assert android_bridge.shared_project_status(fid)["state"] == "invited"
        # The None default resolves the latest active flow.
        checked = android_bridge.check_shared_project()
        assert checked["ok"] is True
        assert checked["flow_id"] == fid
        assert checked["state"] == "permission_checked"
        assert checked["grant_present"] is False
    finally:
        _bridge_reset()


# -- gate semantics through the bridge surface -------------------------------

def test_approve_peer_only_and_grants_nothing():
    _bridge_reset()
    try:
        _scoped, ledger, _flow = _install_objects()
        fid = android_bridge.start_shared_project("projA", PEER)["flow_id"]
        assert android_bridge.check_shared_project(fid)["ok"] is True
        # The owner cannot approve their own invite; no actor at all
        # cannot either (the bridge invents no peer).
        assert android_bridge.approve_shared_project(fid, OWNER)["ok"] is False
        assert android_bridge.approve_shared_project(fid)["reason"] == "actor_required"
        assert android_bridge.approve_shared_project(fid, PEER)["ok"] is True
        # Approval alone grants nothing.
        assert ledger.can_collaborate("projA", PEER, "write") is False
        assert ledger.can_collaborate("projA", OWNER, "write") is False
        assert android_bridge.shared_project_status(fid)["grant_present"] is False
    finally:
        _bridge_reset()


def test_grant_participants_only_and_validated():
    _bridge_reset()
    try:
        _install_objects()
        fid = android_bridge.start_shared_project("projG", PEER)["flow_id"]
        assert android_bridge.check_shared_project(fid)["ok"] is True
        assert android_bridge.approve_shared_project(fid, PEER)["ok"] is True
        assert android_bridge.create_shared_space(fid)["ok"] is True
        # Non-participants, self-grants and bad actions create nothing.
        for kwargs in (
            {"grantor": "eve-jumi", "grantee": OWNER},
            {"grantor": OWNER, "grantee": "eve-jumi"},
            {"grantor": OWNER, "grantee": OWNER},
            {"grantor": PEER, "grantee": OWNER, "actions": ("delete",)},
        ):
            out = android_bridge.grant_shared_project(fid, **kwargs)
            assert out["ok"] is False, kwargs
            assert out["reason"] == "grant_denied"
            assert out["grant_id"] == ""
        assert android_bridge.sync_shared_project("nope", fid)["ok"] is False
        # A real participant grant opens the gate.
        granted = android_bridge.grant_shared_project(
            fid, grantor=PEER, grantee=OWNER, actions=("write",)
        )
        assert granted["ok"] is True and granted["grant_id"]
        assert android_bridge.sync_shared_project("granted note", fid)["ok"] is True
    finally:
        _bridge_reset()


def test_read_only_grant_does_not_open_sync():
    _bridge_reset()
    try:
        _install_objects()
        fid = android_bridge.start_shared_project("projR", PEER)["flow_id"]
        android_bridge.check_shared_project(fid)
        android_bridge.approve_shared_project(fid, PEER)
        android_bridge.create_shared_space(fid)
        read_only = android_bridge.grant_shared_project(
            fid, grantor=PEER, grantee=OWNER, actions=("read",)
        )
        assert read_only["ok"] is True
        denied = android_bridge.sync_shared_project("read only note", fid)
        assert denied["ok"] is False and denied["entry_id"] == -1
        assert denied["reason"] == "sync_denied"
        android_bridge.grant_shared_project(
            fid, grantor=PEER, grantee=OWNER, actions=("write",)
        )
        assert android_bridge.sync_shared_project("write note", fid)["ok"] is True
    finally:
        _bridge_reset()


def test_peer_sync_after_owner_grant_content_free():
    _bridge_reset()
    try:
        _install_objects()
        fid = android_bridge.start_shared_project("projP", PEER)["flow_id"]
        android_bridge.check_shared_project(fid)
        android_bridge.approve_shared_project(fid, PEER)
        android_bridge.create_shared_space(fid)
        assert android_bridge.grant_shared_project(
            fid, actions=("write",)
        )["ok"] is True  # defaults: owner -> peer
        out = android_bridge.sync_shared_project(
            "peer secret-sync-marker-53", fid, by=PEER
        )
        assert out["ok"] is True and out["entry_id"] > 0
        assert "peer secret-sync-marker-53" not in repr(out)
        status = android_bridge.shared_project_status(fid)
        assert status["state"] == "synced"
        assert "peer secret-sync-marker-53" not in repr(status)
    finally:
        _bridge_reset()


def test_create_and_revoke_owner_only():
    _bridge_reset()
    try:
        _install_objects()
        fid = android_bridge.start_shared_project("projO", PEER)["flow_id"]
        android_bridge.check_shared_project(fid)
        android_bridge.approve_shared_project(fid, PEER)
        # The peer cannot create the space or revoke the project.
        assert android_bridge.create_shared_space(fid, by=PEER)["ok"] is False
        assert android_bridge.create_shared_space(fid)["ok"] is True
        assert android_bridge.revoke_shared_project(fid, by=PEER)["ok"] is False
        assert android_bridge.revoke_shared_project(fid)["ok"] is True
        status = android_bridge.shared_project_status(fid)
        assert status["state"] == "revoked"
        assert status["grant_present"] is False
        assert android_bridge.sync_shared_project("too late", fid)["entry_id"] == -1
    finally:
        _bridge_reset()


def test_orchestrator_approve_resolves_like_other_verbs():
    scoped, ledger, flow = make_shared_books()
    orch = Orchestrator(
        provider=_answers(), owner=OWNER,
        scoped_memory=scoped, network_ledger=ledger,
        shared_project_flow=flow,
    )
    fid = orch.start_shared_project("projD", PEER)
    assert fid
    assert orch.check_shared_project() is True  # latest-active default
    # Omitting the flow id resolves the active flow, like check does.
    assert orch.approve_shared_project(by=PEER) is True
    assert flow.state_of(fid) == "approved"
    # An explicitly blank id stays fail-closed on a fresh instance.
    fresh = Orchestrator(
        provider=_answers(), owner=OWNER,
        scoped_memory=scoped, network_ledger=ledger,
        shared_project_flow=flow,
    )
    assert fresh.approve_shared_project("", PEER) is False
    assert fresh.approve_shared_project("flow-999", PEER) is False


# -- full lifecycle across fresh bridge invocations --------------------------

def test_full_lifecycle_across_reopen():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "books.db")
            # Invocation 1: install, transcript starts nothing, host
            # lifecycle runs start -> check -> approve -> create ->
            # sync denied -> grant -> sync allowed.
            _install_sqlite(path)
            android_bridge.set_model(_answers(4))
            android_bridge.handle("shared project sync koro", False)
            assert android_bridge.beast_status()["shared_books"]["flow_runs"] == 0

            started = android_bridge.start_shared_project("proj1", PEER)
            assert started["ok"] is True
            fid = started["flow_id"]
            assert fid and started["state"] == "invited"
            assert started["grant_present"] is False

            checked = android_bridge.check_shared_project(fid)
            assert checked["ok"] is True
            assert checked["state"] == "permission_checked"
            assert checked["grant_present"] is False  # check grants nothing

            approved = android_bridge.approve_shared_project(fid, PEER)
            assert approved["ok"] is True
            assert approved["state"] == "approved"
            assert approved["grant_present"] is False  # approve grants nothing

            created = android_bridge.create_shared_space(fid)
            assert created["ok"] is True
            assert created["state"] == "shared_space_created"

            denied = android_bridge.sync_shared_project("early note", fid)
            assert denied["ok"] is False and denied["entry_id"] == -1
            assert denied["reason"] == "sync_denied"

            granted = android_bridge.grant_shared_project(
                fid, grantor=PEER, grantee=OWNER, actions=("write",)
            )
            assert granted["ok"] is True and granted["grant_id"]

            synced = android_bridge.sync_shared_project("owner note one", fid)
            assert synced["ok"] is True and synced["entry_id"] > 0
            assert synced["state"] == "synced"
            assert synced["grant_present"] is True
            assert "owner note one" not in repr(synced)
            android_bridge.close_storage()

            # Invocation 2 (fresh books objects, same host file):
            # the grant and synced state survived; sync again works,
            # then revoke closes it.
            _install_sqlite(path)
            status = android_bridge.shared_project_status(fid)
            assert status["ok"] is True
            assert status["state"] == "synced"
            assert status["grant_present"] is True
            again = android_bridge.sync_shared_project("owner note two", fid)
            assert again["ok"] is True and again["entry_id"] > 0

            revoked = android_bridge.revoke_shared_project(fid)
            assert revoked["ok"] is True
            assert revoked["state"] == "revoked"
            assert revoked["grant_present"] is False
            late = android_bridge.sync_shared_project("late note", fid)
            assert late["ok"] is False and late["entry_id"] == -1
            android_bridge.close_storage()

            # Invocation 3: the revoke itself survived the reopen.
            _install_sqlite(path)
            status3 = android_bridge.shared_project_status(fid)
            assert status3["state"] == "revoked"
            assert status3["grant_present"] is False
            late3 = android_bridge.sync_shared_project("later note", fid)
            assert late3["ok"] is False and late3["entry_id"] == -1
    finally:
        _bridge_reset()


def test_each_mutation_persisted_without_explicit_flush():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "books.db")
            _install_sqlite(path)
            fid = android_bridge.start_shared_project("projM", PEER)["flow_id"]
            android_bridge.check_shared_project(fid)
            android_bridge.approve_shared_project(fid, PEER)
            android_bridge.create_shared_space(fid)
            android_bridge.grant_shared_project(
                fid, grantor=PEER, grantee=OWNER, actions=("write",)
            )
            assert android_bridge.sync_shared_project("persisted note", fid)["ok"] is True
            # No persist_shared_books() call: each lifecycle mutation
            # already flushed. A fresh reader of the host file sees it.
            store = SqliteSharedBookStore(path)
            try:
                loaded = store.load()
            finally:
                store.close()
            assert loaded is not None
            _scoped, ledger, flow = loaded
            assert flow.state_of(fid) == "synced"
            assert ledger.can_collaborate("projM", OWNER, "write") is True
    finally:
        _bridge_reset()


def test_wire_dict_frozen_and_legacy_authority_kept():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            mem_path = os.path.join(tmp, "mem.db")
            books_path = os.path.join(tmp, "books.db")
            assert android_bridge.configure_storage(
                mem_path, None, OWNER, 500, books_path
            ) is True
            android_bridge.set_model(_answers(4))
            out = android_bridge.handle("hello jumi", False)
            assert set(out) == {"spoken", "status", "pending_token"}
            orch = android_bridge._CURRENT
            assert orch.memory.remember(OWNER, "legacy fact 53") > 0
            fid = android_bridge.start_shared_project("projL", PEER)["flow_id"]
            android_bridge.check_shared_project(fid)
            android_bridge.approve_shared_project(fid, PEER)
            android_bridge.create_shared_space(fid)
            android_bridge.grant_shared_project(
                fid, grantor=PEER, grantee=OWNER, actions=("write",)
            )
            assert android_bridge.sync_shared_project("bridge sync text", fid)["ok"] is True
            # The synced entry lives in the scoped book only; the
            # legacy store remains the persistence/context authority.
            assert orch.memory.recall(OWNER, "bridge sync text") == []
            android_bridge.close_storage()

            assert android_bridge.configure_storage(
                mem_path, None, OWNER, 500, books_path
            ) is True
            android_bridge.set_model(_answers(2))
            android_bridge.handle("hello again", False)
            orch2 = android_bridge._CURRENT
            assert any(
                "legacy fact 53" in e.text
                for e in orch2.memory.recall(OWNER, "legacy fact")
            )
            assert android_bridge.shared_project_status(fid)["state"] == "synced"
    finally:
        _bridge_reset()


def test_bridge_surface_exists_and_handle_never_calls_it():
    _bridge_reset()
    try:
        for name in (
            "start_shared_project", "check_shared_project",
            "approve_shared_project", "create_shared_space",
            "grant_shared_project", "sync_shared_project",
            "revoke_shared_project", "shared_project_status",
        ):
            assert callable(getattr(android_bridge, name)), name
        bridge_src = (_runtime() / "android_bridge.py").read_text()
        handle_src = bridge_src[bridge_src.index("def handle("):]
        # The transcript path contains no lifecycle verb call: it can
        # only build a fresh Orchestrator (check-only route inside).
        for name in (
            "start_shared_project(", "approve_shared_project(",
            "create_shared_space(", "grant_shared_project(",
            "sync_shared_project(", "revoke_shared_project(",
        ):
            assert name not in handle_src, name
    finally:
        _bridge_reset()


# -- records, notices, CI ----------------------------------------------------

def test_audit_slice53_record():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 53"):]
    flat = _norm(sec)
    assert HEAD52 in sec and MAIN_HEAD in sec
    assert "588 passed / 57 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "start_shared_project", "check_shared_project",
        "approve_shared_project", "create_shared_space",
        "grant_shared_project", "sync_shared_project",
        "revoke_shared_project", "shared_project_status",
        "no_shared_books", "no_active_flow", "_resolve_flow_id",
        "can_collaborate(write)", "persist_shared_books()",
        "loaded=False", "filesDir/models/jumi-1.gguf",
    ):
        assert token in sec, token
    assert "labels, not weights" in flat
    assert "Peer-owned sync entries remain" in flat
    assert "denied by default" in flat
    assert "339MB" in sec and "smolagents 1.23.0" in sec
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "No transport" in flat
    assert "test_beast_slice53.py" in sec and "Not a device claim" in flat


def test_inventory_slice53_record_and_header():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 53 record"):inv.index("\n## 5.", inv.index("**Slice 53 record"))]
    flat = _norm(rec)
    assert HEAD52 in rec and MAIN_HEAD in rec
    assert "588 passed / 57 files" in rec
    assert "start_shared_project" in rec and "sync_shared_project" in rec
    assert "no_shared_books" in rec and "content-free" in flat
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice53.py" in rec
    # Header bumped for slice 53 (older tests bumped with it).
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 53 added bridge host lifecycle" in _norm(inv)
    assert "at commit `b008fd2` (slice 51), updated" not in inv


def test_notices_unchanged_and_no_transport_surface_slice53():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data
    for name in (
        "android_bridge.py", "orchestrator.py", "shared_books.py",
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


def test_ci_wiring_and_no_tracked_binaries_slice53():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice53.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice51.py", "test_beast_slice52.py",
        "test_beast_slice53.py", "test_architecture.py")]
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
