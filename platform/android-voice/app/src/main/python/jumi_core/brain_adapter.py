"""Replaceable Brain Adapter boundary for Jumi Agent Runtime v1."""
from __future__ import annotations

from typing import Any, Protocol

class BrainAdapter(Protocol):
    """A future model-backed brain must return a structured plan candidate."""

    def create_plan(self, instruction: str) -> Any:
        """Return an untrusted plan candidate; the runtime validates it."""
        ...

class MockBrainAdapter:
    """Deterministic test adapter; it performs no AI reasoning or model inference."""

    def __init__(self, plans: dict[str, Any] | None = None):
        self.plans = dict(plans or {})

    def create_plan(self, instruction: str) -> Any:
        if instruction in self.plans:
            return self.plans[instruction]
        text = instruction.strip()
        lowered = text.casefold()
        if lowered.startswith("calculate "):
            return {
                "version": "jumi-agent-plan-v1",
                "tool": "calculate",
                "arguments": {"expression": text[len("calculate "):].strip()},
                "rationale": "Deterministic mock mapping for calculator integration test.",
            }
        if lowered == "list notes":
            return {
                "version": "jumi-agent-plan-v1",
                "tool": "list_notes",
                "arguments": {},
                "rationale": "Deterministic mock mapping for local note listing.",
            }
        return {
            "version": "jumi-agent-plan-v1",
            "tool": "<unsupported-operation>",
            "arguments": {},
            "rationale": "No deterministic mock mapping exists for this instruction.",
        }
