"""Interface contracts for the unified Jumi architecture.

Every layer talks to its neighbours through a Protocol defined here, never
through a concrete class. That is what makes the layers independently
replaceable: swapping the model provider, the memory backend or the tool
registry changes one constructor argument and nothing else.

Design rules encoded in these contracts (founder directives, binding):

  * The model is UNTRUSTED. It may only *propose*. `ModelProvider.propose`
    returns a Proposal and nothing more; it has no handle on a tool, a
    permission decision, or a memory write.
  * Permission decisions are made OUTSIDE the model, by `PermissionPolicy`.
  * Every tool result is re-derived by `ResultVerifier` before it may be
    reported as success.
  * Nothing here writes to disk. Persistence is an explicit, separate
    decision that this milestone does not take.

These are structural types only - no behaviour, no imports of the layers
themselves, so this module can be imported by every layer without a cycle.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

# ---------------------------------------------------------------------------
# Model layer
# ---------------------------------------------------------------------------


@runtime_checkable
class ModelProvider(Protocol):
    """The ONLY surface a model implementation has to satisfy.

    A local Jumi-1 model, a hosted API, or a test double all implement this
    one method. The runtime never constructs a provider client and never
    reads an API key: whatever object is handed in is the only thing that
    can reach a network, and by default nothing does.
    """

    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Any:  # -> Proposal
        ...


# ---------------------------------------------------------------------------
# Tool layer
# ---------------------------------------------------------------------------


@runtime_checkable
class ToolHandler(Protocol):
    """A callable tool body. Receives validated kwargs, returns a payload."""

    def __call__(self, **kwargs: Any) -> Any:
        ...


@runtime_checkable
class ToolRegistry(Protocol):
    """Typed lookup of the tools that exist at all.

    A name absent from the registry does not exist. There is no dynamic
    discovery, no plugin loading from the model, and no way for a proposal
    to widen this set.
    """

    def get(self, name: str) -> Any | None:  # -> ToolSpec | None
        ...

    def names(self) -> list[str]:
        ...

    def describe(self) -> list[dict[str, Any]]:
        ...


# ---------------------------------------------------------------------------
# Permission layer
# ---------------------------------------------------------------------------


@runtime_checkable
class PermissionPolicy(Protocol):
    """Decides whether a proposed call may run. Never consults the model."""

    def check(self, tool: str, args: dict[str, Any]) -> Any:  # -> Outcome
        ...


@runtime_checkable
class ResultVerifier(Protocol):
    """Re-derives the truth of a tool result independently of the caller."""

    def verify(self, tool: str, args: dict[str, Any], outcome: Any) -> Any:  # -> Outcome
        ...


# ---------------------------------------------------------------------------
# Memory layer
# ---------------------------------------------------------------------------


@runtime_checkable
class MemoryStore(Protocol):
    """Owner-scoped, capped, redacting memory.

    `remember` is deliberately NOT called by the model. A memory write is a
    runtime decision made after a verified success, and it passes through
    redaction first.
    """

    def remember(self, owner: str, text: str, source: str = "chat") -> int:
        ...

    def recall(self, owner: str, query: str = "", limit: int = 20) -> list[Any]:
        ...

    def forget(self, owner: str, entry_id: int) -> bool:
        ...

    def clear(self, owner: str) -> None:
        ...


# ---------------------------------------------------------------------------
# Skills layer
# ---------------------------------------------------------------------------


@runtime_checkable
class SkillRegistry(Protocol):
    """Reusable, versioned skills with an explicit lifecycle.

    A skill is a named, described capability that maps onto one or more
    tools. It is NOT executable on its own: enabling a skill only makes its
    tools eligible, and the permission layer still gates every call.
    """

    def register(self, skill: Any) -> None:  # -> Skill
        ...

    def get(self, name: str) -> Any | None:  # -> Skill | None
        ...

    def enable(self, name: str) -> bool:
        ...

    def disable(self, name: str) -> bool:
        ...

    def active(self) -> list[Any]:
        ...


# ---------------------------------------------------------------------------
# Workflow layer
# ---------------------------------------------------------------------------


@runtime_checkable
class CheckpointStore(Protocol):
    """Where workflow state is held between steps.

    The default implementation is in-memory. A durable store can be supplied
    later without touching the workflow engine, which is the whole point of
    the seam.
    """

    def save(self, run_id: str, state: dict[str, Any]) -> None:
        ...

    def load(self, run_id: str) -> dict[str, Any] | None:
        ...

    def drop(self, run_id: str) -> None:
        ...


# ---------------------------------------------------------------------------
# Observability layer
# ---------------------------------------------------------------------------


@runtime_checkable
class EventSink(Protocol):
    """Receives redacted events. Never receives raw secrets."""

    def emit(self, level: str, event: str, **fields: Any) -> None:
        ...


# ---------------------------------------------------------------------------
# Platform layer (Windows companion, robotics)
# ---------------------------------------------------------------------------


@runtime_checkable
class PlatformBridge(Protocol):
    """A non-Android surface Jumi can drive.

    Android is the first platform, not the only one. A Windows companion or
    a robot implements this and gets the same runtime, the same gate and the
    same verifier - it does not get a second, weaker path.
    """

    def name(self) -> str:
        ...

    def capabilities(self) -> list[str]:
        ...

    def invoke(self, capability: str, args: dict[str, Any]) -> Any:
        ...
