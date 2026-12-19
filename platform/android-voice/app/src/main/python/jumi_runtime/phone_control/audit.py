"""Append-only JSONL hash-chain audit logger with secret/password redaction."""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

GENESIS_HASH = "0" * 64

_SENSITIVE_KEY_RE = re.compile(
    r"(password|passwd|secret|token|api[_-]?key|otp|pin|passcode|credential|auth|cookie)",
    re.IGNORECASE,
)
_OTP_VALUE_RE = re.compile(r"\b\d{4,8}\b")


def redact_payload(value: Any, *, key_name: str = "") -> Any:
    """Recursively redact passwords, tokens, OTP-like secrets, and sensitive keys."""
    if _SENSITIVE_KEY_RE.search(key_name):
        return "[REDACTED]"
    if isinstance(value, Mapping):
        return {str(k): redact_payload(v, key_name=str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_payload(item, key_name=key_name) for item in value]
    if isinstance(value, str):
        if "password" in value.lower() or "bearer " in value.lower():
            return "[REDACTED]"
        if key_name.lower() in {"text", "input_text", "screen_text"} and _OTP_VALUE_RE.fullmatch(value.strip()):
            return "[REDACTED_CODE]"
        return value
    return value


def _canonical_json(record: Mapping[str, Any]) -> str:
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _compute_hash(prev_hash: str, entry_body: Mapping[str, Any]) -> str:
    material = f"{prev_hash}:{_canonical_json(entry_body)}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


@dataclass(frozen=True)
class AuditEntry:
    seq: int
    timestamp_utc: str
    event_type: str
    action_id: str
    outcome: str
    payload: dict[str, Any]
    prev_hash: str
    entry_hash: str


class HashChainAuditLog:
    """Append-only local JSONL audit log with SHA-256 hash chaining."""

    def __init__(self, log_path: Path, *, app_private_root: Path | None = None) -> None:
        self.log_path = log_path.resolve()
        if app_private_root is not None:
            root = app_private_root.resolve()
            if not self.log_path.is_relative_to(root):
                raise ValueError("Audit log path must reside inside app-private storage.")
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._seq = 0
        self._prev_hash = GENESIS_HASH
        self._sync_tail()

    def _sync_tail(self) -> None:
        if not self.log_path.exists():
            return
        last_line = ""
        with self.log_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                stripped = line.strip()
                if stripped:
                    last_line = stripped
        if last_line:
            data = json.loads(last_line)
            self._seq = int(data["seq"])
            self._prev_hash = str(data["entry_hash"])

    def append(
        self,
        *,
        event_type: str,
        action_id: str,
        outcome: str,
        payload: Mapping[str, Any],
    ) -> AuditEntry:
        self._seq += 1
        redacted = redact_payload(dict(payload))
        body = {
            "seq": self._seq,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "action_id": action_id,
            "outcome": outcome,
            "payload": redacted,
            "prev_hash": self._prev_hash,
        }
        entry_hash = _compute_hash(self._prev_hash, body)
        full_record = {**body, "entry_hash": entry_hash}

        line = _canonical_json(full_record) + "\n"
        fd = os.open(self.log_path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        try:
            os.write(fd, line.encode("utf-8"))
        finally:
            os.close(fd)

        self._prev_hash = entry_hash
        return AuditEntry(
            seq=body["seq"],
            timestamp_utc=body["timestamp_utc"],
            event_type=body["event_type"],
            action_id=body["action_id"],
            outcome=body["outcome"],
            payload=redacted,
            prev_hash=body["prev_hash"],
            entry_hash=entry_hash,
        )


def verify_chain(log_path: Path) -> tuple[bool, str]:
    """Verify hash-chain integrity and sequential numbering of a JSONL audit log."""
    if not log_path.exists():
        return True, "empty"
    expected_prev = GENESIS_HASH
    expected_seq = 1
    with log_path.open("r", encoding="utf-8") as fh:
        for line_no, raw in enumerate(fh, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            try:
                record = json.loads(stripped)
            except json.JSONDecodeError as exc:
                return False, f"invalid_json_at_line_{line_no}:{exc}"
            seq = record.get("seq")
            prev_hash = record.get("prev_hash")
            entry_hash = record.get("entry_hash")
            if seq != expected_seq:
                return False, f"seq_mismatch_at_line_{line_no}:expected={expected_seq},got={seq}"
            if prev_hash != expected_prev:
                return False, f"prev_hash_mismatch_at_line_{line_no}"
            body = {k: v for k, v in record.items() if k != "entry_hash"}
            recomputed = _compute_hash(expected_prev, body)
            if entry_hash != recomputed:
                return False, f"entry_hash_mismatch_at_line_{line_no}"
            expected_prev = entry_hash
            expected_seq += 1
    return True, f"ok:{expected_seq - 1}_entries"
