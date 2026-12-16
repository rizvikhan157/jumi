"""Slice 67: bounded casual tone lines for the honest reply layer.

Rizvi's direction: Jumi should be sarcastic/playful type, joking and
roasting. That applies ONLY to casual acknowledgement / empty-state /
timeout lines in the existing template layer (orchestrator Turn
templates and the bridge decline fallback). Permission prompts,
confirm/decline cards, lockdown, denial, blocked and failure lines
stay plain, clear and unroasted - they are built elsewhere and this
module deliberately has no lines for them.

This is template wording only. It claims nothing about the empty
Jumi^2 model slot: no personality is faked for a model that is not
installed. Lines stay short-burst chat style, with no private
content (they embed no user text, tool names or payloads).
"""

from __future__ import annotations

_CASUAL_LINES: dict[str, str] = {
    # User declined a pending action: casual acknowledgement.
    "declined": "Okay, not doing that. Your call.",
    # No model provider answered with text: honest empty state.
    "no_model": "No model configured yet - templates cannot save this one. I cannot answer that properly.",
    # Step budget ran out mid-turn: honest timeout, nothing faked.
    "partial": "Timed out on that one. Nothing half-done gets passed off as finished.",
}


def casual_line(kind: str) -> str:
    """Return the bounded casual line for ``kind`` (KeyError if unknown).

    Unknown kinds raise instead of falling back to a joke: a safety or
    permission line must never silently become a roasting one.
    """
    return _CASUAL_LINES[kind]


def casual_kinds() -> tuple[str, ...]:
    """The only kinds allowed to carry tone. Everything else is plain."""
    return tuple(sorted(_CASUAL_LINES))
