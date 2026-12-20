"""Product Recovery menu/contextual tests (Engineer 2 portion).

Covers the contextual navigation intents only:
- "github repo run koro" (no URL) -> open_pocket_runtime, navigation
  to the existing Pocket Runtime screen, nothing fetched/cloned/run.
- "Rafi-r Jumi-r sathe connect koro" -> open_network_connect,
  navigation to the existing Network (Shared Projects) screen,
  nothing connected.
- The URL repo branch keeps precedence (pocket_inspect_repo), and
  Wi-Fi / bare-connect phrasing stays unknown.
- The android_bridge hub voice wire carries the closed-set
  "navigation" label only on a navigation-open reply; locked stays
  blocked and other hub replies keep their exact shipped key set.

The explicit Details Menu/Settings rows are Kotlin view wiring to
existing handlers (onOpenSharedProjects / onOpenCopilotLive /
permission + memory panels); they are compile-checked by CI, not
exercised here. Focus has no row: Personal Rules focus windows are
Python-store-only with no Android destination to open.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime import android_bridge as bridge
from jumi_runtime.jumi_hub import JumiHub
from jumi_runtime.jumi_hub.hub import parse_jumi_command
from jumi_runtime.phone_control import PermissionState


class TestParseContextualNavigation(unittest.TestCase):
    def test_github_repo_run_without_url_opens_pocket(self) -> None:
        parsed = parse_jumi_command("Jumi, amar GitHub repo run koro")
        self.assertEqual(parsed.intent, "open_pocket_runtime")
        self.assertEqual(parsed.params["destination"], "pocket_runtime")
        self.assertEqual(parsed.params["target"], "repo_import")

    def test_repo_open_variants(self) -> None:
        for text in (
            "github repo kholo",
            "open github repo",
            "repo import koro",
            "amar repo ta chalao",
        ):
            self.assertEqual(
                parse_jumi_command(text).intent, "open_pocket_runtime", text
            )

    def test_url_repo_keeps_inspect_precedence(self) -> None:
        parsed = parse_jumi_command(
            "github repo run koro https://github.com/example/demo"
        )
        self.assertEqual(parsed.intent, "pocket_inspect_repo")
        self.assertEqual(parsed.params["url"], "https://github.com/example/demo")

    def test_connect_person_opens_network_with_person(self) -> None:
        parsed = parse_jumi_command("Rafi-r Jumi-r sathe connect koro")
        self.assertEqual(parsed.intent, "open_network_connect")
        self.assertEqual(parsed.params["destination"], "jumi_network")
        self.assertEqual(parsed.params["target"], "connect")
        self.assertEqual(parsed.params["person"], "rafi")

    def test_connect_without_person_still_opens_network(self) -> None:
        parsed = parse_jumi_command("Jumi network e connect koro")
        self.assertEqual(parsed.intent, "open_network_connect")
        self.assertEqual(parsed.params.get("person", ""), "")

    def test_wifi_and_bare_connect_are_not_network_navigation(self) -> None:
        self.assertEqual(parse_jumi_command("wifi connect koro").intent, "unknown")
        self.assertEqual(parse_jumi_command("connect koro").intent, "unknown")

    def test_repo_word_without_open_action_stays_unknown(self) -> None:
        self.assertEqual(parse_jumi_command("amar github repo").intent, "unknown")


class TestExecuteContextualNavigation(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.hub = JumiHub(
            self.root,
            initial_permissions=PermissionState(usage_access_enabled=True),
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_pocket_navigation_creates_no_workspace(self) -> None:
        before = self.hub.copilot.list_workspaces()
        result = self.hub.execute_command("github repo run koro")
        self.assertEqual(result.intent, "open_pocket_runtime")
        self.assertEqual(result.status, "navigation_opened")
        self.assertIsNone(result.workspace_id)
        self.assertEqual(result.detail["destination"], "pocket_runtime")
        self.assertEqual(result.detail["target"], "repo_import")
        self.assertEqual(result.detail["android_activity"], "PocketRuntimeActivity")
        self.assertTrue(result.detail["permission_gate_intact"])
        self.assertTrue(result.detail["navigation_only"])
        self.assertTrue(result.audit_chain_ok)
        self.assertEqual(self.hub.copilot.list_workspaces(), before)

    def test_network_navigation_creates_no_workspace(self) -> None:
        before = self.hub.copilot.list_workspaces()
        result = self.hub.execute_command("Rafi-r Jumi-r sathe connect koro")
        self.assertEqual(result.intent, "open_network_connect")
        self.assertEqual(result.status, "navigation_opened")
        self.assertEqual(result.detail["destination"], "jumi_network")
        self.assertEqual(result.detail["android_activity"], "SharedProjectsActivity")
        self.assertEqual(result.detail["person"], "rafi")
        self.assertTrue(result.detail["navigation_only"])
        self.assertEqual(self.hub.copilot.list_workspaces(), before)


class TestBridgeNavigationWire(unittest.TestCase):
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

    def tearDown(self) -> None:
        try:
            bridge.close_storage()
        except Exception:  # noqa: BLE001
            pass
        self._tmp.cleanup()

    def test_pocket_navigation_wire_label(self) -> None:
        reply = bridge._hub_voice_reply("github repo run koro", False)
        self.assertIsNotNone(reply)
        self.assertEqual(reply["status"], "succeeded", reply)
        self.assertEqual(reply["navigation"], "pocket_runtime")

    def test_network_navigation_wire_label_and_spoken(self) -> None:
        reply = bridge._hub_voice_reply("Rafi-r Jumi-r sathe connect koro", False)
        self.assertIsNotNone(reply)
        self.assertEqual(reply["status"], "succeeded", reply)
        self.assertEqual(reply["navigation"], "jumi_network")
        self.assertIn("rafi", reply["spoken"].lower())

    def test_navigation_via_handle(self) -> None:
        reply = bridge.handle("github repo run koro", False)
        self.assertEqual(reply["status"], "succeeded", reply)
        self.assertEqual(reply.get("navigation"), "pocket_runtime")

    def test_locked_navigation_blocked_without_label(self) -> None:
        reply = bridge._hub_voice_reply("github repo run koro", True)
        self.assertIsNotNone(reply)
        self.assertEqual(reply["status"], "blocked")
        self.assertNotIn("navigation", reply)

    def test_non_navigation_hub_reply_keeps_shipped_key_set(self) -> None:
        reply = bridge._hub_voice_reply("Instagram 20 min limit dao", False)
        self.assertIsNotNone(reply)
        self.assertEqual(set(reply.keys()), {"spoken", "status", "pending_token"})

    def test_hub_execute_detail_carries_destination(self) -> None:
        res = bridge.hub_execute("github repo run koro", "")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["intent"], "open_pocket_runtime")
        self.assertEqual(res["status"], "navigation_opened")
        detail = json.loads(res["detail_json"])
        self.assertEqual(detail["destination"], "pocket_runtime")
        self.assertTrue(detail["navigation_only"])


if __name__ == "__main__":
    unittest.main()
