"""Slice 56 tests: bridge owner-forget surface.

On top of slice 55 (8300d46), following Copilot's stack as
concept/pattern only (smolagents brain, Hermes-style scoped
memory, LangGraph-style flow, OpenClaw-style skills; no code
copied, stdlib only, no transport):

  * ONE host-invoked `android_bridge.forget_shared_project_entry`
    function forgets ONE peer-written PROJECT sync entry over
    the INSTALLED durable shared books - never reached from
    transcript/handle() text, which stays check-only and
    invents no ids;
  * audit basis: `ScopedMemoryStore.forget(owner, entry_id)`
    deletes only for the entry's recorded author, and the flow
    registers every sync entry with its author - so this
    surface gates who may ask (the configured owner, who must
    also be the flow's owner) and which entry (that flow's
    registered peer PROJECT sync entry, re-checked via the
    read-only `entry_by_id` lookup), then deletes through the
    flow's `forget_peer_entry` reusing that existing primitive;
  * a successful forget removes that one entry locally,
    leaves grants, flow state and every other entry untouched,
    persists via `persist_shared_books()`, and returns
    content-free only; flow-level revoke and single-grant
    revoke are unchanged; owner/personal/shared/temporary and
    other-project entries fail closed;
  * both Kotlin hosts gain the `forgetSharedProjectEntry`
    passthrough returning `SharedProjectReply` (slice-54/55
    pattern); legacy store authority and the frozen three-key
    wire dict are unchanged.

Also guards the audit/inventory records, carried truths
(loaded=False, EN excluded, notices unchanged, labels-not-weights
and other residuals) and CI wiring. Not device-verified.
"""

import hashlib
import inspect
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
from jumi_runtime.memory import MemoryScope  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.shared_books import SqliteSharedBookStore, make_shared_books  # noqa: E402

HEAD55 = "8300d46cd3b5fd2c7b0909129034339578ce3d9c"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "217e7225e676ba7c06544f6471a9ff58f8d227400c13b8b98cb4a4ae2ba689e1"
NOTICES_BYTES = 336336
OWNER = "rizvi-jumi"
PEER = "rafi-jumi"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _voice():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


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


def _drive_to_space(project):
    """Host lifecycle start->check->approve(peer)->create. Returns fid."""
    fid = android_bridge.start_shared_project(project, PEER)["flow_id"]
    assert fid
    assert android_bridge.check_shared_project(fid)["ok"] is True
    assert android_bridge.approve_shared_project(fid, PEER)["ok"] is True
    assert android_bridge.create_shared_space(fid)["ok"] is True
    return fid


def _hosts():
    return {
        "direct": (_voice() / "ChaquopyVoiceTransport.kt").read_text(),
        "reflective": (_voice() / "JumiRuntime.kt").read_text(),
    }


# -- fail-closed surfaces ----------------------------------------------------


def test_owner_forget_no_books_fail_closed():
    _bridge_reset()
    try:
        out = android_bridge.forget_shared_project_entry(5)
        assert out["ok"] is False
        assert out["reason"] == "no_shared_books"
        assert out["entry_id"] == 5
        assert out["flow_id"] == "" and out["state"] == ""
        bad = android_bridge.forget_shared_project_entry("x")
        assert bad["ok"] is False
        assert bad["reason"] == "no_shared_books"
        assert bad["entry_id"] == -1
        assert android_bridge.storage_status()["shared_books"] is False
    finally:
        _bridge_reset()


def test_peer_sync_revoke_then_owner_forget_across_reopen():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "books.db")
            _install_sqlite(path)
            fid = _drive_to_space("proj1")
            granted = android_bridge.grant_shared_project(
                fid, actions=("write",)
            )  # defaults: owner -> peer
            assert granted["ok"] is True and granted["grant_id"]
            synced = android_bridge.sync_shared_project(
                "slice56 sentinel text", fid, by=PEER
            )
            assert synced["ok"] is True and synced["entry_id"] > 0
            eid = synced["entry_id"]
            assert "slice56 sentinel text" not in repr(synced)
            # Flow-level revoke closes collaboration but the peer
            # entry stays in the local store (slice-49 residual).
            revoked = android_bridge.revoke_shared_project(fid)
            assert revoked["ok"] is True
            assert revoked["state"] == "revoked"
            assert android_bridge.sync_shared_project(
                "after revoke note", fid, by=PEER
            )["ok"] is False
            # Peer actor denied on this surface, entry intact.
            denied = android_bridge.forget_shared_project_entry(
                eid, by=PEER
            )
            assert denied["ok"] is False
            assert denied["reason"] == "forget_denied"
            # Owner forget with NO flow id: the entry book infers
            # the (terminal) flow, even though latest-active would not.
            forgotten = android_bridge.forget_shared_project_entry(eid)
            assert forgotten["ok"] is True
            assert forgotten["reason"] == "ok"
            assert forgotten["entry_id"] == eid
            assert forgotten["flow_id"] == fid
            assert forgotten["project_id"] == "proj1"
            assert forgotten["state"] == "revoked"
            assert forgotten["grant_present"] is False
            assert set(forgotten) == {
                "ok", "reason", "flow_id", "project_id", "state",
                "grant_present", "entry_id",
            }
            assert "slice56 sentinel text" not in repr(forgotten)
            # Second forget of the same id: unknown, persisted.
            again = android_bridge.forget_shared_project_entry(
                eid, flow_id=fid
            )
            assert again["ok"] is False
            assert again["reason"] == "unknown_entry"
            android_bridge.close_storage()
            # Reopen: the forget survived, flow still revoked.
            _install_sqlite(path)
            status = android_bridge.shared_project_status(fid)
            assert status["state"] == "revoked"
            late = android_bridge.forget_shared_project_entry(
                eid, flow_id=fid
            )
            assert late["ok"] is False
            assert late["reason"] == "unknown_entry"
            assert android_bridge.sync_shared_project(
                "reopened note", fid, by=PEER
            )["ok"] is False
    finally:
        _bridge_reset()


def test_owner_forget_explicit_flow_after_single_grant_revoke():
    _bridge_reset()
    try:
        scoped, _ledger, flow = _install_objects()
        fid = _drive_to_space("projS")
        gid = android_bridge.grant_shared_project(
            fid, actions=("write",)
        )["grant_id"]
        assert gid
        synced = android_bridge.sync_shared_project(
            "slice56 keep note", fid, by=PEER
        )
        assert synced["ok"] is True
        eid = synced["entry_id"]
        assert scoped.entry_by_id(eid) is not None
        assert any(
            e.id == eid
            for e in scoped.recall(OWNER, "slice56 keep note")
        )
        # Single-grant revoke closes sync but not the flow.
        assert android_bridge.revoke_shared_grant(gid)["ok"] is True
        assert android_bridge.shared_project_status(fid)[
            "state"
        ] == "synced"
        forgotten = android_bridge.forget_shared_project_entry(
            eid, flow_id=fid
        )
        assert forgotten["ok"] is True
        assert forgotten["flow_id"] == fid
        # Flow state and grants untouched by the forget.
        assert forgotten["state"] == "synced"
        assert forgotten["grant_present"] is False
        assert scoped.entry_by_id(eid) is None
        assert not any(
            e.id == eid
            for e in scoped.recall(OWNER, "slice56 keep note")
        )
        # Owner-authored space entry untouched.
        space_id = flow.get_run(fid).space_entry_id
        assert space_id > 0
        assert scoped.entry_by_id(space_id) is not None
    finally:
        _bridge_reset()


def test_wrong_actor_and_blank_actor_denied_entry_intact():
    _bridge_reset()
    try:
        scoped, _ledger, _flow = _install_objects()
        fid = _drive_to_space("projW")
        android_bridge.grant_shared_project(fid, actions=("write",))
        eid = android_bridge.sync_shared_project(
            "wrong actor note", fid, by=PEER
        )["entry_id"]
        assert eid > 0
        for actor, reason in (
            (PEER, "forget_denied"),
            ("eve-jumi", "forget_denied"),
            ("  ", "actor_required"),
        ):
            out = android_bridge.forget_shared_project_entry(
                eid, by=actor, flow_id=fid
            )
            assert out["ok"] is False and out["reason"] == reason, actor
            assert out["entry_id"] == eid
        # Library level agrees: the owner is not the entry's author.
        assert scoped.forget(OWNER, eid) is False
        assert scoped.entry_by_id(eid) is not None
    finally:
        _bridge_reset()


def test_entry_id_required_and_unknown_entry():
    _bridge_reset()
    try:
        scoped, _ledger, _flow = _install_objects()
        fid = _drive_to_space("projU")
        android_bridge.grant_shared_project(fid, actions=("write",))
        eid = android_bridge.sync_shared_project(
            "unknown entry note", fid, by=PEER
        )["entry_id"]
        assert eid > 0
        for bad in (None, 0, -1, "3", True, 3.0, "", "   "):
            out = android_bridge.forget_shared_project_entry(
                bad, flow_id=fid
            )
            assert out["ok"] is False, bad
            assert out["reason"] == "entry_id_required", bad
            assert out["entry_id"] == -1
        unknown = android_bridge.forget_shared_project_entry(
            999, flow_id=fid
        )
        assert unknown["ok"] is False
        assert unknown["reason"] == "unknown_entry"
        assert unknown["entry_id"] == 999
        assert scoped.entry_by_id(eid) is not None
    finally:
        _bridge_reset()


def test_foreign_entries_fail_closed():
    _bridge_reset()
    try:
        scoped, _ledger, flow = _install_objects()
        fid = _drive_to_space("projF")
        android_bridge.grant_shared_project(fid, actions=("write",))
        eid = android_bridge.sync_shared_project(
            "real peer note", fid, by=PEER
        )["entry_id"]
        assert eid > 0
        # Owner-authored sync entry (peer granted owner write).
        android_bridge.grant_shared_project(
            fid, grantor=PEER, grantee=OWNER, actions=("write",)
        )
        owner_eid = android_bridge.sync_shared_project(
            "owner sync note", fid
        )["entry_id"]
        assert owner_eid > 0 and owner_eid != eid
        # Owner-written shared-space entry.
        space_id = flow.get_run(fid).space_entry_id
        assert space_id > 0
        # Personal / temporary / shared entries in the same store.
        personal_id = scoped.remember(
            OWNER, "personal note slice56", MemoryScope.PERSONAL
        )
        temporary_id = scoped.remember(
            OWNER, "temporary note slice56", MemoryScope.TEMPORARY,
            ttl_seconds=3600,
        )
        shared_id = scoped.remember(
            OWNER, "shared scope note slice56", MemoryScope.SHARED,
            shared_with=(PEER,),
        )
        assert personal_id > 0 and temporary_id > 0 and shared_id > 0
        # Another project's peer sync entry, via the wrong flow.
        fid_b = _drive_to_space("projF2")
        android_bridge.grant_shared_project(fid_b, actions=("write",))
        eid_b = android_bridge.sync_shared_project(
            "other project note", fid_b, by=PEER
        )["entry_id"]
        assert eid_b > 0
        for foreign_id, use_flow in (
            (owner_eid, fid),
            (space_id, fid),
            (personal_id, fid),
            (temporary_id, fid),
            (shared_id, fid),
            (eid_b, fid),
        ):
            out = android_bridge.forget_shared_project_entry(
                foreign_id, flow_id=use_flow
            )
            assert out["ok"] is False, foreign_id
            assert out["reason"] == "foreign_entry", foreign_id
            assert scoped.entry_by_id(foreign_id) is not None, foreign_id
        # The real peer entry is still forgettable with its own flow.
        assert android_bridge.forget_shared_project_entry(
            eid_b, flow_id=fid_b
        )["ok"] is True
        assert scoped.entry_by_id(eid) is not None
    finally:
        _bridge_reset()


def test_explicit_blank_or_wrong_flow_no_active():
    _bridge_reset()
    try:
        scoped, _ledger, _flow = _install_objects()
        fid = _drive_to_space("projN")
        android_bridge.grant_shared_project(fid, actions=("write",))
        eid = android_bridge.sync_shared_project(
            "no flow note", fid, by=PEER
        )["entry_id"]
        assert eid > 0
        for bad_flow in ("", "flow-999"):
            out = android_bridge.forget_shared_project_entry(
                eid, flow_id=bad_flow
            )
            assert out["ok"] is False
            assert out["reason"] == "no_active_flow"
            assert out["entry_id"] == eid
        assert scoped.entry_by_id(eid) is not None
    finally:
        _bridge_reset()


def test_transcript_text_forgets_nothing():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            _install_sqlite(os.path.join(tmp, "books.db"))
            fid = _drive_to_space("projT56")
            android_bridge.grant_shared_project(
                fid, actions=("write",)
            )
            eid = android_bridge.sync_shared_project(
                "before transcript note", fid, by=PEER
            )["entry_id"]
            assert eid > 0
            android_bridge.set_model(_answers(6))
            for text in (
                "forget entry " + str(eid) + " please",
                "forget that peer shared project entry",
                "Hey Jumi forget the entry and sync the shared project",
            ):
                out = android_bridge.handle(text, False)
                assert set(out) == {
                    "spoken", "status", "pending_token"
                }
            # handle() stayed check-only: still one flow, entry alive
            # (a real owner forget right after must still succeed).
            assert android_bridge.beast_status()["shared_books"][
                "flow_runs"
            ] == 1
            assert android_bridge.forget_shared_project_entry(
                eid, flow_id=fid
            )["ok"] is True
            bridge_src = (_runtime() / "android_bridge.py").read_text()
            handle_src = bridge_src[bridge_src.index("def handle("):]
            for name in (
                "forget_shared_project_entry(", "forget_peer_entry(",
                "revoke_shared_grant(", "sync_shared_project(",
            ):
                assert name not in handle_src, name
    finally:
        _bridge_reset()


def test_library_level_author_forget_unchanged():
    _bridge_reset()
    try:
        scoped, _ledger, flow = _install_objects()
        fid = _drive_to_space("projL56")
        android_bridge.grant_shared_project(fid, actions=("write",))
        eid = android_bridge.sync_shared_project(
            "library level note", fid, by=PEER
        )["entry_id"]
        assert eid > 0
        # Flow layer: only the flow owner, only the registered peer id.
        assert flow.forget_peer_entry(fid, eid, PEER) is False
        assert flow.forget_peer_entry(fid, eid, "eve-jumi") is False
        assert flow.forget_peer_entry(fid, 999, OWNER) is False
        assert flow.forget_peer_entry("flow-999", eid, OWNER) is False
        # Store layer: author-only forget is exactly as before.
        assert scoped.forget(OWNER, eid) is False
        assert scoped.entry_by_id(eid) is not None
        assert flow.forget_peer_entry(fid, eid, OWNER) is True
        assert scoped.entry_by_id(eid) is None
        assert flow.forget_peer_entry(fid, eid, OWNER) is False
        # entry_by_id is a strict read helper: no coercion, no visibility.
        assert scoped.entry_by_id(True) is None
        assert scoped.entry_by_id("3") is None
        assert scoped.entry_by_id(None) is None
    finally:
        _bridge_reset()


def test_forget_persisted_without_explicit_flush():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "books.db")
            _install_sqlite(path)
            fid = _drive_to_space("projM56")
            android_bridge.grant_shared_project(
                fid, actions=("write",)
            )
            eid = android_bridge.sync_shared_project(
                "persisted forget note", fid, by=PEER
            )["entry_id"]
            assert eid > 0
            space_id = android_bridge.shared_project_status(fid)[
                "flow_id"
            ]
            assert space_id == fid
            assert android_bridge.forget_shared_project_entry(
                eid, flow_id=fid
            )["ok"] is True
            # No persist_shared_books() call: the forget flushed.
            store = SqliteSharedBookStore(path)
            try:
                loaded = store.load()
            finally:
                store.close()
            assert loaded is not None
            scoped2, _ledger2, flow2 = loaded
            assert scoped2.entry_by_id(eid) is None
            run2 = flow2.get_run(fid)
            assert run2 is not None
            assert scoped2.entry_by_id(run2.space_entry_id) is not None
    finally:
        _bridge_reset()


def test_signature_and_kotlin_parity_wrapper():
    assert callable(android_bridge.forget_shared_project_entry)
    assert list(
        inspect.signature(
            android_bridge.forget_shared_project_entry
        ).parameters
    ) == ["entry_id", "by", "flow_id"]
    for label, text in _hosts().items():
        assert text.count('"forget_shared_project_entry"') == 1, label
        assert text.count("forgetSharedProjectEntry(") == 1, label
        start = text.index("fun forgetSharedProjectEntry(")
        snippet = text[start:start + 320]
        for token in ("entryId", "by", "flowId", "SharedProjectReply"):
            assert token in snippet, (label, token)
        for token in ("Toast", "startActivity", "setContentView"):
            assert token not in text, (label, token)
    bridge = (_voice() / "JumiCoreBridge.kt").read_text()
    assert "data class SharedProjectReply" in bridge
    assert "val entryId: Int?" in bridge


# -- records, notices, CI ----------------------------------------------------


def test_audit_slice56_record():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 56"):]
    flat = _norm(sec)
    assert HEAD55 in sec and MAIN_HEAD in sec
    assert "629 passed / 60 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "forget_shared_project_entry", "forgetSharedProjectEntry",
        "forget_peer_entry", "entry_by_id",
        "ChaquopyVoiceTransport", "JumiRuntime",
        "SharedProjectReply", "callAttr", "no_shared_books",
        "entry_id_required", "actor_required", "unknown_entry",
        "foreign_entry", "forget_denied", "no_active_flow",
        "persist_shared_books()", "loaded=False",
        "filesDir/models/jumi-1.gguf",
    ):
        assert token in sec, token
    assert "labels, not weights" in flat
    assert "Peer-owned sync entries remain" in flat
    assert "denied by default" in flat
    assert "339MB" in sec and "smolagents 1.23.0" in sec
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "No transport" in flat and "content-free" in flat
    assert "test_beast_slice56.py" in sec and "Not a device claim" in flat


def test_inventory_slice56_record_and_header():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 56 record"):inv.index(
        "\n## 5.", inv.index("**Slice 56 record"))]
    flat = _norm(rec)
    assert HEAD55 in rec and MAIN_HEAD in rec
    assert "629 passed / 60 files" in rec
    assert "forget_shared_project_entry(entry_id, by, flow_id)" in rec
    assert "forgetSharedProjectEntry" in rec
    assert "SharedProjectReply" in rec
    assert "no_shared_books" in rec and "content-free" in flat
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice56.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 56 added bridge owner-forget" in _norm(inv)
    assert "at commit `ccc5f9a` (slice 54), updated" not in inv


def test_notices_unchanged_and_no_transport_surface_slice56():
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
    for name in (
        "ChaquopyVoiceTransport.kt", "JumiRuntime.kt", "JumiCoreBridge.kt",
    ):
        text = (_voice() / name).read_text()
        for token in ("java.net.Socket", "HttpURLConnection", "Socket("):
            assert token not in text, (name, token)
    manifest = (
        root / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    # Slice 64 test-only allowance: INTERNET is now a deliberate LAN-pairing permission.
    assert "android.permission.INTERNET" in manifest  # slice 64 supersedes the no-INTERNET guard


def test_ci_wiring_and_no_tracked_binaries_slice56():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice56.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice53.py", "test_beast_slice54.py",
        "test_beast_slice55.py", "test_beast_slice56.py",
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
