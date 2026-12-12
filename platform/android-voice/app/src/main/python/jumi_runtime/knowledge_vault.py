"""Local Knowledge Vault - on-device, privacy-first (video roadmap).

Collections: notes, contacts, calendar, preferences, custom_rules.
Stored in SQLite on the device. No network, no export. Search is offline
keyword recall (the RAG seam); a vector backend can replace `search`
behind the same method without touching the runtime.
"""

from __future__ import annotations

import re
import sqlite3
import time
from typing import Any

from .security import redact

COLLECTIONS = ("notes", "contacts", "calendar", "preferences", "custom_rules")


class LocalKnowledgeVault:
    def __init__(self, path: str = ":memory:", owner: str = "owner") -> None:
        self.owner = owner
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS vault ("
            "id INTEGER PRIMARY KEY, collection TEXT, title TEXT, body TEXT, "
            "owner TEXT, created REAL)"
        )
        self._db.commit()

    def put(self, collection: str, title: str, body: str) -> int:
        if collection not in COLLECTIONS:
            raise ValueError("unknown_collection")
        cur = self._db.execute(
            "INSERT INTO vault (collection, title, body, owner, created) VALUES (?,?,?,?,?)",
            (collection, redact(title), redact(body), self.owner, time.time()),
        )
        self._db.commit()
        return int(cur.lastrowid)

    def search(self, query: str, collection: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
        q = f"%{str(query)}%"
        if collection:
            rows = self._db.execute(
                "SELECT * FROM vault WHERE owner=? AND collection=? AND (title LIKE ? OR body LIKE ?) ORDER BY id DESC LIMIT ?",
                (self.owner, collection, q, q, limit),
            ).fetchall()
        else:
            rows = self._db.execute(
                "SELECT * FROM vault WHERE owner=? AND (title LIKE ? OR body LIKE ?) ORDER BY id DESC LIMIT ?",
                (self.owner, q, q, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def recall_for_prompt(self, prompt: str, limit: int = 5) -> str:
        # Tokenised keyword recall: a whole voice command ("bazar count
        # koro") is never a substring of a stored note, so searching the
        # raw prompt finds nothing. Search each significant token instead
        # and merge, newest first hits kept, capped at `limit`.
        tokens = [
            t for t in re.split(r"\s+", str(prompt).strip().lower()) if len(t) >= 3
        ]
        hits: list[dict[str, Any]] = []
        seen: set[int] = set()
        queries = tokens or [str(prompt)]
        for token in queries:
            for hit in self.search(token, limit=limit):
                if hit["id"] not in seen:
                    seen.add(hit["id"])
                    hits.append(hit)
            if len(hits) >= limit:
                break
        hits = hits[:limit]
        if not hits:
            return ""
        return "\n".join(f"[{h['collection']}] {h['title']}: {h['body']}" for h in hits[:limit])

    def delete(self, item_id: int) -> bool:
        cur = self._db.execute("DELETE FROM vault WHERE id=? AND owner=?", (item_id, self.owner))
        self._db.commit()
        return cur.rowcount == 1

    def count(self, collection: str | None = None) -> int:
        if collection:
            row = self._db.execute(
                "SELECT COUNT(*) FROM vault WHERE owner=? AND collection=?", (self.owner, collection)
            ).fetchone()
        else:
            row = self._db.execute("SELECT COUNT(*) FROM vault WHERE owner=?", (self.owner,)).fetchone()
        return int(row[0])

    def close(self) -> None:
        self._db.close()
