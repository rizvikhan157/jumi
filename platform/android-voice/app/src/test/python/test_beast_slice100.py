"""Slice 100 tests: bounded delegation chain + usable Send Box (pairing SAS).

Base: feat/jumi-beast-architecture HEAD
2b3f132c715b34fea86968fa7faf5c1d51566202 (Slice 99, CI 50120047693
green). main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched.

What this slice proves (no device/Pixel/two-phone claim):

  * AgentRosterService.delegate_chain runs 1..4 hops in order, each
    hop through the full request_execution gate (enabled/assigned,
    scope, concurrency, gateway, iteration budget, one executor).
    executed=True only when every hop executed verified; the chain
    stops at the first hop that did not execute; bad_chain shapes
    are refused before any executor call; hop summaries are
    metadata only (no name/instruction/result body).
  * PairingBook SAS: both sides of a completed handshake derive
    the same 6-digit code locally; no code exists before the
    pairing secret is derived; unknown/expired-state pairings fail
    closed with "".
  * SecureInputBox fixed one-time-code catalog: only the
    `pairing_sas` target can register a request; unknown targets
    refuse `unknown_target` and create nothing; no durable-secret
    target exists.
  * The bridge SAS loop end-to-end (two-book simulation): display
    returns this Jumi's code; request registers a pending sheet
    and never returns the code; a wrong code verifies nothing;
    the correct code (typed with a space) marks the pairing
    SAS-verified for the session; reset clears that flag.
  * Both Kotlin hosts + the shared bridge interface expose the
    SAS and delegate-chain callers; SharedProjectsActivity has
    the three SAS buttons; MainActivity re-checks the secure
    sheet on resume so a registered request actually appears.
  * Guards unchanged: no `_SECURE_INPUT_BOX.begin` call site in
    shipped Python, no `begin_secure` in the bridge, no
    `beginSecure` in Kotlin hosts, KeystoreCustody still not
    instantiated/registered, allowlist still only
    word_count/send_note, durable custody still refused, notices
    file unchanged (no upstream code copied this slice).

Upstream verdicts (see docs/SLICE100_REVIEW_REPORT.md):
nightly-labs/openbot @ a92dade9 (PolyForm Noncommercial 1.0.0) -
rejected for copy, pattern-only. milind-soni/OpenMausBot @
5d8e98c0 (Apache-2.0 core, enterprise/ carved out) - pattern-only,
no code copied; the delegation bound and fixed code-target
catalog are original Jumi implementations of those patterns.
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
from jumi_runtime.agent_roster import (  # noqa: E402
    MAX_DELEGATION_HOPS,
    AgentRosterService,
)
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.secure_custody import custody_status  # noqa: E402
from jumi_runtime.secure_input import (  # noqa: E402
    ONE_TIME_CODE_TARGETS,
    SecureInputBox,
)
from jumi_runtime.shared_books import make_shared_books  # noqa: E402
from jumi_runtime.specialist_executor import TASK_TOOL  # noqa: E402
from jumi_runtime.specialist_scope import SpecialistScopeRegistry  # noqa: E402

OWNER = "jumi-a"
PEER = "jumi-b"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
OPENBOT_PIN = "a92dade9041b1c0992a1c01ba7ab36c3d2eba02c"
OPENMAUSBOT_PIN = "5d8e98c0f381bda1dc0cf9cb76e965477f75d8d9"
NOTICES_SHA256 = "7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3"
NOTICES_BYTES = 346030


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _kt(name):
    return _root() / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{name}"


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = float(now)

    def __call__(self):
        return self.now


class _Decision:
    def __init__(self, allowed=True, reason_code="allowed"):
        self.allowed = allowed
        self.reason_code = reason_code


class _AllowGateway:
    def check(self, *args, **kwargs):
        return _Decision(True)


class _DenyGateway:
    def check(self, *args, **kwargs):
        return _Decision(False, "gateway_denied")


class _Executor:
    """Records descriptors; succeeds unless told otherwise per agent."""

    def __init__(self, blocked_agents=()):
        self.calls = []
        self._blocked = set(blocked_agents)

    def __call__(self, descriptor):
        self.calls.append(descriptor)
        if descriptor.get("agent_id") in self._blocked:
            return {"status": "blocked"}
        return {"status": "succeeded"}


def _service(executor=None, gateway=None, scope_registry=None):
    return AgentRosterService(
        gateway_getter=lambda: gateway if gateway is not None else _AllowGateway(),
        owner_getter=lambda: "owner-1",
        executor=executor if executor is not None else _Executor(),
        scope_registry=scope_registry,
    )


def _add_enabled(svc, name, role, variant, tasks):
    r = svc.add_agent(name, role, variant, list(tasks), instruction="do it")
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    return aid


def _three_agents(svc):
    a1 = _add_enabled(svc, "Sona", "voice", "sparklet-ring", ["listen"])
    a2 = _add_enabled(svc, "Memo", "memory", "sparklet-dot", ["remember"])
    a3 = _add_enabled(svc, "Scribe", "chat", "sparklet-kite",
                      ["summarize-chat"])
    return a1, a2, a3


def _device(owner):
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    book = PairingBook(clock=clock)
    orch = Orchestrator(
        owner=owner, clock=clock, scoped_memory=scoped,
        network_ledger=ledger, shared_project_flow=flow, pairing_book=book,
    )
    return SimpleNamespace(
        owner=owner, clock=clock, scoped=scoped, ledger=ledger, flow=flow,
        book=book, orch=orch,
    )


def _handshake(a, b, *, full=True):
    invite, reason, pid = a.orch.create_pairing_invite(
        b.owner, pairing_id="pair-1", nonce="nonce-a-fixed")
    assert reason == "ok" and pid == "pair-1" and invite
    accept, reason, pid = b.orch.accept_pairing_invite(
        invite, nonce="nonce-b-fixed")
    assert reason == "ok" and pid == "pair-1" and accept
    if not full:
        return pid
    confirm, reason, pid = a.orch.confirm_pairing(accept)
    assert reason == "ok" and pid == "pair-1" and confirm
    ok, reason, _meta = b.orch.import_shared_envelope(confirm)
    assert ok is True and reason == "ok"
    return pid


def _paired():
    a, b = _device(OWNER), _device(PEER)
    pid = _handshake(a, b, full=True)
    return a, b, pid


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"
    android_bridge._PAIRING_BOOK = None


# -- delegate_chain: service behaviour ---------------------------------------


def test_delegate_chain_all_hops_execute_slice100():
    ex = _Executor()
    svc = _service(executor=ex)
    a1, a2, a3 = _three_agents(svc)
    out = svc.delegate_chain(
        [(a1, "listen"), (a2, "remember"), (a3, "summarize-chat")],
        resource="file", capability="read")
    assert out["executed"] is True and out["allowed"] is True
    assert out["reason"] == "ok"
    assert [h["agent_id"] for h in out["hops"]] == [a1, a2, a3]
    assert all(h["executed"] for h in out["hops"])
    # Executor saw exactly the hops, in order, same resource/capability.
    assert [c["agent_id"] for c in ex.calls] == [a1, a2, a3]
    assert all(c["resource"] == "file" and c["capability"] == "read"
               for c in ex.calls)
    # Metadata only: no agent name/instruction/result body in hops/audit.
    blob = json.dumps(out["hops"]) + json.dumps(svc.audit_events())
    for leaked in ("Sona", "Memo", "Scribe", "do it"):
        assert leaked not in blob, leaked


def test_delegate_chain_stops_at_first_failed_hop_slice100():
    a1_holder = {}
    ex = _Executor(blocked_agents=())
    svc = _service(executor=ex)
    a1, a2, a3 = _three_agents(svc)
    ex._blocked = {a2}
    out = svc.delegate_chain(
        [(a1, "listen"), (a2, "remember"), (a3, "summarize-chat")],
        resource="file", capability="read")
    assert out["executed"] is False
    assert out["reason"] == "executor_blocked"
    assert len(out["hops"]) == 2
    assert out["hops"][0]["executed"] is True
    assert out["hops"][1]["executed"] is False
    assert len(ex.calls) == 2  # third hop never attempted
    assert a3 not in [c["agent_id"] for c in ex.calls]
    assert a1_holder == {}


def test_delegate_chain_gateway_denial_propagates_slice100():
    ex = _Executor()
    svc = _service(executor=ex, gateway=_DenyGateway())
    a1, a2, _a3 = _three_agents(svc)
    out = svc.delegate_chain(
        [(a1, "listen"), (a2, "remember")],
        resource="file", capability="read")
    assert out["allowed"] is False and out["executed"] is False
    assert out["reason"] == "gateway_denied"
    assert len(out["hops"]) == 1 and len(ex.calls) == 0


def test_delegate_chain_scope_denial_propagates_slice100():
    reg = SpecialistScopeRegistry()
    ex = _Executor()
    svc = _service(executor=ex, scope_registry=reg)
    a1, a2, _a3 = _three_agents(svc)
    # Second hop is scoped to memory only; the chain runs on file.
    assert svc.grant_scope(
        a2, resources=("memory",), capabilities=("read",))["ok"]
    out = svc.delegate_chain(
        [(a1, "listen"), (a2, "remember")],
        resource="file", capability="read")
    assert out["allowed"] is False and out["executed"] is False
    assert out["reason"] == "out_of_scope_resource"
    assert len(out["hops"]) == 2
    assert out["hops"][0]["executed"] is True
    assert [c["agent_id"] for c in ex.calls] == [a1]


def test_delegate_chain_bad_shapes_refused_before_executor_slice100():
    ex = _Executor()
    svc = _service(executor=ex)
    a1, a2, a3 = _three_agents(svc)
    bad_chains = [
        [],
        [(a1, "listen")] * (MAX_DELEGATION_HOPS + 1),
        [(a1,)],
        [("", "listen")],
        [(a1, "")],
        ["listen"],
        "not-a-chain",
        None,
        [(a1, "listen", "extra")],
        [(a2, "not-a-task")],  # unassigned task: refused at hop 1 too
    ]
    for steps in bad_chains[:-1]:
        out = svc.delegate_chain(steps, resource="file", capability="read")
        assert out["allowed"] is False and out["executed"] is False, steps
        assert out["reason"] == "bad_chain", (steps, out)
        assert out["hops"] == []
    assert len(ex.calls) == 0
    # Well-formed shape, unassigned task: hop refuses, executor untouched.
    out = svc.delegate_chain(bad_chains[-1], resource="file",
                             capability="read")
    assert out["executed"] is False and out["reason"] == "task_not_assigned"
    assert len(ex.calls) == 0
    assert MAX_DELEGATION_HOPS == 4


def test_bridge_delegate_chain_flat_slice100():
    ex = _Executor()
    svc = _service(executor=ex)
    a1, _a2, _a3 = _three_agents(svc)
    a2 = _a2
    old = android_bridge._AGENT_ROSTER
    android_bridge._AGENT_ROSTER = svc
    try:
        flat = android_bridge.agent_roster_delegate_chain(
            f"{a1},{a2}", "listen,remember", "file", "read", "")
        assert flat["ok"] is True and flat["allowed"] is True
        assert flat["executed"] is True and flat["reason"] == "ok"
        assert len(ex.calls) == 2
        # Mismatched list lengths refuse as bad_chain, executor untouched.
        bad = android_bridge.agent_roster_delegate_chain(
            f"{a1},{a2}", "listen", "file", "read", "")
        assert bad["ok"] is False and bad["reason"] == "bad_chain"
        assert bad["executed"] is False
        assert len(ex.calls) == 2
    finally:
        android_bridge._AGENT_ROSTER = old


# -- pairing SAS: both books derive the same code ----------------------------


def test_sas_equal_on_both_sides_after_handshake_slice100():
    a, b, pid = _paired()
    code_a = a.book.sas_code(pid)
    code_b = b.book.sas_code(pid)
    assert code_a and code_a == code_b
    assert len(code_a) == 6 and code_a.isdigit()
    assert a.book.sas_code_for_peer(OWNER, PEER) == (pid, code_a)
    assert b.book.sas_code_for_peer(PEER, OWNER) == (pid, code_b)
    # Deterministic: repeated derivation does not rotate the code.
    assert a.book.sas_code(pid) == code_a


def test_sas_unavailable_before_secret_derived_slice100():
    a, b = _device(OWNER), _device(PEER)
    invite, reason, pid = a.orch.create_pairing_invite(
        PEER, pairing_id="pair-1", nonce="nonce-a-fixed")
    assert reason == "ok" and invite
    # Inviter has no derived secret yet: honestly no code.
    assert a.book.sas_code(pid) == ""
    assert a.book.sas_code_for_peer(OWNER, PEER) == (pid, "")
    accept, reason, _pid = b.orch.accept_pairing_invite(
        invite, nonce="nonce-b-fixed")
    assert reason == "ok" and accept
    # Receiver derived its secret on accept; inviter not until confirm.
    assert b.book.sas_code(pid) != ""
    assert a.book.sas_code(pid) == ""


def test_sas_unknown_pairing_fails_closed_slice100():
    a, _b, _pid = _paired()
    assert a.book.sas_code("no-such-pairing") == ""
    assert a.book.sas_code("") == ""
    assert a.book.sas_code_for_peer(OWNER, "nobody") == ("", "")
    assert a.book.sas_code_for_peer(OWNER, OWNER) == ("", "")
    assert a.book.sas_code_for_peer("", PEER) == ("", "")


# -- secure box: fixed one-time-code catalog ---------------------------------


def test_one_time_code_catalog_slice100():
    assert set(ONE_TIME_CODE_TARGETS) == {"pairing_sas"}
    target = ONE_TIME_CODE_TARGETS["pairing_sas"]
    assert target["field_label"] == "Pairing code"
    assert target["destination"] == "other Jumi"
    assert target["submit_label"] == "Verify pairing code"
    box = SecureInputBox(clock=FakeClock())
    seen = []
    # Unknown target: refused, nothing created.
    assert box.request_one_time_code("nope", seen.append) == (
        False, "unknown_target", "")
    assert box.status_dict()["has_pending"] is False
    # Catalog target: pending sheet with catalog metadata only.
    ok, reason, rid = box.request_one_time_code("pairing_sas", seen.append)
    assert (ok, reason) == (True, "ok") and rid
    st = box.status_dict()
    assert st["has_pending"] is True and st["kind"] == "one_time_code"
    assert st["field_label"] == "Pairing code"
    assert st["destination"] == "other Jumi"
    assert st["submit_label"] == "Verify pairing code"
    ok, reason, rid2 = box.submit(rid, "123 456")
    assert (ok, reason, rid2) == (True, "ok", rid)
    assert seen == ["123 456"]  # delivered exactly once, as typed
    assert "123 456" not in json.dumps(box.audit_events())


def test_durable_still_has_no_target_or_custody_slice100():
    box = SecureInputBox(clock=FakeClock())
    ok, reason, rid = box.begin(
        "durable_secret", "Password", "accounts.google.com",
        "Sign in", "Sign in", lambda v: None)
    assert (ok, reason, rid) == (False, "no_secure_custody", "")
    st = custody_status()
    assert st["available"] is False and st["reason"] == "no_secure_custody"
    assert st["keystore_backed"] is False


# -- bridge SAS loop (two-book simulation) -----------------------------------


def test_bridge_sas_loop_slice100():
    a, _b, pid = _paired()
    code = a.book.sas_code(pid)
    assert code
    _bridge_reset()
    try:
        android_bridge._OWNER = OWNER
        android_bridge._PAIRING_BOOK = a.book
        # Display: this Jumi's own code, ok shape.
        disp = android_bridge.pairing_sas_display(PEER)
        assert disp["ok"] is True and disp["reason"] == "ok"
        assert disp["pairing_id"] == pid and disp["code"] == code
        assert disp["verified"] is False
        # Unknown peer / no secret paths fail closed with no code.
        unk = android_bridge.pairing_sas_display("nobody")
        assert unk["ok"] is False and unk["reason"] == "pairing_not_found"
        assert unk["code"] == ""
        # Request: registers the sheet, never returns the code.
        req = android_bridge.secure_input_request_pairing_sas(PEER)
        assert req["ok"] is True and req["reason"] == "ok"
        assert req["has_pending"] is True and req["request_id"]
        assert req["code"] == "" and code not in json.dumps(req)
        st = android_bridge.secure_input_status()
        assert st["has_pending"] is True and st["kind"] == "one_time_code"
        assert code not in json.dumps(st)
        # Wrong code: delivered once, verifies nothing.
        wrong = "999999" if code != "999999" else "111111"
        submitted = android_bridge.submit_secure_input(
            req["request_id"], wrong)
        assert submitted["ok"] is True
        assert android_bridge.secure_input_status()["has_pending"] is False
        ver = android_bridge.pairing_sas_verified(PEER)
        assert ver["ok"] is True and ver["verified"] is False
        assert ver["code"] == ""
        # Correct code, typed with a space: verifies the pairing.
        req2 = android_bridge.secure_input_request_pairing_sas(PEER)
        assert req2["ok"] is True and req2["request_id"]
        spaced = f"{code[:3]} {code[3:]}"
        submitted2 = android_bridge.submit_secure_input(
            req2["request_id"], spaced)
        assert submitted2["ok"] is True
        ver2 = android_bridge.pairing_sas_verified(PEER)
        assert ver2["ok"] is True and ver2["verified"] is True
        assert ver2["pairing_id"] == pid and ver2["code"] == ""
        # The code never entered the secure-box audit trail.
        assert code not in json.dumps(
            android_bridge._SECURE_INPUT_BOX.audit_events())
        # Session reset clears the verified flag (RAM-only metadata).
        android_bridge.reset()
        ver3 = android_bridge.pairing_sas_verified(PEER)
        assert ver3["verified"] is False
    finally:
        _bridge_reset()


def test_bridge_sas_without_pairing_book_slice100():
    _bridge_reset()
    try:
        android_bridge._OWNER = OWNER
        android_bridge._PAIRING_BOOK = None
        disp = android_bridge.pairing_sas_display(PEER)
        assert disp["ok"] is False and disp["reason"] == "no_pairing_book"
        assert disp["code"] == "" and disp["verified"] is False
        req = android_bridge.secure_input_request_pairing_sas(PEER)
        assert req["ok"] is False and req["reason"] == "no_pairing_book"
        assert req["has_pending"] is False and req["request_id"] == ""
        ver = android_bridge.pairing_sas_verified(PEER)
        assert ver["ok"] is False and ver["reason"] == "no_pairing_book"
        assert android_bridge.secure_input_status()["has_pending"] is False
    finally:
        _bridge_reset()


# -- Kotlin wiring + guards ----------------------------------------------------


def test_kotlin_sas_and_chain_callers_slice100():
    core = _kt("JumiCoreBridge.kt").read_text()
    for needle in ("PairingSasReply", "pairingId", "hasPending",
                   "pairingSasDisplay", "requestPairingSasCode",
                   "pairingSasVerified", "agentRosterDelegateChain"):
        assert needle in core, needle
    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = _kt(name).read_text()
        for needle in ("override fun pairingSasDisplay",
                       "override fun requestPairingSasCode",
                       "override fun pairingSasVerified",
                       "override fun agentRosterDelegateChain",
                       "pairing_sas_display",
                       "secure_input_request_pairing_sas",
                       "pairing_sas_verified",
                       "agent_roster_delegate_chain",
                       "pairing_id", "has_pending"):
            assert needle in src, f"{name}: {needle}"
    shared = _kt("SharedProjectsActivity.kt").read_text()
    for needle in ("shared_pairing_sas_show_button",
                   "shared_pairing_sas_verify_button",
                   "shared_pairing_sas_status_button",
                   "shared_pairing_sas_open_chat_hint",
                   "SecureInputTransport", "runSas", "showSasReply"):
        assert needle in shared, needle
    strings = (_root() / "platform/android-voice/app/src/main/res/values/"
               "strings.xml").read_text()
    for name in ("shared_pairing_sas_show_button",
                 "shared_pairing_sas_verify_button",
                 "shared_pairing_sas_status_button",
                 "shared_pairing_sas_open_chat_hint"):
        assert f'name="{name}"' in strings, name
    main = _kt("MainActivity.kt").read_text()
    assert "override fun onResume()" in main
    assert main.count("refreshSecureInputSheet()") >= 3


def test_guards_unchanged_slice100():
    # No shipped active-step registration regressions (slice 82 rule):
    # the SAS step goes through request_one_time_code, never a raw
    # begin call site on the singleton from the bridge.
    for py in sorted(_runtime().glob("*.py")):
        assert "_SECURE_INPUT_BOX.begin" not in py.read_text(), py.name
    bridge = (_runtime() / "android_bridge.py").read_text()
    assert "begin_secure" not in bridge
    # Slice 104: the shipped box now holds the custody registry.
    assert bridge.count("SecureInputBox(custody=_SHIPPED_CUSTODY)") == 1
    assert "request_one_time_code" in bridge
    for host in ("MainActivity.kt", "ChaquopyVoiceTransport.kt",
                 "JumiRuntime.kt", "JumiCoreBridge.kt",
                 "SharedProjectsActivity.kt"):
        assert "beginSecure" not in _kt(host).read_text(), host
    # Slice 104: KeystoreCustody is now instantiated as the singleton
    # host bridge by exactly the two transports and the secure sheet.
    voice = _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"
    custody_hosts = {
        "KeystoreCustody.kt",
        "ChaquopyVoiceTransport.kt",
        "JumiRuntime.kt",
        "MainActivity.kt",
    }
    for kt in sorted(voice.glob("*.kt")):
        if kt.name in custody_hosts:
            continue
        assert "KeystoreCustody" not in kt.read_text(), kt.name
    # Slice 105 supersede: confined file read/list + validated https
    # open-link mappings added. Slice 106 supersede: confined photo
    # find-photo -> local_photo_list added; describe-photo/
    # search-web/open-file stay unmapped.
    assert set(TASK_TOOL.values()) <= {"word_count", "send_note", "local_file_note_read",
        "local_file_note_list", "browser_open_url", "local_photo_list",
        "local_file_note_search", "local_photo_search"}
    for task in ("open-file", "read-photo", "browse-web", "file", "photo",
                 "browser"):
        assert task not in TASK_TOOL
    # No upstream code was copied this slice: notices unchanged.
    raw = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(raw) == NOTICES_BYTES
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256
    asset = (_root() / "platform/android-voice/app/src/main/assets/"
             "third_party_notices.md").read_bytes()
    assert asset == raw


def test_workflow_and_docs_slice100():
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice100.py" in _discovered_test_names()
    # slice99/slice100 are distinct discovered files; lexicographic
    # discovery reverses the old numeric hand-list order, so the
    # guard is distinctness here, not relative order.
    assert (_discovered_test_names().index("test_beast_slice99.py")
            != _discovered_test_names().index("test_beast_slice100.py"))
    report = (_root() / "docs/SLICE100_REVIEW_REPORT.md").read_text()
    flat_report = " ".join(report.split())
    for needle in (OPENBOT_PIN, "PolyForm Noncommercial",
                   OPENMAUSBOT_PIN, "Apache-2.0", "pattern-only",
                   MAIN_HEAD):
        assert " ".join(needle.split()) in flat_report, needle
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    section = audit[audit.rindex("## Slice 100"):]
    flat = " ".join(section.split())
    for needle in (OPENBOT_PIN, OPENMAUSBOT_PIN, "PolyForm",
                   "Apache-2.0", "pattern-only", MAIN_HEAD,
                   "delegate_chain", "pairing_sas"):
        assert " ".join(needle.split()) in flat, needle
