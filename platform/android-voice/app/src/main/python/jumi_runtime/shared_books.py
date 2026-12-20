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

import base64
import json
import os
import sqlite3
import threading
from typing import Any, Callable

from .memory import ScopedMemoryStore
from .network import NetworkPermissionLedger
from .network_flow import SharedProjectFlow
from .agent_roster import AgentRosterService
from .pairing import PairingBook
from .permission_gateway import PermissionGateway
from .peer_e2e import validate_peer_pins_state

# Slice 58: snapshot v2 adds the pairing book. The loader still
# reads v1 snapshots (empty pairing book); malformed v2 fails
# closed exactly like v1. The 3-tuple API above stays compatible:
# `import_shared_books`/`SqliteSharedBookStore.load` keep returning
# the triple, and the pairing book rides the opt-in
# `*_with_pairing` forms plus the optional `pairing_book` params.
SNAPSHOT_VERSION = 2
_SUPPORTED_SNAPSHOT_VERSIONS = (1, 2)

# Slice 63: optional encryption-at-rest for the snapshot payload.
# Mechanism: AES-256-GCM via the `cryptography` package (Apache-2.0 OR
# BSD-3-Clause), 12-byte random nonce per save, no homebrew crypto.
# Payload column then holds a JSON envelope
# {"jumi_enc": 1, "alg": "AES-256-GCM", "nonce": b64, "ct": b64} instead
# of the plain snapshot JSON. Plain v1/v2 payloads stay readable (and
# migrate to encrypted on the next save when a key is supplied). An
# envelope with a missing/wrong key, a malformed envelope, or a missing
# `cryptography` install fails closed with ValueError
# ("bad_shared_books_snapshot" / "encryption_unavailable") - generic
# messages only, never decrypted content, never a partial import.
# Key custody is the host's (app-private file in filesDir, 0600): the
# key never enters chat, the repo, the audit log or error text.
ENCRYPTION_ALGORITHM = "AES-256-GCM"
_ENVELOPE_MARKER = "jumi_enc"


def _validate_encryption_key(key: Any) -> bytes:
    if not isinstance(key, (bytes, bytearray)) or len(key) != 32:
        raise ValueError("bad_encryption_key")
    return bytes(key)


def _aesgcm(key: bytes):
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except Exception as exc:  # noqa: BLE001 - fail closed, generic reason
        raise ValueError("encryption_unavailable") from exc
    return AESGCM(key)


def encrypt_snapshot_payload(plain_payload: str, key: Any) -> str:
    """Encrypt one snapshot JSON string into the envelope text."""
    aesgcm = _aesgcm(_validate_encryption_key(key))
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, plain_payload.encode("utf-8"), None)
    return json.dumps(
        {
            _ENVELOPE_MARKER: 1,
            "alg": ENCRYPTION_ALGORITHM,
            "nonce": base64.b64encode(nonce).decode("ascii"),
            "ct": base64.b64encode(ciphertext).decode("ascii"),
        },
        sort_keys=True,
    )


# Host snapshot bridge (Kotlin AndroidKeyStore AES-GCM): used only
# when the `cryptography` wheel cannot load on the device/build
# (missing or refused .so). The bridge does the AES-GCM under a
# Keystore-held key that never leaves the device with a
# Keystore-generated IV; Python keeps owning the envelope format
# and splits the IV out of the bridge's packed return. Bridge
# protocol (duck-typed, base64 text in/out, failures raise):
#   snapshot_bridge_available() -> bool
#   snapshot_encrypt_b64(plain_b64) -> packed_b64 (IV||ct+tag)
#   snapshot_decrypt_b64(packed_b64) -> plain_b64
def snapshot_bridge_usable(bridge: Any) -> bool:
    """True only when a supplied host bridge reports itself usable."""
    if bridge is None:
        return False
    probe = getattr(bridge, "snapshot_bridge_available", None)
    if not callable(probe):
        return False
    try:
        result = probe()
    except Exception:  # noqa: BLE001 - unusable bridge fails closed
        return False
    return result is True or (
        isinstance(result, str) and result.lower() == "true"
    )


def encrypt_snapshot_payload_with_bridge(plain_payload: str, bridge: Any) -> str:
    """Encrypt via the host Keystore bridge into the same envelope."""
    if not snapshot_bridge_usable(bridge):
        raise ValueError("encryption_unavailable")
    packed_b64 = bridge.snapshot_encrypt_b64(
        base64.b64encode(plain_payload.encode("utf-8")).decode("ascii")
    )
    if not isinstance(packed_b64, str) or not packed_b64:
        raise ValueError("encryption_unavailable")
    # Validate shape without trusting it: clean base64 holding a
    # 12-byte IV plus at least a GCM tag and one ciphertext byte.
    try:
        packed = base64.b64decode(packed_b64, validate=True)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("encryption_unavailable") from exc
    if len(packed) <= 12 + 16:
        raise ValueError("encryption_unavailable")
    nonce, raw_ct = packed[:12], packed[12:]
    return json.dumps(
        {
            _ENVELOPE_MARKER: 1,
            "alg": ENCRYPTION_ALGORITHM,
            "nonce": base64.b64encode(nonce).decode("ascii"),
            "ct": base64.b64encode(raw_ct).decode("ascii"),
        },
        sort_keys=True,
    )


def decrypt_snapshot_payload(
    stored_payload: str, key: Any, bridge: Any = None
) -> str:
    """Plain payloads pass through; envelopes need the correct key.

    Any failure raises the same generic ValueError - no partial data,
    no private content in the message.
    """
    try:
        parsed = json.loads(stored_payload)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("bad_shared_books_snapshot") from exc
    if not isinstance(parsed, dict) or _ENVELOPE_MARKER not in parsed:
        return stored_payload
    try:
        if parsed.get(_ENVELOPE_MARKER) != 1 or parsed.get("alg") != ENCRYPTION_ALGORITHM:
            raise ValueError("bad_shared_books_snapshot")
        nonce = base64.b64decode(str(parsed["nonce"]), validate=True)
        ciphertext = base64.b64decode(str(parsed["ct"]), validate=True)
        if len(nonce) != 12:
            raise ValueError("bad_shared_books_snapshot")
        if key is not None:
            plain = _aesgcm(_validate_encryption_key(key)).decrypt(
                nonce, ciphertext, None
            )
            return plain.decode("utf-8")
        if bridge is not None:
            if not snapshot_bridge_usable(bridge):
                raise ValueError("bad_shared_books_snapshot")
            plain_b64 = bridge.snapshot_decrypt_b64(
                base64.b64encode(nonce + ciphertext).decode("ascii")
            )
            if not isinstance(plain_b64, str) or not plain_b64:
                raise ValueError("bad_shared_books_snapshot")
            return base64.b64decode(plain_b64, validate=True).decode("utf-8")
        raise ValueError("bad_shared_books_snapshot")
    except ValueError:
        # Re-raise our own generic reasons (incl. bad key shape) as the
        # one snapshot error so no detail about the failure leaks.
        raise ValueError("bad_shared_books_snapshot") from None
    except Exception:  # noqa: BLE001 - wrong key / tamper: fail closed
        raise ValueError("bad_shared_books_snapshot") from None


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


def export_shared_books(
    scoped: Any, ledger: Any, flow: Any, pairing_book: Any = None,
    permission_gateway: Any = None,
    agent_roster: Any = None,
    peer_e2e_book: Any = None,
) -> dict[str, Any]:
    """Snapshot the triple (+ pairing book when supplied, v2).

    The flow must wrap exactly these two books. Without a supplied
    pairing book the snapshot still carries one (empty) v2 pairing
    book, so every snapshot written from now on is v2 and loads
    through the same path; v1 snapshots remain readable forever.
    """
    _check_wrapping(scoped, ledger, flow)
    book = pairing_book if pairing_book is not None else PairingBook()
    state: dict[str, Any] = {
        "version": SNAPSHOT_VERSION,
        "scoped_memory": scoped.export_state(),
        "network_ledger": ledger.export_state(),
        "shared_project_flow": flow.export_state(),
        "pairing_book": book.export_state(),
    }
    # Slice 62: the gateway section rides along ONLY when a gateway is
    # supplied, so pre-62 snapshots stay byte-identical. Slice 63: the
    # SQLite store below may encrypt this whole payload at rest
    # (AES-256-GCM, host-held key); with no key it stays the plain
    # JSON payload slice 52 shipped - stated honestly either way.
    if permission_gateway is not None:
        state["permission_gateway"] = permission_gateway.export_state()
    # Slice 79: the optional agent-roster section rides along ONLY
    # when a roster service is supplied (same rule as the gateway
    # section above), so pre-79 snapshots stay byte-identical and
    # remain readable. The bridge supplies its live roster on every
    # persist; a malformed section fails the whole import closed.
    if agent_roster is not None:
        state["agent_roster"] = agent_roster.export_state()
    # Slice 83: the optional public-pins section rides along ONLY
    # when a peer E2E book is supplied (same rule as above), so
    # pre-83 snapshots stay byte-identical and readable. It carries
    # peer PUBLIC keys + the local fingerprint only - never a
    # private key (identity bytes stay host-held, see bridge).
    if peer_e2e_book is not None:
        state["peer_e2e_pins"] = peer_e2e_book.export_pins()
    return state


def _import_books(
    state: Any, clock: Callable[[], float] | None = None,
    _with_pins: bool = False,
) -> tuple:
    if not isinstance(state, dict) or state.get("version") not in _SUPPORTED_SNAPSHOT_VERSIONS:
        raise ValueError("bad_shared_books_snapshot")
    try:
        scoped = ScopedMemoryStore.import_state(state["scoped_memory"], clock=clock)
        ledger = NetworkPermissionLedger.import_state(
            state["network_ledger"], clock=clock
        )
        flow = SharedProjectFlow.import_state(
            state["shared_project_flow"], ledger, scoped, clock=clock
        )
        if state["version"] == 2:
            pairing_book = PairingBook.import_state(
                state["pairing_book"], clock=clock
            )
        else:
            # v1 (slice 52-57 snapshots): no pairing book existed.
            pairing_book = PairingBook(clock=clock)
        # Slice 62: optional gateway section (validated when present;
        # a malformed section fails the whole import closed below).
        permission_gateway = None
        if "permission_gateway" in state:
            permission_gateway = PermissionGateway.import_state(
                state["permission_gateway"], ledger=ledger, clock=clock
            )
        # Slice 79: optional agent-roster section (validated when
        # present; absent in every pre-79 snapshot -> None, and the
        # bridge starts an empty roster). The validated state dict
        # itself is returned so the bridge can install it into its
        # live service (which owns the gateway/owner getters).
        agent_roster_state = None
        if "agent_roster" in state:
            agent_roster_state = state["agent_roster"]
            if not AgentRosterService().import_state(agent_roster_state):
                raise ValueError("bad_shared_books_snapshot")
        # Slice 83: optional public-pins section (validated when
        # present; absent in every pre-83 snapshot -> None, and the
        # bridge starts with no restored pins). Validation is
        # structural + X25519-parse when cryptography loads; a
        # malformed section fails the whole import closed below.
        # The clean dict itself is returned only by the _with_pins
        # form; the shipped 6-tuple forms stay exactly as they were.
        peer_pins_state = None
        if "peer_e2e_pins" in state:
            peer_pins_state = validate_peer_pins_state(state["peer_e2e_pins"])
    except KeyError as exc:
        raise ValueError("bad_shared_books_snapshot") from exc
    except ValueError as exc:
        # A malformed sub-book (including a malformed v2 pairing
        # book) fails the whole import closed, under one name.
        if str(exc) == "bad_shared_books_snapshot":
            raise
        raise ValueError("bad_shared_books_snapshot") from exc
    if _with_pins:
        return (
            scoped, ledger, flow, pairing_book, permission_gateway,
            agent_roster_state, peer_pins_state,
        )
    return scoped, ledger, flow, pairing_book, permission_gateway, agent_roster_state


def import_shared_books(
    state: Any, clock: Callable[[], float] | None = None
) -> tuple[ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow]:
    """Rebuild the triple from a snapshot. Fails closed (ValueError).

    Reads v1 and v2 snapshots; a v2 pairing book is validated (and
    rejected when malformed) even though this compat form returns
    only the triple - use `import_shared_books_with_pairing` to get
    the pairing book itself.
    """
    scoped, ledger, flow, _pairing, _gateway, _roster = _import_books(state, clock=clock)
    return scoped, ledger, flow


def import_shared_books_with_pairing(
    state: Any, clock: Callable[[], float] | None = None
) -> tuple[ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow, PairingBook]:
    """Rebuild all four books from a snapshot (v1 -> empty pairing)."""
    return _import_books(state, clock=clock)[:4]


def import_shared_books_with_gateway(
    state: Any, clock: Callable[[], float] | None = None
) -> tuple[ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow, PairingBook, Any]:
    """Rebuild all books incl. the slice-62 gateway (None when absent)."""
    return _import_books(state, clock=clock)[:5]


def import_shared_books_with_roster(
    state: Any, clock: Callable[[], float] | None = None
) -> tuple[ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow, PairingBook, Any, Any]:
    """Rebuild all books incl. gateway + slice-79 roster state.

    The 6th item is the validated roster state dict (or None when
    the snapshot predates slice 79); the bridge installs it into
    its live AgentRosterService. Fails closed (ValueError) exactly
    like the other import forms on any malformed section.
    """
    return _import_books(state, clock=clock)


def import_shared_books_with_peer_pins(
    state: Any, clock: Callable[[], float] | None = None
) -> tuple:
    """Rebuild all books incl. gateway + roster + slice-83 pins state.

    The 7th item is the validated public-pins section (or None when
    the snapshot predates slice 83); the bridge restores it into the
    host-identity E2E book it builds from host-held private bytes.
    Fails closed (ValueError) exactly like the other import forms on
    any malformed section, pins section included.
    """
    return _import_books(state, clock=clock, _with_pins=True)


class SqliteSharedBookStore:
    """One snapshot row in a host-chosen SQLite file.

    Same custody pattern as `SqliteLongTermMemory`: stdlib sqlite3,
    `check_same_thread=False` plus a lock (the Chaquopy bridge may be
    entered from another thread), one table created if absent.
    `has_disk_surface()` is honestly False for ":memory:".
    """

    def __init__(
        self, path: str, clock: Callable[[], float] | None = None,
        encryption_key: Any = None,
        snapshot_bridge: Any = None,
    ) -> None:
        if not isinstance(path, str) or not path:
            raise ValueError("path_required")
        self.path = path
        self._clock = clock
        self._encryption_key = (
            None if encryption_key is None
            else _validate_encryption_key(encryption_key)
        )
        # Host Keystore bridge fallback: engaged only when no
        # cryptography key is held. A supplied-but-unusable bridge
        # makes save() refuse (False, nothing written) rather than
        # silently writing plaintext - see save().
        self._snapshot_bridge = (
            None if self._encryption_key is not None else snapshot_bridge
        )
        self._bridge_usable = snapshot_bridge_usable(self._snapshot_bridge)
        self._lock = threading.Lock()
        self._closed = False
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS shared_books ("
            "id INTEGER PRIMARY KEY CHECK (id = 1), payload TEXT NOT NULL)"
        )
        self._db.commit()

    def _load_parsed(self) -> Any:
        if self._closed:
            raise ValueError("shared_book_store_closed")
        with self._lock:
            row = self._db.execute(
                "SELECT payload FROM shared_books WHERE id = 1"
            ).fetchone()
        if row is None:
            return None
        stored = decrypt_snapshot_payload(
            row[0], self._encryption_key, bridge=self._snapshot_bridge
        )
        return json.loads(stored)

    def is_encrypted(self) -> bool:
        """True when this store writes AES-256-GCM envelopes.

        Key-held cryptography path, or a usable host Keystore
        bridge. A supplied-but-unusable bridge reports False.
        """
        return self._encryption_key is not None or self._bridge_usable

    def load(self) -> tuple[
        ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow
    ] | None:
        """The stored triple, or None when nothing was ever saved."""
        parsed = self._load_parsed()
        if parsed is None:
            return None
        return import_shared_books(parsed, clock=self._clock)

    def load_with_pairing(self) -> tuple[
        ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow, PairingBook
    ] | None:
        """All four stored books, or None when nothing was ever saved."""
        parsed = self._load_parsed()
        if parsed is None:
            return None
        return import_shared_books_with_pairing(parsed, clock=self._clock)

    def load_with_gateway(self) -> tuple[
        ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow, PairingBook, Any
    ] | None:
        """All stored books incl. gateway (5th item, may be None)."""
        parsed = self._load_parsed()
        if parsed is None:
            return None
        return import_shared_books_with_gateway(parsed, clock=self._clock)

    def load_with_roster(self) -> tuple[
        ScopedMemoryStore, NetworkPermissionLedger, SharedProjectFlow, PairingBook, Any, Any
    ] | None:
        """All stored books incl. gateway + roster state (may be None)."""
        parsed = self._load_parsed()
        if parsed is None:
            return None
        return import_shared_books_with_roster(parsed, clock=self._clock)

    def load_with_peer_pins(self) -> tuple | None:
        """All stored books incl. gateway + roster + pins state.

        The 7th item may be None (pre-slice-83 snapshot). Malformed
        sections fail closed via ValueError like every other loader.
        """
        parsed = self._load_parsed()
        if parsed is None:
            return None
        return import_shared_books_with_peer_pins(parsed, clock=self._clock)

    def save(
        self, scoped: Any, ledger: Any, flow: Any, pairing_book: Any = None,
        permission_gateway: Any = None,
        agent_roster: Any = None,
        peer_e2e_book: Any = None,
    ) -> bool:
        """Persist the current snapshot. Returns True on commit."""
        if self._closed:
            return False
        plain_payload = json.dumps(
            export_shared_books(
                scoped, ledger, flow, pairing_book,
                permission_gateway=permission_gateway,
                agent_roster=agent_roster,
                peer_e2e_book=peer_e2e_book,
            ),
            sort_keys=True,
        )
        if self._encryption_key is not None:
            payload = encrypt_snapshot_payload(
                plain_payload, self._encryption_key
            )
        elif self._snapshot_bridge is not None:
            # Bridge engaged: fail closed. An unusable bridge or a
            # failed bridge encryption refuses the save (False,
            # nothing written) - never a silent plaintext write
            # under an encrypted store.
            if not self._bridge_usable:
                return False
            try:
                payload = encrypt_snapshot_payload_with_bridge(
                    plain_payload, self._snapshot_bridge
                )
            except Exception:  # noqa: BLE001 - refuse, write nothing
                return False
        else:
            payload = plain_payload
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
