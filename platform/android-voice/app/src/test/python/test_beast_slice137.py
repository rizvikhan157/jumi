"""Slice 137: relay RECEIVE path - poll, decrypt, ack.

The mailbox is keyed by the SENDER fingerprint (peer_pub_fp is the
sender fingerprint; packets carry no recipient field). Proves with
two simulated PeerE2EBooks and a fake mailbox transport (never a
device claim):

  * unconfigured transport/poll/ack/sync fail closed;
  * poll revalidates every packet (allowlist + polled fingerprint);
  * bridge relay_sync decrypts through the shipped book path and
    acks only successfully decrypted packets;
  * a replayed duplicate stays queued and is rejected by the book;
  * no-book and unpinned-sender syncs refuse before any poll;
  * Worker v2 source stays opaque-only, secret-free, durable-backed;
  * Kotlin hosts + owner panel expose the same sync seam.
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.peer_e2e import PeerE2EBook  # noqa: E402
from jumi_runtime.relay_transport import RelayTransport  # noqa: E402

ENDPOINT = "https://relay.example.test"
ALICE = "alice137"
BOB = "bob137"
PROJ = "proj137"
FLOW = "flow137"
PAIR = "pair137"
MSG = "msg137a"
TEXT = "hello bob 137"


class _Ledger:
    def __init__(self, grants):
        self.grants = set(grants)

    def can_collaborate(self, project_id, actor, action):
        return (project_id, actor, action) in self.grants


class _Mailbox:
    """Fake relay mailbox: poster stores by sender fp, fetcher lists."""

    def __init__(self):
        self.by_fp = {}

    def poster(self, endpoint, payload):
        packet = payload["packet"]
        self.by_fp.setdefault(packet["peer_pub_fp"], []).append(dict(packet))
        return 202

    def fetcher(self, endpoint, fp):
        return {"ok": True, "packets": [dict(p) for p in self.by_fp.get(fp, [])]}

    def deleter(self, endpoint, fp, msg_id):
        self.by_fp[fp] = [
            p for p in self.by_fp.get(fp, []) if p["msg_id"] != msg_id
        ]
        return 200

    def count(self, fp):
        return len(self.by_fp.get(fp, []))


def _books():
    ledger = _Ledger({(PROJ, ALICE, "write"), (PROJ, BOB, "read")})
    alice = PeerE2EBook(ALICE, ledger=ledger)
    bob = PeerE2EBook(BOB, ledger=ledger)
    assert alice.register_peer(BOB, bob.public_key_b64())[0]
    assert bob.register_peer(ALICE, alice.public_key_b64())[0]
    return alice, bob


def _packet(alice, text=TEXT):
    packet, reason = alice.encrypt_text(
        text,
        recipient_jumi=BOB,
        flow_id=FLOW,
        pairing_id=PAIR,
        msg_id=MSG,
        project_id=PROJ,
    )
    assert reason == "ok" and packet
    return packet


def _transport(mailbox):
    return RelayTransport(
        ENDPOINT,
        poster=mailbox.poster,
        fetcher=mailbox.fetcher,
        deleter=mailbox.deleter,
    )


def _swap_bridge(book, transport):
    orig = (android_bridge._PEER_E2E_BOOK, android_bridge._RELAY_TRANSPORT)
    android_bridge._PEER_E2E_BOOK = book
    android_bridge._RELAY_TRANSPORT = transport
    return orig


def _restore(orig):
    android_bridge._PEER_E2E_BOOK, android_bridge._RELAY_TRANSPORT = orig


def _app():
    return Path(__file__).resolve().parents[3]


def _read(rel):
    return (_app() / rel).read_text(encoding="utf-8")


def test_poll_and_ack_fail_closed_without_endpoint():
    transport = RelayTransport()
    assert transport.poll_envelopes("fp-any") == ([], "relay_not_configured")
    assert transport.ack_envelope("fp-any", "msg-1") == (
        False,
        "relay_not_configured",
    )
    status = transport.status()
    assert status["configured"] is False
    assert status["receive_supported"] is True
    assert status["poll_configured"] is False
    assert status["mailbox_key"] == "sender_fingerprint"


def test_poll_revalidates_packets_and_ack_bad_request():
    alice, _bob = _books()
    packet = _packet(alice)
    fp = packet["peer_pub_fp"]
    mailbox = _Mailbox()
    transport = _transport(mailbox)
    assert transport.send_envelope(packet) == (True, "ok")
    polled, reason = transport.poll_envelopes(fp)
    assert reason == "ok"
    assert [p["msg_id"] for p in polled] == [MSG]
    # Wrong fingerprint: a packet fetched under another fp refuses.
    wrong = RelayTransport(
        ENDPOINT,
        fetcher=lambda ep, f: {"ok": True, "packets": [dict(packet)]},
    )
    assert wrong.poll_envelopes("fp-someone-else") == (
        [],
        "envelope_not_opaque",
    )
    # Extra plaintext-shaped key refuses the whole poll.
    poisoned = dict(packet)
    poisoned["text"] = "plain"
    extra = RelayTransport(
        ENDPOINT,
        fetcher=lambda ep, f: {"ok": True, "packets": [poisoned]},
    )
    assert extra.poll_envelopes(fp) == ([], "envelope_not_opaque")
    # Fetcher fault fails closed with the generic poll reason.
    def _boom(ep, f):
        raise OSError("down")

    down = RelayTransport(ENDPOINT, fetcher=_boom)
    assert down.poll_envelopes(fp) == ([], "relay_poll_failed")
    # Ack validation + real ack empties the fake mailbox entry.
    assert transport.ack_envelope(fp, "bad msg id") == (
        False,
        "bad_ack_request",
    )
    assert transport.ack_envelope(fp, MSG) == (True, "ok")
    assert mailbox.count(fp) == 0


def test_bridge_sync_two_book_end_to_end():
    alice, bob = _books()
    packet = _packet(alice)
    fp = packet["peer_pub_fp"]
    mailbox = _Mailbox()
    transport = _transport(mailbox)
    assert transport.send_envelope(packet) == (True, "ok")
    assert mailbox.count(fp) == 1
    orig = _swap_bridge(bob, transport)
    try:
        result = android_bridge.relay_sync(ALICE, FLOW, PAIR, PROJ)
    finally:
        _restore(orig)
    assert result["ok"] is True
    assert result["reason"] == "ok"
    assert result["received"] == 1
    assert result["decrypted"] == 1
    assert result["acked"] == 1
    assert result["failed"] == 0
    assert result["messages"] == [{"msg_id": MSG, "text": TEXT}]
    assert json.loads(result["messages_json"]) == result["messages"]
    assert mailbox.count(fp) == 0


def test_bridge_sync_duplicate_replay_stays_queued():
    alice, bob = _books()
    packet = _packet(alice)
    fp = packet["peer_pub_fp"]
    mailbox = _Mailbox()
    transport = _transport(mailbox)
    assert transport.send_envelope(packet) == (True, "ok")
    orig = _swap_bridge(bob, transport)
    try:
        first = android_bridge.relay_sync(ALICE, FLOW, PAIR, PROJ)
        assert first["decrypted"] == 1
        # Same packet delivered again (relay redelivery): the book
        # rejects the replay, and the packet is NOT acked away.
        assert transport.send_envelope(packet) == (True, "ok")
        second = android_bridge.relay_sync(ALICE, FLOW, PAIR, PROJ)
    finally:
        _restore(orig)
    assert second["ok"] is False
    assert second["reason"] == "e2e_decrypt_failed"
    assert second["decrypted"] == 0
    assert second["failed"] == 1
    assert second["messages"] == []
    assert mailbox.count(fp) == 1


def test_bridge_sync_fail_closed_cases():
    alice, bob = _books()
    mailbox = _Mailbox()
    transport = _transport(mailbox)
    # No E2E book configured: refuse before any poll.
    orig = _swap_bridge(None, transport)
    try:
        result = android_bridge.relay_sync(ALICE, FLOW, PAIR, PROJ)
    finally:
        _restore(orig)
    assert result["ok"] is False
    assert result["reason"] == "no_peer_e2e_book"
    # Sender not pinned on this book: refuse before any poll.
    orig = _swap_bridge(bob, transport)
    try:
        result = android_bridge.relay_sync("carol137", FLOW, PAIR, PROJ)
    finally:
        _restore(orig)
    assert result["ok"] is False
    assert result["reason"] == "peer_key_missing"
    # Pinned sender but unconfigured relay: generic fail-closed.
    orig = _swap_bridge(bob, RelayTransport())
    try:
        result = android_bridge.relay_sync(ALICE, FLOW, PAIR, PROJ)
    finally:
        _restore(orig)
    assert result["ok"] is False
    assert result["reason"] == "relay_not_configured"
    assert result["messages"] == []


def test_worker_source_v2_kv_and_secret_free():
    repo = _app().parents[2]
    worker = (repo / "tools" / "cloudflare-relay" / "worker.js").read_text(
        encoding="utf-8"
    )
    assert "env.MAILBOX" in worker
    assert "workers_kv" in worker
    assert "MAILBOX_DO" not in worker
    assert "RelayMailbox" not in worker
    assert "durable_object_sqlite" not in worker
    assert "storage_not_configured" in worker
    assert "DELETE" in worker
    assert "envelope_not_opaque" in worker
    assert "202" in worker
    # v3: bearer-token auth is required, but the token value is a
    # Worker secret read from env - never a literal in this source.
    assert "env.RELAY_TOKEN" in worker
    assert "relay_token_not_configured" in worker
    assert "api.cloudflare.com" not in worker


def test_kotlin_and_ui_sync_seam():
    core = _read("src/main/java/dev/jumi/voice/JumiCoreBridge.kt")
    assert "fun relaySync(" in core
    assert "data class RelayMessage(" in core
    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        host = _read(f"src/main/java/dev/jumi/voice/{name}")
        assert 'relayCall("relay_sync", senderJumi, flowId, pairingId, projectId)' in host
    main = _read("src/main/java/dev/jumi/voice/MainActivity.kt")
    assert "relaySyncButton" in main
    assert "syncRelayFromInputs" in main
    assert "renderRelaySync" in main
    strings = _read("src/main/res/values/strings.xml")
    assert "relay_sync_button" in strings
    assert "Sync encrypted messages" in strings
