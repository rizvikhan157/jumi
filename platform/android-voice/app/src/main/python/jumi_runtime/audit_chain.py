"""Append-only sha256 hash-chain audit log (cloud-8 Item 3).

Original Jumi code. Metadata only: scalar values, bounded strings,
redacted via security.redact, sensitive key names refused. Each row
carries seq, prev_hash and hash over canonical JSON. verify()
detects field tamper, seq gaps, prev mismatch, hash mismatch and
reorder/duplicate. JSONL append/load refuses a tampered file.
No private content, no network, no new dependency.
"""

from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path
from typing import Any

from .security import redact

GENESIS_HASH = "0" * 64
MAX_FIELD_CHARS = 256
_FORBIDDEN_KEY_PARTS = (
    "password", "secret", "token", "content", "text_body",
    "transcript", "prompt_text", "answer_text", "note_body",
)


def _clean_fields(fields: Any) -> dict[str, Any]:
    if not isinstance(fields, dict):
        raise ValueError("fields_must_be_dict")
    clean: dict[str, Any] = {}
    for k, v in fields.items():
        if not isinstance(k, str) or not k:
            raise ValueError("field_name_must_be_string")
        low = k.lower()
        if any(part in low for part in _FORBIDDEN_KEY_PARTS):
            raise ValueError("sensitive_field_name_refused:" + k)
        if isinstance(v, bool) or v is None or isinstance(v, (int, float)):
            clean[k] = v
        elif isinstance(v, str):
            clean[k] = redact(v)[:MAX_FIELD_CHARS]
        else:
            raise ValueError("field_value_must_be_scalar:" + k)
    return clean


def _row_hash(seq: int, event: str, timestamp: str, fields: dict[str, Any], prev_hash: str) -> str:
    payload = {"seq": seq, "event": event, "timestamp": timestamp, "fields": fields, "prev_hash": prev_hash}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_rows(rows: Any) -> dict[str, Any]:
    if not isinstance(rows, (list, tuple)):
        return {"ok": False, "reason": "rows_not_list", "count": 0, "bad_seq": None}
    prev = GENESIS_HASH
    for idx, row in enumerate(rows):
        seq = idx + 1
        if not isinstance(row, dict):
            return {"ok": False, "reason": "row_not_dict", "count": len(rows), "bad_seq": seq}
        if row.get("seq") != seq:
            return {"ok": False, "reason": "seq_gap_or_reorder", "count": len(rows), "bad_seq": seq}
        if row.get("prev_hash") != prev:
            return {"ok": False, "reason": "prev_hash_mismatch", "count": len(rows), "bad_seq": seq}
        try:
            expected = _row_hash(int(row["seq"]), str(row["event"]), str(row["timestamp"]), dict(row["fields"]), str(row["prev_hash"]))
        except Exception:
            return {"ok": False, "reason": "row_shape_invalid", "count": len(rows), "bad_seq": seq}
        if row.get("hash") != expected:
            return {"ok": False, "reason": "hash_mismatch", "count": len(rows), "bad_seq": seq}
        prev = str(row["hash"])
    return {"ok": True, "reason": "ok", "count": len(rows), "bad_seq": None}


class AuditChainLog:
    """In-memory hash chain with optional JSONL file backing."""

    def __init__(self, path: Any = None) -> None:
        self._lock = threading.Lock()
        self._rows: list[dict[str, Any]] = []
        self._path = Path(str(path)) if path else None
        if self._path is not None and self._path.exists() and self._path.stat().st_size:
            loaded = self.load_rows_from(self._path)
            verdict = verify_rows(loaded)
            if not verdict["ok"]:
                raise ValueError("existing_audit_chain_tampered:" + str(verdict["reason"]))
            self._rows = loaded

    @staticmethod
    def load_rows_from(path: Any) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        text = Path(str(path)).read_text(encoding="utf-8")
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
        return rows

    def append(self, event: str, fields: Any = None, timestamp: str = "") -> dict[str, Any]:
        if not isinstance(event, str) or not event.strip() or len(event) > 128:
            raise ValueError("event_invalid")
        clean = _clean_fields(fields or {})
        with self._lock:
            seq = len(self._rows) + 1
            prev = self._rows[-1]["hash"] if self._rows else GENESIS_HASH
            ts = str(timestamp) if isinstance(timestamp, str) and timestamp else ""
            h = _row_hash(seq, event, ts, clean, prev)
            row = {"seq": seq, "event": event, "timestamp": ts, "fields": clean, "prev_hash": prev, "hash": h}
            self._rows.append(row)
            if self._path is not None:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                with open(self._path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
            return dict(row)

    def rows(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r, fields=dict(r["fields"])) for r in self._rows]

    def verify(self) -> dict[str, Any]:
        return verify_rows(self.rows())

    def count(self) -> int:
        return len(self._rows)

    def head_hash(self) -> str:
        return self._rows[-1]["hash"] if self._rows else GENESIS_HASH
