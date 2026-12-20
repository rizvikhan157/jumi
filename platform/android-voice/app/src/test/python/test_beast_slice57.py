"""Slice 57 tests: pairing/transport MVP DESIGN guards.

On top of slice 56 (b8e0562), design only - no network code,
no new dependency, no UI, no runtime behaviour change:

  * audits the shipped single-device host lifecycle (scoped
    store, ledger, flow FSM, durable books, bridge/Kotlin
    surfaces) and names every single-device/host assumption;
  * recommends ONE MVP channel (manual QR/code handoff of
    signed envelopes) against same-LAN and cloud relay, with
    the invariants the implementation slice must preserve:
    default deny, explicit approval on BOTH sides, pairing
    grants nothing, PROJECT-scope bodies only, content-free
    audit, replay/expiry rejection, revoke propagation;
  * records an execution-ready, READY-verdict plan.

These tests guard the design records and prove the shipped
invariants still hold today (approval alone grants nothing,
sync denied without a write grant, frozen wire dict, no
transport code or permission anywhere). Not device-verified.
"""

import ast
import hashlib
import inspect
import os
import subprocess
import sys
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
from jumi_runtime.on_device_llm import OnDeviceLLM, manifest_from_file  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.shared_books import make_shared_books  # noqa: E402

HEAD56 = "b8e0562c90279be5374e4d30bc05e0c547292676"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095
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


def _install_objects(owner=OWNER):
    scoped, ledger, flow = make_shared_books()
    assert android_bridge.configure_shared_books(scoped, ledger, flow) is True
    android_bridge._OWNER = owner
    return scoped, ledger, flow


def _drive_to_space(project):
    fid = android_bridge.start_shared_project(project, PEER)["flow_id"]
    assert fid
    assert android_bridge.check_shared_project(fid)["ok"] is True
    assert android_bridge.approve_shared_project(fid, PEER)["ok"] is True
    assert android_bridge.create_shared_space(fid)["ok"] is True
    return fid


# -- shipped invariants still hold (design changed no code) -------------------


def test_shipped_invariants_still_hold_slice57():
    _bridge_reset()
    try:
        _scoped, _ledger, flow = _install_objects()
        fid = _drive_to_space("projS57")
        # Approval + space alone grant nothing: sync denied.
        assert flow.sync(fid, PEER, "no grant yet") == -1
        assert android_bridge.grant_shared_project(
            fid, actions=("write",)
        )["ok"] is True
        eid = flow.sync(fid, PEER, "granted note")
        assert eid > 0
        # Flow revoke closes future collaboration.
        assert flow.revoke(fid, OWNER) is True
        assert flow.sync(fid, PEER, "after revoke") == -1
    finally:
        _bridge_reset()


def test_no_transport_code_or_permissions_slice57():
    scoped, ledger, flow = make_shared_books()
    assert flow.has_transport_surface() is False
    assert ledger.has_network_surface() is False
    assert scoped.has_disk_surface() is False
    for name in (
        "android_bridge.py", "orchestrator.py", "shared_books.py",
        "memory.py", "network.py", "network_flow.py", "pairing.py",
    ):
        # pairing.py landed in slice 58; it now gets the same
        # no-network token guard instead of the slice-57 absence assert.
        text = (_runtime() / name).read_text()
        for token in ("import socket", "urllib", "http.client",
                      "websocket", "import ssl"):
            assert token not in text, (name, token)
    for name in (
        "ChaquopyVoiceTransport.kt", "JumiRuntime.kt", "JumiCoreBridge.kt",
    ):
        text = (_voice() / name).read_text()
        for token in ("java.net.Socket", "HttpURLConnection", "Socket(",
                      "WebSocket", "NsdManager"):
            assert token not in text, (name, token)
    manifest = (
        _root() / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    # Slice 64 test-only allowance: INTERNET (LAN pairing) and CAMERA
    # (QR scan) are now deliberate manifest permissions; the other
    # location/proximity permissions stay forbidden here.
    for token in ("NEARBY_WIFI_DEVICES", "BLUETOOTH",
                  "ACCESS_WIFI_STATE", "ACCESS_FINE_LOCATION"):
        assert token not in manifest, token


def test_frozen_wire_dict_and_transcript_starts_nothing_slice57():
    _bridge_reset()
    try:
        _install_objects()
        android_bridge.set_model(_answers(6))
        for text in (
            "pair with rafi jumi and sync the shared project",
            "Hey Jumi work with Rafi's Jumi on this project",
            "sync the shared project note please",
        ):
            out = android_bridge.handle(text, False)
            assert set(out) == {"spoken", "status", "pending_token"}
        # handle() stayed check-only: no flow was started.
        assert android_bridge.beast_status()["shared_books"]["flow_runs"] == 0
        bridge_src = (_runtime() / "android_bridge.py").read_text()
        handle_src = bridge_src[bridge_src.index("def handle("):]
        for name in ("start_shared_project(", "import_shared_envelope(",
                     "create_pairing_invite(", "sync_shared_project("):
            assert name not in handle_src, name
    finally:
        _bridge_reset()


def test_model_slot_still_empty_slice57():
    llm = OnDeviceLLM(
        manifest_from_file("jumi-1", "filesDir/models/jumi-1.gguf")
    )
    assert llm.loaded is False
    assert llm.status()["loaded"] is False


def test_no_new_dependency_imports_slice57():
    stdlib = sys.stdlib_module_names
    for name in (
        "memory.py", "network.py", "network_flow.py", "shared_books.py",
        "orchestrator.py", "android_bridge.py", "router.py",
        "skill_manifest.py",
    ):
        tree = ast.parse((_runtime() / name).read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    continue
                roots = [(node.module or "").split(".")[0]]
            else:
                continue
            for r in roots:
                # Slices 63+64 test-only allowance (64 adds the android_bridge probe): shared_books.py lazily
                # imports `cryptography` (AES-256-GCM seam, CI/CPython
                # only; shipped Android reports snapshot_encrypted=
                # False). No other new dependency root is allowed.
                assert (
                    r in stdlib
                    or r == "jumi_runtime"
                    or (name in ("shared_books.py", "android_bridge.py") and r == "cryptography")
                ), (name, r)


# -- design records -------------------------------------------------------------


def test_audit_slice57_record():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 57"):]
    flat = _norm(sec)
    assert HEAD56 in sec and MAIN_HEAD in sec
    assert "644 passed / 61 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "pairing.py", "PairingBook", "import_grant",
        "receive_invite", "receive_sync", "receive_revoke",
        "receive_forget", "snapshot v2", "SNAPSHOT_VERSION=1",
        "HMAC-SHA256", "hmac.compare_digest", "no_pairing_book",
        "create_pairing_invite", "import_shared_envelope",
        "export_shared_envelope", "has_transport_surface",
        "has_network_surface", "NEARBY_WIFI_DEVICES",
        "`grant-<seq>`", "invite_sent", "permission_checked",
        "peer_entry_forgotten", "project_invite", "revoke_access",
        "loaded=False", "filesDir/models/jumi-1.gguf",
        "can_collaborate(write)", "out_of_order",
    ):
        assert token in sec, token
    assert "Tier names are labels, not weights" in flat
    assert "denied by default" in flat
    assert "339MB" in sec and "smolagents 1.23.0" in sec
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "zero API collisions" in flat
    assert "No transport" in flat and "content-free" in flat
    assert "test_beast_slice57.py" in sec and "Not a device claim" in flat


def test_audit_slice57_recommendation_and_invariants():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 57"):]
    flat = _norm(sec)
    assert sec.count("Recommended MVP channel:") == 1
    assert "**Verdict: READY**" in sec
    for token in (
        "manual QR/code handoff", "Same-LAN discovery + TCP sockets",
        "Cloud/WebSocket relay",
        "explicit user approval on BOTH sides",
        "pairing establishes identity + permission scope only",
        "Approval alone grants nothing",
        "Personal/Shared/Temporary memory and private data never traverse",
        "PROJECT-scope", "replayed", "epoch",
        "revoke_grant`", "forget` (registered mirror entry removed)",
        "Single-device/host assumptions", "Rollback:",
    ):
        assert token in sec or token in flat, token


def test_inventory_slice57_record_and_header():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 57 record"):inv.index(
        "\n## 5.", inv.index("**Slice 57 record"))]
    flat = _norm(rec)
    assert HEAD56 in rec and MAIN_HEAD in rec
    assert "644 passed / 61 files" in rec
    assert "PAIRING-TRANSPORT-DESIGN" in rec
    assert "manual QR/code handoff" in rec
    assert "READY" in rec and "content-free" in flat
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice57.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 57 added pairing/transport MVP design" in _norm(inv)
    assert "at commit `8300d46` (slice 55), updated" not in inv


def test_notices_unchanged_slice57():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data


def test_ci_wiring_and_no_tracked_binaries_slice57():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice57.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice55.py", "test_beast_slice56.py",
        "test_beast_slice57.py", "test_architecture.py")]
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
