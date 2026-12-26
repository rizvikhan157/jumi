"""Mika seat contract (2026-12-20): real Apache-2.0 Mika code seated in Jumi.

Asserts the seated files carry upstream attribution, the bodies are the
upstream logic (package-only change), the Jumi glue is wired behind the
default-deny gate, and the notices record the rejected parts plainly.
No device/screen behaviour is claimed by these source checks.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))

APP = Path(__file__).resolve().parents[3]
REPO = APP.parents[2]
MIKA_DIR = APP / "src/main/java/dev/jumi/voice/phonecontrol/mika"
PIN = "5c54a5af75bea779fc9cbf75e576f0e2c7fb088e"

SEATED = [
    "A11yNodes.kt",
    "Accuracy.kt",
    "ActionPass.kt",
    "ActivityQuery.kt",
    "AgentDisplay.kt",
    "AfterTaskMarks.kt",
    "AppAccess.kt",
    "AppAccessFallback.kt",
    "AppCopies.kt",
    "AppPacePlan.kt",
    "AppPacing.kt",
    "AppSwitch.kt",
    "AppTempo.kt",
    "Approval.kt",
    "Args.kt",
    "AsciiTextKeys.kt",
    "AskPort.kt",
    "AssistScreenText.kt",
    "AudiblePlayback.kt",
    "BackAffordance.kt",
    "ChangeWait.kt",
    "ClickFallback.kt",
    "CoalescedScan.kt",
    "ColdStart.kt",
    "CommandSteer.kt",
    "ConfirmationGate.kt",
    "ContextEditMenu.kt",
    "ContextPastePolicy.kt",
    "Described.kt",
    "DeviceAccess.kt",
    "DeviceAccessJson.kt",
    "DeviceFilePolicy.kt",
    "DeviceIdentity.kt",
    "DeviceKeys.kt",
    "DeviceProfile.kt",
    "DisplayAwake.kt",
    "DisplayFrame.kt",
    "DisplayFrameGeometry.kt",
    "DisplayOrientation.kt",
    "EffectTuning.kt",
    "ElementContext.kt",
    "Feedback.kt",
    "FrameFreshness.kt",
    "FrameGrid.kt",
    "FrameMath.kt",
    "FrameTuning.kt",
    "FullscreenApp.kt",
    "GesturePacing.kt",
    "Grounding.kt",
    "GuardRules.kt",
    "Hant.kt",
    "IdleScroll.kt",
    "ImageOps.kt",
    "InjectedGestures.kt",
    "InterfaceUpdate.kt",
    "Irreversible.kt",
    "IrreversibleDetector.kt",
    "JsSource.kt",
    "JsonFields.kt",
    "KeyCombos.kt",
    "KeyInjectDenied.kt",
    "KeyInjection.kt",
    "LaunchChooser.kt",
    "LazyDisplay.kt",
    "LimitNotice.kt",
    "LinkPolicy.kt",
    "LocateRegistry.kt",
    "MainScreenLog.kt",
    "MainScreenSpill.kt",
    "Messages.kt",
    "NumericKeypadEditing.kt",
    "Observation.kt",
    "OperatingPace.kt",
    "OperationGuards.kt",
    "Origin.kt",
    "OutputClip.kt",
    "OutwardPacing.kt",
    "Pace.kt",
    "PageInfo.kt",
    "PhoneAutomationEngine.kt",
    "PhoneViewport.kt",
    "PlacePace.kt",
    "PressKeys.kt",
    "Prompts.kt",
    "RefStabilizer.kt",
    "RunProvenance.kt",
    "ScreenDiagnosis.kt",
    "ScreenInspectTree.kt",
    "ScreenJson.kt",
    "ScreenMap.kt",
    "ScreenNode.kt",
    "ScreenPort.kt",
    "ScreenRecognizer.kt",
    "ScreenRecoveryRequired.kt",
    "SettleBehind.kt",
    "ShareIntent.kt",
    "ShareableFile.kt",
    "ShellFiles.kt",
    "SplashButtons.kt",
    "SteerSignal.kt",
    "StepTimer.kt",
    "StillFrameRead.kt",
    "StridedFrame.kt",
    "Surface.kt",
    "SystemAction.kt",
    "SystemCallback.kt",
    "SystemPickers.kt",
    "TargetAppRestoreFailed.kt",
    "TextCut.kt",
    "ToolDef.kt",
    "ToolSchema.kt",
    "TouchScale.kt",
    "TreeQuality.kt",
    "TypingPacing.kt",
    "UiTree.kt",
    "UiTreeJson.kt",
    "UnseenField.kt",
    "Until.kt",
    "UntilWait.kt",
    "Untrusted.kt",
    "UrlHost.kt",
    "UserScreen.kt",
    "UserScreenMessage.kt",
    "UserScreenText.kt",
    "VisibleText.kt",
    "WheelMath.kt",
    "WheelOutcome.kt",
    "WirelessDebuggingAvailability.kt",
    "AppsAfterTask.kt",
    "AtomicFiles.kt",
    "AudioMuteLedger.kt",
    "BitmapImageOps.kt",
    "ClipboardInput.kt",
    "ConfirmDecision.kt",
    "DoEach.kt",
    "DwellStop.kt",
    "EvidenceLog.kt",
    "FieldResolver.kt",
    "KeyTools.kt",
    "LocalHosts.kt",
    "MainSplashSkip.kt",
    "NodeIds.kt",
    "PhoneGroup.kt",
    "PhoneRun.kt",
    "ScreenActions.kt",
    "ScreenGraph.kt",
    "ScreenMapGrower.kt",
    "ScreenMapRender.kt",
    "ScreenMapStore.kt",
    "ScreenReader.kt",
    "ScrollTools.kt",
    "ShareChoice.kt",
    "SplashScan.kt",
    "TextInput.kt",
]


def _read(rel):
    return (REPO / rel).read_text(encoding="utf-8")


def test_seated_files_exist_with_attribution():
    for name in SEATED:
        text = (MIKA_DIR / name).read_text(encoding="utf-8")
        assert "Apache-2.0" in text, name
        assert "wangzan101" in text, name
        assert PIN in text, name
        assert "package dev.jumi.voice.phonecontrol.mika" in text, name
        assert "com.wangzan101.mika" not in text.split("package ", 1)[0].replace(
            "wangzan101/Mika", ""
        ), name


def test_display_math_objects_present():
    frame_math = (MIKA_DIR / "FrameMath.kt").read_text(encoding="utf-8")
    assert "object FrameMath" in frame_math
    assert "fun pageChanged" in frame_math
    freshness = (MIKA_DIR / "FrameFreshness.kt").read_text(encoding="utf-8")
    assert "object FrameFreshness" in freshness
    assert "fun serve(" in freshness
    nodes = (MIKA_DIR / "A11yNodes.kt").read_text(encoding="utf-8")
    assert "fun AccessibilityNodeInfo.ancestors" in nodes
    assert "fun AccessibilityNodeInfo.selfAndAncestors" in nodes


def test_service_wires_mika_ancestors_and_freshness():
    svc = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/"
        "JumiAccessibilityMonitorService.kt"
    )
    assert "phonecontrol.mika.ancestors" in svc
    assert "phonecontrol.mika.selfAndAncestors" in svc
    assert "phonecontrol.mika.FrameFreshness" in svc
    # pre-existing contract strings must survive
    assert "phoneControlForeground(packageName, false)" in svc
    assert "if (event.isPassword)" in svc


def test_payment_stop_in_policy():
    policy = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/"
        "JumiPhoneControlPolicy.kt"
    )
    assert "fun isPaymentActionLabel" in policy
    assert "payment_action_needs_user_takeover" in policy
    assert "checkout" in policy


def test_notices_record_pin_and_rejections():
    notices = _read("THIRD_PARTY_NOTICES.md")
    assert "wangzan101/Mika" in notices
    assert PIN in notices
    assert "Apache-2.0" in notices
    assert "ConfirmationGate" in notices
    assert "Rejected / not seated" in notices
    assert "154 total" in notices
    assert "IrreversibleDetector.kt" in notices
    assert "CallSummaryGenerator" in notices
    assert "prompts/feedback/*.md" in notices
    assert "ScrollTools.kt" in notices
    assert "LocalHosts.kt" in notices
    assert "UntilWait.kt" in notices
    assert "ScreenMapStore.kt" in notices
    assert "AgentDisplay.kt" in notices
    assert "JumiScreenPort" in notices
    assert "JumiPhoneSessions" in notices


def test_main_unchanged_pin_recorded():
    # The seat must document that main stays at its pre-seat head; the
    # exact live check is done outside this test (GitHub API at push time).
    notices = _read("THIRD_PARTY_NOTICES.md")
    assert "feat/jumi-beast-architecture" in notices

def test_expanded_capability_present():
    detector = (MIKA_DIR / "IrreversibleDetector.kt").read_text(encoding="utf-8")
    assert "object IrreversibleDetector" in detector
    assert "object ClickFallback" in (MIKA_DIR / "ClickFallback.kt").read_text(encoding="utf-8")
    assert "object KeyInjectDenied" in (MIKA_DIR / "KeyInjectDenied.kt").read_text(encoding="utf-8")
    assert "object PhoneAutomationEngine" in (MIKA_DIR / "PhoneAutomationEngine.kt").read_text(encoding="utf-8")
    assert "object GuardRules" in (MIKA_DIR / "GuardRules.kt").read_text(encoding="utf-8")
    assert "object Feedback" in (MIKA_DIR / "Feedback.kt").read_text(encoding="utf-8")


def test_pruned_items_absent():
    # Pruned/deferred upstream items must not be seated as dead code; the
    # notices record the exact reason per item (see notices test above).
    for absent in [
        "AppAudioKey.kt",
        "AndroidScreen.kt",
    ]:
        assert not (MIKA_DIR / absent).exists(), absent


def test_seated_count_is_154():
    on_disk = sorted(f.name for f in MIKA_DIR.glob("*.kt"))
    assert on_disk == sorted(SEATED)
    assert len(SEATED) == 154


def test_combined_wiring_present():
    # 2026-12-20 combined architecture: JumiScreenPort implements the seated
    # Mika ScreenPort interface behind JumiPhoneControlPolicy; the session
    # dispatcher isolates per-agent state and stops pay through the seated
    # ConfirmationGate; settings dispatch executes phone_screen_action.
    port = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/"
        "JumiScreenPort.kt"
    )
    assert "class JumiScreenPort" in port
    assert ": ScreenPort" in port
    assert "canPerformAccessibilityAction" in port
    assert "ancestors(8)" in port
    assert "press_key_requires_shell_helper" in port
    sessions = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/"
        "JumiPhoneSessions.kt"
    )
    assert "object JumiPhoneSessions" in sessions
    assert "ConfirmationGate" in sessions
    assert "DeclareResult.Unsupported" in sessions
    assert "payment_action_needs_user_takeover" in sessions
    assert "PhoneAutomationEngine.find" in sessions
    svc = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/"
        "JumiAccessibilityMonitorService.kt"
    )
    assert "var instance" in svc
    assert "currentGatePermissions" in svc
    settings = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/"
        "PhoneControlSettingsActivity.kt"
    )
    assert '"phone_screen_action"' in settings
    assert "JumiPhoneSessions.execute" in settings
    cfg = _read(
        "platform/android-voice/app/src/main/res/xml/"
        "jumi_accessibility_service_config.xml"
    )
    assert 'canPerformGestures="true"' in cfg
    gate = (MIKA_DIR / "ConfirmationGate.kt").read_text(encoding="utf-8")
    assert "class ConfirmationGate" in gate
    assert "fun declare" in gate or "fun declare(" in gate


def test_track1_agent_display_hosts():
    # Public capture remains available for preview; interactive hidden
    # sessions use only the confirmed shell-uid helper bridge.
    display = (MIKA_DIR / "AgentDisplay.kt").read_text(encoding="utf-8")
    assert "class AgentDisplay(" in display
    assert "JumiVirtualDisplayHost" in display
    assert "IMikaShell" not in display
    assert "MikaLog" not in display
    host = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/"
        "JumiVirtualDisplayHost.kt"
    )
    assert "interface JumiVirtualDisplayHost" in host
    assert "class PublicVirtualDisplayHost" in host
    assert "VIRTUAL_DISPLAY_FLAG_PUBLIC" in host
    assert "VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY" in host
    assert "setLaunchDisplayId" in host
    for banned in ("FLAG_TRUSTED", "injectInputEvent", "Class.forName", "IMikaShell"):
        assert banned not in host, banned
    assert "class ShellVirtualDisplayHost" in host
    assert "bridge.createDisplay" in host
    assert "bridge.resizeDisplay" in host
    sessions = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/"
        "JumiPhoneSessions.kt"
    )
    for op in (
        '"agent_display_status"',
        '"agent_display_create"',
        '"agent_display_launch"',
        '"agent_display_release"',
    ):
        assert op in sessions, op
    assert "virtual_display_needs_capture_consent" in sessions
    assert "confirmed_wireless_debug_shell_helper" in sessions
    assert "max_hidden_displays=$MAX_HIDDEN_DISPLAYS" in sessions
    screen_port = _read("platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/JumiScreenPort.kt")
    assert "windowsOnAllDisplays" in screen_port
    assert "setDisplayId(targetDisplayId)" in screen_port
    assert "no_accessibility_window_on_target_display" in screen_port
    config = _read("platform/android-voice/app/src/main/res/xml/jumi_accessibility_service_config.xml")
    assert "flagRetrieveInteractiveWindows" in config
    assert "ShellVirtualDisplayHost(" in sessions
    assert "targetDisplayId = displayId" in sessions
    assert "session_display_mismatch" in sessions
    assert "host.launchOnDisplay(pkg, hidden.displayId)" in sessions
    assert "resultOf(port.tapXY(x, y))" in sessions
    bridge = _read("platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/JumiShellHelperBridge.kt")
    assert "MAX_ACTIVE_DISPLAYS = 4" in bridge
    assert "shell_display_not_owned" in bridge
    helper_main = _read("platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/shell/JumiShellHelperMain.kt")
    assert "createTargetPackageContext(targetPackage)" in helper_main
    assert 'JumiShellService(context)' in helper_main
    assert 'JumiShellService(context = null)' not in helper_main
    settings = _read("platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/PhoneControlSettingsActivity.kt")
    assert 'id("pc_start_hidden_display_button")' in settings
    assert 'id("pc_live_preview_button")' in settings
    audit = _read("docs/MIKA_TRACK1_AGENTDISPLAY_AUDIT.md")
    assert "IMikaShell" in audit
    assert "INJECT_EVENTS" in audit


def test_integration_tracks_2_3_4_seated():
    # Integration pass (2026-12-20): track-2 AndroidScreen/tool-run set
    # adapted onto seated ScreenPort behind JumiPhoneControlPolicy,
    # track-3 dependency adaptations for pinned kotlinc 1.9.24, and the
    # track-4 Feedback text assets so the seated loader can load.
    for name in ("ClipboardInput.kt", "ConfirmDecision.kt", "PhoneRun.kt",
                 "ScrollTools.kt", "ScreenReader.kt", "TextInput.kt"):
        text = (MIKA_DIR / name).read_text(encoding="utf-8")
        assert "import okhttp3" not in text, name
        assert "Track-2 staging only" not in text, name
    assert "paste_unavailable_no_shell_clipboard" in (
        MIKA_DIR / "ClipboardInput.kt").read_text(encoding="utf-8")
    assert "JumiPhoneControlPolicy.isPaymentActionLabel" in (
        MIKA_DIR / "ConfirmDecision.kt").read_text(encoding="utf-8")
    assert "JumiPhoneControlPolicy.isPaymentActionLabel" in (
        MIKA_DIR / "PhoneRun.kt").read_text(encoding="utf-8")
    local_hosts = (MIKA_DIR / "LocalHosts.kt").read_text(encoding="utf-8")
    assert "import okhttp3" not in local_hosts
    assert "java.net.URI" in local_hosts
    assert "JsonObject" in (MIKA_DIR / "ScreenGraph.kt").read_text(encoding="utf-8")
    notices = _read("THIRD_PARTY_NOTICES.md")
    assert "prompts/feedback/tools.md" in notices
    assert "prompts/feedback/loop.md" in notices


def test_feedback_assets_parse_all_seated_keys():
    import re
    base = APP / "src/main/resources/prompts/feedback"
    heading = re.compile(r"^## ([a-z0-9_.]+)$")
    keys = []
    counts = {}
    for fname in ("tools.md", "loop.md"):
        text = (base / fname).read_text(encoding="utf-8")
        found = [m.group(1) for line in text.split("\n")
                 if (m := heading.match(line))]
        counts[fname] = len(found)
        keys += found
    assert counts == {"tools.md": 263, "loop.md": 83}
    assert len(keys) == 346
    assert len(set(keys)) == 346
    referenced = {
        "args.unknown", "args.unknown_ref", "clear.point_not_cleared",
        "clear.unseen_cleared", "clear.unseen_not_focused", "guard.ways_out",
        "key_inject_denied", "type.point_not_typed", "type.point_switched",
        "type.unseen_not_focused", "type.unseen_pasted",
        "guard.no_progress", "guard.same_state", "guard.state_cycle",
        "guard.no_new_state", "guard.read_loop", "guard.too_many_failures",
    }
    assert referenced <= set(keys)
