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

SESSION POLICY (slice 2, revised explicitly):
  - every `handle()` call still runs in a FRESH Orchestrator: working
    context and deferred approvals never carry over, and `confirm(token)`
    still returns EXPIRED once the invocation that minted it is gone
  - persistence is now a HOST decision: when the Kotlin side calls
    `configure_storage(memory_path, vault_path, ...)` once at startup with
    app-private files, the durable `SqliteLongTermMemory` /
    `LocalKnowledgeVault` backends are shared across invocations
  - with no `configure_storage` call the bridge behaves exactly as before:
    RAM-only memory, nothing written to disk. It never enables disk
    writes on its own.

SECURITY INVARIANT (unchanged): the model only proposes. Kotlin supplies a
transcript and a `locked` flag and nothing else - no tool name, no arguments,
no permission decision. Every enforcement decision is made in Python, outside
the model.
"""

from __future__ import annotations

from typing import Any

from .knowledge_vault import LocalKnowledgeVault
from .memory import SqliteLongTermMemory
from .orchestrator import Orchestrator, Turn
from .security import Status
from .shadow_mode import ShadowMode

# Model seam. Left as None => UnconfiguredProvider, which proposes nothing and
# makes the runtime answer "I don't have a model configured yet". Nothing here
# constructs a provider client or reads an API key.
_MODEL: Any | None = None

# The smolagents ToolCallingAgent adapter, when one has been installed. Kept
# separate from _MODEL so the two are never confused: _MODEL is the raw
# provider seam, _AGENT is the smolagents-backed wrapper around it.
_AGENT: Any | None = None

# The single live runtime for the current invocation. Cleared on every handle()
# so working state and deferred approvals never survive across invocations.
_CURRENT: Orchestrator | None = None

# Host-configured durable backends (slice 2). None until the Kotlin side
# calls configure_storage() at startup - until then memory is RAM-only
# per invocation, exactly the pre-slice-2 behaviour.
_MEMORY: Any | None = None
_VAULT: Any | None = None
_SHADOW: Any | None = None
_OWNER: str = "local"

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


def configure_storage(
    memory_path: Any = None,
    vault_path: Any = None,
    owner: Any = "local",
    cap: Any = 500,
) -> bool:
    """Install durable backends. Called once at startup by the host.

    The Kotlin side passes app-private file paths from `Context.filesDir`.
    Any failure (bad path, unwritable dir) installs NOTHING and returns
    False: the bridge falls back to the honest RAM-only behaviour rather
    than pretending persistence is on. Re-calling replaces the backends
    and closes the previous ones.
    """
    global _MEMORY, _VAULT, _SHADOW, _OWNER, _CURRENT
    close_storage()
    try:
        resolved_owner = str(owner) if str(owner) else "local"
        if memory_path:
            _MEMORY = SqliteLongTermMemory(str(memory_path), cap=int(cap))
        if vault_path:
            _VAULT = LocalKnowledgeVault(str(vault_path), owner=resolved_owner)
        _OWNER = resolved_owner
        _SHADOW = ShadowMode()
        _CURRENT = None
        return True
    except Exception:  # noqa: BLE001 - bad storage must never break startup
        close_storage()
        return False


def close_storage() -> None:
    """Close durable backends and drop them. Approvals die with them."""
    global _MEMORY, _VAULT, _SHADOW, _CURRENT
    for store in (_MEMORY, _VAULT):
        if store is not None:
            try:
                store.close()
            except Exception:  # noqa: BLE001
                pass
    _MEMORY = None
    _VAULT = None
    _SHADOW = None
    _CURRENT = None


def storage_status() -> dict[str, Any]:
    """Diagnostics for tests/UI. Never part of the Kotlin wire dict."""
    return {
        "persistent": bool(
            _MEMORY is not None
            and hasattr(_MEMORY, "has_disk_surface")
            and _MEMORY.has_disk_surface()
        ),
        "memory": _MEMORY is not None,
        "vault": _VAULT is not None,
        "shadow": _SHADOW is not None,
        "owner": _OWNER,
    }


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


def _shared_shadow() -> ShadowMode:
    """One ShadowMode for the bridge's lifetime (slice 3).

    Every handle() still builds a FRESH Orchestrator (fresh working memory,
    fresh approvals). The shadow counters are the one deliberate exception:
    they are aggregate counts, not conversation state, so they accumulate
    across invocations instead of resetting to zero on every turn.
    """
    global _SHADOW
    if _SHADOW is None:
        _SHADOW = ShadowMode()
    return _SHADOW


def beast_status() -> dict[str, Any]:
    """Slice 3 diagnostics. Introspection only - never on the wire dict."""
    shadow = _SHADOW
    counts = shadow.counts() if shadow is not None and hasattr(shadow, "counts") else {}
    model_status: dict[str, Any] = {}
    if _MODEL is not None and hasattr(_MODEL, "status"):
        try:
            model_status = dict(_MODEL.status())
        except Exception:  # noqa: BLE001 - diagnostics must never break startup
            model_status = {}
    return {
        "agent_kind": agent_kind(),
        "model_configured": _MODEL is not None,
        "model_status": model_status,
        "storage": storage_status(),
        "last_emotion": getattr(_CURRENT, "last_emotion", "neutral") if _CURRENT else "neutral",
        "last_agent": getattr(_CURRENT, "last_agent", "chat") if _CURRENT else "chat",
        # Slice 51 diagnostics (introspection only - the frozen three-key
        # wire dict in _reply_dict is unchanged): the router label and
        # the worst skill-manifest decision of the current/last turn.
        "last_route": (
            _CURRENT.last_route.as_dict()
            if _CURRENT is not None and getattr(_CURRENT, "last_route", None) is not None
            else {}
        ),
        "last_skill_decision": (
            _CURRENT.last_skill_decision.as_dict()
            if _CURRENT is not None
            and getattr(_CURRENT, "last_skill_decision", None) is not None
            else {}
        ),
        "last_shared_check": (
            dict(getattr(_CURRENT, "last_shared_check", {}) or {})
            if _CURRENT is not None
            else {}
        ),
        "shadow": counts,
    }


def make_native_runner(native: Any) -> Any:
    """Wrap the Kotlin JumiLlamaNative bridge as a `prompt -> str` runner.

    Beast slice 44 (Route A wiring): Kotlin owns the vendored llama.cpp
    JNI bridge; this wrapper is the only Python-side shape it takes. The
    runner can only ever produce answer text - never a tool call - and any
    bridge failure degrades to "" (an honest empty answer), never an
    exception into the runtime.
    """
    def _generate(prompt: Any) -> str:
        try:
            return str(native.generate(str(prompt)) or "")
        except Exception:  # noqa: BLE001 - bridge failure stays an empty answer
            return ""

    return _generate


def install_on_device_slot(
    model_id: Any = "jumi-1", path: Any = "", runner: Any = None,
    platform: Any = "android",
) -> dict[str, Any]:
    """Install the honest on-device LLM slot as the bridge model (slice 3).

    With no runner (the shipped phone state: no weights yet) the slot
    proposes nothing and the runtime answers "no model configured" -
    exactly the Unconfigured behaviour, but now through the beast slot that
    a real Jumi-1 runner later plugs into. A runner is a plain
    `prompt -> str` callable; it can only ever produce an answer proposal,
    never a tool call, so the gate story is unchanged.
    """
    from .on_device_llm import OnDeviceLLM, manifest_from_file

    # Backend mapping (slice 44, recorded): the shipped runner is a CPU
    # ggml backend, so the native path passes platform="android-cpu",
    # which BACKENDS.get() resolves to "CPU" (a valid manifest backend).
    # BACKENDS itself is unchanged - "android" still labels "NNAPI" for
    # the generic manifest defaults other callers/tests rely on.
    plat = str(platform or "android")
    slot = OnDeviceLLM(
        manifest_from_file(str(model_id or "jumi-1"), str(path or ""), platform=plat),
        runner=runner,
        platform=plat,
    )
    set_model(slot)
    return slot.status()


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
        # The backends are shared host configuration (like the model);
        # the working state and approvals inside the Orchestrator are not.
        _CURRENT = Orchestrator(
            provider=_MODEL,
            memory=_MEMORY,
            vault=_VAULT,
            shadow=_shared_shadow(),
            owner=_OWNER,
        )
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

    The installed model/agent and any configured storage are deliberately
    NOT cleared: like the model, they are startup configuration, not
    per-invocation state. `set_model(None)` / `close_storage()` clear them.
    """
    global _CURRENT, _LAST
    _CURRENT = None
    _LAST = None
