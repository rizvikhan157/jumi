"""Slice 59 tests: minimal UI caller surface only.

On top of slice 58 (97ab4d0), wiring only - the existing app UI
now invokes the already-built pairing/transport (signed-envelope
manual QR/code handoff) and shared-project flow surfaces:

  * `SharedProjectsActivity` calls the fifteen slice 53-58
    wrappers through `JumiCoreBridge.SharedProjectTransport`,
    obtained from `JumiRuntime.install` - both Kotlin hosts
    implement the interface (override, defaults declared once),
    so caller parity holds with no compile-time runtime type;
  * MainActivity button, manifest registration (exported=false)
    and string resources are the only new entry points; blank
    fields pass null/blank and every gate stays fail-closed in
    Python (`no_shared_books` / `no_pairing_book`), with an
    honest unavailable state when no runtime is installed;
  * replies render content-free ids/state, the signed envelope
    is the one handoff payload shown, the frozen three-key wire
    dict is unchanged and transcript text starts nothing; no
    new channel, permission or dependency arrived.

Not device-verified: no Pixel step is proposed or requested.
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))
from types import SimpleNamespace

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.on_device_llm import OnDeviceLLM, manifest_from_file  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.shared_books import make_shared_books  # noqa: E402

HEAD58 = "97ab4d04af36b035e282fd74e0417a1007267f33"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095
OWNER = "jumi-a"
PEER = "jumi-b"

WRAPPERS = [
    ("start_shared_project", "startSharedProject"),
    ("check_shared_project", "checkSharedProject"),
    ("approve_shared_project", "approveSharedProject"),
    ("create_shared_space", "createSharedSpace"),
    ("grant_shared_project", "grantSharedProject"),
    ("sync_shared_project", "syncSharedProject"),
    ("revoke_shared_project", "revokeSharedProject"),
    ("revoke_shared_grant", "revokeSharedGrant"),
    ("forget_shared_project_entry", "forgetSharedProjectEntry"),
    ("shared_project_status", "sharedProjectStatus"),
    ("create_pairing_invite", "createPairingInvite"),
    ("accept_pairing_invite", "acceptPairingInvite"),
    ("confirm_pairing", "confirmPairing"),
    ("export_shared_envelope", "exportSharedEnvelope"),
    ("import_shared_envelope", "importSharedEnvelope"),
]


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = float(now)

    def __call__(self):
        return self.now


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
        label: (_voice() / name).read_text()
        for label, name in (
            ("ChaquopyVoiceTransport", "ChaquopyVoiceTransport.kt"),
            ("JumiRuntime", "JumiRuntime.kt"),
        )
    }


def _activity():
    return (_voice() / "SharedProjectsActivity.kt").read_text()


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


def _install_bridge_books(owner, with_pairing=True):
    scoped, ledger, flow = make_shared_books()
    book = PairingBook() if with_pairing else None
    assert android_bridge.configure_shared_books(
        scoped, ledger, flow, book
    ) is True
    android_bridge._OWNER = owner
    return scoped, ledger, flow, book


def _device(owner):
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    book = PairingBook(clock=clock)
    orch = Orchestrator(
        owner=owner, clock=clock, scoped_memory=scoped,
        network_ledger=ledger, shared_project_flow=flow, pairing_book=book,
    )
    return SimpleNamespace(
        owner=owner, clock=clock, scoped=scoped, ledger=ledger, flow=flow,
        book=book, orch=orch,
    )


# -- UI caller wiring ----------------------------------------------------------


def test_ui_caller_invokes_every_shared_surface_slice59():
    activity = _activity()
    for _py, camel in WRAPPERS:
        assert f"it.{camel}(" in activity, camel
    assert "JumiRuntime.install(applicationContext)" in activity
    assert "as? JumiCoreBridge.SharedProjectTransport" in activity
    # Content-free rendering plus the one envelope handoff payload.
    for token in (
        "reply.ok", "reply.reason", "reply.flowId", "reply.projectId",
        "reply.state", "reply.grantPresent", "reply.entryId",
        "reply.grantId", "reply.pairingId", "reply.kind",
        "reply.envelope", "setTextIsSelectable(true)",
        "runOnUiThread { showReply(reply) }",
    ):
        assert token in activity, token
    # The caller never touches the transcript path, a concrete
    # runtime type, or the python-side passthrough names directly.
    assert "ChaquopyVoiceTransport" not in activity
    assert ".handle(" not in activity
    for py_name, _camel in WRAPPERS:
        assert f'"{py_name}"' not in activity, py_name


def test_ui_caller_entry_points_main_manifest_strings_slice59():
    main = (_voice() / "MainActivity.kt").read_text()
    for token in (
        "SharedProjectsActivity::class.java",
        "onOpenSharedProjects",
        "sharedProjectsButton",
        "R.string.shared_projects_button",
    ):
        assert token in main, token
    manifest = (
        _root() / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    assert ".SharedProjectsActivity" in manifest
    assert "@string/shared_projects_title" in manifest
    strings = (
        _root() / "platform/android-voice/app/src/main/res/values/strings.xml"
    ).read_text()
    activity = _activity()
    for res in sorted(set(re.findall(r"R\.string\.(\w+)", activity))):
        assert f'name="{res}"' in strings, res
    for name in (
        "shared_projects_button", "shared_projects_title", "shared_intro",
        "shared_unavailable", "shared_pairing_invite_button",
        "shared_import_button", "shared_export_button",
    ):
        assert f'name="{name}"' in strings, name


def test_both_hosts_implement_shared_transport_slice59():
    bridge = (_voice() / "JumiCoreBridge.kt").read_text()
    assert "interface SharedProjectTransport" in bridge
    iface = bridge[
        bridge.index("interface SharedProjectTransport"):
        bridge.index("private var transport")
    ]
    for _py, camel in WRAPPERS:
        assert f"fun {camel}(" in iface, camel
    assert "ttlSeconds: Int? = null" in iface
    for label, text in _hosts().items():
        # Slice 61: hosts now also implement HomeStatusTransport.
        assert "JumiCoreBridge.SharedProjectTransport" in text, label
        assert "JumiCoreBridge.HomeStatusTransport" in text, label
        for py_name, camel in WRAPPERS:
            assert text.count(f'"{py_name}"') == 1, (label, py_name)
            assert text.count(f"override fun {camel}(") == 1, (label, camel)
        seg = text[
            text.index("override fun startSharedProject"):
            text.index("private fun sharedCall(")
        ]
        # Defaults live on the interface once; implementations carry none.
        assert "= null" not in seg, label
        assert 'listOf("write")' not in seg, label


# -- fail-closed through the caller surface ------------------------------------


def test_fail_closed_through_caller_surface_slice59():
    _bridge_reset()
    try:
        # No books installed: the bridge surfaces the caller drives
        # fail closed before any pairing exists.
        r = android_bridge.create_pairing_invite(PEER)
        assert r["ok"] is False and r["reason"] == "no_shared_books"
        assert r["envelope"] is None
        r = android_bridge.accept_pairing_invite("{}")
        assert r["ok"] is False and r["reason"] == "no_shared_books"
        r = android_bridge.import_shared_envelope("{}")
        assert r["ok"] is False and r["reason"] == "no_shared_books"
        # Books without a pairing book: still fail closed.
        _install_bridge_books(OWNER, with_pairing=False)
        r = android_bridge.create_pairing_invite(PEER)
        assert r["ok"] is False and r["reason"] == "no_pairing_book"
        assert r["envelope"] is None
        r = android_bridge.import_shared_envelope("{}")
        assert r["ok"] is False and r["reason"] == "no_pairing_book"
        # Blank handed-in envelopes (an empty UI field) deny, never pair.
        _install_bridge_books(OWNER, with_pairing=True)
        for fn in (
            lambda: android_bridge.accept_pairing_invite(""),
            lambda: android_bridge.confirm_pairing(""),
            lambda: android_bridge.import_shared_envelope(""),
        ):
            out = fn()
            assert out["ok"] is False and out["envelope"] is None, out
    finally:
        _bridge_reset()
    # UI side with no runtime installed: honest unavailable branch.
    activity = _activity()
    assert "transport == null" in activity
    assert "R.string.shared_unavailable" in activity
    assert 'reason = "caller_error"' in activity


def test_pairing_handshake_through_bridge_caller_surface_slice59():
    _bridge_reset()
    try:
        _scoped, _ledger, _flow, book = _install_bridge_books(OWNER, True)
        invite = android_bridge.create_pairing_invite(
            PEER, pairing_id="pair-59", nonce="nonce-a-59"
        )
        assert invite["ok"] is True and invite["kind"] == "pair_invite"
        assert invite["pairing_id"] == "pair-59" and invite["envelope"]
        other = _device(PEER)
        accept, reason, pid = other.orch.accept_pairing_invite(
            invite["envelope"], nonce="nonce-b-59"
        )
        assert reason == "ok" and pid == "pair-59" and accept
        confirm = android_bridge.confirm_pairing(accept)
        assert confirm["ok"] is True and confirm["kind"] == "pair_confirm"
        assert confirm["envelope"]
        ok, reason, _meta = other.orch.import_shared_envelope(
            confirm["envelope"]
        )
        assert ok is True and reason == "ok"
        assert book.find_pairing(OWNER, PEER).state == "paired"
        assert other.book.find_pairing(PEER, OWNER).state == "paired"
        for reply in (invite, confirm):
            assert "text" not in reply and "body" not in reply
    finally:
        _bridge_reset()


# -- frozen wire / model slot / no network --------------------------------------


def test_frozen_wire_transcript_starts_nothing_slice59():
    _bridge_reset()
    try:
        _scoped, _ledger, _flow, book = _install_bridge_books(OWNER, True)
        android_bridge.set_model(_answers(6))
        for text in (
            "create a pairing invite for jumi-b please",
            "import this envelope and sync the shared project",
            "open shared projects and pair with jumi-b please",
        ):
            out = android_bridge.handle(text, False)
            assert set(out) == {"spoken", "status", "pending_token"}
        status = android_bridge.beast_status()["shared_books"]
        assert status["flow_runs"] == 0
        assert status["scoped_entries"] == 0
        assert book.records() == []
    finally:
        _bridge_reset()


def test_model_slot_no_network_and_manifest_slice59():
    llm = OnDeviceLLM(
        manifest_from_file("jumi-1", "filesDir/models/jumi-1.gguf")
    )
    assert llm.loaded is False
    assert llm.status()["loaded"] is False
    kotlin_files = [
        "SharedProjectsActivity.kt", "ChaquopyVoiceTransport.kt",
        "JumiRuntime.kt", "JumiCoreBridge.kt", "MainActivity.kt",
    ]
    for name in kotlin_files:
        text = (_voice() / name).read_text()
        for token in (
            "java.net.Socket", "HttpURLConnection", "Socket(",
            "WebSocket", "NsdManager",
        ):
            assert token not in text, (name, token)
    manifest = (
        _root() / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    # Slice 64 test-only allowance: INTERNET (LAN pairing) and CAMERA
    # (QR scan) are now deliberate manifest permissions; the other
    # location/proximity permissions stay forbidden here.
    for token in (
        "NEARBY_WIFI_DEVICES", "BLUETOOTH", "ACCESS_WIFI_STATE",
        "ACCESS_FINE_LOCATION",
    ):
        assert token not in manifest, token


# -- docs / notices / CI guards --------------------------------------------------


def test_audit_slice59_record():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 59"):]
    flat = _norm(sec)
    assert HEAD58 in sec and MAIN_HEAD in sec
    assert "672 passed / 63 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "UI-CALLER-SURFACE", "SharedProjectsActivity",
        "SharedProjectTransport", "JumiRuntime.install",
        "createPairingInvite", "acceptPairingInvite",
        "confirmPairing", "exportSharedEnvelope",
        "importSharedEnvelope", "sync_shared_project",
        "shared_project_status", "create_pairing_invite",
        "import_shared_envelope", "manual QR/code handoff",
        "no_pairing_book", "no_shared_books", "reply.envelope",
        "loaded=False", "filesDir/models/jumi-1.gguf", "339MB",
        "smolagents 1.23.0", "test_beast_slice59.py",
        "snapshot v2", "still reads v1",
    ):
        assert token in sec, token
    assert "Tier names are labels, not weights" in flat
    assert "denied by default" in flat
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "zero API collisions" in flat
    assert "content-free" in flat
    assert "Not a device claim" in flat


def test_inventory_slice59_record_and_header():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 59 record"):inv.index(
        "\n## 5.", inv.index("**Slice 59 record"))]
    flat = _norm(rec)
    assert HEAD58 in rec and MAIN_HEAD in rec
    assert "672 passed / 63 files" in rec
    assert "UI-CALLER-SURFACE" in rec
    assert "SharedProjectsActivity" in rec
    assert "SharedProjectTransport" in rec
    assert "manual QR/code handoff" in rec
    assert "content-free" in flat
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice59.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 59 added" in _norm(inv)
    assert "at commit `54697d0` (slice 57), updated" not in inv


def test_notices_unchanged_and_ci_wiring_slice59():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice59.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice58.py", "test_beast_slice59.py",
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
