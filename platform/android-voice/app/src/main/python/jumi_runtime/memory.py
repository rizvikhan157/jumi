"""Memory and context management.

Two stores, deliberately separate:

  * `WorkingMemory` - the current invocation's scratch context. Dies with the
    call. This is what the model sees as "conversation so far".
  * `LongTermMemory` - owner-scoped, capped, redacting, in-memory by default.
  * `SqliteLongTermMemory` (slice 2) - the same `MemoryStore` contract over a
    SQLite file. Durable ONLY when the host explicitly supplies a path (the
    Android bridge does, with an app-private file). No path, no disk writes:
    persistence is an explicit host decision, never a silent default.
  * `ScopedMemoryStore` (slice 48) - the v1-lock memory scopes
    (Personal / Project / Shared / Temporary) over RAM only. Owner-scoped
    stores answer "whose entry is this?"; scoped entries also answer
    "who may recall this, in which project, and until when?". No disk
    surface and no transport: shared/project ACLs are local permission
    records a future Jumi Network sync must honour, not a sync itself.

The model never writes memory. `AgentRuntime` decides to remember, and only
after a verified success, and only through `redact()`.
"""

from __future__ import annotations

import math
import sqlite3
import threading
import time
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any, Callable

from .security import redact
from . import bounded_cache

DEFAULT_CAP = 500
MAX_ENTRY_CHARS = 1000

#: Cloud-8 Item 4 memory-depth decisions (Dec 2026). Evaluated for
#: license, phone-fit, size and tests BEFORE any adoption:
#:  * SQLCipher rejected: needs a native build + key management;
#:    no verified Chaquopy Android wheel in this repo/build.
#:  * sqlite-vec rejected: native extension load on Android is
#:    unverified here; shipping an unproven .so path is fail-open.
#:  * embeddings rejected: model assets, license and phone-fit
#:    unproven; no embedding model ships in this build.
#: FTS5 lexical search over the existing sqlite store is adopted
#: instead (stdlib sqlite3, already present). Never claim vector,
#: embedding or SQLCipher when they are absent.
MEMORY_DEPTH_DECISIONS = {
    "sqlcipher": "rejected_native_build_and_key_management_unproven",
    "sqlite_vec": "rejected_native_extension_load_on_android_unverified",
    "embeddings": "rejected_model_assets_license_phone_fit_unproven",
    "fts5": "adopted_lexical_search_over_existing_sqlite_store",
}


def memory_depth_status() -> dict:
    return {"decisions": dict(MEMORY_DEPTH_DECISIONS), "fts5_adopted": True}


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
        self._fts5_available = False
        try:
            self._db.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts "
                "USING fts5(entry_id UNINDEXED, owner UNINDEXED, text)"
            )
            # Backfill only when the FTS table was just created empty
            # but entries already exist (pre-FTS5 database upgrade).
            have = self._db.execute("SELECT COUNT(*) FROM entries_fts").fetchone()[0]
            if not have:
                rows0 = self._db.execute("SELECT id, owner, text FROM entries").fetchall()
                for r0 in rows0:
                    self._db.execute(
                        "INSERT INTO entries_fts(entry_id, owner, text) VALUES (?,?,?)",
                        (int(r0[0]), r0[1], r0[2]),
                    )
            self._fts5_available = True
        except Exception:
            self._fts5_available = False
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
            if getattr(self, "_fts5_available", False):
                try:
                    self._db.execute(
                        "INSERT INTO entries_fts(entry_id, owner, text) VALUES (?,?,?)",
                        (entry_id, owner, clean),
                    )
                except Exception:
                    self._fts5_available = False
            # Per-owner cap, oldest evicted first - same bound the RAM
            # store enforces, scoped so one owner cannot evict another's.
            evict_rows = self._db.execute(
                "SELECT id FROM entries WHERE owner=? AND id NOT IN ("
                "SELECT id FROM entries WHERE owner=? ORDER BY seq DESC LIMIT ?)",
                (owner, owner, self.cap),
            ).fetchall()
            evict_ids = [int(r[0]) for r in evict_rows]
            self._db.execute(
                "DELETE FROM entries WHERE owner=? AND id NOT IN ("
                "SELECT id FROM entries WHERE owner=? ORDER BY seq DESC LIMIT ?)",
                (owner, owner, self.cap),
            )
            if evict_ids and getattr(self, "_fts5_available", False):
                for eid in evict_ids:
                    try:
                        self._db.execute("DELETE FROM entries_fts WHERE entry_id=?", (eid,))
                    except Exception:
                        self._fts5_available = False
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

    def search_lexical(self, owner: str, query: str = "", limit: int = 20) -> list[MemoryEntry]:
        """FTS5 lexical search, owner-filtered, rank-ordered (Item 4).

        Query terms are escaped as quoted FTS phrases ANDed together.
        Fails closed: closed store, empty query, unavailable FTS5 or
        any FTS error returns []. Existing recall() is unchanged.
        """
        if self._closed or not getattr(self, "_fts5_available", False):
            return []
        if not isinstance(owner, str) or not owner or not isinstance(query, str) or not query.strip():
            return []
        terms = [w for w in query.strip().split() if w]
        if not terms:
            return []
        # Quote each term as an FTS phrase; double internal quotes.
        match = " AND ".join('"' + w.replace('"', '""') + '"' for w in terms)
        try:
            with self._lock:
                rows = self._db.execute(
                    "SELECT e.* FROM entries_fts f JOIN entries e ON e.id=f.entry_id "
                    "WHERE f.owner=? AND entries_fts MATCH ? ORDER BY rank LIMIT ?",
                    (owner, match, max(0, int(limit))),
                ).fetchall()
        except Exception:
            return []
        return [
            MemoryEntry(int(r["id"]), r["owner"], r["text"], r["source"], int(r["seq"]))
            for r in rows
        ]

    def fts5_status(self) -> dict:
        return {"available": bool(getattr(self, "_fts5_available", False)), "engine": "fts5" if getattr(self, "_fts5_available", False) else "unavailable_fail_closed"}

    def forget(self, owner: str, entry_id: int) -> bool:
        if self._closed:
            return False
        with self._lock:
            cur = self._db.execute(
                "DELETE FROM entries WHERE owner=? AND id=?", (owner, int(entry_id))
            )
            if cur.rowcount == 1 and getattr(self, "_fts5_available", False):
                try:
                    self._db.execute("DELETE FROM entries_fts WHERE entry_id=?", (int(entry_id),))
                except Exception:
                    self._fts5_available = False
            self._db.commit()
        return cur.rowcount == 1

    def clear(self, owner: str) -> None:
        if self._closed:
            return
        with self._lock:
            if getattr(self, "_fts5_available", False):
                try:
                    self._db.execute("DELETE FROM entries_fts WHERE owner=?", (owner,))
                except Exception:
                    self._fts5_available = False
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
    gateway: Any = None,
) -> str:
    """Assemble the context block handed to the model.

    Bounded on purpose: a phone has a small context budget and a voice turn
    has a sub-second target. Recent verified facts first, then the current
    invocation's turns.
    """
    parts: list[str] = []
    recalled = memory.recall(owner, query, limit=limit)
    if gateway is not None:
        # Slice 62: legacy recall reaches the model only through the
        # gateway. Denied (or a gateway fault) -> no recalled facts;
        # working turns still render below.
        try:
            allowed = gateway.check_memory(owner, "personal", "read").allowed
        except Exception:  # noqa: BLE001 - fail closed
            allowed = False
        if not allowed:
            recalled = []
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


# ---------------------------------------------------------------------------
# Slice 48: scoped memory (Personal / Project / Shared / Temporary)
# ---------------------------------------------------------------------------
#
# The owner-scoped stores above isolate one owner from another. That is
# necessary but not sufficient for the v1 lock: a project entry must be
# visible to its participants and nobody else, a shared entry only to its
# named grantees, a temporary entry only until its expiry, and a personal
# entry only to its owner. Scopes are therefore part of the entry and are
# checked on every recall - never by caller convention.


class MemoryScope(str, Enum):
    PERSONAL = "personal"
    PROJECT = "project"
    SHARED = "shared"
    TEMPORARY = "temporary"


def _coerce_scope(value: Any) -> MemoryScope | None:
    if isinstance(value, MemoryScope):
        return value
    if isinstance(value, str):
        try:
            return MemoryScope(value.strip().lower())
        except ValueError:
            return None
    return None


def _clean_people(values: Any) -> tuple[str, ...] | None:
    """Clean an ACL tuple. None means the caller passed something invalid."""
    if values is None:
        return ()
    if isinstance(values, str):
        items: tuple[Any, ...] = (values,)
    elif isinstance(values, (list, tuple, set, frozenset)):
        items = tuple(values)
    else:
        return None
    out: list[str] = []
    for item in items:
        if not isinstance(item, str) or not item.strip():
            return None
        cleaned = item.strip()
        if cleaned not in out:
            out.append(cleaned)
    return tuple(out)


def _positive_ttl(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


@dataclass(frozen=True)
class ScopedMemoryEntry:
    id: int
    owner: str
    text: str
    source: str
    seq: int
    scope: MemoryScope
    project_id: str = ""
    shared_with: tuple[str, ...] = ()
    participants: tuple[str, ...] = ()
    expires_at: float | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "owner": self.owner,
            "text": self.text,
            "source": self.source,
            "seq": self.seq,
            "scope": self.scope.value,
            "project_id": self.project_id,
            "shared_with": list(self.shared_with),
            "participants": list(self.participants),
            "expires_at": self.expires_at,
        }


class ScopedMemoryStore:
    """RAM-only scoped memory: Personal / Project / Shared / Temporary.

    Same validation and redaction as `LongTermMemory`. Scope rules fail
    closed (`remember` returns -1, `recall` returns []):

      * PERSONAL  - owner only; no project, ACL or TTL may be attached.
      * PROJECT   - requires a project id and a participant list that
                    includes the owner; participants recall it, nobody
                    else does.
      * SHARED    - requires a non-empty grantee list; the owner and
                    listed grantees recall it. `revoke_access` removes a
                    grantee (or project participant) permanently here.
      * TEMPORARY - requires a positive TTL; owner only, and the entry
                    is purged once its expiry passes.

    The signature stays `build_context`-compatible (`recall(owner, query,
    limit=...)` works, and entries carry `.text`). Slice 51 wires this
    store into the orchestrator: personal entries mirror the legacy
    owner-scoped store (which stays the persistence/context authority),
    while project/shared/temporary entries live ONLY here - never in
    the one legacy pool - and are injected into context by scope.
    Slice 52: a host may share this store object across invocations or
    snapshot it via `shared_books.py`; the store itself never writes disk.
    """

    def __init__(
        self,
        cap: int = DEFAULT_CAP,
        clock: Callable[[], float] | None = None,
        permission_gateway: Any = None,
    ) -> None:
        self.cap = max(1, int(cap))
        self._clock = clock or time.monotonic
        self._rows: list[ScopedMemoryEntry] = []
        self._next_id = 1
        self._seq = 0
        self._audit: list[dict[str, Any]] = []
        # Slice 62: opt-in gateway. None keeps the shipped visibility
        # rules byte-identical; supplied by the host, every check below
        # also passes the gateway (fail-closed on any gateway fault).
        self._permission_gateway = permission_gateway
        # Slice 91: learning candidate-key custody lives WITH the
        # store (not the service), so a bridge reset / service
        # recreate over this same store cannot resurrect a stored,
        # edited or deleted learned item as a duplicate. Keys are
        # sha256 fingerprints only - never entry text. Dropping
        # the books (a fresh store) drops custody with them, and
        # re-storing after that genuine drop is acceptable.
        self._learning_custody: dict[str, dict[str, Any]] = {}
        # Slice 93: fingerprint tombstones for learned rows deleted
        # or edited away through the owner panel. A row restored
        # from a pre-slice-91 snapshot has no custody key to
        # tombstone, so the row fingerprint (owner/scope/params/
        # source/text, hashed) is what stops the identical record
        # resurrecting after a recreate. Hashes only, never text.
        self._learning_tombstones: dict[str, dict[str, Any]] = {}

    def set_permission_gateway(self, gateway: Any) -> None:
        """Attach the slice-62 gateway (host-supplied, opt-in)."""
        self._permission_gateway = gateway

    @property
    def permission_gateway(self) -> Any:
        return self._permission_gateway

    def _gateway_allows(self, requester: str, scope_value: str, capability: str,
                        project_id: str, confirmed: bool, now: float | None) -> bool:
        gateway = self._permission_gateway
        if gateway is None:
            return True
        try:
            decision = gateway.check_memory(
                requester, scope_value, capability,
                project_id=project_id or "", confirmed=confirmed, now=now,
            )
            return bool(decision.allowed)
        except Exception:  # noqa: BLE001 - gateway fault fails closed
            return False

    # -- slice 91: learning candidate-key custody ---------------------
    def learning_custody_seen(self, key: str) -> tuple[bool, int | None]:
        """(seen, live entry id or None) for a candidate key."""
        rec = self._learning_custody.get(key) if isinstance(key, str) else None
        if rec is None:
            return False, None
        entry_id = rec.get("entry_id")
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            return True, None
        return True, entry_id

    def learning_custody_record(self, key: str, owner: str, scope_value: str,
                                project_id: str, entry_id: int | None) -> None:
        if not isinstance(key, str) or not key:
            return
        # Bounded tombstone custody: oldest keys evict first. The
        # row-fingerprint backstop in the learning service still
        # covers live rows if an evicted key is ever re-presented.
        # Slice 98: the eviction is the adapted Hermes ``evict_oldest``
        # helper (bounded_cache, MIT) rather than an inline pop, so
        # this cache is a REAL caller of the adapted module. It runs
        # BEFORE the insert (the helper no-ops for a key already
        # present), and ``stamp_of`` is constant so ``min`` returns the
        # first item in iteration order - the oldest key, exactly the
        # policy the inline loop had.
        bounded_cache.evict_oldest(
            self._learning_custody, key, lambda _v: 0.0, 8192)
        self._learning_custody[key] = {
            "owner": owner,
            "scope": scope_value,
            "project_id": project_id or "",
            "entry_id": entry_id,
        }

    def learning_custody_retarget(self, old_entry_id: int, new_entry_id: int) -> None:
        for rec in self._learning_custody.values():
            if rec.get("entry_id") == old_entry_id:
                rec["entry_id"] = new_entry_id

    def learning_custody_detach(self, entry_id: int) -> None:
        """Keep the key (tombstone) but detach it from a deleted row."""
        for rec in self._learning_custody.values():
            if rec.get("entry_id") == entry_id:
                rec["entry_id"] = None

    def learning_custody_entry_ids(self, owner: str) -> set[int]:
        """Slice 93: live learned entry ids custody links to `owner`.

        Hash keys stay opaque here; only the linked row ids are
        returned, so the learning service can rediscover its own
        items after a service recreate / bridge reset without any
        learned text in custody. Tombstones (entry_id None) and
        other owners' rows never appear.
        """
        if not isinstance(owner, str) or not owner.strip():
            return set()
        who = owner.strip()
        ids: set[int] = set()
        for rec in self._learning_custody.values():
            entry_id = rec.get("entry_id")
            if (
                rec.get("owner") == who
                and isinstance(entry_id, int)
                and not isinstance(entry_id, bool)
                and entry_id >= 0
            ):
                ids.add(entry_id)
        return ids

    def learning_custody_key_for_entry(self, entry_id: int) -> str:
        """Slice 93: custody key linked to a live row, or "".

        Lets a recreated learning service adopt its existing row
        (key back into RAM) so edit retargets and delete
        tombstones stay keyed exactly as before the restart.
        """
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            return ""
        for key, rec in self._learning_custody.items():
            if rec.get("entry_id") == entry_id:
                return key
        return ""

    def learning_tombstone_record(self, fingerprint: str, owner: str,
                                  scope_value: str,
                                  project_id: str) -> None:
        """Slice 93: remember a deleted/edited-away row fingerprint."""
        if (
            not isinstance(fingerprint, str) or len(fingerprint) != 64
            or any(c not in "0123456789abcdef" for c in fingerprint)
            or not isinstance(owner, str) or not owner
            or scope_value not in (s.value for s in MemoryScope)
        ):
            return
        # Slice 98: same adapted-Hermes eviction as the custody cache
        # above (bounded_cache.evict_oldest, MIT), run before the
        # insert so the oldest fingerprint drops first.
        bounded_cache.evict_oldest(
            self._learning_tombstones, fingerprint, lambda _v: 0.0, 8192)
        self._learning_tombstones[fingerprint] = {
            "owner": owner,
            "scope": scope_value,
            "project_id": project_id or "",
        }

    def learning_tombstone_seen(self, fingerprint: str, owner: str,
                                scope_value: str,
                                project_id: str) -> bool:
        """True only on an exact owner/scope/project fingerprint hit."""
        if not isinstance(fingerprint, str) or not isinstance(owner, str):
            return False
        rec = self._learning_tombstones.get(fingerprint)
        return bool(
            rec is not None
            and rec.get("owner") == owner
            and rec.get("scope") == scope_value
            and rec.get("project_id") == (project_id or "")
        )

    def _learning_custody_prune(self, owner: str, scope_value: str | None = None,
                                project_id: str | None = None) -> None:
        """Slice 91: clear(owner) drops custody too, so re-learning
        after an explicit data clear is a genuine fresh store."""
        doomed = [
            key for key, rec in self._learning_custody.items()
            if rec.get("owner") == owner
            and (scope_value is None or rec.get("scope") == scope_value)
            and (project_id is None or rec.get("project_id") == project_id)
        ]
        for key in doomed:
            del self._learning_custody[key]
        # Slice 93: fingerprint tombstones prune with the books too,
        # so clear(owner) remains the genuine fresh-store drop.
        doomed_fp = [
            fp for fp, rec in self._learning_tombstones.items()
            if rec.get("owner") == owner
            and (scope_value is None or rec.get("scope") == scope_value)
            and (project_id is None or rec.get("project_id") == project_id)
        ]
        for fp in doomed_fp:
            del self._learning_tombstones[fp]

    def _now(self, now: float | None) -> float:
        return float(self._clock()) if now is None else float(now)

    def _record(self, kind: str, entry: ScopedMemoryEntry, actor: str, at: float) -> None:
        # Content-free audit: ids, scope and project only - never text.
        self._audit.append(
            {
                "kind": kind,
                "actor": actor,
                "entry_id": entry.id,
                "owner": entry.owner,
                "scope": entry.scope.value,
                "project_id": entry.project_id,
                "at": at,
            }
        )
        while len(self._audit) > 1000:
            del self._audit[0]

    def purge_expired(self, now: float | None = None) -> int:
        stamp = self._now(now)
        before = len(self._rows)
        self._rows = [
            r for r in self._rows if r.expires_at is None or r.expires_at > stamp
        ]
        return before - len(self._rows)

    def remember(
        self,
        owner: str,
        text: str,
        scope: Any = MemoryScope.PERSONAL,
        *,
        project_id: str = "",
        shared_with: Any = (),
        participants: Any = (),
        ttl_seconds: Any = None,
        source: str = "chat",
        now: float | None = None,
    ) -> int:
        if not isinstance(owner, str) or not owner.strip():
            return -1
        if not isinstance(text, str):
            return -1
        clean = redact(text.strip())
        if not clean or len(clean) > MAX_ENTRY_CHARS:
            return -1
        parsed_scope = _coerce_scope(scope)
        if parsed_scope is None:
            return -1
        owner_clean = owner.strip()
        # Slice 62: a non-owner author writes only through the gateway.
        # PROJECT writes stay governed by the flow + ledger check in
        # network_flow.sync (checked there before this store is called);
        # personal/shared/temporary writes need a matching grant here.
        # Peer personal writes are denied by the gateway itself.
        if (
            self._permission_gateway is not None
            and parsed_scope is not MemoryScope.PROJECT
            and owner_clean != getattr(self._permission_gateway, "owner_id", owner_clean)
            and not self._gateway_allows(
                owner_clean, parsed_scope.value, "write",
                project_id.strip() if isinstance(project_id, str) else "",
                False, now,
            )
        ):
            return -1
        if not isinstance(project_id, str):
            return -1
        project_clean = project_id.strip()
        shared_clean = _clean_people(shared_with)
        participants_clean = _clean_people(participants)
        if shared_clean is None or participants_clean is None:
            return -1
        ttl: float | None = None
        if ttl_seconds is not None:
            ttl = _positive_ttl(ttl_seconds)
            if ttl is None:
                return -1

        expires_at: float | None = None
        stamp = self._now(now)
        if parsed_scope is MemoryScope.PERSONAL:
            if project_clean or shared_clean or participants_clean or ttl is not None:
                return -1
        elif parsed_scope is MemoryScope.PROJECT:
            if not project_clean or shared_clean or ttl is not None:
                return -1
            if owner_clean not in participants_clean:
                return -1
        elif parsed_scope is MemoryScope.SHARED:
            if participants_clean or ttl is not None:
                return -1
            # The owner never needs to be their own grantee.
            shared_clean = tuple(p for p in shared_clean if p != owner_clean)
            if not shared_clean:
                return -1
        elif parsed_scope is MemoryScope.TEMPORARY:
            if project_clean or shared_clean or participants_clean or ttl is None:
                return -1
            expires_at = stamp + ttl

        self.purge_expired(stamp)
        self._seq += 1
        entry = ScopedMemoryEntry(
            id=self._next_id,
            owner=owner_clean,
            text=clean,
            source=redact(source) if isinstance(source, str) else "chat",
            seq=self._seq,
            scope=parsed_scope,
            project_id=project_clean,
            shared_with=shared_clean,
            participants=participants_clean,
            expires_at=expires_at,
        )
        self._next_id += 1
        self._rows.append(entry)
        while len(self._rows) > self.cap:
            del self._rows[0]
        self._record("remember", entry, owner_clean, stamp)
        return entry.id

    def _visible_to(self, entry: ScopedMemoryEntry, requester: str) -> bool:
        if entry.owner == requester:
            return True
        if entry.scope is MemoryScope.PROJECT:
            return requester in entry.participants
        if entry.scope is MemoryScope.SHARED:
            return requester in entry.shared_with
        return False  # PERSONAL and TEMPORARY are owner-only, always.

    def recall(
        self,
        requester: str,
        query: str = "",
        *,
        scope: Any = None,
        project_id: str | None = None,
        limit: int = 20,
        now: float | None = None,
    ) -> list[ScopedMemoryEntry]:
        if not isinstance(requester, str) or not requester.strip():
            return []
        who = requester.strip()
        parsed_scope: MemoryScope | None = None
        if scope is not None:
            parsed_scope = _coerce_scope(scope)
            if parsed_scope is None:
                return []  # unknown scope filter: fail closed, show nothing
        if project_id is not None and not isinstance(project_id, str):
            return []
        wanted_project = project_id.strip() if isinstance(project_id, str) else None
        self.purge_expired(now)
        rows = [r for r in self._rows if self._visible_to(r, who)]
        if parsed_scope is not None:
            rows = [r for r in rows if r.scope is parsed_scope]
        if wanted_project is not None:
            rows = [r for r in rows if r.project_id == wanted_project]
        if query:
            needle = str(query).lower()
            rows = [r for r in rows if needle in r.text.lower()]
        try:
            cap = max(0, int(limit))
        except (TypeError, ValueError):
            return []
        if self._permission_gateway is not None:
            # Slice 62: visibility is necessary, not sufficient - each
            # (scope, project) group must also pass the gateway.
            group_ok: dict[tuple[str, str], bool] = {}
            kept: list[ScopedMemoryEntry] = []
            for row in rows:
                key = (row.scope.value, row.project_id)
                if key not in group_ok:
                    group_ok[key] = self._gateway_allows(
                        who, row.scope.value, "read", row.project_id, False, now
                    )
                if group_ok[key]:
                    kept.append(row)
            rows = kept
        rows.sort(key=lambda r: r.seq, reverse=True)
        return rows[:cap]

    def forget(self, owner: str, entry_id: int, *, now: float | None = None, confirmed: bool = False, _gateway_checked: bool = False) -> bool:
        """Owner-only delete. A grantee can never delete the owner's entry."""
        if not isinstance(owner, str) or not owner.strip():
            return False
        who = owner.strip()
        self.purge_expired(now)
        for index, entry in enumerate(self._rows):
            if entry.owner == who and entry.id == entry_id:
                # Slice 62: deletes pass the gateway too (owner_local for
                # the principal; peer delete needs grant + confirmation).
                # _gateway_checked is set ONLY by the trusted host flow
                # (network_flow) after its own actor-correct gateway
                # check, so one delete is checked exactly once: without
                # this, owner-forget of a peer entry would be re-decided
                # as the peer author, and a "once" delete grant would be
                # consumed by the flow check and then fail the recheck.
                # Direct/host callers keep the default False and are
                # always gateway-checked here.
                if not _gateway_checked and not self._gateway_allows(
                    who, entry.scope.value, "delete", entry.project_id,
                    confirmed, now,
                ):
                    return False
                del self._rows[index]
                self._record("forget", entry, who, self._now(now))
                return True
        return False

    def entry_by_id(
        self, entry_id: int, *, now: float | None = None,
        requester: str | None = None,
    ) -> ScopedMemoryEntry | None:
        """Host-side metadata lookup by id (slice 56).

        Returns the live entry or None. This is a read for the
        host's own books (the slice-56 owner-forget surface uses
        it to classify scope/owner/project before deleting); it
        changes no visibility rule - `recall()` stays the only
        visibility-checked read, and `forget()` stays owner-only
        keyed by the entry's recorded author.
        """
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            return None
        self.purge_expired(now)
        for entry in self._rows:
            if entry.id == entry_id:
                if requester is not None:
                    # Slice 62: a named requester is visibility- AND
                    # gateway-checked. The no-requester host lookup
                    # stays for the flow's own classification checks.
                    who = requester.strip() if isinstance(requester, str) else ""
                    if not who or not self._visible_to(entry, who):
                        return None
                    if not self._gateway_allows(
                        who, entry.scope.value, "read", entry.project_id,
                        False, now,
                    ):
                        return None
                return entry
        return None

    def revoke_access(
        self, owner: str, entry_id: int, grantee: Any, *, now: float | None = None
    ) -> bool:
        """Remove one grantee/participant from an entry. Owner only.

        This is the memory-side revoke: after it returns True the grantee's
        recall no longer sees the entry. The owner themselves can never be
        revoked from their own entry.
        """
        if not isinstance(owner, str) or not owner.strip():
            return False
        who = owner.strip()
        target = _clean_people(grantee)
        if not target or len(target) != 1:
            return False
        person = target[0]
        if person == who:
            return False
        self.purge_expired(now)
        for index, entry in enumerate(self._rows):
            if entry.owner != who or entry.id != entry_id:
                continue
            if entry.scope is MemoryScope.SHARED and person in entry.shared_with:
                updated = replace(
                    entry,
                    shared_with=tuple(p for p in entry.shared_with if p != person),
                )
            elif entry.scope is MemoryScope.PROJECT and person in entry.participants:
                updated = replace(
                    entry,
                    participants=tuple(p for p in entry.participants if p != person),
                )
            else:
                return False
            self._rows[index] = updated
            self._record("revoke_access", updated, who, self._now(now))
            return True
        return False

    def clear(
        self,
        owner: str,
        *,
        scope: Any = None,
        project_id: str | None = None,
        now: float | None = None,
    ) -> None:
        """Remove the owner's own entries, optionally narrowed by scope."""
        if not isinstance(owner, str) or not owner.strip():
            return
        who = owner.strip()
        parsed_scope: MemoryScope | None = None
        if scope is not None:
            parsed_scope = _coerce_scope(scope)
            if parsed_scope is None:
                return
        wanted_project = project_id.strip() if isinstance(project_id, str) else None
        self.purge_expired(now)
        self._rows = [
            r
            for r in self._rows
            if not (
                r.owner == who
                and (parsed_scope is None or r.scope is parsed_scope)
                and (wanted_project is None or r.project_id == wanted_project)
            )
        ]
        self._learning_custody_prune(
            who,
            parsed_scope.value if parsed_scope is not None else None,
            wanted_project,
        )

    def count(
        self,
        owner: str | None = None,
        *,
        scope: Any = None,
        project_id: str | None = None,
        now: float | None = None,
    ) -> int:
        parsed_scope: MemoryScope | None = None
        if scope is not None:
            parsed_scope = _coerce_scope(scope)
            if parsed_scope is None:
                return 0
        wanted_project = project_id.strip() if isinstance(project_id, str) else None
        self.purge_expired(now)
        rows = self._rows
        if owner is not None:
            if not isinstance(owner, str):
                return 0
            rows = [r for r in rows if r.owner == owner.strip()]
        if parsed_scope is not None:
            rows = [r for r in rows if r.scope is parsed_scope]
        if wanted_project is not None:
            rows = [r for r in rows if r.project_id == wanted_project]
        return len(rows)

    def audit_events(self) -> list[dict[str, Any]]:
        return [dict(event) for event in self._audit]

    # -- slice 52: host-supplied sharing snapshots -------------------------
    # The store itself is still RAM (`has_disk_surface` below stays
    # False). A host that wants the scoped books to survive fresh
    # Orchestrator instances either supplies this same store object to
    # every invocation or snapshots it through `shared_books.py` into a
    # host-chosen SQLite file. Export/import validate strictly and fail
    # closed (ValueError) on anything malformed.

    def export_state(self) -> dict[str, Any]:
        return {
            "cap": self.cap,
            "next_id": self._next_id,
            "seq": self._seq,
            "rows": [row.as_dict() for row in self._rows],
            "audit": [dict(event) for event in self._audit],
            "learning_custody": [
                {"key": key, **self._learning_custody[key]}
                for key in sorted(self._learning_custody)
            ],
            "learning_tombstones": [
                {"key": fp, **self._learning_tombstones[fp]}
                for fp in sorted(self._learning_tombstones)
            ],
        }

    @classmethod
    def import_state(
        cls, state: Any, clock: Callable[[], float] | None = None
    ) -> "ScopedMemoryStore":
        if not isinstance(state, dict):
            raise ValueError("bad_scoped_state")
        try:
            cap = int(state["cap"])
            next_id = int(state["next_id"])
            seq = int(state["seq"])
            raw_rows = state["rows"]
            raw_audit = state["audit"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("bad_scoped_state") from exc
        if cap < 1 or next_id < 1 or seq < 0:
            raise ValueError("bad_scoped_state")
        if not isinstance(raw_rows, list) or not isinstance(raw_audit, list):
            raise ValueError("bad_scoped_state")
        rows: list[ScopedMemoryEntry] = []
        for raw in raw_rows:
            if not isinstance(raw, dict):
                raise ValueError("bad_scoped_state")
            scope = _coerce_scope(raw.get("scope"))
            shared = _clean_people(raw.get("shared_with"))
            participants = _clean_people(raw.get("participants"))
            expires = raw.get("expires_at")
            if scope is None or shared is None or participants is None:
                raise ValueError("bad_scoped_state")
            if expires is not None:
                try:
                    expires = float(expires)
                except (TypeError, ValueError) as exc:
                    raise ValueError("bad_scoped_state") from exc
                if not math.isfinite(expires):
                    raise ValueError("bad_scoped_state")
            owner = raw.get("owner")
            text = raw.get("text")
            if not isinstance(owner, str) or not owner or not isinstance(text, str):
                raise ValueError("bad_scoped_state")
            try:
                rows.append(
                    ScopedMemoryEntry(
                        id=int(raw["id"]),
                        owner=owner,
                        text=text,
                        source=str(raw.get("source", "chat")),
                        seq=int(raw["seq"]),
                        scope=scope,
                        project_id=str(raw.get("project_id", "")),
                        shared_with=shared,
                        participants=participants,
                        expires_at=expires,
                    )
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("bad_scoped_state") from exc
        audit: list[dict[str, Any]] = []
        for event in raw_audit:
            if not isinstance(event, dict):
                raise ValueError("bad_scoped_state")
            audit.append(dict(event))
        # Slice 91 custody: absent in pre-91 snapshots (empty, the
        # learning service's row-fingerprint backstop then applies);
        # strictly validated when present, fail-closed otherwise.
        raw_custody = state.get("learning_custody", [])
        if not isinstance(raw_custody, list) or len(raw_custody) > 8192:
            raise ValueError("bad_scoped_state")
        custody: dict[str, dict[str, Any]] = {}
        for raw in raw_custody:
            if not isinstance(raw, dict):
                raise ValueError("bad_scoped_state")
            key = raw.get("key")
            cust_owner = raw.get("owner")
            cust_scope = _coerce_scope(raw.get("scope"))
            cust_project = raw.get("project_id", "")
            cust_entry = raw.get("entry_id")
            if (
                not isinstance(key, str) or len(key) != 64
                or any(c not in "0123456789abcdef" for c in key)
                or key in custody
                or cust_scope is None
                or not isinstance(cust_owner, str) or not cust_owner
                or not isinstance(cust_project, str)
                or (cust_entry is not None and (
                    isinstance(cust_entry, bool)
                    or not isinstance(cust_entry, int) or cust_entry < 0))
            ):
                raise ValueError("bad_scoped_state")
            custody[key] = {
                "owner": cust_owner,
                "scope": cust_scope.value,
                "project_id": cust_project,
                "entry_id": cust_entry,
            }
        # Slice 93 tombstones: absent in pre-93 snapshots (empty);
        # strictly validated when present, fail-closed otherwise.
        raw_tombstones = state.get("learning_tombstones", [])
        if not isinstance(raw_tombstones, list) or len(raw_tombstones) > 8192:
            raise ValueError("bad_scoped_state")
        tombstones: dict[str, dict[str, Any]] = {}
        for raw in raw_tombstones:
            if not isinstance(raw, dict):
                raise ValueError("bad_scoped_state")
            fp = raw.get("key")
            tomb_owner = raw.get("owner")
            tomb_scope = _coerce_scope(raw.get("scope"))
            tomb_project = raw.get("project_id", "")
            if (
                not isinstance(fp, str) or len(fp) != 64
                or any(c not in "0123456789abcdef" for c in fp)
                or fp in tombstones
                or tomb_scope is None
                or not isinstance(tomb_owner, str) or not tomb_owner
                or not isinstance(tomb_project, str)
            ):
                raise ValueError("bad_scoped_state")
            tombstones[fp] = {
                "owner": tomb_owner,
                "scope": tomb_scope.value,
                "project_id": tomb_project,
            }
        store = cls(cap=cap, clock=clock)
        store._learning_custody = custody
        store._learning_tombstones = tombstones
        store._rows = rows
        store._next_id = next_id
        store._seq = seq
        store._audit = audit
        return store

    def has_disk_surface(self) -> bool:
        """Explicit, testable statement: this store never persists."""
        return False
