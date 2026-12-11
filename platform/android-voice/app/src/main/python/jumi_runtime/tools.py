"""Allowlisted tools for the Jumi S2 runtime.

Every tool is deliberately narrow. No shell, no filesystem, no network.
`word_count` is safe. `send_note` is risky (simulated side effect) and requires
a human approval. `forbidden_action` always refuses, proving REFUSED survives.

These are the SAME tool semantics the S1 proof exercised, restated without any
dependency on smolagents so the gate can be tested in isolation.
"""

from __future__ import annotations

import re
from typing import Any, Callable

from .security import PermissionDenied, ToolSpec


def word_count(text: str) -> int:
    """SAFE. Counts whitespace-separated words. Unicode-aware (Bangla + Latin)."""
    if not isinstance(text, str):
        raise PermissionDenied("text must be a string")
    return len([w for w in re.split(r"\s+", text.strip()) if w])


class NoteStore:
    """RISKY. Simulated outward-facing side effect, held in memory only.

    Never touches disk. Cleared with the session (no persistence, by founder
    decision). Exists so an approval-gated tool can be exercised end to end.
    """

    def __init__(self) -> None:
        self._sent: list[str] = []

    def send(self, text: str) -> str:
        if not isinstance(text, str) or not text.strip():
            raise PermissionDenied("note body must be non-empty")
        if len(text) > 500:
            raise PermissionDenied("note body exceeds 500 characters")
        self._sent.append(text)
        return f"stored note ({len(text)} chars)"

    def all(self) -> list[str]:
        return list(self._sent)


def forbidden_action(text: str = "") -> str:
    """Always refuses. Proves a policy denial is never reported as success."""
    raise PermissionDenied("action is permanently disabled by policy")


def build_registry(notes: NoteStore | None = None) -> tuple[list[ToolSpec], dict[str, Callable[..., Any]]]:
    """Return (specs, handlers) wired consistently."""
    store = notes or NoteStore()

    specs = [
        ToolSpec(
            name="word_count",
            risky=False,
            description="Count the number of words in a piece of text.",
        ),
        ToolSpec(
            name="send_note",
            risky=True,
            description=(
                "Send a short note to the user's notes list. "
                "Outward-facing action; requires the user's confirmation."
            ),
        ),
        ToolSpec(
            name="forbidden_action",
            risky=False,
            description="An action the policy always refuses.",
        ),
    ]

    handlers: dict[str, Callable[..., Any]] = {
        "word_count": word_count,
        "send_note": store.send,
        "forbidden_action": forbidden_action,
    }

    return specs, handlers


def describe_tools(specs: list[ToolSpec]) -> list[dict[str, Any]]:
    """Serialisable tool descriptions for the model prompt / Kotlin side."""
    return [
        {"name": s.name, "risky": s.risky, "description": s.description} for s in specs
    ]


#: Declared parameters for the S2 tool set. This is the untyped registry's
#: equivalent of ``ToolRegistryImpl.validate_args``: the same shape contract,
#: expressed for the tools that live here. Kept beside the registry so the two
#: cannot drift without a test noticing.
_DECLARED_PARAMS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    # name -> (all declared, required)
    "word_count": (frozenset({"text"}), frozenset({"text"})),
    "send_note": (frozenset({"text"}), frozenset({"text"})),
    "forbidden_action": (frozenset({"text"}), frozenset()),
}


def validate_tool_args(tool: str, args: Any) -> str | None:
    """Return an error string, or None when the args are acceptable.

    Mirrors ``ToolRegistryImpl.validate_args`` so both runtime paths reject the
    same malformed calls with the same vocabulary. An unknown tool is reported
    as ``tool_not_allowlisted``; a bad shape as ``unexpected_args`` /
    ``missing_args`` / ``args_not_a_dict``.
    """
    declared = _DECLARED_PARAMS.get(tool)
    if declared is None:
        return "tool_not_allowlisted"
    if not isinstance(args, dict):
        return "args_not_a_dict"
    allowed, required = declared
    extra = set(args) - allowed
    if extra:
        return f"unexpected_args:{sorted(extra)}"
    missing = required - set(args)
    if missing:
        return f"missing_args:{sorted(missing)}"
    return None
