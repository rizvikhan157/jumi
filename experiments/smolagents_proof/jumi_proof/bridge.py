"""JSON boundary mirroring Jumi's android_bridge.py contract.

Kotlin sends: {"action": "handle", "transcript": "...", "session_id": "...", "locked": false}
Python returns: {"reply": "...", "status": "...", "reason": "..."}

Fail-closed: malformed input never raises across the boundary; it returns a
canonical status instead. This mirrors the frozen v2 failure contract.
"""

from __future__ import annotations

import json
from typing import Any

from .runtime import JumiRuntime


class ProofBridge:
    def __init__(self, model: Any) -> None:
        self._model = model
        self._sessions: dict[str, JumiRuntime] = {}

    def _session(self, session_id: str) -> JumiRuntime:
        # Fresh id => fresh runtime. No cross-invocation carry-over.
        if session_id not in self._sessions:
            self._sessions[session_id] = JumiRuntime(self._model, session_id)
        return self._sessions[session_id]

    def handle_json(self, payload: str) -> str:
        try:
            data = json.loads(payload)
        except (ValueError, TypeError):
            return json.dumps({"reply": "", "status": "failed", "reason": "malformed_json"})

        if not isinstance(data, dict):
            return json.dumps({"reply": "", "status": "failed", "reason": "not_an_object"})

        action = data.get("action", "handle")
        session_id = data.get("session_id")
        if not isinstance(session_id, str) or not session_id.strip():
            return json.dumps({"reply": "", "status": "failed", "reason": "missing_session_id"})

        try:
            if action == "clear":
                self._sessions.pop(session_id, None)
                return json.dumps({"reply": "", "status": "succeeded", "reason": "cleared"})

            transcript = data.get("transcript", "")
            if not isinstance(transcript, str):
                return json.dumps(
                    {"reply": "", "status": "failed", "reason": "invalid_transcript_type"}
                )

            locked = data.get("locked", False)
            if not isinstance(locked, bool):
                # Fail closed: an unparseable lock flag is treated as locked.
                return json.dumps({"reply": "", "status": "locked", "reason": "invalid_locked_type"})

            result = self._session(session_id).handle(transcript, locked)
            return json.dumps(result.as_dict(), ensure_ascii=False)
        except Exception as exc:  # noqa: BLE001 - boundary never throws
            return json.dumps(
                {"reply": "", "status": "failed", "reason": f"runtime_error:{type(exc).__name__}"}
            )
