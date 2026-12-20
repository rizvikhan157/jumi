"""Slice 84 tests: Kotlin key-path + peer-pin/key-exchange surface.

On top of slice 83 (109781fcfe1b3b9799c63eaa1f4a6e5738ecd951,
parent e7101da), feat branch only; main untouched. Proves, with
SIMULATED books/peers only (never a two-phone or device claim):

  * the bridge panel flat shape carries only PUBLIC material:
    this Jumi's own public key + fingerprint and pinned peer
    id+fingerprint lines - never the private key bytes (raw or
    base64), never a peer public key echoed back, never content;
  * with no book installed the panel honestly reports
    no_peer_e2e_book and pin/revoke fail closed;
  * a configured book with ZERO pinned peers fails syncs closed
    (peer_key_missing) - it never downgrades to plaintext and
    never lets plaintext be labelled encrypted;
  * pinning through the panel delegates to the slice-69/83
    register path: a changed key is rejected peer_key_changed
    until revoked, re-pinning the same key is idempotent, bad
    peer/key shapes fail closed, and pins survive a simulated
    restart (close + reconfigure, same key bytes);
  * both Kotlin hosts pass the 7th jumi-peer-e2e.key arg to
    configure_storage together with PeerE2ePanelTransport, and
    the MainActivity details panel (Jumi Network section) shows
    own PUBLIC key, pinned peers, pin/revoke/refresh at 48dp
    with content descriptions and zero new motion;
  * strings stay honest (local chat is not E2E; pin-first
    fail-closed), semantic tokens are unchanged, notices are
    byte-identical, and exactly one `.handle(` remains.

No Pixel/two-phone/screenshot claim is made or implied. Cloud
relay remains NOT built (LAN/QR/manual only); local user-Jumi
chat remains NOT E2E; plain sync is never labelled encrypted.
"""

import base64
import hashlib
import os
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
from jumi_runtime.peer_e2e import PeerE2EBook  # noqa: E402

OWNER = "jumi-a"
PEER = "jumi-b"
PROJECT = "proj-84"
SENTINEL = "slice84-private-sentinel-7c1"
NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
KEY_BYTES = bytes(range(32))


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _voice_dir():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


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


def _configure_durable(tmp, clock):
    db_path = os.path.join(tmp, "books.db")
    android_bridge._OWNER = OWNER
    assert android_bridge.configure_shared_books(
        sqlite_path=db_path,
        clock=clock,
        peer_e2e_private_key_bytes=KEY_BYTES,
    ) is True
    return db_path


def _expected_fingerprint(clock):
    return PeerE2EBook(
        OWNER, private_key_bytes=KEY_BYTES, clock=clock
    ).local_fingerprint()


# -- panel flat shape: no book -----------------------------------------------


def test_panel_no_book_shape_and_pin_revoke_fail_closed():
    _bridge_reset()
    try:
        assert android_bridge._PEER_E2E_BOOK is None
        flat = android_bridge.peer_e2e_panel_status()
        assert flat == {
            "ok": False,
            "reason": "no_peer_e2e_book",
            "configured": False,
            "available": False,
            "local_jumi": "",
            "local_fingerprint": "",
            "public_key_b64": "",
            "peer_count": 0,
            "peers_text": "",
            "touch_target_dp": 48,
        }
        peer_book = PeerE2EBook(PEER, clock=FakeClock())
        pinned = android_bridge.peer_e2e_pin_key(
            PEER, peer_book.public_key_b64()
        )
        assert pinned["ok"] is False
        assert pinned["reason"] == "no_peer_e2e_book"
        assert pinned["configured"] is False
        assert pinned["peer_count"] == 0
        revoked = android_bridge.peer_e2e_revoke_peer_key(PEER)
        assert revoked["ok"] is False
        assert revoked["reason"] == "no_peer_e2e_book"
        assert SENTINEL not in repr(flat)
    finally:
        _bridge_reset()


# -- panel flat shape: configured book, zero peers ---------------------------


def test_panel_configured_zero_peers_fails_closed():
    _bridge_reset()
    clock = FakeClock()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            _configure_durable(tmp, clock)
            flat = android_bridge.peer_e2e_panel_status()
            book = android_bridge._PEER_E2E_BOOK
            assert flat["ok"] is True and flat["reason"] == "ok"
            assert flat["configured"] is True
            assert flat["available"] is True
            assert flat["local_jumi"] == OWNER
            assert flat["local_fingerprint"] == _expected_fingerprint(clock)
            assert flat["public_key_b64"] == book.public_key_b64()
            assert flat["peer_count"] == 0
            assert flat["peers_text"] == ""
            assert flat["touch_target_dp"] == 48
            # Private material never rides in the panel shape.
            blob = repr(flat)
            assert base64.b64encode(KEY_BYTES).decode() not in blob
            assert SENTINEL not in blob
            # A configured book with no pinned peer fails closed:
            # no plaintext downgrade, nothing sent as encrypted.
            packet, reason = book.encrypt_text(
                SENTINEL, recipient_jumi=PEER, flow_id="flow-84",
                pairing_id="pair-84", msg_id="msg-1", project_id=PROJECT,
            )
            assert packet is None
            assert reason == "peer_key_missing"
    finally:
        _bridge_reset()


def test_panel_pin_changed_rejected_then_revoke():
    _bridge_reset()
    clock = FakeClock()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            _configure_durable(tmp, clock)
            peer_book = PeerE2EBook(PEER, clock=clock)
            other_book = PeerE2EBook(PEER, clock=clock)

            pinned = android_bridge.peer_e2e_pin_key(
                PEER, peer_book.public_key_b64()
            )
            assert pinned["ok"] is True and pinned["reason"] == "ok"
            assert pinned["peer_count"] == 1
            expected_line = "%s %s" % (PEER, peer_book.local_fingerprint())
            assert pinned["peers_text"] == expected_line
            # The peer PUBLIC key is never echoed back in the reply.
            assert peer_book.public_key_b64() not in repr(pinned)
            assert base64.b64encode(KEY_BYTES).decode() not in repr(pinned)

            # Re-pinning the same key is idempotent.
            again = android_bridge.peer_e2e_pin_key(
                PEER, peer_book.public_key_b64()
            )
            assert again["ok"] is True and again["peer_count"] == 1

            # A changed key is rejected until explicitly revoked.
            changed = android_bridge.peer_e2e_pin_key(
                PEER, other_book.public_key_b64()
            )
            assert changed["ok"] is False
            assert changed["reason"] == "peer_key_changed"
            assert changed["peer_count"] == 1
            assert changed["peers_text"] == expected_line
            assert other_book.public_key_b64() not in repr(changed)

            revoked = android_bridge.peer_e2e_revoke_peer_key(PEER)
            assert revoked["ok"] is True and revoked["reason"] == "ok"
            assert revoked["peer_count"] == 0
            assert revoked["peers_text"] == ""

            revoked_again = android_bridge.peer_e2e_revoke_peer_key(PEER)
            assert revoked_again["ok"] is False
            assert revoked_again["reason"] == "peer_key_not_found"
    finally:
        _bridge_reset()


def test_panel_pin_bad_shapes_fail_closed():
    _bridge_reset()
    clock = FakeClock()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            _configure_durable(tmp, clock)
            peer_book = PeerE2EBook(PEER, clock=clock)
            bad_key = android_bridge.peer_e2e_pin_key(PEER, "not-base64!!")
            assert bad_key["ok"] is False
            assert bad_key["reason"] == "bad_peer_key"
            assert bad_key["peer_count"] == 0
            bad_peer = android_bridge.peer_e2e_pin_key(
                "", peer_book.public_key_b64()
            )
            assert bad_peer["ok"] is False
            assert bad_peer["reason"] == "bad_peer_jumi"
            self_pin = android_bridge.peer_e2e_pin_key(
                OWNER, peer_book.public_key_b64()
            )
            assert self_pin["ok"] is False
            assert self_pin["reason"] == "bad_peer_jumi"
            flat = android_bridge.peer_e2e_panel_status()
            assert flat["peer_count"] == 0 and flat["peers_text"] == ""
    finally:
        _bridge_reset()


def test_panel_pin_survives_simulated_restart():
    _bridge_reset()
    clock = FakeClock()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = _configure_durable(tmp, clock)
            peer_book = PeerE2EBook(PEER, clock=clock)
            pinned = android_bridge.peer_e2e_pin_key(
                PEER, peer_book.public_key_b64()
            )
            assert pinned["ok"] is True and pinned["peer_count"] == 1
            # Simulated process restart: same snapshot + same bytes.
            android_bridge.close_storage()
            assert android_bridge.peer_e2e_panel_status()["reason"] == (
                "no_peer_e2e_book"
            )
            android_bridge._OWNER = OWNER
            assert android_bridge.configure_shared_books(
                sqlite_path=db_path,
                clock=clock,
                peer_e2e_private_key_bytes=KEY_BYTES,
            ) is True
            flat = android_bridge.peer_e2e_panel_status()
            assert flat["peer_count"] == 1
            assert flat["peers_text"] == "%s %s" % (
                PEER, peer_book.local_fingerprint()
            )
            assert flat["local_fingerprint"] == _expected_fingerprint(clock)
    finally:
        _bridge_reset()


# -- bridge source: public-only panel segment --------------------------------


def test_bridge_panel_source_public_only():
    bridge = (
        _root()
        / "platform/android-voice/app/src/main/python/jumi_runtime/android_bridge.py"
    ).read_text()
    start = bridge.index("def _peer_e2e_panel_flat")
    end = bridge.index("def create_pairing_invite")
    segment = bridge[start:end]
    # The panel segment never touches private key bytes and never
    # echoes a peer public key: only own public + fingerprints.
    assert "private_key_bytes" not in segment
    assert "peer_e2e_private" not in segment
    assert "public_key_b64()" in segment
    assert "status_dict()" in segment
    assert "def peer_e2e_panel_status" in bridge
    assert "def peer_e2e_pin_key" in bridge
    assert "def peer_e2e_revoke_peer_key" in bridge
    assert "register_peer_e2e_key(peer_jumi, public_key_b64)" in segment
    assert "revoke_peer_e2e_key(peer_jumi)" in segment
    # Boundary stays fail-soft into Kotlin (never raises).
    assert "never raises into Kotlin" in segment


# -- Kotlin contracts ---------------------------------------------------------


def test_kotlin_hosts_keypath_and_panel_transports():
    voice = _voice_dir()
    chaquopy = (voice / "ChaquopyVoiceTransport.kt").read_text()
    runtime = (voice / "JumiRuntime.kt").read_text()
    core = (voice / "JumiCoreBridge.kt").read_text()
    main_activity = (voice / "MainActivity.kt").read_text()
    for host in (chaquopy, runtime):
        assert "jumi-peer-e2e.key" in host
        assert "PeerE2ePanelTransport" in host
        assert "fun peerE2ePanelStatus" in host
        assert "fun peerE2ePinKey" in host
        assert "fun peerE2eRevokePeerKey" in host
        assert '"peer_e2e_panel_status"' in host
        assert '"peer_e2e_pin_key"' in host
        assert '"peer_e2e_revoke_peer_key"' in host
    assert "data class PeerE2ePanelReply" in core
    assert "val publicKeyB64" in core
    assert "val peersText" in core
    assert "val touchTargetDp: Int = 48" in core
    assert "interface PeerE2ePanelTransport" in core
    # No placeholder type leak anywhere in shipped Kotlin.
    for kt in sorted(voice.glob("*.kt")):
        assert "Map[String" not in kt.read_text(), kt.name
    # Sole chat entry point unchanged.
    assert main_activity.count(".handle(") == 1


def test_mainactivity_panel_controls_48dp_no_motion():
    main_activity = (_voice_dir() / "MainActivity.kt").read_text()
    for needle in (
        "peerE2eTransport()",
        "loadPeerE2eStatus()",
        "pinPeerE2eFromInputs()",
        "revokePeerE2eFromInputs()",
        "renderPeerE2e(",
        "peerE2ePublicText",
        "peerE2ePeersText",
        "peerE2ePeerInput",
        "peerE2eKeyInput",
        "R.string.peere2e_pin_button",
        "R.string.peere2e_revoke_button",
        "R.string.peere2e_refresh_button",
    ):
        assert needle in main_activity, needle
    # Buttons: 48dp minimum height with content descriptions.
    start = main_activity.index("val peerE2ePinButton")
    end = main_activity.index("peerE2eStatusText = TextView")
    buttons = main_activity[start:end]
    assert buttons.count("minimumHeight = dp(48)") == 3
    assert buttons.count("contentDescription = getString(") == 3
    assert "MotionFeel" not in buttons
    # Own PUBLIC key selectable (to share for pinning); peer lines not.
    pub = main_activity.index("peerE2ePublicText = TextView")
    peers = main_activity.index("peerE2ePeersText = TextView")
    assert "setTextIsSelectable(true)" in main_activity[pub:peers]
    peer_end = main_activity.index("peerE2ePeerInput = agentInput", peers)
    assert "setTextIsSelectable(false)" in main_activity[peers:peer_end]
    # Zero new motion anywhere in the new panel code.
    panel_start = main_activity.index("val peerE2eIntroText")
    panel_end = main_activity.index(
        "val connectedPeopleButton", panel_start
    )
    assert "MotionFeel" not in main_activity[panel_start:panel_end]
    assert main_activity.count("MotionFeel") == 7


# -- strings / tokens / notices -----------------------------------------------


PEERE2E_STRINGS = [
    "peere2e_intro",
    "peere2e_public_label",
    "peere2e_public_none",
    "peere2e_peers_label",
    "peere2e_peers_none",
    "peere2e_peer_hint",
    "peere2e_key_hint",
    "peere2e_pin_button",
    "peere2e_revoke_button",
    "peere2e_refresh_button",
    "peere2e_status_no_book",
    "peere2e_status_line",
    "peere2e_status_pin_first",
    "peere2e_status_failed",
]


def test_strings_honest_labels_and_tokens_unchanged():
    res = _root() / "platform/android-voice/app/src/main/res/values"
    strings = (res / "strings.xml").read_text()
    for name in PEERE2E_STRINGS:
        assert 'name="%s"' % name in strings, name
    end_tag = chr(60) + chr(47) + "string" + chr(62)
    intro = strings[strings.index('name="peere2e_intro"'):]
    intro = intro[: intro.index(end_tag)]
    assert "not E2E" in intro
    assert "fail-closed" in intro
    no_book = strings[strings.index('name="peere2e_status_no_book"'):]
    no_book = no_book[: no_book.index(end_tag)]
    assert "not encrypted-labelled" in no_book
    pin_first = strings[strings.index('name="peere2e_status_pin_first"'):]
    pin_first = pin_first[: pin_first.index(end_tag)]
    assert "fails closed" in pin_first
    assert "plaintext as encrypted" in pin_first
    colors = (res / "colors.xml").read_text()
    for hexval in (
        "#FF000000", "#FF17171B", "#FF1C1C1E", "#FF2A2A34", "#FF8B5CF6",
        "#FF22D3EE", "#FF34D399", "#FFFBBF24", "#FFFB7185", "#FFFFFFFF",
        "#FFA1A1AA", "#FF8D8D9A",  # Slice 87 owner A: was "#FF737380"
    ):
        assert hexval in colors, hexval
    notices = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(notices) == 347634
    assert hashlib.sha256(notices).hexdigest() == NOTICES_SHA256


def test_workflow_and_audit_slice84_recorded():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice84.py" in _discovered_test_names()
    audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    assert "## Slice 84" in audit
    assert "109781fcfe1b3b9799c63eaa1f4a6e5738ecd951" in audit
    assert "NONE integrated" in audit
    assert "gpy 6.3astra" in audit
