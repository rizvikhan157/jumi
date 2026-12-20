"""Slice 82 tests: Slice 70 secure-sheet re-audit advance.

Proves, with a simulated Python-side active step (never a device
claim and never a shipped normal-flow consumer):

  * a pending secure request now expires after its TTL: it is
    dropped metadata-only, its consumer never runs, submit/cancel
    under the old id fail closed as `request_expired`, the slot is
    freed for a fresh begin, and an unexpired submit still applies
    exactly once;
  * dropping the shared books (close/reconfigure path) drops a
    pending secure request too, not only session reset();
  * still no shipped active step registers a secure request: no
    bridge begin surface, no `_SECURE_INPUT_BOX.begin` call site in
    shipped main code, no Kotlin begin seam - so the sheet remains
    honestly NOT in normal flow and no fake step was invented;
  * durable secrets stay refused (`no_secure_custody`) and the
    always-refused classes store nothing;
  * Kotlin secure surfaces gained no motion and no bubble path;
    repo guards (notices, exactly one `.handle(`) unchanged.

No Pixel/device claim is made or implied.
"""

import hashlib
import os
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
from jumi_runtime.secure_input import (  # noqa: E402
    PENDING_TTL_SECONDS,
    SecureInputBox,
)

CODE = "slice82-code-sentinel-3d7"
NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = float(now)

    def __call__(self):
        return self.now


def _begin_code(box, consumer):
    return box.begin(
        "one_time_code", "Verification code", "example.com",
        "Verify this step", "Verify", consumer,
    )


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


# -- expiry -------------------------------------------------------------------


def test_expired_pending_dropped_status_and_submit_fail_closed():
    assert PENDING_TTL_SECONDS == 300.0
    clock = FakeClock()
    box = SecureInputBox(clock=clock)
    seen = []
    ok, _reason, rid = _begin_code(box, seen.append)
    assert ok
    status = box.status_dict()
    assert status["has_pending"] is True
    assert status["expires_in_seconds"] == 300
    clock.now = 1200.0
    assert box.status_dict()["expires_in_seconds"] == 100
    clock.now = 1300.0  # exactly at TTL: expired; submit is the dropper
    assert box.submit(rid, CODE) == (False, "request_expired", rid)
    assert seen == []
    status = box.status_dict()
    assert status["has_pending"] is False
    assert status["expires_in_seconds"] == 0
    assert status["request_id"] == ""
    outcomes = [(e["outcome"], e["reason"]) for e in box.audit_events()]
    assert ("expired", "request_expired") in outcomes
    assert CODE not in repr(box.audit_events())
    assert CODE not in repr(box.status_dict())
    assert CODE not in repr(box.__dict__)


def test_unexpired_submit_still_applies_exactly_once():
    clock = FakeClock()
    box = SecureInputBox(clock=clock)
    seen = []
    ok, _reason, rid = _begin_code(box, seen.append)
    assert ok
    clock.now = 1299.0  # one second inside the TTL
    assert box.submit(rid, CODE) == (True, "ok", rid)
    assert seen == [CODE]
    assert box.submit(rid, CODE)[0] is False
    assert seen == [CODE]


def test_expiry_frees_slot_for_new_begin():
    clock = FakeClock()
    box = SecureInputBox(clock=clock)
    seen_a, seen_b = [], []
    ok, _r, rid_a = _begin_code(box, seen_a.append)
    assert ok
    assert _begin_code(box, seen_b.append) == (False, "already_pending", "")
    clock.now = 1301.0
    ok_b, reason_b, rid_b = _begin_code(box, seen_b.append)
    assert (ok_b, reason_b) == (True, "ok") and rid_b != rid_a
    assert box.submit(rid_b, CODE) == (True, "ok", rid_b)
    assert seen_a == [] and seen_b == [CODE]


def test_cancel_after_expiry_fails_closed_consumer_never_called():
    clock = FakeClock()
    box = SecureInputBox(clock=clock)
    seen = []
    ok, _reason, rid = _begin_code(box, seen.append)
    assert ok
    clock.now = 1400.0
    assert box.cancel(rid) == (False, "request_expired", rid)
    assert seen == [] and box.has_pending is False
    assert box.cancel(rid) == (False, "no_pending_request", "")
    assert CODE not in repr(box.audit_events())


# -- bridge drop + expiry surfaces --------------------------------------------


def test_bridge_drop_shared_books_drops_pending_secure_request():
    _bridge_reset()
    seen = []
    try:
        ok, _reason, rid = _begin_code(android_bridge._SECURE_INPUT_BOX, seen.append)
        assert ok
        assert android_bridge.secure_input_status()["has_pending"] is True
        android_bridge._drop_shared_books()
        status = android_bridge.secure_input_status()
        assert status["has_pending"] is False
        assert seen == []
        result = android_bridge.submit_secure_input(rid, CODE)
        assert result["ok"] is False
        assert result["reason"] == "no_pending_request"
        assert seen == []
        assert CODE not in repr(result)
        assert CODE not in repr(android_bridge._SECURE_INPUT_BOX.audit_events())
    finally:
        _bridge_reset()


def test_bridge_expiry_via_fake_clock_box():
    _bridge_reset()
    orig = android_bridge._SECURE_INPUT_BOX
    clock = FakeClock()
    box = SecureInputBox(clock=clock)
    android_bridge._SECURE_INPUT_BOX = box
    seen = []
    try:
        ok, _reason, rid = _begin_code(box, seen.append)
        assert ok
        clock.now = 1301.0
        result = android_bridge.submit_secure_input(rid, CODE)
        assert result == {"ok": False, "reason": "request_expired",
                          "request_id": rid}
        status = android_bridge.secure_input_status()
        assert status["ok"] is True and status["has_pending"] is False
        assert status["expires_in_seconds"] == 0
        assert seen == []
        assert CODE not in repr(status) and CODE not in repr(result)
        assert CODE not in repr(box.audit_events())
    finally:
        android_bridge._SECURE_INPUT_BOX = orig
        _bridge_reset()


# -- re-audit guards: no fake consumer, durable still refused ------------------


def test_no_shipped_active_step_registers_secure_begin():
    main_py = _root() / "platform/android-voice/app/src/main/python/jumi_runtime"
    for py in sorted(main_py.glob("*.py")):
        text = py.read_text()
        assert "_SECURE_INPUT_BOX.begin" not in text, py.name
        if py.name != "secure_input.py":
            assert "SecureInputBox(" not in text or py.name == "android_bridge.py", py.name
    bridge = (main_py / "android_bridge.py").read_text()
    # Slice 104: the shipped box now holds the custody registry.
    assert bridge.count("SecureInputBox(custody=_SHIPPED_CUSTODY)") == 1
    assert "begin_secure" not in bridge
    assert "def secure_input_status" in bridge
    assert "def submit_secure_input" in bridge
    assert "def cancel_secure_input" in bridge
    for host in ("MainActivity.kt", "ChaquopyVoiceTransport.kt",
                 "JumiRuntime.kt", "JumiCoreBridge.kt"):
        text = (
            _root() / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{host}"
        ).read_text()
        assert "beginSecure" not in text, host


def test_durable_still_refused_and_refused_classes_store_nothing():
    box = SecureInputBox(clock=FakeClock())
    seen = []
    ok, reason, rid = box.begin(
        "durable_secret", "Password", "accounts.google.com",
        "Sign in", "Sign in", seen.append)
    assert (ok, reason, rid) == (False, "no_secure_custody", "")
    ok, reason, rid = box.begin(
        "one_time_code", "Bank verification code", "bank.example.com",
        "Verify", "Verify", seen.append)
    assert (ok, reason, rid) == (False, "refused_bank_signin", "")
    ok, reason, rid = box.begin(
        "one_time_code", "ITIN", "example.com",
        "Verify", "Verify", seen.append)
    assert (ok, reason, rid) == (False, "refused_tax_or_social_number", "")
    assert seen == [] and box.has_pending is False


def test_kotlin_secure_surfaces_unchanged_no_motion_no_bubble():
    main = (
        _root()
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt"
    ).read_text()
    segment = main[
        main.index("private fun renderSecureInputSheet"):
        main.index("private fun manualImportTransport")
    ]
    assert "MotionFeel" not in segment
    start = main.index("private fun submitSecureInputFromSheet")
    end = main.index("private fun cancelSecureInputFromSheet")
    assert "addChatBubble" not in main[start:end]
    assert "Clipboard" not in main[start:end]
    assert main.count(".handle(") == 1

    notices = _root() / "THIRD_PARTY_NOTICES.md"
    raw = notices.read_bytes()
    assert len(raw) == 344015
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256

    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice82.py" in _discovered_test_names()

    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    section = audit[audit.index("## Slice 82"):]
    assert "kaj ki baki ase akhono kno hoi nai" in section
    assert "hermes open claw theke niso" in section
    assert "no_secure_custody" in section
    assert "request_expired" in section
    assert "NONE integrated" in section
    assert "NOT in" in section  # sheet still not in normal flow, plainly
