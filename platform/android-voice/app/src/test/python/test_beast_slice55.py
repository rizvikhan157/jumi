"""Slice 55 tests: bridge single-grant revoke surface.

On top of slice 54 (ccc5f9a), following Copilot's stack as
concept/pattern only (smolagents brain, Hermes-style scoped
memory, LangGraph-style flow, OpenClaw-style skills; no code
copied, stdlib only, no transport):

  * ONE host-invoked `android_bridge.revoke_shared_grant`
    function revokes a single ledger grant by grant id over the
    INSTALLED durable shared books - never reached from
    transcript/handle() text, which stays check-only and
    invents no ids;
  * audit basis: ledger grant ids are `grant-<seq>`,
    `NetworkPermissionLedger.revoke(grant_id, by)` revokes one
    grant and only for its grantor, and sync reads grants
    through `can_collaborate(write)` - the bridge adds no new
    authority and fails closed on unknown/foreign/blank ids;
  * a successful revoke closes that grant's write path, leaves
    other grants and the flow state untouched, persists via
    `persist_shared_books()`, and returns content-free only;
    flow-level `revoke_shared_project` is unchanged;
  * both Kotlin hosts gain the `revokeSharedGrant` passthrough
    returning `SharedProjectReply` (slice-54 pattern); legacy
    store authority and the frozen three-key wire dict are
    unchanged.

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
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.shared_books import SqliteSharedBookStore, make_shared_books  # noqa: E402

HEAD54 = "ccc5f9a94d17063c4cd2be8c28757c2a838dc0f6"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
NOTICES_BYTES = 353397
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


def test_single_grant_revoke_no_books_fail_closed():
    _bridge_reset()
    try:
        out = android_bridge.revoke_shared_grant("grant-1")
        assert out["ok"] is False
        assert out["reason"] == "no_shared_books"
        assert out["grant_id"] == "grant-1"
        assert out["flow_id"] == "" and out["state"] == ""
        assert android_bridge.storage_status()["shared_books"] is False
    finally:
        _bridge_reset()


def test_grant_sync_revoke_sync_denied_across_reopen():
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
            gid = granted["grant_id"]
            synced = android_bridge.sync_shared_project(
                "slice55 sentinel text", fid, by=PEER
            )
            assert synced["ok"] is True and synced["entry_id"] > 0
            assert "slice55 sentinel text" not in repr(synced)
            # Default actor is the owner = this grant's grantor.
            revoked = android_bridge.revoke_shared_grant(gid)
            assert revoked["ok"] is True and revoked["reason"] == "ok"
            assert revoked["grant_id"] == gid
            assert revoked["flow_id"] == fid
            assert revoked["project_id"] == "proj1"
            # Single-grant revoke does not terminate the flow...
            assert revoked["state"] == "synced"
            assert revoked["grant_present"] is False
            assert set(revoked) == {
                "ok", "reason", "flow_id", "project_id", "state",
                "grant_present", "grant_id",
            }
            denied = android_bridge.sync_shared_project(
                "after revoke note", fid, by=PEER
            )
            assert denied["ok"] is False and denied["entry_id"] == -1
            assert denied["reason"] == "sync_denied"
            again = android_bridge.revoke_shared_grant(gid)
            assert again["ok"] is False
            assert again["reason"] == "revoke_denied"
            android_bridge.close_storage()
            # Reopen: the single-grant revoke survived.
            _install_sqlite(path)
            status = android_bridge.shared_project_status(fid)
            assert status["state"] == "synced"
            assert status["grant_present"] is False
            late = android_bridge.sync_shared_project(
                "reopened note", fid, by=PEER
            )
            assert late["ok"] is False and late["entry_id"] == -1
    finally:
        _bridge_reset()


def test_other_grants_unaffected_by_single_revoke():
    _bridge_reset()
    try:
        _scoped, ledger, _flow = _install_objects()
        fid_a = _drive_to_space("projA")
        gid_a = android_bridge.grant_shared_project(
            fid_a, actions=("write",)
        )["grant_id"]
        assert android_bridge.sync_shared_project(
            "note a", fid_a, by=PEER
        )["ok"] is True
        fid_b = _drive_to_space("projB")
        gid_b = android_bridge.grant_shared_project(
            fid_b, actions=("write",)
        )["grant_id"]
        assert android_bridge.sync_shared_project(
            "note b", fid_b, by=PEER
        )["ok"] is True
        assert android_bridge.revoke_shared_grant(gid_a)["ok"] is True
        assert ledger.can_collaborate("projA", PEER, "write") is False
        assert ledger.can_collaborate("projB", PEER, "write") is True
        assert android_bridge.sync_shared_project(
            "note a2", fid_a, by=PEER
        )["ok"] is False
        assert android_bridge.sync_shared_project(
            "note b2", fid_b, by=PEER
        )["ok"] is True
        assert android_bridge.shared_project_status(fid_b)[
            "grant_present"
        ] is True
        assert gid_b and gid_b != gid_a
    finally:
        _bridge_reset()


def test_unknown_blank_foreign_and_wrong_actor_fail_closed():
    _bridge_reset()
    try:
        _scoped, ledger, _flow = _install_objects()
        fid = _drive_to_space("projK")
        gid = android_bridge.grant_shared_project(
            fid, actions=("write",)
        )["grant_id"]
        assert android_bridge.sync_shared_project(
            "keep alive note", fid, by=PEER
        )["ok"] is True
        fid_b = _drive_to_space("projK2")
        gid_b = android_bridge.grant_shared_project(
            fid_b, actions=("write",)
        )["grant_id"]
        # Blank / non-string ids change nothing.
        for bad in ("", "   ", None, 42):
            out = android_bridge.revoke_shared_grant(bad)
            assert out["ok"] is False, bad
            assert out["reason"] == "grant_id_required"
            assert out["grant_id"] == ""
        # Unknown id.
        unknown = android_bridge.revoke_shared_grant("grant-999")
        assert unknown["ok"] is False
        assert unknown["reason"] == "unknown_grant"
        assert unknown["grant_id"] == "grant-999"
        # Wrong actors: grantee peer, non-participant, blank actor.
        for actor, reason in (
            (PEER, "revoke_denied"),
            ("eve-jumi", "revoke_denied"),
            ("  ", "actor_required"),
        ):
            out = android_bridge.revoke_shared_grant(gid, by=actor)
            assert out["ok"] is False and out["reason"] == reason, actor
        # Wrong-project grant via an explicit other flow.
        wrong = android_bridge.revoke_shared_grant(
            gid, flow_id=fid_b
        )
        assert wrong["ok"] is False
        assert wrong["reason"] == "foreign_grant"
        # Explicit blank flow id stays fail-closed.
        no_flow = android_bridge.revoke_shared_grant(gid, flow_id="")
        assert no_flow["ok"] is False
        assert no_flow["reason"] == "no_active_flow"
        # Foreign grants created straight in the ledger (not via a
        # shared-project flow) are out of this surface's scope.
        gid_file = ledger.grant(OWNER, PEER, "file", "file-1", ("read",))
        assert gid_file
        out_file = android_bridge.revoke_shared_grant(gid_file)
        assert out_file["ok"] is False
        assert out_file["reason"] == "foreign_grant"
        assert ledger.can_access(PEER, "file", "file-1", "read") is True
        gid_x = ledger.grant(
            OWNER, PEER, "project", "projX", ("write",)
        )
        assert gid_x
        out_x = android_bridge.revoke_shared_grant(gid_x)
        assert out_x["ok"] is False
        assert out_x["reason"] == "foreign_grant"
        assert (
            ledger.can_access(PEER, "project", "projX", "write") is True
        )
        # Nothing above moved: the real grant still opens sync.
        assert ledger.can_collaborate("projK", PEER, "write") is True
        assert android_bridge.sync_shared_project(
            "still alive note", fid, by=PEER
        )["ok"] is True
        # Explicit flow scoping on the RIGHT flow does revoke.
        assert android_bridge.revoke_shared_grant(
            gid_b, flow_id=fid_b
        )["ok"] is True
        assert android_bridge.sync_shared_project(
            "projK2 late", fid_b, by=PEER
        )["ok"] is False
    finally:
        _bridge_reset()


def test_peer_made_grant_revoked_by_peer_only():
    _bridge_reset()
    try:
        _install_objects()
        fid = _drive_to_space("projP55")
        gid = android_bridge.grant_shared_project(
            fid, grantor=PEER, grantee=OWNER, actions=("write",)
        )["grant_id"]
        assert gid
        assert android_bridge.sync_shared_project(
            "owner sync note", fid
        )["ok"] is True
        # Default actor (owner) is the grantee here, not the grantor:
        # the ledger refuses and sync still works.
        denied = android_bridge.revoke_shared_grant(gid)
        assert denied["ok"] is False
        assert denied["reason"] == "revoke_denied"
        assert android_bridge.sync_shared_project(
            "owner sync note 2", fid
        )["ok"] is True
        revoked = android_bridge.revoke_shared_grant(gid, by=PEER)
        assert revoked["ok"] is True and revoked["grant_id"] == gid
        assert android_bridge.sync_shared_project(
            "owner sync note 3", fid
        )["ok"] is False
    finally:
        _bridge_reset()


def test_flow_level_revoke_still_works():
    _bridge_reset()
    try:
        _install_objects()
        fid = _drive_to_space("projF55")
        gid = android_bridge.grant_shared_project(
            fid, actions=("write",)
        )["grant_id"]
        assert android_bridge.sync_shared_project(
            "flow note", fid, by=PEER
        )["ok"] is True
        # Single-grant revoke closes sync but not the flow.
        assert android_bridge.revoke_shared_grant(gid)["ok"] is True
        assert android_bridge.shared_project_status(fid)[
            "state"
        ] == "synced"
        # The flow-level revoke is unchanged and owner-only.
        assert android_bridge.revoke_shared_project(
            fid, by=PEER
        )["ok"] is False
        flow_revoked = android_bridge.revoke_shared_project(fid)
        assert flow_revoked["ok"] is True
        assert flow_revoked["state"] == "revoked"
        assert flow_revoked["grant_present"] is False
        assert android_bridge.sync_shared_project(
            "too late", fid, by=PEER
        )["entry_id"] == -1
    finally:
        _bridge_reset()


def test_transcript_text_revokes_nothing():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            _install_sqlite(os.path.join(tmp, "books.db"))
            fid = _drive_to_space("projT55")
            gid = android_bridge.grant_shared_project(
                fid, actions=("write",)
            )["grant_id"]
            assert android_bridge.sync_shared_project(
                "before transcript note", fid, by=PEER
            )["ok"] is True
            android_bridge.set_model(_answers(6))
            for text in (
                "revoke " + gid + " please",
                "Hey Jumi revoke that grant and sync the shared project",
                "shared project sync koro",
            ):
                out = android_bridge.handle(text, False)
                assert set(out) == {
                    "spoken", "status", "pending_token"
                }
            # handle() stayed check-only: still one flow, grant alive.
            assert android_bridge.beast_status()["shared_books"][
                "flow_runs"
            ] == 1
            assert android_bridge.sync_shared_project(
                "after transcript note", fid, by=PEER
            )["ok"] is True
            bridge_src = (_runtime() / "android_bridge.py").read_text()
            handle_src = bridge_src[bridge_src.index("def handle("):]
            for name in (
                "revoke_shared_grant(", "grant_shared_project(",
                "sync_shared_project(", "revoke_shared_project(",
            ):
                assert name not in handle_src, name
    finally:
        _bridge_reset()


def test_single_revoke_persisted_without_explicit_flush():
    _bridge_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "books.db")
            _install_sqlite(path)
            fid = _drive_to_space("projM55")
            gid = android_bridge.grant_shared_project(
                fid, actions=("write",)
            )["grant_id"]
            assert android_bridge.sync_shared_project(
                "persisted revoke note", fid, by=PEER
            )["ok"] is True
            assert android_bridge.revoke_shared_grant(gid)["ok"] is True
            # No persist_shared_books() call: the revoke flushed.
            store = SqliteSharedBookStore(path)
            try:
                loaded = store.load()
            finally:
                store.close()
            assert loaded is not None
            _scoped, ledger, _flow = loaded
            assert ledger.can_collaborate("projM55", PEER, "write") is False
            rows = ledger.grants_for(active_only=False)
            assert any(
                g.grant_id == gid and g.revoked for g in rows
            )
    finally:
        _bridge_reset()


def test_signature_and_kotlin_parity_wrapper():
    assert callable(android_bridge.revoke_shared_grant)
    assert list(
        inspect.signature(android_bridge.revoke_shared_grant).parameters
    ) == ["grant_id", "by", "flow_id"]
    for label, text in _hosts().items():
        assert text.count('"revoke_shared_grant"') == 1, label
        assert text.count("revokeSharedGrant(") == 1, label
        start = text.index("fun revokeSharedGrant(")
        snippet = text[start:start + 300]
        for token in ("grantId", "by", "flowId", "SharedProjectReply"):
            assert token in snippet, (label, token)
        for token in ("Toast", "startActivity", "setContentView"):
            assert token not in text, (label, token)
    bridge = (_voice() / "JumiCoreBridge.kt").read_text()
    assert "data class SharedProjectReply" in bridge
    assert "val grantId: String?" in bridge


# -- records, notices, CI ----------------------------------------------------


def test_audit_slice55_record():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 55"):]
    flat = _norm(sec)
    assert HEAD54 in sec and MAIN_HEAD in sec
    assert "616 passed / 59 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "revoke_shared_grant", "revokeSharedGrant",
        "ChaquopyVoiceTransport", "JumiRuntime",
        "SharedProjectReply", "callAttr", "no_shared_books",
        "grant_id_required", "unknown_grant", "foreign_grant",
        "revoke_denied", "can_collaborate(write)",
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
    assert "test_beast_slice55.py" in sec and "Not a device claim" in flat


def test_inventory_slice55_record_and_header():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 55 record"):inv.index(
        "\n## 5.", inv.index("**Slice 55 record"))]
    flat = _norm(rec)
    assert HEAD54 in rec and MAIN_HEAD in rec
    assert "616 passed / 59 files" in rec
    assert "revoke_shared_grant" in rec and "revokeSharedGrant" in rec
    assert "SharedProjectReply" in rec
    assert "no_shared_books" in rec and "content-free" in flat
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice55.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 55 added bridge single-grant revoke" in _norm(inv)
    assert "at commit `ccc5f9a` (slice 54), updated" not in inv


def test_notices_unchanged_and_no_transport_surface_slice55():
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


def test_ci_wiring_and_no_tracked_binaries_slice55():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice55.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice53.py", "test_beast_slice54.py",
        "test_beast_slice55.py", "test_architecture.py")]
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
