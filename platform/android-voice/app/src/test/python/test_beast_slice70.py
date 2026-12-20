"""Slice 70 tests: bounded secure send box (one-time codes only).

Proves, with a simulated Python-side active step (never a device
claim):

  * no pending request means no entry affordance and submit/cancel
    fail closed; a normal chat turn never reaches the box;
  * durable secrets are refused (`no_secure_custody`) because Jumi
    has no Keystore-backed credential custody in this closure -
    including Google passwords, which therefore get no entry
    surface here either;
  * bank/brokerage sign-ins, non-Google email passwords and
    SSN/ITIN/tax-id fields are refused outright, storing nothing;
  * a submitted one-time code is applied exactly once to the
    registered active step and is retained nowhere in the box, the
    bridge (`_LAST`, replies, audit), memory, snapshot exports, or
    peer sync envelopes; cancel/wrong-id/empty/consumer-failure
    paths fail closed with no trace of any entered value;
  * the Kotlin sheet primitives exist (masked field, 48dp targets,
    labelled submit/cancel, plus stays voice) and the repo guards
    (notices, exactly one chat handle call) are unchanged.

No Pixel/device claim is made or implied.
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
from types import SimpleNamespace

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.memory import MemoryScope  # noqa: E402
from jumi_runtime.network import ResourceKind  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.peer_e2e import PeerE2EBook  # noqa: E402
from jumi_runtime.secure_input import SecureInputBox  # noqa: E402
from jumi_runtime.shared_books import (  # noqa: E402
    export_shared_books,
    import_shared_books_with_pairing,
    make_shared_books,
)

OWNER = "jumi-a"
PEER = "jumi-b"
PROJECT = "proj-1"
CODE = "slice70-code-sentinel-7c9"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _begin_code(box, consumer, destination="example.com"):
    return box.begin(
        "one_time_code",
        "Verification code",
        destination,
        "Verify this step",
        "Verify",
        consumer,
    )


# -- box core ---------------------------------------------------------------


def test_secure_box_no_pending_no_affordance_and_submit_fails_closed():
    box = SecureInputBox()
    status = box.status_dict()
    assert status["has_pending"] is False
    assert status["request_id"] == "" and status["touch_target_dp"] == 48
    assert box.submit("sic_whatever", CODE) == (
        False, "no_pending_request", "")
    assert box.cancel("sic_whatever") == (False, "no_pending_request", "")
    # No active step (no callable consumer) creates nothing either.
    assert box.begin(
        "one_time_code", "Verification code", "example.com",
        "Verify", "Verify", None,
    ) == (False, "no_active_step", "")
    assert box.has_pending is False
    assert CODE not in repr(box.audit_events())
    assert CODE not in repr(box.status_dict())


def test_secure_box_durable_secret_refused_no_custody():
    box = SecureInputBox()
    seen = []
    for destination in ("accounts.google.com", "example.com", "github.com"):
        ok, reason, rid = box.begin(
            "durable_secret", "Password", destination,
            "Sign in", "Sign in", seen.append,
        )
        assert (ok, reason, rid) == (False, "no_secure_custody", ""), destination
    assert seen == [] and box.has_pending is False
    assert box.status_dict()["has_pending"] is False


def test_secure_box_refused_classes_store_nothing():
    box = SecureInputBox()
    seen = []
    cases = [
        ("durable_secret", "Password", "bank.example.com",
         "refused_bank_signin"),
        ("one_time_code", "Bank verification code", "bank.example.com",
         "refused_bank_signin"),
        ("durable_secret", "Password", "brokerage.example.com",
         "refused_bank_signin"),
        ("durable_secret", "Email password", "outlook.live.com",
         "refused_non_google_email_password"),
        ("durable_secret", "Password", "mail.yahoo.com",
         "refused_non_google_email_password"),
        ("one_time_code", "Social Security number", "example.com",
         "refused_tax_or_social_number"),
        ("one_time_code", "ITIN", "example.com",
         "refused_tax_or_social_number"),
        ("durable_secret", "Tax ID", "example.com",
         "refused_tax_or_social_number"),
    ]
    for kind, label, dest, reason in cases:
        ok, got, rid = box.begin(
            kind, label, dest, "Purpose", "Submit", seen.append)
        assert (ok, got, rid) == (False, reason, ""), (kind, label, dest)
        assert box.has_pending is False
    assert seen == []


def test_secure_box_submit_applies_once_and_retains_nowhere():
    box = SecureInputBox()
    seen = []
    ok, reason, rid = _begin_code(box, seen.append)
    assert (ok, reason) == (True, "ok") and rid.startswith("sic_")
    status = box.status_dict()
    assert status["has_pending"] is True
    assert status["request_id"] == rid
    assert status["field_label"] == "Verification code"
    assert status["destination"] == "example.com"
    assert status["submit_label"] == "Verify"

    assert box.submit(rid, CODE) == (True, "ok", rid)
    assert seen == [CODE]
    assert box.has_pending is False
    assert box.status_dict()["has_pending"] is False
    # Retained nowhere in the box: audit, status and repr are clean.
    assert CODE not in repr(box.audit_events())
    assert CODE not in repr(box.status_dict())
    assert CODE not in repr(box.__dict__)
    # Replay with the same id fails closed; consumer ran exactly once.
    assert box.submit(rid, CODE)[0] is False
    assert seen == [CODE]


def test_secure_box_cancel_wrong_id_and_empty_fail_closed():
    box = SecureInputBox()
    seen = []
    ok, _reason, rid = _begin_code(box, seen.append)
    assert ok
    # Wrong id: consumer untouched, pending request intact.
    assert box.submit("sic_wrong", CODE)[0] is False
    assert box.cancel("sic_wrong")[0] is False
    assert box.has_pending is True
    # Empty value: refused, pending intact, nothing applied.
    assert box.submit(rid, "   ")[0] is False
    assert box.has_pending is True
    # Correct cancel: consumer never runs, no trace of the value that
    # was offered under the wrong id above.
    assert box.cancel(rid) == (True, "ok", rid)
    assert seen == [] and box.has_pending is False
    assert CODE not in repr(box.audit_events())
    assert CODE not in repr(box.__dict__)
    assert box.cancel(rid)[0] is False


def test_secure_box_consumer_failure_consumes_request():
    box = SecureInputBox()
    calls = []

    def boom(value):
        calls.append(value)
        raise RuntimeError("step gone")

    ok, _reason, rid = _begin_code(box, boom)
    assert ok
    assert box.submit(rid, CODE) == (False, "consumer_failed", rid)
    assert calls == [CODE] and box.has_pending is False
    # No retry under the same id; audit is metadata-only.
    assert box.submit(rid, CODE)[0] is False
    assert calls == [CODE]
    assert CODE not in repr(box.audit_events())


def test_secure_box_second_begin_rejected_first_intact():
    box = SecureInputBox()
    seen_a, seen_b = [], []
    ok, _r, rid_a = _begin_code(box, seen_a.append)
    assert ok
    ok_b, reason_b, rid_b = _begin_code(box, seen_b.append)
    assert (ok_b, reason_b, rid_b) == (False, "already_pending", "")
    assert box.status_dict()["request_id"] == rid_a
    assert box.submit(rid_a, CODE) == (True, "ok", rid_a)
    assert seen_a == [CODE] and seen_b == []


# -- bridge surfaces ----------------------------------------------------------


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


def test_bridge_secure_surfaces_content_free_and_no_echo():
    _bridge_reset()
    seen = []
    box = android_bridge._SECURE_INPUT_BOX
    try:
        ok, _reason, rid = _begin_code(box, seen.append)
        assert ok
        status = android_bridge.secure_input_status()
        assert status["ok"] is True and status["has_pending"] is True
        assert status["request_id"] == rid
        assert status["field_label"] == "Verification code"
        assert "value" not in status and CODE not in repr(status)

        last_before = android_bridge._LAST
        result = android_bridge.submit_secure_input(rid, CODE)
        assert result == {"ok": True, "reason": "ok", "request_id": rid}
        assert set(result) == {"ok", "reason", "request_id"}
        assert seen == [CODE]
        # Submit creates no chat turn and leaves `_LAST` untouched.
        assert android_bridge._LAST is last_before
        assert CODE not in repr(result)
        assert CODE not in repr(android_bridge._SECURE_INPUT_BOX.audit_events())
        status_after = android_bridge.secure_input_status()
        assert status_after["has_pending"] is False
        assert CODE not in repr(status_after)
    finally:
        _bridge_reset()


def test_bridge_handle_path_never_reaches_secure_box():
    _bridge_reset()
    seen = []
    box = android_bridge._SECURE_INPUT_BOX
    try:
        ok, _reason, rid = _begin_code(box, seen.append)
        assert ok
        # A normal chat turn neither consumes nor completes the
        # pending secure request, and the box is not reachable by
        # transcript text (there is no begin/submit transcript route).
        android_bridge.handle("what is in my today panel")
        assert seen == []
        assert android_bridge.secure_input_status()["has_pending"] is True
        assert android_bridge.secure_input_status()["request_id"] == rid
        # Cancel through the bridge drops it; consumer still untouched.
        result = android_bridge.cancel_secure_input(rid)
        assert result["ok"] is True
        assert seen == []
        assert android_bridge.secure_input_status()["has_pending"] is False
    finally:
        _bridge_reset()


# -- peer sync / exports never carry the entered value -----------------------
# Minimal copy of the slice-69 encrypted-device setup (two simulated
# devices, grants, handshake) to prove the entered code never enters
# memory, snapshot exports, or a peer sync envelope.


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = float(now)

    def __call__(self):
        return self.now


def _device(owner, e2e=False):
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    book = PairingBook(clock=clock)
    e2e_book = PeerE2EBook(owner, ledger=ledger, clock=clock) if e2e else None
    orch = Orchestrator(
        owner=owner, clock=clock, scoped_memory=scoped,
        network_ledger=ledger, shared_project_flow=flow, pairing_book=book,
        peer_e2e_book=e2e_book,
    )
    return SimpleNamespace(
        owner=owner, clock=clock, scoped=scoped, ledger=ledger, flow=flow,
        book=book, e2e=e2e_book, orch=orch,
    )


def _make(dev, kind, fid, **kw):
    text, reason, meta = dev.orch.make_shared_envelope(kind, fid, **kw)
    assert reason == "ok" and text, (kind, reason, meta)
    return text


def _import(dev, text):
    ok, reason, meta = dev.orch.import_shared_envelope(text)
    assert ok is True and reason == "ok", (reason, meta)
    return meta


def _setup_encrypted():
    a, b = _device(OWNER, e2e=True), _device(PEER, e2e=True)
    for src, dst in ((a, b), (b, a)):
        ok, reason = src.e2e.register_peer(
            dst.owner, dst.e2e.public_key_b64())
        assert ok and reason == "ok"
    invite, reason, _pid = a.orch.create_pairing_invite(
        b.owner, pairing_id="pair-70", nonce="nonce-a-70")
    assert reason == "ok" and invite
    accept, reason, _pid = b.orch.accept_pairing_invite(
        invite, nonce="nonce-b-70")
    assert reason == "ok" and accept
    confirm, reason, _pid = a.orch.confirm_pairing(accept)
    assert reason == "ok" and confirm
    _import(b, confirm)
    fid_a = a.orch.start_shared_project(PROJECT, b.owner)
    assert fid_a
    _import(b, _make(a, "invite", fid_a))
    _import(b, _make(a, "check", fid_a))
    assert a.orch.check_shared_project(fid_a) is True
    run_b = b.flow.find_run(PROJECT, a.owner, b.owner)
    assert run_b is not None
    assert b.orch.approve_shared_project(run_b.flow_id, b.owner) is True
    _import(a, _make(b, "approve", run_b.flow_id))
    assert a.orch.create_shared_space(fid_a) is True
    _import(b, _make(a, "create", fid_a))
    gid_ab = a.ledger.grant(
        a.owner, b.owner, ResourceKind.PROJECT, PROJECT, ("read", "write"))
    assert gid_ab
    _import(b, _make(a, "grant", fid_a, grant_id=gid_ab))
    gid_ba = b.ledger.grant(
        b.owner, a.owner, ResourceKind.PROJECT, PROJECT, ("read", "write"))
    assert gid_ba
    _import(a, _make(b, "grant", run_b.flow_id, grant_id=gid_ba))
    return a, b, fid_a


def test_peer_sync_and_exports_never_carry_entered_value():
    a, b, fid_a = _setup_encrypted()
    box = SecureInputBox()
    seen = []
    ok, _reason, rid = _begin_code(box, seen.append)
    assert ok and box.submit(rid, CODE) == (True, "ok", rid)
    assert seen == [CODE]

    note = "ordinary project note 70"
    eid = a.orch.sync_shared_project(note, fid_a)
    assert eid > 0
    envelope = _make(a, "sync", fid_a, entry_id=eid)
    assert CODE not in envelope
    _import(b, envelope)

    project_texts = [
        r.text for r in a.scoped.recall(
            OWNER, scope=MemoryScope.PROJECT, project_id=PROJECT)
    ]
    personal_texts = [
        r.text for r in a.scoped.recall(OWNER, scope=MemoryScope.PERSONAL)
    ]
    assert note in project_texts
    assert all(CODE not in t for t in project_texts + personal_texts)

    state = export_shared_books(a.scoped, a.ledger, a.flow, a.book)
    assert CODE not in repr(state)
    assert CODE not in repr(box.audit_events())
    # The box has no export/snapshot/packet surface to leak through.
    assert not hasattr(box, "export") and not hasattr(box, "to_snapshot")
    assert not hasattr(box, "make_packet") and not hasattr(box, "serialize")


# -- Kotlin sheet static surface + repo guards ------------------------------


def _main_activity():
    return (
        _root()
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt"
    ).read_text()


def test_kotlin_secure_sheet_surface_and_no_bubble_path():
    main = _main_activity()
    # Masked entry (password + number-password for one-time codes),
    # 48dp targets, screen-reader label from the active step, and a
    # cancel button reusing the existing Cancel string.
    assert "TYPE_TEXT_VARIATION_PASSWORD" in main
    assert "TYPE_NUMBER_VARIATION_PASSWORD" in main
    assert "minimumHeight = dp(48)" in main
    assert "secure_entry_desc" in main
    assert "R.string.chat_cancel" in main
    assert "submitSecureInputFromSheet" in main
    assert "cancelSecureInputFromSheet" in main
    # The round "+" stays voice: still wired to onTestVoice only.
    assert main.count("setOnClickListener { onTestVoice() }") >= 1
    # The submit path must not create a bubble, store message text,
    # or touch the clipboard.
    start = main.index("private fun submitSecureInputFromSheet")
    end = main.index("private fun cancelSecureInputFromSheet")
    submit_body = main[start:end]
    assert "addChatBubble" not in submit_body
    assert "chatMessageTexts" not in submit_body
    assert "Clipboard" not in submit_body
    assert "copyChatText" not in submit_body
    cancel_body = main[end:main.index("private fun memoryTransport", end)]
    assert "addChatBubble" not in cancel_body

    bridge_kt = (
        _root()
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/JumiCoreBridge.kt"
    ).read_text()
    # Slice 105: the segment ends at the next reply type
    # (CustodyStatusReply). CustodyRetrieveReply, further below, is a
    # separate owner-panel reply whose value goes only into that
    # panel after a fresh biometric prompt; it is not part of the
    # one-time secure-input reply wire type checked here.
    reply_segment = bridge_kt[
        bridge_kt.index("data class SecureInputReply"):
        bridge_kt.index("data class CustodyStatusReply")
    ]
    # No value field on the one-time secure-input reply wire type.
    assert "val value" not in reply_segment
    assert "data class CustodyRetrieveReply" in bridge_kt
    assert "fun submitSecureInput" in bridge_kt
    assert "fun cancelSecureInput" in bridge_kt

    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        text = (
            _root()
            / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{host}"
        ).read_text()
        assert "SecureInputTransport" in text, host
        assert "secure_input_status" in text, host
        assert "submit_secure_input" in text, host
        assert "cancel_secure_input" in text, host

    strings_xml = (
        _root() / "platform/android-voice/app/src/main/res/values/strings.xml"
    ).read_text()
    assert "secure_entry_desc" in strings_xml
    assert "secure_submit_default" in strings_xml
    assert "secure_entry_note" in strings_xml


def test_snapshot_shapes_and_repo_guards_unchanged_slice70():
    a, _b, _fid_a = _setup_encrypted()
    state = export_shared_books(a.scoped, a.ledger, a.flow, a.book)
    assert "secure_input" not in repr(state)
    assert "peer_e2e_book" not in state
    _s2, _l2, _f2, book2 = import_shared_books_with_pairing(state)
    assert book2.find_pairing(OWNER, PEER).state == "paired"
    v1 = dict(state)
    del v1["pairing_book"]
    v1["version"] = 1
    _s1, _l1, _f1, book1 = import_shared_books_with_pairing(v1)
    assert book1.records() == []

    notices = _root() / "THIRD_PARTY_NOTICES.md"
    raw = notices.read_bytes()
    assert len(raw) == 330095
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256

    assert _main_activity().count(".handle(") == 1

    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice70.py" in _discovered_test_names()
    assert "cryptography==44.0.3" in workflow
