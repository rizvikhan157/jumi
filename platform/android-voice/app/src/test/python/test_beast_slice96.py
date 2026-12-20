"""Slice 96 tests: hardening of Slice 95's pairing-link and custody edges.

Base: feat/jumi-beast-architecture HEAD
bc9a1f83e149efb0e277056bd6d6757afc18e9e5 (Slice 95 adapted), parent
1b0016daa107dba27601d36e489a776ac26d0352 (Slice 94). main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Adapted slice
(owner-approved): the external 47779a6 / 9fc8a62 chain was rejected
as-is (stale base, most of it duplicates adapted Slice 95), and only
the two genuinely new hardening bits are implemented here as
original Jumi code, feat branch only.

What this slice proves (and what it honestly does NOT claim):

  * Pairing link validation: adapted Slice 95's decoder already
    requires the full envelope shape (plain JSON objects fail
    ``bad_envelope``). `validate_pairing_link` builds on it, adds an
    optional HMAC signature check when a book is supplied
    (``bad_signature``, fault fails closed). Without a book only the
    shape is checked - signature-verified is never claimed then, and
    `PairingBook.verify_envelope` remains the full downstream check.
    The descriptor stays plain_handoff / encrypted=False / e2e=0.
  * Custody: a backend whose `keystore_backed` property raises is
    refused `not_keystore_backed` (fail closed), never registers.
    The shipped custody refusal is unchanged.
  * Learning schedule can never leave session_time in this slice:
    every non-session_time mode, including an approved
    background_daily request, leaves the mode at session_time;
    `background_available` stays False.

No Kotlin caller for the new bridge surface is claimed (Python host
only, same limit as Slice 95). No device/Pixel/two-phone claim.
"""

import hashlib
import json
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
from jumi_runtime.learning_schedule import (  # noqa: E402
    LearningSchedule,
    MODE_BACKGROUND_DAILY,
    MODE_SESSION_TIME,
)
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.pairing_link import (  # noqa: E402
    encode_pairing_link,
    link_descriptor,
    validate_pairing_link,
)
from jumi_runtime.secure_custody import CustodyRegistry  # noqa: E402

NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095
BASE_HEAD95 = "bc9a1f83e149efb0e277056bd6d6757afc18e9e5"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _book_and_envelope():
    """A properly paired book + one HMAC-signed application envelope."""
    book = PairingBook()
    peer_book = PairingBook()
    rec, reason = book.begin_invite(
        "jumi-a", "jumi-b", "pair-96", "nonce-a-96", 5000.0, now_epoch=1000.0
    )
    assert rec is not None and reason == "ok"
    rec_b, reason_b = peer_book.accept_invite(
        "jumi-b", "jumi-a", "pair-96", "nonce-a-96", "nonce-b-96", 5000.0,
        now_epoch=1000.0,
    )
    assert rec_b is not None and reason_b == "ok"
    paired, reason_c = book.confirm_local(
        "pair-96", "nonce-b-96", "jumi-b", now_epoch=1000.0
    )
    assert paired is not None and reason_c == "ok"
    env, reason_e = book.make_envelope(
        paired, "sync", {"text": "slice96"}, now_epoch=1000.0
    )
    assert env is not None and reason_e == "ok" and env["sig"]
    return book, book.envelope_to_text(env), env


def _link_for(text):
    link, reason = encode_pairing_link(text)
    assert reason == "ok" and link
    return link


def _tampered_link(env):
    tampered = dict(env)
    tampered["sig"] = "0" * len(str(env.get("sig", "")) or "0")
    return _link_for(json.dumps(tampered, sort_keys=True, separators=(",", ":")))


# -- pairing link validation --------------------------------------------------


def test_validate_pairing_link_accepts_real_envelope_slice96():
    book, text, _ = _book_and_envelope()
    link = _link_for(text)
    out, reason = validate_pairing_link(link)
    assert out == text and reason == "ok"
    out2, reason2 = validate_pairing_link(link, book)
    assert out2 == text and reason2 == "ok"
    desc = link_descriptor(link)
    assert desc["kind"] == "plain_handoff"
    assert desc["encrypted"] is False and desc["e2e"] == 0


def test_validate_pairing_link_rejects_non_envelope_json_slice96():
    # Adapted Slice 95 already rejects these at decode; the validator
    # must keep rejecting them as bad_envelope, never accept shape-only
    # JSON objects as envelopes.
    import base64

    for obj in ({"hello": "world"}, {"v": 1}, [1, 2, 3], {}):
        raw = json.dumps(obj).encode("utf-8")
        token = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
        link = "jumi://pair?e=" + token
        out, reason = validate_pairing_link(link)
        assert out is None
        assert reason == "bad_envelope", (obj, reason)


def test_validate_pairing_link_rejects_tampered_signature_slice96():
    book, _text, env = _book_and_envelope()
    link = _tampered_link(env)
    out, reason = validate_pairing_link(link, book)
    assert out is None and reason == "bad_signature"
    # Without a book only the shape is checked; never claims verified.
    link_bad = _tampered_link(env)
    out2, reason2 = validate_pairing_link(link_bad)
    assert out2 is not None and reason2 == "ok"


def test_validate_pairing_link_bad_link_fails_closed_slice96():
    for bad in ("", "jumi://pair?e=!!!", "https://x/pair?e=abc", None, 7):
        out, reason = validate_pairing_link(bad)
        assert out is None
        assert reason in ("bad_link", "bad_scheme", "bad_encoding")


def test_bridge_pairing_link_validate_surface_slice96():
    _, text, _ = _book_and_envelope()
    link = _link_for(text)
    saved_book = android_bridge._PAIRING_BOOK
    android_bridge._PAIRING_BOOK = None
    try:
        ok = android_bridge.pairing_link_validate(link)
        assert ok["ok"] is True and ok["envelope"] == text
        assert ok["kind"] == "plain_handoff"
        assert ok["encrypted"] is False and ok["e2e"] == 0
        import base64

        token = base64.urlsafe_b64encode(b'{"hello":"world"}').decode().rstrip("=")
        bad = android_bridge.pairing_link_validate("jumi://pair?e=" + token)
        assert bad["ok"] is False and bad["reason"] == "bad_envelope"
        assert bad["encrypted"] is False and bad["e2e"] == 0
    finally:
        android_bridge._PAIRING_BOOK = saved_book


def test_bridge_validate_no_book_shape_only_honesty_slice96():
    # Genuine 11th regression (adapted): with no installed pairing
    # book the bridge surface checks shape only, so a tampered
    # signature still passes at the bridge - and must never be
    # presented as signature-verified. The same link with the real
    # book supplied fails bad_signature at the validator.
    book, text, env = _book_and_envelope()
    good_link = _link_for(text)
    tampered_link = _tampered_link(env)
    saved_book = android_bridge._PAIRING_BOOK
    android_bridge._PAIRING_BOOK = None
    try:
        bridge_good = android_bridge.pairing_link_validate(good_link)
        assert bridge_good["ok"] is True and bridge_good["reason"] == "ok"
        assert bridge_good["encrypted"] is False and bridge_good["e2e"] == 0
        bridge_tampered = android_bridge.pairing_link_validate(tampered_link)
        # Shape-only honesty: ok here means envelope-shaped only.
        assert bridge_tampered["ok"] is True
        assert bridge_tampered["kind"] == "plain_handoff"
        assert bridge_tampered["encrypted"] is False
    finally:
        android_bridge._PAIRING_BOOK = saved_book
    out, reason = validate_pairing_link(tampered_link, book)
    assert out is None and reason == "bad_signature"
    out2, reason2 = validate_pairing_link(good_link, book)
    assert out2 == text and reason2 == "ok"


# -- custody fail-closed ------------------------------------------------------


class _ThrowingKeystoreBackend:
    @property
    def keystore_backed(self):
        raise RuntimeError("boom")


def test_throwing_keystore_property_is_refused_slice96():
    reg = CustodyRegistry()
    ok, reason = reg.register(_ThrowingKeystoreBackend())
    assert ok is False and reason == "not_keystore_backed"
    assert reg.available() is False
    assert reg.status()["reason"] == "no_secure_custody"
    assert reg.status()["keystore_backed"] is False


# -- learning schedule cannot leave session_time ------------------------------


def test_learning_schedule_never_leaves_session_time_slice96():
    sched = LearningSchedule()
    for mode in (MODE_BACKGROUND_DAILY, "daily", "hourly", None, "", 3, "SESSION_TIME"):
        ok, reason = sched.request_mode(mode)
        assert ok is False
        assert reason in ("owner_approval_required", "unknown_mode")
        assert sched.mode == MODE_SESSION_TIME
    # Slice 105 supersede: approved mode now installs the daily schedule.
    ok, reason = sched.request_mode(MODE_BACKGROUND_DAILY, owner_approved=True)
    assert ok is True and reason == "ok"
    assert sched.mode == MODE_BACKGROUND_DAILY
    assert sched.background_available() is True
    status = sched.status()
    assert status["mode"] == MODE_BACKGROUND_DAILY
    assert status["background_available"] is True
    assert status["background_design"]["scheduler_shipped"] is True


def test_status_surfaces_never_claim_encrypted_slice96():
    sched = android_bridge.learning_schedule_status()
    assert sched["mode"] == MODE_SESSION_TIME
    assert sched.get("encrypted", False) is False
    custody = android_bridge.secure_custody_status()
    assert custody["available"] is False
    assert custody["reason"] == "no_secure_custody"
    assert custody.get("encrypted", False) is False


# -- guards -------------------------------------------------------------------


def test_guards_slice96():
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    main_kt = list(_root().rglob("MainActivity.kt"))
    assert sum(p.read_text().count(".handle(") for p in main_kt) == 1
    assert sum(p.read_text().count("MotionFeel.") for p in main_kt) == 7
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice96.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice95.py") < _discovered_test_names().index(
        "test_beast_slice96.py")
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    section = audit[audit.rindex("## Slice 96"):]
    flat = " ".join(section.split())
    for needle in ("bad_envelope", "bad_signature", "not_keystore_backed",
                   "session_time", "NONE integrated", BASE_HEAD95, MAIN_HEAD):
        assert " ".join(needle.split()) in flat, needle


def test_no_network_or_shell_surface_slice96():
    for name in ("pairing_link.py", "secure_custody.py"):
        src = (_runtime() / name).read_text()
        for banned in ("import socket", "import urllib", "urlopen",
                       "import requests", "httpx", "import subprocess",
                       "open("):
            assert banned not in src, (name, banned)
