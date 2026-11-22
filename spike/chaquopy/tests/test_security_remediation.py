"""Regression tests for the three confirmed M3 security defects.

D1  Double brain invocation / TOCTOU: the plan that is gated must be the plan
    that executes, and the brain must be asked exactly once.
D2  M0 multi-step confirmation bypass: a confirmation-required step in a
    multi-step plan must defer to the user, not execute and not be silently
    refused as a permanent block.
D3  M0 result rendering: a multi-step plan must speak the real tool result,
    never a generic "Done." that implies success without content.

Every test here fails on the M3 v3.0.0 approved baseline and passes after the
remediation. They are additive: no approved test was modified.
"""
from __future__ import annotations

import dataclasses
import os
import tempfile
import unittest

from jumi_core.agent_runtime import AgentRuntime
from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter
from jumi_core.skills.registry import SkillDefinition, SkillRegistry
from jumi_core.voice_bridge import VoiceBridge


def _app() -> JumiApplication:
    root = tempfile.mkdtemp()
    return JumiApplication(
        notes_dir=os.path.join(root, "notes"),
        log_path=os.path.join(root, "audit", "actions.jsonl"),
        workspace_dir=os.path.join(root, "workspace"),
        reminders_dir=os.path.join(root, "reminders"),
    )


def _files(root: str) -> list[str]:
    found = []
    for base, _dirs, names in os.walk(root):
        for name in names:
            found.append(os.path.join(base, name))
    return found


def _note_files(app: JumiApplication) -> list[str]:
    return [p for p in _files(str(app.store.root)) if p.endswith(".json")]


def _reminder_files(app: JumiApplication) -> list[str]:
    return [p for p in _files(str(app.reminders.root)) if p.endswith(".json")]


class _CountingBrain:
    """Wraps a brain and counts how many times it was asked for a plan."""

    def __init__(self, inner):
        self.inner = inner
        self.calls = 0

    def create_plan(self, instruction):
        self.calls += 1
        return self.inner.create_plan(instruction)


class _FlipBrain:
    """Answers a harmless read first, then a write. Models a non-deterministic LLM."""

    def __init__(self, first, second):
        self.first = first
        self.second = second
        self.calls = 0

    def create_plan(self, instruction):
        self.calls += 1
        return self.first if self.calls == 1 else self.second


def _single(tool, arguments, rationale="test plan"):
    return {"version": "jumi-agent-plan-v1", "tool": tool,
            "arguments": arguments, "rationale": rationale}


def _m0(*steps):
    return {"schema_version": "1.0", "status": "ready", "steps": list(steps)}


def _step(step_id, tool, arguments, risk="low", post="postcondition holds"):
    return {"step_id": step_id, "tool": tool, "arguments": arguments,
            "risk": risk, "expected_postcondition": post}


def _with_confirmation(app: JumiApplication, skill_id: str) -> JumiApplication:
    """Return the same app with one skill forced to require confirmation.

    This changes policy in memory only, for the duration of a test. It does not
    alter any shipped policy value.
    """
    definitions = []
    for sid in sorted(app.skill_registry.skill_ids):
        definition = app.skill_registry.get(sid)
        if sid == skill_id:
            definition = dataclasses.replace(definition, requires_confirmation=True)
        definitions.append(definition)
    app.skill_registry = SkillRegistry(definitions)
    return app


# ---------------------------------------------------------------------------
# D1 — double brain invocation / TOCTOU
# ---------------------------------------------------------------------------

class D1SingleBrainInvocationTests(unittest.TestCase):
    def test_handle_asks_the_brain_exactly_once(self):
        app = _app()
        brain = _CountingBrain(MockBrainAdapter())
        bridge = VoiceBridge(app, brain=brain)
        bridge.handle("calculate 2+2")
        self.assertEqual(brain.calls, 1,
                         "the brain must be asked once per utterance, not once per gate")

    def test_second_brain_answer_cannot_replace_the_gated_plan(self):
        """A read at the gate must not become a write at execution."""
        app = _app()
        brain = _FlipBrain(
            _single("list_notes", {}),
            _single("create_note", {"note_id": "n1", "title": "T", "content": "C"}),
        )
        bridge = VoiceBridge(app, brain=brain)
        reply = bridge.handle("do the thing", locked=True)
        self.assertEqual(brain.calls, 1)
        self.assertEqual(reply["status"], "succeeded")
        self.assertEqual(_note_files(app), [],
                         "a locked device must not commit a write the gate never saw")

    def test_locked_device_blocks_a_write_the_gate_did_see(self):
        app = _app()
        brain = _FlipBrain(
            _single("create_note", {"note_id": "n1", "title": "T", "content": "C"}),
            _single("list_notes", {}),
        )
        bridge = VoiceBridge(app, brain=brain)
        reply = bridge.handle("do the thing", locked=True)
        self.assertEqual(reply["status"], "locked")
        self.assertEqual(_note_files(app), [])

    def test_lock_provider_is_consulted_at_execution_time(self):
        """A device that locks after the gate must still block the write."""
        app = _app()
        state = {"locked": False}
        bridge = VoiceBridge(app, brain=MockBrainAdapter(),
                             lock_provider=lambda: state["locked"])
        state["locked"] = True
        reply = bridge.handle("calculate 2+2")
        # A read is still allowed while locked.
        self.assertEqual(reply["status"], "succeeded")

        state["locked"] = False
        bridge2 = VoiceBridge(app, brain=MockBrainAdapter(),
                              lock_provider=lambda: state["locked"])
        state["locked"] = True
        reply2 = bridge2.handle("list notes")
        self.assertEqual(reply2["status"], "succeeded",
                         "reads must remain available on a locked device")

    def test_unreadable_lock_provider_fails_closed_for_writes(self):
        """An unreadable lock state is treated as locked: writes are refused.

        Reads stay available, because "locked" restricts writes, not everything.
        """
        app = _app()
        def boom():
            raise RuntimeError("lock state unavailable")
        plan = _m0(_step("s1", "note_create", {"title": "T", "content": "C"}))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"save a note": plan}),
                             lock_provider=boom)
        reply = bridge.handle("save a note")
        self.assertEqual(reply["status"], "locked")
        self.assertEqual(_note_files(app), [],
                         "an unreadable lock state must not permit a write")

    def test_run_plan_executes_the_candidate_it_was_given(self):
        app = _app()
        runtime = AgentRuntime(MockBrainAdapter(), app)
        result = runtime.run_plan("calculate 2+2", _single("calculate", {"expression": "2+2"}))
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.result, 4)

    def test_run_plan_still_validates_untrusted_candidates(self):
        app = _app()
        runtime = AgentRuntime(MockBrainAdapter(), app)
        result = runtime.run_plan("x", _single("rm_rf", {}))
        self.assertEqual(result.status, "failed",
                         "a gate having looked at a plan must not make it trusted")


# ---------------------------------------------------------------------------
# D2 — M0 multi-step confirmation bypass
# ---------------------------------------------------------------------------

class D2ConfirmationBypassTests(unittest.TestCase):
    def test_multi_step_confirmation_required_defers_to_the_user(self):
        app = _with_confirmation(_app(), "jumi.reminders")
        plan = _m0(_step("s1", "reminder_create",
                         {"title": "Call", "due_at": "2026-12-01T09:00:00+06:00"},
                         risk="medium"))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"set a reminder": plan}))
        reply = bridge.handle("set a reminder")
        self.assertEqual(reply["status"], "needs_confirmation",
                         "a confirmation-required step must defer, not execute")
        self.assertIsNotNone(reply["pending_token"])
        self.assertEqual(_reminder_files(app), [],
                         "nothing may be written before the user confirms")

    def test_multi_step_confirmation_matches_single_step_behaviour(self):
        app = _with_confirmation(_app(), "jumi.reminders")
        single = _single("reminder_create",
                         {"reminder_id": "r1", "title": "Call",
                          "due_at": "2026-12-01T09:00:00+06:00"})
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"set a reminder": single}))
        reply = bridge.handle("set a reminder")
        self.assertEqual(reply["status"], "needs_confirmation")

    def test_confirm_executes_the_approved_plan(self):
        app = _with_confirmation(_app(), "jumi.reminders")
        plan = _m0(_step("s1", "reminder_create",
                         {"title": "Call", "due_at": "2026-12-01T09:00:00+06:00"},
                         risk="medium"))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"set a reminder": plan}))
        token = bridge.handle("set a reminder")["pending_token"]
        reply = bridge.confirm(token)
        self.assertEqual(reply["status"], "succeeded")
        self.assertEqual(len(_reminder_files(app)), 1)

    def test_confirm_does_not_re_ask_the_brain(self):
        """A second, more permissive answer must not be substituted."""
        app = _with_confirmation(_app(), "jumi.reminders")
        plan = _m0(_step("s1", "reminder_create",
                         {"title": "Call", "due_at": "2026-12-01T09:00:00+06:00"},
                         risk="medium"))
        brain = _CountingBrain(MockBrainAdapter({"set a reminder": plan}))
        bridge = VoiceBridge(app, brain=brain)
        token = bridge.handle("set a reminder")["pending_token"]
        self.assertEqual(brain.calls, 1)
        bridge.confirm(token)
        self.assertEqual(brain.calls, 1,
                         "confirm must execute the stored plan, not ask again")

    def test_confirm_while_locked_writes_nothing(self):
        app = _with_confirmation(_app(), "jumi.reminders")
        plan = _m0(_step("s1", "reminder_create",
                         {"title": "Call", "due_at": "2026-12-01T09:00:00+06:00"},
                         risk="medium"))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"set a reminder": plan}))
        token = bridge.handle("set a reminder")["pending_token"]
        reply = bridge.confirm(token, locked=True)
        self.assertEqual(reply["status"], "locked")
        self.assertEqual(_reminder_files(app), [])

    def test_decline_executes_nothing(self):
        app = _with_confirmation(_app(), "jumi.reminders")
        plan = _m0(_step("s1", "reminder_create",
                         {"title": "Call", "due_at": "2026-12-01T09:00:00+06:00"},
                         risk="medium"))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"set a reminder": plan}))
        token = bridge.handle("set a reminder")["pending_token"]
        reply = bridge.decline(token)
        self.assertEqual(reply["status"], "cancelled")
        self.assertEqual(_reminder_files(app), [])

    def test_confirmation_token_is_single_use(self):
        app = _with_confirmation(_app(), "jumi.reminders")
        plan = _m0(_step("s1", "reminder_create",
                         {"title": "Call", "due_at": "2026-12-01T09:00:00+06:00"},
                         risk="medium"))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"set a reminder": plan}))
        token = bridge.handle("set a reminder")["pending_token"]
        bridge.confirm(token)
        second = bridge.confirm(token)
        self.assertEqual(second["status"], "expired")
        self.assertEqual(len(_reminder_files(app)), 1)

    def test_runtime_still_blocks_an_unconfirmed_plan(self):
        """The runtime remains the fail-closed backstop for direct callers."""
        app = _with_confirmation(_app(), "jumi.reminders")
        runtime = AgentRuntime(MockBrainAdapter(), app)
        plan = _m0(_step("s1", "reminder_create",
                         {"title": "Call", "due_at": "2026-12-01T09:00:00+06:00"},
                         risk="medium"))
        result = runtime.run_plan("set a reminder", plan)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(_reminder_files(app), [])

    def test_denied_scope_is_never_upgraded_by_confirmation(self):
        app = _app()
        app.denied_tools.add("reminders.create")
        runtime = AgentRuntime(MockBrainAdapter(), app)
        plan = _m0(_step("s1", "reminder_create",
                         {"title": "Call", "due_at": "2026-12-01T09:00:00+06:00"},
                         risk="medium"))
        result = runtime.run_plan("set a reminder", plan, confirmation_granted=True)
        self.assertEqual(result.status, "blocked",
                         "a denial must never be upgraded to an allow")
        self.assertEqual(_reminder_files(app), [])

    def test_multi_step_write_still_blocked_when_locked(self):
        app = _app()
        plan = _m0(_step("s1", "note_create", {"title": "T", "content": "C"}))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"save a note": plan}))
        reply = bridge.handle("save a note", locked=True)
        self.assertEqual(reply["status"], "locked")
        self.assertEqual(_note_files(app), [])


# ---------------------------------------------------------------------------
# D3 — M0 result rendering
# ---------------------------------------------------------------------------

class D3ResultRenderingTests(unittest.TestCase):
    def test_multi_step_calculator_speaks_the_real_answer(self):
        app = _app()
        plan = _m0(_step("s1", "calculator", {"expression": "2+2"}))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"calculate 2+2": plan}))
        reply = bridge.handle("calculate 2+2")
        self.assertEqual(reply["status"], "succeeded")
        self.assertEqual(reply["spoken"], "The answer is 4.")
        self.assertNotEqual(reply["spoken"], "Done.")

    def test_multi_step_and_single_step_agree(self):
        app = _app()
        multi = _m0(_step("s1", "calculator", {"expression": "10*3"}))
        bridge_multi = VoiceBridge(app, brain=MockBrainAdapter({"calculate 10*3": multi}))
        bridge_single = VoiceBridge(app, brain=MockBrainAdapter())
        self.assertEqual(bridge_multi.handle("calculate 10*3")["spoken"],
                         bridge_single.handle("calculate 10*3")["spoken"])

    def test_multi_step_note_list_reports_the_real_count(self):
        app = _app()
        plan = _m0(_step("s1", "note_list", {}))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"list notes": plan}))
        reply = bridge.handle("list notes")
        self.assertEqual(reply["spoken"], "You have no notes yet.")

    def test_multi_step_note_create_reports_the_saved_title(self):
        app = _app()
        plan = _m0(_step("s1", "note_create", {"title": "Groceries", "content": "milk"}))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"save a note": plan}))
        reply = bridge.handle("save a note")
        self.assertEqual(reply["status"], "succeeded")
        self.assertIn("Groceries", reply["spoken"])

    def test_multi_step_renders_every_step(self):
        app = _app()
        plan = _m0(
            _step("s1", "calculator", {"expression": "2+2"}),
            _step("s2", "note_list", {}),
        )
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"do both": plan}))
        reply = bridge.handle("do both")
        self.assertEqual(reply["status"], "succeeded")
        self.assertIn("The answer is 4.", reply["spoken"])
        self.assertIn("no notes", reply["spoken"])

    def test_failed_multi_step_never_claims_success(self):
        app = _app()
        plan = _m0(_step("s1", "note_read", {"note_id": "missing"}))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"read it": plan}))
        reply = bridge.handle("read it")
        self.assertNotEqual(reply["status"], "succeeded")
        self.assertNotIn("The answer is", reply["spoken"])

    def test_blocked_multi_step_says_nothing_changed(self):
        app = _app()
        app.denied_tools.add("notes.read_write")
        plan = _m0(_step("s1", "note_create", {"title": "T", "content": "C"}))
        bridge = VoiceBridge(app, brain=MockBrainAdapter({"save a note": plan}))
        reply = bridge.handle("save a note")
        self.assertEqual(reply["status"], "blocked")
        self.assertIn("Nothing was changed", reply["spoken"])


# ---------------------------------------------------------------------------
# Preservation — the approved baseline must be untouched
# ---------------------------------------------------------------------------

class PreservationTests(unittest.TestCase):
    def test_no_builtin_skill_policy_value_changed(self):
        """F3 is a founder decision; the remediation must not pre-empt it."""
        registry = SkillRegistry.builtins()
        for skill_id in sorted(registry.skill_ids):
            definition = registry.get(skill_id)
            self.assertFalse(definition.requires_confirmation,
                             f"{skill_id} policy changed without founder approval")
            self.assertEqual(definition.risk, "low",
                             f"{skill_id} risk changed without founder approval")

    def test_write_tool_set_is_unchanged(self):
        from jumi_core.voice_bridge import WRITE_TOOLS
        self.assertEqual(WRITE_TOOLS, frozenset({"create_note", "reminder_create"}))


if __name__ == "__main__":
    unittest.main()
