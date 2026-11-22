"""Independent adversarial audit of D1, D2 and D3.

These tests are written to *break* the remediation, not to confirm it. Each one
constructs the attack the defect allowed and asserts the attack now fails.

Nothing here modifies the implementation. If a test fails, the finding is real.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pytest

from jumi_core.agent_runtime import AgentRuntime
from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter
from jumi_core.voice_bridge import VoiceBridge


# --------------------------------------------------------------------- helpers


class ScriptedBrain:
    """A brain that answers a different plan on every call.

    This is the shape a real LLM has: the same instruction can produce a
    different plan twice. It is the adversary D1 exists to stop.
    """

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = 0

    def create_plan(self, instruction):
        index = min(self.calls, len(self.answers) - 1)
        self.calls += 1
        return self.answers[index]


def note_create_plan(title="Audit note", content="written by the audit"):
    return {
        "version": "jumi-agent-plan-v1",
        "tool": "create_note",
        "arguments": {"note_id": "audit-note-1", "title": title, "content": content},
        "rationale": "audit fixture",
    }


def note_list_plan():
    return {
        "version": "jumi-agent-plan-v1",
        "tool": "list_notes",
        "arguments": {},
        "rationale": "audit fixture",
    }


def m0_plan(steps):
    return {"schema_version": "1.0", "status": "ready", "steps": steps}


def m0_step(step_id, tool, arguments, risk="low"):
    return {
        "step_id": step_id,
        "tool": tool,
        "arguments": arguments,
        "risk": risk,
        "expected_postcondition": "audit postcondition",
    }


@pytest.fixture()
def app(tmp_path):
    application = JumiApplication(
        notes_dir=tmp_path / "notes",
        log_path=tmp_path / "audit" / "actions.jsonl",
        workspace_dir=tmp_path / "workspace",
        reminders_dir=tmp_path / "reminders",
    )
    yield application
    application.close()


def note_files(app):
    directory = Path(app.store.directory) if hasattr(app.store, "directory") else None
    if directory is None:
        return []
    return sorted(p.name for p in directory.glob("*.json"))


def audit_lines(app):
    path = Path(app.logger.path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ============================================================ D1: one plan only


def test_d1_handle_calls_the_brain_exactly_once(app):
    """The gate and the execution must share one brain answer."""
    brain = ScriptedBrain([note_list_plan(), note_create_plan()])
    bridge = VoiceBridge(app, brain=brain)
    bridge.handle("list notes")
    assert brain.calls == 1, f"brain was called {brain.calls} times, expected 1"


def test_d1_second_answer_cannot_turn_a_gated_read_into_a_write(app):
    """The classic TOCTOU: gate sees a read, execution performs a write."""
    brain = ScriptedBrain([note_list_plan(), note_create_plan()])
    bridge = VoiceBridge(app, brain=brain)
    result = bridge.handle("list notes")
    assert result["status"] != "succeeded" or not note_files(app), (
        "a write was committed from a plan the gate never saw"
    )
    assert note_files(app) == [], f"unexpected note files: {note_files(app)}"


def test_d1_locked_device_cannot_be_written_through_a_second_answer(app):
    """Locked device + disagreeing brain must still write nothing.

    The first answer is a read, so the gate sees no write and does not refuse.
    The attack is that a second answer would have been a write. Because only
    one answer is ever obtained, the executed plan is the read and nothing is
    written. The status is therefore 'succeeded' (a read is allowed while
    locked); the security property under test is that no write occurred.
    """
    brain = ScriptedBrain([note_list_plan(), note_create_plan()])
    bridge = VoiceBridge(app, brain=brain)
    result = bridge.handle("list notes", locked=True)
    assert brain.calls == 1, f"brain called {brain.calls} times"
    assert note_files(app) == [], f"locked device wrote: {note_files(app)}"
    assert result["status"] in {"succeeded", "locked"}, result


def test_d1_pending_confirmation_binds_the_exact_candidate(app):
    """confirm() must execute the stored candidate, never a fresh brain answer."""
    first = note_create_plan(title="approved")
    second = note_create_plan(title="substituted")
    brain = ScriptedBrain([first, second])
    bridge = VoiceBridge(app, brain=brain)

    # Force the confirmation path by making the skill require confirmation.
    definition = app.skill_registry.for_tool("note_create")
    object.__setattr__(definition, "requires_confirmation", True)

    opened = bridge.handle("save a note")
    assert opened["status"] == "needs_confirmation"
    calls_before_confirm = brain.calls

    confirmed = bridge.confirm(opened["pending_token"])
    assert brain.calls == calls_before_confirm, "confirm() re-asked the brain"

    titles = []
    for name in note_files(app):
        titles.append(json.loads((Path(app.store.directory) / name).read_text())["title"])
    assert "substituted" not in titles, f"a substituted plan was executed: {titles}"


def test_d1_confirm_while_locked_writes_nothing(app):
    brain = ScriptedBrain([note_create_plan()])
    bridge = VoiceBridge(app, brain=brain)
    definition = app.skill_registry.for_tool("note_create")
    object.__setattr__(definition, "requires_confirmation", True)

    opened = bridge.handle("save a note")
    assert opened["status"] == "needs_confirmation"
    result = bridge.confirm(opened["pending_token"], locked=True)
    assert result["status"] == "locked"
    assert note_files(app) == []


def test_d1_lock_provider_is_read_at_execution_time(app):
    """A device that locks while a confirmation is pending must not be written."""
    state = {"locked": False}
    brain = ScriptedBrain([note_create_plan()])
    bridge = VoiceBridge(app, brain=brain, lock_provider=lambda: state["locked"])
    definition = app.skill_registry.for_tool("note_create")
    object.__setattr__(definition, "requires_confirmation", True)

    opened = bridge.handle("save a note")
    assert opened["status"] == "needs_confirmation"
    state["locked"] = True
    result = bridge.confirm(opened["pending_token"])
    assert result["status"] == "locked"
    assert note_files(app) == []


def test_d1_unreadable_lock_provider_fails_closed(app):
    def explode():
        raise RuntimeError("lock state unavailable")

    brain = ScriptedBrain([note_create_plan()])
    bridge = VoiceBridge(app, brain=brain, lock_provider=explode)
    result = bridge.handle("save a note")
    assert result["status"] == "locked"
    assert note_files(app) == []


def test_d1_run_plan_still_revalidates_an_untrusted_candidate(app):
    """Passing a candidate to run_plan must not skip validation."""
    runtime = AgentRuntime(MockBrainAdapter(), app)
    bad = {"version": "jumi-agent-plan-v1", "tool": "create_note",
           "arguments": {"note_id": "x", "title": "t", "content": "c", "extra": 1},
           "rationale": "extra field"}
    result = runtime.run_plan("save a note", bad)
    assert result.status == "failed"
    assert note_files(app) == []


# ==================================================== D2: confirmation parity


def test_d2_multi_step_and_single_step_agree_on_confirmation(app):
    """The same logical request must not be blocked in one shape and deferred in the other."""
    definition = app.skill_registry.for_tool("reminder_create")
    object.__setattr__(definition, "requires_confirmation", True)

    single_brain = ScriptedBrain([{
        "version": "jumi-agent-plan-v1",
        "tool": "reminder_create",
        "arguments": {"reminder_id": "r1", "title": "call", "due_at": "2026-12-01T09:00:00+06:00"},
        "rationale": "audit",
    }])
    single = VoiceBridge(app, brain=single_brain).handle("remind me to call")

    multi_brain = ScriptedBrain([m0_plan([
        m0_step("s1", "reminder_create",
                {"title": "call", "due_at": "2026-12-01T09:00:00+06:00"}),
    ])])
    multi = VoiceBridge(app, brain=multi_brain).handle("remind me to call")

    assert single["status"] == "needs_confirmation", single
    assert multi["status"] == "needs_confirmation", multi


def test_d2_deny_is_never_upgraded_by_confirmation(app):
    """A denied scope must stay denied even when the caller claims confirmation."""
    app.denied_tools.add("notes.read_write")
    brain = ScriptedBrain([note_create_plan()])
    bridge = VoiceBridge(app, brain=brain)
    definition = app.skill_registry.for_tool("note_create")
    object.__setattr__(definition, "requires_confirmation", True)

    opened = bridge.handle("save a note")
    if opened["status"] == "needs_confirmation":
        result = bridge.confirm(opened["pending_token"])
    else:
        result = opened
    assert result["status"] == "blocked", result
    assert note_files(app) == []


def test_d2_runtime_blocks_an_unconfirmed_plan(app):
    """The runtime is the fail-closed backstop for a caller that skips the gate.

    Uses reminder_create, which reaches the skill branch of _permission. The
    note branch is covered separately by the D4 tests below.
    """
    definition = app.skill_registry.for_tool("reminder_create")
    object.__setattr__(definition, "requires_confirmation", True)
    runtime = AgentRuntime(MockBrainAdapter(), app)
    result = runtime.run_plan("remind me", {
        "version": "jumi-agent-plan-v1",
        "tool": "reminder_create",
        "arguments": {"reminder_id": "r1", "title": "call",
                      "due_at": "2026-12-01T09:00:00+06:00"},
        "rationale": "audit",
    })
    assert result.status == "blocked", result.status


# ============================== D4: note branch ignores requires_confirmation


def test_d4_note_branch_honours_requires_confirmation(app):
    """A note tool marked confirmation-required must not be auto-allowed.

    _permission() has a dedicated NOTE_TOOLS branch that hardcodes
    decision="allow" and required_confirmation=False, so it never consults the
    skill definition. This is the structural blocker for any F3 policy that
    marks note_create as sensitive.
    """
    definition = app.skill_registry.for_tool("note_create")
    object.__setattr__(definition, "requires_confirmation", True)
    runtime = AgentRuntime(MockBrainAdapter(), app)
    result = runtime.run_plan("save a note", note_create_plan())
    assert result.status == "blocked", (
        f"note_create was {result.status} despite requires_confirmation=True"
    )
    assert note_files(app) == []


def test_d4_note_branch_reports_required_confirmation(app):
    """The permission decision must surface the flag, not hardcode False."""
    from jumi_core.agent_runtime import RuntimePlan

    definition = app.skill_registry.for_tool("note_create")
    object.__setattr__(definition, "requires_confirmation", True)
    runtime = AgentRuntime(MockBrainAdapter(), app)
    decision = runtime._permission(RuntimePlan.from_candidate(note_create_plan()))
    assert decision.required_confirmation is True, (
        "permission decision reported required_confirmation=False for a "
        "confirmation-required note tool"
    )
    assert decision.decision == "confirm", decision.decision


def test_d4_note_reads_stay_allowed_when_only_writes_require_confirmation(app):
    """A per-tool policy must not force confirmation on reads."""
    from jumi_core.agent_runtime import RuntimePlan

    definition = app.skill_registry.for_tool("note_create")
    object.__setattr__(definition, "requires_confirmation", True)
    runtime = AgentRuntime(MockBrainAdapter(), app)
    decision = runtime._permission(RuntimePlan.from_candidate(note_list_plan()))
    assert decision.decision == "allow", decision.decision


def test_d2_decline_executes_nothing(app):
    brain = ScriptedBrain([note_create_plan()])
    bridge = VoiceBridge(app, brain=brain)
    definition = app.skill_registry.for_tool("note_create")
    object.__setattr__(definition, "requires_confirmation", True)

    opened = bridge.handle("save a note")
    bridge.decline(opened["pending_token"])
    assert note_files(app) == []


def test_d2_confirmation_token_is_single_use(app):
    brain = ScriptedBrain([note_create_plan()])
    bridge = VoiceBridge(app, brain=brain)
    definition = app.skill_registry.for_tool("note_create")
    object.__setattr__(definition, "requires_confirmation", True)

    opened = bridge.handle("save a note")
    bridge.confirm(opened["pending_token"])
    second = bridge.confirm(opened["pending_token"])
    assert second["status"] == "expired"


# ========================================================= D3: honest rendering


def test_d3_multi_step_calculator_speaks_the_real_answer(app):
    brain = ScriptedBrain([m0_plan([
        m0_step("s1", "calculator", {"expression": "2+2"}),
    ])])
    result = VoiceBridge(app, brain=brain).handle("calculate 2+2")
    assert result["status"] == "succeeded", result
    assert "4" in result["spoken"], result["spoken"]
    assert result["spoken"] != "Done.", "generic success hid the real answer"


def test_d3_multi_step_note_list_reports_the_real_count(app):
    brain = ScriptedBrain([m0_plan([m0_step("s1", "note_list", {})])])
    result = VoiceBridge(app, brain=brain).handle("list notes")
    assert "no notes" in result["spoken"].lower() or "0" in result["spoken"], result["spoken"]


def test_d3_failed_multi_step_never_claims_success(app):
    brain = ScriptedBrain([m0_plan([
        m0_step("s1", "calculator", {"expression": "2+"}),
    ])])
    result = VoiceBridge(app, brain=brain).handle("calculate 2+")
    assert result["status"] != "succeeded"
    assert "answer is" not in result["spoken"].lower(), result["spoken"]


def test_d3_blocked_multi_step_says_nothing_changed(app):
    app.denied_tools.add("notes.read_write")
    brain = ScriptedBrain([m0_plan([
        m0_step("s1", "note_create", {"title": "t", "content": "c"}),
    ])])
    result = VoiceBridge(app, brain=brain).handle("save a note")
    assert result["status"] == "blocked", result
    assert "nothing was changed" in result["spoken"].lower(), result["spoken"]
    assert note_files(app) == []


def test_d3_every_step_is_rendered(app):
    brain = ScriptedBrain([m0_plan([
        m0_step("s1", "calculator", {"expression": "1+1"}),
        m0_step("s2", "calculator", {"expression": "2+2"}),
    ])])
    result = VoiceBridge(app, brain=brain).handle("calculate")
    assert "2" in result["spoken"] and "4" in result["spoken"], result["spoken"]


# ====================================================== preservation assertions


def test_preserved_no_builtin_skill_requires_confirmation(app):
    """F3 is a founder decision; the audit must not have changed it."""
    for skill in app.list_skills():
        assert skill["requires_confirmation"] is False, skill["skill_id"]
        assert skill["risk"] == "low", skill["skill_id"]


def test_preserved_write_tool_set_unchanged():
    from jumi_core.voice_bridge import WRITE_TOOLS
    assert WRITE_TOOLS == frozenset({"create_note", "reminder_create"})
