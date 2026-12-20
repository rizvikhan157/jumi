"""Product Recovery tests (20 Dec 2026 owner directive).

Root cause proved by audit: Chaquopy Python.start() was never called
(no Application class, zero Python.start calls), so the transports
could not load the Python module and the chat fell back to the honest
"Runtime unavailable" text. Real inference additionally needs the
owner-supplied model file at filesDir/models/jumi-1.gguf, which does
not exist in this repo by design; these tests therefore require the
UI to key Ready only on modelLoaded and never fake inference.

No device, screenshot, or model claim is made here.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _read(rel):
    return (_root() / rel).read_text()


def _main():
    return _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt"
    )


def _segment(text, start, end):
    a = text.index(start)
    b = text.index(end, a)
    return text[a:b]


def _strings():
    tree = ET.parse(
        _root()
        / "platform/android-voice/app/src/main/res/values/strings.xml"
    )
    return {
        el.get("name"): (el.text or "")
        for el in tree.getroot().iter("string")
        if el.get("name")
    }


def _colors():
    tree = ET.parse(
        _root()
        / "platform/android-voice/app/src/main/res/values/colors.xml"
    )
    return {
        el.get("name"): (el.text or "").strip()
        for el in tree.getroot().iter("color")
        if el.get("name")
    }


def test_python_starts_once_in_application():
    app = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/JumiApplication.kt"
    )
    assert "class JumiApplication : Application()" in app
    assert "if (!Python.isStarted())" in app
    assert "Python.start(AndroidPlatform(this))" in app
    manifest = _read("platform/android-voice/app/src/main/AndroidManifest.xml")
    assert 'android:name=".JumiApplication"' in manifest
    # Exactly one start site across the app's Kotlin sources.
    kotlin = (
        _root()
        / "platform/android-voice/app/src/main/java/dev/jumi/voice"
    )
    starts = sum(
        path.read_text(errors="ignore").count("Python.start(")
        for path in kotlin.rglob("*.kt")
    )
    assert starts == 1


def test_directive_colour_tokens():
    colors = _colors()
    assert colors["jumi_background"] == "#FF000000"
    assert colors["jumi_surface"] == "#FF17171B"
    assert colors["jumi_surface_raised"] == "#FF1C1C1E"
    assert colors["jumi_composer_surface"] == "#FF1C1C1E"
    assert colors["ic_launcher_background"] == "#FF050505"
    assert colors["jumi_zozo_cyan"] == "#FF22D3EE"
    assert colors["jumi_text"] == "#FFFFFFFF"
    assert colors["jumi_text_secondary"] == "#FFA1A1AA"
    assert colors["jumi_accent"] == "#FF8B5CF6"
    assert colors["jumi_brand_purple"] == "#FF8B5CF6"


def test_strings_honest_states_and_composer():
    strings = _strings()
    assert strings["chat_hint"] == "Say something..."
    assert strings["chat_plus_desc"] == "Attach photos, files and more"
    assert strings["chat_header_model_missing"] == "Model not installed"
    assert strings["chat_call_desc"] == "Start a voice session with Jumi"
    assert strings["home_ready_suffix"] == "Your Jumi is ready."
    assert strings["home_ready_subtitle"] == "Private. Local. Yours."
    for name in (
        "chat_header_loading",
        "chat_header_unavailable",
        "privacy_pulse_loading",
        "privacy_pulse_unavailable",
        "privacy_pulse_model_missing",
        "home_model_missing_suffix",
        "home_runtime_unavailable_suffix",
        "chat_mic_desc",
        "chat_mic_prompt",
        "chat_mic_unavailable",
        "chat_menu_desc",
        "attach_photos",
        "attach_camera_unavailable",
        "attach_camera_unavailable_detail",
        "attach_files",
        "attach_github_import",
        "attach_share_project",
        "setup_title",
        "setup_message",
        "setup_enable_mic",
        "setup_skip",
    ):
        assert strings[name], name
    assert "Tap + for voice" not in strings["chat_welcome"]


def test_home_and_root_live_in_details_not_chat():
    main = _main()
    scroll = _segment(main, "val scrollColumn", "val contentScroll")
    assert "addView(chatColumn)" in scroll
    assert "buildHomeSection()" not in scroll
    assert "addView(root)" not in scroll
    assert main.index("detailsPanel = buildDetailsPanel()") < main.index(
        "detailsContent.addView(buildHomeSection())"
    )
    assert main.index(
        "detailsContent.addView(buildHomeSection())"
    ) < main.index("detailsContent.addView(root)")
    assert "detailsPanel.visibility = View.GONE" in main
    # One welcome bubble only; the duplicated greeting bubble is gone.
    assert main.count("addChatBubble(getString(R.string.chat_welcome))") == 1
    assert "addChatBubble(greetingForHour()" not in main


def test_ready_requires_loaded_model():
    main = _main()
    render = _segment(
        main, "private fun renderHome", "private fun permissionTransport"
    )
    assert "reply.modelLoaded" in render
    for token in (
        "R.string.chat_header_unavailable",
        "R.string.chat_header_model_missing",
        "R.string.chat_header_subtitle",
        "R.string.privacy_pulse_unavailable",
        "R.string.privacy_pulse_model_missing",
        "R.string.privacy_pulse_local",
        "R.string.home_model_missing_suffix",
        "R.string.home_runtime_unavailable_suffix",
        "R.string.home_ready_suffix",
    ):
        assert token in render, token
    load = _segment(main, "private fun loadHomeStatus", "private fun renderHome")
    assert "catch (_: Throwable)" in load
    assert 'reason = "runtime_unavailable"' in load


def test_composer_plus_mic_call_send():
    main = _main()
    composer = _segment(main, "val plusButton", "screenRoot.addView(composer)")
    order = ["addView(plusButton)", "addView(chatInput)", "addView(micButton)",
             "addView(callButton)", "addView(sendButton)"]
    positions = [composer.index(token) for token in order]
    assert positions == sorted(positions)
    assert "showAttachMenu" in composer
    assert "R.string.chat_mic_desc" in composer
    assert "startSpeechInput()" in composer
    assert "R.string.chat_call_desc" in composer
    assert composer.count("setOnClickListener { onTestVoice() }") == 1
    assert "TYPE_TEXT_FLAG_MULTI_LINE" in composer
    assert "maxLines = 5" in composer
    # Mic is real system speech-to-text; Call stays the voice session.
    assert "RecognizerIntent.ACTION_RECOGNIZE_SPEECH" in main
    assert "speechInputLauncher" in main


def test_attach_menu_real_or_honestly_unavailable():
    main = _main()
    menu = _segment(main, "private fun showAttachMenu", "private fun maybeShowFirstLaunchSetup")
    assert "photoPicker.launch(" in menu
    assert "importFilePicker.launch(" in menu
    assert "onOpenPocketRuntime()" in menu
    assert "onOpenSharedProjects()" in menu
    assert "R.string.attach_camera_unavailable_detail" in menu
    assert ".handle(" not in menu


def test_header_zozo_circle_and_menu():
    main = _main()
    header = _segment(
        main,
        "val header = LinearLayout(this).apply {",
        "screenRoot.addView(header)",
    )
    assert "R.drawable.jumi_logo" in header
    assert "ViewOutlineProvider.BACKGROUND" in header
    assert "clipToOutline = true" in header
    assert chr(0x22ee) in header
    assert "R.string.chat_menu_desc" in header
    assert "setOnClickListener { showDetails() }" in header


def test_first_launch_setup_persisted_no_bypass():
    prefs = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/JumiPrefs.kt"
    )
    assert "var setupCompleted" in prefs
    assert "KEY_SETUP_DONE" in prefs
    main = _main()
    assert "maybeShowFirstLaunchSetup()" in main
    setup = _segment(
        main, "private fun maybeShowFirstLaunchSetup", "private fun onOpenNotices"
    )
    assert "prefs.setupCompleted = true" in setup
    assert "Manifest.permission.RECORD_AUDIO" in setup
    assert "Accessibility" not in setup
    assert "ACTION_ACCESSIBILITY_SETTINGS" not in setup


def test_single_bridge_seam_preserved():
    assert _main().count(".handle(") == 1


def test_integrator_placeholder_shield_composer_surface():
    main = _main()
    # Eng4 defect: buildHomeSection initial texts are loading, never
    # the ready strings; Ready remains renderHome-only (modelLoaded gate).
    home = _segment(main, "private fun buildHomeSection", "private fun showDetails()")
    assert "R.string.chat_home_loading" in home
    assert "home_ready_suffix" not in home
    assert "home_ready_subtitle" not in home
    render = _segment(main, "private fun renderHome", "private fun permissionTransport")
    assert "R.string.home_ready_suffix" in render
    assert "R.string.home_ready_subtitle" in render
    # Eng1 wiring: composer cluster uses the composer surface token.
    composer = _segment(main, "val plusButton", "screenRoot.addView(composer)")
    assert "R.color.jumi_composer_surface" in composer
    # Shield on permission surfaces, Zozo never on the approval card.
    approval = _segment(main, "private fun addApprovalBubble", "private fun formatChatTime")
    assert "R.drawable.ic_shield_jumi" in approval
    assert "jumi_logo" not in approval
    assert "R.drawable.ic_shield_jumi" in main
