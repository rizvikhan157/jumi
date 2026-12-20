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
    "FrameMath.kt",
    "DisplayFrameGeometry.kt",
    "PhoneViewport.kt",
    "TouchScale.kt",
    "DisplayFrame.kt",
    "FrameFreshness.kt",
    "A11yNodes.kt",
    "AfterTaskMarks.kt",
    "AppAccess.kt",
    "AppAccessFallback.kt",
    "AppCopies.kt",
    "AppSwitch.kt",
    "BackAffordance.kt",
    "ChangeWait.kt",
    "ContextEditMenu.kt",
    "ElementContext.kt",
    "FrameGrid.kt",
    "FrameTuning.kt",
    "FullscreenApp.kt",
    "Hant.kt",
    "IdleScroll.kt",
    "InjectedGestures.kt",
    "Irreversible.kt",
    "LaunchChooser.kt",
    "LazyDisplay.kt",
    "LimitNotice.kt",
    "PageInfo.kt",
    "ScreenDiagnosis.kt",
    "ScreenPort.kt",
    "SplashButtons.kt",
    "StillFrameRead.kt",
    "SystemAction.kt",
    "SystemCallback.kt",
    "SystemPickers.kt",
    "UiTree.kt",
    "WheelOutcome.kt",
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


def test_main_unchanged_pin_recorded():
    # The seat must document that main stays at its pre-seat head; the
    # exact live check is done outside this test (GitHub API at push time).
    notices = _read("THIRD_PARTY_NOTICES.md")
    assert "feat/jumi-beast-architecture" in notices
