from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from jumi_core.agent_runtime import AgentRuntime
from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter
from jumi_core.execution_contract import PermissionDecision, Calculator
from jumi_core.notes import ListNotesInput, ReadNoteInput


class M0PlanIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.app = JumiApplication(root / "notes", root / "actions.jsonl")

    def tearDown(self):
        self.app.close()
        self.tmp.cleanup()

    @staticmethod
    def step(step_id, tool, arguments, postcondition="the requested local action is complete", risk="low"):
        return {
            "step_id": step_id,
            "tool": tool,
            "arguments": arguments,
            "risk": risk,
            "expected_postcondition": postcondition,
        }

    def run_plan(self, candidate, instruction="integration test"):
        return AgentRuntime(MockBrainAdapter({instruction: candidate}), self.app).run(instruction)

    def ready(self, *steps):
        return {"schema_version": "1.0", "status": "ready", "steps": list(steps)}

    def test_m0_calculator_plan_executes_and_independently_verifies(self):
        result = self.run_plan(self.ready(self.step("calc-1", "calculator", {"expression": "(12 + 8) * 3"})))
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.result, [60])
        self.assertEqual(result.verification["status"], "verified")

    def test_m0_note_create_rejects_invalid_unicode_without_crash_or_side_effect(self):
        plan = self.ready(self.step("unicode-note", "note_create", {
            "title": "Invalid Unicode", "content": "\ud800"
        }))
        result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_later_invalid_reminder_unicode_blocks_earlier_note_write(self):
        plan = self.ready(
            self.step("safe-first", "note_create", {
                "title": "Must not commit", "content": "whole-plan preflight",
            }),
            self.step("bad-reminder", "reminder_create", {
                "title": "Invalid reminder", "due_at": "2026-11-17T12:00:00+06:00",
                "note": "\ud800",
            }),
        )
        result = self.run_plan(plan, instruction="invalid later reminder unicode")
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)
        self.assertEqual(list(self.app.reminders.root.glob("*.json")), [])

    def test_later_invalid_tool_input_blocks_entire_plan_before_any_write(self):
        invalid_later_steps = (
            self.step("bad-note", "note_create", {"title": "Invalid", "content": "\ud800"}),
            self.step("bad-search", "note_search", {"query": "\ud800"}),
            self.step("bad-calculation", "calculator", {"expression": "1 / 0"}),
        )
        for index, invalid_step in enumerate(invalid_later_steps):
            with self.subTest(tool=invalid_step["tool"]):
                plan = self.ready(
                    self.step(f"safe-first-{index}", "note_create", {
                        "title": "Must not commit", "content": "whole-plan preflight",
                    }),
                    invalid_step,
                )
                result = self.run_plan(plan, instruction=f"invalid later input {index}")
                self.assertEqual(result.status, "failed")
                self.assertEqual(result.execution["status"], "not_executed")
                self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_m0_note_create_is_idempotent_on_exact_plan_replay(self):
        plan = self.ready(self.step("note-1", "note_create", {"title": "Project", "content": "M1 integration"}))
        first = self.run_plan(plan)
        second = self.run_plan(plan)
        self.assertEqual(first.status, "succeeded")
        self.assertEqual(second.status, "succeeded")
        self.assertTrue(second.execution["steps"][0]["execution"]["idempotent_replay"])
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 1)

    def test_m0_multistep_read_search_and_list_after_note_creation(self):
        create_plan = self.ready(
            self.step("create", "note_create", {"title": "Alpha", "content": "Jumi core ready"})
        )
        created = self.run_plan(create_plan, instruction="create an M0 note")
        self.assertEqual(created.status, "succeeded")
        note_id = created.execution["steps"][0]["result"]["note_id"]
        plan = self.ready(
            self.step("read", "note_read", {"note_id": note_id}),
            self.step("search", "note_search", {"query": "Jumi core"}),
            self.step("list", "note_list", {}),
        )
        result = self.run_plan(plan, instruction="inspect the created M0 note")
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.execution["completed_steps"], 3)
        self.assertEqual(result.verification["verified_steps"], 3)

    def test_notes_permission_scope_denies_m0_note_operations(self):
        self.app.denied_tools.add("notes.read_write")
        result = self.run_plan(self.ready(
            self.step("scope-denied", "note_create", {"title": "No", "content": "must not save"})
        ))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["steps"][0]["execution"]["status"], "not_executed")
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_schema_tool_alias_can_be_denied_by_local_policy(self):
        self.app.denied_tools.add("note_create")
        result = self.run_plan(self.ready(
            self.step("alias-denied", "note_create", {"title": "No", "content": "must not save"})
        ))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_calculator_schema_tool_alias_can_be_denied_by_local_policy(self):
        self.app.denied_tools.add("calculator")
        result = self.run_plan(self.ready(
            self.step("alias-denied", "calculator", {"expression": "2 + 2"})
        ))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["steps"][0]["execution"]["status"], "not_executed")

    def test_calculator_permission_scope_denies_m0_calculation(self):
        self.app.denied_tools.add("calculation.evaluate")
        result = self.run_plan(self.ready(self.step("scope-denied", "calculator", {"expression": "2 + 2"})))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["steps"][0]["execution"]["status"], "not_executed")

    def test_first_failed_step_stops_later_steps(self):
        plan = self.ready(
            self.step("bad-read", "note_read", {"note_id": "missing"}),
            self.step("must-not-run", "note_create", {"title": "No", "content": "side effect"}),
        )
        result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["completed_steps"], 0)
        self.assertEqual(result.execution["total_steps"], 2)
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_invalid_full_plan_fails_before_any_side_effect(self):
        plan = self.ready(
            self.step("safe-first", "note_create", {"title": "Should not appear", "content": "no"}),
            self.step("duplicate", "note_list", {}),
        )
        plan["steps"][1]["step_id"] = "safe-first"
        result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_unknown_fields_and_non_string_risk_are_rejected_without_crash(self):
        cases = []
        extra = self.step("s1", "note_list", {})
        extra["extra"] = True
        cases.append(self.ready(extra))
        bad_risk = self.step("s1", "note_list", {})
        bad_risk["risk"] = []
        cases.append(self.ready(bad_risk))
        for plan in cases:
            result = self.run_plan(plan)
            self.assertEqual(result.status, "failed")
            self.assertEqual(result.execution["status"], "not_executed")

    def test_clarify_and_refuse_never_execute(self):
        clarify = {"schema_version": "1.0", "status": "clarify", "clarification": "Which note?", "steps": []}
        refuse = {"schema_version": "1.0", "status": "refuse", "refusal_reason": "Not permitted", "steps": []}
        self.assertEqual(self.run_plan(clarify).status, "clarify")
        self.assertEqual(self.run_plan(refuse).status, "refused")
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_invalid_file_path_in_full_plan_fails_before_any_side_effect(self):
        plan = self.ready(
            self.step("first", "note_create", {"title": "No", "content": "must not create"}),
            self.step("later", "file_read", {"relative_path": "../outside.txt"}),
        )
        result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_file_traversal_arguments_are_rejected_before_execution(self):
        plan = self.ready(self.step("bad-file", "file_read", {"relative_path": "../secrets.txt"}))
        result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "not_executed")

    def test_permission_binding_tamper_prevents_m0_note_execution(self):
        plan = self.ready(self.step("s1", "note_create", {"title": "No", "content": "tamper"}))
        instruction = "integration test"
        runtime = AgentRuntime(MockBrainAdapter({instruction: plan}), self.app)
        original = runtime._permission

        def tampered(runtime_plan):
            decision = original(runtime_plan)
            return PermissionDecision(decision.decision, decision.reason, decision.required_confirmation,
                                      decision.plan_id, "0" * 64)

        with patch.object(runtime, "_permission", side_effect=tampered):
            result = runtime.run(instruction)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["completed_steps"], 0)
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_calculator_verifier_does_not_trust_executor_result(self):
        plan = self.ready(self.step("calc", "calculator", {"expression": "2 + 2"}))
        with patch.object(Calculator, "evaluate", return_value=999):
            result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.verification["status"], "not_verified")



    def test_m0_note_permission_report_is_bound_to_the_canonical_source_plan(self):
        plan = self.ready(self.step("bound", "note_create", {"title": "Bound", "content": "digest"}))
        result = self.run_plan(plan)
        step_result = result.execution["steps"][0]
        self.assertEqual(step_result["permission"]["plan_id"], step_result["plan"]["plan_id"])
        self.assertEqual(len(step_result["permission"]["plan_digest"]), 64)
        self.assertEqual(step_result["plan"]["source_plan_digest"], AgentRuntime._m0_digest(plan))

    def test_m0_audit_log_records_plan_and_step_without_private_note_content(self):
        plan = self.ready(self.step("logged", "note_create", {"title": "Secret title", "content": "private body"}))
        result = self.run_plan(plan)
        self.assertEqual(result.status, "succeeded")
        lines = self.app.logger.path.read_text(encoding="utf-8").splitlines()
        events = [__import__("json").loads(line) for line in lines]
        m0_events = [event for event in events if event["event"].startswith("m0_")]
        self.assertEqual([event["event"] for event in m0_events],
                         ["m0_plan_started", "m0_step_result", "m0_plan_finished"])
        rendered = "\n".join(__import__("json").dumps(event) for event in m0_events)
        self.assertNotIn("private body", rendered)
        self.assertNotIn("Secret title", rendered)
        self.assertEqual(m0_events[1]["verification_status"], "verified")

    def test_audit_log_failure_downgrades_success_and_marks_committed_note(self):
        plan = self.ready(
            self.step("logged", "note_create", {"title": "Keep", "content": "committed"}),
            self.step("later", "note_list", {}),
        )
        original_record = self.app.logger.record

        def fail_step_log(event, run_id, **data):
            if event == "m0_step_result":
                raise OSError("simulated audit failure")
            return original_record(event, run_id, **data)

        with patch.object(self.app.logger, "record", side_effect=fail_step_log):
            result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["completed_steps"], 0)
        self.assertEqual(result.execution["executed_steps"], 1)
        self.assertEqual(result.execution["steps"][0]["audit_log_status"], "failed")
        self.assertTrue(result.execution["steps"][0]["execution"]["committed"])
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 1)

    def test_m0_note_read_identifier_edge_cases_match_canonical_contract(self):
        # M0 allows a leading underscore/hyphen; the local store must accept
        # that identifier while still refusing path separators and traversal.
        self.app.run_note("create_note", {"note_id": "_legacy-id", "title": "Existing", "content": "x"})
        plan = self.ready(self.step("read-edge", "note_read", {"note_id": "_legacy-id"}))
        result = self.run_plan(plan)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.result[0]["note_id"], "_legacy-id")

    def test_model_supplied_risk_label_is_advisory_not_the_permission_authority(self):
        plan = self.ready(self.step("calc-risk", "calculator", {"expression": "2 + 3"}, risk="high"))
        result = self.run_plan(plan)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.permission["decision"], "per_step")

    def test_file_list_null_optional_path_does_not_pass_schema_validation(self):
        plan = self.ready(self.step("bad-list", "file_list", {"relative_directory": None}))
        result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "not_executed")

    def test_note_identifier_conflict_is_never_overwritten_on_replay(self):
        plan = self.ready(self.step("stable", "note_create", {"title": "Expected", "content": "A"}))
        note_id = AgentRuntime._m0_note_id("stable", AgentRuntime._m0_digest(plan))
        self.app.run_note("create_note", {"note_id": note_id, "title": "Different", "content": "Keep me"})
        result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertIn("already occupied", result.error)
        stored = self.app.store.read(ReadNoteInput(note_id))
        self.assertEqual(stored.title, "Different")


if __name__ == "__main__":
    unittest.main()
