"""Slice 69 tests: peer E2E encrypted sync (X25519 + AES-256-GCM).

Proves, with two simulated devices (never a device claim):

  * encrypt/decrypt round-trip both directions via the existing
    `cryptography` closure (X25519 + HKDF-SHA256 + AESGCM), with a
    fresh nonce per message;
  * tamper, wrong private key, wrong pinned public key and any AAD
    mismatch (flow/pairing/msg/sender/recipient/project) fail
    closed under one generic reason;
  * revoked/missing ledger grants fail encrypt AND decrypt; a
    changed pinned key is rejected until explicitly revoked;
  * orchestrator integration: a PROJECT sync envelope carries only
    ciphertext on the wire (manual/QR text and the localhost LAN
    envelope string included), the receiver stores the decrypted
    text through the shipped gates, and a PERSONAL sentinel never
    crosses;
  * legacy plaintext sync still imports when no E2E book is
    configured, while an E2E packet sent to a book-less receiver
    fails closed instead of landing as ciphertext text;
  * bridge host surfaces are content-free, SQLite snapshot mode
    rejects the (non-persisted) E2E book, snapshot v1/v2 and the
    notices/handle guards are unchanged.

No Pixel/device claim is made or implied.
"""

import base64
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))
from types import SimpleNamespace

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime import peer_e2e as peer_e2e_module  # noqa: E402
from jumi_runtime.lan_pairing import LanPairingServer, send_shared_envelope  # noqa: E402
from jumi_runtime.memory import MemoryScope  # noqa: E402
from jumi_runtime.network import NetworkPermissionLedger, ResourceKind  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.peer_e2e import PeerE2EBook  # noqa: E402
from jumi_runtime.shared_books import (  # noqa: E402
    export_shared_books,
    import_shared_books_with_pairing,
    make_shared_books,
)

OWNER = "jumi-a"
PEER = "jumi-b"
PROJECT = "proj-1"
SENTINEL = "slice69-private-sentinel-9f3"
NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = float(now)

    def __call__(self):
        return self.now


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _device(owner, e2e=False):
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    book = PairingBook(clock=clock)
    e2e_book = (
        PeerE2EBook(owner, ledger=ledger, clock=clock) if e2e else None
    )
    orch = Orchestrator(
        owner=owner, clock=clock, scoped_memory=scoped,
        network_ledger=ledger, shared_project_flow=flow, pairing_book=book,
        peer_e2e_book=e2e_book,
    )
    return SimpleNamespace(
        owner=owner, clock=clock, scoped=scoped, ledger=ledger, flow=flow,
        book=book, e2e=e2e_book, orch=orch,
    )


def _pin_keys(a, b):
    ok, reason = a.e2e.register_peer(b.owner, b.e2e.public_key_b64())
    assert ok and reason == "ok"
    ok, reason = b.e2e.register_peer(a.owner, a.e2e.public_key_b64())
    assert ok and reason == "ok"


def _make(dev, kind, fid, **kw):
    text, reason, meta = dev.orch.make_shared_envelope(kind, fid, **kw)
    assert reason == "ok" and text, (kind, reason, meta)
    return text


def _import(dev, text, expect_ok=True):
    ok, reason, meta = dev.orch.import_shared_envelope(text)
    if expect_ok:
        assert ok is True and reason == "ok", (reason, meta)
    return ok, reason, meta


def _handshake(a, b):
    invite, reason, pid = a.orch.create_pairing_invite(
        b.owner, pairing_id="pair-69", nonce="nonce-a-69"
    )
    assert reason == "ok" and pid == "pair-69" and invite
    accept, reason, pid = b.orch.accept_pairing_invite(
        invite, nonce="nonce-b-69"
    )
    assert reason == "ok" and pid == "pair-69" and accept
    confirm, reason, pid = a.orch.confirm_pairing(accept)
    assert reason == "ok" and pid == "pair-69" and confirm
    _import(b, confirm)
    assert a.book.find_pairing(a.owner, b.owner).state == "paired"
    assert b.book.find_pairing(b.owner, a.owner).state == "paired"


def _drive_to_space(a, b, project=PROJECT):
    fid_a = a.orch.start_shared_project(project, b.owner)
    assert fid_a
    _import(b, _make(a, "invite", fid_a))
    _import(b, _make(a, "check", fid_a))
    assert a.orch.check_shared_project(fid_a) is True
    run_b = b.flow.find_run(project, a.owner, b.owner)
    assert run_b is not None
    assert b.orch.approve_shared_project(run_b.flow_id, b.owner) is True
    _import(a, _make(b, "approve", run_b.flow_id))
    assert a.orch.create_shared_space(fid_a) is True
    _import(b, _make(a, "create", fid_a))
    return fid_a, run_b.flow_id


def _grant_both(a, b, fid_a, fid_b, project=PROJECT):
    gid_ab = a.ledger.grant(
        a.owner, b.owner, ResourceKind.PROJECT, project, ("read", "write")
    )
    assert gid_ab
    _ok, _r, meta = _import(b, _make(a, "grant", fid_a, grant_id=gid_ab))
    mirror_ab = meta["grant_id"]
    gid_ba = b.ledger.grant(
        b.owner, a.owner, ResourceKind.PROJECT, project, ("read", "write")
    )
    assert gid_ba
    _ok, _r, meta = _import(a, _make(b, "grant", fid_b, grant_id=gid_ba))
    mirror_ba = meta["grant_id"]
    return gid_ab, mirror_ab, gid_ba, mirror_ba


def _setup_encrypted():
    a, b = _device(OWNER, e2e=True), _device(PEER, e2e=True)
    _pin_keys(a, b)
    _handshake(a, b)
    fid_a, fid_b = _drive_to_space(a, b)
    grants = _grant_both(a, b, fid_a, fid_b)
    return a, b, fid_a, fid_b, grants


def _project_texts(dev, requester, project=PROJECT):
    rows = dev.scoped.recall(
        requester, scope=MemoryScope.PROJECT, project_id=project
    )
    return [r.text for r in rows]


def _personal_texts(dev, requester):
    rows = dev.scoped.recall(requester, scope=MemoryScope.PERSONAL)
    return [r.text for r in rows]


def _standalone():
    """Two ledgers with an active project + both-direction grants."""
    clock = FakeClock()
    ledgers = {}
    grant_ids = {}
    for side in (OWNER, PEER):
        ledger = NetworkPermissionLedger(clock=clock)
        assert ledger.create_project(PROJECT, OWNER, PEER) is not None
        assert ledger.approve_project(PROJECT, PEER) is not None
        ledgers[side] = ledger
    for side, ledger in ledgers.items():
        other = PEER if side == OWNER else OWNER
        gid_ab = ledger.grant(
            OWNER, PEER, ResourceKind.PROJECT, PROJECT, ("read", "write")
        )
        gid_ba = ledger.grant(
            PEER, OWNER, ResourceKind.PROJECT, PROJECT, ("read", "write")
        )
        assert gid_ab and gid_ba
        grant_ids[side] = {"ab": gid_ab, "ba": gid_ba}
        assert other in (OWNER, PEER)
    book_a = PeerE2EBook(OWNER, ledger=ledgers[OWNER], clock=clock)
    book_b = PeerE2EBook(PEER, ledger=ledgers[PEER], clock=clock)
    assert book_a.register_peer(PEER, book_b.public_key_b64()) == (True, "ok")
    assert book_b.register_peer(OWNER, book_a.public_key_b64()) == (True, "ok")
    return book_a, book_b, ledgers, grant_ids


def _ctx(sender=OWNER, recipient=PEER, flow="flow-69", pairing="pair-69",
         msg="pair-69:jumi-a:1", project=PROJECT):
    return {
        "sender_jumi": sender, "recipient_jumi": recipient,
        "flow_id": flow, "pairing_id": pairing, "msg_id": msg,
        "project_id": project,
    }


def _encrypt_ctx(**over):
    full = _ctx(**over)
    return {
        "recipient_jumi": full["recipient_jumi"],
        "flow_id": full["flow_id"], "pairing_id": full["pairing_id"],
        "msg_id": full["msg_id"], "project_id": full["project_id"],
    }


# -- standalone book ----------------------------------------------------------


def test_peer_e2e_round_trip_both_directions_and_nonce_freshness():
    book_a, book_b, _ledgers, _gids = _standalone()
    text = SENTINEL + " round trip"
    packet, reason = book_a.encrypt_text(text, **_encrypt_ctx())
    assert reason == "ok" and packet is not None
    assert set(packet) == {
        "jumi_e2e", "v", "alg", "msg_id", "nonce", "ct", "peer_pub_fp"
    }
    assert packet["alg"] == "X25519+AES-256-GCM"
    assert SENTINEL not in json.dumps(packet)
    plain, reason = book_b.decrypt_packet(packet, **_ctx())
    assert (plain, reason) == (text, "ok")
    # Packet-level defense in depth: a duplicate authenticated packet is
    # rejected even if a caller bypasses the signed-envelope sequence gate.
    assert book_b.decrypt_packet(packet, **_ctx()) == (None, "e2e_decrypt_failed")

    ctx2 = _ctx(sender=PEER, recipient=OWNER, msg="pair-69:jumi-b:1")
    packet2, reason = book_b.encrypt_text(text, **_encrypt_ctx(
        sender=PEER, recipient=OWNER, msg="pair-69:jumi-b:1"))
    assert reason == "ok" and packet2 is not None
    plain2, reason = book_a.decrypt_packet(packet2, **ctx2)
    assert (plain2, reason) == (text, "ok")

    packet3, reason = book_a.encrypt_text(
        text, **_encrypt_ctx(msg="pair-69:jumi-a:2"))
    assert reason == "ok" and packet3 is not None
    assert packet3["nonce"] != packet["nonce"]
    assert packet3["ct"] != packet["ct"]
    for book in (book_a, book_b):
        assert SENTINEL not in repr(book.audit_events())
        assert book.public_key_b64() not in repr(book.audit_events())


def test_peer_e2e_tamper_wrong_key_and_aad_mismatch_fail_closed():
    book_a, book_b, ledgers, _gids = _standalone()
    packet, reason = book_a.encrypt_text(SENTINEL, **_encrypt_ctx())
    assert reason == "ok" and packet is not None

    tampered = dict(packet)
    ct = packet["ct"]
    tampered["ct"] = ("A" if ct[0] != "A" else "B") + ct[1:]
    assert book_b.decrypt_packet(tampered, **_ctx()) == (None, "e2e_decrypt_failed")

    bad_nonce = dict(packet)
    bad_nonce["nonce"] = base64.b64encode(b"\x00" * 12).decode("ascii")
    assert book_b.decrypt_packet(bad_nonce, **_ctx()) == (None, "e2e_decrypt_failed")

    bad_fp = dict(packet)
    bad_fp["peer_pub_fp"] = "0" * 16
    assert book_b.decrypt_packet(bad_fp, **_ctx()) == (None, "e2e_decrypt_failed")

    for over in (
        {"flow": "flow-other"},
        {"pairing": "pair-other"},
        {"msg": "pair-69:jumi-a:99"},
        {"project": "proj-other"},
        {"sender": PEER, "recipient": OWNER},
        {"recipient": OWNER},
    ):
        assert book_b.decrypt_packet(packet, **_ctx(**over)) == (
            None, "e2e_decrypt_failed"
        ), over

    # Wrong private key: same local id + pinned sender key, other keypair.
    impostor = PeerE2EBook(PEER, ledger=ledgers[PEER], clock=FakeClock())
    assert impostor.register_peer(OWNER, book_a.public_key_b64()) == (True, "ok")
    assert impostor.decrypt_packet(packet, **_ctx()) == (None, "e2e_decrypt_failed")
    assert SENTINEL not in repr(book_b.audit_events())


def test_peer_e2e_revoked_or_missing_grant_fails_both_sides():
    # Sender side: revoking the grant TO the recipient breaks encrypt.
    book_a, _book_b, ledgers, gids = _standalone()
    assert ledgers[OWNER].revoke(gids[OWNER]["ab"], OWNER) is True
    packet, reason = book_a.encrypt_text(SENTINEL, **_encrypt_ctx())
    assert packet is None and reason == "e2e_not_granted"

    # Receiver side: packet made under grants dies after revoke.
    book_a, book_b, ledgers, gids = _standalone()
    packet, reason = book_a.encrypt_text(SENTINEL, **_encrypt_ctx())
    assert reason == "ok" and packet is not None
    assert ledgers[PEER].revoke(gids[PEER]["ab"], OWNER) is True
    assert book_b.decrypt_packet(packet, **_ctx()) == (None, "e2e_decrypt_failed")

    # No ledger at all: default deny, never an accidental allow.
    clock = FakeClock()
    lone = PeerE2EBook(OWNER, clock=clock)
    other = PeerE2EBook(PEER, clock=clock)
    assert lone.register_peer(PEER, other.public_key_b64()) == (True, "ok")
    packet, reason = lone.encrypt_text(SENTINEL, **_encrypt_ctx())
    assert packet is None and reason == "e2e_not_granted"


def test_peer_e2e_pin_lifecycle_and_changed_key_rejected():
    clock = FakeClock()
    book_a = PeerE2EBook(OWNER, ledger=NetworkPermissionLedger(clock=clock), clock=clock)
    book_b = PeerE2EBook(PEER, clock=clock)
    assert book_a.register_peer(OWNER, book_b.public_key_b64()) == (False, "bad_peer_jumi")
    assert book_a.register_peer(PEER, "not-base64!") == (False, "bad_peer_key")
    assert book_a.register_peer(PEER, base64.b64encode(b"short").decode()) == (False, "bad_peer_key")
    assert book_a.register_peer(PEER, book_b.public_key_b64()) == (True, "ok")
    assert book_a.register_peer(PEER, book_b.public_key_b64()) == (True, "ok")

    replacement = PeerE2EBook(PEER, clock=clock)
    assert book_a.register_peer(PEER, replacement.public_key_b64()) == (
        False, "peer_key_changed"
    )
    status = book_a.status_dict()
    assert status["local_fingerprint"] == book_a.local_fingerprint()
    assert status["peers"] == [
        {"peer_jumi": PEER, "fingerprint": book_a.peer_fingerprint(PEER)}
    ]
    assert book_b.public_key_b64() not in repr(status)
    assert book_a.revoke_peer(PEER) is True
    assert book_a.revoke_peer(PEER) is False
    assert book_a.register_peer(PEER, replacement.public_key_b64()) == (True, "ok")


def test_peer_e2e_export_never_carries_private_key():
    clock = FakeClock()
    private = os.urandom(32)
    book_a = PeerE2EBook(OWNER, private_key_bytes=private, clock=clock)
    book_b = PeerE2EBook(PEER, clock=clock)
    assert book_a.register_peer(PEER, book_b.public_key_b64()) == (True, "ok")
    state = book_a.export_state()
    blob = repr(state) + repr(book_a.audit_events()) + repr(book_a.status_dict())
    assert private.hex() not in blob
    assert base64.b64encode(private).decode() not in blob
    assert "private" not in blob

    restored = PeerE2EBook.import_state(
        state, clock=clock, private_key_bytes=private
    )
    assert restored.local_fingerprint() == book_a.local_fingerprint()
    assert restored.peer_fingerprint(PEER) == book_a.peer_fingerprint(PEER)
    fresh = PeerE2EBook.import_state(state, clock=clock)
    assert fresh.local_fingerprint() != book_a.local_fingerprint()
    assert fresh.peer_fingerprint(PEER) == book_a.peer_fingerprint(PEER)


def test_peer_e2e_unavailable_crypto_fails_closed(monkeypatch):
    def _boom():
        raise ValueError("e2e_unavailable")

    monkeypatch.setattr(peer_e2e_module, "_load_crypto", _boom)
    book = PeerE2EBook(OWNER, clock=FakeClock())
    assert book.available() is False
    assert book.public_key_b64() == ""
    assert book.register_peer(PEER, base64.b64encode(b"x" * 32).decode()) == (
        False, "e2e_unavailable"
    )
    packet, reason = book.encrypt_text(SENTINEL, **_encrypt_ctx())
    assert packet is None and reason == "e2e_unavailable"
    assert SENTINEL not in repr(book.audit_events())


# -- orchestrator integration ----------------------------------------------------


def test_orchestrator_encrypted_sync_wire_hides_text_and_receiver_stores_it():
    a, b, fid_a, _fid_b, _grants = _setup_encrypted()
    assert a.scoped.remember(
        OWNER, SENTINEL + " personal-only", MemoryScope.PERSONAL
    ) > 0
    text = SENTINEL + " project body"
    eid = a.orch.sync_shared_project(text, fid_a)
    assert eid > 0
    env = _make(a, "sync", fid_a, entry_id=eid)
    assert SENTINEL not in env
    body = json.loads(env)["body"]
    assert body["e2e"] == 1 and body["scope"] == "project"
    packet = json.loads(body["text"])
    assert packet["jumi_e2e"] == 1 and SENTINEL not in body["text"]

    ok, reason, meta = _import(b, env)
    assert meta["entry_id"] > 0
    assert text in _project_texts(b, PEER)
    assert SENTINEL + " personal-only" not in _project_texts(b, PEER)
    assert SENTINEL + " personal-only" not in _personal_texts(b, PEER)
    for dev in (a, b):
        assert SENTINEL not in repr(dev.e2e.audit_events())
        assert dev.e2e.public_key_b64() not in repr(dev.e2e.audit_events())


def test_orchestrator_personal_entry_never_becomes_a_sync_envelope():
    a, _b, fid_a, _fid_b, _grants = _setup_encrypted()
    personal_id = a.scoped.remember(
        OWNER, SENTINEL + " personal", MemoryScope.PERSONAL
    )
    assert personal_id > 0
    text, reason, _meta = a.orch.make_shared_envelope(
        "sync", fid_a, entry_id=personal_id
    )
    assert text is None and reason == "bad_scope"
    assert SENTINEL not in repr(a.e2e.audit_events())


def test_orchestrator_encrypt_refuses_after_grant_revoke():
    a, _b, fid_a, _fid_b, grants = _setup_encrypted()
    gid_ab = grants[0]
    assert a.ledger.revoke(gid_ab, OWNER) is True
    eid = a.orch.sync_shared_project(SENTINEL + " after revoke", fid_a)
    assert eid > 0  # local entry still created by the shipped flow gate
    text, reason, _meta = a.orch.make_shared_envelope(
        "sync", fid_a, entry_id=eid
    )
    assert text is None and reason == "e2e_not_granted"


def test_orchestrator_legacy_plain_sync_and_bookless_receiver():
    # Legacy: neither side has a book - slice-58 plaintext body ships.
    a, b = _device(OWNER), _device(PEER)
    _handshake(a, b)
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    eid = a.orch.sync_shared_project("legacy plain note 69", fid_a)
    assert eid > 0
    env = _make(a, "sync", fid_a, entry_id=eid)
    assert "legacy plain note 69" in env
    assert json.loads(env)["body"].get("e2e") == 0
    assert type(json.loads(env)["body"]["e2e"]) is int
    _import(b, env)
    assert "legacy plain note 69" in _project_texts(b, PEER)

    # Mixed: sender encrypted, receiver has no book - fail closed.
    a2, b2 = _device(OWNER, e2e=True), _device(PEER, e2e=False)
    peer_key_source = PeerE2EBook(PEER, clock=FakeClock())
    assert a2.e2e.register_peer(
        PEER, peer_key_source.public_key_b64()
    ) == (True, "ok")
    _handshake(a2, b2)
    fid_a2, fid_b2 = _drive_to_space(a2, b2)
    _grant_both(a2, b2, fid_a2, fid_b2)
    eid2 = a2.orch.sync_shared_project(SENTINEL + " mixed", fid_a2)
    assert eid2 > 0
    env2 = _make(a2, "sync", fid_a2, entry_id=eid2)
    assert SENTINEL not in env2
    ok, reason, meta = b2.orch.import_shared_envelope(env2)
    assert ok is False and reason == "e2e_unavailable"
    assert SENTINEL not in _project_texts(b2, PEER)
    assert json.loads(env2)["body"]["text"] not in _project_texts(b2, PEER)


def test_lan_envelope_bytes_carry_no_sentinel_and_import_decrypts():
    a, b, fid_a, _fid_b, _grants = _setup_encrypted()
    text = SENTINEL + " over lan"
    eid = a.orch.sync_shared_project(text, fid_a)
    assert eid > 0
    env = _make(a, "sync", fid_a, entry_id=eid)
    seen = []

    def import_on_b(payload):
        seen.append(payload)
        ok, reason, meta = b.orch.import_shared_envelope(payload)
        resp = {"ok": ok, "reason": reason, "kind": meta.get("kind", "")}
        return resp

    with LanPairingServer(
        "127.0.0.1", 0,
        lambda t: {"ok": False, "reason": "failed"}, import_on_b,
    ) as srv:
        code, resp = send_shared_envelope(srv.url, env)
    assert code == 200 and resp["ok"] is True and resp["kind"] == "sync"
    assert seen == [env]
    assert SENTINEL not in seen[0] and SENTINEL not in repr(resp)
    assert text in _project_texts(b, PEER)


# -- bridge + compatibility --------------------------------------------------------


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


def test_bridge_peer_e2e_surfaces_content_free_and_sqlite_rejects_book():
    _bridge_reset()
    clock = FakeClock()
    try:
        assert android_bridge.peer_e2e_status()["reason"] == "no_peer_e2e_book"
        assert android_bridge.register_peer_e2e_key(
            PEER, base64.b64encode(b"x" * 32).decode()
        )["reason"] == "no_peer_e2e_book"

        scoped, ledger, flow = make_shared_books(clock=clock)
        pairing = PairingBook(clock=clock)
        e2e_book = PeerE2EBook(OWNER, ledger=ledger, clock=clock)
        android_bridge._OWNER = OWNER
        assert android_bridge.configure_shared_books(
            scoped_memory=scoped, network_ledger=ledger,
            shared_project_flow=flow, pairing_book=pairing,
            peer_e2e_book=e2e_book,
        ) is True
        status = android_bridge.peer_e2e_status()
        assert status["ok"] is True and status["configured"] is True
        assert status["available"] is True
        assert status["local_fingerprint"] == e2e_book.local_fingerprint()

        peer_pub = PeerE2EBook(PEER, clock=clock).public_key_b64()
        result = android_bridge.register_peer_e2e_key(PEER, peer_pub)
        assert result["ok"] is True and result["reason"] == "ok"
        assert peer_pub not in repr(result)
        assert result["peers"][0]["peer_jumi"] == PEER

        changed = PeerE2EBook(PEER, clock=clock).public_key_b64()
        result = android_bridge.register_peer_e2e_key(PEER, changed)
        assert result["ok"] is False and result["reason"] == "peer_key_changed"
        result = android_bridge.revoke_peer_e2e_key(PEER)
        assert result["ok"] is True and result["peers"] == []
        result = android_bridge.revoke_peer_e2e_key(PEER)
        assert result["ok"] is False and result["reason"] == "peer_key_not_found"

        # SQLite snapshot mode refuses the non-persisted E2E book and
        # leaves the installed object-mode books untouched.
        with tempfile.TemporaryDirectory() as tmp:
            assert android_bridge.configure_shared_books(
                sqlite_path=os.path.join(tmp, "books.db"),
                peer_e2e_book=e2e_book,
            ) is False
        assert android_bridge.peer_e2e_status()["configured"] is True
    finally:
        _bridge_reset()


def test_snapshot_shapes_and_repo_guards_unchanged_slice69():
    a, _b, _fid_a, _fid_b, _grants = _setup_encrypted()
    state = export_shared_books(a.scoped, a.ledger, a.flow, a.book)
    assert "peer_e2e_book" not in state and "peer_e2e" not in repr(state)
    _scoped2, _ledger2, _flow2, book2 = import_shared_books_with_pairing(state)
    assert book2.find_pairing(OWNER, PEER).state == "paired"
    v1 = dict(state)
    del v1["pairing_book"]
    v1["version"] = 1
    _s1, _l1, _f1, book1 = import_shared_books_with_pairing(v1)
    assert book1.records() == []

    notices = _root() / "THIRD_PARTY_NOTICES.md"
    raw = notices.read_bytes()
    assert len(raw) == 344015
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256

    main_activity = (
        _root()
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt"
    ).read_text()
    assert main_activity.count(".handle(") == 1

    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice69.py" in _discovered_test_names()
    assert "cryptography==44.0.3" in workflow
