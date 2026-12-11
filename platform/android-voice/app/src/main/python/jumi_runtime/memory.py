"""Memory and context management.

Two stores, deliberately separate:

  * `WorkingMemory` - the current invocation's scratch context. Dies with the
    call. This is what the model sees as "conversation so far".
  * `LongTermMemory` - owner-scoped, capped, redacting, in-memory by default.

Founder decision held: nothing is persisted to disk in this milestone. The
`MemoryStore` contract exists so a durable backend can be dropped in later
without touching the runtime, but the shipped implementation is RAM-only and
says so.

The model never writes memory. `AgentRuntime` decides to remember, and only
after a verified success, and only through `redact()`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .security import redact

DEFAULT_CAP = 500
MAX_ENTRY_CHARS = 1000


@dataclass(frozen=True)
class MemoryEntry:
    id: int
    owner: str
    text: str
    source: str
    seq: int


@dataclass
class WorkingMemory:
    """Per-invocation context. Never outlives the call that created it."""

    max_turns: int = 8
    _turns: list[tuple[str, str]] = field(default_factory=list)

    def add(self, role: str, text: str) -> None:
        self._turns.append((role, redact(text)))
        if len(self._turns) > self.max_turns:
            del self._turns[0]

    def render(self) -> str:
        return "\n".join(f"{role}: {text}" for role, text in self._turns)

    def turns(self) -> list[tuple[str, str]]:
        return list(self._turns)

    def clear(self) -> None:
        self._turns.clear()


class LongTermMemory:
    """Owner-scoped, capped, redacting, RAM-only.

    Isolation is by `owner` string. A recall for one owner can never return
    another owner's entries - that is asserted in the test suite, because a
    memory leak across users is the worst failure this layer can have.
    """

    def __init__(self, cap: int = DEFAULT_CAP) -> None:
        self.cap = cap
        self._rows: list[MemoryEntry] = []
        self._next_id = 1
        self._seq = 0

    def remember(self, owner: str, text: str, source: str = "chat") -> int:
        if not isinstance(owner, str) or not owner:
            return -1
        if not isinstance(text, str):
            return -1
        clean = redact(text.strip())
        if not clean or len(clean) > MAX_ENTRY_CHARS:
            return -1
        self._seq += 1
        entry = MemoryEntry(self._next_id, owner, clean, source, self._seq)
        self._next_id += 1
        self._rows.append(entry)
        # Cap is per-store, oldest first, so a long-running session cannot
        # grow without bound on a phone.
        if len(self._rows) > self.cap:
            del self._rows[0]
        return entry.id

    def recall(self, owner: str, query: str = "", limit: int = 20) -> list[MemoryEntry]:
        mine = [r for r in self._rows if r.owner == owner]
        if query:
            needle = query.lower()
            mine = [r for r in mine if needle in r.text.lower()]
        mine.sort(key=lambda r: r.seq, reverse=True)
        return mine[: max(0, limit)]

    def forget(self, owner: str, entry_id: int) -> bool:
        before = len(self._rows)
        self._rows = [r for r in self._rows if not (r.owner == owner and r.id == entry_id)]
        return len(self._rows) != before

    def clear(self, owner: str) -> None:
        self._rows = [r for r in self._rows if r.owner != owner]

    def count(self, owner: str | None = None) -> int:
        if owner is None:
            return len(self._rows)
        return sum(1 for r in self._rows if r.owner == owner)

    def has_disk_surface(self) -> bool:
        """Explicit, testable statement that this store does not persist."""
        return False


def build_context(
    memory: LongTermMemory,
    owner: str,
    query: str,
    working: WorkingMemory | None = None,
    limit: int = 5,
) -> str:
    """Assemble the context block handed to the model.

    Bounded on purpose: a phone has a small context budget and a voice turn
    has a sub-second target. Recent verified facts first, then the current
    invocation's turns.
    """
    parts: list[str] = []
    recalled = memory.recall(owner, query, limit=limit)
    if recalled:
        parts.append("Known facts:")
        for entry in recalled:
            parts.append(f"- {entry.text}")
    if working is not None and working.turns():
        parts.append("This conversation:")
        parts.append(working.render())
    return "\n".join(parts)


def as_dict(entry: MemoryEntry) -> dict[str, Any]:
    return {
        "id": entry.id,
        "owner": entry.owner,
        "text": entry.text,
        "source": entry.source,
    }
