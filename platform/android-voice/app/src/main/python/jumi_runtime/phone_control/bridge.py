"""Bridge wiring Kotlin phone-control events/UI into the Python gate + audit stack."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable, Mapping

from .audit import HashChainAuditLog, verify_chain
from .context import ScreenContextStore
from .distraction import DistractionBlockEngine, DistractionRule
from .gate import ActionRisk, ActionType, PermissionState, PhoneControlGate, TypedPlan
from .voice_entry import VoiceEntryRequest, evaluate_voice_entry


class PhoneControlBridge:
    """Single no-bypass caller wiring Kotlin phonecontrol skeleton to Python gate + audit."""

    def __init__(
        self,
        *,
        audit_log_path: Path,
        app_private_root: Path,
        permissions: PermissionState | None = None,
    ) -> None:
        self.audit = HashChainAuditLog(audit_log_path, app_private_root=app_private_root)
        self.gate = PhoneControlGate(self.audit)
        self.context = ScreenContextStore()
        self.distraction = DistractionBlockEngine(self.audit)
        self.permissions = permissions if permissions is not None else PermissionState()

    def update_permissions(self, permissions: PermissionState) -> None:
        self.permissions = permissions
        self.audit.append(
            event_type="phone_control.permissions_updated",
            action_id="permissions",
            outcome="revoked" if permissions.revoked else "updated",
            payload={
                "accessibility_enabled": permissions.accessibility_enabled,
                "usage_access_enabled": permissions.usage_access_enabled,
                "overlay_permission_granted": permissions.overlay_permission_granted,
                "media_projection_session_consent": permissions.media_projection_session_consent,
                "revoked": permissions.revoked,
            },
        )

    def revoke_all(self) -> dict[str, Any]:
        """Revoke all permissions, clear on-device screen context, and audit."""
        self.permissions = self.permissions.revoke_all()
        self.context.clear()
        entry = self.audit.append(
            event_type="phone_control.revoke_all",
            action_id="revoke_all",
            outcome="revoked",
            payload={"context_cleared": True},
        )
        return {"revoked": True, "audit_entry_hash": entry.entry_hash}

    def handle_foreground_event(
        self,
        *,
        package_name: str,
        window_title: str = "",
        raw_text: str = "",
        is_password_screen: bool = False,
        used_minutes_today: int = 0,
    ) -> dict[str, Any]:
        plan = TypedPlan(
            action_type=ActionType.READ_FOREGROUND_APP,
            target_package=package_name,
            reason="Observe foreground app on-device for context & distraction rules",
            risk=ActionRisk.LOW,
            is_password_field=is_password_screen,
            expected_postcondition="context_recorded_on_device",
        )

        def _exec(_p: TypedPlan) -> dict[str, Any]:
            rec = self.context.record_snapshot(
                package_name=package_name,
                window_title=window_title,
                raw_text=raw_text,
                is_password_screen=is_password_screen,
            )
            rule_decision = self.distraction.evaluate(
                package_name=package_name,
                used_minutes_today=used_minutes_today,
                overlay_permission_granted=self.permissions.overlay_permission_granted,
            )
            return {
                "package_name": rec.package_name,
                "on_device_only": rec.on_device_only,
                "password_screen_dropped": rec.is_password_screen and rec.redacted_text_preview == "",
                "distraction": asdict(rule_decision),
            }

        decision = self.gate.execute_plan(
            plan=plan,
            permissions=self.permissions,
            executor=_exec,
            verifier=lambda _p, r: (bool(r.get("on_device_only")), "on_device_only_verified"),
        )
        return asdict(decision)

    def handle_accessibility_action(
        self,
        *,
        action_type: ActionType,
        target_package: str,
        reason: str,
        parameters: Mapping[str, Any],
        is_password_field: bool,
        executor: Callable[[TypedPlan], Mapping[str, Any]],
        verifier: Callable[[TypedPlan, Mapping[str, Any]], tuple[bool, str]],
    ) -> dict[str, Any]:
        if action_type not in {ActionType.ACCESSIBILITY_TAP, ActionType.ACCESSIBILITY_TEXT_INPUT}:
            raise ValueError(f"Unsupported accessibility action: {action_type}")
        plan = TypedPlan(
            action_type=action_type,
            target_package=target_package,
            reason=reason,
            risk=ActionRisk.MEDIUM if action_type == ActionType.ACCESSIBILITY_TAP else ActionRisk.HIGH,
            parameters=dict(parameters),
            is_password_field=is_password_field,
            expected_postcondition="caller_verified",
        )
        decision = self.gate.execute_plan(
            plan=plan,
            permissions=self.permissions,
            executor=executor,
            verifier=verifier,
        )
        return asdict(decision)

    def configure_distraction_rule(
        self,
        *,
        package_name: str,
        daily_limit_minutes: int,
        hard_block: bool = True,
        enabled: bool = True,
        label: str = "",
    ) -> dict[str, Any]:
        if self.permissions.revoked:
            return {"configured": False, "reason": "permissions_revoked"}
        rule = DistractionRule(
            package_name=package_name,
            daily_limit_minutes=daily_limit_minutes,
            hard_block=hard_block,
            enabled=enabled,
            label=label,
        )
        self.distraction.set_rule(rule)
        return {"configured": True, "rule": asdict(rule)}

    def request_distraction_override(
        self,
        *,
        package_name: str,
        duration_minutes: int,
        user_reason: str,
        user_confirmed: bool,
    ) -> dict[str, Any]:
        if self.permissions.revoked:
            self.audit.append(
                event_type="phone_control.distraction_override_denied",
                action_id="override_denied",
                outcome="blocked_revoked",
                payload={"package_name": package_name},
            )
            return {"allowed": False, "reason": "permissions_revoked"}
        override = self.distraction.grant_session_override(
            package_name=package_name,
            duration_minutes=duration_minutes,
            user_reason=user_reason,
            user_confirmed=user_confirmed,
        )
        return {"allowed": True, "override": asdict(override)}

    def handle_voice_entry(self, req: VoiceEntryRequest) -> dict[str, Any]:
        result = evaluate_voice_entry(req)
        self.audit.append(
            event_type="phone_control.voice_entry",
            action_id="voice_entry",
            outcome="allowed" if result.allowed else "blocked",
            payload={"pipeline": result.pipeline, "reason": result.reason},
        )
        return asdict(result)

    def verify_audit_integrity(self) -> tuple[bool, str]:
        return verify_chain(self.audit.log_path)
