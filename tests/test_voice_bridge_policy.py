"""VoiceBridge per-tool policy path tests (F3 hardening).

The F3 audit found that ``VoiceBridge._requires_confirmation`` gained a
per-tool policy branch that no test exercised: the existing bridge tests
monkeypatch ``_requires_confirmation`` wholesale, so the new line was
bypassed and could have been deleted without a single test failing.

These tests drive the real method. Nothing here monkeypatches the method
under test -- the policy table is a constructor-level dependency of
``AgentRuntime``, so installing one is configuration, not substitution.
"""
from __future__ import annotations

import dataclasses
import os
import tempfile
import unittest

from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter
from jumi_core.skills.policy import (
    ALLOW, CONFIRM, DENY, ToolPolicyTable,
)
from jumi_core.skills.registry import SkillRegistry
from jumi_core.voice_bridge import VoiceBridge

REGISTERED = (
    "calculate", "create_note", "read_note", "list_notes",
    "search_notes", "file_list", "file_read", "reminder_create",
)

#: The shipped MockBrainAdapter only maps "calculate ..." and "list notes".
#: A note write therefore needs an explicit plan. Supplying one through the
#: adapter's own ``plans`` mapping is configuration of a real dependency, not
#: substitution of the method under test.
NOTE_INSTRUCTION = "create a note titled x with content y"
NOTE_PLAN = {
    "version": "jumi-agent-plan-v1",
    "tool": "create_note",
    "arguments": {"note_id": "n1", "title": "x", "content": "y"},
    "rationale": "Deterministic plan for the policy gate test.",
}


def _brain() -> MockBrainAdapter:
    return MockBrainAdapter({NOTE_INSTRUCTION: NOTE_PLAN})


def _app() -> JumiApplication:
    root = tempfile.mkdtemp()
    return JumiApplication(
        notes_dir=os.path.join(root, "notes"),
        log_path=os.path.join(root, "audit", "actions.jsonl"),
        workspace_dir=os.path.join(root, "workspace"),
        reminders_dir=os.path.join(root, "reminders"),
    )


def _note_count(app: JumiApplication) -> int:
    from jumi_core.notes import ListNotesInput
    return app.store.as_dict(app.store.list(ListNotesInput()))["count"]


def _table_with(tool: str, decision: str) -> ToolPolicyTable:
    """The shipped table with exactly one tool's decision replaced."""
    entries = []
    for name in REGISTERED:
        base = ToolPolicyTable.builtin().get(name)
        entries.append(
            dataclasses.replace(base, decision=decision) if name == tool else base
        )
    return ToolPolicyTable(entries)


def _bridge(app, table, **kwargs) -> VoiceBridge:
    kwargs.setdefault("brain", _brain())
    bridge = VoiceBridge(app, **kwargs)
    bridge.runtime.tool_policy = table
    return bridge


# ---------------------------------------------------------------------------
# The real _requires_confirmation line, called directly
# ---------------------------------------------------------------------------

class PolicyBranchTests(unittest.TestCase):
    def test_confirm_policy_makes_the_bridge_ask(self):
        app = _app()
        bridge = _bridge(app, _table_with("create_note", CONFIRM))
        self.assertTrue(bridge._requires_confirmation("create_note"))

    def test_allow_policy_does_not_make_the_bridge_ask(self):
        app = _app()
        bridge = _bridge(app, ToolPolicyTable.builtin())
        self.assertFalse(bridge._requires_confirmation("create_note"))

    def test_deny_policy_does_not_prompt(self):
        """A denial is not a question; the runtime refuses it outright."""
        app = _app()
        bridge = _bridge(app, _table_with("create_note", DENY))
        self.assertFalse(bridge._requires_confirmation("create_note"))

    def test_unknown_tool_does_not_prompt(self):
        app = _app()
        bridge = _bridge(app, ToolPolicyTable.builtin())
        self.assertFalse(bridge._requires_confirmation("publish_website"))

    def test_skill_flag_still_wins_when_policy_allows(self):
        """The bridge must never be *less* strict than the skill definition."""
        app = _app()
        definitions = []
        for skill_id in sorted(app.skill_registry.skill_ids):
            definition = app.skill_registry.get(skill_id)
            if skill_id == "jumi.notes":
                definition = dataclasses.replace(
                    definition, requires_confirmation=True)
            definitions.append(definition)
        app.skill_registry = SkillRegistry(definitions)
        bridge = _bridge(app, ToolPolicyTable.builtin())
        self.assertTrue(bridge._requires_confirmation("create_note"))

    def test_registry_vocabulary_resolves_through_the_policy(self):
        app = _app()
        bridge = _bridge(app, _table_with("create_note", CONFIRM))
        self.assertTrue(bridge._requires_confirmation("note_create"))


# ---------------------------------------------------------------------------
# handle / confirm through the real policy branch
# ---------------------------------------------------------------------------

class EndToEndGateTests(unittest.TestCase):
    def test_confirm_policy_defers_the_write_then_executes_on_approval(self):
        app = _app()
        bridge = _bridge(app, _table_with("create_note", CONFIRM))
        first = bridge.handle(NOTE_INSTRUCTION)
        self.assertEqual(first["status"], "needs_confirmation")
        self.assertIsNotNone(first["pending_token"])
        self.assertEqual(_note_count(app), 0,
                         "a deferred write must not reach storage")

        approved = bridge.confirm(first["pending_token"])
        self.assertEqual(approved["status"], "succeeded")
        self.assertEqual(_note_count(app), 1)

    def test_allow_policy_executes_without_a_prompt(self):
        app = _app()
        bridge = _bridge(app, ToolPolicyTable.builtin())
        reply = bridge.handle(NOTE_INSTRUCTION)
        self.assertEqual(reply["status"], "succeeded")
        self.assertIsNone(reply["pending_token"])
        self.assertEqual(_note_count(app), 1)

    def test_deny_policy_blocks_without_prompting(self):
        app = _app()
        bridge = _bridge(app, _table_with("create_note", DENY))
        reply = bridge.handle(NOTE_INSTRUCTION)
        self.assertEqual(reply["status"], "blocked")
        self.assertIsNone(reply["pending_token"])
        self.assertEqual(_note_count(app), 0)

    def test_declined_confirmation_never_writes(self):
        app = _app()
        bridge = _bridge(app, _table_with("create_note", CONFIRM))
        first = bridge.handle(NOTE_INSTRUCTION)
        self.assertEqual(first["status"], "needs_confirmation")
        bridge.decline(first["pending_token"])
        self.assertEqual(_note_count(app), 0)
        self.assertEqual(bridge.pending_count(), 0)

    def test_lock_flipping_after_the_policy_gate_blocks_execution(self):
        app = _app()
        state = {"locked": False}
        bridge = _bridge(app, _table_with("create_note", CONFIRM),
                         lock_provider=lambda: state["locked"])
        first = bridge.handle(NOTE_INSTRUCTION)
        self.assertEqual(first["status"], "needs_confirmation")
        state["locked"] = True
        reply = bridge.confirm(first["pending_token"])
        self.assertEqual(reply["status"], "locked")
        self.assertEqual(_note_count(app), 0)


if __name__ == "__main__":
    unittest.main()
