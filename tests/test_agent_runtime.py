from pathlib import Path
import tempfile
import unittest

from jumi_core.agent_runtime import AgentRuntime, PLAN_VERSION, RuntimePlan, PlanValidationError
from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter
from jumi_core.execution_contract import PermissionDecision


class AgentRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.notes = root / "notes"
        self.log = root / "actions.jsonl"
        self.app = JumiApplication(self.notes, self.log)
        self.runtime = AgentRuntime(MockBrainAdapter(), self.app)

    def tearDown(self):
        self.app.close()
        self.tmp.cleanup()

    def test_calculator_instruction_runs_end_to_end(self):
        result = self.runtime.run("calculate 2 + 2")
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.result, 4)
        self.assertEqual(result.verification["status"], "verified")

    def test_note_instruction_runs_end_to_end(self):
        result = self.runtime.run("note this: buy milk")
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.result["title"], "buy milk")
        self.assertTrue((self.notes / f"{result.result['note_id']}.json").exists())

    def test_unsupported_instruction_is_blocked_not_faked(self):
        result = self.runtime.run("order me a pizza from the moon")
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["status"], "not_executed")

    def test_invalid_instruction_is_rejected(self):
        for value in (None, "", "   ", 123, "x" * 3000):
            with self.subTest(value=str(value)[:20]):
                result = self.runtime.run(value)
                self.assertEqual(result.status, "failed")

    def test_brain_failure_is_reported_without_crashing(self):
        class BrokenBrain:
            def create_plan(self, instruction):
                raise RuntimeError("brain exploded")
        runtime = AgentRuntime(BrokenBrain(), self.app)
        result = runtime.run("calculate 2 + 2")
        self.assertEqual(result.status, "failed")
        self.assertIn("brain adapter failed", result.error)

    def test_plan_validation_rejects_unknown_tool(self):
        candidate = {"version": PLAN_VERSION, "tool": "rm_rf", "arguments": {}, "rationale": "bad"}
        with self.assertRaises(PlanValidationError):
            RuntimePlan.from_candidate(candidate)

    def test_plan_validation_rejects_wrong_argument_types(self):
        candidate = {"version": PLAN_VERSION, "tool": "calculate", "arguments": {"expression": 5}, "rationale": "bad"}
        with self.assertRaises(PlanValidationError):
            RuntimePlan.from_candidate(candidate)

    def test_plan_validation_rejects_extra_fields(self):
        candidate = {"version": PLAN_VERSION, "tool": "calculate", "arguments": {"expression": "2 + 2"},
                     "rationale": "ok", "extra": True}
        with self.assertRaises(PlanValidationError):
            RuntimePlan.from_candidate(candidate)

    def test_denied_tool_is_blocked_before_execution(self):
        self.app.denied_tools.add("create_note")
        result = self.runtime.run("note this: buy milk")
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(list(self.notes.glob("*.json")), [])

    def test_denied_calculator_scope_is_blocked(self):
        self.app.denied_tools.add("calculation.evaluate")
        result = self.runtime.run("calculate 2 + 2")
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["status"], "not_executed")

    def test_audit_log_records_runtime_events(self):
        self.runtime.run("calculate 2 + 2")
        events = [__import__("json").loads(line)["event"] for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertIn("run_started", events)
        self.assertIn("run_finished", events)

    def test_instruction_is_not_written_to_the_audit_log(self):
        self.runtime.run("note this: SECRET-INSTRUCTION-TEXT")
        self.assertNotIn("SECRET-INSTRUCTION-TEXT", self.log.read_text(encoding="utf-8"))

    def test_permission_binding_tamper_is_detected(self):
        candidate = {"version": PLAN_VERSION, "tool": "calculate", "arguments": {"expression": "2 + 2"},
                     "rationale": "binding test"}
        runtime = AgentRuntime(MockBrainAdapter({"calculate 2 + 2": candidate}), self.app)
        original = runtime._permission

        def tampered(plan):
            decision = original(plan)
            return PermissionDecision(decision.decision, decision.reason, decision.required_confirmation,
                                      decision.plan_id, "0" * 64)

        runtime._permission = tampered
        result = runtime.run("calculate 2 + 2")
        self.assertEqual(result.status, "failed")
        self.assertIn("authorization binding mismatch", result.error)


if __name__ == "__main__":
    unittest.main()
