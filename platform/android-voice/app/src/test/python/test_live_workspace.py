"""Tests for Engineer 5: Jumi Live Workspace renderer + manager guards.

Everything is derived from real CopilotLiveManager records. The renderer
must never invent events, previews, agents, or control availability:
preview blocks appear only when a receipt carries a real payload key,
agent activity only when a receipt attributes an agent, and controls
mirror the manager guards (terminal workspaces cannot be mutated).
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime.copilot_live import (
    CopilotLiveManager,
    CopilotMode,
    LiveTimelineEvent,
    WorkspaceStatus,
    build_live_workspace_view,
    controls_availability,
    preview_blocks,
    preview_state,
    timeline_entry,
)
from jumi_runtime.copilot_live.workspace import TERMINAL_WORKSPACE_STATUSES


class LiveWorkspaceFixture(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.manager = CopilotLiveManager(
            self.root / "copilot_state.json", app_private_root=self.root
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _ws(self, mode=CopilotMode.BACKGROUND, title="Repo analysis"):
        return self.manager.create_workspace(title=title, mode=mode)


class TestManagerGuards(LiveWorkspaceFixture):
    def test_pause_resume_takeover_sequence_still_works(self) -> None:
        # The seated takeover roundtrip must keep passing after tightening.
        ws = self._ws(CopilotMode.INDEPENDENT_WORKSPACE)
        self.manager.pause(ws.workspace_id)
        self.assertEqual(self.manager.get_workspace(ws.workspace_id).status, WorkspaceStatus.PAUSED)
        self.manager.resume(ws.workspace_id)
        self.assertEqual(self.manager.get_workspace(ws.workspace_id).status, WorkspaceStatus.RUNNING)
        self.manager.take_control(ws.workspace_id)
        self.assertEqual(self.manager.get_workspace(ws.workspace_id).status, WorkspaceStatus.USER_CONTROL)
        self.manager.continue_in_background(ws.workspace_id)
        after = self.manager.get_workspace(ws.workspace_id)
        self.assertEqual(after.mode, CopilotMode.BACKGROUND)
        self.assertEqual(after.status, WorkspaceStatus.RUNNING)
        self.manager.stop(ws.workspace_id)
        self.assertEqual(self.manager.get_workspace(ws.workspace_id).status, WorkspaceStatus.CANCELLED)

    def test_terminal_workspaces_reject_mutating_controls(self) -> None:
        ws = self._ws()
        self.manager.stop(ws.workspace_id)
        for control in (
            self.manager.pause,
            self.manager.take_control,
            self.manager.continue_in_background,
        ):
            with self.assertRaises(RuntimeError):
                control(ws.workspace_id)
        with self.assertRaises(RuntimeError):
            self.manager.resume(ws.workspace_id)
        self.assertIn(WorkspaceStatus.CANCELLED, TERMINAL_WORKSPACE_STATUSES)

    def test_stop_is_idempotent_and_preserves_revocation(self) -> None:
        ws = self._ws()
        self.manager.revoke_all_and_stop()
        self.assertEqual(
            self.manager.get_workspace(ws.workspace_id).status,
            WorkspaceStatus.STOPPED_REVOKED,
        )
        # Stop after revoke must NOT rewrite stopped_revoked -> cancelled.
        self.manager.stop(ws.workspace_id)
        self.assertEqual(
            self.manager.get_workspace(ws.workspace_id).status,
            WorkspaceStatus.STOPPED_REVOKED,
        )
        with self.assertRaises(PermissionError):
            self.manager.resume(ws.workspace_id)

    def test_stop_idempotent_on_cancelled(self) -> None:
        ws = self._ws()
        self.manager.stop(ws.workspace_id)
        self.manager.stop(ws.workspace_id)  # must not raise
        self.assertEqual(self.manager.get_workspace(ws.workspace_id).status, WorkspaceStatus.CANCELLED)

    def test_pause_idempotent_and_resume_running_noop(self) -> None:
        ws = self._ws()
        self.manager.resume(ws.workspace_id)  # already running: no-op
        self.assertEqual(self.manager.get_workspace(ws.workspace_id).status, WorkspaceStatus.RUNNING)
        self.manager.pause(ws.workspace_id)
        self.manager.pause(ws.workspace_id)  # already paused: no-op
        self.assertEqual(self.manager.get_workspace(ws.workspace_id).status, WorkspaceStatus.PAUSED)


class TestPreviewState(LiveWorkspaceFixture):
    def test_preview_states_are_honest(self) -> None:
        bg = self._ws(CopilotMode.BACKGROUND)
        self.assertEqual(preview_state(bg), "unavailable")

        indep = self._ws(CopilotMode.INDEPENDENT_WORKSPACE)
        self.assertEqual(preview_state(indep), "unavailable")

        shared = self.manager.create_workspace(
            title="Shared", mode=CopilotMode.SHARED_SCREEN, shared_screen_consent=True
        )
        self.assertEqual(preview_state(shared), "visible_live")

        self.manager.stop(shared.workspace_id)
        self.assertEqual(preview_state(self.manager.get_workspace(shared.workspace_id)), "stopped")

    def test_no_consent_shared_record_is_consent_required(self) -> None:
        # Manually built record (manager refuses to create this state):
        # renderer must still report consent_required, never visible_live.
        record = self._ws(CopilotMode.BACKGROUND)
        record.mode = CopilotMode.SHARED_SCREEN
        record.shared_screen_consent = False
        record.shared_screen_preview_active = False
        self.assertEqual(preview_state(record), "consent_required")


class TestTimelineAndPreviews(LiveWorkspaceFixture):
    def test_timeline_entry_resanitizes_hidden_reasoning(self) -> None:
        record = self._ws()
        event = LiveTimelineEvent(
            step_index=1,
            timestamp_epoch=0.0,
            label="Inspect files",
            status="completed",
            permission_detail="project_read",
            local_execution=True,
            activity_receipt={
                "hidden_reasoning": "SECRET",
                "thought": "SECRET2",
                "api_key": "sk-secret",
                "files": 3,
            },
        )
        entry = timeline_entry(event)
        self.assertNotIn("hidden_reasoning", entry["activity_receipt"])
        self.assertNotIn("thought", entry["activity_receipt"])
        self.assertEqual(entry["activity_receipt"]["api_key"], "[REDACTED]")
        self.assertNotIn("SECRET", entry["receipt_summary"])
        self.assertIsNone(entry["agent"])
        self.assertEqual(entry["preview_blocks"], [])
        self.assertEqual(entry["activity_receipt"]["files"], 3)

    def test_preview_blocks_only_from_real_payload_keys(self) -> None:
        self.assertEqual(preview_blocks({"files": 2}), [])
        self.assertEqual(preview_blocks({"terminal_output": ""}), [])
        blocks = preview_blocks(
            {
                "terminal_output": "test ok",
                "files_changed": ["a.py", "b.py"],
                "tests": {"passed": 3},
            }
        )
        self.assertEqual([b["kind"] for b in blocks], ["terminal", "files", "tests"])
        self.assertIn("a.py", blocks[1]["text"])
        self.assertIn('"passed": 3', blocks[2]["text"])

    def test_view_from_real_manager_records(self) -> None:
        ws = self._ws(CopilotMode.INDEPENDENT_WORKSPACE, title="Clone repo")
        self.manager.record_step(
            ws.workspace_id,
            label="Inspect repo",
            status="active",
            permission_detail="isolated_workspace_no_personal_memory",
            activity_receipt={"agent": "research", "terminal_output": "ls done"},
        )
        self.manager.record_step(
            ws.workspace_id,
            label="Run tests",
            status="completed",
            permission_detail="test_runner",
            activity_receipt={"agent_role": "review", "test_result": "8 passed"},
        )
        view = build_live_workspace_view(self.manager.get_workspace(ws.workspace_id))
        self.assertEqual(view["title"], "Clone repo")
        self.assertEqual(view["preview_state"], "unavailable")
        self.assertEqual(view["file_access_scope"], "project_only")
        self.assertEqual(view["data_location"], "on_device_app_private")
        self.assertEqual(view["network_access"], "not_used_by_workspace_state")
        self.assertEqual(view["completed_count"], 1)
        self.assertEqual(view["total_steps"], 2)
        self.assertEqual(view["timeline"][0]["agent"], "research")
        self.assertEqual(view["timeline"][0]["preview_blocks"][0]["kind"], "terminal")
        self.assertEqual(view["timeline"][1]["preview_blocks"][0]["kind"], "tests")
        agents = {row["agent"]: row for row in view["agent_activity"]}
        self.assertEqual(set(agents), {"research", "review"})
        self.assertEqual(agents["review"]["last_label"], "Run tests")
        self.assertEqual(agents["review"]["last_status"], "completed")

    def test_agent_activity_empty_without_attribution(self) -> None:
        ws = self._ws()
        self.manager.record_step(
            ws.workspace_id,
            label="SEO audit report ready",
            status="completed",
            permission_detail="observed_signals_only",
            activity_receipt={"score": 82, "critical": 1},
        )
        view = build_live_workspace_view(self.manager.get_workspace(ws.workspace_id))
        self.assertEqual(view["agent_activity"], [])
        self.assertIsNone(view["timeline"][0]["agent"])
        self.assertEqual(view["timeline"][0]["preview_blocks"], [])

    def test_empty_timeline_view(self) -> None:
        ws = self._ws()
        view = build_live_workspace_view(ws)
        self.assertEqual(view["timeline"], [])
        self.assertEqual(view["agent_activity"], [])
        self.assertEqual(view["total_steps"], 0)
        self.assertTrue(view["controls"]["watch"])


class TestControlsAvailability(LiveWorkspaceFixture):
    def test_controls_matrix(self) -> None:
        ws = self._ws()
        running = controls_availability(self.manager.get_workspace(ws.workspace_id))
        self.assertEqual(
            running,
            {
                "watch": True,
                "pause": True,
                "resume": False,
                "stop": True,
                "take_control": True,
                "continue_in_background": False,  # already background+running
            },
        )

        self.manager.pause(ws.workspace_id)
        paused = controls_availability(self.manager.get_workspace(ws.workspace_id))
        self.assertFalse(paused["pause"])
        self.assertTrue(paused["resume"])
        self.assertTrue(paused["continue_in_background"])

        self.manager.resume(ws.workspace_id)
        self.manager.take_control(ws.workspace_id)
        taken = controls_availability(self.manager.get_workspace(ws.workspace_id))
        self.assertFalse(taken["take_control"])
        self.assertTrue(taken["resume"])
        self.assertTrue(taken["stop"])

        self.manager.stop(ws.workspace_id)
        stopped = controls_availability(self.manager.get_workspace(ws.workspace_id))
        self.assertEqual(
            stopped,
            {
                "watch": True,
                "pause": False,
                "resume": False,
                "stop": False,
                "take_control": False,
                "continue_in_background": False,
            },
        )


class TestBridgeShape(LiveWorkspaceFixture):
    def test_copilot_status_includes_live_fields_keeps_existing(self) -> None:
        from jumi_runtime import android_bridge

        ws = self.manager.create_workspace(
            title="Shared", mode=CopilotMode.SHARED_SCREEN, shared_screen_consent=True
        )
        self.manager.record_step(
            ws.workspace_id,
            label="Run tests",
            status="completed",
            permission_detail="test_runner",
            activity_receipt={"agent": "review", "test_result": "5 passed"},
        )

        class _Hub:
            copilot = self.manager

        orig = android_bridge._ensure_hub
        try:
            android_bridge._ensure_hub = lambda: _Hub()
            reply = android_bridge.copilot_status()
        finally:
            android_bridge._ensure_hub = orig
        self.assertTrue(reply["ok"], reply)
        row = json.loads(reply["workspaces_json"])[0]
        # Existing fields preserved.
        self.assertTrue(row["shared_screen_consent"])
        self.assertTrue(row["preview_active"])
        self.assertEqual(row["data_location"], "on_device_app_private")
        self.assertEqual(row["timeline"][0]["label"], "Run tests")
        # New Live Workspace fields, all from the real record.
        self.assertEqual(row["preview_state"], "visible_live")
        self.assertIn("controls", row)
        self.assertTrue(row["controls"]["watch"])
        self.assertEqual(row["timeline"][0]["agent"], "review")
        self.assertEqual(row["timeline"][0]["preview_blocks"][0]["kind"], "tests")
        self.assertEqual(row["agent_activity"][0]["agent"], "review")


if __name__ == "__main__":
    unittest.main()
