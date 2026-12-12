"""Memory and context management.

Two stores, deliberately separate:

  * `WorkingMemory` - the current invocation's scratch context. Dies with the
    call. This is what the model sees as "conversation so far".
  * `LongTermMemory` - owner-scoped, capped, redacting, in-memory by default.
  * `SqliteLongTermMemory` (slice 2) - the same `MemoryStore` contract over a
    SQLite file. Durable ONLY when the host explicitly supplies a path (the
    Android bridge does, with an app-private file). No path, no disk writes:
    persistence is an explicit host decision, never a silent default.

The model never writes memory. `AgentRuntime` decides to remember, and only
after a verified success, and only through `redact()`.
"""

from __future__ import annotations

import sqlite3
import threading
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


class SqliteLongTermMemory:
    """Durable `MemoryStore`: owner-scoped, capped per owner, redacting.

    Same validation and redaction as `LongTermMemory` - an entry the RAM
    store would reject, this store rejects too. The cap is per owner here
    (the RAM store caps the whole list), which is the safer shape for a
    multi-owner device log and is evicted oldest-first on every write.

    `has_disk_surface()` is True for a real file and honestly False for
    ":memory:", so a test database can never masquerade as persistence.
    """

    def __init__(self, path: str, cap: int = DEFAULT_CAP) -> None:
        if not isinstance(path, str) or not path:
            raise ValueError("path_required")
        self.path = path
        self.cap = max(1, int(cap))
        self._lock = threading.Lock()
        self._closed = False
        # check_same_thread=False + the lock: the Chaquopy bridge may be
        # entered from the voice session's thread, not the import thread.
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS entries ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL, "
            "text TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'chat', "
            "seq INTEGER NOT NULL)"
        )
        self._db.execute(
            "CREATE INDEX IF NOT EXISTS idx_entries_owner_seq "
            "ON entries(owner, seq)"
        )
        self._db.commit()

    def remember(self, owner: str, text: str, source: str = "chat") -> int:
        if self._closed:
            return -1
        if not isinstance(owner, str) or not owner:
            return -1
        if not isinstance(text, str):
            return -1
        clean = redact(text.strip())
        if not clean or len(clean) > MAX_ENTRY_CHARS:
            return -1
        with self._lock:
            seq = self._db.execute(
                "SELECT COALESCE(MAX(seq), 0) + 1 FROM entries"
            ).fetchone()[0]
            cur = self._db.execute(
                "INSERT INTO entries (owner, text, source, seq) VALUES (?,?,?,?)",
                (owner, clean, source, int(seq)),
            )
            entry_id = int(cur.lastrowid)
            # Per-owner cap, oldest evicted first - same bound the RAM
            # store enforces, scoped so one owner cannot evict another's.
            self._db.execute(
                "DELETE FROM entries WHERE owner=? AND id NOT IN ("
                "SELECT id FROM entries WHERE owner=? ORDER BY seq DESC LIMIT ?)",
                (owner, owner, self.cap),
            )
            self._db.commit()
        return entry_id

    def recall(self, owner: str, query: str = "", limit: int = 20) -> list[MemoryEntry]:
        if self._closed:
            return []
        with self._lock:
            if query:
                rows = self._db.execute(
                    "SELECT * FROM entries WHERE owner=? AND text LIKE ? "
                    "ORDER BY seq DESC LIMIT ?",
                    (owner, f"%{query}%", max(0, int(limit))),
                ).fetchall()
            else:
                rows = self._db.execute(
                    "SELECT * FROM entries WHERE owner=? ORDER BY seq DESC LIMIT ?",
                    (owner, max(0, int(limit))),
                ).fetchall()
        return [
            MemoryEntry(int(r["id"]), r["owner"], r["text"], r["source"], int(r["seq"]))
            for r in rows
        ]

    def forget(self, owner: str, entry_id: int) -> bool:
        if self._closed:
            return False
        with self._lock:
            cur = self._db.execute(
                "DELETE FROM entries WHERE owner=? AND id=?", (owner, int(entry_id))
            )
            self._db.commit()
        return cur.rowcount == 1

    def clear(self, owner: str) -> None:
        if self._closed:
            return
        with self._lock:
            self._db.execute("DELETE FROM entries WHERE owner=?", (owner,))
            self._db.commit()

    def count(self, owner: str | None = None) -> int:
        if self._closed:
            return 0
        with self._lock:
            if owner is None:
                row = self._db.execute("SELECT COUNT(*) FROM entries").fetchone()
            else:
                row = self._db.execute(
                    "SELECT COUNT(*) FROM entries WHERE owner=?", (owner,)
                ).fetchone()
        return int(row[0])

    def has_disk_surface(self) -> bool:
        """True only for a real file - ':memory:' is not persistence."""
        return self.path != ":memory:"

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._db.close()
                self._closed = True


def build_context(
    memory: LongTermMemory | SqliteLongTermMemory,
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
