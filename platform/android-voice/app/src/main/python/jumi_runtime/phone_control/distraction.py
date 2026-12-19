"""User-configured distraction block engine with audited session-allow overrides."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

from .audit import HashChainAuditLog


@dataclass(frozen=True)
class DistractionRule:
    package_name: str
    daily_limit_minutes: int
    hard_block: bool = True
    enabled: bool = True
    label: str = ""


@dataclass(frozen=True)
class SessionOverride:
    override_id: str
    package_name: str
    reason: str
    granted_at_epoch: float
    expires_at_epoch: float


@dataclass(frozen=True)
class DistractionDecision:
    package_name: str
    blocked: bool
    show_warning_overlay: bool
    override_active: bool
    reason: str
    remaining_minutes: int


class DistractionBlockEngine:
    """Evaluates user-configured app limits and handles audited session-allow overrides."""

    def __init__(self, audit_log: HashChainAuditLog) -> None:
        self._audit = audit_log
        self._rules: dict[str, DistractionRule] = {}
        self._overrides: dict[str, SessionOverride] = {}

    def set_rule(self, rule: DistractionRule) -> None:
        if rule.daily_limit_minutes < 0:
            raise ValueError("daily_limit_minutes must be non-negative.")
        self._rules[rule.package_name] = rule
        self._audit.append(
            event_type="phone_control.distraction_rule_set",
            action_id=str(uuid.uuid4()),
            outcome="configured",
            payload={
                "package_name": rule.package_name,
                "daily_limit_minutes": rule.daily_limit_minutes,
                "hard_block": rule.hard_block,
                "enabled": rule.enabled,
            },
        )

    def grant_session_override(
        self,
        *,
        package_name: str,
        duration_minutes: int,
        user_reason: str,
        user_confirmed: bool,
        now_epoch: float | None = None,
    ) -> SessionOverride:
        if not user_confirmed:
            raise PermissionError("Session-allow override requires explicit user confirmation.")
        if duration_minutes <= 0 or duration_minutes > 120:
            raise ValueError("Override duration must be between 1 and 120 minutes.")
        if not user_reason.strip():
            raise ValueError("Override reason must be provided for the audit log.")
        now = time.time() if now_epoch is None else now_epoch
        override = SessionOverride(
            override_id=str(uuid.uuid4()),
            package_name=package_name,
            reason=user_reason.strip(),
            granted_at_epoch=now,
            expires_at_epoch=now + duration_minutes * 60.0,
        )
        self._overrides[package_name] = override
        self._audit.append(
            event_type="phone_control.distraction_override_granted",
            action_id=override.override_id,
            outcome="override_allowed",
            payload={
                "package_name": package_name,
                "duration_minutes": duration_minutes,
                "reason": override.reason,
            },
        )
        return override

    def evaluate(
        self,
        *,
        package_name: str,
        used_minutes_today: int,
        overlay_permission_granted: bool,
        now_epoch: float | None = None,
    ) -> DistractionDecision:
        rule = self._rules.get(package_name)
        if rule is None or not rule.enabled:
            return DistractionDecision(
                package_name=package_name,
                blocked=False,
                show_warning_overlay=False,
                override_active=False,
                reason="no_active_rule",
                remaining_minutes=-1,
            )

        remaining = max(0, rule.daily_limit_minutes - used_minutes_today)
        if used_minutes_today < rule.daily_limit_minutes:
            return DistractionDecision(
                package_name=package_name,
                blocked=False,
                show_warning_overlay=False,
                override_active=False,
                reason="within_daily_limit",
                remaining_minutes=remaining,
            )

        now = time.time() if now_epoch is None else now_epoch
        override = self._overrides.get(package_name)
        if override is not None and now <= override.expires_at_epoch:
            return DistractionDecision(
                package_name=package_name,
                blocked=False,
                show_warning_overlay=False,
                override_active=True,
                reason="session_override_active",
                remaining_minutes=0,
            )
        if override is not None and now > override.expires_at_epoch:
            self._overrides.pop(package_name, None)

        show_overlay = overlay_permission_granted
        self._audit.append(
            event_type="phone_control.distraction_limit_reached",
            action_id=str(uuid.uuid4()),
            outcome="blocked" if rule.hard_block else "warned",
            payload={
                "package_name": package_name,
                "used_minutes_today": used_minutes_today,
                "daily_limit_minutes": rule.daily_limit_minutes,
                "show_warning_overlay": show_overlay,
            },
        )
        return DistractionDecision(
            package_name=package_name,
            blocked=rule.hard_block,
            show_warning_overlay=show_overlay,
            override_active=False,
            reason="daily_limit_exceeded",
            remaining_minutes=0,
        )
