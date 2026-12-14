"""Slice 52: host-supplied shared books for the slice-48/49 layers.

Slice 51 wired `ScopedMemoryStore`, `NetworkPermissionLedger` and
`SharedProjectFlow` into every fresh `Orchestrator` - which made those
books per-invocation RAM in the shipped bridge: a shared project
started, granted or synced in one `handle()` invocation was invisible
to the next. This module is the host seam that closes exactly that
gap, and nothing else:

  * `make_shared_books()` builds one correctly-wrapped RAM triple
    (flow over ledger + scoped store) a host may supply to every
    invocation.
  * `export_shared_books()` / `import_shared_books()` snapshot and
    restore the triple verbatim (entries, grants, projects, runs,
    entry ownership, audit, sequence counters). Malformed snapshots
    fail closed with ValueError.
  * `SqliteSharedBookStore` persists one snapshot in a HOST-CHOSEN
    SQLite file (stdlib `sqlite3`, the same pattern as
    `SqliteLongTermMemory`), so the books survive process restart on
    the same device. It writes only to the path the host supplied;
    with no host supply the bridge keeps the shipped per-invocation
    RAM behaviour and nothing touches disk.

Semantics are preserved, not redefined: scope isolation, default
deny, check-records-presence-without-granting, approve-alone-grants-
nothing and sync-needs-`can_collaborate(write)` all live in the
underlying books and are only carried across invocations here. The
legacy owner-scoped memory store stays the persistence/context
authority (slice 51); this snapshot carries the scoped store beside
it, never instead of it.

No transport: no sockets, no pairing, no sync-over-network. Pattern
only (Copilot stack): this is Jumi code over stdlib, no
Hermes/OpenClaw/LangGraph code copied. Timestamps are the books'
existing monotonic clocks, which survive process restart on one
device but are not wall-clock promises across reboots.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from typing import Any, Callable

from .memory import ScopedMemoryStore
from .network import NetworkPermissionLedger
from .network_flow import SharedProjectFlow

SNAPSHOT_VERSION = 1


def make_shared_books(
    clock: Callable[[], float] | None = None,
) -> tuple[ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow]:
    """One fresh, correctly wrapped RAM triple: flow over ledger + store."""
    scoped = ScopedMemoryStore(clock=clock)
    ledger = NetworkPermissionLedger(clock=clock)
    flow = SharedProjectFlow(ledger, scoped, clock=clock)
    return scoped, ledger, flow


def _check_wrapping(scoped: Any, ledger: Any, flow: Any) -> None:
    if scoped is None or ledger is None or flow is None:
        raise ValueError("shared_books_incomplete")
    if getattr(flow, "_ledger", None) is not ledger:
        raise ValueError("flow_books_mismatch")
    if getattr(flow, "_memory", None) is not scoped:
        raise ValueError("flow_books_mismatch")


def export_shared_books(scoped: Any, ledger: Any, flow: Any) -> dict[str, Any]:
    """Snapshot the triple. The flow must wrap exactly these two books."""
    _check_wrapping(scoped, ledger, flow)
    return {
        "version": SNAPSHOT_VERSION,
        "scoped_memory": scoped.export_state(),
        "network_ledger": ledger.export_state(),
        "shared_project_flow": flow.export_state(),
    }


def import_shared_books(
    state: Any, clock: Callable[[], float] | None = None
) -> tuple[ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow]:
    """Rebuild the triple from a snapshot. Fails closed (ValueError)."""
    if not isinstance(state, dict) or state.get("version") != SNAPSHOT_VERSION:
        raise ValueError("bad_shared_books_snapshot")
    try:
        scoped = ScopedMemoryStore.import_state(state["scoped_memory"], clock=clock)
        ledger = NetworkPermissionLedger.import_state(
            state["network_ledger"], clock=clock
        )
        flow = SharedProjectFlow.import_state(
            state["shared_project_flow"], ledger, scoped, clock=clock
        )
    except KeyError as exc:
        raise ValueError("bad_shared_books_snapshot") from exc
    return scoped, ledger, flow


class SqliteSharedBookStore:
    """One snapshot row in a host-chosen SQLite file.

    Same custody pattern as `SqliteLongTermMemory`: stdlib sqlite3,
    `check_same_thread=False` plus a lock (the Chaquopy bridge may be
    entered from another thread), one table created if absent.
    `has_disk_surface()` is honestly False for ":memory:".
    """

    def __init__(
        self, path: str, clock: Callable[[], float] | None = None
    ) -> None:
        if not isinstance(path, str) or not path:
            raise ValueError("path_required")
        self.path = path
        self._clock = clock
        self._lock = threading.Lock()
        self._closed = False
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS shared_books ("
            "id INTEGER PRIMARY KEY CHECK (id = 1), payload TEXT NOT NULL)"
        )
        self._db.commit()

    def load(self) -> tuple[
        ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow
    ] | None:
        """The stored triple, or None when nothing was ever saved."""
        if self._closed:
            raise ValueError("shared_book_store_closed")
        with self._lock:
            row = self._db.execute(
                "SELECT payload FROM shared_books WHERE id = 1"
            ).fetchone()
        if row is None:
            return None
        parsed = json.loads(row[0])
        return import_shared_books(parsed, clock=self._clock)

    def save(self, scoped: Any, ledger: Any, flow: Any) -> bool:
        """Persist the current triple snapshot. Returns True on commit."""
        if self._closed:
            return False
        payload = json.dumps(
            export_shared_books(scoped, ledger, flow), sort_keys=True
        )
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO shared_books (id, payload) VALUES (1, ?)",
                (payload,),
            )
            self._db.commit()
        return True

    def has_disk_surface(self) -> bool:
        """True only for a real file - ':memory:' is not persistence."""
        return self.path != ":memory:"

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._db.close()
                self._closed = True
