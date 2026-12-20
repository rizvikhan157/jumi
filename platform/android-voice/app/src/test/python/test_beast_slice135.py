"""Slice 135 tests: QR E2E invite link (scan-to-pin bootstrap).

Owner order: Jumi Network bosano jabe E2E kore, QR link diye kaj
korte parbe. Proves, with simulated books only (never a device or
two-phone claim):

  * make/decode round-trip: the link carries only PUBLIC material
    (jumi id, X25519 public key, fingerprint), is labelled
    link_encrypted=False, fits the phone QR cap (1800 chars), and
    never contains private key bytes or sentinel content;
  * accept pins through the shipped register_peer rules both ways:
    B pins A from A's QR link and gets a reply invite; A pins B
    from the reply. A changed key for a pinned peer is rejected
    (peer_key_changed); accepting your own invite fails closed;
  * after QR pins land, packet encrypt/decrypt works in both
    directions ONLY with the existing ledger grants (no grant ->
    e2e_not_granted): QR accept creates no grant by itself;
  * tampered links fail closed: fingerprint mismatch, extra field,
    wrong version, extra query param, wrong scheme, bad base64;
  * bridge: no book -> make/accept fail closed with
    no_peer_e2e_book; configured book -> make + accept work through
    the flat host shape, reply link decodes back to this Jumi;
  * Kotlin parity: both hosts override the QR invite calls, the
    details panel wires make/accept/scan buttons and renders the
    QR bitmap, strings + notices stay honest/unchanged.

No Pixel/two-phone claim is made or implied. Relay remains not
built; plain pairing link stays plain_handoff/e2e=0 (slices 90/95).
"""

import base64
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.network import ResourceKind  # noqa: E402
from jumi_runtime.peer_e2e import PeerE2EBook  # noqa: E402
from jumi_runtime.qr_e2e_link import (  # noqa: E402
    SCHEME,
    accept_invite_link,
    decode_invite_link,
    invite_descriptor,
    make_invite_link,
)
from jumi_runtime.shared_books import make_shared_books  # noqa: E402

OWNER = "jumi-a"
PEER = "jumi-b"
PROJECT = "proj-135"
SENTINEL = "slice135-private-sentinel-1a9"
KEY_BYTES = bytes(range(32))
NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"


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


def _voice_dir():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


def _book(owner, with_ledger=True):
    clock = FakeClock()
    ledger = None
    if with_ledger:
        _scoped, ledger, _flow = make_shared_books(clock=clock)
    return PeerE2EBook(owner, ledger=ledger, clock=clock), ledger


def _grant_both_ways(a_book, a_ledger, b_book, b_ledger):
    # Shipped rule: can_collaborate needs an ACTIVE project with
    # both Jumis as participants AND explicit project grants.
    # Each ledger here holds its own copy of the same project.
    for ledger in (a_ledger, b_ledger):
        assert ledger.create_project(PROJECT, OWNER, PEER) is not None
        assert ledger.approve_project(PROJECT, PEER) is not None
        assert ledger.grant(OWNER, PEER, ResourceKind.PROJECT, PROJECT, ("read", "write"))
        assert ledger.grant(PEER, OWNER, ResourceKind.PROJECT, PROJECT, ("read", "write"))


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


# -- link shape ---------------------------------------------------------------


def test_make_decode_roundtrip_public_only_and_qr_sized():
    book, _ledger = _book(OWNER)
    link, reason = make_invite_link(book)
    assert reason == "ok" and link
    assert link.startswith(SCHEME + "?i=")
    assert len(link) <= 1800  # phone QrPairing.MAX_QR_CHARS
    payload, reason = decode_invite_link(link)
    assert reason == "ok"
    assert payload["v"] == 1
    assert payload["jumi"] == OWNER
    assert payload["pub"] == book.public_key_b64()
    assert payload["fp"] == book.local_fingerprint()
    # No private material or content anywhere in the link: the
    # payload carries exactly the four PUBLIC fields, nothing else.
    assert set(payload) == {"v", "jumi", "pub", "fp"}
    assert SENTINEL not in link
    assert "priv" not in link
    desc = invite_descriptor(link)
    assert desc == {
        "ok": True,
        "kind": "e2e_invite_handoff",
        "link_encrypted": False,
        "e2e_invite": 1,
        "scheme": SCHEME,
        "max_chars": 8192,
    }


def test_make_fails_closed_without_book_or_unavailable():
    assert make_invite_link(None) == (None, "no_peer_e2e_book")

    class _Dead:
        local_jumi = OWNER

        def available(self):
            return False

        def public_key_b64(self):
            return ""

        def local_fingerprint(self):
            return ""

    assert make_invite_link(_Dead()) == (None, "e2e_unavailable")
    assert accept_invite_link(None, "whatever") == (
        None, "no_peer_e2e_book", "", "")


# -- bidirectional QR pinning + gated packet flow ------------------------------


def test_qr_accept_both_ways_then_encrypted_packets_with_grants():
    a_book, a_ledger = _book(OWNER)
    b_book, b_ledger = _book(PEER)

    link_a, reason = make_invite_link(a_book)
    assert reason == "ok"
    reply_link, reason, peer_jumi, peer_fp = accept_invite_link(b_book, link_a)
    assert reason == "ok" and reply_link
    assert peer_jumi == OWNER and peer_fp == a_book.local_fingerprint()

    _reply2, reason, peer_jumi, peer_fp = accept_invite_link(a_book, reply_link)
    assert reason == "ok"
    assert peer_jumi == PEER and peer_fp == b_book.local_fingerprint()

    # QR pins alone create NO grant: encrypt must still fail closed.
    packet, reason = a_book.encrypt_text(
        "hello b", recipient_jumi=PEER, flow_id="flow-135",
        pairing_id="pair-135", msg_id="msg-1", project_id=PROJECT)
    assert packet is None and reason == "e2e_not_granted"

    _grant_both_ways(a_book, a_ledger, b_book, b_ledger)

    packet, reason = a_book.encrypt_text(
        "hello b", recipient_jumi=PEER, flow_id="flow-135",
        pairing_id="pair-135", msg_id="msg-1", project_id=PROJECT)
    assert reason == "ok" and packet
    assert "hello b" not in json.dumps(packet)
    text, reason = b_book.decrypt_packet(
        packet, sender_jumi=OWNER, recipient_jumi=PEER,
        flow_id="flow-135", pairing_id="pair-135", msg_id="msg-1",
        project_id=PROJECT)
    assert reason == "ok" and text == "hello b"

    packet, reason = b_book.encrypt_text(
        "hello a", recipient_jumi=OWNER, flow_id="flow-135",
        pairing_id="pair-135", msg_id="msg-2", project_id=PROJECT)
    assert reason == "ok" and packet
    text, reason = a_book.decrypt_packet(
        packet, sender_jumi=PEER, recipient_jumi=OWNER,
        flow_id="flow-135", pairing_id="pair-135", msg_id="msg-2",
        project_id=PROJECT)
    assert reason == "ok" and text == "hello a"


def test_qr_accept_rejects_changed_key_and_self_invite():
    a_book, _ = _book(OWNER, with_ledger=False)
    b_book, _ = _book(PEER, with_ledger=False)
    link_a, _ = make_invite_link(a_book)
    _reply, reason, _pj, _fp = accept_invite_link(b_book, link_a)
    assert reason == "ok"

    # A second, different key for the same peer id: rejected.
    impostor, _ = _book(OWNER, with_ledger=False)
    link_x, _ = make_invite_link(impostor)
    reply, reason, _pj, _fp = accept_invite_link(b_book, link_x)
    assert reply is None and reason == "peer_key_changed"
    assert b_book.peer_fingerprint(OWNER) == a_book.local_fingerprint()

    # Same key again: idempotent ok.
    _reply, reason, _pj, _fp = accept_invite_link(b_book, link_a)
    assert reason == "ok"

    # Own invite on own book: bad_peer_jumi from register_peer.
    reply, reason, _pj, _fp = accept_invite_link(a_book, link_a)
    assert reply is None and reason == "bad_peer_jumi"


def test_tampered_invite_links_fail_closed():
    a_book, _ = _book(OWNER, with_ledger=False)
    b_book, _ = _book(PEER, with_ledger=False)
    link, _ = make_invite_link(a_book)
    payload, _ = decode_invite_link(link)

    def _link_of(obj):
        body = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
        enc = base64.urlsafe_b64encode(body).decode().rstrip("=")
        return f"{SCHEME}?i={enc}"

    bad_fp = dict(payload, fp="0" * 16)
    assert decode_invite_link(_link_of(bad_fp)) == (None, "bad_fingerprint")
    extra = dict(payload, extra="x")
    assert decode_invite_link(_link_of(extra)) == (None, "bad_invite")
    wrong_v = dict(payload, v=2)
    assert decode_invite_link(_link_of(wrong_v)) == (None, "bad_invite")
    short_pub = dict(payload, pub=base64.b64encode(b"short").decode())
    assert decode_invite_link(_link_of(short_pub)) == (None, "bad_peer_key")
    assert decode_invite_link(link.replace(SCHEME, "jumi://pair")) == (None, "bad_scheme")
    assert decode_invite_link(link + "&x=1") == (None, "bad_link")
    assert decode_invite_link(link + "!!") == (None, "bad_encoding")
    assert decode_invite_link(None) == (None, "bad_link")
    assert decode_invite_link("") == (None, "bad_link")
    # Nothing tampered reached the pin store.
    assert b_book.status_dict()["peers"] == []


# -- bridge --------------------------------------------------------------------


def test_bridge_no_book_fails_closed():
    _bridge_reset()
    try:
        assert android_bridge._PEER_E2E_BOOK is None
        made = android_bridge.peer_e2e_qr_invite_make()
        assert made["ok"] is False
        assert made["reason"] == "no_peer_e2e_book"
        assert made["qr_link"] == "" and made["configured"] is False
        peer_book, _ = _book(PEER, with_ledger=False)
        link_b, _ = make_invite_link(peer_book)
        accepted = android_bridge.peer_e2e_qr_invite_accept(link_b)
        assert accepted["ok"] is False
        assert accepted["reason"] == "no_peer_e2e_book"
        assert accepted["peer_count"] == 0
        assert SENTINEL not in repr(made) and SENTINEL not in repr(accepted)
    finally:
        _bridge_reset()


def test_bridge_make_and_accept_roundtrip():
    _bridge_reset()
    clock = FakeClock()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            android_bridge._OWNER = OWNER
            assert android_bridge.configure_shared_books(
                sqlite_path=os.path.join(tmp, "books.db"),
                clock=clock,
                peer_e2e_private_key_bytes=KEY_BYTES,
            ) is True

            made = android_bridge.peer_e2e_qr_invite_make()
            assert made["ok"] is True and made["reason"] == "ok"
            assert made["qr_link"].startswith(SCHEME + "?i=")
            assert len(made["qr_link"]) <= 1800
            assert made["link_encrypted"] is False
            assert made["link_kind"] == "e2e_invite_handoff"
            payload, reason = decode_invite_link(made["qr_link"])
            assert reason == "ok" and payload["jumi"] == OWNER

            peer_book, _ = _book(PEER, with_ledger=False)
            link_b, _ = make_invite_link(peer_book)
            accepted = android_bridge.peer_e2e_qr_invite_accept(link_b)
            assert accepted["ok"] is True and accepted["reason"] == "ok"
            assert accepted["peer_jumi"] == PEER
            assert accepted["peer_fingerprint"] == peer_book.local_fingerprint()
            assert accepted["peer_count"] == 1
            assert accepted["reply_link"].startswith(SCHEME + "?i=")
            reply_payload, reason = decode_invite_link(accepted["reply_link"])
            assert reason == "ok" and reply_payload["jumi"] == OWNER

            # Garbage link through the bridge: closed, pin unchanged.
            bad = android_bridge.peer_e2e_qr_invite_accept("jumi://pair-e2e?i=%%%")
            assert bad["ok"] is False and bad["peer_count"] == 1
            assert SENTINEL not in repr(made) and SENTINEL not in repr(accepted)
    finally:
        _bridge_reset()


# -- Kotlin parity + honest strings --------------------------------------------


def test_kotlin_hosts_and_panel_wire_qr_invite():
    core = (_voice_dir() / "JumiCoreBridge.kt").read_text()
    assert "fun peerE2eQrInviteMake()" in core
    assert "fun peerE2eQrInviteAccept(" in core
    assert "val qrLink" in core and "val replyLink" in core
    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        text = (_voice_dir() / host).read_text()
        assert "peerE2eQrInviteMake" in text, host
        assert "peer_e2e_qr_invite_make" in text, host
        assert "peerE2eQrInviteAccept" in text, host
        assert "peer_e2e_qr_invite_accept" in text, host
    main = (_voice_dir() / "MainActivity.kt").read_text()
    assert "makePeerE2eQrInvite" in main
    assert "acceptPeerE2eQrInvite" in main
    assert "QrPairing.encode" in main
    assert "peerE2eQrImage" in main
    strings = (_root() / "platform/android-voice/app/src/main/res/values/strings.xml").read_text()
    assert "peere2e_qr_make_button" in strings
    assert "peere2e_qr_accept_button" in strings
    assert "peere2e_qr_scan_button" in strings
    notices = hashlib.sha256(
        (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()).hexdigest()
    assert notices == NOTICES_SHA256
