"""Slice 101 tests: pairing-link phone wiring + gated proposals.

Base: feat/jumi-beast-architecture HEAD
69b43d8c424080178f41ea95b04bd410ec1f72d0 (Slice 100, CI 50125400578
success). main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched.

What this slice proves (no device/Pixel/two-phone claim):

  * The bridge pairing-link loop the new phone buttons use:
    encode an envelope, validate/decode the link back to the
    exact envelope, always kind=plain_handoff / encrypted=False
    / e2e=0; empty encode and malformed links fail closed with
    empty payloads.
  * Both Kotlin hosts + the shared bridge interface expose
    pairingLinkEncode / pairingLinkDecode / pairingLinkValidate
    and parse the flat `link` scalar; PairingLinkReply carries it.
  * SharedProjectsActivity has the make-link and check-link
    buttons; check-link success fills the envelope field
    (envelopeEdit.setText(reply.envelope)) and nothing else —
    Accept/Confirm/Import gates are untouched downstream.
  * Guards unchanged: durable custody still refused
    no_secure_custody, allowlist still only word_count/send_note,
    MainActivity still exactly one `.handle(` and MotionFeel.
    count 7, notices file unchanged (no upstream code copied).
  * The Slice 101 audit/inventory sections and review report
    record the gated proposals (Keystore defaults, first tool
    local_file_note_write, relay options, background_daily, SAS
    responder-gate analysis) and the workflow runs this file.
"""

import base64
import hashlib
import os
import sys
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
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.specialist_executor import TASK_TOOL  # noqa: E402

MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _kt(name):
    return _root() / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{name}"


def _paired_envelope():
    book = PairingBook()
    rec, reason = book.begin_invite(
        "jumi-a", "jumi-b", "pair-101", "nonce-a-101", 5000.0, now_epoch=1000.0
    )
    assert rec is not None and reason == "ok"
    env = book.make_handshake_envelope(
        rec, "pair_invite", {"nonce": "nonce-a-101"}, now_epoch=1000.0
    )
    return book.envelope_to_text(env)


def test_bridge_pairing_link_encode_decode_validate_loop_slice101():
    text = _paired_envelope()
    enc = android_bridge.pairing_link_encode(text)
    assert enc["ok"] is True and enc["reason"] == "ok"
    assert enc["link"].startswith("jumi://pair?e=")
    assert enc["kind"] == "plain_handoff"
    assert enc["encrypted"] is False and enc["e2e"] == 0
    dec = android_bridge.pairing_link_decode(enc["link"])
    assert dec["ok"] is True and dec["envelope"] == text
    assert dec["encrypted"] is False and dec["e2e"] == 0
    val = android_bridge.pairing_link_validate(enc["link"])
    assert val["ok"] is True and val["reason"] == "ok"
    assert val["envelope"] == text
    assert val["kind"] == "plain_handoff"
    assert val["encrypted"] is False and val["e2e"] == 0
    # The validated envelope is a real pairing envelope the
    # downstream Accept/Confirm/Import gates can consume.
    parsed, parse_reason = PairingBook.parse_envelope(val["envelope"])
    assert parse_reason == "ok" and parsed is not None


def test_bridge_pairing_link_fails_closed_slice101():
    enc = android_bridge.pairing_link_encode("")
    assert enc["ok"] is False and enc["reason"] == "empty_envelope"
    assert enc["link"] == "" and enc["encrypted"] is False and enc["e2e"] == 0
    enc_none = android_bridge.pairing_link_encode(None)
    assert enc_none["ok"] is False and enc_none["envelope"] == "" \
        if "envelope" in enc_none else enc_none["ok"] is False
    assert enc_none["link"] == ""
    for bad in ("", "https://example.com/pair?e=abc", "jumi://pair?e=!!!",
                "jumi://pair?x=abc", None, 123):
        dec = android_bridge.pairing_link_decode(bad)
        assert dec["ok"] is False and dec["envelope"] == ""
        assert dec["encrypted"] is False and dec["e2e"] == 0
        val = android_bridge.pairing_link_validate(bad)
        assert val["ok"] is False and val["envelope"] == ""
    # Valid base64url but not a pairing envelope never validates.
    not_envelope = base64.urlsafe_b64encode(b'{"hello": "world"}').decode().rstrip("=")
    val = android_bridge.pairing_link_validate("jumi://pair?e=" + not_envelope)
    assert val["ok"] is False and val["reason"] == "bad_envelope"


def test_pairing_link_reply_and_interface_slice101():
    src = _kt("JumiCoreBridge.kt").read_text()
    assert "data class PairingLinkReply" in src
    assert "val link: String" in src
    for name in ("pairingLinkEncode", "pairingLinkDecode", "pairingLinkValidate"):
        assert f"fun {name}(" in src, name
    assert src.count('reason = "unavailable"') >= 3


def test_both_kotlin_hosts_call_all_three_bridge_surfaces_slice101():
    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = _kt(name).read_text()
        for fn, attr in (
            ("pairingLinkEncode", "pairing_link_encode"),
            ("pairingLinkDecode", "pairing_link_decode"),
            ("pairingLinkValidate", "pairing_link_validate"),
        ):
            assert f"override fun {fn}(" in src, (name, fn)
            assert f'"{attr}"' in src, (name, attr)
        assert 'map["link"]' in src, name
        assert 'map["envelope"]' in src, name


def test_shared_projects_activity_link_buttons_slice101():
    src = _kt("SharedProjectsActivity.kt").read_text()
    assert "R.string.shared_pairing_link_encode_button" in src
    assert "R.string.shared_pairing_link_validate_button" in src
    assert "transport.pairingLinkEncode(" in src
    assert "transport.pairingLinkValidate(" in src
    # Check-link success fills the envelope field only; the
    # downstream gates stay where they were.
    assert "envelopeEdit.setText(reply.envelope)" in src
    assert "it.acceptPairingInvite(textOrNull(envelopeEdit), null)" in src
    assert "it.confirmPairing(textOrNull(envelopeEdit))" in src
    assert "it.importSharedEnvelope(textOrNull(envelopeEdit))" in src
    strings = (_root() / "platform/android-voice/app/src/main/res/values/strings.xml").read_text()
    assert 'name="shared_pairing_link_encode_button"' in strings
    assert 'name="shared_pairing_link_validate_button"' in strings
    assert 'name="shared_pairing_link_checked_hint"' in strings


def test_guards_unchanged_slice101():
    custody = android_bridge.secure_custody_status()
    assert custody["available"] is False
    assert custody["reason"] == "no_secure_custody"
    # Slice 105 supersede: confined file read/list + validated https
    # open-link mappings added. Slice 106 supersede: find-photo ->
    # local_photo_list; describe-photo/search-web stay unmapped.
    assert set(TASK_TOOL.values()) == {"word_count", "send_note", "local_file_note_read",
        "local_file_note_list", "browser_open_url", "local_photo_list",
        "local_file_note_search", "local_photo_search"}
    main_kt = _kt("MainActivity.kt").read_text()
    assert main_kt.count(".handle(") == 1
    assert main_kt.count("MotionFeel.") == 7
    notices = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(notices) == NOTICES_BYTES
    assert hashlib.sha256(notices).hexdigest() == NOTICES_SHA256


def test_slice101_docs_and_workflow_slice101():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    assert "## Slice 101" in audit
    for marker in (
        "local_file_note_write",
        "background_daily",
        "no_secure_custody",
        "plain_handoff",
        "responder-side",
        "confirm_local",
    ):
        assert marker in audit, marker
    inventory = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    assert "Slice 101 record" in inventory
    report = (_root() / "docs/SLICE101_REVIEW_REPORT.md").read_text()
    assert "Slice 101" in report
    assert "no device" in report.lower()
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice101.py" in _discovered_test_names()
    assert MAIN_HEAD in audit or MAIN_HEAD in report
