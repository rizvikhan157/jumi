from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from jumi_core.agent_runtime import AgentRuntime, PLAN_VERSION
from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter
from jumi_core.execution_contract import PermissionDecision, Plan, RunResult

class RaisingBrain:
    def create_plan(self, instruction):
        raise RuntimeError("model adapter unavailable")

class AgentRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.app = JumiApplication(root / "notes", root / "actions.jsonl")

    def tearDown(self):
        self.app.close()
        self.tmp.cleanup()

    @staticmethod
    def plan(tool, arguments, rationale="test plan"):
        return {"version": PLAN_VERSION, "tool": tool, "arguments": arguments, "rationale": rationale}

    def runtime(self, instruction, plan):
        return AgentRuntime(MockBrainAdapter({instruction: plan}), self.app)

    def test_valid_structured_plan_executes_note_and_verifies(self):
        instruction = "save launch note"
        runtime = self.runtime(instruction, self.plan("create_note", {
            "note_id": "launch", "title": "Launch", "content": "Ship the first runtime slice"
        }))
        result = runtime.run(instruction)
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.plan["tool"], "create_note")
        self.assertEqual(result.permission["decision"], "allow")
        self.assertEqual(result.execution["status"], "succeeded")
        self.assertEqual(result.verification["status"], "verified")
        self.assertEqual(result.result["note_id"], "launch")

    def test_default_mock_calculator_path_uses_existing_contract(self):
        result = AgentRuntime(MockBrainAdapter(), self.app).run("calculate 2 + 3")
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.plan["tool"], "calculate")
        self.assertEqual(result.result, 5)
        self.assertEqual(result.verification["status"], "verified")

    def test_malformed_plans_are_rejected_before_permission_or_execution(self):
        instruction = "bad plan"
        candidates = [
            None,
            {"tool": "list_notes", "arguments": {}, "rationale": "missing version"},
            {"version": PLAN_VERSION, "tool": "list_notes", "arguments": {}, "rationale": "ok", "extra": True},
            self.plan("list_notes", [], "bad args"),
            self.plan("list_notes", {}, ""),
            {"version": "other", "tool": "list_notes", "arguments": {}, "rationale": "wrong version"},
        ]
        for candidate in candidates:
            result = self.runtime(instruction, candidate).run(instruction)
            self.assertEqual(result.status, "failed")
            self.assertIsNone(result.plan)
            self.assertIsNone(result.permission)
            self.assertIsNone(result.result)
            self.assertIn("plan validation failed", result.error)

    def test_unknown_tool_is_rejected_safely(self):
        instruction = "delete everything"
        result = self.runtime(instruction, self.plan("delete_all_files", {}, "unsafe" )).run(instruction)
        self.assertEqual(result.status, "failed")
        self.assertIn("plan validation failed", result.error)
        self.assertIsNone(result.permission)

    def test_permission_denial_prevents_execution(self):
        instruction = "blocked note"
        self.app.denied_tools.add("create_note")
        result = self.runtime(instruction, self.plan("create_note", {
            "note_id": "blocked", "title": "Blocked", "content": "must not write"
        })).run(instruction)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.permission["decision"], "deny")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertFalse((self.app.store.root / "blocked.json").exists())

    def test_execution_failure_is_returned_without_false_success(self):
        instruction = "read missing note"
        result = self.runtime(instruction, self.plan("read_note", {"note_id": "missing"})).run(instruction)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "failed")
        self.assertEqual(result.verification["status"], "not_verified")
        self.assertIsNotNone(result.error)

    def test_verification_failure_is_returned_without_false_success(self):
        instruction = "verification mismatch"
        app_plan = Plan("app-plan", instruction, "read_note", "read_note", {"note_id": "x"}, [], [], "test")
        fake = RunResult(
            "succeeded", app_plan, PermissionDecision("allow", "test", False),
            {"status": "succeeded", "result": {"note_id": "x"}},
            {"status": "failed", "reason": "postcondition mismatch"}, None, "run",
        )
        runtime = self.runtime(instruction, self.plan("read_note", {"note_id": "x"}))
        with patch.object(self.app, "run_note", return_value=fake):
            result = runtime.run(instruction)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.verification["status"], "failed")
        self.assertIn("postcondition mismatch", result.error)

    def test_brain_exception_safe_stops(self):
        result = AgentRuntime(RaisingBrain(), self.app).run("do something")
        self.assertEqual(result.status, "failed")
        self.assertIn("brain adapter failed", result.error)
        self.assertIsNone(result.plan)

    def test_unexpected_executor_exception_safe_stops(self):
        instruction = "executor failure"
        runtime = self.runtime(instruction, self.plan("list_notes", {}))
        with patch.object(self.app, "run_note", side_effect=RuntimeError("unexpected")):
            result = runtime.run(instruction)
        self.assertEqual(result.status, "failed")
        self.assertIn("runtime execution failed", result.error)
        self.assertEqual(result.verification["status"], "not_verified")

    def test_invalid_instruction_is_rejected(self):
        runtime = AgentRuntime(MockBrainAdapter(), self.app)
        for instruction in (None, "", "   ", 42):
            result = runtime.run(instruction)
            self.assertEqual(result.status, "failed")
            self.assertIn("instruction", result.error)

    def test_plan_argument_schema_is_strict(self):
        instruction = "wrong arguments"
        result = self.runtime(instruction, self.plan("list_notes", {"unexpected": True})).run(instruction)
        self.assertEqual(result.status, "failed")
        self.assertIn("plan validation failed", result.error)

if __name__ == "__main__":
    unittest.main()
