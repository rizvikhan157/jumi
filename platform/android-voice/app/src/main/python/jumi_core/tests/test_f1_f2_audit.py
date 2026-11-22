"""F1 and F2 regression tests — audit branch only, no implementation change.

F1: the calculator path never writes to ActionLogger.
F2: an unsupported intent reports 'failed' instead of 'blocked'.

These tests are written to FAIL on the current tree. They are the evidence for
the remediation proposal; they are not a fix.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from jumi_core.agent_runtime import AgentRuntime
from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter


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


def events(app):
    path = Path(app.logger.path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ------------------------------------------------------------------ F1: logging


def test_f1_calculator_success_is_audited(app):
    """A successful calculator run must leave an audit trail.

    Currently FAILS: _run_calculator calls LocalAgentContract.execute/verify
    directly, bypassing LocalAgentContract.run(), which is the only place the
    calculator path records anything. The audit file is never created.
    """
    runtime = AgentRuntime(MockBrainAdapter(), app)
    result = runtime.run("calculate 2+2")
    assert result.status == "succeeded"
    assert Path(app.logger.path).exists(), (
        "no audit file was created for a successful calculator run"
    )
    assert events(app), "the audit log is empty after a successful calculator run"


def test_f1_calculator_failure_is_audited(app):
    """A failed calculator run must also be audited."""
    runtime = AgentRuntime(MockBrainAdapter(), app)
    runtime.run("calculate 2+")
    assert Path(app.logger.path).exists(), (
        "no audit file was created for a failed calculator run"
    )


def test_f1_note_path_is_audited_for_contrast(app):
    """Control: the note path does log, which is what makes F1 a hole."""
    runtime = AgentRuntime(MockBrainAdapter(), app)
    runtime.run("list notes")
    assert Path(app.logger.path).exists()
    assert events(app), "the note path produced no audit events"


def test_f1_audit_never_leaks_user_payload(app):
    """Whatever is logged must not contain the raw instruction or note content."""
    runtime = AgentRuntime(MockBrainAdapter(), app)
    runtime.run("calculate 2+2")
    runtime.run("list notes")
    raw = Path(app.logger.path).read_text(encoding="utf-8") if Path(app.logger.path).exists() else ""
    assert "2+2" not in raw, "the raw expression leaked into the audit log"
    assert "calculate 2+2" not in raw, "the raw instruction leaked into the audit log"


# ------------------------------------------------------- F2: status semantics


def test_f2_unsupported_intent_reports_blocked_not_failed(app):
    """An unsupported intent is a policy refusal, not a crash.

    Currently FAILS: MockBrainAdapter emits tool '<unsupported-operation>',
    which fails plan schema validation and surfaces as 'failed'.
    """
    runtime = AgentRuntime(MockBrainAdapter(), app)
    result = runtime.run("what is the weather in Dhaka")
    assert result.status == "blocked", (
        f"unsupported intent reported {result.status!r}; "
        "a refusal must not be indistinguishable from a malfunction"
    )


def test_f2_unsupported_intent_has_no_side_effect(app):
    runtime = AgentRuntime(MockBrainAdapter(), app)
    runtime.run("what is the weather in Dhaka")
    notes = Path(app.store.directory).glob("*.json") if hasattr(app.store, "directory") else []
    assert list(notes) == []


def test_f2_denied_tool_reports_blocked(app):
    """Control: a denied tool already reports 'blocked' correctly."""
    app.denied_tools.add("notes.read_write")
    runtime = AgentRuntime(MockBrainAdapter(), app)
    result = runtime.run("list notes")
    assert result.status == "blocked"


def test_f2_status_vocabulary_is_distinguishable(app):
    """blocked, failed and succeeded must be three distinct outcomes."""
    runtime = AgentRuntime(MockBrainAdapter(), app)
    ok = runtime.run("calculate 2+2")
    unsupported = runtime.run("what is the weather in Dhaka")
    app.denied_tools.add("notes.read_write")
    denied = runtime.run("list notes")
    assert ok.status == "succeeded"
    assert denied.status == "blocked"
    assert unsupported.status == "blocked", (
        f"unsupported={unsupported.status!r} is not distinguishable from a failure"
    )
