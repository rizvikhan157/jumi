"""Brain adapters for Jumi.

A ``BrainAdapter`` turns a conversation context plus the current transcript
into a reply. It is the only place that may reason, choose a tool or plan.

Two implementations ship here:

  ``NullBrainAdapter``   COMPATIBILITY/TEST ADAPTER — NOT AN INTELLIGENCE
                         MILESTONE. It echoes the transcript. It performs no
                         reasoning, no tool selection and no planning. It
                         exists so the context layer can be exercised without
                         a brain, and so that adding the context layer is a
                         no-op from the user's point of view.

  ``LocalBrainAdapter``  Opt-in wrapper around ``jumi_core``. Guarded: if the
                         runtime is absent it reports ``failed`` rather than
                         pretending to have answered.

Reporting rule: any status report that mentions ``NullBrainAdapter`` must
state that Jumi still echoes the transcript and has no intelligence.
"Context layer shipped" is not "Jumi got smarter".
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Protocol, Sequence, runtime_checkable

from .conversation_context import (
    ConversationContext,
    ToolTrace,
    canonical_status,
)

__all__ = [
    "BrainReply",
    "BrainAdapter",
    "NullBrainAdapter",
    "LocalBrainAdapter",
]


@dataclass(frozen=True)
class BrainReply:
    """What an adapter returns. Mirrors the Kotlin ``TransportReply``."""

    spoken: str
    status: str = "succeeded"
    reason: Optional[str] = None
    tool_traces: Sequence[ToolTrace] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", canonical_status(self.status))
        if self.tool_traces is None:
            object.__setattr__(self, "tool_traces", ())


@runtime_checkable
class BrainAdapter(Protocol):
    """The seam between conversation state and whatever answers."""

    def respond(
        self,
        context: ConversationContext,
        transcript: str,
        locked: bool,
    ) -> BrainReply:
        ...


class NullBrainAdapter:
    """COMPATIBILITY/TEST ADAPTER — NOT AN INTELLIGENCE MILESTONE.

    Echoes the transcript back, exactly as dev37b does when ``jumi_core`` is
    not bundled. No reasoning, no tool selection, no planning, no side
    effects.

    This class is not a product feature and is not evidence that Jumi works.
    """

    #: Marker so a report can detect that no real brain is wired.
    IS_INTELLIGENCE = False

    def respond(
        self,
        context: ConversationContext,
        transcript: str,
        locked: bool,
    ) -> BrainReply:
        text = transcript if isinstance(transcript, str) else ""
        if not text.strip():
            return BrainReply(spoken="", status="empty")
        return BrainReply(spoken=text, status="succeeded")


class LocalBrainAdapter:
    """Opt-in adapter around ``jumi_core``.

    ``bridge`` must expose ``handle(transcript, locked) -> dict`` with keys
    ``spoken``, ``status`` and optional ``pending_token``. If the bridge is
    absent or raises, this returns ``failed``/``runtime_error`` — it never
    fabricates success.
    """

    IS_INTELLIGENCE = True

    def __init__(self, bridge: Any) -> None:
        self._bridge = bridge

    def respond(
        self,
        context: ConversationContext,
        transcript: str,
        locked: bool,
    ) -> BrainReply:
        if self._bridge is None:
            return BrainReply(
                spoken="Task execution is not connected on this build.",
                status="failed",
                reason="runtime_error",
            )
        try:
            raw = self._bridge.handle(transcript, bool(locked))
            if not isinstance(raw, dict):
                return BrainReply(
                    spoken="Sorry, something went wrong. Nothing was changed.",
                    status="failed",
                    reason="runtime_error",
                )
            return BrainReply(
                spoken=str(raw.get("spoken", "") or ""),
                status=canonical_status(raw.get("status", "failed")),
                reason=raw.get("reason"),
            )
        except Exception:
            return BrainReply(
                spoken="Sorry, something went wrong. Nothing was changed.",
                status="failed",
                reason="runtime_error",
            )
