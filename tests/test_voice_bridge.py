from pathlib import Path
import tempfile
import unittest

from jumi_core.agent_runtime import AgentRuntime
from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter
from jumi_core.voice_bridge import VoiceBridge, WAKE_PHRASES


class VoiceBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.notes = root / "notes"
        self.log = root / "actions.jsonl"
        self.app = JumiApplication(self.notes, self.log)
        self.bridge = VoiceBridge(self.app)

    def tearDown(self):
        self.app.close()
        self.tmp.cleanup()

    def test_wake_phrase_is_stripped_before_routing(self):
        for phrase in WAKE_PHRASES:
            with self.subTest(phrase=phrase):
                reply = self.bridge.handle(f"{phrase} calculate 2 + 2")
                self.assertEqual(reply["status"], "succeeded")
                self.assertEqual(reply["spoken"], "The answer is 4.")

    def test_instruction_without_wake_phrase_is_still_routed(self):
        reply = self.bridge.handle("calculate 2 + 2")
        self.assertEqual(reply["status"], "succeeded")

    def test_empty_utterance_is_rejected(self):
        for value in ("", "   ", None, 123):
            with self.subTest(value=str(value)[:20]):
                reply = self.bridge.handle(value)
                self.assertEqual(reply["status"], "failed")

    def test_note_creation_is_spoken_back(self):
        reply = self.bridge.handle("note this: buy milk")
        self.assertEqual(reply["status"], "succeeded")
        self.assertIn("buy milk", reply["spoken"])

    def test_unsupported_utterance_is_blocked_and_says_nothing_changed(self):
        reply = self.bridge.handle("order me a pizza from the moon")
        self.assertEqual(reply["status"], "blocked")
        self.assertIn("Nothing was changed", reply["spoken"])

    def test_locked_device_blocks_writes_but_allows_reads(self):
        locked = self.bridge.handle("note this: buy milk", locked=True)
        self.assertEqual(locked["status"], "locked")
        self.assertEqual(list(self.notes.glob("*.json")), [])
        read = self.bridge.handle("calculate 2 + 2", locked=True)
        self.assertEqual(read["status"], "succeeded")

    def test_reply_shape_is_stable(self):
        reply = self.bridge.handle("calculate 2 + 2")
        self.assertEqual(set(reply), {"status", "spoken", "instruction", "result", "pending_token"})

    def test_bridge_uses_the_runtime_boundary(self):
        self.assertIsInstance(self.bridge.runtime, AgentRuntime)
        self.assertIsInstance(self.bridge.runtime.brain, MockBrainAdapter)

    def test_calculator_run_is_audited(self):
        """F1: M3 AgentRuntime._run_calculator never logs.

        The calculator path bypassed LocalAgentContract.run(), which is the only
        place the calculator recorded anything, so a successful calculation left
        no audit trail. This test fails on the M3 v3.0.0 approved baseline.
        """
        self.bridge.handle("calculate 2 + 2")
        self.assertTrue(self.log.exists(), "a successful calculation must be audited")
        events = [__import__("json").loads(line)["event"] for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertIn("run_started", events)
        self.assertIn("run_finished", events)

    def test_unsupported_instruction_is_blocked_not_faked(self):
        """F2: unsupported intent reports 'failed', not 'blocked'.

        The brain signals "no local tool matches" with the reserved sentinel
        <unsupported-operation>. That sentinel failed plan schema validation and
        surfaced as 'failed', making a deliberate refusal indistinguishable from
        a malfunction. This test fails on the M3 v3.0.0 approved baseline.
        """
        reply = self.bridge.handle("order me a pizza from the moon")
        self.assertEqual(reply["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
