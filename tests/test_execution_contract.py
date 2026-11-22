from pathlib import Path
import json
import os
import stat
import tempfile
import unittest
from unittest.mock import patch

from jumi_core.application import JumiApplication
from jumi_core.execution_contract import ActionLogger, Calculator, LocalAgentContract, PermissionDecision, SafeExpressionError


class CalculatorTests(unittest.TestCase):
    def test_safe_arithmetic_is_evaluated(self):
        self.assertEqual(Calculator.evaluate("2 + 3 * 4"), 14)
        self.assertEqual(Calculator.evaluate("(2 + 3) * 4"), 20)
        self.assertEqual(Calculator.evaluate("10 / 4"), 2.5)
        self.assertEqual(Calculator.evaluate("-5 + 2"), -3)

    def test_unsafe_expressions_are_rejected(self):
        for expression in ("__import__('os')", "open('/etc/passwd')", "2 ** 100000", "1 / 0", "", "   ", "2 +"):
            with self.subTest(expression=expression):
                with self.assertRaises(SafeExpressionError):
                    Calculator.evaluate(expression)

    def test_non_string_expression_is_rejected(self):
        for value in (None, 5, ["2 + 2"], {"expression": "2 + 2"}):
            with self.subTest(value=value):
                with self.assertRaises(SafeExpressionError):
                    Calculator.evaluate(value)


class ActionLoggerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "actions.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def test_records_are_structured_json_lines(self):
        logger = ActionLogger(self.path)
        logger.record("run_started", "run-1", operation="calculate")
        logger.record("run_finished", "run-1", status="succeeded")
        lines = self.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        first = json.loads(lines[0])
        self.assertEqual(first["event"], "run_started")
        self.assertEqual(first["run_id"], "run-1")
        self.assertEqual(first["operation"], "calculate")
        self.assertIn("timestamp", first)

    def test_sensitive_keys_are_redacted(self):
        logger = ActionLogger(self.path)
        logger.record("execution_result", "run-1", content="secret text", note="private",
                      expression="2 + 2", user_instruction="do a secret thing", result={"content": "secret"})
        raw = self.path.read_text(encoding="utf-8")
        self.assertNotIn("secret text", raw)
        self.assertNotIn("private", raw)
        self.assertNotIn("2 + 2", raw)
        self.assertNotIn("do a secret thing", raw)
        self.assertIn("REDACTED_FOR_ACTION_LOG", raw)

    def test_log_file_permissions_are_owner_only(self):
        if os.name != "posix":
            self.skipTest("POSIX permissions are required")
        logger = ActionLogger(self.path)
        logger.record("run_started", "run-1")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_logger_never_raises_on_unwritable_path(self):
        logger = ActionLogger(Path(self.tmp.name) / "missing-dir" / "actions.jsonl")
        with self.assertRaises(OSError):
            logger.record("run_started", "run-1")


class LocalAgentContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = Path(self.tmp.name) / "actions.jsonl"
        self.contract = LocalAgentContract(self.log)

    def tearDown(self):
        self.tmp.cleanup()

    def test_calculator_run_is_authorized_executed_and_verified(self):
        result = self.contract.run("calculate 2 + 2")
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.execution["result"], 4)
        self.assertEqual(result.verification["status"], "verified")
        self.assertEqual(result.permission.decision, "allow")

    def test_unsupported_instruction_is_blocked(self):
        result = self.contract.run("delete all files")
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertIsNone(result.plan.tool_name)

    def test_verification_detects_a_wrong_result(self):
        plan = self.contract.plan("calculate 2 + 2")
        permission = self.contract.authorize(plan)
        execution = {"status": "succeeded", "tool": "calculate", "result": 5}
        verification = self.contract.verify(plan, execution)
        self.assertEqual(verification["status"], "failed")

    def test_denied_scope_prevents_execution(self):
        plan = self.contract.plan("calculate 2 + 2")
        permission = PermissionDecision("deny", "denied by policy", False, plan.plan_id, "digest")
        execution = self.contract.execute(plan, permission, "run-1")
        self.assertEqual(execution["status"], "not_executed")

    def test_audit_log_records_the_full_chain(self):
        self.contract.run("calculate 2 + 2")
        events = [json.loads(line)["event"] for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(events, [
            "run_started", "plan_created", "permission_decision",
            "execution_result", "verification_result", "run_finished",
        ])


if __name__ == "__main__":
    unittest.main()
