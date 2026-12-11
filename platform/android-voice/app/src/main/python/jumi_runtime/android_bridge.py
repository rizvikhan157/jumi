"""Chaquopy entrypoint called reflectively from JumiRuntime.EmbeddedPythonTransport.

Kotlin resolves this module by name (`jumi_runtime.android_bridge`) and invokes
its top-level functions via PyObject.callAttr:

    callAttr("handle", command, locked)   -> dict
    callAttr("confirm", token, locked)    -> dict
    callAttr("decline", token, false)     -> dict

Returned dict keys: `spoken`, `status`, `pending_token` - mapping 1:1 onto
JumiCoreBridge.TransportReply.

SESSION POLICY (founder decision, binding):
  - every `handle()` call runs in a FRESH AgentRuntime
  - no history is carried between wake-word invocations
  - nothing is written to disk; the runtime dies with the call

A fresh runtime per call also means a deferred approval cannot outlive the
invocation that produced it. `confirm(token)` therefore returns EXPIRED unless
the same runtime object is still alive in-process, which is exactly the
single-invocation window we want.
"""

from __future__ import annotations

from typing import Any

from .agent import AgentRuntime, Reply
from .security import Status

# Model seam. Left as None => UnconfiguredModel, which proposes nothing and
# makes the runtime answer "I don't have a model configured yet". Nothing here
# constructs a provider client or reads an API key.
_MODEL: Any | None = None

# The single live runtime for the current invocation. Cleared on every handle()
# so no state survives across wake-word invocations.
_CURRENT: AgentRuntime | None = None


def set_model(model: Any) -> None:
    """Install the model implementation. Called once at startup, or never."""
    global _MODEL
    _MODEL = model


def get_model() -> Any | None:
    return _MODEL


def _reply_dict(reply: Reply) -> dict[str, Any]:
    return reply.as_dict()


def _failure() -> dict[str, Any]:
    return {
        "spoken": "Sorry, something went wrong. Nothing was changed.",
        "status": Status.FAILED.value,
        "pending_token": None,
    }


def handle(command: Any, locked: Any = False) -> dict[str, Any]:
    """Fresh invocation. No history carry-over, by design."""
    global _CURRENT
    try:
        if not isinstance(command, str):
            return {
                "spoken": "",
                "status": Status.FAILED.value,
                "pending_token": None,
            }
        # Any previous runtime is dropped before a new one is created.
        _CURRENT = AgentRuntime(model=_MODEL)
        return _reply_dict(_CURRENT.handle(command, bool(locked)))
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        _CURRENT = None
        return _failure()


def confirm(token: Any, locked: Any = False) -> dict[str, Any]:
    try:
        if _CURRENT is None:
            return {
                "spoken": "That confirmation has expired.",
                "status": Status.EXPIRED.value,
                "pending_token": None,
            }
        return _reply_dict(_CURRENT.confirm(str(token), bool(locked)))
    except Exception:  # noqa: BLE001
        return _failure()


def decline(token: Any) -> dict[str, Any]:
    try:
        if _CURRENT is None:
            return {
                "spoken": "Okay, I won't do that.",
                "status": Status.SUCCEEDED.value,
                "pending_token": None,
            }
        return _reply_dict(_CURRENT.decline(str(token)))
    except Exception:  # noqa: BLE001
        return _failure()


def reset() -> None:
    """Drop the live runtime. Called on session teardown and in tests."""
    global _CURRENT
    _CURRENT = None
