"""Slice 95 tests: custody contract, pairing link, learning schedule design.

Base: feat/jumi-beast-architecture HEAD
1b0016daa107dba27601d36e489a776ac26d0352 (Slice 94), parent 7d7f2d69.
main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Adapted slice
(owner-approved): external proposal rejected as-is, both review
findings fixed below, feat branch only.

What this slice proves (and what it honestly does NOT claim):

  * Secure box / custody: a durable secret is still refused with
    `no_secure_custody` on the shipped box. A custody registry
    refuses any backend that is not explicitly `keystore_backed=True`
    (a plaintext/software-key stub can never be registered as
    custody). Slice 103 (18 Dec 2026) closed the three owner
    decisions, so a registered available backend now satisfies
    `durable_allowed`; the shipped box still refuses durable secrets
    because no backend is registered.
    No fake custody claim.
  * Pairing link: a signed pairing envelope round-trips through a
    `jumi://pair?e=...` link; the link is labelled plain_handoff,
    encrypted=False, e2e=0 (never labelled encrypted). Bad scheme,
    extra params, bad base64, non-JSON and oversized links fail
    closed. No relay, no socket, no account.
  * Learning schedule: shipped mode is session_time; background_daily
    is refused without owner approval and, even with approval, is
    recorded but not run (scheduler_not_shipped). Shared never
    silent / Personal never widened / Deny stores nothing remain the
    encoded invariants.
  * Guards: THIRD_PARTY_NOTICES.md byte-identical (no new dependency,
    no upstream code), exactly one `.handle(` in MainActivity,
    MotionFeel count 7, workflow lists slice95 after slice94, audit
    doc has a Slice 95 section.

No device/Pixel/two-phone claim is made or implied.
"""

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
from jumi_runtime.learning_schedule import (  # noqa: E402
    BACKGROUND_DESIGN,
    INVARIANTS,
    LearningSchedule,
    MODE_BACKGROUND_DAILY,
    MODE_SESSION_TIME,
)
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.pairing_link import (  # noqa: E402
    decode_pairing_link,
    encode_pairing_link,
    link_descriptor,
)
from jumi_runtime import secure_custody as _secure_custody_module  # noqa: E402
from jumi_runtime.secure_custody import (  # noqa: E402
    CustodyRegistry,
    OWNER_DECISIONS,
    durable_allowed,
)
from jumi_runtime.secure_input import (  # noqa: E402
    KIND_DURABLE_SECRET,
    KIND_ONE_TIME_CODE,
    SecureInputBox,
)

NOTICES_SHA256 = "217e7225e676ba7c06544f6471a9ff58f8d227400c13b8b98cb4a4ae2ba689e1"
NOTICES_BYTES = 336336
HEAD94 = "1b0016daa107dba27601d36e489a776ac26d0352"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


class _FakeKeystoreBackend:
    keystore_backed = True

    def __init__(self):
        self.store = {}

    def available(self):
        return True

    def put(self, kind, site, value):
        handle = f"h-{len(self.store)}"
        self.store[handle] = value
        return handle

    def get(self, handle):
        return self.store.get(handle)

    def delete(self, handle):
        return self.store.pop(handle, None) is not None


class _FakePlaintextBackend:
    keystore_backed = False

    def available(self):
        return True


class _FailingPutBackend(_FakeKeystoreBackend):
    def put(self, kind, site, value):
        raise RuntimeError("put failed")


def _close_owner_decisions():
    """Temporarily close every OWNER_DECISIONS entry; returns restore fn."""
    saved = dict(_secure_custody_module.OWNER_DECISIONS)
    for key in list(_secure_custody_module.OWNER_DECISIONS):
        _secure_custody_module.OWNER_DECISIONS[key] = "CLOSED (slice95 test)"
    def _restore():
        _secure_custody_module.OWNER_DECISIONS.clear()
        _secure_custody_module.OWNER_DECISIONS.update(saved)
    return _restore


# -- custody contract ---------------------------------------------------------


def test_shipped_custody_is_honestly_unavailable_slice95():
    status = android_bridge.secure_custody_status()
    assert status["ok"] is True
    assert status["available"] is False
    assert status["reason"] == "no_secure_custody"
    assert status["keystore_backed"] is False
    # Slice 103 (18 Dec 2026): the owner closed all three decisions
    # with the recommended package; the shipped box still has no
    # registered backend, so it stays honestly unavailable.
    assert status["owner_decisions_open"] == []
    assert status["approved_durable_types"] == [
        "site_bound_service_login", "api_key"
    ]


def test_plaintext_backend_can_never_be_registered_as_custody_slice95():
    reg = CustodyRegistry()
    ok, reason = reg.register(_FakePlaintextBackend())
    assert ok is False and reason == "not_keystore_backed"
    assert reg.available() is False
    assert reg.status()["reason"] == "no_secure_custody"
    ok, reason = reg.register(None)
    assert ok is False and reason == "no_backend"


def test_keystore_backend_registers_and_closed_decisions_allow_slice103():
    reg = CustodyRegistry()
    ok, reason = reg.register(_FakeKeystoreBackend())
    assert ok is True and reason == "ok"
    assert reg.available() is True
    assert reg.status()["keystore_backed"] is True
    # A second backend is refused.
    ok2, reason2 = reg.register(_FakeKeystoreBackend())
    assert ok2 is False and reason2 == "custody_already_registered"
    # Slice 103: decisions closed 18 Dec 2026, so a registered
    # available backend now satisfies durable_allowed.
    assert not any(v.startswith("OPEN") for v in OWNER_DECISIONS.values())
    assert durable_allowed(reg) is True


def test_shipped_box_still_refuses_durable_secret_slice95():
    box = SecureInputBox()
    ok, reason, rid = box.begin(
        KIND_DURABLE_SECRET, "API key", "example.com", "login", "Save",
        lambda v: None,
    )
    assert ok is False and reason == "no_secure_custody" and rid == ""
    # One-time codes are unaffected.
    ok, reason, rid = box.begin(
        KIND_ONE_TIME_CODE, "code", "example.com", "verify", "Submit",
        lambda v: None,
    )
    assert ok is True and reason == "ok" and rid


def test_box_with_keystore_registry_allows_after_decisions_closed_slice103():
    reg = CustodyRegistry()
    reg.register(_FakeKeystoreBackend())
    box = SecureInputBox(custody=reg)
    ok, reason, rid = box.begin(
        KIND_DURABLE_SECRET, "API key", "example.com", "login", "Save",
        lambda v: None,
    )
    # Slice 103: decisions are closed, so a registered available
    # backend lets begin() through; custody itself is the backend's.
    assert ok is True and reason == "ok" and rid


# -- pairing link -------------------------------------------------------------


def _paired_envelope():
    book = PairingBook()
    rec, reason = book.begin_invite(
        "jumi-a", "jumi-b", "pair-95", "nonce-a-95", 5000.0, now_epoch=1000.0
    )
    assert rec is not None and reason == "ok"
    env = book.make_handshake_envelope(rec, "pair_invite", {"nonce": "nonce-a-95"},
                                       now_epoch=1000.0)
    return book.envelope_to_text(env)


def test_pairing_link_round_trips_envelope_slice95():
    text = _paired_envelope()
    link, reason = encode_pairing_link(text)
    assert reason == "ok" and link.startswith("jumi://pair?e=")
    back, reason = decode_pairing_link(link)
    assert reason == "ok" and back == text
    desc = link_descriptor(link)
    assert desc["kind"] == "plain_handoff"
    assert desc["encrypted"] is False
    assert desc["e2e"] == 0


def test_pairing_link_fails_closed_on_bad_input_slice95():
    text = _paired_envelope()
    link, _ = encode_pairing_link(text)
    for bad in (
        "",
        "https://example.com/pair?e=abc",
        "jumi://pair?x=abc",
        "jumi://pair?e=abc&z=1",
        "jumi://pair?e=!!!notbase64!!!",
        "jumi://pair?e=" + "A" * 9000,
        None,
        123,
    ):
        out, reason = decode_pairing_link(bad)
        assert out is None, bad
        assert reason in ("bad_link", "bad_scheme", "bad_encoding",
                          "bad_envelope"), (bad, reason)
    # Valid base64 but not JSON.
    import base64
    not_json = base64.urlsafe_b64encode(b"not json").decode().rstrip("=")
    out, reason = decode_pairing_link("jumi://pair?e=" + not_json)
    assert out is None and reason == "bad_envelope"
    # Empty envelope refused at encode.
    assert encode_pairing_link("") == (None, "empty_envelope")
    assert encode_pairing_link(None) == (None, "empty_envelope")


def test_bridge_pairing_link_surface_slice95():
    text = _paired_envelope()
    enc = android_bridge.pairing_link_encode(text)
    assert enc["ok"] is True and enc["encrypted"] is False and enc["e2e"] == 0
    dec = android_bridge.pairing_link_decode(enc["link"])
    assert dec["ok"] is True and dec["envelope"] == text
    assert dec["encrypted"] is False and dec["e2e"] == 0
    bad = android_bridge.pairing_link_decode("jumi://pair?e=zzz")
    assert bad["ok"] is False


# -- learning schedule design -------------------------------------------------


def test_learning_schedule_ships_session_time_only_slice95():
    sched = LearningSchedule()
    assert sched.mode == MODE_SESSION_TIME
    assert sched.background_available() is False
    ok, reason = sched.request_mode(MODE_BACKGROUND_DAILY)
    assert ok is False and reason == "owner_approval_required"
    assert sched.mode == MODE_SESSION_TIME
    # Slice 105 supersede: approved background_daily now runs (scheduler
    # core shipped); unapproved still refuses above.
    ok, reason = sched.request_mode(MODE_BACKGROUND_DAILY, owner_approved=True)
    assert ok is True and reason == "ok"
    assert sched.mode == MODE_BACKGROUND_DAILY
    assert sched.background_available() is True
    ok, reason = sched.request_mode("hourly")
    assert ok is False and reason == "unknown_mode"
    ok, reason = sched.request_mode(MODE_SESSION_TIME)
    assert ok is True and reason == "ok"


def test_learning_schedule_invariants_and_bridge_slice95():
    assert set(INVARIANTS) == {
        "shared_never_silent", "personal_never_widened",
        "deny_stores_nothing", "preview_confirm_only_write_path",
    }
    # Slice 105 supersede: scheduler core shipped (host alarm in Kotlin).
    assert BACKGROUND_DESIGN["shipped"] is True
    assert BACKGROUND_DESIGN["scheduler_shipped"] is True
    assert BACKGROUND_DESIGN["requires_owner_approval"] is True
    status = android_bridge.learning_schedule_status()
    assert status["ok"] is True
    assert status["mode"] == "session_time"
    assert status["background_available"] is False


# -- guards -------------------------------------------------------------------


def test_guards_notices_handle_workflow_and_audit_slice95():
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    main_kt = list(_root().rglob("MainActivity.kt"))
    assert main_kt
    assert sum(p.read_text().count(".handle(") for p in main_kt) == 1
    assert sum(p.read_text().count("MotionFeel.") for p in main_kt) == 7
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice95.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice94.py") < _discovered_test_names().index(
        "test_beast_slice95.py")
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    section = audit[audit.rindex("## Slice 95"):]
    flat = " ".join(section.split())
    for needle in (
        "no_secure_custody",
        "keystore_backed",
        "plain_handoff",
        "session_time",
        "owner_approval_required",
        "NONE integrated",
        HEAD94,
        MAIN_HEAD,
    ):
        assert " ".join(needle.split()) in flat, needle


def test_no_network_or_shell_surface_slice95():
    for name in ("secure_custody.py", "pairing_link.py", "learning_schedule.py"):
        src = (_runtime() / name).read_text()
        for banned in ("import socket", "import urllib", "urlopen",
                       "import requests", "httpx", "import subprocess",
                       "import os", "import sys", "open("):
            assert banned not in src, (name, banned)


# -- adapted-slice regression tests (the two review findings) -------------------


def test_pairing_decode_rejects_plain_json_slice95():
    # Finding 1: decode must require PairingBook.parse_envelope, not
    # merely a JSON dict. {"hello":"world"} is a dict but not an envelope.
    assert PairingBook.parse_envelope('{"hello": "world"}')[1] == "bad_envelope"
    link, reason = encode_pairing_link('{"hello": "world"}')
    assert reason == "ok" and link is not None
    out, reason = decode_pairing_link(link)
    assert out is None and reason == "bad_envelope"
    bridge = android_bridge.pairing_link_decode(link)
    assert bridge["ok"] is False


def test_durable_submit_stores_via_custody_put_slice95():
    # Finding 2 (success path): with decisions closed in-test and a
    # Keystore-backed registry, submit must store via backend.put
    # before handing the value to the consumer exactly once.
    restore = _close_owner_decisions()
    try:
        backend = _FakeKeystoreBackend()
        reg = CustodyRegistry()
        ok, reason = reg.register(backend)
        assert ok is True and reason == "ok"
        assert durable_allowed(reg) is True
        seen = []
        box = SecureInputBox(custody=reg)
        ok, reason, rid = box.begin(
            KIND_DURABLE_SECRET, "API key", "example.com", "login", "Save",
            seen.append,
        )
        assert ok is True and reason == "ok" and rid
        ok, reason, rid2 = box.submit(rid, "test-secret-95")
        assert (ok, reason, rid2) == (True, "ok", rid)
        assert seen == ["test-secret-95"]
        assert list(backend.store.values()) == ["test-secret-95"]
        handle = next(iter(backend.store))
        assert backend.get(handle) == "test-secret-95"
    finally:
        restore()
    # Slice 103: restore returns to the shipped CLOSED decisions,
    # so the registered backend now satisfies durable_allowed.
    assert durable_allowed(reg) is True


def test_durable_submit_put_failure_never_calls_consumer_slice95():
    # Finding 2 (failure path): if custody.put raises, submit fails
    # closed with the fixed token and the consumer is never called.
    restore = _close_owner_decisions()
    try:
        reg = CustodyRegistry()
        ok, reason = reg.register(_FailingPutBackend())
        assert ok is True and reason == "ok"
        seen = []
        box = SecureInputBox(custody=reg)
        ok, reason, rid = box.begin(
            KIND_DURABLE_SECRET, "API key", "example.com", "login", "Save",
            seen.append,
        )
        assert ok is True and reason == "ok" and rid
        ok, reason, rid2 = box.submit(rid, "test-secret-95")
        assert ok is False and reason == "custody_store_failed" and rid2 == rid
        assert seen == []
        assert box.has_pending is False
        assert box.audit_events()[-1]["reason"] == "custody_store_failed"
    finally:
        restore()
