"""Jumi on-device runtime (S2). Not a design document - working code.

Layers:
  security.py       allowlist, approval ledger, verifier, redaction
  tools.py          the allowlisted tool set (no shell, no filesystem, no net)
  model.py          the provider seam + ScriptedModel test double
  agent.py          the runtime loop (model proposes, this layer disposes)
  android_bridge.py Chaquopy entrypoint matching JumiRuntime.kt's callAttr
"""

from .agent import AgentRuntime, Reply
from .security import (
    Allowlist,
    ApprovalLedger,
    GatedExecutor,
    Outcome,
    PermissionDenied,
    Status,
    ToolSpec,
    Verifier,
    redact,
)
from .model import JumiModel, Proposal, ScriptedModel, UnconfiguredModel
from .tools import NoteStore, build_registry, describe_tools

__all__ = [
    "AgentRuntime",
    "Reply",
    "Allowlist",
    "ApprovalLedger",
    "GatedExecutor",
    "Outcome",
    "PermissionDenied",
    "Status",
    "ToolSpec",
    "Verifier",
    "redact",
    "JumiModel",
    "Proposal",
    "ScriptedModel",
    "UnconfiguredModel",
    "NoteStore",
    "build_registry",
    "describe_tools",
]
