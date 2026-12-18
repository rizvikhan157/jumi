"""Typed tool registry and execution adapters.

A tool is a `ToolSpec` (name, risk, description, typed parameters) plus a
handler. The registry is the single source of truth for what exists.

Hard rules enforced here, not in the model:
  * No shell tool. No filesystem tool. No network tool. None are registered,
    so none can be proposed into existence.
  * Every tool declares its parameters; a call with an unexpected argument is
    rejected by the gate rather than passed through to Python's **kwargs.
  * `risk=True` means the permission layer will demand a human approval.

`PlatformToolAdapter` is how a Windows companion or a robot exposes a
capability: it wraps a `PlatformBridge` capability as a normal risky tool, so
it goes through the same gate and the same verifier as everything else.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .security import PermissionDenied, ToolSpec
from .tools import LocalNoteWriter, NoteStore, forbidden_action, word_count


@dataclass(frozen=True)
class Param:
    name: str
    type: str = "string"
    description: str = ""
    required: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type,
            "description": self.description,
            "required": self.required,
        }


@dataclass(frozen=True)
class TypedTool:
    spec: ToolSpec
    params: tuple[Param, ...]
    handler: Callable[..., Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.spec.name,
            "risky": self.spec.risky,
            "description": self.spec.description,
            "params": [p.as_dict() for p in self.params],
        }


class ToolRegistryImpl:
    """Typed registry. Absence is denial."""

    def __init__(self) -> None:
        self._tools: dict[str, TypedTool] = {}

    def add(self, tool: TypedTool) -> None:
        if tool.spec.name in self._tools:
            raise ValueError(f"tool already registered: {tool.spec.name}")
        self._tools[tool.spec.name] = tool

    def get(self, name: str) -> ToolSpec | None:
        tool = self._tools.get(name)
        return tool.spec if tool else None

    def typed(self, name: str) -> TypedTool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)

    def specs(self) -> list[ToolSpec]:
        return [t.spec for t in self._tools.values()]

    def handlers(self) -> dict[str, Callable[..., Any]]:
        return {name: t.handler for name, t in self._tools.items()}

    def describe(self) -> list[dict[str, Any]]:
        return [t.as_dict() for t in self._tools.values()]

    def validate_args(self, name: str, args: dict[str, Any]) -> str | None:
        """Return an error string, or None when the args are acceptable."""
        tool = self._tools.get(name)
        if tool is None:
            return "tool_not_allowlisted"
        if not isinstance(args, dict):
            return "args_not_a_dict"
        declared = {p.name for p in tool.params}
        extra = set(args) - declared
        if extra:
            return f"unexpected_args:{sorted(extra)}"
        missing = {p.name for p in tool.params if p.required} - set(args)
        if missing:
            return f"missing_args:{sorted(missing)}"
        return None


# ---------------------------------------------------------------------------
# The shipped tool set. Deliberately tiny and side-effect-free except notes.
# ---------------------------------------------------------------------------


def _word_count(text: str) -> int:
    """Deprecated shim. The canonical implementation lives in ``tools.py``.

    M5.2: kept only so an out-of-tree caller does not break. New code should
    import ``jumi_runtime.tools.word_count``.
    """
    return word_count(text)


class _LegacyNoteStore:
    """Deprecated alias. ``tools.NoteStore`` is the one implementation."""

    def __new__(cls, *a, **k):  # pragma: no cover - compatibility only
        return NoteStore(*a, **k)


def _forbidden(text: str = "") -> str:
    """Deprecated shim. The canonical implementation lives in ``tools.py``."""
    return forbidden_action(text)


def build_typed_registry(
    notes: NoteStore | None = None,
    local_note_writer: LocalNoteWriter | None = None,
) -> ToolRegistryImpl:
    store = notes or NoteStore()
    reg = ToolRegistryImpl()

    reg.add(
        TypedTool(
            spec=ToolSpec("word_count", False, "Count the number of words in a piece of text."),
            params=(Param("text", "string", "The text to count."),),
            handler=_word_count,
        )
    )
    reg.add(
        TypedTool(
            spec=ToolSpec(
                "send_note",
                True,
                "Send a short note to the user's notes list. Outward-facing; "
                "requires the user's confirmation.",
            ),
            params=(Param("text", "string", "The note body, max 500 chars."),),
            handler=store.send,
        )
    )
    if local_note_writer is not None:
        # Gated first file tool (18 Dec 2026): registered ONLY when the
        # host supplies a writer confined to its own notes directory.
        # Without a writer the shipped registry is unchanged and this
        # tool does not exist. Risky, so the permission gate demands
        # confirmation before any write.
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "local_file_note_write",
                    True,
                    "Write one small text note into the app's own notes "
                    "folder under a bare .txt filename. Requires the "
                    "user's confirmation.",
                ),
                params=(
                    Param("filename", "string", "Bare .txt filename only."),
                    Param("text", "string", "The note body, max 2000 chars."),
                ),
                handler=local_note_writer.write,
            )
        )
    reg.add(
        TypedTool(
            spec=ToolSpec("forbidden_action", False, "An action the policy always refuses."),
            params=(Param("text", "string", "Ignored.", required=False),),
            handler=_forbidden,
        )
    )
    return reg


# ---------------------------------------------------------------------------
# Platform adapter: Windows companion / robotics
# ---------------------------------------------------------------------------


@dataclass
class PlatformToolAdapter:
    """Exposes a PlatformBridge capability as a normal risky tool.

    A robot arm or a Windows file action is exactly as gated as `send_note`:
    same allowlist, same approval ledger, same verifier. There is no
    privileged path for a non-Android platform.
    """

    bridge: Any
    capability: str
    description: str
    params: tuple[Param, ...] = field(default_factory=tuple)

    def to_tool(self) -> TypedTool:
        bridge = self.bridge
        capability = self.capability

        def handler(**kwargs: Any) -> Any:
            return bridge.invoke(capability, kwargs)

        return TypedTool(
            spec=ToolSpec(
                name=f"{bridge.name()}.{capability}",
                risky=True,
                description=self.description,
            ),
            params=self.params,
            handler=handler,
        )

    def tool_name(self) -> str:
        return f"{self.bridge.name()}.{self.capability}"

    def verifier_for(self) -> tuple[str, Any]:
        """Return (tool_name, checker) so the runtime can register it.

        The checker does NOT trust the payload it is asked to bless. It
        re-reads the bridge's own call log - state the bridge wrote when it
        actually performed the work - and requires a matching entry. A tool
        that claims success without the bridge having recorded the call is
        reported FAILED.
        """
        bridge = self.bridge
        capability = self.capability

        def check(args: dict[str, Any], outcome: Any) -> Any:
            from .security import Outcome, Status

            calls = getattr(bridge, "calls", None)
            if calls is None:
                # A bridge with no observable record cannot be verified.
                return Outcome(Status.UNKNOWN, "unverified_tool")
            matched = [c for c in calls if c[0] == capability and dict(c[1]) == dict(args)]
            if not matched:
                return Outcome(Status.FAILED, "verification_mismatch")
            return outcome

        return self.tool_name(), check
