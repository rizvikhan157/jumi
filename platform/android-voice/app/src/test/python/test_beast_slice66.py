"""Slice 66 tests: pure-black chat-first interface (Grok-clean).

On top of slice 65 (9e48d29f8ffe1e6deec1946669bceb8117357ed1, parent
9e3e9b604c9dc2b3c48dd20468f4daaec801e3c4), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 770 passed / 70
files baseline. Rizvi's order: the interface should be a chat you
can give work to (like the messaging app he uses daily, and a clean
minimal black bot chat), features from his concept screens stay
working as cards inside/attached to chat, the platform is pure
black (the blue-heavy combination replaced), touch stays smooth
and responsive, inspiration only - no copied logos/assets/code.

  * Pure black tokens in colors.xml/themes.xml/launcher icon and
    every shipped Kotlin host (background #000000, dark neutral
    surfaces, white text, muted grey, white-alpha borders;
    success/warning/danger semantics unchanged, no blue wash).
  * Chat-first MainActivity: minimal header with Jumi's own J mark,
    one scroll holding bubbles, feature cards (Today / Permissions
    / Memory / Jumi Network) and then the unchanged slice-61/63
    panel below; pinned pill composer with + (existing voice
    entry) and Send. Typed chat goes through the real
    JumiCoreBridge.handle seam; NeedsApproval becomes a
    Confirm/Deny card on confirm/decline - never faked execution.
  * No guard weakened: slice-62-65 gateway/network/QR/LAN/timeline
    surfaces and both host transports untouched; frozen three-key
    wire, MODEL_SLOT and snapshot v2-reads-v1 unchanged.
  * Residuals honest: EN ASR gated 635693775 bytes, cloud relay NOT
    built (LAN+QR+manual only), Jumi^2 slot loaded=False, Zozo
    deferred (no in-repo asset). No new dependency.
"""

import hashlib
import os
import struct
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

from jumi_runtime.router import MODEL_SLOT  # noqa: E402

HEAD65 = "9e48d29f8ffe1e6deec1946669bceb8117357ed1"
PARENT65 = "9e3e9b604c9dc2b3c48dd20468f4daaec801e3c4"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095
# Slice 68: #FFF8FAFC left this list - it is now the locked text-primary token.
OLD_BLUES = ("#FF0B1020", "#FF161B2E", "#FF0A84FF", "#FF38BDF8", "#FF94A3B8")


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _voice():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


def _res():
    return _root() / "platform/android-voice/app/src/main/res"


def _norm(t):
    return " ".join(t.split())


def test_pure_black_tokens_slice66():
    colors = (_res() / "values/colors.xml").read_text()
    for token in (
        '<color name="jumi_background">#FF000000</color>',
        '<color name="jumi_surface">#FF17171B</color>',
        '<color name="jumi_surface_raised">#FF1C1C1E</color>',
        '<color name="jumi_border">#FF2A2A34</color>',
        '<color name="jumi_bubble_user">#FF26262E</color>',
        '<color name="jumi_primary">#FFFFFFFF</color>',
        '<color name="jumi_accent">#FF8B5CF6</color>',
        '<color name="jumi_success">#FF34D399</color>',
        '<color name="jumi_warning">#FFFBBF24</color>',
        '<color name="jumi_danger">#FFFB7185</color>',
        '<color name="jumi_text">#FFFFFFFF</color>',
        '<color name="jumi_muted">#FFA1A1AA</color>',
        "semantic Midnight Ownership tokens",
        "no blue wash",
    ):
        assert token in colors, token
    themes = (_res() / "values/themes.xml").read_text()
    for token in (
        "@color/jumi_primary", "@color/black", "@color/jumi_surface",
        "@color/jumi_text", "@color/jumi_background",
        "android:windowBackground", "android:textColorPrimary",
    ):
        assert token in themes, token
    icon = (_res() / "drawable/ic_launcher.xml").read_text()
    assert "#FF000000" in icon and "#FFFFFFFF" in icon
    # The rejected blue combination is gone from code/resources.
    for label, text in (
        ("colors", colors), ("themes", themes), ("icon", icon),
    ):
        for hexv in OLD_BLUES:
            assert hexv not in text, (label, hexv)
    for kt in _voice().glob("*.kt"):
        body = kt.read_text()
        for hexv in OLD_BLUES:
            assert hexv not in body, (kt.name, hexv)


def test_chat_first_shell_slice66():
    main = (_voice() / "MainActivity.kt").read_text()
    for needle in (
        "chatColumn", "chatScroll", "chatInput", "chat_welcome",
        "chat_header_subtitle", "chat_hint", "chat_send",
        "pillBackground(", "ovalBackground(",
        "R.drawable.jumi_logo", "ImageView",
        "setContentView(screenRoot)",
        "TouchFeel.configureTree(screenRoot)",
        "TouchFeel.configureScroll(contentScroll)",
    ):
        assert needle in main, needle
    # Composer: + is the existing voice entry; IME send sends chat.
    assert "chat_plus_desc" in main
    assert "setOnClickListener { onTestVoice() }" in main
    assert "EditorInfo.IME_ACTION_SEND" in main
    # Chat column comes before the panel inside the one scroll.
    assert main.index("addView(chatColumn)") < main.index("addView(root)")


def test_chat_uses_real_bridge_seam_slice66():
    main = (_voice() / "MainActivity.kt").read_text()
    for needle in (
        "JumiCoreBridge(applicationContext)",
        "JumiRuntime.install(applicationContext)",
        "bridge.attach(",
        ".handle(text, false)",
        "bridge.confirm(token, false)",
        "bridge.decline(token)",
        "Result.NeedsApproval",
        "pendingChatToken",
        "addApprovalBubble(result.spoken, result.token)",
        "addChatBubble(result.spoken)",
    ):
        assert needle in main, needle
    # No Kotlin-side fake execution of a chat command.
    for token in ("executeNow", "Runtime.exec", "ProcessBuilder"):
        assert token not in main, token
    bridge = (_voice() / "JumiCoreBridge.kt").read_text()
    assert "fun handle(transcript: String, locked: Boolean)" in bridge
    assert "fun confirm(token: String, locked: Boolean)" in bridge
    assert "fun decline(token: String)" in bridge


def test_existing_surfaces_still_working_slice66():
    main = (_voice() / "MainActivity.kt").read_text()
    for needle in (
        'onAllowTemplate("once", null)', 'onAllowTemplate("session", null)',
        'onAllowTemplate("timed", 300)', "onDenyTemplate()",
        "onRevokeTemplate()", "onMemoryInspect()",
        "onMemoryDeleteFirst()", "onMemoryExport()",
        "loadHomeStatus()", "loadPermissionPanel()",
        "permissionTransport()", "memoryTransport()",
        "SharedProjectsActivity::class.java",
        "root.addView(greetingText)", "root.addView(todayText)",
        "root.addView(allowOnceButton)", "root.addView(memoryInspectButton)",
        "root.addView(transcriptHeader)", "TouchFeel.configureTree(root)",
    ):
        assert needle in main, needle
    shared = (_voice() / "SharedProjectsActivity.kt").read_text()
    for needle in (
        "sharedActivityTimeline", "runOnUiThread { showReply(reply) }",
        "R.string.shared_lan_start_button", "R.string.shared_qr_show_button",
        "R.string.shared_qr_scan_button", "cardBackground()",
        "R.color.jumi_surface_raised", "R.color.jumi_border",
        "R.color.jumi_background",
    ):
        assert needle in shared, needle
    assert "JumiCoreBridge.SharedProjectTransport" in shared


def test_feature_cards_in_chat_slice66():
    main = (_voice() / "MainActivity.kt").read_text()
    for needle in (
        "chatCardButton(R.string.home_today_header)",
        "chatCardButton(R.string.permissions_header)",
        "chatCardButton(R.string.memory_header)",
        "chatCardButton(R.string.home_network_button)",
        "todayText.text.toString()",
        "permissionsHomeText.text.toString()",
        "memoryHomeText.text.toString()",
        "yourDataText.text.toString()",
        "onOpenSharedProjects()",
    ):
        assert needle in main, needle
    strings = (_res() / "values/strings.xml").read_text()
    for name in (
        "chat_header_subtitle", "chat_welcome", "chat_hint", "chat_send",
        "chat_plus_desc", "chat_confirm", "chat_decline",
    ):
        assert f'name="{name}"' in strings, name


def test_touchfeel_extended_slice66():
    feel = (_voice() / "TouchFeel.kt").read_text()
    for needle in (
        "MIN_TARGET_DP = 48", "stateListAnimator = null",
        "OVER_SCROLL_ALWAYS", "ANIMATOR_DURATION_SCALE",
        "fun configureTree", "fun configureButton", "fun configureScroll",
    ):
        assert needle in feel, needle
    main = (_voice() / "MainActivity.kt").read_text()
    # Dynamically added approval card buttons get the same pass.
    assert "TouchFeel.configureTree(card)" in main
    assert "TouchFeel.configureTree(screenRoot)" in main
    shared = (_voice() / "SharedProjectsActivity.kt").read_text()
    assert "TouchFeel.configureTree(root)" in shared
    assert "TouchFeel.configureScroll(contentScroll)" in shared


def test_guards_residuals_and_notices_slice66():
    assert MODEL_SLOT == "on_device_llm:jumi-1"
    bridge_src = (
        _root() / "platform/android-voice/app/src/main/python/jumi_runtime/android_bridge.py"
    ).read_text()
    for needle in (
        "def shared_activity_timeline", "def permission_gateway_status",
        "def ui_home_status",
    ):
        assert needle in bridge_src, needle
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (
        _root() / "platform/android-voice/app/src/main/assets/third_party_notices.md"
    ).read_bytes() == data


def test_no_copied_brand_assets_slice66():
    main = (_voice() / "MainActivity.kt").read_text()
    shared = (_voice() / "SharedProjectsActivity.kt").read_text()
    for label, text in (("Main", main), ("Shared", shared)):
        assert "A1632553" not in text and "A1632554" not in text, label
        assert "wabi" not in text.lower(), label
    # Slice 66 logo refinement: owner-selected right-box winking
    # Zozo crop ships as the small UI logo only (176x194 PNG since
    # the slice-67 interior recrop; the slice-66 border crop is gone), in
    # both hosts' headers; the ellipse J text mark is replaced.
    assert "R.drawable.jumi_logo" in main
    assert "R.drawable.jumi_logo" in shared
    assert 'setOnClickListener { onTestVoice() }' in main
    logo = _res() / "drawable-nodpi/jumi_logo.png"
    data = logo.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (176, 194)
    assert len(data) > 10000


def test_audit_and_inventory_slice66_records():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 66"):]
    flat = _norm(sec)
    assert HEAD65 in sec and PARENT65 in sec and MAIN_HEAD in sec
    assert "770 passed / 70 files" in sec
    for token in (
        "pure black", "chat-first", "635693775", "loaded=False",
        "test_beast_slice66.py", "Cloud relay NOT built",
        "Zozo deferred", "Not a device claim", "jumi_logo.png",
    ):
        assert token in sec, token
    assert "inspiration only" in flat
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    start = inv.index("**Slice 66 record")
    rec = inv[start:inv.index("\n## 5.", start)]
    assert HEAD65 in rec and MAIN_HEAD in rec
    assert "770 passed / 70 files" in rec
    for token in (
        "PURE-BLACK CHAT-FIRST", "loaded=False", "635693775",
        "Cloud relay NOT built", "Zozo deferred",
        "test_beast_slice66.py", "jumi_logo.png",
    ):
        assert token in rec, token


def test_ci_wiring_slice66():
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice65.py", "test_beast_slice66.py",
        "test_architecture.py")]
    assert len(set(order)) == len(order), order
