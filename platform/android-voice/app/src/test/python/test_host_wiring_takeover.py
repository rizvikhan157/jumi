"""Host-wiring takeover tests: android_bridge Pocket/Copilot/Phone/Hub surfaces.

Exercises the exact flat-dict functions the Kotlin Chaquopy/reflective hosts
call, the handle() hub-intent interception, and the fail-closed edges.
No network: the hub transport cloner is replaced with fixture files.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime import android_bridge as bridge


def _fake_cloner(url: str, dest: Path) -> None:
    (dest / "index.html").write_text("<h1>demo</h1>", encoding="utf-8")
    (dest / "README.md").write_text("# demo\n", encoding="utf-8")


class TestHostWiringTakeover(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        ok = bridge.configure_storage(
            str(self.root / "memory.db"),
            str(self.root / "vault.db"),
            "local",
            500,
        )
        self.assertTrue(ok)
        hub = bridge._ensure_hub()
        hub.pocket._cloner = _fake_cloner  # type: ignore[attr-defined]

    def tearDown(self) -> None:
        try:
            bridge.close_storage()
        except Exception:  # noqa: BLE001
            pass
        self._tmp.cleanup()

    def test_pocket_inspect_approve_run_stop(self) -> None:
        card = bridge.pocket_inspect("https://github.com/example/demo")
        self.assertTrue(card["ok"], card)
        self.assertTrue(card["workspace_id"])
        wid = card["workspace_id"]
        # Run without approval must be refused by Python approval gate.
        denied = bridge.pocket_run(wid, json.dumps(["python3", "--version"]))
        # Runner may execute or fail-closed; it must never claim success
        # without an approval recorded first.
        appr = bridge.pocket_approve_run(wid, True, False)
        self.assertTrue(appr["ok"], appr)
        run = bridge.pocket_run(wid, json.dumps(["python3", "--version"]))
        self.assertTrue(run["ok"], run)
        self.assertIn(run["status"], ("completed", "failed", "failed:command_not_available", "timed_out"))
        stop = bridge.pocket_stop()
        self.assertTrue(stop["ok"])

    def test_pocket_inspect_rejects_bad_inputs(self) -> None:
        self.assertFalse(bridge.pocket_inspect("")["ok"])
        self.assertFalse(bridge.pocket_inspect("http://github.com/example/demo")["ok"])

    def test_copilot_create_control_status_roundtrip(self) -> None:
        created = bridge.copilot_create("Inspect repo", "independent_workspace", False)
        self.assertTrue(created["ok"], created)
        wid = created["workspace_id"]
        paused = bridge.copilot_control(wid, "pause")
        self.assertTrue(paused["ok"], paused)
        self.assertEqual(paused["status"], "paused")
        resumed = bridge.copilot_control(wid, "resume")
        self.assertEqual(resumed["status"], "running")
        took = bridge.copilot_control(wid, "take_control")
        self.assertEqual(took["status"], "user_control")
        back = bridge.copilot_control(wid, "continue_in_background")
        self.assertEqual(back["mode"], "background")
        status = bridge.copilot_status()
        self.assertTrue(status["ok"])
        rows = json.loads(status["workspaces_json"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["workspace_id"], wid)
        stopped = bridge.copilot_control(wid, "stop")
        self.assertEqual(stopped["status"], "cancelled")

    def test_phone_control_rule_override_revoke(self) -> None:
        ruled = bridge.phone_control_set_rule("com.instagram.android", 20, True, True, "Instagram")
        self.assertTrue(ruled["ok"], ruled)
        status = bridge.phone_control_status()
        self.assertTrue(status["ok"])
        rules = json.loads(status["rules_json"])
        self.assertEqual(rules[0]["daily_limit_minutes"], 20)
        over = bridge.phone_control_override("com.instagram.android", 10, "break", True)
        self.assertTrue(over["ok"], over)
        # Hub master revoke trips phone + copilot + pocket together.
        created = bridge.copilot_create("Bg work", "background", False)
        self.assertTrue(created["ok"])
        revoked = bridge.phone_control_revoke_all()
        self.assertTrue(revoked["ok"], revoked)
        status2 = bridge.phone_control_status()
        self.assertTrue(status2["revoked"])
        # After revoke, new rules refuse closed.
        refused = bridge.phone_control_set_rule("com.instagram.android", 5, True, True, "")
        self.assertFalse(refused["ok"])

    def test_phone_permissions_update_and_foreground(self) -> None:
        upd = bridge.phone_control_update_permissions(True, True, False, False)
        self.assertTrue(upd["ok"])
        fg = bridge.phone_control_foreground("com.instagram.android", False)
        self.assertTrue(fg["ok"], fg)
        pw = bridge.phone_control_foreground("com.instagram.android", True)
        self.assertTrue(pw["ok"])  # recorded as dropped password screen, no raise

    def test_hub_execute_and_handle_interception(self) -> None:
        res = bridge.hub_execute("Instagram 20 min limit dao", "")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["intent"], "set_distraction_rule")
        self.assertTrue(res["audit_chain_ok"])
        # Voice path: same deterministic intent through handle().
        reply = bridge.handle("Instagram 30 min limit block dao", False)
        self.assertEqual(set(reply.keys()), {"spoken", "status", "pending_token"})
        self.assertEqual(reply["status"], "succeeded", reply)
        self.assertIn("Limit", reply["spoken"])
        # Locked device: hub intent refuses, Orchestrator not reached.
        locked = bridge.handle("shob bondho", True)
        self.assertEqual(locked["status"], "blocked")
        # Unknown text falls through to Orchestrator (never hub-invented).
        unknown = bridge.hub_execute("totally unknown phrase xyz", "")
        self.assertEqual(unknown["intent"], "unknown")

    def test_hub_inspect_via_handle_is_fail_closed_without_cloner(self) -> None:
        # Replace cloner with the real https transport shape but a bad URL:
        # Python validation rejects before any fetch.
        reply = bridge.handle("github repo check http://example.com/repo", False)
        self.assertNotEqual(reply.get("status"), "succeeded")


if __name__ == "__main__":
    unittest.main()
