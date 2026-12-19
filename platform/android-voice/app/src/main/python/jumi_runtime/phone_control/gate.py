"""Mandatory typed-plan -> permission -> local exec -> verify -> audit gate."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Mapping

from .audit import HashChainAuditLog


class ActionType(str, Enum):
    READ_FOREGROUND_APP = "read_foreground_app"
    READ_SCREEN_CONTEXT = "read_screen_context"
    ACCESSIBILITY_TAP = "accessibility_tap"
    ACCESSIBILITY_TEXT_INPUT = "accessibility_text_input"
    MEDIA_PROJECTION_SCREENSHOT = "media_projection_screenshot"
    DISTRACTION_WARNING_OVERLAY = "distraction_warning_overlay"
    DISTRACTION_SESSION_OVERRIDE = "distraction_session_override"
    VOICE_ENTRY = "voice_entry"


class ActionRisk(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


DEFAULT_ALLOWLIST: frozenset[ActionType] = frozenset(ActionType)


@dataclass(frozen=True)
class PermissionState:
    """Explicit permission flags. Sensitive services default to DISABLED (False)."""

    accessibility_enabled: bool = False
    usage_access_enabled: bool = False
    overlay_permission_granted: bool = False
    media_projection_session_consent: bool = False
    voice_pipeline_foreground_or_wake_allowed: bool = False
    revoked: bool = False
    allowlisted_actions: frozenset[ActionType] = DEFAULT_ALLOWLIST

    def revoke_all(self) -> "PermissionState":
        return PermissionState(
            accessibility_enabled=False,
            usage_access_enabled=False,
            overlay_permission_granted=False,
            media_projection_session_consent=False,
            voice_pipeline_foreground_or_wake_allowed=False,
            revoked=True,
            allowlisted_actions=frozenset(),
        )


@dataclass(frozen=True)
class TypedPlan:
    action_type: ActionType
    target_package: str
    reason: str
    risk: ActionRisk
    parameters: dict[str, Any] = field(default_factory=dict)
    is_password_field: bool = False
    expected_postcondition: str = ""
    expires_at_epoch: float = field(default_factory=lambda: time.time() + 60.0)
    plan_id: str = field(default_factory=lambda: str(uuid.uuid4()))


@dataclass(frozen=True)
class GateDecision:
    plan_id: str
    allowed: bool
    executed: bool
    verified: bool
    status: str
    detail: str
    audit_entry_hash: str
    result: dict[str, Any] = field(default_factory=dict)


ExecutorFn = Callable[[TypedPlan], Mapping[str, Any]]
VerifierFn = Callable[[TypedPlan, Mapping[str, Any]], tuple[bool, str]]


class PhoneControlGate:
    """Enforces no-bypass gating for every deep phone control action."""

    def __init__(self, audit_log: HashChainAuditLog) -> None:
        self._audit = audit_log

    @staticmethod
    def _check_permission(plan: TypedPlan, perms: PermissionState) -> tuple[bool, str]:
        if perms.revoked:
            return False, "permissions_revoked"
        if plan.action_type not in perms.allowlisted_actions:
            return False, f"action_not_allowlisted:{plan.action_type.value}"
        if plan.is_password_field and plan.action_type in {
            ActionType.READ_SCREEN_CONTEXT,
            ActionType.ACCESSIBILITY_TEXT_INPUT,
            ActionType.ACCESSIBILITY_TAP,
        }:
            return False, "password_field_blocked"

        if plan.action_type == ActionType.READ_FOREGROUND_APP:
            if not (perms.usage_access_enabled or perms.accessibility_enabled):
                return False, "requires_usage_access_or_accessibility"
        elif plan.action_type in {
            ActionType.READ_SCREEN_CONTEXT,
            ActionType.ACCESSIBILITY_TAP,
            ActionType.ACCESSIBILITY_TEXT_INPUT,
        }:
            if not perms.accessibility_enabled:
                return False, "accessibility_service_disabled_enable_in_settings"
        elif plan.action_type == ActionType.MEDIA_PROJECTION_SCREENSHOT:
            if not perms.media_projection_session_consent:
                return False, "media_projection_requires_per_session_consent"
        elif plan.action_type == ActionType.DISTRACTION_WARNING_OVERLAY:
            if not perms.overlay_permission_granted:
                return False, "overlay_permission_not_granted"
        elif plan.action_type == ActionType.VOICE_ENTRY:
            if not perms.voice_pipeline_foreground_or_wake_allowed:
                return False, "voice_entry_blocked_by_android_policy"
        return True, "permission_ok"

    def execute_plan(
        self,
        *,
        plan: TypedPlan,
        permissions: PermissionState,
        executor: ExecutorFn,
        verifier: VerifierFn,
        now_epoch: float | None = None,
    ) -> GateDecision:
        now = time.time() if now_epoch is None else now_epoch

        if not plan.reason.strip():
            entry = self._audit.append(
                event_type="phone_control.gate",
                action_id=plan.plan_id,
                outcome="denied_invalid_plan",
                payload={"action_type": plan.action_type.value, "target_package": plan.target_package},
            )
            return GateDecision(
                plan_id=plan.plan_id,
                allowed=False,
                executed=False,
                verified=False,
                status="denied_invalid_plan",
                detail="Plan reason must not be empty.",
                audit_entry_hash=entry.entry_hash,
            )

        if now > plan.expires_at_epoch:
            entry = self._audit.append(
                event_type="phone_control.gate",
                action_id=plan.plan_id,
                outcome="denied_expired_plan",
                payload={"action_type": plan.action_type.value, "target_package": plan.target_package},
            )
            return GateDecision(
                plan_id=plan.plan_id,
                allowed=False,
                executed=False,
                verified=False,
                status="denied_expired_plan",
                detail="Typed plan expired before execution.",
                audit_entry_hash=entry.entry_hash,
            )

        ok, perm_reason = self._check_permission(plan, permissions)
        if not ok:
            entry = self._audit.append(
                event_type="phone_control.gate",
                action_id=plan.plan_id,
                outcome="denied_permission",
                payload={
                    "action_type": plan.action_type.value,
                    "target_package": plan.target_package,
                    "reason": perm_reason,
                    "parameters": plan.parameters,
                },
            )
            return GateDecision(
                plan_id=plan.plan_id,
                allowed=False,
                executed=False,
                verified=False,
                status="denied_permission",
                detail=perm_reason,
                audit_entry_hash=entry.entry_hash,
            )

        try:
            exec_result = dict(executor(plan))
        except Exception as exc:  # fail closed and audit
            entry = self._audit.append(
                event_type="phone_control.gate",
                action_id=plan.plan_id,
                outcome="execution_failed",
                payload={
                    "action_type": plan.action_type.value,
                    "target_package": plan.target_package,
                    "error": type(exc).__name__,
                    "detail": str(exc)[:200],
                },
            )
            return GateDecision(
                plan_id=plan.plan_id,
                allowed=True,
                executed=False,
                verified=False,
                status="execution_failed",
                detail=str(exc),
                audit_entry_hash=entry.entry_hash,
            )

        verified, verify_detail = verifier(plan, exec_result)
        outcome = "verified_ok" if verified else "postcondition_failed"
        entry = self._audit.append(
            event_type="phone_control.gate",
            action_id=plan.plan_id,
            outcome=outcome,
            payload={
                "action_type": plan.action_type.value,
                "target_package": plan.target_package,
                "risk": plan.risk.value,
                "parameters": plan.parameters,
                "expected_postcondition": plan.expected_postcondition,
                "verify_detail": verify_detail,
            },
        )
        return GateDecision(
            plan_id=plan.plan_id,
            allowed=True,
            executed=True,
            verified=verified,
            status=outcome,
            detail=verify_detail,
            audit_entry_hash=entry.entry_hash,
            result=exec_result,
        )
