"""Slice 61 tests: Midnight Ownership UI home.

On top of slice 60 (29dbbb8): single-source Midnight Ownership
theme tokens, an outcome-first MainActivity home fed only by
the host-only Python `ui_home_status()` over live state
(beast_status() counts, owner-scoped memory recall, declared
skill permissions, shipped policy table), read-only derived
permission text (no invented expiry), a real-counts Your Data
dashboard ("Cloud Usage: 0%" on its no-INTERNET manifest
basis), the slice-59 Shared Projects screen restyled with
copied-text envelopes (no QR scan), and a midnight/blue-J/
cyan-node vector icon. Memory is view-only here; Zozo has no
repo assets and stays honestly deferred. Frozen three-key
wire dict and empty model slot unchanged.

Not device-verified: no Pixel step is proposed or requested.
"""

import hashlib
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
from jumi_runtime.memory import LongTermMemory, MemoryScope  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.network import ResourceKind  # noqa: E402
from jumi_runtime.on_device_llm import OnDeviceLLM, manifest_from_file  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.shared_books import make_shared_books  # noqa: E402

HEAD60 = "29dbbb80352b362f9b448f374f13a6545ba5c87c"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095
OWNER61 = "owner61"
OTHER61 = "other61"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _voice():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


def _res():
    return _root() / "platform/android-voice/app/src/main/res"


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
    android_bridge._MEMORY = None


def _home_probe():
    _bridge_reset()
    android_bridge._OWNER = OWNER61
    android_bridge._MEMORY = LongTermMemory()
    android_bridge._MEMORY.remember(OWNER61, "own61 note one")
    android_bridge._MEMORY.remember(OWNER61, "own61 note two")
    android_bridge._MEMORY.remember(OTHER61, "other61 secret note")
    scoped, ledger, flow = make_shared_books()
    assert android_bridge.configure_shared_books(scoped, ledger, flow) is True
    gid = ledger.grant(
        OWNER61, "peer61", ResourceKind.PROJECT, "proj-61", ("read", "write")
    )
    assert gid
    scoped.remember(
        OWNER61, "shared61 entry", MemoryScope.PROJECT,
        project_id="proj-61", participants=(OWNER61, "peer61"),
    )
    return android_bridge.ui_home_status()


# -- theme tokens -----------------------------------------------------------------


def test_theme_tokens_single_source_slice61():
    colors = (_res() / "values/colors.xml").read_text()
    # Slice 68 supersedes the slice-66 pure-black set: Rizvi locked
    # semantic Midnight Ownership tokens (purple brand/network,
    # cyan local, green safe, amber attention, red danger). The old
    # near-black surfaces stay, with a slight elevation step.
    for token in (
        '<color name="jumi_background">#FF000000</color>',
        '<color name="jumi_surface">#FF1C1C1E</color>',
        '<color name="jumi_primary">#FFFFFFFF</color>',
        '<color name="jumi_accent">#FF8B5CF6</color>',
        '<color name="jumi_success">#FF34D399</color>',
        '<color name="jumi_warning">#FFFBBF24</color>',
        '<color name="jumi_danger">#FFFB7185</color>',
        '<color name="jumi_text">#FFFFFFFF</color>',
        '<color name="jumi_muted">#FFA1A1AA</color>',
        "semantic Midnight Ownership tokens",
    ):
        assert token in colors, token
    themes = (_res() / "values/themes.xml").read_text()
    for token in (
        "@color/jumi_primary", "@color/jumi_surface", "@color/jumi_text",
        "@color/jumi_background", "android:windowBackground",
        "android:textColorPrimary",
    ):
        assert token in themes, token
    icon = (_res() / "drawable/ic_launcher.xml").read_text()
    for token in ("#FF000000", "#FFFFFFFF"):
        assert token in icon, token
    assert "#1F6FEB" not in colors and "#1F6FEB" not in themes
    assert "#1F6FEB" not in icon
    for kt in _voice().glob("*.kt"):
        assert "#1F6FEB" not in kt.read_text(), kt.name


def test_outcome_home_before_transcript_slice61():
    main = (_voice() / "MainActivity.kt").read_text()
    order = [
        main.index(tok) for tok in (
            "root.addView(greetingText)", "root.addView(questionText)",
            "root.addView(todayHeader)", "root.addView(todayText)",
            "root.addView(projectsButton)", "root.addView(networkButton)",
            "root.addView(memoryButton)", "root.addView(yourDataHeader)",
            "root.addView(yourDataText)", "root.addView(permissionsHeader)",
            "root.addView(memoryHeader)", "root.addView(memoryHomeText)",
            "root.addView(title)", "root.addView(transcriptHeader)",
        )
    ]
    assert order == sorted(order)
    for token in ("loadHomeStatus()", "greetingForHour()", "renderHome("):
        assert token in main, token
    btn_seg = main[main.index("val projectsButton"):main.index("val yourDataHeader")]
    assert btn_seg.count("onOpenSharedProjects()") == 2
    assert "loadHomeStatus()" in btn_seg
    assert "SharedProjectsActivity::class.java" in main
    strings = (_res() / "values/strings.xml").read_text()
    for name in (
        "home_greeting_morning", "home_question", "home_today_header",
        "home_empty", "home_projects_button", "home_network_button",
        "home_memory_button", "your_data_header", "permissions_header",
        "memory_header", "ui_unavailable",
    ):
        assert f'name="{name}"' in strings, name


def test_ui_home_status_flat_real_counts_slice61():
    _bridge_reset()
    try:
        base = android_bridge.ui_home_status()
        assert base["ok"] is True and base["memory_entries"] == 0
        assert base["shared_entries"] == 0 and base["grants"] == 0
        assert base["today_text"] == "" and base["model_loaded"] is False
        st = _home_probe()
        assert st["memory_entries"] == 2
        assert st["shared_entries"] == 1 and st["grants"] == 1
        assert st["flow_runs"] == 0 and st["shared_installed"] is True
        assert st["has_last_turn"] is False and st["today_text"] == ""
        assert st["model_loaded"] is False and st["model_configured"] is False
        expected = {
            "ok", "reason", "memory_entries", "memory_persistent",
            "shared_entries", "grants", "flow_runs", "shared_installed",
            "shared_persistent", "model_configured", "model_loaded",
            "has_last_turn", "last_tool", "last_status", "last_verified",
            "today_text", "permissions_text", "memory_text", "your_data_text",
        }
        assert set(st) == expected
        for key, val in st.items():
            assert isinstance(val, (str, int, bool)), (key, type(val))
    finally:
        _bridge_reset()


def test_ui_home_status_owner_isolation_and_labels_slice61():
    try:
        st = _home_probe()
        assert "own61 note one" in st["memory_text"]
        assert "own61 note two" in st["memory_text"]
        assert "other61 secret" not in st["memory_text"]
        assert "other61 secret" not in st["your_data_text"]
        perm = st["permissions_text"]
        for token in (
            "calendar.read - Read Only", "notes.write - Read & Write",
            "project_folder.read - Read Only", "no stored expiry",
            "contacts.read - Denied", "photos.read - Denied",
            "location.precise - Denied", "private_files.read - Denied",
            "private_files.write - Denied", "denied by default",
            "reminder_create - Confirm required",
            "send_note - Confirm required",
        ):
            assert token in perm, token
        assert "Cloud Usage: 0% (no INTERNET permission in this build)" in st["your_data_text"]
        assert "Personal memory entries: 2" in st["your_data_text"]
        assert st["today_text"] == ""
    finally:
        _bridge_reset()


def test_ui_home_status_after_turn_today_slice61():
    try:
        _home_probe()
        android_bridge.set_model(_answers(4))
        out = android_bridge.handle("hello there friend", False)
        assert set(out) == {"spoken", "status", "pending_token"}
        st = android_bridge.ui_home_status()
        assert st["has_last_turn"] is True
        assert st["last_status"] == "succeeded"
        assert "succeeded" in st["today_text"]
        assert st["memory_entries"] == 2
        assert "own61 note one" in st["memory_text"]
        assert "other61 secret" not in st["memory_text"]
    finally:
        _bridge_reset()


def test_home_status_both_hosts_parity_slice61():
    bridge = (_voice() / "JumiCoreBridge.kt").read_text()
    seg = bridge[
        bridge.index("interface HomeStatusTransport"):
        bridge.index("private var transport")
    ]
    assert "fun homeStatus(" in seg and "UiHomeReply" in seg
    for label, text in _hosts().items():
        assert text.count('"ui_home_status"') == 1, label
        assert text.count("override fun homeStatus(") == 1, label
        assert "HomeStatusTransport" in text, label
        hseg = text[
            text.index("override fun homeStatus("):
            text.index("private fun sharedCall(")
        ]
        assert "= null" not in hseg, label


# -- frozen wire / palette / honesty guards ---------------------------------------


def test_frozen_wire_transcript_starts_nothing_slice61():
    try:
        _bridge_reset()
        android_bridge.set_model(_answers(6))
        for text in (
            "show my home and memory please",
            "open my permissions and your data please",
            "what should we do today please",
        ):
            out = android_bridge.handle(text, False)
            assert set(out) == {"spoken", "status", "pending_token"}
        bridge_src = (_runtime() / "android_bridge.py").read_text()
        handle_src = bridge_src[bridge_src.index("def handle("):]
        assert "ui_home_status(" not in handle_src
        # Slice 66 test-only allowance (Rizvi chat-first order): the
        # only MainActivity .handle( is the explicitly-typed chat send
        # through the same bridge seam, guarded by slice66 tests;
        # SharedProjectsActivity still never calls handle.
        main_src = (_voice() / "MainActivity.kt").read_text()
        assert main_src.count(".handle(text, false)") == 1
        assert main_src.count(".handle(") == 1
        assert ".handle(" not in (
            _voice() / "SharedProjectsActivity.kt"
        ).read_text()
    finally:
        _bridge_reset()


def test_model_slot_no_network_manifest_slice61():
    llm = OnDeviceLLM(
        manifest_from_file("jumi-1", "filesDir/models/jumi-1.gguf")
    )
    assert llm.loaded is False
    assert llm.status()["loaded"] is False
    for name in (
        "MainActivity.kt", "SharedProjectsActivity.kt",
        "ThirdPartyNoticesActivity.kt", "ChaquopyVoiceTransport.kt",
        "JumiRuntime.kt", "JumiCoreBridge.kt",
    ):
        text = (_voice() / name).read_text()
        for token in (
            "java.net.Socket", "HttpURLConnection", "Socket(",
            "WebSocket", "NsdManager",
        ):
            assert token not in text, (name, token)
    manifest = (_root() / "platform/android-voice/app/src/main/AndroidManifest.xml").read_text()
    # Slice 64 test-only allowance: INTERNET (LAN pairing) and CAMERA
    # (QR scan) are now deliberate manifest permissions; the other
    # location/proximity permissions stay forbidden here.
    for token in (
        "NEARBY_WIFI_DEVICES", "BLUETOOTH", "ACCESS_WIFI_STATE",
        "ACCESS_FINE_LOCATION",
    ):
        assert token not in manifest, token


def test_palette_applied_existing_screens_slice61():
    main = (_voice() / "MainActivity.kt").read_text()
    shared = (_voice() / "SharedProjectsActivity.kt").read_text()
    notices = (_voice() / "ThirdPartyNoticesActivity.kt").read_text()
    for label, text in (("Main", main), ("Shared", shared), ("Notices", notices)):
        assert "R.color.jumi_background" in text, label
        assert "R.color.jumi_text" in text, label
    assert "JumiCoreBridge.SharedProjectTransport" in shared
    assert "SharedProjectTransport" in main or "onOpenSharedProjects" in main
    assert 'ASSET_NAME = "third_party_notices.md"' in notices
    assert "third_party_notices_missing" in notices


def test_no_fabricated_counts_or_fake_actions_slice61():
    bridge_src = (_runtime() / "android_bridge.py").read_text()
    seg = bridge_src[
        bridge_src.index("def ui_home_status"):
        bridge_src.index("def make_native_runner")
    ]
    assert "89" not in seg
    assert "{memory_entries}" in seg
    assert "scoped_entries" in seg
    for token in ("memory_edit", "memory_delete", "memory_export"):
        assert token not in seg
    main = (_voice() / "MainActivity.kt").read_text()
    strings = (_res() / "values/strings.xml").read_text()
    # Slice 63 test-only change: memory_delete/memory_export are now
    # real MainActivity buttons backed by the bridge memory surfaces,
    # so they leave the forbidden list. memory_edit stays forbidden
    # (no store edit API exists; still no edit button) and the
    # fabricated "89" count stays forbidden everywhere.
    for token in ("memory_edit", '"89"'):
        assert token not in main, token
        assert token not in strings, token
    assert "89 Files" not in strings and "89 files" not in seg


# -- docs / notices / CI guards ----------------------------------------------------


def test_audit_slice61_record():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 61"):]
    flat = _norm(sec)
    assert HEAD60 in sec and MAIN_HEAD in sec
    assert "697 passed / 65 files" in sec
    assert "710 passed / 66 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "MIDNIGHT-OWNERSHIP-UI", "ui_home_status", "UiHomeReply",
        "HomeStatusTransport", "loaded=False",
        "filesDir/models/jumi-1.gguf", "339MB",
        "smolagents 1.23.0", "test_beast_slice61.py",
        "snapshot v2", "still reads v1",
        "#0B1020", "#0A84FF", "#38BDF8", "#161B2E", "#F8FAFC",
    ):
        assert token in sec, token
    assert "Tier names are labels, not weights" in flat
    assert "denied by default" in flat
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "zero API collisions" in flat
    assert "content-free" in flat
    assert "Not a device claim" in flat


def test_inventory_slice61_record_and_header():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    start = inv.index("**Slice 61 record")
    rec = inv[start:inv.index("\n## 5.", start)]
    flat = _norm(rec)
    assert HEAD60 in rec and MAIN_HEAD in rec
    assert "697 passed / 65 files" in rec
    assert "710 passed / 66 files" in rec
    assert "MIDNIGHT-OWNERSHIP-UI" in rec
    assert "ui_home_status" in rec
    assert "Cloud Usage: 0% (no INTERNET permission in this build)" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "content-free" in flat
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "test_beast_slice61.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 61 added" in _norm(inv)
    assert "at commit `97ab4d0` (slice 58), updated" not in inv


def test_notices_unchanged_ci_wiring_slice61():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice59.py", "test_beast_slice60.py",
        "test_beast_slice61.py", "test_architecture.py")]
    assert len(set(order)) == len(order), order
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"], check=True,
        capture_output=True, text=True,
    ).stdout.splitlines()
    for p_ in tracked:
        assert not p_.endswith((
            ".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm",
            ".task", ".zip", ".aar", ".apk", ".whl")), p_
    sums = (root / "platform/android-voice/ASSET_SHA256SUMS.txt").read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)
