"""Unit tests for Work 4: Jumi Network durable group membership, fan-out & relay."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime.network_groups import (
    CloudflareRelayClient,
    GroupMembershipStore,
    build_public_invite_qr_payload,
    fan_out_encrypted,
)


class TestNetworkGroups(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.store_path = self.root / "group_members.json"
        self.store = GroupMembershipStore(
            self.store_path,
            app_private_root=self.root,
            owner_peer_id="owner_1",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_durable_membership_persistence_and_restore_on_restart(self) -> None:
        self.store.add_member(
            actor_peer_id="owner_1",
            peer_id="peer_alice",
            display_name="Alice",
            pinned_public_key_b64="PUB_ALICE_PINNED",
        )
        self.store.grant_project(actor_peer_id="owner_1", peer_id="peer_alice", project_id="proj_alpha")

        restarted = GroupMembershipStore(
            self.store_path,
            app_private_root=self.root,
            owner_peer_id="owner_1",
        )
        ok_a, _ = restarted.is_authorized_for_project(
            peer_id="peer_alice",
            project_id="proj_alpha",
            presented_public_key_b64="PUB_ALICE_PINNED",
        )
        ok_b, reason_b = restarted.is_authorized_for_project(
            peer_id="peer_alice",
            project_id="proj_beta",
            presented_public_key_b64="PUB_ALICE_PINNED",
        )
        self.assertTrue(ok_a)
        self.assertFalse(ok_b)
        self.assertEqual(reason_b, "missing_project_grant")

    def test_owner_only_rbac_and_revoke_on_remove(self) -> None:
        self.store.add_member(
            actor_peer_id="owner_1",
            peer_id="peer_bob",
            display_name="Bob",
            pinned_public_key_b64="PUB_BOB",
        )
        self.store.grant_project(actor_peer_id="owner_1", peer_id="peer_bob", project_id="proj_alpha")

        with self.assertRaises(PermissionError):
            self.store.add_member(
                actor_peer_id="peer_bob",
                peer_id="peer_eve",
                display_name="Eve",
                pinned_public_key_b64="PUB_EVE",
            )

        self.store.remove_member(actor_peer_id="owner_1", peer_id="peer_bob")
        member = self.store.get_member("peer_bob")
        assert member is not None
        self.assertTrue(member.revoked)
        self.assertEqual(member.project_grants, frozenset())

        ok, reason = self.store.is_authorized_for_project(
            peer_id="peer_bob",
            project_id="proj_alpha",
            presented_public_key_b64="PUB_BOB",
        )
        self.assertFalse(ok)
        self.assertEqual(reason, "member_revoked")

    def test_public_qr_invite_blocks_phone_numbers(self) -> None:
        qr = build_public_invite_qr_payload(
            group_id="grp_demo",
            owner_public_key_b64="PUB_OWNER_ABC",
            relay_endpoint="https://relay.jumi.example/v1",
        )
        self.assertEqual(qr["scheme"], "jumi-e2e-invite-v1")

        with self.assertRaises(ValueError):
            build_public_invite_qr_payload(
                group_id="+8801712345678",
                owner_public_key_b64="PUB_OWNER_ABC",
                relay_endpoint="https://relay.jumi.example/v1",
            )

    def test_per_recipient_fan_out_and_relay_extra_key_rejection(self) -> None:
        self.store.add_member(
            actor_peer_id="owner_1",
            peer_id="owner_1",
            display_name="Owner",
            pinned_public_key_b64="PUB_OWNER",
            role="owner",
        )
        self.store.add_member(
            actor_peer_id="owner_1",
            peer_id="peer_a",
            display_name="Member A",
            pinned_public_key_b64="PUB_A",
        )
        self.store.add_member(
            actor_peer_id="owner_1",
            peer_id="peer_b",
            display_name="Member B",
            pinned_public_key_b64="PUB_B",
        )
        self.store.grant_project(actor_peer_id="owner_1", peer_id="owner_1", project_id="proj_x")
        self.store.grant_project(actor_peer_id="owner_1", peer_id="peer_a", project_id="proj_x")
        # peer_b intentionally NOT granted proj_x

        envelopes = fan_out_encrypted(
            store=self.store,
            group_id="grp_1",
            project_id="proj_x",
            sender_peer_id="owner_1",
            sender_pub_b64="PUB_OWNER",
            plaintext="status:ok",
            encrypt_fn=lambda pub, pt: (f"ENC({pub}:{pt})", "nonce123456"),
        )
        self.assertEqual([e.recipient_peer_id for e in envelopes], ["peer_a"])

        acked: list[str] = []
        raw_batch = [
            {
                "envelope_id": "env_ok",
                "group_id": "grp_1",
                "project_id": "proj_x",
                "sender_peer_id": "peer_a",
                "sender_pub_b64": "PUB_A",
                "recipient_peer_id": "owner_1",
                "ciphertext_b64": "ENC(hello)",
                "nonce_b64": "n1",
            },
            {
                "envelope_id": "env_extra_key",
                "group_id": "grp_1",
                "project_id": "proj_x",
                "sender_peer_id": "peer_a",
                "sender_pub_b64": "PUB_A",
                "recipient_peer_id": "owner_1",
                "ciphertext_b64": "ENC(hello)",
                "nonce_b64": "n2",
                "phone_number": "+8801712345678",
            },
            {
                "envelope_id": "env_wrong_pin",
                "group_id": "grp_1",
                "project_id": "proj_x",
                "sender_peer_id": "peer_a",
                "sender_pub_b64": "PUB_SPOOFED",
                "recipient_peer_id": "owner_1",
                "ciphertext_b64": "ENC(hello)",
                "nonce_b64": "n3",
            },
        ]
        client = CloudflareRelayClient(
            store=self.store,
            poll_fn=lambda: raw_batch,
            ack_delete_fn=lambda eid: acked.append(eid),
            decrypt_fn=lambda _pub, ct, _nonce: ct.removeprefix("ENC(").removesuffix(")"),
        )
        accepted, rejected = client.poll_and_process()
        self.assertEqual(len(accepted), 1)
        self.assertEqual(accepted[0]["envelope_id"], "env_ok")
        self.assertEqual(acked, ["env_ok"])
        self.assertEqual(len(rejected), 2)
        reasons = {r["envelope_id"]: r["reason"] for r in rejected}
        self.assertIn("extra_keys_rejected", reasons["env_extra_key"])
        self.assertEqual(reasons["env_wrong_pin"], "pinned_key_mismatch")


if __name__ == "__main__":
    unittest.main()
