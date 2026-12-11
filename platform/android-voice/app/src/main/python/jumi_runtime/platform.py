"""Windows companion and future robotics integration interfaces.

Android is the first platform, not the only one. This module defines the
contract a non-Android surface implements so it can be driven by the SAME
runtime, the SAME permission gate and the SAME verifier.

There is no privileged path. A capability exposed by a Windows companion or
a robot is wrapped by `PlatformToolAdapter` as a risky tool, which means it
needs a human approval exactly like `send_note` does.

Nothing here opens a socket, spawns a process, or touches a filesystem. The
transport is supplied by the caller; this module only defines the shape and
provides an in-memory reference implementation for tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .security import PermissionDenied, redact

MAX_CAPABILITIES = 32


@dataclass(frozen=True)
class Capability:
    name: str
    description: str
    risky: bool = True
    params: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": redact(self.description),
            "risky": self.risky,
            "params": list(self.params),
        }


class PlatformError(RuntimeError):
    """A platform bridge failed. Surfaced as FAILED, never as success."""


class InMemoryPlatformBridge:
    """Reference implementation. Records calls, executes nothing real.

    Used to prove the adapter path end to end without a Windows machine or a
    robot. It is a TEST DOUBLE and is labelled as such.
    """

    def __init__(self, name: str = "reference", capabilities: list[Capability] | None = None) -> None:
        self._name = name
        self._caps = {c.name: c for c in (capabilities or [])}
        if len(self._caps) > MAX_CAPABILITIES:
            raise PlatformError("too many capabilities")
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def name(self) -> str:
        return self._name

    def capabilities(self) -> list[str]:
        return sorted(self._caps)

    def describe(self) -> list[dict[str, Any]]:
        return [c.as_dict() for c in self._caps.values()]

    def invoke(self, capability: str, args: dict[str, Any]) -> Any:
        cap = self._caps.get(capability)
        if cap is None:
            raise PermissionDenied(f"unknown capability: {capability}")
        if not isinstance(args, dict):
            raise PermissionDenied("args must be a dict")
        extra = set(args) - set(cap.params)
        if extra:
            raise PermissionDenied(f"unexpected args: {sorted(extra)}")
        self.calls.append((capability, dict(args)))
        return f"{self._name}:{capability} acknowledged"


def windows_reference_bridge() -> InMemoryPlatformBridge:
    """The capability set a Windows companion would expose first."""
    return InMemoryPlatformBridge(
        name="windows",
        capabilities=[
            Capability("open_app", "Open an application by name.", True, ("app",)),
            Capability("read_clipboard", "Read the current clipboard text.", True, ()),
            Capability("notify", "Show a desktop notification.", True, ("title", "body")),
        ],
    )


def robot_reference_bridge() -> InMemoryPlatformBridge:
    """The capability set a robot would expose first. All risky, all gated."""
    return InMemoryPlatformBridge(
        name="robot",
        capabilities=[
            Capability("move", "Move the base by a relative amount.", True, ("metres",)),
            Capability("speak", "Speak a phrase through the robot speaker.", True, ("text",)),
        ],
    )
