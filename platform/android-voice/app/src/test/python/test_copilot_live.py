"""Unit tests for Work 2: Live View + Independent Workspace (Copilot)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime.copilot_live import ControlOwner, CopilotLiveManager, CopilotMode, WorkspaceStatus


class TestCopilotLive(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.state_path = self.root / "copilot_state.json"
        self.manager = CopilotLiveManager(self.state_path, app_private_root=self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_three_modes_consent_and_memory_isolation(self) -> None:
        indep = self.manager.create_workspace(
            title="Build Static Site",
            mode=CopilotMode.INDEPENDENT_WORKSPACE,
            allow_personal_memory=True,  # must be forced False in independent mode
        )
        self.assertFalse(indep.allow_personal_memory)

        with self.assertRaises(PermissionError):
            self.manager.create_workspace(
                title="Shared Screen Session",
                mode=CopilotMode.SHARED_SCREEN,
                shared_screen_consent=False,
            )

        shared = self.manager.create_workspace(
            title="Shared Screen Session",
            mode=CopilotMode.SHARED_SCREEN,
            shared_screen_consent=True,
        )
        self.assertTrue(shared.shared_screen_preview_active)

    def test_timeline_strips_hidden_reasoning_and_persists_state(self) -> None:
        ws = self.manager.create_workspace(title="Analyze Repo", mode=CopilotMode.BACKGROUND)
        ev = self.manager.record_step(
            ws.workspace_id,
            label="Scan dependencies",
            status="completed",
            permission_detail="app_private_read",
            activity_receipt={
                "files_scanned": 12,
                "hidden_reasoning": "SECRET_COT",
                "thought": "INTERNAL_THOUGHT",
                "api_key": "sk-secret",
            },
            local_execution=True,
        )
        self.assertNotIn("hidden_reasoning", ev.activity_receipt)
        self.assertNotIn("thought", ev.activity_receipt)
        self.assertEqual(ev.activity_receipt["api_key"], "[REDACTED]")

        reloaded = CopilotLiveManager(self.state_path, app_private_root=self.root)
        got = reloaded.get_workspace(ws.workspace_id)
        self.assertEqual(got.completed_steps, ["Scan dependencies"])
        self.assertEqual(len(got.timeline), 1)

    def test_controls_take_control_no_conflicting_input_and_continue_bg(self) -> None:
        ws = self.manager.create_workspace(
            title="Guided Task",
            mode=CopilotMode.SHARED_SCREEN,
            shared_screen_consent=True,
        )
        self.manager.take_control(ws.workspace_id)
        jumi_ok, reason = self.manager.request_input(ws.workspace_id, actor=ControlOwner.JUMI)
        self.assertFalse(jumi_ok)
        self.assertEqual(reason, "input_locked_by_user")
        user_ok, _ = self.manager.request_input(ws.workspace_id, actor=ControlOwner.USER)
        self.assertTrue(user_ok)

        self.manager.pause(ws.workspace_id)
        self.assertEqual(self.manager.get_workspace(ws.workspace_id).status, WorkspaceStatus.PAUSED)

        self.manager.continue_in_background(ws.workspace_id)
        after = self.manager.get_workspace(ws.workspace_id)
        self.assertEqual(after.mode, CopilotMode.BACKGROUND)
        self.assertFalse(after.shared_screen_preview_active)
        self.assertEqual(after.control_owner, ControlOwner.JUMI)

    def test_revoke_all_stops_immediately_and_blocks_resume(self) -> None:
        ws = self.manager.create_workspace(title="BG Job", mode=CopilotMode.BACKGROUND)
        stopped = self.manager.revoke_all_and_stop()
        self.assertEqual(stopped, 1)
        self.assertEqual(self.manager.get_workspace(ws.workspace_id).status, WorkspaceStatus.STOPPED_REVOKED)
        with self.assertRaises(PermissionError):
            self.manager.resume(ws.workspace_id)


if __name__ == "__main__":
    unittest.main()
