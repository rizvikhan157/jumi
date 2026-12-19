"""Completion: real-ledger group participants + Live View bridge fields.

Proves (code-level only, never a device claim):
  * GroupBook on the REAL NetworkPermissionLedger registers pinned
    members, so per-recipient encrypt/decrypt succeeds for each.
  * Removing a member revokes the owner grant AND unregisters the
    participant, so can_collaborate and publish exclude them.
  * Registration without a grant, and a grant without registration,
    both fail closed. A pending (not active) project fails closed.
  * Ledger export/import round-trips group participants; old
    snapshots without the field import with no participants.
  * copilot_status exposes shared_screen_consent + privacy fields,
    and CopilotLiveManager persistence is atomic-reloadable.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime.group_projects import GroupBook  # noqa: E402
from jumi_runtime.network import NetworkPermissionLedger, ResourceKind  # noqa: E402
from jumi_runtime.peer_e2e import PeerE2EBook  # noqa: E402

OWNER = "ownerC1"
M1 = "memberC1a"
M2 = "memberC1b"
PROJ = "grpC1"
FLOW = "flowC1"
PAIR = "pairC1"
TEXT = "completion hello"


def _real_books(members=(M1, M2)):
    ledger = NetworkPermissionLedger()
    books = {OWNER: PeerE2EBook(OWNER, ledger=ledger)}
    for m in members:
        books[m] = PeerE2EBook(m, ledger=ledger)
    for m in members:
        assert books[OWNER].register_peer(m, books[m].public_key_b64())[0]
        assert books[m].register_peer(OWNER, books[OWNER].public_key_b64())[0]
    return ledger, books


class TestGroupNetworkCompletion(unittest.TestCase):
    def test_real_ledger_publish_decrypt_and_remove(self):
        ledger, books = _real_books()
        book = GroupBook(ledger)
        ok, reason = book.create(PROJ, OWNER, [M1, M2], {M1, M2})
        self.assertEqual((ok, reason), (True, "ok"))
        self.assertTrue(ledger.can_collaborate(PROJ, M1, "read"))
        self.assertTrue(ledger.can_collaborate(PROJ, OWNER, "write"))
        result = book.publish(
            PROJ, OWNER, TEXT, books[OWNER].encrypt_text,
            flow_id=FLOW, pairing_id=PAIR, msg_prefix="gc1",
        )
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["sent"], 2)
        for entry in result["packets"]:
            plain, why = books[entry["peer_jumi"]].decrypt_packet(
                entry["packet"], sender_jumi=OWNER,
                recipient_jumi=entry["peer_jumi"], flow_id=FLOW,
                pairing_id=PAIR, msg_id=entry["msg_id"], project_id=PROJ,
            )
            self.assertEqual((plain, why), (TEXT, "ok"))
        # Remove M2: grant revoked + participant unregistered.
        ok, reason = book.remove_member(PROJ, OWNER, M2)
        self.assertEqual((ok, reason), (True, "ok"))
        self.assertFalse(ledger.can_collaborate(PROJ, M2, "read"))
        again = book.publish(
            PROJ, OWNER, TEXT, books[OWNER].encrypt_text,
            flow_id=FLOW, pairing_id=PAIR, msg_prefix="gc1r",
        )
        self.assertEqual([r["peer_jumi"] for r in again["results"]], [M1])

    def test_grant_without_registration_and_pending_fail_closed(self):
        ledger, _books = _real_books()
        # Active group project exists after create; ghost holds only a grant.
        book = GroupBook(ledger)
        self.assertEqual(book.create(PROJ, OWNER, [M1], {M1}), (True, "ok"))
        self.assertTrue(
            ledger.grant(OWNER, "ghostC1", ResourceKind.PROJECT, PROJ, ("read",)))
        self.assertFalse(ledger.can_collaborate(PROJ, "ghostC1", "read"))
        # Registration removal without grant revoke also fails (no grant).
        self.assertTrue(ledger.register_group_participants(PROJ, OWNER, ["soloC1"]))
        self.assertFalse(ledger.can_collaborate(PROJ, "soloC1", "read"))
        # Pending pairwise project: approved=False so participant gate denies.
        ledger.create_project("pendC1", OWNER, M1)
        self.assertTrue(
            ledger.grant(OWNER, M1, ResourceKind.PROJECT, "pendC1", ("read",)))
        self.assertFalse(ledger.can_collaborate("pendC1", M1, "read"))

    def test_snapshot_roundtrip_and_legacy_import(self):
        ledger, _books = _real_books()
        book = GroupBook(ledger)
        self.assertEqual(book.create(PROJ, OWNER, [M1, M2], {M1, M2}), (True, "ok"))
        state = ledger.export_state()
        restored = NetworkPermissionLedger.import_state(state)
        self.assertTrue(restored.can_collaborate(PROJ, M2, "read"))
        # Legacy snapshot: strip participants everywhere -> imports, denies.
        legacy = json.loads(json.dumps(state))
        for proj in legacy["projects"]:
            proj.pop("participants", None)
        old = NetworkPermissionLedger.import_state(legacy)
        self.assertFalse(old.can_collaborate(PROJ, M1, "read"))

    def test_copilot_status_privacy_fields_and_atomic_reload(self):
        from jumi_runtime import android_bridge
        from jumi_runtime.copilot_live import (
            CopilotLiveManager, CopilotMode,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = CopilotLiveManager(
                root / "copilot.json", app_private_root=root)
            ws = manager.create_workspace(
                title="Shared", mode=CopilotMode.SHARED_SCREEN,
                shared_screen_consent=True)
            manager.record_step(
                ws.workspace_id, label="Read project file",
                status="completed", permission_detail="project_read",
                activity_receipt={"files": 2})
            reloaded = CopilotLiveManager(
                root / "copilot.json", app_private_root=root)
            self.assertEqual(len(reloaded.list_workspaces()), 1)
            self.assertFalse((root / "copilot.tmp").exists())

            orig_hub = getattr(android_bridge, "_HUB", None)
            orig_ensure = android_bridge._ensure_hub

            class _Hub:
                copilot = reloaded

            try:
                android_bridge._ensure_hub = lambda: _Hub()
                reply = android_bridge.copilot_status()
            finally:
                android_bridge._ensure_hub = orig_ensure
            self.assertTrue(reply["ok"], reply)
            row = json.loads(reply["workspaces_json"])[0]
            self.assertTrue(row["shared_screen_consent"])
            self.assertTrue(row["preview_active"])
            self.assertEqual(row["data_location"], "on_device_app_private")
            self.assertIn("file_access_scope", row)
            self.assertIn("network_access", row)
            self.assertEqual(row["timeline"][0]["label"], "Read project file")


if __name__ == "__main__":
    unittest.main()
