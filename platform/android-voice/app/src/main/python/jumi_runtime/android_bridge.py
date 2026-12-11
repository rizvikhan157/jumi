"""Chaquopy entrypoint called from JumiRuntime / ChaquopyVoiceTransport.

Kotlin resolves this module by name (`jumi_runtime.android_bridge`) and invokes
its top-level functions via PyObject.callAttr:

    callAttr("handle", command, locked)   -> dict
    callAttr("confirm", token, locked)    -> dict
    callAttr("decline", token, false)     -> dict

Returned dict keys: `spoken`, `status`, `pending_token` - mapping 1:1 onto
JumiCoreBridge.TransportReply. That three-key contract is FROZEN: the Kotlin
side reads exactly those names, so nothing else may be added to the wire dict.

M5.0: this bridge now drives the UNIFIED runtime (`Orchestrator`), not the
minimal S2 `AgentRuntime`. Before this change the whole M5 architecture -
voice normalisation, memory, skills, provider registry, observability - was
unreachable from Android: the app talked to the older, smaller loop. Both
runtimes share the same security core (`execution.VerifiedExecutor`), so the
gate, approval ledger, typed validator and verifier are identical either way;
what the app gains is the layers composed on top.

SESSION POLICY (founder decision, binding):
  - every `handle()` call runs in a FRESH Orchestrator
  - no history is carried between wake-word invocations
  - nothing is written to disk; the runtime dies with the call

A fresh runtime per call also means a deferred approval cannot outlive the
invocation that produced it. `confirm(token)` therefore returns EXPIRED unless
the same runtime object is still alive in-process, which is exactly the
single-invocation window we want.

SECURITY INVARIANT (unchanged): the model only proposes. Kotlin supplies a
transcript and a `locked` flag and nothing else - no tool name, no arguments,
no permission decision. Every enforcement decision is made in Python, outside
the model.
"""

from __future__ import annotations

from typing import Any

from .orchestrator import Orchestrator, Turn
from .security import Status

# Model seam. Left as None => UnconfiguredProvider, which proposes nothing and
# makes the runtime answer "I don't have a model configured yet". Nothing here
# constructs a provider client or reads an API key.
_MODEL: Any | None = None

# The smolagents ToolCallingAgent adapter, when one has been installed. Kept
# separate from _MODEL so the two are never confused: _MODEL is the raw
# provider seam, _AGENT is the smolagents-backed wrapper around it.
_AGENT: Any | None = None

# The single live runtime for the current invocation. Cleared on every handle()
# so no state survives across wake-word invocations.
_CURRENT: Orchestrator | None = None

# The last Turn, kept for observability and tests. Deliberately NOT part of the
# wire dict: Kotlin's contract is three keys, and widening it would be a
# transport change. This is read-only introspection for the Python side.
_LAST: Turn | None = None


def set_model(model: Any) -> None:
    """Install the model implementation. Called once at startup, or never.

    The object only has to satisfy `propose(prompt, tools) -> Proposal`, which
    is the same contract `providers.CallableProvider` adapts a plain function
    to. A local Jumi-1 model, a hosted provider, or a test double all fit.
    """
    global _MODEL
    _MODEL = model


#: Alias. The unified runtime calls this a provider; the S2 seam called it a
#: model. Both names are accepted so neither caller has to care.
set_provider = set_model


def set_agent(llm: Any) -> bool:
    """Wrap a raw LLM in a smolagents ToolCallingAgent and install it.

    This is the seam that makes the smolagents adapter reachable. Before it,
    `smolagents_model.py` existed but nothing imported it, so the
    ToolCallingAgent was never constructed on any path.

    Returns False (and installs nothing) when smolagents is not importable in
    this interpreter - which is the honest answer on a build without it, and
    the reason the caller must not assume the agent is live.

    HARD RULE: ToolCallingAgent only. `SmolagentsModel` never constructs a
    CodeAgent, and this function cannot change that.
    """
    global _AGENT, _MODEL
    from .smolagents_model import SmolagentsModel, available

    if not available():
        return False
    try:
        agent = SmolagentsModel(llm)
    except Exception:  # noqa: BLE001 - a bad llm must not break startup
        return False
    _AGENT = agent
    _MODEL = agent
    return True


def agent_kind() -> str:
    """'smolagents' when a ToolCallingAgent is installed, else 'none'."""
    return "smolagents" if _AGENT is not None else "none"


def get_model() -> Any | None:
    return _MODEL


def runtime_kind() -> str:
    """Which runtime the bridge is driving. Used by tests and diagnostics."""
    return "orchestrator"


def last_turn() -> Turn | None:
    """The most recent Turn, or None. Introspection only - never on the wire."""
    return _LAST


def _reply_dict(turn: Turn) -> dict[str, Any]:
    """Project a Turn onto the frozen three-key wire contract.

    `Turn.as_dict()` carries six fields (language, tool, verified as well).
    Those are useful in-process but are NOT part of the Kotlin contract, so
    they are dropped here rather than silently widening the transport.
    """
    full = turn.as_dict()
    return {
        "spoken": full["spoken"],
        "status": full["status"],
        "pending_token": full["pending_token"],
    }


def _failure() -> dict[str, Any]:
    return {
        "spoken": "Sorry, something went wrong. Nothing was changed.",
        "status": Status.FAILED.value,
        "pending_token": None,
    }


def handle(command: Any, locked: Any = False) -> dict[str, Any]:
    """Fresh invocation. No history carry-over, by design."""
    global _CURRENT, _LAST
    try:
        if not isinstance(command, str):
            return {
                "spoken": "",
                "status": Status.FAILED.value,
                "pending_token": None,
            }
        # Any previous runtime is dropped before a new one is created.
        _CURRENT = Orchestrator(provider=_MODEL)
        turn = _CURRENT.handle(command, bool(locked))
        _LAST = turn
        return _reply_dict(turn)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        _CURRENT = None
        _LAST = None
        return _failure()


def confirm(token: Any, locked: Any = False) -> dict[str, Any]:
    global _LAST
    try:
        if _CURRENT is None:
            return {
                "spoken": "That confirmation has expired.",
                "status": Status.EXPIRED.value,
                "pending_token": None,
            }
        turn = _CURRENT.confirm(str(token), bool(locked))
        _LAST = turn
        return _reply_dict(turn)
    except Exception:  # noqa: BLE001
        return _failure()


def decline(token: Any) -> dict[str, Any]:
    global _LAST
    try:
        if _CURRENT is None:
            return {
                "spoken": "Okay, I won't do that.",
                "status": Status.SUCCEEDED.value,
                "pending_token": None,
            }
        turn = _CURRENT.decline(str(token))
        _LAST = turn
        return _reply_dict(turn)
    except Exception:  # noqa: BLE001
        return _failure()


def reset() -> None:
    """Drop the live runtime. Called on session teardown and in tests.

    The installed model/agent is deliberately NOT cleared: it is startup
    configuration, not per-invocation state. `set_model(None)` clears it.
    """
    global _CURRENT, _LAST
    _CURRENT = None
    _LAST = None
