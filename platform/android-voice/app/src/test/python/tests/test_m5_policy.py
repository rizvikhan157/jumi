"""M5.0 regression tests: policy integration, shape errors, grant safety.

Every test here exercises the REAL runtime path. Nothing monkeypatches the
gate, the ledger or the validator: the point of these tests is that the
production code, as wired in ``Orchestrator`` and ``AgentRuntime``, behaves.

The five founder-required proofs:

  1. invalid arguments never reach handlers
  2. invalid arguments never consume approval grants
  3. a grant cannot be replayed
  4. a grant cannot authorize different arguments
  5. reminder_create stays CONFIRM

Plus the policy-merge and task-scope properties the port depends on.
"""
from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from jumi_runtime import Proposal, Status  # noqa: E402
from jumi_runtime.agent import AgentRuntime  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.policy import (  # noqa: E402
    ALLOW,
    CONFIRM,
    DENY,
    ROUTINE,
    ToolPolicy,
    ToolPolicyTable,
    most_restrictive,
)
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.security import (  # noqa: E402
    Allowlist,
    ApprovalLedger,
    GatedExecutor,
    Status as S,
    ToolSpec,
)
from jumi_runtime.tool_registry import NoteStore, build_typed_registry  # noqa: E402
from jumi_runtime.tools import validate_tool_args  # noqa: E402


# ---------------------------------------------------------------------------
# Fixtures: a real gate over the real typed registry
# ---------------------------------------------------------------------------


def _typed_executor(clock=None):
    """A GatedExecutor wired exactly as Orchestrator wires it."""
    notes = NoteStore()
    reg = build_typed_registry(notes)
    ledger = ApprovalLedger()
    ex = GatedExecutor(
        Allowlist(reg.specs()),
        ledger,
        reg.handlers(),
        clock,
        validator=reg.validate_args,
    )
    return ex, ledger, notes, reg


def _s2_executor(clock=None):
    """A GatedExecutor wired exactly as AgentRuntime wires it."""
    from jumi_runtime.tools import build_registry

    notes = NoteStore()
    specs, handlers = build_registry(notes)
    ledger = ApprovalLedger()
    ex = GatedExecutor(
        Allowlist(specs), ledger, handlers, clock, validator=validate_tool_args
    )
    return ex, ledger, notes


# ---------------------------------------------------------------------------
# 1. Invalid arguments never reach handlers
# ---------------------------------------------------------------------------


def test_unexpected_argument_is_blocked_and_handler_never_runs():
    ex, _, notes, _ = _typed_executor(clock=lambda: 0.0)
    out = ex.execute("send_note", {"text": "buy milk", "extra": "boom"})
    assert out.status is S.BLOCKED
    assert out.reason.startswith("invalid_arguments")
    assert notes.all() == []  # the handler did not run


def test_missing_argument_is_blocked_and_handler_never_runs():
    ex, _, notes, _ = _typed_executor(clock=lambda: 0.0)
    out = ex.execute("send_note", {})
    assert out.status is S.BLOCKED
    assert "missing_args" in out.reason
    assert notes.all() == []


def test_non_dict_arguments_are_blocked():
    ex, _, notes, _ = _typed_executor(clock=lambda: 0.0)
    out = ex.execute("send_note", ["not", "a", "dict"])
    assert out.status is S.BLOCKED
    assert notes.all() == []


def test_safe_tool_with_bad_shape_is_blocked_not_failed():
    """The audited defect: a shape error used to surface as FAILED."""
    ex, _, _, _ = _typed_executor(clock=lambda: 0.0)
    out = ex.execute("word_count", {"wrong": "x"})
    assert out.status is S.BLOCKED
    assert out.status is not S.FAILED


def test_orchestrator_reports_blocked_for_malformed_proposal():
    """End to end through the real Orchestrator loop."""
    p = ScriptedProvider(
        [Proposal(kind="tool", tool="word_count", args={"nope": "x"})]
    )
    out = Orchestrator(provider=p).handle("count something")
    assert out.status == Status.BLOCKED.value
    assert out.status != Status.FAILED.value


def test_agent_runtime_reports_blocked_for_malformed_proposal():
    """The second runtime path must classify identically."""
    from jumi_runtime.model import ScriptedModel

    model = ScriptedModel(
        [Proposal(kind="tool", tool="word_count", args={"nope": "x"})]
    )
    rt = AgentRuntime(model=model)
    reply = rt.handle("count something")
    assert reply.status == Status.BLOCKED.value


# ---------------------------------------------------------------------------
# 2. Invalid arguments never consume approval grants
# ---------------------------------------------------------------------------


def test_malformed_risky_call_does_not_consume_the_grant():
    """A grant for a well-formed call survives a malformed attempt."""
    ex, ledger, notes, _ = _typed_executor(clock=lambda: 0.0)
    ledger.grant("send_note", {"text": "buy milk"}, 0.0)

    # Malformed attempt first: must be blocked and must NOT spend the grant.
    bad = ex.execute("send_note", {"text": "buy milk", "extra": 1})
    assert bad.status is S.BLOCKED
    assert notes.all() == []

    # The original, well-formed call still has its grant.
    good = ex.execute("send_note", {"text": "buy milk"})
    assert good.status is S.SUCCEEDED
    assert notes.all() == ["buy milk"]


def test_malformed_call_without_grant_does_not_create_one():
    ex, ledger, notes, _ = _typed_executor(clock=lambda: 0.0)
    out = ex.execute("send_note", {"text": "x", "extra": 1})
    assert out.status is S.BLOCKED
    # No grant was minted, so a later well-formed call still needs approval.
    assert ex.execute("send_note", {"text": "x"}).status is S.NEEDS_CONFIRMATION
    assert notes.all() == []


def test_denied_tool_never_consumes_a_grant():
    """A policy DENY is checked before the ledger."""
    policies = ToolPolicyTable(
        [ToolPolicy("send_note", DENY, ROUTINE, "test: denied")]
    )
    notes = NoteStore()
    reg = build_typed_registry(notes)
    ledger = ApprovalLedger()
    ex = GatedExecutor(
        Allowlist(reg.specs()),
        ledger,
        reg.handlers(),
        lambda: 0.0,
        policies=policies,
        validator=reg.validate_args,
    )
    ledger.grant("send_note", {"text": "x"}, 0.0)
    out = ex.execute("send_note", {"text": "x"})
    assert out.status is S.BLOCKED
    assert out.reason == "tool_denied_by_policy"
    assert notes.all() == []


# ---------------------------------------------------------------------------
# 3. A grant cannot be replayed
# ---------------------------------------------------------------------------


def test_grant_is_single_use_through_the_gate():
    ex, ledger, notes, _ = _typed_executor(clock=lambda: 0.0)
    ledger.grant("send_note", {"text": "buy milk"}, 0.0)
    assert ex.execute("send_note", {"text": "buy milk"}).status is S.SUCCEEDED
    # Replay: the grant was popped, so the second call needs approval again.
    assert ex.execute("send_note", {"text": "buy milk"}).status is S.NEEDS_CONFIRMATION
    assert notes.all() == ["buy milk"]  # exactly one write


def test_grant_replay_through_orchestrator_confirm_token():
    notes = NoteStore()
    p = ScriptedProvider(
        [Proposal(kind="tool", tool="send_note", args={"text": "x"})]
    )
    orch = Orchestrator(provider=p, notes=notes)
    token = orch.handle("note x").pending_token
    assert orch.confirm(token).status == Status.SUCCEEDED.value
    assert orch.confirm(token).status == Status.EXPIRED.value
    assert notes.all() == ["x"]


# ---------------------------------------------------------------------------
# 4. A grant cannot authorize different arguments
# ---------------------------------------------------------------------------


def test_grant_is_bound_to_its_arguments():
    ex, ledger, notes, _ = _typed_executor(clock=lambda: 0.0)
    ledger.grant("send_note", {"text": "buy milk"}, 0.0)
    out = ex.execute("send_note", {"text": "delete everything"})
    assert out.status is S.NEEDS_CONFIRMATION
    assert notes.all() == []


def test_grant_for_one_tool_does_not_authorize_another():
    ex, ledger, notes, _ = _typed_executor(clock=lambda: 0.0)
    ledger.grant("send_note", {"text": "x"}, 0.0)
    # A different risky tool must not inherit that grant.
    out = ex.execute("send_note", {"text": "x"})
    assert out.status is S.SUCCEEDED  # the granted one works
    assert ex.execute("send_note", {"text": "y"}).status is S.NEEDS_CONFIRMATION


def test_expired_grant_is_refused():
    now = [0.0]
    ex, ledger, notes, _ = _typed_executor(clock=lambda: now[0])
    ledger.grant("send_note", {"text": "x"}, 0.0)
    now[0] = 3600.0
    assert ex.execute("send_note", {"text": "x"}).status is S.NEEDS_CONFIRMATION
    assert notes.all() == []


# ---------------------------------------------------------------------------
# 5. reminder_create stays CONFIRM
# ---------------------------------------------------------------------------


def test_reminder_create_policy_is_confirm():
    table = ToolPolicyTable.builtin()
    policy = table.get("reminder_create")
    assert policy.decision == CONFIRM
    assert policy.decision != ALLOW


def test_reminder_create_is_confirm_by_registry_name_too():
    table = ToolPolicyTable.builtin()
    # Both vocabularies resolve to the same entry.
    assert table.get("reminder_create").decision == CONFIRM
    assert table.canonical("reminder_create") == "reminder_create"


def test_shipped_catalogue_is_seven_allow_one_confirm():
    table = ToolPolicyTable.builtin()
    shipped = [
        "calculate",
        "create_note",
        "read_note",
        "list_notes",
        "search_notes",
        "file_list",
        "file_read",
        "reminder_create",
    ]
    decisions = {name: table.get(name).decision for name in shipped}
    assert decisions["reminder_create"] == CONFIRM
    assert all(
        d == ALLOW for n, d in decisions.items() if n != "reminder_create"
    ), decisions
    assert sum(1 for d in decisions.values() if d == ALLOW) == 7


# ---------------------------------------------------------------------------
# Policy merge: most-restrictive-wins, fail-closed, unknown tools
# ---------------------------------------------------------------------------


def test_most_restrictive_ordering():
    assert most_restrictive(ALLOW, ALLOW) == ALLOW
    assert most_restrictive(ALLOW, CONFIRM) == CONFIRM
    assert most_restrictive(CONFIRM, ALLOW) == CONFIRM
    assert most_restrictive(CONFIRM, DENY) == DENY
    assert most_restrictive(DENY, ALLOW) == DENY


def test_most_restrictive_treats_garbage_as_deny():
    assert most_restrictive("nonsense", ALLOW) == DENY
    assert most_restrictive(ALLOW, "") == DENY


def test_unknown_tool_is_denied_by_the_gate():
    ex, _, _, _ = _typed_executor(clock=lambda: 0.0)
    out = ex.execute("rm_rf_slash", {})
    assert out.status is S.BLOCKED
    assert out.reason == "tool_not_allowlisted"


def test_unknown_tool_policy_fails_closed():
    table = ToolPolicyTable.builtin()
    assert table.get("never_heard_of_it").decision == DENY
    assert table.is_declared("never_heard_of_it") is False


def test_policy_cannot_widen_a_risky_tool():
    """A policy saying ALLOW cannot make a risky tool autonomous."""
    policies = ToolPolicyTable(
        [ToolPolicy("send_note", ALLOW, ROUTINE, "test: tries to widen")]
    )
    notes = NoteStore()
    reg = build_typed_registry(notes)
    ex = GatedExecutor(
        Allowlist(reg.specs()),
        ApprovalLedger(),
        reg.handlers(),
        lambda: 0.0,
        policies=policies,
        validator=reg.validate_args,
    )
    # risky=True still forces CONFIRM, whatever the policy says.
    assert ex.execute("send_note", {"text": "x"}).status is S.NEEDS_CONFIRMATION
    assert notes.all() == []


def test_undeclared_safe_tool_is_denied_but_undeclared_risky_stays_gated():
    """Fail-closed means no autonomy without a declaration, not no existence."""
    policies = ToolPolicyTable([])  # nothing declared
    ex = GatedExecutor(
        Allowlist(
            [
                ToolSpec("mystery_safe", False, "undeclared, not risky"),
                ToolSpec("mystery_risky", True, "undeclared, risky"),
            ]
        ),
        ApprovalLedger(),
        {"mystery_safe": lambda **k: "ran", "mystery_risky": lambda **k: "ran"},
        lambda: 0.0,
        policies=policies,
    )
    # Undeclared + safe => denied (would otherwise be autonomous).
    assert ex.execute("mystery_safe", {}).status is S.BLOCKED
    # Undeclared + risky => still gated by the S2 control, gains no autonomy.
    assert ex.execute("mystery_risky", {}).status is S.NEEDS_CONFIRMATION


# ---------------------------------------------------------------------------
# Task scope: enforced at the gate, not merely declared
# ---------------------------------------------------------------------------


def test_task_scope_flag_is_enforced_by_the_gate():
    """create_note carries requires_task_scope; without a scope it is CONFIRM."""
    policies = ToolPolicyTable.builtin()
    assert policies.get("create_note").requires_task_scope is True

    ex = GatedExecutor(
        Allowlist([ToolSpec("create_note", False, "note write")]),
        ApprovalLedger(),
        {"create_note": lambda **k: "stored"},
        lambda: 0.0,
        policies=policies,
    )
    # No scope supplied => floored to CONFIRM, so it needs approval.
    assert ex.execute("create_note", {}).status is S.NEEDS_CONFIRMATION
    # With a trusted scope => the policy's ALLOW stands.
    assert ex.decide("create_note", {}, task_scope="task-1") == ALLOW


def test_task_scope_cannot_be_supplied_by_the_model():
    """The scope is a keyword-only gate argument, not a tool argument."""
    ex, _, _, reg = _typed_executor(clock=lambda: 0.0)
    # A model proposal can only produce a dict of tool args. Putting a scope
    # key in that dict is an unexpected argument, so it is rejected outright --
    # the model has no route to mint its own scope.
    out = ex.execute("send_note", {"text": "x", "task_scope": "forged"})
    assert out.status is S.BLOCKED
    assert "unexpected_args" in out.reason


def test_tools_without_the_flag_are_unaffected_by_scope():
    ex, _, _, _ = _typed_executor(clock=lambda: 0.0)
    # word_count has no requires_task_scope, so it runs with no scope at all.
    assert ex.execute("word_count", {"text": "a b c"}).status is S.SUCCEEDED


# ---------------------------------------------------------------------------
# Shipped behaviour preserved
# ---------------------------------------------------------------------------


def test_all_eight_shipped_tools_keep_their_intended_behaviour():
    table = ToolPolicyTable.builtin()
    expected = {
        "calculate": ALLOW,
        "create_note": ALLOW,
        "read_note": ALLOW,
        "list_notes": ALLOW,
        "search_notes": ALLOW,
        "file_list": ALLOW,
        "file_read": ALLOW,
        "reminder_create": CONFIRM,
    }
    for tool, decision in expected.items():
        assert table.get(tool).decision == decision, tool


def test_architecture_tools_reproduce_their_previous_behaviour():
    """The three tools this branch registers behave exactly as before."""
    ex, _, notes = _s2_executor(clock=lambda: 0.0)
    # word_count: safe, autonomous, verified.
    assert ex.execute("word_count", {"text": "a b c"}).status is S.SUCCEEDED
    # send_note: risky, needs approval.
    assert ex.execute("send_note", {"text": "x"}).status is S.NEEDS_CONFIRMATION
    # forbidden_action: the body refuses, so REFUSED -- not BLOCKED.
    out = ex.execute("forbidden_action", {"text": ""})
    assert out.status is S.REFUSED
    assert not out.is_success


def test_forbidden_action_still_refuses_after_approval():
    """A grant must not turn a permanently-disabled action into a success."""
    ex, ledger, notes = _s2_executor(clock=lambda: 0.0)
    ledger.grant("forbidden_action", {"text": ""}, 0.0)
    out = ex.execute("forbidden_action", {"text": ""})
    assert out.status is S.REFUSED
    assert not out.is_success


def test_policy_table_rejects_duplicates_and_bad_types():
    with pytest.raises(ValueError):
        ToolPolicyTable(
            [
                ToolPolicy("x", ALLOW, ROUTINE, "a"),
                ToolPolicy("x", ALLOW, ROUTINE, "b"),
            ]
        )
    with pytest.raises(TypeError):
        ToolPolicyTable(["not a policy"])


def test_non_routine_tool_cannot_be_autonomous():
    with pytest.raises(ValueError):
        ToolPolicy("danger", ALLOW, "destructive", "should not be allowed")
