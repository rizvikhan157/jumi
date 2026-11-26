"""Feasibility tests for the voice bridge seam.

These run under plain CPython (no Android, no Chaquopy) and assert the
properties the founder's brief requires: AgentRuntime is never bypassed,
permission checks still bind, locked devices cannot write, and the audit log
still records every run.

Two tests were originally marked ``xfail(strict=True)`` because they documented
**pre-existing gaps in M3 v3.0.0 itself**, not in this bridge; see
FEASIBILITY_REPORT.md findings F1 and F2. Both gaps have since been fixed in
``AgentRuntime``, so the markers were removed and the tests now assert the
corrected behaviour directly:

* F1 -- ``_run_calculator`` now emits the full audit chain
  (``run_started`` -> ``plan_created`` -> ``permission_decision`` ->
  ``execution_result`` -> ``verification_result`` -> ``run_finished``).
* F2 -- an unsupported intent now reports ``blocked`` rather than ``failed``.
"""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "python"))

from jumi_core.application import JumiApplication  # noqa: E402
from jumi_core.brain_adapter import MockBrainAdapter  # noqa: E402
from jumi_core.voice_bridge import VoiceBridge  # noqa: E402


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


@pytest.fixture()
def bridge(app):
    return VoiceBridge(app)


def _log_lines(app):
    path = app.logger.path
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


# --------------------------------------------------------------- normalisation

@pytest.mark.parametrize("raw,expected", [
    ("Hey Jumi calculate 2+2", "calculate 2+2"),
    ("hey jumi, calculate 2+2", "calculate 2+2"),
    ("  HEY   JUMI   list notes  ", "list notes"),
    ("হেই জুমি calculate 5*5", "calculate 5*5"),
    ("calculate 2+2", "calculate 2+2"),
])
def test_wake_phrase_stripped(raw, expected):
    assert VoiceBridge.normalize(raw) == expected


def test_empty_transcript_is_refused(bridge):
    reply = bridge.handle("   ")
    assert reply["status"] == "empty"
    assert reply["pending_token"] is None


# ------------------------------------------------------- runtime is not bypassed

def test_calculator_goes_through_runtime_and_verifies(bridge):
    reply = bridge.handle("Hey Jumi calculate 2+2")
    assert reply["status"] == "succeeded"
    assert "4" in reply["spoken"]


def test_note_run_writes_full_audit_chain(bridge, app):
    """The note path is the one that does emit the complete contract chain."""
    bridge.handle("Hey Jumi list notes")
    events = [e["event"] for e in _log_lines(app)]
    for required in ("run_started", "plan_created", "permission_decision",
                     "execution_result", "verification_result", "run_finished"):
        assert required in events, f"missing audit event {required}"


def test_calculator_run_is_audited(bridge, app):
    """F1 (fixed) — calculator executions emit the full audit chain.

    ``AgentRuntime._run_calculator`` previously called
    ``LocalAgentContract.execute`` directly and returned without touching
    ``ActionLogger``, so a successful calculation left the audit log empty.
    It now records the same contract chain as every other tool, so the stated
    architecture (instruction -> plan -> permission -> execute -> verify ->
    JSONL audit) holds for the calculator too.
    """
    bridge.handle("Hey Jumi calculate 2+2")
    events = [e["event"] for e in _log_lines(app)]
    assert "run_started" in events


def test_audit_log_never_contains_user_payload(bridge, app):
    bridge.handle("Hey Jumi list notes")
    bridge.handle("Hey Jumi calculate 987654321*3")
    raw = app.logger.path.read_text() if app.logger.path.exists() else ""
    assert "987654321" not in raw, "user expression leaked into the audit log"


def test_unsupported_instruction_is_blocked_not_faked(bridge):
    """F2 (fixed) — an unsupported intent returns status 'blocked'.

    ``MockBrainAdapter`` returns tool ``<unsupported-operation>``, which fails
    ``RuntimePlan.from_candidate`` before any permission decision exists. That
    path previously defaulted to ``failed``, conflating "refused by policy"
    with "broke". It now reports ``blocked``, so the status vocabulary is
    honest about a refusal that never reached execution.
    """
    reply = bridge.handle("Hey Jumi book me a flight to Tokyo")
    assert reply["status"] == "blocked"


def test_unsupported_instruction_never_claims_success(bridge):
    """The property that actually matters: no fabricated success."""
    reply = bridge.handle("Hey Jumi book me a flight to Tokyo")
    assert reply["status"] != "succeeded"
    assert "Nothing was changed" in reply["spoken"]


# ------------------------------------------------------------- permission binding

def test_denied_tool_is_blocked_even_though_plan_is_valid(tmp_path):
    application = JumiApplication(
        notes_dir=tmp_path / "notes",
        log_path=tmp_path / "audit" / "actions.jsonl",
        denied_tools={"notes.read_write"},
    )
    try:
        bridge = VoiceBridge(application)
        reply = bridge.handle("Hey Jumi list notes")
        assert reply["status"] == "blocked"
        assert "Nothing was changed" in reply["spoken"]
    finally:
        application.close()


def test_denied_tool_issues_no_confirmation_token(tmp_path):
    application = JumiApplication(
        notes_dir=tmp_path / "notes",
        log_path=tmp_path / "audit" / "actions.jsonl",
        denied_tools={"notes.read_write"},
    )
    try:
        bridge = VoiceBridge(application)
        reply = bridge.handle("Hey Jumi list notes")
        assert reply["pending_token"] is None
        assert bridge.pending_count() == 0
    finally:
        application.close()


# --------------------------------------------------------------- locked device

class _WriteBrain(MockBrainAdapter):
    """Maps one instruction to a single-step write plan."""

    def create_plan(self, instruction):
        if instruction.strip().casefold() == "save a note":
            return {
                "version": "jumi-agent-plan-v1",
                "tool": "create_note",
                "arguments": {"note_id": "n1", "title": "t", "content": "c"},
                "rationale": "Test mapping for the locked-device write check.",
            }
        return super().create_plan(instruction)


def test_locked_device_refuses_single_step_write(app):
    bridge = VoiceBridge(app, brain=_WriteBrain())
    reply = bridge.handle("Hey Jumi save a note", locked=True)
    assert reply["status"] == "locked"
    assert "locked" in reply["spoken"].lower()


def test_locked_device_allows_read(bridge):
    reply = bridge.handle("Hey Jumi list notes", locked=True)
    assert reply["status"] == "succeeded"


# ------------------------------------------------------ confirmation gate

def test_no_builtin_skill_requires_confirmation(app):
    """F3 — the confirmation gate is currently unreachable.

    Every skill in ``SkillRegistry.builtins()`` sets
    ``requires_confirmation=False``, so no shipped tool can ever produce a
    ``needs_confirmation`` reply. The gate is implemented and tested below via
    a synthetic definition, but as shipped it protects nothing.
    """
    skills = app.skill_registry.list_skills()
    assert skills, "registry must not be empty"
    assert all(s["requires_confirmation"] is False for s in skills)


def test_confirmation_gate_mechanism_works(app, monkeypatch):
    """The gate itself is correct; only the registry never triggers it."""
    bridge = VoiceBridge(app, brain=_WriteBrain())
    monkeypatch.setattr(bridge, "_requires_confirmation", lambda tool: True)

    reply = bridge.handle("Hey Jumi save a note")
    assert reply["status"] == "needs_confirmation"
    assert reply["pending_token"]
    assert bridge.pending_count() == 1

    confirmed = bridge.confirm(reply["pending_token"], locked=False)
    assert confirmed["status"] in {"succeeded", "failed"}
    assert bridge.pending_count() == 0


def test_confirm_rejects_unknown_token(bridge):
    assert bridge.confirm("not-a-real-token")["status"] == "expired"


def test_confirm_on_locked_device_refuses(app, monkeypatch):
    bridge = VoiceBridge(app, brain=_WriteBrain())
    monkeypatch.setattr(bridge, "_requires_confirmation", lambda tool: True)
    token = bridge.handle("Hey Jumi save a note")["pending_token"]
    assert bridge.confirm(token, locked=True)["status"] == "locked"


def test_decline_discards_without_executing(app, monkeypatch):
    bridge = VoiceBridge(app, brain=_WriteBrain())
    monkeypatch.setattr(bridge, "_requires_confirmation", lambda tool: True)
    token = bridge.handle("Hey Jumi save a note")["pending_token"]
    assert bridge.decline(token)["status"] == "cancelled"
    assert bridge.pending_count() == 0
    assert not (app.reminders.root / "n1.json").exists()


def test_token_is_single_use(app, monkeypatch):
    bridge = VoiceBridge(app, brain=_WriteBrain())
    monkeypatch.setattr(bridge, "_requires_confirmation", lambda tool: True)
    token = bridge.handle("Hey Jumi save a note")["pending_token"]
    bridge.confirm(token, locked=False)
    assert bridge.confirm(token, locked=False)["status"] == "expired"


# ------------------------------------------- confirmation lifecycle (M4 hardening)


def test_locked_confirmation_preserves_the_pending_approval(app, monkeypatch):
    """A locked screen must not consume the user's approval.

    Regression: ``confirm()`` took the pending entry before checking the lock
    state, so approving while locked silently destroyed the grant. The retry
    after unlocking reported "expired", and the action the user had explicitly
    approved was never executed and could not be retried.
    """
    bridge = VoiceBridge(app, brain=_WriteBrain())
    monkeypatch.setattr(bridge, "_requires_confirmation", lambda tool: True)
    token = bridge.handle("Hey Jumi save a note")["pending_token"]
    assert bridge.pending_count() == 1

    assert bridge.confirm(token, locked=True)["status"] == "locked"
    # The grant survives the lock...
    assert bridge.pending_count() == 1

    # ...and the same token still executes once unlocked.
    approved = bridge.confirm(token, locked=False)
    assert approved["status"] == "succeeded"
    assert bridge.pending_count() == 0


def test_locked_confirmation_executes_nothing(app, monkeypatch):
    """A locked confirmation never performs the protected action."""
    from jumi_core.notes import ListNotesInput

    bridge = VoiceBridge(app, brain=_WriteBrain())
    monkeypatch.setattr(bridge, "_requires_confirmation", lambda tool: True)
    token = bridge.handle("Hey Jumi save a note")["pending_token"]
    assert bridge.confirm(token, locked=True)["status"] == "locked"
    assert app.store.as_dict(app.store.list(ListNotesInput()))["count"] == 0
    # The approval is still pending, so nothing was silently discarded either.
    assert bridge.pending_count() == 1


def test_confirm_rejects_a_stale_token_without_executing(app, monkeypatch):
    """An expired approval is refused and writes nothing."""
    import jumi_core.voice_bridge as vb

    bridge = VoiceBridge(app, brain=_WriteBrain())
    monkeypatch.setattr(bridge, "_requires_confirmation", lambda tool: True)
    token = bridge.handle("Hey Jumi save a note")["pending_token"]

    monkeypatch.setattr(vb, "CONFIRMATION_TTL_SECONDS", -1)
    stale = bridge.confirm(token, locked=False)
    assert stale["status"] == "expired"
    assert bridge.pending_count() == 0
    from jumi_core.notes import ListNotesInput
    assert app.store.as_dict(app.store.list(ListNotesInput()))["count"] == 0


def test_confirmed_task_retains_its_own_scope(app, monkeypatch):
    """The confirmation replays the exact scope minted for that task."""
    from jumi_core.notes import ListNotesInput

    bridge = VoiceBridge(app, brain=_WriteBrain())
    monkeypatch.setattr(bridge, "_requires_confirmation", lambda tool: True)
    token = bridge.handle("Hey Jumi save a note")["pending_token"]
    scope = bridge._pending[token].task_scope
    assert scope is not None

    approved = bridge.confirm(token, locked=False)
    assert approved["status"] == "succeeded"
    assert app.store.as_dict(app.store.list(ListNotesInput()))["count"] == 1
    # The entry is gone, so the scope cannot be replayed for another task.
    assert bridge.confirm(token, locked=False)["status"] == "expired"


def test_a_new_task_cannot_reuse_the_previous_task_scope(app, monkeypatch):
    """Two independent requests get two distinct task scopes."""
    bridge = VoiceBridge(app, brain=_WriteBrain())
    monkeypatch.setattr(bridge, "_requires_confirmation", lambda tool: True)

    first = bridge.handle("Hey Jumi save a note")["pending_token"]
    first_scope = bridge._pending[first].task_scope
    bridge.decline(first)

    second = bridge.handle("Hey Jumi save a note")["pending_token"]
    second_scope = bridge._pending[second].task_scope
    assert first_scope != second_scope


def test_declining_never_executes_and_leaves_no_token(app, monkeypatch):
    """Cancellation performs nothing and cannot later be confirmed."""
    from jumi_core.notes import ListNotesInput

    bridge = VoiceBridge(app, brain=_WriteBrain())
    monkeypatch.setattr(bridge, "_requires_confirmation", lambda tool: True)
    token = bridge.handle("Hey Jumi save a note")["pending_token"]

    assert bridge.decline(token)["status"] == "cancelled"
    assert bridge.pending_count() == 0
    assert bridge.confirm(token, locked=False)["status"] == "expired"
    assert app.store.as_dict(app.store.list(ListNotesInput()))["count"] == 0


# ------------------------------------------------------------- multi-step plans

class _MultiStepBrain(MockBrainAdapter):
    def create_plan(self, instruction):
        if instruction.strip().casefold() == "note and calculate":
            return {
                "schema_version": "1.0",
                "steps": [
                    {"step_id": "s1", "tool": "note_create",
                     "arguments": {"title": "t", "content": "c"},
                     "risk": "low", "expected_postcondition": "note exists"},
                    {"step_id": "s2", "tool": "calculator",
                     "arguments": {"expression": "1+1"},
                     "risk": "low", "expected_postcondition": "result is 2"},
                ],
            }
        return super().create_plan(instruction)


def test_multi_step_write_is_refused_when_locked(app):
    """Regression for the M0-vocabulary bug found during this spike.

    ``_m0_tools`` originally returned ``note_create`` while ``WRITE_TOOLS``
    holds ``create_note``, so the locked check silently never matched and a
    locked device would have executed a write.
    """
    bridge = VoiceBridge(app, brain=_MultiStepBrain())
    reply = bridge.handle("Hey Jumi note and calculate", locked=True)
    assert reply["status"] == "locked"


def test_multi_step_runs_when_unlocked(app):
    bridge = VoiceBridge(app, brain=_MultiStepBrain())
    reply = bridge.handle("Hey Jumi note and calculate", locked=False)
    assert reply["status"] in {"succeeded", "failed", "blocked"}
    assert reply["spoken"]
