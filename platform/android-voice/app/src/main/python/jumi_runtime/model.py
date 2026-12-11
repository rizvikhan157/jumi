"""Model seam for the Jumi S2 runtime.

A Jumi model (local or remote) plugs in by subclassing `JumiModel` and
implementing `propose()`. The runtime never constructs a provider client
itself and never reads an API key: whatever object is handed in is the only
thing that can reach a network, and by default nothing does.

`ScriptedModel` is a TEST DOUBLE. It replays canned decisions. It has no
reasoning, no planning and no language understanding, and it must never be
reported as intelligence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class Proposal:
    """One model decision: call a tool, or answer.

    The model proposes. The gate disposes. Nothing here is trusted.
    """

    kind: str  # "tool" | "answer"
    tool: str = ""
    args: dict[str, Any] = field(default_factory=dict)
    answer: str = ""


class JumiModel(Protocol):
    """The only surface a provider has to implement."""

    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Proposal: ...


class ScriptedModel:
    """TEST DOUBLE. Replays a fixed sequence of proposals.

    NOT intelligence. No reasoning, no understanding, no network. It exists so
    the transport, gate and verifier can be exercised deterministically.
    """

    def __init__(self, script: list[Proposal] | None = None) -> None:
        self._script = list(script or [])
        self._i = 0
        self.seen: list[str] = []

    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Proposal:
        self.seen.append(prompt)
        if self._i < len(self._script):
            step = self._script[self._i]
            self._i += 1
            return step
        return Proposal(kind="answer", answer="no more steps")


class UnconfiguredModel:
    """Honest default: no model is configured, so nothing is proposed.

    This is a compatibility adapter, NOT intelligence. With it in place Jumi
    can answer only with an explicit "not configured" message; it never
    fabricates a result.
    """

    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Proposal:
        return Proposal(kind="answer", answer="")
