"""Unit tests for Work 3: PhoneControlBridge wiring."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime.phone_control import ActionType, PermissionState, VoiceEntryRequest
from jumi_runtime.phone_control.bridge import PhoneControlBridge


class TestPhoneControlBridge(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.bridge = PhoneControlBridge(
            audit_log_path=self.root / "bridge_audit.jsonl",
            app_private_root=self.root,
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_foreground_and_distraction_wiring_respects_defaults(self) -> None:
        # Disabled by default
        denied = self.bridge.handle_foreground_event(package_name="com.instagram.android", used_minutes_today=45)
        self.assertFalse(denied["allowed"])

        self.bridge.update_permissions(
            PermissionState(usage_access_enabled=True, overlay_permission_granted=True)
        )
        self.bridge.configure_distraction_rule(
            package_name="com.instagram.android",
            daily_limit_minutes=30,
            hard_block=True,
            label="Instagram",
        )
        res = self.bridge.handle_foreground_event(
            package_name="com.instagram.android",
            raw_text="secret password value",
            is_password_screen=True,
            used_minutes_today=45,
        )
        self.assertTrue(res["allowed"])
        self.assertTrue(res["verified"])
        self.assertTrue(res["result"]["password_screen_dropped"])
        self.assertTrue(res["result"]["distraction"]["blocked"])
        self.assertTrue(res["result"]["distraction"]["show_warning_overlay"])

    def test_accessibility_action_and_revoke_all_blocks_override(self) -> None:
        self.bridge.update_permissions(PermissionState(accessibility_enabled=True))
        ok = self.bridge.handle_accessibility_action(
            action_type=ActionType.ACCESSIBILITY_TAP,
            target_package="com.example.notes",
            reason="Tap save",
            parameters={"node_id": "btn_save"},
            is_password_field=False,
            executor=lambda _p: {"clicked": True},
            verifier=lambda _p, r: (bool(r.get("clicked")), "clicked"),
        )
        self.assertTrue(ok["verified"])

        pwd_blocked = self.bridge.handle_accessibility_action(
            action_type=ActionType.ACCESSIBILITY_TEXT_INPUT,
            target_package="com.example.bank",
            reason="Enter password",
            parameters={"text": "pw"},
            is_password_field=True,
            executor=lambda _p: {"typed": True},
            verifier=lambda _p, _r: (True, "ok"),
        )
        self.assertFalse(pwd_blocked["allowed"])
        self.assertEqual(pwd_blocked["detail"], "password_field_blocked")

        self.bridge.revoke_all()
        override = self.bridge.request_distraction_override(
            package_name="com.instagram.android",
            duration_minutes=10,
            user_reason="Reply",
            user_confirmed=True,
        )
        self.assertFalse(override["allowed"])
        self.assertEqual(override["reason"], "permissions_revoked")
        self.assertTrue(self.bridge.verify_audit_integrity()[0])

    def test_voice_entry_through_bridge_fails_closed(self) -> None:
        res = self.bridge.handle_voice_entry(
            VoiceEntryRequest(
                app_in_foreground=False,
                wake_service_running=False,
                record_audio_granted=True,
                android_background_mic_allowed=False,
            )
        )
        self.assertFalse(res["allowed"])
        self.assertEqual(res["reason"], "android_blocks_background_mic")
        self.assertTrue(self.bridge.verify_audit_integrity()[0])


if __name__ == "__main__":
    unittest.main()
