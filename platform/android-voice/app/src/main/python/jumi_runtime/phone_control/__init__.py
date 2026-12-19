"""Jumi Deep Phone Control (permission-gated, on-device only).

All actions must traverse:
    TypedPlan -> PermissionChecker -> LocalExecutor -> PostconditionVerifier -> HashChainAuditLog
"""

from .audit import HashChainAuditLog, redact_payload, verify_chain
from .context import ScreenContextRecord, ScreenContextStore
from .distraction import DistractionBlockEngine, DistractionDecision, DistractionRule, SessionOverride
from .gate import (
    ActionRisk,
    ActionType,
    GateDecision,
    PermissionState,
    PhoneControlGate,
    TypedPlan,
)
from .voice_entry import VoiceEntryRequest, VoiceEntryResult, evaluate_voice_entry

__all__ = [
    "ActionRisk",
    "ActionType",
    "DistractionBlockEngine",
    "DistractionDecision",
    "DistractionRule",
    "GateDecision",
    "HashChainAuditLog",
    "PermissionState",
    "PhoneControlGate",
    "ScreenContextRecord",
    "ScreenContextStore",
    "SessionOverride",
    "TypedPlan",
    "VoiceEntryRequest",
    "VoiceEntryResult",
    "evaluate_voice_entry",
    "redact_payload",
    "verify_chain",
]
