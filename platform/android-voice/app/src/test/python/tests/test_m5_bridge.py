"""M5.0: the Android bridge must drive the UNIFIED runtime, not the S2 loop.

Before this change `android_bridge` constructed `AgentRuntime`, so every M5
layer - voice normalisation, memory, skills, the provider registry,
observability - was unreachable from the app. The app worked, but it worked
against the older, smaller loop.

These tests pin the wiring itself, because that is the property that was
wrong: a future edit that quietly reverts the bridge to `AgentRuntime` would
still pass every behavioural test in `test_runtime_s2.py` (both runtimes share
the same security core and produce the same statuses for the same input).

The wire contract is also pinned here. Kotlin reads exactly `spoken`,
`status`, `pending_token`; `Turn` carries three more fields that must NOT leak
onto the transport.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from jumi_runtime import Proposal, Status  # noqa: E402
from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.agent import AgentRuntime  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_bridge():
    android_bridge.reset()
    android_bridge.set_model(None)
    yield
    android_bridge.reset()
    android_bridge.set_model(None)


# ---------------------------------------------------------------------------
# The wiring itself
# ---------------------------------------------------------------------------


def test_bridge_drives_the_orchestrator_not_the_s2_runtime():
    """The single most important assertion in this file."""
    android_bridge.set_model(ScriptedProvider([Proposal(kind="answer", answer="hi")]))
    android_bridge.handle("hello", False)

    live = android_bridge._CURRENT
    assert isinstance(live, Orchestrator)
    assert not isinstance(live, AgentRuntime)


def test_bridge_reports_which_runtime_it_drives():
    assert android_bridge.runtime_kind() == "orchestrator"


def test_bridge_exposes_the_m5_layers():
    """Memory, skills and providers exist on the live runtime."""
    android_bridge.set_model(ScriptedProvider([Proposal(kind="answer", answer="hi")]))
    android_bridge.handle("hello", False)
    live = android_bridge._CURRENT

    # These attributes only exist on Orchestrator. Their presence is what
    # "the M5 layers are reachable from Android" actually means.
    assert live.memory is not None
    assert live.skills is not None
    assert live.providers is not None
    assert live.tracer is not None
    assert "text_stats" in [s.name for s in live.skills.all()]


def test_bridge_accepts_a_provider_under_either_name():
    """`set_provider` is an alias so neither caller has to care."""
    p = ScriptedProvider([Proposal(kind="answer", answer="ok")])
    android_bridge.set_provider(p)
    assert android_bridge.get_model() is p
    assert android_bridge.handle("x", False)["spoken"] == "ok"


# ---------------------------------------------------------------------------
# The frozen wire contract
# ---------------------------------------------------------------------------


def test_wire_dict_is_exactly_three_keys():
    """Turn carries six fields; the transport must carry three."""
    android_bridge.set_model(ScriptedProvider([Proposal(kind="answer", answer="hi")]))
    out = android_bridge.handle("hello", False)
    assert set(out) == {"spoken", "status", "pending_token"}


def test_turn_extras_do_not_leak_onto_the_wire():
    """language / tool / verified are in-process only."""
    android_bridge.set_model(
        ScriptedProvider(
            [
                Proposal(kind="tool", tool="word_count", args={"text": "a b c"}),
                Proposal(kind="answer", answer="three"),
            ]
        )
    )
    out = android_bridge.handle("count a b c", False)

    # The Turn really does carry the extra fields...
    turn = android_bridge.last_turn()
    assert turn is not None
    assert turn.tool == "word_count"
    assert turn.verified is True
    # ...and none of them reached the wire.
    assert "tool" not in out
    assert "verified" not in out
    assert "language" not in out


def test_last_turn_is_none_before_any_call():
    assert android_bridge.last_turn() is None


def test_reset_clears_the_last_turn():
    android_bridge.set_model(ScriptedProvider([Proposal(kind="answer", answer="hi")]))
    android_bridge.handle("hello", False)
    assert android_bridge.last_turn() is not None
    android_bridge.reset()
    assert android_bridge.last_turn() is None


# ---------------------------------------------------------------------------
# Behaviour that must survive the switch
# ---------------------------------------------------------------------------


def test_fresh_runtime_per_invocation_still_holds():
    android_bridge.set_model(ScriptedProvider([Proposal(kind="answer", answer="a")]))
    android_bridge.handle("first", False)
    first = android_bridge._CURRENT
    android_bridge.handle("second", False)
    second = android_bridge._CURRENT
    assert first is not second


def test_locked_still_refuses_through_the_orchestrator():
    out = android_bridge.handle("do something", True)
    assert out["status"] == Status.LOCKED.value


def test_empty_still_reports_empty():
    assert android_bridge.handle("   ", False)["status"] == Status.EMPTY.value


def test_bad_input_still_never_raises():
    assert android_bridge.handle(123, False)["status"] == Status.FAILED.value
    assert android_bridge.handle(None, False)["status"] == Status.FAILED.value


def test_unconfigured_is_still_honest():
    out = android_bridge.handle("what is the weather", False)
    assert out["status"] == Status.UNKNOWN.value
    assert "model" in out["spoken"].lower()


def test_unknown_tool_still_blocked_through_the_bridge():
    android_bridge.set_model(
        ScriptedProvider([Proposal(kind="tool", tool="open_shell", args={"cmd": "ls"})])
    )
    out = android_bridge.handle("run ls", False)
    assert out["status"] == Status.BLOCKED.value
    assert "not allowed" in out["spoken"].lower()


def test_confirmation_round_trip_through_the_bridge():
    """send_note is gated; the token must survive to confirm()."""
    android_bridge.set_model(
        ScriptedProvider([Proposal(kind="tool", tool="send_note", args={"text": "buy milk"})])
    )
    first = android_bridge.handle("note buy milk", False)
    assert first["status"] == Status.NEEDS_CONFIRMATION.value
    token = first["pending_token"]
    assert token

    done = android_bridge.confirm(token, False)
    assert done["status"] == Status.SUCCEEDED.value

    # single use
    assert android_bridge.confirm(token, False)["status"] == Status.EXPIRED.value


def test_decline_through_the_bridge_does_not_execute():
    android_bridge.set_model(
        ScriptedProvider([Proposal(kind="tool", tool="send_note", args={"text": "buy milk"})])
    )
    token = android_bridge.handle("note buy milk", False)["pending_token"]
    out = android_bridge.decline(token)
    assert out["status"] == Status.SUCCEEDED.value
    assert android_bridge.confirm(token, False)["status"] == Status.EXPIRED.value


def test_confirm_without_a_live_runtime_is_expired():
    android_bridge.reset()
    assert android_bridge.confirm("ap_0001", False)["status"] == Status.EXPIRED.value


def test_bangla_survives_the_bridge():
    bangla = "\u0995\u09a4 \u09b6\u09ac\u09cd\u09a6?"
    android_bridge.set_model(
        ScriptedProvider([Proposal(kind="answer", answer="\u099a\u09be\u09b0 \u09b6\u09ac\u09cd\u09a6")])
    )
    out = android_bridge.handle(bangla, False)
    assert out["spoken"] == "\u099a\u09be\u09b0 \u09b6\u09ac\u09cd\u09a6"
    # Banglish/Bangla detection ran: the reply language is Bangla.
    assert android_bridge.last_turn().language == "bn"
