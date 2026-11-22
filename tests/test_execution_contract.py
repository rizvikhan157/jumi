from pathlib import Path
import json
import tempfile
import unittest

from jumi_core.execution_contract import LocalAgentContract, Calculator

class ContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = Path(self.tmp.name) / "actions.jsonl"
        self.agent = LocalAgentContract(self.log)

    def tearDown(self):
        self.tmp.cleanup()

    def test_successful_local_calculation_end_to_end(self):
        result = self.agent.run("calculate 35 + 47 * 2")
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.plan.tool_name, "calculate")
        self.assertEqual(result.plan.arguments, {"expression": "35 + 47 * 2"})
        self.assertEqual(result.permission.decision, "allow")
        self.assertEqual(result.execution["result"], 129)
        self.assertEqual(result.verification["status"], "verified")
        events = [json.loads(line)["event"] for line in self.log.read_text().splitlines()]
        self.assertEqual(events, ["run_started", "plan_created", "permission_decision", "execution_result", "verification_result", "run_finished"])

    def test_unsupported_request_safe_stops_without_tool(self):
        result = self.agent.run("delete all my files")
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.plan.tool_name)
        self.assertEqual(result.permission.decision, "deny")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(result.verification["status"], "not_verified")

    def test_unsafe_expression_is_failed_and_not_verified(self):
        result = self.agent.run("calculate __import__('os').getcwd()")
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "failed")
        self.assertEqual(result.verification["status"], "not_verified")

    def test_division_by_zero_is_honest_failure(self):
        result = self.agent.run("calculate 10 / 0")
        self.assertEqual(result.status, "failed")
        self.assertIn("arithmetic operation failed", result.execution["error"])

    def test_calculator_allows_only_numeric_arithmetic(self):
        self.assertEqual(Calculator.evaluate("-2 + 3 * 4"), 10)
        with self.assertRaises(ValueError):
            Calculator.evaluate("open('/etc/passwd').read()")

if __name__ == "__main__":
    unittest.main()
