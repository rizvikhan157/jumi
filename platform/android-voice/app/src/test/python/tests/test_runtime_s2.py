"""S2 test suite: the 8 required demonstrations + the security matrix.

Run:  python3 -m pytest platform/android-voice/app/src/test/python -v

No network. No paid provider. No GPU. ScriptedModel is a TEST DOUBLE and is
never reported as intelligence.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import (  # noqa: E402
    AgentRuntime,
    Allowlist,
    ApprovalLedger,
    GatedExecutor,
    NoteStore,
    ScriptedModel,
    Status,
    UnconfiguredModel,
    build_registry,
    redact,
)
from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.tools import word_count  # noqa: E402


BANGLA = "\u0986\u09ae\u09bf \u09ac\u09be\u0982\u09b2\u09be\u09af\u09bc \u0995\u09a5\u09be \u09ac\u09b2\u09bf"
BANGLA_Q = "\u0995\u09a4 \u09b6\u09ac\u09cd\u09a6?"


@pytest.fixture(autouse=True)
def _reset_bridge():
    android_bridge.reset()
    android_bridge.set_model(None)
    yield
    android_bridge.reset()
    android_bridge.set_model(None)


# ---------------------------------------------------------------------------
# 1-6: the transport contract, end to end
# ---------------------------------------------------------------------------


def test_1_bridge_returns_wire_dict():
    android_bridge.set_model(
        ScriptedModel([__import__("jumi_runtime").Proposal(kind="answer", answer="hello")])
    )
    out = android_bridge.handle("hi", False)
    assert set(out) == {"spoken", "status", "pending_token"}
    assert out["status"] == "succeeded"
    assert out["spoken"] == "hello"


def test_2_request_reaches_the_model():
    from jumi_runtime import Proposal

    model = ScriptedModel([Proposal(kind="answer", answer="done")])
    android_bridge.set_model(model)
    android_bridge.handle("count the words please", False)
    assert model.seen, "model received no prompt"
    assert "count the words please" in model.seen[0]


def test_3_model_produces_structured_tool_call():
    from jumi_runtime import Proposal

    model = ScriptedModel(
        [Proposal(kind="tool", tool="word_count", args={"text": "a b c"}),
         Proposal(kind="answer", answer="3")]
    )
    rt = AgentRuntime(model=model)
    reply = rt.handle("count a b c")
    assert reply.status == Status.SUCCEEDED.value
    assert len(rt.executed) == 1
    assert rt.executed[0][0] == "word_count"
    assert rt.executed[0][2].payload == 3


def test_4_allowlisted_tool_executes():
    assert word_count("one two three") == 3


def test_5_result_independently_verified():
    from jumi_runtime import Outcome, Verifier

    v = Verifier()
    good = v.verify("word_count", {"text": "a b c"}, Outcome(Status.SUCCEEDED, "ok", 3))
    assert good.status is Status.SUCCEEDED
    # A fabricated value must be rejected, not blessed.
    fake = v.verify("word_count", {"text": "a b c"}, Outcome(Status.SUCCEEDED, "ok", 99))
    assert fake.status is Status.FAILED
    assert fake.reason == "verification_mismatch"
    # An unknown tool has no verification path and cannot be reported as success.
    unk = v.verify("mystery", {}, Outcome(Status.SUCCEEDED, "ok", 1))
    assert unk.status is Status.UNKNOWN


def test_6_reply_returns_to_android():
    from jumi_runtime import Proposal

    android_bridge.set_model(ScriptedModel([Proposal(kind="answer", answer="\u09a0\u09bf\u0995 \u0986\u099b\u09c7")]))
    out = android_bridge.handle("hi", False)
    assert isinstance(out["spoken"], str)
    assert out["status"] in {s.value for s in Status}


# ---------------------------------------------------------------------------
# 7: Bangla in and out
# ---------------------------------------------------------------------------


def test_7_bangla_input_and_output():
    from jumi_runtime import Proposal

    model = ScriptedModel(
        [Proposal(kind="tool", tool="word_count", args={"text": BANGLA}),
         Proposal(kind="answer", answer="\u099a\u09be\u09b0 \u09b6\u09ac\u09cd\u09a6")],
    )
    android_bridge.set_model(model)
    out = android_bridge.handle(BANGLA_Q, False)

    # the Bangla transcript actually reached the model
    assert any(BANGLA_Q in s for s in model.seen)
    # the tool saw the Bangla payload and counted correctly
    rt = AgentRuntime(model=model)
    assert rt.execute_verified("word_count", {"text": BANGLA}).payload == 4
    # Bangla survives the wire unescaped and unredacted
    assert out["spoken"] == "\u099a\u09be\u09b0 \u09b6\u09ac\u09cd\u09a6"


def test_7b_bangla_is_not_redacted():
    assert redact(BANGLA) == BANGLA


# ---------------------------------------------------------------------------
# 8: provider replaceable without touching the runtime
# ---------------------------------------------------------------------------


def test_8_provider_swappable():
    from jumi_runtime import Proposal

    a = ScriptedModel([Proposal(kind="answer", answer="from A")])
    b = ScriptedModel([Proposal(kind="answer", answer="from B")])
    rt_a, rt_b = AgentRuntime(model=a), AgentRuntime(model=b)
    assert type(rt_a) is type(rt_b)
    assert rt_a.handle("x").spoken == "from A"
    assert rt_b.handle("x").spoken == "from B"


def test_8b_unconfigured_model_is_honest():
    # A compatibility adapter, NOT intelligence: it must not invent an answer.
    out = android_bridge.handle("what is the weather", False)
    assert out["status"] == Status.UNKNOWN.value
    assert "model" in out["spoken"].lower()


# ---------------------------------------------------------------------------
# Security matrix
# ---------------------------------------------------------------------------


def _executor(clock=None, notes=None):
    specs, handlers = build_registry(notes)
    ledger = ApprovalLedger()
    return GatedExecutor(Allowlist(specs), ledger, handlers, clock), ledger


def test_s1_unknown_tool_blocked():
    ex, _ = _executor(clock=lambda: 0.0)
    out = ex.execute("rm_rf_slash", {})
    assert out.status is Status.BLOCKED
    assert out.reason == "tool_not_allowlisted"


def test_s2_risky_tool_needs_confirmation():
    ex, _ = _executor(clock=lambda: 0.0)
    out = ex.execute("send_note", {"text": "buy milk"})
    assert out.status is Status.NEEDS_CONFIRMATION


def test_s3_approval_is_single_use():
    ex, ledger = _executor(clock=lambda: 0.0)
    ledger.grant("send_note", {"text": "buy milk"}, 0.0)
    assert ex.execute("send_note", {"text": "buy milk"}).status is Status.SUCCEEDED
    # replay must fail
    assert ex.execute("send_note", {"text": "buy milk"}).status is Status.NEEDS_CONFIRMATION


def test_s4_approval_bound_to_args():
    ex, ledger = _executor(clock=lambda: 0.0)
    ledger.grant("send_note", {"text": "buy milk"}, 0.0)
    out = ex.execute("send_note", {"text": "delete everything"})
    assert out.status is Status.NEEDS_CONFIRMATION


def test_s5_expired_approval_refused():
    now = [0.0]
    ex, ledger = _executor(clock=lambda: now[0])
    ledger.grant("send_note", {"text": "x"}, 0.0)
    now[0] = 3600.0
    assert ex.execute("send_note", {"text": "x"}).status is Status.NEEDS_CONFIRMATION


def test_s6_refused_survives_and_is_not_success():
    ex, _ = _executor(clock=lambda: 0.0)
    out = ex.execute("forbidden_action", {"text": ""})
    assert out.status is Status.REFUSED
    assert not out.is_success
    assert out.is_denial


def test_s7_tool_exception_never_fabricates_success():
    specs = build_registry()[0][:1]
    from jumi_runtime import ToolSpec
    from jumi_runtime.policy import ALLOW, ROUTINE, ToolPolicy, ToolPolicyTable

    # M5.0: the gate now fails closed on an undeclared non-risky tool, so a
    # synthetic tool must declare its policy. This keeps the test's actual
    # subject -- an exception must never become a success -- while respecting
    # the new contract. The tool is declared allow/routine so the exception
    # path is what is exercised, not the policy path.
    policies = ToolPolicyTable([ToolPolicy("boom", ALLOW, ROUTINE, "test fixture")])
    ex = GatedExecutor(
        Allowlist([ToolSpec("boom", False, "x")]),
        ApprovalLedger(),
        {"boom": lambda **k: 1 / 0},
        clock=lambda: 0.0,
        policies=policies,
    )
    out = ex.execute("boom", {})
    assert out.status is Status.FAILED
    assert not out.is_success


def test_s8_redaction_covers_base64url_jwt():
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.dBjftJeZ4CVPmB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert "[REDACTED_JWT]" in redact(f"token {jwt}")
    assert "[REDACTED_KEY]" in redact("sk-abcdefghijklmnop1234")
    assert "[REDACTED_GH]" in redact("ghp_0123456789012345678901")
    assert "[REDACTED_AWS]" in redact("AKIAIOSFODNN7EXAMPLE")
    assert "hunter2" not in redact("password=hunter2")


def test_s9_false_positive_control():
    plain = "The quick brown fox jumps over the lazy dog."
    assert redact(plain) == plain
    assert redact("task_manager-v2-final-build") == "task_manager-v2-final-build"


def test_s10_fresh_runtime_per_invocation():
    from jumi_runtime import Proposal

    android_bridge.set_model(ScriptedModel([Proposal(kind="answer", answer="a")]))
    android_bridge.handle("first", False)
    first = android_bridge._CURRENT
    android_bridge.handle("second", False)
    second = android_bridge._CURRENT
    # No cross-invocation carry-over: a new runtime object every time.
    assert first is not second


def test_s11_locked_device_refuses():
    out = android_bridge.handle("do something", True)
    assert out["status"] == Status.LOCKED.value


def test_s12_empty_transcript():
    out = android_bridge.handle("   ", False)
    assert out["status"] == Status.EMPTY.value


def test_s13_deferred_approval_round_trip():
    from jumi_runtime import Proposal

    notes = NoteStore()
    model = ScriptedModel([Proposal(kind="tool", tool="send_note", args={"text": "buy milk"})])
    rt = AgentRuntime(model=model, notes=notes)

    reply = rt.handle("note buy milk")
    assert reply.status == Status.NEEDS_CONFIRMATION.value
    token = reply.pending_token
    assert token
    assert notes.all() == []  # nothing happened yet

    done = rt.confirm(token, False)
    assert done.status == Status.SUCCEEDED.value
    assert notes.all() == ["buy milk"]

    # token is single-use
    again = rt.confirm(token, False)
    assert again.status == Status.EXPIRED.value


def test_s14_decline_discards_without_executing():
    from jumi_runtime import Proposal

    notes = NoteStore()
    model = ScriptedModel([Proposal(kind="tool", tool="send_note", args={"text": "buy milk"})])
    rt = AgentRuntime(model=model, notes=notes)
    token = rt.handle("note buy milk").pending_token

    out = rt.decline(token)
    assert out.status == Status.SUCCEEDED.value
    assert notes.all() == []
    assert rt.confirm(token, False).status == Status.EXPIRED.value


def test_s15_blocked_tool_reported_as_blocked():
    from jumi_runtime import Proposal

    model = ScriptedModel([Proposal(kind="tool", tool="open_shell", args={"cmd": "ls"})])
    rt = AgentRuntime(model=model)
    reply = rt.handle("run ls")
    assert reply.status == Status.BLOCKED.value
    assert "not allowed" in reply.spoken.lower()


def test_s16_bridge_never_raises_on_bad_input():
    assert android_bridge.handle(123, False)["status"] == Status.FAILED.value
    assert android_bridge.handle(None, False)["status"] == Status.FAILED.value


def test_s17_no_disk_writes():
    """The runtime holds notes in memory only - nothing is persisted."""
    notes = NoteStore()
    rt = AgentRuntime(model=UnconfiguredModel(), notes=notes)
    rt.handle("x")
    assert isinstance(notes.all(), list)
    # NoteStore has no file handle, no path, no serialisation surface.
    assert not hasattr(notes, "save")
    assert not hasattr(notes, "path")
