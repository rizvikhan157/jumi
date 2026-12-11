"""Model/provider abstraction for future Jumi-1 integration.

The runtime never imports a vendor SDK. A provider is any object with a
`propose(prompt, tools) -> Proposal` method. That is the entire contract.

Shipped here:
  * `UnconfiguredProvider` - honest default. Proposes nothing, so the runtime
    answers "no model configured". Never fabricates.
  * `ScriptedProvider`     - TEST DOUBLE. Replays canned proposals. Not
    intelligence, and must never be reported as such.
  * `CallableProvider`     - adapts a plain function, which is how a local
    Jumi-1 inference call or a hosted HTTP call plugs in without this file
    changing.

What is deliberately NOT here: any HTTP client, any API-key reading, any
retry/backoff against a paid endpoint. Adding a real provider is a separate,
explicit decision with its own cost and privacy review.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .model import Proposal


class ProviderError(RuntimeError):
    """A provider failed. The runtime turns this into a FAILED reply."""


@dataclass(frozen=True)
class ProviderInfo:
    name: str
    kind: str  # "local" | "hosted" | "test" | "none"
    model_id: str = ""
    requires_network: bool = False
    requires_key: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "model_id": self.model_id,
            "requires_network": self.requires_network,
            "requires_key": self.requires_key,
        }


class UnconfiguredProvider:
    """No model. Proposes nothing. This is the honest default."""

    info = ProviderInfo(name="unconfigured", kind="none")

    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Proposal:
        return Proposal(kind="answer", answer="")


class ScriptedProvider:
    """TEST DOUBLE. Replays a fixed sequence. No reasoning, no network."""

    info = ProviderInfo(name="scripted", kind="test")

    def __init__(self, script: list[Proposal] | None = None) -> None:
        self._script = list(script or [])
        self._i = 0
        self.seen: list[str] = []

    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Proposal:
        self.seen.append(prompt)
        if self._i < len(self._script):
            step = self._script[self._i]
            self._i += 1
            return step
        return Proposal(kind="answer", answer="no more steps")


class CallableProvider:
    """Adapts a plain function to the provider contract.

    This is the seam a real Jumi-1 model uses:

        def jumi1(prompt, tools):
            ...  # local inference, returns Proposal
        runtime = AgentRuntime(model=CallableProvider(jumi1, info=...))

    Nothing else in the runtime changes.
    """

    def __init__(
        self,
        fn: Callable[[str, list[dict[str, Any]]], Proposal],
        info: ProviderInfo | None = None,
    ) -> None:
        if not callable(fn):
            raise ProviderError("provider function must be callable")
        self._fn = fn
        self.info = info or ProviderInfo(name="callable", kind="local")

    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Proposal:
        try:
            result = self._fn(prompt, tools)
        except Exception as exc:  # noqa: BLE001 - surfaced as FAILED, not success
            raise ProviderError(f"provider raised {type(exc).__name__}") from exc
        if not isinstance(result, Proposal):
            raise ProviderError("provider must return a Proposal")
        return result


@dataclass
class ProviderRegistry:
    """Named providers, so a build can offer a choice without code changes."""

    _providers: dict[str, Any] = field(default_factory=dict)
    _active: str = "unconfigured"

    def __post_init__(self) -> None:
        if not self._providers:
            self._providers["unconfigured"] = UnconfiguredProvider()

    def register(self, name: str, provider: Any) -> None:
        self._providers[name] = provider

    def use(self, name: str) -> bool:
        if name not in self._providers:
            return False
        self._active = name
        return True

    def active(self) -> Any:
        return self._providers[self._active]

    def active_name(self) -> str:
        return self._active

    def names(self) -> list[str]:
        return sorted(self._providers)

    def describe(self) -> list[dict[str, Any]]:
        out = []
        for name in self.names():
            provider = self._providers[name]
            info = getattr(provider, "info", None)
            out.append(info.as_dict() if info else {"name": name, "kind": "unknown"})
        return out
