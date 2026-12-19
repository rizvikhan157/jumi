"""Unit tests for Jumi Feature 1: Deep Phone Control (permission-gated only)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime.phone_control import (
    ActionRisk,
    ActionType,
    DistractionBlockEngine,
    DistractionRule,
    HashChainAuditLog,
    PermissionState,
    PhoneControlGate,
    ScreenContextStore,
    TypedPlan,
    VoiceEntryRequest,
    evaluate_voice_entry,
    verify_chain,
)


class TestPhoneControl(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.log_path = self.root / "audit.jsonl"
        self.audit = HashChainAuditLog(self.log_path, app_private_root=self.root)
        self.gate = PhoneControlGate(self.audit)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_defaults_are_disabled(self) -> None:
        perms = PermissionState()
        self.assertFalse(perms.accessibility_enabled)
        self.assertFalse(perms.usage_access_enabled)
        self.assertFalse(perms.overlay_permission_granted)
        self.assertFalse(perms.media_projection_session_consent)
        self.assertFalse(perms.voice_pipeline_foreground_or_wake_allowed)

    def test_audit_log_rejects_escape_outside_app_private_root(self) -> None:
        with self.assertRaises(ValueError):
            HashChainAuditLog(self.root.parent / "escaped_audit.jsonl", app_private_root=self.root)

    def test_gate_denies_when_accessibility_disabled(self) -> None:
        called = False

        def executor(_plan: TypedPlan) -> dict[str, object]:
            nonlocal called
            called = True
            return {"ok": True}

        plan = TypedPlan(
            action_type=ActionType.ACCESSIBILITY_TAP,
            target_package="com.example.app",
            reason="Tap submit button",
            risk=ActionRisk.MEDIUM,
        )
        decision = self.gate.execute_plan(
            plan=plan,
            permissions=PermissionState(),
            executor=executor,
            verifier=lambda _p, _r: (True, "ok"),
        )
        self.assertFalse(decision.allowed)
        self.assertFalse(decision.executed)
        self.assertFalse(called)
        self.assertEqual(decision.status, "denied_permission")
        ok, _ = verify_chain(self.log_path)
        self.assertTrue(ok)

    def test_gate_blocks_password_fields_even_when_enabled(self) -> None:
        perms = PermissionState(accessibility_enabled=True)
        plan = TypedPlan(
            action_type=ActionType.ACCESSIBILITY_TEXT_INPUT,
            target_package="com.example.bank",
            reason="Enter login text",
            risk=ActionRisk.HIGH,
            parameters={"text": "supersecret"},
            is_password_field=True,
        )
        decision = self.gate.execute_plan(
            plan=plan,
            permissions=perms,
            executor=lambda _p: {"typed": True},
            verifier=lambda _p, _r: (True, "ok"),
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.detail, "password_field_blocked")

    def test_gate_full_happy_path_and_hash_chain_tamper_detection(self) -> None:
        perms = PermissionState(accessibility_enabled=True)
        plan = TypedPlan(
            action_type=ActionType.ACCESSIBILITY_TEXT_INPUT,
            target_package="com.example.notes",
            reason="Insert meeting note",
            risk=ActionRisk.LOW,
            parameters={"text": "Hello", "api_key": "sk-live-secret"},
            expected_postcondition="text_equals_Hello",
        )
        decision = self.gate.execute_plan(
            plan=plan,
            permissions=perms,
            executor=lambda _p: {"text": "Hello"},
            verifier=lambda _p, r: (r.get("text") == "Hello", "matched"),
        )
        self.assertTrue(decision.allowed)
        self.assertTrue(decision.executed)
        self.assertTrue(decision.verified)
        self.assertEqual(decision.status, "verified_ok")

        raw_line = self.log_path.read_text(encoding="utf-8").strip()
        self.assertNotIn("sk-live-secret", raw_line)
        self.assertIn("[REDACTED]", raw_line)
        self.assertTrue(verify_chain(self.log_path)[0])

        # Tamper with JSONL line and ensure hash-chain detects it.
        data = json.loads(raw_line)
        data["outcome"] = "tampered"
        self.log_path.write_text(json.dumps(data) + "\n", encoding="utf-8")
        ok, msg = verify_chain(self.log_path)
        self.assertFalse(ok)
        self.assertIn("entry_hash_mismatch", msg)

    def test_media_projection_requires_per_session_consent(self) -> None:
        plan = TypedPlan(
            action_type=ActionType.MEDIA_PROJECTION_SCREENSHOT,
            target_package="com.example.app",
            reason="Inspect layout",
            risk=ActionRisk.HIGH,
        )
        denied = self.gate.execute_plan(
            plan=plan,
            permissions=PermissionState(accessibility_enabled=True, media_projection_session_consent=False),
            executor=lambda _p: {"captured": True},
            verifier=lambda _p, _r: (True, "ok"),
        )
        self.assertFalse(denied.allowed)
        self.assertEqual(denied.detail, "media_projection_requires_per_session_consent")

    def test_revoke_all_blocks_everything(self) -> None:
        perms = PermissionState(accessibility_enabled=True, usage_access_enabled=True).revoke_all()
        plan = TypedPlan(
            action_type=ActionType.READ_FOREGROUND_APP,
            target_package="com.instagram.android",
            reason="Check active app",
            risk=ActionRisk.LOW,
        )
        decision = self.gate.execute_plan(
            plan=plan,
            permissions=perms,
            executor=lambda _p: {"pkg": "com.instagram.android"},
            verifier=lambda _p, _r: (True, "ok"),
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.detail, "permissions_revoked")

    def test_screen_context_never_uploads_and_drops_password_text(self) -> None:
        store = ScreenContextStore(ttl_seconds=60.0)
        rec = store.record_snapshot(
            package_name="com.example.auth",
            window_title="Sign In",
            raw_text="my_password_value",
            is_password_screen=True,
            now_epoch=100.0,
        )
        self.assertEqual(rec.redacted_text_preview, "")
        self.assertTrue(rec.on_device_only)
        with self.assertRaises(PermissionError):
            store.export_for_upload()
        self.assertIsNone(store.get_latest(now_epoch=200.0))

    def test_distraction_block_and_audited_override(self) -> None:
        engine = DistractionBlockEngine(self.audit)
        engine.set_rule(DistractionRule(package_name="com.instagram.android", daily_limit_minutes=30, hard_block=True))

        under = engine.evaluate(
            package_name="com.instagram.android",
            used_minutes_today=10,
            overlay_permission_granted=True,
            now_epoch=1000.0,
        )
        self.assertFalse(under.blocked)
        self.assertEqual(under.remaining_minutes, 20)

        blocked = engine.evaluate(
            package_name="com.instagram.android",
            used_minutes_today=35,
            overlay_permission_granted=True,
            now_epoch=1000.0,
        )
        self.assertTrue(blocked.blocked)
        self.assertTrue(blocked.show_warning_overlay)

        with self.assertRaises(PermissionError):
            engine.grant_session_override(
                package_name="com.instagram.android",
                duration_minutes=10,
                user_reason="Reply to urgent DM",
                user_confirmed=False,
                now_epoch=1000.0,
            )

        engine.grant_session_override(
            package_name="com.instagram.android",
            duration_minutes=10,
            user_reason="Reply to urgent DM",
            user_confirmed=True,
            now_epoch=1000.0,
        )
        allowed = engine.evaluate(
            package_name="com.instagram.android",
            used_minutes_today=35,
            overlay_permission_granted=True,
            now_epoch=1200.0,
        )
        self.assertFalse(allowed.blocked)
        self.assertTrue(allowed.override_active)

        expired = engine.evaluate(
            package_name="com.instagram.android",
            used_minutes_today=35,
            overlay_permission_granted=False,
            now_epoch=1700.0,
        )
        self.assertTrue(expired.blocked)
        self.assertFalse(expired.show_warning_overlay)
        self.assertTrue(verify_chain(self.log_path)[0])

    def test_voice_entry_fails_closed_when_android_blocks_background_mic(self) -> None:
        blocked = evaluate_voice_entry(
            VoiceEntryRequest(
                app_in_foreground=False,
                wake_service_running=False,
                record_audio_granted=True,
                android_background_mic_allowed=False,
            )
        )
        self.assertFalse(blocked.allowed)
        self.assertEqual(blocked.reason, "android_blocks_background_mic")

        allowed = evaluate_voice_entry(
            VoiceEntryRequest(
                app_in_foreground=False,
                wake_service_running=True,
                record_audio_granted=True,
                android_background_mic_allowed=True,
            )
        )
        self.assertTrue(allowed.allowed)
        self.assertEqual(allowed.pipeline, "existing_wake_foreground_service")


if __name__ == "__main__":
    unittest.main()
