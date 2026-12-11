"""Micro-agents router (video roadmap): small specialists, one at a time.

File / Photo / Chat / Browser / Voice agents each declare capabilities.
The router picks by intent keywords; execution still goes through Jumi's
gate, allowlist and verifier - a micro-agent cannot bypass them.
"""

from __future__ import annotations

MICRO_AGENTS: dict[str, tuple[str, ...]] = {
    "file": ("file", "photo", "video", "download", "upload", "folder"),
    "photo": ("photo", "picture", "image", "chobi", "ছবি"),
    "chat": ("message", "whatsapp", "sms", "reply", "msg", "বার্তা"),
    "browser": ("browse", "search", "open", "website", "link", "ওয়েব"),
    "voice": ("listen", "speak", "voice", "bolo", "শোনো", "কথা"),
}


def route(text: str) -> str:
    t = str(text).lower()
    for agent, words in MICRO_AGENTS.items():
        if any(w in t for w in words):
            return agent
    return "chat"


def capabilities(agent: str) -> tuple[str, ...]:
    return MICRO_AGENTS.get(agent, ())
