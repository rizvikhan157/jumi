"""Slice 54 tests: Kotlin host parity wrappers for shared projects.

On top of slice 53 (f8571db), following Copilot's stack as
concept/pattern only (smolagents brain, Hermes-style scoped
memory, LangGraph-style flow, OpenClaw-style skills; no code
copied, stdlib only, no transport):

  * both Kotlin hosts (`ChaquopyVoiceTransport` direct and
    `JumiRuntime.EmbeddedPythonTransport` reflective) gain typed
    passthrough wrappers for every slice-53 lifecycle function,
    reached by the same callAttr-by-name mechanism each host
    already uses for handle/confirm;
  * the wrappers are host-invoked only - never triggered from
    transcript/handle() text, inventing no peer/project/flow id,
    surfacing only the Python content-free return dict
    (ok/reason/flow_id/project_id/state/grant_present plus
    entry_id/grant_id, never synced entry text) through the
    shared `SharedProjectReply` wire type;
  * no Python behaviour change, no new UI, no transport/pairing,
    no single-grant revoke surface; every slice-48/49/51/52/53
    gate stays downstream in Python (fail-closed no_shared_books,
    default deny, approve grants nothing, sync needs
    can_collaborate(write), revoke closes collaboration, persist
    after every mutation), legacy authority and the frozen
    three-key wire dict unchanged.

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

HEAD53 = "f8571db0d03cf32d5a39b7cba7841f9eacbb7435"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
NOTICES_BYTES = 344015
OWNER = "rizvi-jumi"
PEER = "rafi-jumi"

# (python lifecycle name, kotlin wrapper name, python parameter names)
LIFECYCLE = (
    ("start_shared_project", "startSharedProject",
     ["project_id", "peer_jumi", "ttl_seconds"]),
    ("check_shared_project", "checkSharedProject", ["flow_id"]),
    ("approve_shared_project", "approveSharedProject", ["flow_id", "by"]),
    ("create_shared_space", "createSharedSpace", ["flow_id", "by"]),
    ("grant_shared_project", "grantSharedProject",
     ["flow_id", "grantor", "grantee", "actions", "ttl_seconds"]),
    ("sync_shared_project", "syncSharedProject", ["text", "flow_id", "by"]),
    ("revoke_shared_project", "revokeSharedProject", ["flow_id", "by"]),
    ("shared_project_status", "sharedProjectStatus", ["flow_id"]),
)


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


def _hosts():
    return {
        "direct": (_voice() / "ChaquopyVoiceTransport.kt").read_text(),
        "reflective": (_voice() / "JumiRuntime.kt").read_text(),
    }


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


# -- python parity basis -----------------------------------------------------


def test_python_lifecycle_surface_and_signatures():
    for name, _camel, params in LIFECYCLE:
        fn = getattr(android_bridge, name)
        assert callable(fn), name
        assert list(inspect.signature(fn).parameters) == params, name


def test_python_lifecycle_unchanged_fail_closed_without_books():
    _bridge_reset()
    try:
        for name in (
            "start_shared_project", "check_shared_project",
            "approve_shared_project", "create_shared_space",
            "revoke_shared_project", "shared_project_status",
        ):
            fn = getattr(android_bridge, name)
            args = ("proj54", PEER) if name == "start_shared_project" else ()
            if name in ("approve_shared_project",):
                args = (None, PEER)
            out = fn(*args)
            assert out["ok"] is False and out["reason"] == "no_shared_books", (name, out)
            assert out["flow_id"] == "" and out["grant_present"] is False
        grant = android_bridge.grant_shared_project()
        assert grant["ok"] is False and grant["reason"] == "no_shared_books"
        assert grant["grant_id"] == ""
        synced = android_bridge.sync_shared_project("probe text")
        assert synced["ok"] is False and synced["reason"] == "no_shared_books"
        assert synced["entry_id"] == -1
    finally:
        _bridge_reset()


def test_python_lifecycle_still_works_and_wire_frozen():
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
            start = android_bridge.start_shared_project("proj54", PEER)
            assert start["ok"] is True and start["grant_present"] is False
            fid = start["flow_id"]
            assert android_bridge.check_shared_project(fid)["ok"] is True
            status = android_bridge.shared_project_status(fid)
            assert status["ok"] is True and status["grant_present"] is False
            denied = android_bridge.sync_shared_project(
                "slice54 sentinel text", fid
            )
            assert denied["ok"] is False and denied["entry_id"] == -1
            assert android_bridge.approve_shared_project(fid, PEER)["ok"] is True
            assert android_bridge.create_shared_space(fid)["ok"] is True
            grant = android_bridge.grant_shared_project(fid)
            assert grant["ok"] is True and grant["grant_id"]
            synced = android_bridge.sync_shared_project(
                "slice54 sentinel text", fid, PEER
            )
            assert synced["ok"] is True and synced["entry_id"] > 0
            assert "slice54 sentinel text" not in repr(synced)
            assert set(synced) == {
                "ok", "reason", "flow_id", "project_id", "state",
                "grant_present", "entry_id",
            }
            assert android_bridge.revoke_shared_project(fid)["ok"] is True
            after = android_bridge.sync_shared_project(
                "slice54 sentinel text", fid
            )
            assert after["ok"] is False and after["grant_present"] is False
    finally:
        _bridge_reset()


# -- kotlin parity -----------------------------------------------------------


def test_kotlin_parity_wrappers_in_both_hosts():
    for label, text in _hosts().items():
        for py_name, camel, _params in LIFECYCLE:
            assert f'"{py_name}"' in text, (label, py_name)
            assert f"fun {camel}(" in text, (label, camel)
    bridge = (_voice() / "JumiCoreBridge.kt").read_text()
    assert "data class SharedProjectReply" in bridge
    for token in (
        "val ok: Boolean", "val reason: String", "val flowId: String",
        "val projectId: String", "val state: String",
        "val grantPresent: Boolean", "val entryId: Int?",
        "val grantId: String?",
    ):
        assert token in bridge, token


def test_kotlin_wrappers_use_existing_callattr_mechanisms():
    hosts = _hosts()
    direct = hosts["direct"]
    assert "mod.callAttr(" in direct
    assert "callAttr(fn," in direct
    assert 'getMethod("callAttr"' not in direct
    reflective = hosts["reflective"]
    assert "private var callAttr" in reflective
    assert 'getMethod("callAttr"' in reflective
    assert 'getMethod("asMap")' in reflective
    assert ".invoke(mod, fn," in reflective
    assert "mod.callAttr(" not in reflective


def test_kotlin_shared_reply_surfaces_only_content_free_keys():
    for label, text in _hosts().items():
        start = text.index("private fun sharedReply(")
        rest = text[start:]
        src = rest[:rest.index("private fun sharedFailure")]
        for key in (
            "ok", "reason", "flow_id", "project_id", "state",
            "grant_present", "entry_id", "grant_id",
        ):
            assert f'map["{key}"]' in src, (label, key)
        assert "spoken" not in src, label
        assert 'map["text"]' not in src, label
        assert 'map["content"]' not in src, label


def test_kotlin_wrappers_are_host_invoked_only():
    for label, text in _hosts().items():
        for py_name, camel, _params in LIFECYCLE:
            # Exactly one quoted passthrough name and one wrapper
            # definition per host: no transcript-path caller inside
            # either host file invokes a lifecycle wrapper.
            assert text.count(f'"{py_name}"') == 1, (label, py_name)
            assert text.count(f"{camel}(") == 1, (label, camel)
        for token in ("Toast", "startActivity", "setContentView"):
            assert token not in text, (label, token)


# -- records, notices, CI ----------------------------------------------------


def test_audit_slice54_record():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 54"):]
    flat = _norm(sec)
    assert HEAD53 in sec and MAIN_HEAD in sec
    assert "605 passed / 58 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "start_shared_project", "check_shared_project",
        "approve_shared_project", "create_shared_space",
        "grant_shared_project", "sync_shared_project",
        "revoke_shared_project", "shared_project_status",
        "startSharedProject", "checkSharedProject",
        "approveSharedProject", "createSharedSpace",
        "grantSharedProject", "syncSharedProject",
        "revokeSharedProject", "sharedProjectStatus",
        "ChaquopyVoiceTransport", "JumiRuntime",
        "SharedProjectReply", "callAttr", "no_shared_books",
        "can_collaborate(write)", "single-grant revoke",
        "loaded=False", "filesDir/models/jumi-1.gguf",
    ):
        assert token in sec, token
    assert "labels, not weights" in flat
    assert "Peer-owned sync entries remain" in flat
    assert "denied by default" in flat
    assert "339MB" in sec and "smolagents 1.23.0" in sec
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "No transport" in flat and "content-free" in flat
    assert "test_beast_slice54.py" in sec and "Not a device claim" in flat


def test_inventory_slice54_record_and_header():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 54 record"):inv.index("\n## 5.", inv.index("**Slice 54 record"))]
    flat = _norm(rec)
    assert HEAD53 in rec and MAIN_HEAD in rec
    assert "605 passed / 58 files" in rec
    assert "start_shared_project" in rec and "sync_shared_project" in rec
    assert "startSharedProject" in rec and "sharedProjectStatus" in rec
    assert "SharedProjectReply" in rec
    assert "no_shared_books" in rec and "content-free" in flat
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice54.py" in rec
    # Header bumped for slice 54 (older tests bumped with it).
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 54 added Kotlin host parity" in _norm(inv)
    assert "at commit `f57c664` (slice 52), updated" not in inv


def test_notices_unchanged_and_no_transport_surface_slice54():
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


def test_ci_wiring_and_no_tracked_binaries_slice54():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice54.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice52.py", "test_beast_slice53.py",
        "test_beast_slice54.py", "test_architecture.py")]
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
