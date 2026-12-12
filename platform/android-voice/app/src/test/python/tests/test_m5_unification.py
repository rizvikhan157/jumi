"""M5.1 / M5.2 regression tests: one runtime core, one registry.

M5.1 unified the controlled execution flow. These tests prove the two runtime
paths now share it rather than each carrying a copy, and that the safety
boundary is still independent of any agent framework.

M5.2 retired the duplicate tool definitions. These tests prove the two
registries are the same registry, and that every changed contract still holds.
"""
from __future__ import annotations

import ast
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from jumi_runtime import Proposal, Status  # noqa: E402
from jumi_runtime.agent import AgentRuntime  # noqa: E402
from jumi_runtime.execution import (  # noqa: E402
    DeferredApprovals,
    VerifiedExecutor,
    denial_wording,
)
from jumi_runtime.model import ScriptedModel  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.security import (  # noqa: E402
    ApprovalLedger,
    GatedExecutor,
    Outcome,
    Status as S,
    Verifier,
)
from jumi_runtime.tool_registry import build_typed_registry  # noqa: E402
from jumi_runtime.tools import build_registry  # noqa: E402

RUNTIME_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "..", "main", "python", "jumi_runtime",
)


# ---------------------------------------------------------------------------
# M5.1: both runtimes share ONE execution core
# ---------------------------------------------------------------------------


def test_both_runtimes_use_the_shared_core():
    assert isinstance(Orchestrator()._core, VerifiedExecutor)
    assert isinstance(AgentRuntime()._core, VerifiedExecutor)


def test_both_runtimes_use_the_shared_approval_store():
    assert isinstance(Orchestrator()._approvals, DeferredApprovals)
    assert isinstance(AgentRuntime()._approvals, DeferredApprovals)


def test_neither_runtime_defines_its_own_confirm_body():
    """The approval path must not be duplicated in either runtime module."""
    for name in ("agent.py", "orchestrator.py"):
        src = open(os.path.join(RUNTIME_DIR, name), encoding="utf-8").read()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "confirm":
                # A confirm method may exist, but it must delegate: it must not
                # itself call ledger.grant (that is the shared core's job).
                body = ast.dump(node)
                assert "ledger" not in body or "grant" not in body, (
                    f"{name}.confirm still mints its own grant"
                )


def test_denial_wording_is_single_sourced():
    """Both runtimes must produce identical sentences for the same outcome."""
    cases = [
        Outcome(S.BLOCKED, "tool_not_allowlisted"),
        Outcome(S.BLOCKED, "tool_denied_by_policy"),
        Outcome(S.BLOCKED, "invalid_arguments: unexpected_args:['x']"),
        Outcome(S.NEEDS_CONFIRMATION, "approval_required"),
        Outcome(S.REFUSED, "tool_refused: nope"),
        Outcome(S.FAILED, "verification_mismatch"),
        Outcome(S.UNKNOWN, "unverified_tool"),
        Outcome(S.FAILED, "tool_error: ValueError"),
    ]
    for outcome in cases:
        assert AgentRuntime._say_denial(outcome) == denial_wording(outcome)
        assert Orchestrator._say_denial(outcome) == denial_wording(outcome)


def test_shared_core_records_every_call():
    ex = GatedExecutor(
        __import__("jumi_runtime.security", fromlist=["Allowlist"]).Allowlist(
            build_typed_registry().specs()
        ),
        ApprovalLedger(),
        build_typed_registry().handlers(),
        lambda: 0.0,
    )
    core = VerifiedExecutor(ex, Verifier())
    core.run("word_count", {"text": "a b"})
    assert len(core.executed) == 1
    assert core.executed[0][0] == "word_count"


def test_shared_core_verifies_independently():
    """A fabricated payload must not survive the shared core."""
    reg = build_typed_registry()
    ex = GatedExecutor(
        __import__("jumi_runtime.security", fromlist=["Allowlist"]).Allowlist(
            reg.specs()
        ),
        ApprovalLedger(),
        {"word_count": lambda **k: 99},  # lies
        lambda: 0.0,
    )
    core = VerifiedExecutor(ex, Verifier())
    out = core.run("word_count", {"text": "a b c"})
    assert out.status is S.FAILED
    assert out.reason == "verification_mismatch"


def test_deferred_approvals_are_single_use():
    d = DeferredApprovals()
    token = d.mint("send_note", {"text": "x"})
    assert d.take(token) == ("send_note", {"text": "x"})
    assert d.take(token) is None  # popped


def test_deferred_approvals_reject_non_string_tokens():
    d = DeferredApprovals()
    assert d.take(123) is None
    assert d.take(None) is None


def test_deferred_approvals_store_a_copy_of_args():
    """Mutating the caller's dict must not change what was approved."""
    d = DeferredApprovals()
    args = {"text": "original"}
    token = d.mint("send_note", args)
    args["text"] = "tampered"
    assert d.take(token) == ("send_note", {"text": "original"})


def test_both_runtimes_agree_on_a_malformed_call():
    """Same input, same status, through both real paths."""
    p = ScriptedProvider([Proposal(kind="tool", tool="word_count", args={"bad": 1})])
    orch_status = Orchestrator(provider=p).handle("x").status

    m = ScriptedModel([Proposal(kind="tool", tool="word_count", args={"bad": 1})])
    rt_status = AgentRuntime(model=m).handle("x").status

    assert orch_status == rt_status == Status.BLOCKED.value


def test_both_runtimes_agree_on_an_unknown_tool():
    p = ScriptedProvider([Proposal(kind="tool", tool="open_shell", args={})])
    orch_status = Orchestrator(provider=p).handle("x").status

    m = ScriptedModel([Proposal(kind="tool", tool="open_shell", args={})])
    rt_status = AgentRuntime(model=m).handle("x").status

    assert orch_status == rt_status == Status.BLOCKED.value


# ---------------------------------------------------------------------------
# M5.1: the safety layer stays independent of any agent framework
# ---------------------------------------------------------------------------


def test_safety_modules_import_no_agent_framework():
    """AST check: the safety boundary must not depend on smolagents."""
    forbidden = {"smolagents", "langgraph", "agno", "openhands", "autogen"}
    for name in ("security.py", "policy.py", "execution.py", "tool_registry.py"):
        path = os.path.join(RUNTIME_DIR, name)
        tree = ast.parse(open(path, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in forbidden, f"{name} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    root = node.module.split(".")[0]
                    assert root not in forbidden, f"{name} imports {node.module}"


def test_no_code_agent_anywhere():
    """CodeAgent is prohibited by founder directive.

    A mention in prose (explaining WHY it is prohibited) is fine; what must
    never exist is a construction, an import, or a call. So this checks the
    AST for real usage rather than grepping for the word.
    """
    for name in os.listdir(RUNTIME_DIR):
        if not name.endswith(".py"):
            continue
        path = os.path.join(RUNTIME_DIR, name)
        tree = ast.parse(open(path, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    assert alias.name != "CodeAgent", f"{name} imports CodeAgent"
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert "CodeAgent" not in alias.name, f"{name} imports CodeAgent"
            if isinstance(node, ast.Call):
                fn = node.func
                target = getattr(fn, "id", None) or getattr(fn, "attr", None)
                assert target != "CodeAgent", f"{name} constructs CodeAgent"


# ---------------------------------------------------------------------------
# M5.2: one registry, not two
# ---------------------------------------------------------------------------


def test_both_registries_are_the_same_registry():
    specs, handlers = build_registry()
    typed = build_typed_registry()
    assert sorted(s.name for s in specs) == typed.names()
    assert {s.name: s.risky for s in specs} == {
        s.name: s.risky for s in typed.specs()
    }
    assert sorted(handlers) == sorted(typed.handlers())


def test_registry_has_exactly_three_tools():
    assert build_typed_registry().names() == [
        "forbidden_action",
        "send_note",
        "word_count",
    ]


def test_no_shell_or_filesystem_tool_is_registered():
    names = build_typed_registry().names()
    for banned in ("shell", "exec", "run_command", "open_file", "write_file"):
        assert banned not in names


def test_retired_duplicate_handlers_delegate_to_the_canonical_ones():
    """The shims in tool_registry must not carry a second implementation.

    Comparing outputs is not enough: a naive reimplementation agrees on simple
    input. So this checks the shim's BODY is a single delegation, which is the
    property that actually prevents the two copies from drifting apart.
    """
    from jumi_runtime import tool_registry as tr
    from jumi_runtime import tools as canonical

    path = os.path.join(RUNTIME_DIR, "tool_registry.py")
    tree = ast.parse(open(path, encoding="utf-8").read())
    shims = {"_word_count": "word_count", "_forbidden": "forbidden_action"}
    found = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in shims:
            found[node.name] = node

    for shim, target in shims.items():
        assert shim in found, f"{shim} shim is missing"
        body = [n for n in found[shim].body if not isinstance(n, ast.Expr)]
        # Exactly one statement: `return <target>(...)`.
        assert len(body) == 1, f"{shim} has more than a delegation"
        ret = body[0]
        assert isinstance(ret, ast.Return), f"{shim} does not return"
        call = ret.value
        assert isinstance(call, ast.Call), f"{shim} does not call anything"
        called = getattr(call.func, "id", None) or getattr(call.func, "attr", None)
        assert called == target, f"{shim} calls {called}, expected {target}"

    # And the behaviour still matches, for the record.
    assert tr._word_count("a b c") == canonical.word_count("a b c")
    with pytest.raises(Exception):
        tr._forbidden("x")


def test_note_store_is_one_class():
    from jumi_runtime import tool_registry as tr
    from jumi_runtime import tools as canonical

    assert tr.NoteStore is canonical.NoteStore


def test_typed_registry_still_validates_arguments():
    reg = build_typed_registry()
    assert reg.validate_args("word_count", {"text": "x"}) is None
    assert reg.validate_args("word_count", {"bad": "x"}).startswith("unexpected_args")
    assert reg.validate_args("word_count", {}).startswith("missing_args")
    assert reg.validate_args("nope", {}) == "tool_not_allowlisted"


def test_untyped_validator_matches_typed_validator():
    """The two validators must agree, or the runtimes would diverge."""
    from jumi_runtime.tools import validate_tool_args

    reg = build_typed_registry()
    cases = [
        ("word_count", {"text": "x"}),
        ("word_count", {"bad": "x"}),
        ("word_count", {}),
        ("send_note", {"text": "x"}),
        ("send_note", {"text": "x", "extra": 1}),
        ("forbidden_action", {}),
        ("nope", {}),
    ]
    for tool, args in cases:
        assert validate_tool_args(tool, args) == reg.validate_args(tool, args), (
            tool,
            args,
        )


# ---------------------------------------------------------------------------
# M5.2: every changed contract still holds
# ---------------------------------------------------------------------------


def test_policies_survive_consolidation():
    from jumi_runtime.policy import ALLOW, CONFIRM, ToolPolicyTable

    table = ToolPolicyTable.builtin()
    assert table.get("reminder_create").decision == CONFIRM
    assert table.get("word_count").decision == ALLOW
    assert table.get("send_note").decision == CONFIRM
    assert table.get("create_note").requires_task_scope is True


def test_task_scope_still_enforced_after_consolidation():
    from jumi_runtime.policy import ALLOW, ToolPolicyTable
    from jumi_runtime.security import Allowlist, ToolSpec

    ex = GatedExecutor(
        Allowlist([ToolSpec("create_note", False, "note")]),
        ApprovalLedger(),
        {"create_note": lambda **k: "ok"},
        lambda: 0.0,
        policies=ToolPolicyTable.builtin(),
    )
    assert ex.execute("create_note", {}).status is S.NEEDS_CONFIRMATION
    assert ex.decide("create_note", {}, task_scope="t1") == ALLOW


def test_unknown_tool_still_denied_after_consolidation():
    ex = GatedExecutor(
        __import__("jumi_runtime.security", fromlist=["Allowlist"]).Allowlist(
            build_typed_registry().specs()
        ),
        ApprovalLedger(),
        build_typed_registry().handlers(),
        lambda: 0.0,
    )
    assert ex.execute("rm_rf", {}).status is S.BLOCKED


def test_end_to_end_confirm_still_works_after_consolidation():
    from jumi_runtime.tool_registry import NoteStore

    notes = NoteStore()
    p = ScriptedProvider(
        [Proposal(kind="tool", tool="send_note", args={"text": "buy milk"})]
    )
    orch = Orchestrator(provider=p, notes=notes)
    first = orch.handle("note buy milk")
    assert first.status == Status.NEEDS_CONFIRMATION.value
    assert notes.all() == []
    done = orch.confirm(first.pending_token)
    assert done.status == Status.SUCCEEDED.value
    assert notes.all() == ["buy milk"]
