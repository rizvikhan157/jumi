"""Durable app-private group membership store with owner-only RBAC and QR-only invites.

Security invariants:
- Persisted durably in app-private storage with atomic rename write + restore on restart.
- Owner-only add/remove/project-grant operations.
- Removing a member immediately revokes membership AND clears all PROJECT grants.
- Per-member PROJECT grants are strictly isolated (granting project A never grants B).
- Public QR E2E invite links ONLY — phone numbers are rejected in payloads/logs/relay/audit.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

_PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")


def contains_phone_number(value: Any) -> bool:
    """Detect phone-number-like strings to block leaking phone numbers into invites/relays."""
    if isinstance(value, str):
        # Ignore pure hex hashes / UUIDs without separators that might look long.
        if re.fullmatch(r"[0-9a-fA-F]{16,}", value.strip()):
            return False
        digits = re.sub(r"\D", "", value)
        if 8 <= len(digits) <= 15 and _PHONE_RE.search(value):
            return True
        return False
    if isinstance(value, Mapping):
        return any(contains_phone_number(k) or contains_phone_number(v) for k, v in value.items())
    if isinstance(value, (list, tuple, set, frozenset)):
        return any(contains_phone_number(i) for i in value)
    return False


def build_public_invite_qr_payload(*, group_id: str, owner_public_key_b64: str, relay_endpoint: str) -> dict[str, str]:
    """Build a public QR E2E invite payload containing zero phone numbers or private keys."""
    payload = {
        "scheme": "jumi-e2e-invite-v1",
        "group_id": group_id.strip(),
        "owner_pub_b64": owner_public_key_b64.strip(),
        "relay": relay_endpoint.strip(),
    }
    if not payload["group_id"] or not payload["owner_pub_b64"] or not payload["relay"].startswith("https://"):
        raise ValueError("Invalid public QR invite fields (relay must be https://).")
    if contains_phone_number(payload):
        raise ValueError("Phone numbers are strictly forbidden in public QR invite payloads.")
    return payload


@dataclass(frozen=True)
class GroupMember:
    peer_id: str
    display_name: str
    pinned_public_key_b64: str
    role: str = "member"  # "owner" | "member"
    project_grants: frozenset[str] = field(default_factory=frozenset)
    revoked: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "peer_id": self.peer_id,
            "display_name": self.display_name,
            "pinned_public_key_b64": self.pinned_public_key_b64,
            "role": self.role,
            "project_grants": sorted(self.project_grants),
            "revoked": self.revoked,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "GroupMember":
        return cls(
            peer_id=str(data["peer_id"]),
            display_name=str(data["display_name"]),
            pinned_public_key_b64=str(data["pinned_public_key_b64"]),
            role=str(data.get("role", "member")),
            project_grants=frozenset(str(p) for p in data.get("project_grants", [])),
            revoked=bool(data.get("revoked", False)),
        )


class GroupMembershipStore:
    """Durable JSON store for pinned group members and separate per-member PROJECT grants."""

    def __init__(self, store_path: Path, *, app_private_root: Path, owner_peer_id: str) -> None:
        self.store_path = store_path.resolve()
        root = app_private_root.resolve()
        if not self.store_path.is_relative_to(root):
            raise ValueError("Group membership store must reside inside app-private storage.")
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self.owner_peer_id = owner_peer_id
        self._members: dict[str, GroupMember] = {}
        self.load()

    def _require_owner(self, actor_peer_id: str) -> None:
        if actor_peer_id != self.owner_peer_id:
            raise PermissionError("Owner-only operation denied.")

    def add_member(
        self,
        *,
        actor_peer_id: str,
        peer_id: str,
        display_name: str,
        pinned_public_key_b64: str,
        role: str = "member",
    ) -> GroupMember:
        self._require_owner(actor_peer_id)
        if contains_phone_number(display_name) or contains_phone_number(peer_id):
            raise ValueError("Phone numbers are forbidden in group member records.")
        if role not in {"owner", "member"}:
            raise ValueError("Invalid role.")
        member = GroupMember(
            peer_id=peer_id,
            display_name=display_name,
            pinned_public_key_b64=pinned_public_key_b64,
            role=role,
            project_grants=frozenset(),
            revoked=False,
        )
        self._members[peer_id] = member
        self.save()
        return member

    def remove_member(self, *, actor_peer_id: str, peer_id: str) -> GroupMember:
        """Owner-only removal: immediately revokes member and clears all PROJECT grants."""
        self._require_owner(actor_peer_id)
        existing = self._members.get(peer_id)
        if existing is None:
            raise KeyError(f"Unknown member: {peer_id}")
        if peer_id == self.owner_peer_id:
            raise ValueError("Owner cannot remove self.")
        revoked = GroupMember(
            peer_id=existing.peer_id,
            display_name=existing.display_name,
            pinned_public_key_b64=existing.pinned_public_key_b64,
            role=existing.role,
            project_grants=frozenset(),
            revoked=True,
        )
        self._members[peer_id] = revoked
        self.save()
        return revoked

    def grant_project(self, *, actor_peer_id: str, peer_id: str, project_id: str) -> GroupMember:
        self._require_owner(actor_peer_id)
        existing = self._members.get(peer_id)
        if existing is None:
            raise KeyError(f"Unknown member: {peer_id}")
        if existing.revoked:
            raise PermissionError("Cannot grant project access to a revoked member.")
        updated = GroupMember(
            peer_id=existing.peer_id,
            display_name=existing.display_name,
            pinned_public_key_b64=existing.pinned_public_key_b64,
            role=existing.role,
            project_grants=existing.project_grants | {project_id},
            revoked=False,
        )
        self._members[peer_id] = updated
        self.save()
        return updated

    def revoke_project(self, *, actor_peer_id: str, peer_id: str, project_id: str) -> GroupMember:
        self._require_owner(actor_peer_id)
        existing = self._members.get(peer_id)
        if existing is None:
            raise KeyError(f"Unknown member: {peer_id}")
        updated = GroupMember(
            peer_id=existing.peer_id,
            display_name=existing.display_name,
            pinned_public_key_b64=existing.pinned_public_key_b64,
            role=existing.role,
            project_grants=existing.project_grants - {project_id},
            revoked=existing.revoked,
        )
        self._members[peer_id] = updated
        self.save()
        return updated

    def is_authorized_for_project(
        self,
        *,
        peer_id: str,
        project_id: str,
        presented_public_key_b64: str,
    ) -> tuple[bool, str]:
        member = self._members.get(peer_id)
        if member is None:
            return False, "unknown_member"
        if member.revoked:
            return False, "member_revoked"
        if member.pinned_public_key_b64 != presented_public_key_b64:
            return False, "pinned_key_mismatch"
        if project_id not in member.project_grants:
            return False, "missing_project_grant"
        return True, "authorized"

    def eligible_project_recipients(self, project_id: str) -> list[GroupMember]:
        return [m for m in self._members.values() if not m.revoked and project_id in m.project_grants]

    def get_member(self, peer_id: str) -> GroupMember | None:
        return self._members.get(peer_id)

    def save(self) -> None:
        payload = {
            "owner_peer_id": self.owner_peer_id,
            "members": {pid: m.to_dict() for pid, m in self._members.items()},
        }
        tmp_path = self.store_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(payload, sort_keys=True, indent=2), encoding="utf-8")
        os.replace(tmp_path, self.store_path)

    def load(self) -> None:
        if not self.store_path.exists():
            return
        raw = json.loads(self.store_path.read_text(encoding="utf-8"))
        members_raw = raw.get("members", {})
        if isinstance(members_raw, dict):
            self._members = {str(k): GroupMember.from_dict(v) for k, v in members_raw.items()}
