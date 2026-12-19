"""Strict Cloudflare relay polling (poll -> decrypt -> ack/delete) & per-recipient fan-out."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

from .membership import GroupMembershipStore, contains_phone_number

ALLOWED_ENVELOPE_KEYS: frozenset[str] = frozenset(
    {
        "envelope_id",
        "group_id",
        "project_id",
        "sender_peer_id",
        "sender_pub_b64",
        "recipient_peer_id",
        "ciphertext_b64",
        "nonce_b64",
    }
)


@dataclass(frozen=True)
class RelayEnvelope:
    envelope_id: str
    group_id: str
    project_id: str
    sender_peer_id: str
    sender_pub_b64: str
    recipient_peer_id: str
    ciphertext_b64: str
    nonce_b64: str

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any]) -> "RelayEnvelope":
        extra = set(raw.keys()) - ALLOWED_ENVELOPE_KEYS
        if extra:
            raise ValueError(f"extra_keys_rejected:{sorted(extra)}")
        missing = ALLOWED_ENVELOPE_KEYS - set(raw.keys())
        if missing:
            raise ValueError(f"missing_keys:{sorted(missing)}")
        if contains_phone_number(raw):
            raise ValueError("phone_number_rejected_in_relay_envelope")
        return cls(**{k: str(raw[k]) for k in ALLOWED_ENVELOPE_KEYS})


EncryptFn = Callable[[str, str], tuple[str, str]]  # (pinned_pub_b64, plaintext) -> (ciphertext_b64, nonce_b64)
DecryptFn = Callable[[str, str, str], str]  # (sender_pub_b64, ciphertext_b64, nonce_b64) -> plaintext


def fan_out_encrypted(
    *,
    store: GroupMembershipStore,
    group_id: str,
    project_id: str,
    sender_peer_id: str,
    sender_pub_b64: str,
    plaintext: str,
    encrypt_fn: EncryptFn,
) -> list[RelayEnvelope]:
    """Per-recipient encrypted fan-out strictly to pinned, non-revoked, project-granted members."""
    if contains_phone_number(plaintext):
        raise ValueError("phone_number_rejected_in_group_payload")

    envelopes: list[RelayEnvelope] = []
    for member in store.eligible_project_recipients(project_id):
        if member.peer_id == sender_peer_id:
            continue
        ct, nonce = encrypt_fn(member.pinned_public_key_b64, plaintext)
        envelopes.append(
            RelayEnvelope(
                envelope_id=f"{project_id}:{member.peer_id}:{nonce[:8]}",
                group_id=group_id,
                project_id=project_id,
                sender_peer_id=sender_peer_id,
                sender_pub_b64=sender_pub_b64,
                recipient_peer_id=member.peer_id,
                ciphertext_b64=ct,
                nonce_b64=nonce,
            )
        )
    return envelopes


class CloudflareRelayClient:
    """Strict poll -> decrypt -> verify -> ack/delete relay processor."""

    def __init__(
        self,
        *,
        store: GroupMembershipStore,
        poll_fn: Callable[[], list[Mapping[str, Any]]],
        ack_delete_fn: Callable[[str], None],
        decrypt_fn: DecryptFn,
    ) -> None:
        self._store = store
        self._poll_fn = poll_fn
        self._ack_delete_fn = ack_delete_fn
        self._decrypt_fn = decrypt_fn

    def poll_and_process(self) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
        """Returns (accepted_messages, rejected_messages). Only accepted envelopes are ack/deleted."""
        accepted: list[dict[str, str]] = []
        rejected: list[dict[str, str]] = []

        for raw in self._poll_fn():
            env_id = str(raw.get("envelope_id", "unknown"))
            try:
                env = RelayEnvelope.from_raw(raw)
            except ValueError as exc:
                rejected.append({"envelope_id": env_id, "reason": str(exc)})
                continue

            ok, reason = self._store.is_authorized_for_project(
                peer_id=env.sender_peer_id,
                project_id=env.project_id,
                presented_public_key_b64=env.sender_pub_b64,
            )
            if not ok:
                rejected.append({"envelope_id": env.envelope_id, "reason": reason})
                continue

            try:
                plaintext = self._decrypt_fn(env.sender_pub_b64, env.ciphertext_b64, env.nonce_b64)
            except Exception as exc:
                rejected.append({"envelope_id": env.envelope_id, "reason": f"decrypt_failed:{type(exc).__name__}"})
                continue

            if contains_phone_number(plaintext):
                rejected.append({"envelope_id": env.envelope_id, "reason": "phone_number_rejected_in_plaintext"})
                continue

            self._ack_delete_fn(env.envelope_id)
            accepted.append(
                {
                    "envelope_id": env.envelope_id,
                    "project_id": env.project_id,
                    "sender_peer_id": env.sender_peer_id,
                    "plaintext": plaintext,
                }
            )
        return accepted, rejected
