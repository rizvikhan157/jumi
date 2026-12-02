"""Android -> Python boundary for Jumi.

This is the module ``JumiRuntime`` loads as ``jumi_runtime.android_bridge``.
It is a thin adapter: parse JSON in, drive ``ConversationStore`` and a
``BrainAdapter``, return JSON out. No business logic lives here.

Wire contract (spec 7.4):

    Kotlin -> Python   {"session_id": "uuid", "transcript": "...", "locked": false}
    Python -> Kotlin   {"reply": "...", "status": "succeeded", "reason": null}

Two fields in, three out. No history crosses the boundary. ``locked`` is a
parameter, never state, and is never read from history.

R6 — the invariant that matters most: a Python exception must NEVER
propagate to Kotlin. Every public entry point catches everything and returns
``{"status": "failed", "reason": "runtime_error"}``, which the Kotlin side
already handles.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from .brain_adapter import BrainAdapter, NullBrainAdapter
from .conversation_context import ConversationStore, is_denial

__all__ = [
    "handle",
    "confirm",
    "decline",
    "clear_session",
    "configure",
    "reset",
]

_FAILED: Dict[str, Any] = {
    "reply": "Sorry, something went wrong. Nothing was changed.",
    "status": "failed",
    "reason": "runtime_error",
}

#: Module-level store. In-memory only (D2). Never written to disk.
_store: Optional[ConversationStore] = None
_adapter: Optional[BrainAdapter] = None


def configure(
    adapter: Optional[BrainAdapter] = None,
    max_sessions: int = 4,
    ttl_seconds: Optional[float] = 600.0,
    now_fn: Any = None,
) -> None:
    """Install the adapter and (re)create the store. Called once at startup."""
    global _store, _adapter
    _adapter = adapter if adapter is not None else NullBrainAdapter()
    _store = ConversationStore(
        max_sessions=max_sessions,
        ttl_seconds=ttl_seconds,
        now_fn=now_fn,
    )


def reset() -> None:
    """Drop all state. Test helper; also safe to call on process teardown."""
    global _store, _adapter
    if _store is not None:
        _store.clear_all()
    _store = None
    _adapter = None


def _ensure() -> ConversationStore:
    global _store, _adapter
    if _store is None:
        _store = ConversationStore()
    if _adapter is None:
        _adapter = NullBrainAdapter()
    return _store


def _coerce_locked(value: Any) -> bool:
    """Fail closed: anything that is not exactly False is treated as locked."""
    return value is not False


def _parse(payload: Any) -> Dict[str, Any]:
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode("utf-8", "replace")
    if isinstance(payload, str):
        parsed = json.loads(payload)
        if not isinstance(parsed, dict):
            raise ValueError("payload is not an object")
        return parsed
    raise ValueError("unsupported payload type")


def _reply(spoken: str, status: str, reason: Optional[str] = None) -> Dict[str, Any]:
    return {"reply": spoken, "status": status, "reason": reason}


def handle(payload: Any, locked: Any = None) -> Dict[str, Any]:
    """Process one utterance.

    Accepts BOTH call shapes, because two Kotlin paths exist:

      * legacy stateless:  ``handle(command, locked)``  — two positional args
      * session-aware:     ``handle(json_payload)``     — one JSON string

    When called with two args, the first is the transcript and the second is
    ``locked``; there is no session id, so the call is stateless and degrades
    to dev37b behaviour. This is what makes the change additive in both
    directions (spec 8.1).

    Malformed input handling (spec 7.4):
      * missing ``session_id``  -> minted per call, stateless
      * missing ``transcript``  -> treated as "" -> status ``empty``
      * non-boolean ``locked``  -> coerced to True (fail-closed)
      * invalid JSON            -> failed / runtime_error
    """
    if locked is not None:
        # Legacy two-argument call: (command, locked). No session id.
        data: Dict[str, Any] = {"transcript": payload, "locked": locked}
    else:
        try:
            data = _parse(payload)
        except Exception:
            return dict(_FAILED)

    try:
        store = _ensure()
        adapter = _adapter or NullBrainAdapter()

        session_id = data.get("session_id")
        transcript = data.get("transcript")
        if not isinstance(transcript, str):
            transcript = ""
        locked = _coerce_locked(data.get("locked"))

        ctx = store.get_or_create(session_id)
        if ctx is None:
            # Eviction failed. Fail closed rather than serve a mixed context.
            return dict(_FAILED)

        ctx.add_user(transcript)

        try:
            reply = adapter.respond(ctx, transcript, locked)
        except Exception:
            # Context is kept; the user turn is already appended and the
            # failed turn is visible as a user turn with no assistant turn.
            return dict(_FAILED)

        ctx.add_assistant(
            reply.spoken,
            status=reply.status,
            tool_traces=reply.tool_traces,
        )

        return _reply(reply.spoken, reply.status, reply.reason)
    except Exception:
        return dict(_FAILED)


def confirm(payload: Any, locked: Any = None) -> Dict[str, Any]:
    """Resume a deferred action after explicit confirmation.

    Accepts both call shapes, like ``handle``:
      * legacy:  ``confirm(token, locked)``
      * session: ``confirm(json_payload)``
    """
    if locked is not None:
        data: Dict[str, Any] = {"token": payload, "locked": locked}
    else:
        try:
            data = _parse(payload)
        except Exception:
            return dict(_FAILED)
    try:
        store = _ensure()
        adapter = _adapter or NullBrainAdapter()
        session_id = data.get("session_id")
        token = data.get("token")
        locked = _coerce_locked(data.get("locked"))

        ctx = store.get_or_create(session_id)
        if ctx is None:
            return dict(_FAILED)

        confirm_fn = getattr(adapter, "confirm", None)
        if confirm_fn is None:
            return _reply(
                "I can't ask for approval right now.", "blocked", "missing_token"
            )
        reply = confirm_fn(ctx, token, locked)
        ctx.add_assistant(reply.spoken, status=reply.status, tool_traces=reply.tool_traces)
        return _reply(reply.spoken, reply.status, reply.reason)
    except Exception:
        return dict(_FAILED)


def decline(payload: Any, locked: Any = None) -> Dict[str, Any]:
    """Discard a deferred action.

    Accepts both call shapes, like ``handle``.
    """
    if locked is not None:
        data: Dict[str, Any] = {"token": payload}
    else:
        try:
            data = _parse(payload)
        except Exception:
            return dict(_FAILED)
    try:
        store = _ensure()
        adapter = _adapter or NullBrainAdapter()
        session_id = data.get("session_id")
        token = data.get("token")

        ctx = store.get_or_create(session_id)
        if ctx is None:
            return dict(_FAILED)

        decline_fn = getattr(adapter, "decline", None)
        if decline_fn is None:
            return _reply("Okay, cancelled.", "cancelled")
        reply = decline_fn(ctx, token)
        ctx.add_assistant(reply.spoken, status=reply.status, tool_traces=reply.tool_traces)
        return _reply(reply.spoken, reply.status, reply.reason)
    except Exception:
        return dict(_FAILED)


def clear_session(payload: Any) -> Dict[str, Any]:
    """Destroy a session. Idempotent; unknown ids are a no-op success."""
    try:
        data = _parse(payload)
    except Exception:
        return dict(_FAILED)
    try:
        store = _ensure()
        session_id = data.get("session_id")
        ok = store.clear_session(session_id)
        if not ok:
            return dict(_FAILED)
        return _reply("", "succeeded")
    except Exception:
        return dict(_FAILED)


def is_denial_status(status: Any) -> bool:
    """Exposed for the Kotlin side to classify a status without duplicating
    the vocabulary."""
    return is_denial(status)
