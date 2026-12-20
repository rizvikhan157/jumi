"""Slice 83 tests: durable peer-E2E pins + host-held identity.

Proves, with SIMULATED devices/books only (never a two-phone or
device claim), the bounded Slice 69 residual advance:

  * the snapshot now carries an optional PUBLIC-pins section
    (`peer_e2e_pins`: peer public keys + local fingerprint only)
    solely when an E2E book is supplied - pre-83 snapshots stay
    byte-identical, importable, and load with no pins;
  * durable SQLite mode accepts host-held private BYTES
    (`peer_e2e_private_key_bytes` / a 0600 key file via
    `configure_storage(shared_peer_e2e_key_path=...)`), builds the
    book over the restored ledger, restores the pins, and survives
    a simulated process restart (close + reconfigure, same key
    file): same fingerprint, pins intact, encrypt/decrypt still
    round-trips with a simulated peer;
  * wrong-identity bytes, pins-without-bytes, malformed pins, a
    changed pin and mixed object/bytes shapes all fail closed
    installing nothing - previous books untouched;
  * the private key never enters the snapshot, status dicts or
    audit: only public pins/fingerprints leave the book;
  * the Kotlin hosts deliberately did NOT pass the key path in
    slice 83 (that had to land with the peer-pin surface, or a
    configured book with no pinned peer would fail every sync
    closed); slice 84 supersedes that assert test-only (see
    test_beast_slice84.py); exactly one `.handle(` and the
    notices file are unchanged.

No Pixel/two-phone/screenshot claim is made or implied. Cloud
relay remains NOT built (LAN/QR/manual only); local user-Jumi
chat remains NOT E2E.
"""

import base64
import hashlib
import os
import stat
import sys
import tempfile
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.network import NetworkPermissionLedger, ResourceKind  # noqa: E402
from jumi_runtime.peer_e2e import (  # noqa: E402
    PeerE2EBook,
    validate_peer_pins_state,
)
from jumi_runtime.shared_books import (  # noqa: E402
    SqliteSharedBookStore,
    export_shared_books,
    import_shared_books_with_peer_pins,
    import_shared_books_with_roster,
    make_shared_books,
)

OWNER = "jumi-a"
PEER = "jumi-b"
PROJECT = "proj-83"
SENTINEL = "slice83-private-sentinel-7c1"
NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
KEY_BYTES = bytes(range(32))
OTHER_KEY_BYTES = bytes(range(32, 64))


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = float(now)

    def __call__(self):
        return self.now


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


def _standalone_peer_book(clock):
    """Simulated peer device: own ledger + grants both directions."""
    ledger = NetworkPermissionLedger(clock=clock)
    assert ledger.create_project(PROJECT, OWNER, PEER) is not None
    assert ledger.approve_project(PROJECT, PEER) is not None
    assert ledger.grant(
        OWNER, PEER, ResourceKind.PROJECT, PROJECT, ("read", "write")
    )
    assert ledger.grant(
        PEER, OWNER, ResourceKind.PROJECT, PROJECT, ("read", "write")
    )
    book = PeerE2EBook(PEER, ledger=ledger, clock=clock)
    return book


# -- pins export/restore (book level) ---------------------------------------


def test_public_pins_export_restore_no_private_material():
    clock = FakeClock()
    book_a = PeerE2EBook(OWNER, private_key_bytes=KEY_BYTES, clock=clock)
    book_b = PeerE2EBook(PEER, clock=clock)
    ok, reason = book_a.register_peer(PEER, book_b.public_key_b64())
    assert (ok, reason) == (True, "ok")

    pins = book_a.export_pins()
    assert pins["version"] == 1 and pins["local_jumi"] == OWNER
    assert pins["local_fingerprint"] == book_a.local_fingerprint()
    assert pins["peers"] == {PEER: book_b.public_key_b64()}
    # Private material never rides along: neither the raw key bytes
    # nor their base64 form appear anywhere in the section.
    blob = repr(pins)
    assert base64.b64encode(KEY_BYTES).decode() not in blob
    assert "audit" not in pins

    restored = PeerE2EBook(
        OWNER, private_key_bytes=KEY_BYTES, clock=clock
    )
    assert restored.restore_pins(pins) is True
    assert restored.peer_fingerprint(PEER) == book_a.peer_fingerprint(PEER)
    assert restored.local_fingerprint() == book_a.local_fingerprint()


def test_restore_pins_rejects_changed_wrong_identity_and_malformed():
    clock = FakeClock()
    book_a = PeerE2EBook(OWNER, private_key_bytes=KEY_BYTES, clock=clock)
    book_b = PeerE2EBook(PEER, clock=clock)
    other_b = PeerE2EBook(PEER, clock=clock)
    assert book_a.register_peer(PEER, book_b.public_key_b64()) == (True, "ok")
    pins = book_a.export_pins()

    # Changed pin for an already-pinned peer: rejected, no swap.
    forged = dict(pins)
    forged["peers"] = {PEER: other_b.public_key_b64()}
    assert book_a.restore_pins(forged) is False
    assert book_a.peer_fingerprint(PEER) == book_b.local_fingerprint()

    # Wrong local identity / fingerprint binding.
    wrong_local = dict(pins, local_jumi=PEER)
    assert book_a.restore_pins(wrong_local) is False
    impostor = PeerE2EBook(
        OWNER, private_key_bytes=OTHER_KEY_BYTES, clock=clock
    )
    assert impostor.restore_pins(pins) is False

    # Malformed sections fail validate_peer_pins_state closed.
    for bad in (
        None,
        "nope",
        {"version": 2, "local_jumi": OWNER, "local_fingerprint": "x", "peers": {}},
        {"version": 1, "local_jumi": OWNER, "local_fingerprint": "x",
         "peers": {PEER: "not-base64!!"}},
        {"version": 1, "local_jumi": OWNER, "local_fingerprint": "x",
         "peers": {PEER: base64.b64encode(b"short").decode()}},
        {"version": 1, "local_jumi": OWNER, "local_fingerprint": "x",
         "peers": {OWNER: book_b.public_key_b64()}},
        {"version": 1, "local_jumi": "", "local_fingerprint": "x", "peers": {}},
    ):
        try:
            validate_peer_pins_state(bad)
        except ValueError as exc:
            assert str(exc) == "bad_peer_e2e_pins"
        else:
            raise AssertionError("malformed pins accepted: %r" % (bad,))
        assert book_a.restore_pins(bad) is False


# -- snapshot section (shared_books level) -----------------------------------


def test_snapshot_section_only_when_book_supplied_legacy_ok():
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    book_a = PeerE2EBook(OWNER, private_key_bytes=KEY_BYTES, ledger=ledger, clock=clock)
    book_b = PeerE2EBook(PEER, clock=clock)
    assert book_a.register_peer(PEER, book_b.public_key_b64()) == (True, "ok")

    plain = export_shared_books(scoped, ledger, flow)
    assert "peer_e2e_pins" not in plain

    with_pins = export_shared_books(scoped, ledger, flow, peer_e2e_book=book_a)
    assert with_pins["peer_e2e_pins"]["peers"] == {PEER: book_b.public_key_b64()}
    assert base64.b64encode(KEY_BYTES).decode() not in repr(with_pins)

    _s, _l, _f, _p, _g, _r, pins_state = import_shared_books_with_peer_pins(with_pins)
    assert pins_state == with_pins["peer_e2e_pins"]

    # Pre-83 shape (section removed) still imports; pins come back None.
    legacy = dict(with_pins)
    del legacy["peer_e2e_pins"]
    _s, _l, _f, _p, _g, _r, pins_state = import_shared_books_with_peer_pins(legacy)
    assert pins_state is None

    # The shipped 6-tuple roster form is unchanged in shape.
    six = import_shared_books_with_roster(with_pins)
    assert len(six) == 6

    # Malformed pins section fails every import form closed.
    for form in (import_shared_books_with_peer_pins, import_shared_books_with_roster):
        broken = dict(with_pins)
        broken["peer_e2e_pins"] = {"version": 1, "local_jumi": OWNER,
                                    "local_fingerprint": "x",
                                    "peers": {PEER: "AA=="}}
        try:
            form(broken)
        except ValueError:
            pass
        else:
            raise AssertionError("malformed pins section imported")


def test_sqlite_store_pins_roundtrip():
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    book_a = PeerE2EBook(OWNER, private_key_bytes=KEY_BYTES, ledger=ledger, clock=clock)
    book_b = PeerE2EBook(PEER, clock=clock)
    assert book_a.register_peer(PEER, book_b.public_key_b64()) == (True, "ok")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "books.db")
        store = SqliteSharedBookStore(path, clock=clock)
        assert store.save(scoped, ledger, flow, peer_e2e_book=book_a) is True
        store.close()
        store2 = SqliteSharedBookStore(path, clock=clock)
        loaded = store2.load_with_peer_pins()
        assert loaded is not None and len(loaded) == 7
        assert loaded[6]["peers"] == {PEER: book_b.public_key_b64()}
        store2.close()

        # Saving without a book writes no section (pre-83 shape).
        store3 = SqliteSharedBookStore(path, clock=clock)
        assert store3.save(scoped, ledger, flow) is True
        store3.close()
        store4 = SqliteSharedBookStore(path, clock=clock)
        loaded4 = store4.load_with_peer_pins()
        assert loaded4 is not None and loaded4[6] is None
        store4.close()


# -- bridge durable mode ------------------------------------------------------


def test_bridge_sqlite_durable_identity_survives_restart_simulated():
    _bridge_reset()
    clock = FakeClock()
    peer_book = _standalone_peer_book(clock)
    expected_fp = PeerE2EBook(
        OWNER, private_key_bytes=KEY_BYTES, clock=clock
    ).local_fingerprint()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "books.db")
            android_bridge._OWNER = OWNER
            assert android_bridge.configure_shared_books(
                sqlite_path=db_path,
                clock=clock,
                peer_e2e_private_key_bytes=KEY_BYTES,
            ) is True
            status = android_bridge.peer_e2e_status()
            assert status["configured"] is True and status["available"] is True
            assert status["local_fingerprint"] == expected_fp
            assert status["peers"] == []

            result = android_bridge.register_peer_e2e_key(
                PEER, peer_book.public_key_b64()
            )
            assert result["ok"] is True and result["reason"] == "ok"
            assert result["peers"][0]["peer_jumi"] == PEER
            assert peer_book.public_key_b64() not in repr(result)

            # Simulated process restart: drop everything, reconfigure
            # from the same snapshot + same host-held key bytes. The
            # simulated peer pins our public key (same identity).
            android_bridge.close_storage()
            assert android_bridge.peer_e2e_status()["reason"] == "no_peer_e2e_book"
            android_bridge._OWNER = OWNER
            assert android_bridge.configure_shared_books(
                sqlite_path=db_path,
                clock=clock,
                peer_e2e_private_key_bytes=KEY_BYTES,
            ) is True
            status = android_bridge.peer_e2e_status()
            assert status["local_fingerprint"] == expected_fp
            assert status["peers"] == [
                {"peer_jumi": PEER, "fingerprint": peer_book.local_fingerprint()}
            ]

            # Encrypt/decrypt still round-trips after the restart
            # (simulated peer; grants set on the restored ledger).
            restored_ledger = android_bridge._NETWORK_LEDGER
            assert restored_ledger.create_project(PROJECT, OWNER, PEER) is not None
            assert restored_ledger.approve_project(PROJECT, PEER) is not None
            assert restored_ledger.grant(
                OWNER, PEER, ResourceKind.PROJECT, PROJECT, ("read", "write")
            )
            assert restored_ledger.grant(
                PEER, OWNER, ResourceKind.PROJECT, PROJECT, ("read", "write")
            )
            assert peer_book.register_peer(
                OWNER, android_bridge._PEER_E2E_BOOK.public_key_b64()
            ) == (True, "ok")
            packet, reason = android_bridge._PEER_E2E_BOOK.encrypt_text(
                SENTINEL, recipient_jumi=PEER, flow_id="flow-83",
                pairing_id="pair-83", msg_id="msg-1", project_id=PROJECT,
            )
            assert reason == "ok" and packet is not None
            assert SENTINEL not in repr(packet)
            plain, reason = peer_book.decrypt_packet(
                packet, sender_jumi=OWNER, recipient_jumi=PEER,
                flow_id="flow-83", pairing_id="pair-83",
                msg_id="msg-1", project_id=PROJECT,
            )
            assert reason == "ok" and plain == SENTINEL
    finally:
        _bridge_reset()


def test_bridge_durable_mode_fail_closed_shapes():
    _bridge_reset()
    clock = FakeClock()
    peer_book = PeerE2EBook(PEER, clock=clock)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "books.db")
            android_bridge._OWNER = OWNER
            assert android_bridge.configure_shared_books(
                sqlite_path=db_path, clock=clock,
                peer_e2e_private_key_bytes=KEY_BYTES,
            ) is True
            assert android_bridge.register_peer_e2e_key(
                PEER, peer_book.public_key_b64()
            )["ok"] is True
            android_bridge.close_storage()

            # Wrong identity bytes: fingerprint-bound pins refuse.
            android_bridge._OWNER = OWNER
            assert android_bridge.configure_shared_books(
                sqlite_path=db_path, clock=clock,
                peer_e2e_private_key_bytes=OTHER_KEY_BYTES,
            ) is False
            assert android_bridge.peer_e2e_status()["reason"] == "no_peer_e2e_book"
            assert android_bridge._SCOPED_MEMORY is None

            # Pins present but no identity bytes: fail closed rather
            # than installing books that would drop the pins section.
            assert android_bridge.configure_shared_books(
                sqlite_path=db_path, clock=clock,
            ) is False
            assert android_bridge._SCOPED_MEMORY is None

            # Correct bytes still work afterwards (nothing was mutated).
            assert android_bridge.configure_shared_books(
                sqlite_path=db_path, clock=clock,
                peer_e2e_private_key_bytes=KEY_BYTES,
            ) is True
            assert android_bridge.peer_e2e_status()["peers"][0]["peer_jumi"] == PEER
            android_bridge.close_storage()

            # Bad byte shapes refused.
            android_bridge._OWNER = OWNER
            for bad_bytes in (b"short", "x" * 32, 12345):
                assert android_bridge.configure_shared_books(
                    sqlite_path=db_path, clock=clock,
                    peer_e2e_private_key_bytes=bad_bytes,
                ) is False
    finally:
        _bridge_reset()


def test_bridge_mixed_shapes_rejected_nothing_installed():
    _bridge_reset()
    clock = FakeClock()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "books.db")
            android_bridge._OWNER = OWNER
            # Live book OBJECT in SQLite mode: still refused (slice 69).
            scoped, ledger, flow = make_shared_books(clock=clock)
            book = PeerE2EBook(OWNER, ledger=ledger, clock=clock)
            assert android_bridge.configure_shared_books(
                sqlite_path=db_path, clock=clock, peer_e2e_book=book,
            ) is False
            assert android_bridge._SCOPED_MEMORY is None
            # Private bytes in OBJECT mode: refused (bytes are the
            # durable shape; object mode supplies the book itself).
            assert android_bridge.configure_shared_books(
                scoped_memory=scoped, network_ledger=ledger,
                shared_project_flow=flow, clock=clock,
                peer_e2e_private_key_bytes=KEY_BYTES,
            ) is False
            assert android_bridge._SCOPED_MEMORY is None
    finally:
        _bridge_reset()


def test_configure_storage_key_file_0600_reused_across_restart():
    _bridge_reset()
    clock = FakeClock()
    peer_book = PeerE2EBook(PEER, clock=clock)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "books.db")
            key_path = os.path.join(tmp, "jumi-peer-e2e.key")
            assert android_bridge.configure_storage(
                shared_books_path=db_path,
                shared_peer_e2e_key_path=key_path,
                owner=OWNER,
            ) is True
            assert os.path.isfile(key_path)
            assert stat.S_IMODE(os.stat(key_path).st_mode) == 0o600
            raw = Path(key_path).read_bytes().strip()
            key_bytes = base64.b64decode(raw)
            assert len(key_bytes) == 32
            status = android_bridge.peer_e2e_status()
            assert status["configured"] is True and status["available"] is True
            fingerprint = status["local_fingerprint"]
            assert fingerprint
            assert base64.b64encode(key_bytes).decode() not in repr(status)
            assert android_bridge.register_peer_e2e_key(
                PEER, peer_book.public_key_b64()
            )["ok"] is True

            # Simulated restart through the same public configure path.
            android_bridge.close_storage()
            assert android_bridge.configure_storage(
                shared_books_path=db_path,
                shared_peer_e2e_key_path=key_path,
                owner=OWNER,
            ) is True
            assert Path(key_path).read_bytes().strip() == raw  # reused
            status = android_bridge.peer_e2e_status()
            assert status["local_fingerprint"] == fingerprint
            assert status["peers"][0]["peer_jumi"] == PEER

            # Key path without a books path: ignored, no file created.
            orphan = os.path.join(tmp, "orphan.key")
            assert android_bridge.configure_storage(
                shared_peer_e2e_key_path=orphan, owner=OWNER,
            ) is True
            assert not os.path.exists(orphan)
    finally:
        _bridge_reset()


# -- honest wiring limits + repo guards ---------------------------------------


def test_kotlin_key_path_wired_in_slice84_and_repo_guards():
    root = _root()
    chaquopy = (
        root / "platform/android-voice/app/src/main/java/dev/jumi/voice/ChaquopyVoiceTransport.kt"
    ).read_text()
    runtime = (
        root / "platform/android-voice/app/src/main/java/dev/jumi/voice/JumiRuntime.kt"
    ).read_text()
    # Slice 84 supersedes the slice-83 deliberate limit: both
    # Kotlin hosts now pass the E2E key path together with the
    # peer-pin panel surface (a configured book with no pinned
    # peer fails syncs closed by design, and the panel shows
    # pin-first status instead of plaintext-labelled-encrypted).
    assert "jumi-peer-e2e.key" in chaquopy
    assert "jumi-peer-e2e.key" in runtime
    # The bridge seam the Kotlin wiring uses still exists.
    bridge = (
        root / "platform/android-voice/app/src/main/python/jumi_runtime/android_bridge.py"
    ).read_text()
    assert "shared_peer_e2e_key_path" in bridge

    notices = root / "THIRD_PARTY_NOTICES.md"
    raw = notices.read_bytes()
    assert len(raw) == 347634
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256

    main_activity = (
        root / "platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt"
    ).read_text()
    assert main_activity.count(".handle(") == 1

    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice83.py" in _discovered_test_names()
