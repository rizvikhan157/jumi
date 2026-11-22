from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest

from jumi_core.agent_runtime import AgentRuntime, PLAN_VERSION, RuntimePlan, PlanValidationError
from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter
from jumi_core.execution_contract import ActionLogger, Calculator, LocalAgentContract, PermissionDecision, SafeExpressionError


class ConsolidatedSecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.notes = root / "notes"
        self.log = root / "actions.jsonl"
        self.app = JumiApplication(self.notes, self.log)

    def tearDown(self):
        self.app.close()
        self.tmp.cleanup()

    def plan(self, tool, arguments, rationale="security regression"):
        return {"version": PLAN_VERSION, "tool": tool, "arguments": arguments, "rationale": rationale}

    def test_runtime_plan_is_snapshot_and_outer_mapping_is_immutable(self):
        candidate_args = {"expression": "2 + 3"}
        plan = RuntimePlan.from_candidate(self.plan("calculate", candidate_args))
        candidate_args["expression"] = "999"
        self.assertEqual(plan.arguments["expression"], "2 + 3")
        with self.assertRaises(TypeError):
            plan.arguments["expression"] = "changed"
        self.assertEqual(plan.arguments, {"expression": "2 + 3"})

    def test_nested_mutable_brain_arguments_are_rejected_at_boundary(self):
        with self.assertRaises(PlanValidationError):
            RuntimePlan.from_candidate(self.plan("calculate", {"expression": ["2 + 3"]}))

    def test_mappingproxy_plan_serializes_without_deepcopy_failure(self):
        candidate = self.plan("calculate", {"expression": "2 + 3"})
        plan = RuntimePlan.from_candidate(candidate)
        runtime = AgentRuntime(MockBrainAdapter({"calc": candidate}), self.app)
        serializable = runtime._plan_dict(plan)
        self.assertEqual(serializable["arguments"], {"expression": "2 + 3"})
        json.dumps(serializable)

    def test_authorization_is_not_bypassed_by_mutating_brain_candidate(self):
        candidate = self.plan("create_note", {
            "note_id": "auth", "title": "Auth", "content": "safe content"
        })
        runtime = AgentRuntime(MockBrainAdapter({"save": candidate}), self.app)
        result = runtime.run("save")
        candidate["tool"] = "delete_all_files"
        candidate["arguments"]["content"] = "tampered"
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.plan["tool"], "create_note")
        self.assertEqual(result.result["note_id"], "auth")

    def test_authorization_binding_is_checked_between_authorization_and_execution(self):
        candidate = self.plan("create_note", {
            "note_id": "between", "title": "Between", "content": "must not execute"
        })
        runtime = AgentRuntime(MockBrainAdapter({"between": candidate}), self.app)
        original_permission = runtime._permission

        def tampered_permission(plan):
            allowed = original_permission(plan)
            return PermissionDecision(allowed.decision, allowed.reason, allowed.required_confirmation,
                                      allowed.plan_id, "tampered-digest")

        runtime._permission = tampered_permission
        result = runtime.run("between")
        self.assertEqual(result.status, "failed")
        self.assertIn("authorization binding mismatch", result.error)
        self.assertFalse((self.notes / "between.json").exists())

    def test_invalid_argument_types_never_reach_permission_or_execution(self):
        candidate = self.plan("create_note", {
            "note_id": "id", "title": "Title", "content": 123
        })
        result = AgentRuntime(MockBrainAdapter({"bad": candidate}), self.app).run("bad")
        self.assertEqual(result.status, "failed")
        self.assertIn("plan validation failed", result.error)
        self.assertIsNone(result.permission)
        self.assertFalse((self.notes / "id.json").exists())

    def test_nan_infinity_and_overflow_are_rejected(self):
        for expression in ("1e999 - 1e999", "1e999", "10**1000", "999999999999999999999999999999"):
            with self.subTest(expression=expression):
                with self.assertRaises(SafeExpressionError):
                    Calculator.evaluate(expression)

    def test_intermediate_integer_and_expression_depth_limits_are_rejected(self):
        for expression in ("999999999999 + 2", "2 ** 21", "+".join(["1"] * 101)):
            with self.subTest(expression=expression):
                with self.assertRaises(SafeExpressionError):
                    Calculator.evaluate(expression)

    def test_logger_rejects_final_path_symlink(self):
        outside = Path(self.tmp.name) / "outside.log"
        outside.write_text("do not modify\n", encoding="utf-8")
        link = Path(self.tmp.name) / "actions-link.jsonl"
        link.symlink_to(outside)
        logger = ActionLogger(link)
        with self.assertRaises(OSError):
            logger.record("event", "run")
        self.assertEqual(outside.read_text(encoding="utf-8"), "do not modify\n")

    def test_existing_log_file_is_restricted_to_owner(self):
        existing = self.tmp.name + "/existing-actions.jsonl"
        Path(existing).write_text("old\n", encoding="utf-8")
        os.chmod(existing, 0o644)
        ActionLogger(existing).record("run_finished", "run", status="failed")
        mode = stat.S_IMODE(os.stat(existing).st_mode)
        self.assertEqual(mode, 0o600)

    def test_logger_concurrent_appends_remain_parseable(self):
        logger = ActionLogger(self.log)

        def write(index):
            logger.record("concurrent", str(index), index=index)

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(write, range(100)))
        lines = self.log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 100)
        records = [json.loads(line) for line in lines]
        self.assertEqual({record["index"] for record in records}, set(range(100)))

    def test_committed_note_is_recoverable_after_cleanup_failure(self):
        from unittest.mock import patch
        original_unlink = __import__("jumi_core.notes", fromlist=["os"]).os.unlink

        def fail_temp_cleanup(path, *args, **kwargs):
            if str(path).endswith(".tmp"):
                raise OSError("cleanup failure")
            return original_unlink(path, *args, **kwargs)

        with patch("jumi_core.notes.os.unlink", side_effect=fail_temp_cleanup):
            result = self.app.run_note("create_note", {
                "note_id": "recover", "title": "Recovery", "content": "committed"
            })
        self.assertEqual(result.status, "failed")
        self.assertTrue(result.execution.get("committed"))
        reread = self.app.run_note("read_note", {"note_id": "recover"})
        self.assertEqual(reread.status, "succeeded")
        self.assertEqual(reread.execution["result"]["content"], "committed")

    def test_oversized_stored_note_is_rejected_before_json_parse(self):
        path = self.notes / "oversized.json"
        path.write_bytes(b"{" + (b"x" * (self.app.store.MAX_NOTE_FILE_BYTES + 10)))
        result = self.app.run_note("read_note", {"note_id": "oversized"})
        self.assertEqual(result.status, "failed")
        self.assertIn("exceeds", result.execution["error"])

    def test_sensitive_instruction_and_arguments_do_not_enter_logs(self):
        secret_instruction = "delete_all_files SECRET-INSTRUCTION"
        secret_payload = "VERY-SENSITIVE-CONTENT"
        result = self.app.run_note(secret_instruction, {"payload": secret_payload, "secret": "TOKEN"})
        self.assertEqual(result.status, "blocked")
        raw = self.log.read_text(encoding="utf-8")
        self.assertNotIn(secret_instruction, raw)
        self.assertNotIn(secret_payload, raw)
        self.assertNotIn("TOKEN", raw)
        self.assertNotIn("payload", raw)
        self.assertNotIn("secret", raw)
        self.assertIn("<unsupported-operation>", raw)

    def test_local_contract_does_not_log_instruction_expression_or_exception_text(self):
        log = self.tmp.name + "/calculator.jsonl"
        contract = LocalAgentContract(log)
        result = contract.run("calculate SECRET_TOKEN + 1")
        self.assertEqual(result.status, "failed")
        raw = Path(log).read_text(encoding="utf-8")
        self.assertNotIn("SECRET_TOKEN", raw)
        self.assertNotIn("user_instruction", raw)


if __name__ == "__main__":
    unittest.main()
