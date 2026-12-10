"""Allowlisted tools for the integration proof.

Every tool is deliberately narrow. No shell, no filesystem, no network.
`word_count` is safe. `send_note` is risky (simulated side effect) and requires
a human approval token. `always_refuses` proves REFUSED survives the pipeline.
"""

from __future__ import annotations

import re
from typing import Any

from smolagents import Tool

from .gate import PermissionDenied, ToolSpec


class WordCountTool(Tool):
    """SAFE. Counts words in a string. No side effects, no I/O."""

    name = "word_count"
    description = (
        "Count the number of words in a piece of text. "
        "Use when the user asks how many words something contains."
    )
    inputs = {"text": {"type": "string", "description": "The text to count."}}
    output_type = "integer"

    def forward(self, text: str) -> int:  # noqa: D102
        if not isinstance(text, str):
            raise PermissionDenied("text must be a string")
        # Unicode-aware: Bangla and Latin both split on whitespace.
        return len([w for w in re.split(r"\s+", text.strip()) if w])


class SendNoteTool(Tool):
    """RISKY. Simulated outward-facing side effect; requires approval."""

    name = "send_note"
    description = (
        "Send a short note to the user's notes list. "
        "This is an outward-facing action and requires the user's confirmation."
    )
    inputs = {"text": {"type": "string", "description": "The note body."}}
    output_type = "string"

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.sent: list[str] = []

    def forward(self, text: str) -> str:  # noqa: D102
        if not isinstance(text, str) or not text.strip():
            raise PermissionDenied("note body must be non-empty")
        if len(text) > 500:
            raise PermissionDenied("note body exceeds 500 characters")
        self.sent.append(text)
        return f"stored note ({len(text)} chars)"


class AlwaysRefusesTool(Tool):
    """Proves the REFUSED status survives all the way to the caller."""

    name = "forbidden_action"
    description = "An action the policy always refuses. Exists to test refusal propagation."
    inputs = {"text": {"type": "string", "description": "Ignored."}}
    output_type = "string"

    def forward(self, text: str) -> str:  # noqa: D102
        raise PermissionDenied("action is permanently disabled by policy")


def build_registry() -> tuple[list[Tool], list[ToolSpec], dict[str, Any]]:
    """Return (tools, specs, handler map) wired consistently."""
    word_count = WordCountTool()
    send_note = SendNoteTool()
    always_refuses = AlwaysRefusesTool()

    tools = [word_count, send_note, always_refuses]

    specs = [
        ToolSpec("word_count", risky=False, description=word_count.description),
        ToolSpec("send_note", risky=True, description=send_note.description),
        ToolSpec("forbidden_action", risky=False, description=always_refuses.description),
    ]

    handlers = {
        "word_count": lambda text: word_count.forward(text),
        "send_note": lambda text: send_note.forward(text),
        "forbidden_action": lambda text="": always_refuses.forward(text or ""),
    }

    return tools, specs, handlers
