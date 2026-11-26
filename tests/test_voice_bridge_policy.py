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


# ---------------------------------------------------------------------------
# The SHIPPED policy, driven end-to-end through VoiceBridge
#
# Earlier tests install a synthetic policy table to exercise the gate. These
# use ``ToolPolicyTable.builtin()`` unchanged, so they prove the behaviour the
# user actually gets: ordinary notes run directly, reminders require approval.
# ---------------------------------------------------------------------------

REMINDER_INSTRUCTION = "remind me to call the bank"
REMINDER_PLAN = {
    "version": "jumi-agent-plan-v1",
    "tool": "reminder_create",
    "arguments": {"reminder_id": "rem-1", "title": "call the bank",
                  "due_at": "2026-11-27T09:00:00+06:00"},
    "rationale": "Deterministic plan for the shipped-policy test.",
}


def _shipped_bridge(app, **kwargs) -> VoiceBridge:
    """A bridge with the real built-in policy table and both plans wired."""
    kwargs.setdefault("brain", MockBrainAdapter(
        {NOTE_INSTRUCTION: NOTE_PLAN, REMINDER_INSTRUCTION: REMINDER_PLAN}))
    return VoiceBridge(app, **kwargs)


def _reminder_count(app: JumiApplication) -> int:
    return app.reminders._count()


class ShippedConfirmationPolicyTests(unittest.TestCase):
    def test_ordinary_note_executes_directly_with_no_confirmation(self):
        """Founder rule 1: ordinary note creation must not prompt."""
        app = _app()
        bridge = _shipped_bridge(app)
        reply = bridge.handle(NOTE_INSTRUCTION)
        self.assertEqual(reply["status"], "succeeded")
        self.assertIsNone(reply["pending_token"])
        self.assertEqual(_note_count(app), 1)

    def test_sensitive_write_requires_explicit_confirmation(self):
        """Founder rule 2: a risky write must be approved before it runs."""
        app = _app()
        bridge = _shipped_bridge(app)
        reply = bridge.handle(REMINDER_INSTRUCTION)
        self.assertEqual(reply["status"], "needs_confirmation")
        self.assertTrue(reply["pending_token"])
        # Nothing was executed while the user had not yet answered.
        self.assertEqual(_reminder_count(app), 0)

    def test_explicit_approval_executes_exactly_once(self):
        app = _app()
        bridge = _shipped_bridge(app)
        token = bridge.handle(REMINDER_INSTRUCTION)["pending_token"]
        reply = bridge.confirm(token)
        self.assertEqual(reply["status"], "succeeded")
        self.assertEqual(_reminder_count(app), 1)
        # Founder rule 3: a replayed token must never execute again.
        self.assertEqual(bridge.confirm(token)["status"], "expired")
        self.assertEqual(_reminder_count(app), 1)

    def test_denial_never_executes_the_protected_action(self):
        """Founder rule 3: denial must not execute."""
        app = _app()
        bridge = _shipped_bridge(app)
        token = bridge.handle(REMINDER_INSTRUCTION)["pending_token"]
        self.assertEqual(bridge.decline(token)["status"], "cancelled")
        self.assertEqual(_reminder_count(app), 0)
        # The token is gone; approving it afterwards cannot resurrect it.
        self.assertEqual(bridge.confirm(token)["status"], "expired")
        self.assertEqual(_reminder_count(app), 0)

    def test_expired_confirmation_never_executes(self):
        app = _app()
        bridge = _shipped_bridge(app)
        token = bridge.handle(REMINDER_INSTRUCTION)["pending_token"]
        entry = bridge._pending[token]
        entry.created_at -= 10_000
        self.assertEqual(bridge.confirm(token)["status"], "expired")
        self.assertEqual(_reminder_count(app), 0)

    def test_locked_state_rejection_preserves_the_users_approval(self):
        """A locked screen must not execute, and must not destroy the grant."""
        app = _app()
        bridge = _shipped_bridge(app)
        token = bridge.handle(REMINDER_INSTRUCTION)["pending_token"]
        self.assertEqual(bridge.confirm(token, locked=True)["status"], "locked")
        self.assertEqual(_reminder_count(app), 0)
        # The approval survives, so the user does not have to ask again.
        self.assertEqual(bridge.pending_count(), 1)
        self.assertEqual(bridge.confirm(token)["status"], "succeeded")
        self.assertEqual(_reminder_count(app), 1)

    def test_locked_device_refuses_the_write_before_confirmation(self):
        app = _app()
        bridge = _shipped_bridge(app)
        reply = bridge.handle(REMINDER_INSTRUCTION, locked=True)
        self.assertEqual(reply["status"], "locked")
        self.assertIsNone(reply["pending_token"])
        self.assertEqual(_reminder_count(app), 0)

    def test_unknown_or_unclassified_write_fails_closed(self):
        """Founder rule 4: nothing becomes safe by avoiding classification."""
        table = ToolPolicyTable.builtin()
        policy = table.get("delete_everything_forever")
        self.assertEqual(policy.decision, DENY)
        self.assertFalse(table.is_declared("delete_everything_forever"))

    def test_confirmation_does_not_leak_to_a_second_task(self):
        """Approving task A must not authorize task B."""
        app = _app()
        bridge = _shipped_bridge(app)
        token = bridge.handle(REMINDER_INSTRUCTION)["pending_token"]
        self.assertEqual(bridge.confirm(token)["status"], "succeeded")
        # A brand-new independent task is asked about again.
        second = bridge.handle(REMINDER_INSTRUCTION)
        self.assertEqual(second["status"], "needs_confirmation")
        self.assertNotEqual(second["pending_token"], token)
        self.assertEqual(_reminder_count(app), 1)

    def test_mismatched_arguments_cannot_reuse_an_approval(self):
        """The approval is bound to the exact plan, not to the tool."""
        app = _app()
        bridge = _shipped_bridge(app)
        token = bridge.handle(REMINDER_INSTRUCTION)["pending_token"]
        entry = bridge._pending[token]
        # Tamper with the stored plan after approval was requested, as a
        # compromised or buggy producer would.
        entry.candidate = {
            **entry.candidate,
            "arguments": {**entry.candidate["arguments"], "title": "wire the money"},
        }
        reply = bridge.confirm(token)
        # The digest binding must reject the swapped arguments.
        self.assertNotEqual(reply["status"], "succeeded")
        self.assertEqual(_reminder_count(app), 0)


if __name__ == "__main__":
    unittest.main()
