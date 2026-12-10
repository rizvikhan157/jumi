"""Jumi integration proof package.

NOT production code. This is an isolated proof used to answer:
can a smolagents-style runtime sit behind Jumi's existing JSON boundary?

Nothing here is imported by the Android app.
"""

from .gate import (
    Allowlist,
    ApprovalLedger,
    GatedExecutor,
    Outcome,
    PermissionDenied,
    Status,
    ToolSpec,
)
from .model import ScriptedModel
from .runtime import JumiResult, JumiRuntime, redact
from .tools import build_registry

__all__ = [
    "Allowlist",
    "ApprovalLedger",
    "GatedExecutor",
    "Outcome",
    "PermissionDenied",
    "Status",
    "ToolSpec",
    "ScriptedModel",
    "JumiResult",
    "JumiRuntime",
    "redact",
    "build_registry",
]
