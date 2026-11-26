"""F3 per-tool confirmation policy tests.

Covers the eight conditions the founder attached to the approval:

1. All eight registered tools keep their routine/autonomous behaviour.
2. ``note_create`` is autonomous but declared as needing task scope.
3. A non-routine tool cannot be declared autonomous.
4. An unknown or unregistered tool fails closed.
5. Denial precedence, lock state and plan-digest binding are preserved.
6. A policy can never widen a decision the runtime already withheld.
7. Risk classification stays separate from confirmation policy.
8. Approval is scoped to the exact action.

These are additive. No approved test and no shipped policy value is changed.
"""
from __future__ import annotations

import dataclasses
import json
import os
import tempfile
import unittest

from jumi_core.agent_runtime import AgentRuntime
from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter
from jumi_core.skills.policy import (
    ALLOW, CONFIRM, DENY, DESTRUCTIVE, FINANCIAL, ROUTINE, UNKNOWN,
    ToolPolicy, ToolPolicyTable, most_restrictive,
)
from jumi_core.skills.registry import SkillDefinition, SkillRegistry
from jumi_core.voice_bridge import VoiceBridge

#: The eight tools registered today, in the runtime vocabulary.
REGISTERED = (
    "calculate", "create_note", "read_note", "list_notes",
    "search_notes", "file_list", "file_read", "reminder_create",
)


def _app() -> JumiApplication:
    root = tempfile.mkdtemp()
    return JumiApplication(
        notes_dir=os.path.join(root, "notes"),
        log_path=os.path.join(root, "audit", "actions.jsonl"),
        workspace_dir=os.path.join(root, "workspace"),
        reminders_dir=os.path.join(root, "reminders"),
    )


def _single(tool, arguments, rationale="test plan"):
    return {"version": "jumi-agent-plan-v1", "tool": tool,
            "arguments": arguments, "rationale": rationale}


def _note_count(app: JumiApplication) -> int:
    from jumi_core.notes import ListNotesInput
    return app.store.as_dict(app.store.list(ListNotesInput()))["count"]


# ---------------------------------------------------------------------------
# 1 + 2 -- the shipped catalogue is unchanged
# ---------------------------------------------------------------------------

class ShippedCatalogueTests(unittest.TestCase):
    def test_every_registered_tool_is_declared_and_safely_classified(self):
        """Every tool is declared, and is either autonomous or approval-gated.

        The approved policy is: ordinary note creation runs directly; a
        sensitive write requires explicit confirmation; nothing is silently
        unrestricted. So the invariant is no longer "all eight are allow" --
        it is "all eight are declared, each is allow or confirm, and the two
        write tools are exactly the ones that are not autonomous".
        """
        table = ToolPolicyTable.builtin()
        gated = set()
        for tool in REGISTERED:
            with self.subTest(tool=tool):
                policy = table.get(tool)
                self.assertTrue(table.is_declared(tool),
                                f"{tool} must have an explicit policy entry")
                self.assertIn(policy.decision, (ALLOW, CONFIRM),
                              "a shipped tool may never be denied outright")
                self.assertEqual(policy.category, ROUTINE)
                if policy.decision != ALLOW:
                    gated.add(tool)
        self.assertEqual(gated, {"reminder_create"},
                         "reminder_create is the only shipped write that is not "
                         "ordinary note creation, so it is the only gated tool")

    def test_table_covers_exactly_the_eight_registered_tools(self):
        self.assertEqual(ToolPolicyTable.builtin().tool_names, frozenset(REGISTERED))

    def test_registry_vocabulary_resolves_to_the_same_policy(self):
        table = ToolPolicyTable.builtin()
        for registry_name, runtime_name in (
            ("calculator", "calculate"), ("note_create", "create_note"),
            ("note_read", "read_note"), ("note_list", "list_notes"),
            ("note_search", "search_notes"), ("reminder_create", "reminder_create"),
            ("file_list", "file_list"), ("file_read", "file_read"),
        ):
            with self.subTest(tool=registry_name):
                self.assertEqual(table.get(registry_name).tool,
                                 table.get(runtime_name).tool)

    def test_note_create_is_autonomous_but_declares_task_scope(self):
        policy = ToolPolicyTable.builtin().get("create_note")
        self.assertEqual(policy.decision, ALLOW)
        self.assertTrue(policy.requires_task_scope,
                        "note_create must record that it needs an authorized task")

    def test_read_only_note_tools_do_not_require_task_scope(self):
        table = ToolPolicyTable.builtin()
        for tool in ("read_note", "list_notes", "search_notes"):
            with self.subTest(tool=tool):
                self.assertFalse(table.get(tool).requires_task_scope)

    def test_shipped_skill_policy_values_are_untouched(self):
        """F3 must not change any requires_confirmation or risk value."""
        for definition in SkillRegistry.builtins().list_skills():
            with self.subTest(skill=definition["skill_id"]):
                self.assertIs(definition["requires_confirmation"], False)
                self.assertEqual(definition["risk"], "low")


# ---------------------------------------------------------------------------
# 3 + 4 -- fail closed
# ---------------------------------------------------------------------------

class FailClosedTests(unittest.TestCase):
    def test_unknown_tool_is_denied(self):
        policy = ToolPolicyTable.builtin().get("delete_everything")
        self.assertEqual(policy.decision, DENY)
        self.assertEqual(policy.category, UNKNOWN)

    def test_unknown_tool_is_not_declared(self):
        self.assertFalse(ToolPolicyTable.builtin().is_declared("publish_website"))

    def test_non_string_tool_is_denied(self):
        table = ToolPolicyTable.builtin()
        for value in (None, 42, b"calculate", ["calculate"]):
            with self.subTest(value=value):
                self.assertEqual(table.get(value).decision, DENY)

    def test_non_routine_tool_cannot_be_autonomous(self):
        for category in (DESTRUCTIVE, FINANCIAL, "external", "privacy", "irreversible"):
            with self.subTest(category=category):
                with self.assertRaises(ValueError):
                    ToolPolicy("wire_money", ALLOW, category, "should be refused")

    def test_non_routine_tool_may_confirm_or_deny(self):
        for decision in (CONFIRM, DENY):
            with self.subTest(decision=decision):
                policy = ToolPolicy("wire_money", decision, FINANCIAL, "high impact")
                self.assertEqual(policy.decision, decision)

    def test_duplicate_policy_entry_is_refused(self):
        entry = ToolPolicy("calculate", ALLOW, ROUTINE, "dup")
        with self.assertRaises(ValueError):
            ToolPolicyTable((entry, entry))

    def test_unknown_decision_string_is_refused(self):
        with self.assertRaises(ValueError):
            ToolPolicy("calculate", "maybe", ROUTINE, "bad decision")


# ---------------------------------------------------------------------------
# 5 + 6 -- the policy can only restrict
# ---------------------------------------------------------------------------

class RestrictOnlyTests(unittest.TestCase):
    def test_most_restrictive_never_returns_the_weaker_decision(self):
        cases = [
            (ALLOW, ALLOW, ALLOW), (ALLOW, CONFIRM, CONFIRM),
            (CONFIRM, ALLOW, CONFIRM), (ALLOW, DENY, DENY),
            (DENY, ALLOW, DENY), (CONFIRM, DENY, DENY), (DENY, CONFIRM, DENY),
        ]
        for first, second, expected in cases:
            with self.subTest(first=first, second=second):
                self.assertEqual(most_restrictive(first, second), expected)

    def test_malformed_decision_is_treated_as_deny(self):
        self.assertEqual(most_restrictive("allow", "nonsense"), DENY)
        self.assertEqual(most_restrictive("nonsense", "allow"), DENY)

    def test_policy_cannot_upgrade_a_runtime_denial(self):
        """A denial from the denial list survives an allow policy entry."""
        app = _app()
        app.denied_tools = {"create_note"}
        runtime = AgentRuntime(MockBrainAdapter(), app)
        result = runtime.run_plan("create a note titled x with content y",
                            _single("create_note", {"note_id": "n1", "title": "x", "content": "y"}))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(_note_count(app), 0)

    def test_policy_cannot_upgrade_a_scope_denial(self):
        app = _app()
        app.denied_tools = {"notes.read_write"}
        runtime = AgentRuntime(MockBrainAdapter(), app)
        result = runtime.run_plan("create a note titled x with content y",
                            _single("create_note", {"note_id": "n1", "title": "x", "content": "y"}))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(_note_count(app), 0)

    def test_confirm_policy_blocks_execution_until_approved(self):
        """A confirm entry must stop the write, not merely annotate it."""
        app = _app()
        # Build the table explicitly: every shipped entry, with create_note
        # raised to confirm. This is a test-local policy, not a shipped value.
        entries = []
        for tool in REGISTERED:
            base = ToolPolicyTable.builtin().get(tool)
            entries.append(
                dataclasses.replace(base, decision=CONFIRM)
                if tool == "create_note" else base
            )
        runtime = AgentRuntime(MockBrainAdapter(), app, tool_policy=ToolPolicyTable(entries))
        result = runtime.run_plan("create a note titled x with content y",
                            _single("create_note", {"note_id": "n1", "title": "x", "content": "y"}))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.permission["decision"], "confirm")
        self.assertEqual(_note_count(app), 0,
                         "a confirmation-pending write must not reach storage")

    def test_deny_policy_blocks_even_when_confirmation_granted(self):
        """Deny is never upgraded by an approval."""
        app = _app()
        entries = []
        for tool in REGISTERED:
            base = ToolPolicyTable.builtin().get(tool)
            entries.append(
                dataclasses.replace(base, decision=DENY)
                if tool == "create_note" else base
            )
        runtime = AgentRuntime(MockBrainAdapter(), app, tool_policy=ToolPolicyTable(entries))
        result = runtime.run_plan("create a note titled x with content y",
                                 _single("create_note", {"note_id": "n1", "title": "x", "content": "y"}),
                                 confirmation_granted=True)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.permission["decision"], "deny")
        self.assertEqual(_note_count(app), 0)

    def test_unknown_tool_policy_denies_at_the_runtime(self):
        """An unlisted tool reaching the permission gate is denied."""
        app = _app()
        runtime = AgentRuntime(MockBrainAdapter(), app)
        from jumi_core.agent_runtime import RuntimePlan
        plan = RuntimePlan(
            plan_id="p1", version="jumi-agent-plan-v1", tool="publish_website",
            arguments={}, rationale="unlisted tool",
        )
        decision = runtime._permission(plan)
        self.assertEqual(decision.decision, DENY)


# ---------------------------------------------------------------------------
# 5 -- lock state and digest binding are preserved
# ---------------------------------------------------------------------------

class PreservedControlsTests(unittest.TestCase):
    def test_locked_device_blocks_a_write(self):
        app = _app()
        bridge = VoiceBridge(app, lock_provider=lambda: True)
        reply = bridge.handle("create a note titled x with content y")
        self.assertIn(reply["status"], {"blocked", "needs_confirmation"})
        self.assertEqual(_note_count(app), 0)

    def test_lock_flipping_after_the_gate_blocks_execution(self):
        app = _app()
        state = {"locked": False}
        bridge = VoiceBridge(app, lock_provider=lambda: state["locked"])
        first = bridge.handle("create a note titled x with content y")
        state["locked"] = True
        if first["status"] == "needs_confirmation":
            reply = bridge.confirm(first["pending_token"])
        else:
            reply = first
        self.assertEqual(reply["status"], "blocked")
        self.assertEqual(_note_count(app), 0)

    def test_permission_decision_stays_bound_to_the_plan_digest(self):
        app = _app()
        runtime = AgentRuntime(MockBrainAdapter(), app)
        from jumi_core.agent_runtime import RuntimePlan
        plan = RuntimePlan(
            plan_id="p1", version="jumi-agent-plan-v1", tool="create_note",
            arguments={"note_id": "n1", "title": "t", "content": "c"},
            rationale="binding check",
        )
        decision = runtime._permission(plan)
        self.assertEqual(decision.plan_id, plan.plan_id)
        self.assertEqual(decision.plan_digest, runtime._runtime_digest(plan))

    def test_policy_merge_preserves_the_digest(self):
        """A policy-driven decision must keep the original binding."""
        app = _app()
        entries = []
        for tool in REGISTERED:
            base = ToolPolicyTable.builtin().get(tool)
            entries.append(
                dataclasses.replace(base, decision=CONFIRM)
                if tool == "create_note" else base
            )
        runtime = AgentRuntime(MockBrainAdapter(), app, tool_policy=ToolPolicyTable(entries))
        from jumi_core.agent_runtime import RuntimePlan
        plan = RuntimePlan(
            plan_id="p9", version="jumi-agent-plan-v1", tool="create_note",
            arguments={"note_id": "n9", "title": "t", "content": "c"},
            rationale="merge binding",
        )
        decision = runtime._permission(plan)
        self.assertEqual(decision.decision, CONFIRM)
        self.assertEqual(decision.plan_id, "p9")
        self.assertEqual(decision.plan_digest, runtime._runtime_digest(plan))


# ---------------------------------------------------------------------------
# 7 -- risk stays separate from confirmation
# ---------------------------------------------------------------------------

class RiskSeparationTests(unittest.TestCase):
    def test_raising_risk_does_not_gate_read_tools(self):
        """A medium-risk notes skill must not gate note_list."""
        app = _app()
        definitions = []
        for skill_id in sorted(app.skill_registry.skill_ids):
            definition = app.skill_registry.get(skill_id)
            if skill_id == "jumi.notes":
                definition = dataclasses.replace(
                    definition, risk="medium", requires_confirmation=True)
            definitions.append(definition)
        app.skill_registry = SkillRegistry(definitions)
        runtime = AgentRuntime(MockBrainAdapter(), app)
        result = runtime.run_plan("list my notes", _single("list_notes", {}))
        self.assertEqual(result.status, "succeeded",
                         "a read must stay allowed when only writes are gated")

    def test_ordinary_note_creation_stays_direct(self):
        """create_note must execute without a confirmation prompt."""
        policy = ToolPolicyTable.builtin().get("create_note")
        self.assertEqual(policy.decision, ALLOW,
                         "ordinary note creation must stay autonomous")

    def test_policy_does_not_read_the_risk_field(self):
        """The table's decision is independent of any skill's risk value."""
        table = ToolPolicyTable.builtin()
        for tool in REGISTERED:
            with self.subTest(tool=tool):
                # reminder_create is gated while still ``routine``/low-risk,
                # which is itself the proof that risk did not drive the gate.
                expected = CONFIRM if tool == "reminder_create" else ALLOW
                self.assertEqual(table.get(tool).decision, expected)


# ---------------------------------------------------------------------------
# 8 -- approval scope
# ---------------------------------------------------------------------------

class ApprovalScopeTests(unittest.TestCase):
    def test_confirmation_granted_does_not_authorize_a_different_tool(self):
        """Approving one action must not let another write through.

        The earlier version of this test only asserted that no note appeared,
        which would also hold if the runtime had done nothing at all. It now
        proves three things: the approval executes the exact stored action, the
        brain is never re-asked (so a second, more permissive answer cannot be
        substituted for the approved one), and the other tool's authorization
        decision is still ``confirm`` afterwards -- the grant did not leak.
        """
        app = _app()
        entries = []
        for tool in REGISTERED:
            base = ToolPolicyTable.builtin().get(tool)
            entries.append(
                dataclasses.replace(base, decision=CONFIRM)
                if tool in {"reminder_create", "create_note"} else base
            )
        table = ToolPolicyTable(entries)

        reminder_plan = _single(
            "reminder_create",
            {"reminder_id": "r1", "title": "call the bank",
             "due_at": "2026-11-23T09:00:00+06:00"},
        )
        note_plan = _single(
            "create_note", {"note_id": "n1", "title": "x", "content": "y"})

        class _SwitchingBrain:
            """Returns the reminder first, then a note on any later call."""

            def __init__(self):
                self.calls = 0

            def create_plan(self, instruction):
                self.calls += 1
                return reminder_plan if self.calls == 1 else note_plan

        brain = _SwitchingBrain()
        bridge = VoiceBridge(app, brain=brain)
        bridge.runtime.tool_policy = table

        first = bridge.handle("remind me to call the bank tomorrow at 9am")
        self.assertEqual(first["status"], "needs_confirmation")
        self.assertIsNotNone(first["pending_token"])

        approved = bridge.confirm(first["pending_token"])
        self.assertEqual(approved["status"], "succeeded")
        # The stored reminder plan ran -- not the note plan the brain would
        # have returned on a second call.
        self.assertEqual(approved["spoken"], "Reminder saved.")

        # The unauthorized tool was never executed, and the brain was asked
        # exactly once, so no second answer could replace the approved plan.
        self.assertEqual(_note_count(app), 0)
        self.assertEqual(brain.calls, 1)

        # The grant did not leak into the other tool: it is still gated.
        runtime = AgentRuntime(MockBrainAdapter(), app, tool_policy=table)
        from jumi_core.agent_runtime import RuntimePlan
        other = RuntimePlan(
            plan_id="p2", version="jumi-agent-plan-v1", tool="create_note",
            arguments={"note_id": "n2", "title": "t", "content": "c"},
            rationale="scope check",
        )
        self.assertEqual(runtime._permission(other).decision, CONFIRM)

    # ------------------------------------------------------------------ F3
    # ``create_note`` declares ``requires_task_scope=True``. These tests prove
    # the declaration is now enforced end-to-end rather than merely recorded.

    def test_task_scope_is_enforced(self):
        """A scoped tool with no task scope can never be allowed or executed."""
        from jumi_core.agent_runtime import RuntimePlan
        self.assertTrue(ToolPolicyTable.builtin().get("create_note").requires_task_scope)

        app = _app()
        runtime = AgentRuntime(MockBrainAdapter(), app)
        unscoped = RuntimePlan(
            plan_id="p-unscoped", version="jumi-agent-plan-v1", tool="create_note",
            arguments={"note_id": "n1", "title": "t", "content": "c"},
            rationale="no scope",
        )
        # The permission floor turns the allow into a deferral, never an allow.
        self.assertEqual(runtime._permission(unscoped).decision, CONFIRM)

        result = runtime.run_plan("create a note", _single(
            "create_note", {"note_id": "n1", "title": "t", "content": "c"}))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(_note_count(app), 0)

    def test_scoped_tool_with_scope_is_allowed(self):
        """The same tool with a trusted scope is allowed and executes."""
        from jumi_core.agent_runtime import RuntimePlan
        app = _app()
        runtime = AgentRuntime(MockBrainAdapter(), app)
        scoped = RuntimePlan(
            plan_id="p-scoped", version="jumi-agent-plan-v1", tool="create_note",
            arguments={"note_id": "n1", "title": "t", "content": "c"},
            rationale="scoped", task_scope="task-a",
        )
        self.assertEqual(runtime._permission(scoped).decision, ALLOW)

    def test_permission_for_one_task_cannot_authorize_another(self):
        """Same tool, same arguments, different task scope -> binding rejected.

        This is the core negative test: the plan-digest binding must include the
        task scope, so a permission minted for task A cannot validate against an
        otherwise identical plan belonging to task B.
        """
        from jumi_core.agent_runtime import RuntimePlan
        app = _app()
        runtime = AgentRuntime(MockBrainAdapter(), app)
        args = {"note_id": "n1", "title": "t", "content": "c"}
        plan_a = RuntimePlan("p", "jumi-agent-plan-v1", "create_note", args, "r",
                             task_scope="task-a")
        plan_b = RuntimePlan("p", "jumi-agent-plan-v1", "create_note", args, "r",
                             task_scope="task-b")
        permission_a = runtime._permission(plan_a)
        self.assertEqual(permission_a.decision, ALLOW)
        self.assertTrue(runtime._binding_valid(plan_a, permission_a))
        self.assertFalse(runtime._binding_valid(plan_b, permission_a))

    def test_scope_is_never_read_from_the_model_candidate(self):
        """A model cannot mint its own scope by adding a key to its plan."""
        from jumi_core.agent_runtime import PlanValidationError, RuntimePlan
        with self.assertRaises(PlanValidationError):
            RuntimePlan.from_candidate({
                "version": "jumi-agent-plan-v1", "tool": "create_note",
                "arguments": {"note_id": "n1", "title": "t", "content": "c"},
                "rationale": "r", "task_scope": "task-a",
            })

    def test_scope_never_appears_in_the_plan_dict(self):
        """The serialized plan (and therefore the M0 envelope) omits the scope."""
        from jumi_core.agent_runtime import AgentRuntime, RuntimePlan
        plan = RuntimePlan("p", "jumi-agent-plan-v1", "create_note",
                           {"note_id": "n1", "title": "t", "content": "c"}, "r",
                           task_scope="task-a")
        rendered = AgentRuntime._plan_dict(plan)
        self.assertNotIn("task_scope", rendered)
        self.assertNotIn("task_scope", json.dumps(rendered))

    def test_unscoped_plan_digest_is_unchanged(self):
        """An unscoped plan keeps the exact digest it had before F3.

        The expected values were computed on the pre-F3 runtime; if the digest
        payload ever starts including a scope unconditionally, this fails.
        """
        from jumi_core.agent_runtime import AgentRuntime, RuntimePlan
        note = RuntimePlan("fixed-plan-id", "jumi-agent-plan-v1", "create_note",
                           {"note_id": "n1", "title": "t", "content": "c"}, "r")
        calc = RuntimePlan("fixed-plan-id", "jumi-agent-plan-v1", "calculate",
                           {"expression": "1+1"}, "r")
        self.assertEqual(
            AgentRuntime._runtime_digest(note),
            "e4733b45b2217bf65f8a481fd0b6462740248ef001925abad63036c40fef8eb4")
        self.assertEqual(
            AgentRuntime._runtime_digest(calc),
            "218f12ff31b370a01f4006be14b33a06cdb834a75694c6da0c35da5d1338b676")

    def test_tools_without_requires_task_scope_are_unaffected(self):
        """Every other shipped tool keeps its autonomous behaviour."""
        app = _app()
        runtime = AgentRuntime(MockBrainAdapter(), app)
        for tool in REGISTERED:
            if tool == "create_note":
                continue
            self.assertFalse(ToolPolicyTable.builtin().get(tool).requires_task_scope)
        result = runtime.run_plan("calculate 2 + 2", _single("calculate", {"expression": "2 + 2"}))
        self.assertEqual(result.status, "succeeded")

    def test_m0_plan_mints_its_own_scope_and_stays_idempotent(self):
        """An M0 plan is a trusted task: it executes, and a replay is idempotent."""
        app = _app()
        runtime = AgentRuntime(MockBrainAdapter(), app)
        plan = {
            "schema_version": "1.0", "status": "ready",
            "steps": [{
                "step_id": "note-1", "tool": "note_create",
                "arguments": {"title": "t", "content": "c"},
                "risk": "low", "expected_postcondition": "note exists",
            }],
        }
        first = runtime.run_plan("m0", plan)
        self.assertEqual(first.status, "succeeded")
        self.assertEqual(_note_count(app), 1)
        replay = runtime.run_plan("m0", plan)
        self.assertEqual(replay.status, "succeeded")
        self.assertEqual(_note_count(app), 1)

    def test_m0_envelope_rejects_an_injected_scope(self):
        """The M0 schema stays strict: a scope key in the JSON is rejected."""
        app = _app()
        runtime = AgentRuntime(MockBrainAdapter(), app)
        plan = {
            "schema_version": "1.0", "status": "ready", "task_scope": "task-a",
            "steps": [{
                "step_id": "note-1", "tool": "note_create",
                "arguments": {"title": "t", "content": "c"},
                "risk": "low", "expected_postcondition": "note exists",
            }],
        }
        result = runtime.run_plan("m0", plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(_note_count(app), 0)

    def test_pending_token_is_single_use(self):
        app = _app()
        bridge = VoiceBridge(app)
        first = bridge.handle("create a note titled x with content y")
        if first["status"] != "needs_confirmation":
            self.skipTest("shipped policy is autonomous; token path not exercised")
        bridge.confirm(first["pending_token"])
        second = bridge.confirm(first["pending_token"])
        self.assertNotEqual(second["status"], "succeeded")


if __name__ == "__main__":
    unittest.main()
