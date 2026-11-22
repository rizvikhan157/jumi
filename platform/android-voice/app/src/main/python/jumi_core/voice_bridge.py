"""Voice bridge: the seam between the Android voice session and AgentRuntime.

This module is the Python half of the contract that
``platform/android-voice/.../JumiCoreBridge.kt`` already declares. It did not
exist in M3 v3.0.0; it is added here for the Chaquopy feasibility spike.

## What this module is allowed to do

It carries a transcript in and a rendered reply out. It never builds a plan,
never chooses a tool, never grants a permission and never performs a side
effect. Every one of those stays inside ``AgentRuntime``.

## What the pre-flight is, and is not

``handle`` inspects the *candidate* plan before execution for one reason only:
to decide whether the request must be deferred for confirmation, or refused
because the device is locked. That inspection is a **gate**, never an
authorization. ``confirm`` re-runs the whole instruction through
``AgentRuntime.run``, which re-validates the plan, re-checks the permission and
re-binds the digest. A gate that could be bypassed by calling ``confirm``
directly would be worthless, so ``confirm`` deliberately re-does all of it.

## Honesty about the brain

The spike brain is deterministic and performs no model inference. It proves the
transport, the permission boundary and the audit log. It does **not** prove
intelligence, and the rendered reply is a template, not generated language.
"""

from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass
from typing import Any

from .agent_runtime import AgentRuntime, RuntimePlan
from .application import JumiApplication
from .brain_adapter import MockBrainAdapter

# Tools that change durable state. A locked device may not run these.
WRITE_TOOLS = frozenset({"create_note", "reminder_create"})

# M0 plan-schema tool name -> runtime tool name, mirroring AgentRuntime.M0_TOOL_MAP.
# Multi-step plans name tools in the M0 vocabulary ("note_create"), while
# WRITE_TOOLS uses the runtime vocabulary ("create_note"). Without this map the
# locked-device check silently never matches a multi-step write.
_M0_TO_RUNTIME = {
    "calculator": "calculate",
    "note_create": "create_note",
    "note_read": "read_note",
    "note_list": "list_notes",
    "note_search": "search_notes",
    "reminder_create": "reminder_create",
    "file_list": "file_list",
    "file_read": "file_read",
}

# Runtime tool name -> skill-registry tool name, mirroring AgentRuntime._permission.
_REGISTRY_TOOL = {
    "create_note": "note_create",
    "read_note": "note_read",
    "list_notes": "note_list",
    "search_notes": "note_search",
}

_WAKE_PHRASES = (
    "hey jumi", "hi jumi", "ok jumi", "okay jumi", "hello jumi",
    "হেই জুমি", "হে জুমি", "আরে জুমি", "জুমি",
)

CONFIRMATION_TTL_SECONDS = 120


@dataclass
class _Pending:
    instruction: str
    created_at: float


class VoiceBridge:
    """One instance per app process; owns the runtime and the pending queue."""

    def __init__(self, application: JumiApplication, brain: Any | None = None):
        self.application = application
        self.brain = brain if brain is not None else MockBrainAdapter()
        self.runtime = AgentRuntime(self.brain, application)
        self._pending: dict[str, _Pending] = {}

    # ---------------------------------------------------------------- helpers

    @staticmethod
    def normalize(text: Any) -> str:
        """Strip a leading wake phrase and collapse whitespace."""
        if not isinstance(text, str):
            return ""
        value = re.sub(r"\s+", " ", text).strip()
        lowered = value.casefold()
        for phrase in _WAKE_PHRASES:
            if lowered.startswith(phrase):
                value = value[len(phrase):].lstrip(" ,.!?।—- ")
                break
        return value.strip(" ,.।")

    def _requires_confirmation(self, tool: str) -> bool:
        registry_tool = _REGISTRY_TOOL.get(tool, tool)
        definition = self.application.skill_registry.for_tool(registry_tool)
        return bool(definition is not None and definition.requires_confirmation)

    def _preflight(self, instruction: str) -> tuple[str | None, bool]:
        """Return (tool, is_multi_step). Advisory only; never authorizes."""
        try:
            candidate = self.brain.create_plan(instruction)
        except Exception:
            return None, False
        if isinstance(candidate, dict) and "schema_version" in candidate:
            return None, True
        try:
            plan = RuntimePlan.from_candidate(candidate)
        except Exception:
            return None, False
        return plan.tool, False

    def _m0_tools(self, instruction: str) -> list[str]:
        try:
            candidate = self.brain.create_plan(instruction)
        except Exception:
            return []
        if not isinstance(candidate, dict):
            return []
        steps = candidate.get("steps")
        if not isinstance(steps, list):
            return []
        return [
            _M0_TO_RUNTIME.get(s.get("tool"), s.get("tool"))
            for s in steps if isinstance(s, dict)
        ]

    # ------------------------------------------------------------- rendering

    @staticmethod
    def _render(result: Any) -> str:
        """Template renderer. Not generated language; see module docstring."""
        status = getattr(result, "status", "failed")
        if status == "blocked":
            return "I can't do that one. Nothing was changed."
        if status != "succeeded":
            return "Sorry, that didn't work. Nothing was changed."

        tool = (getattr(result, "plan", None) or {}).get("tool")
        value = getattr(result, "result", None)

        if tool == "calculate":
            return f"The answer is {value}."
        if tool == "list_notes":
            count = value.get("count") if isinstance(value, dict) else None
            if count == 0:
                return "You have no notes yet."
            return f"You have {count} notes."
        if tool == "create_note":
            title = value.get("title") if isinstance(value, dict) else None
            return f"Saved your note{f' titled {title}' if title else ''}."
        if tool == "read_note":
            content = value.get("content") if isinstance(value, dict) else None
            return f"Your note says: {content}" if content else "That note is empty."
        if tool == "search_notes":
            count = value.get("count") if isinstance(value, dict) else None
            return f"I found {count} matching notes."
        if tool == "reminder_create":
            return "Reminder saved."
        if tool == "file_list":
            count = value.get("count") if isinstance(value, dict) else None
            return f"I can see {count} files."
        if tool == "file_read":
            return "I read the file."
        return "Done."

    # ---------------------------------------------------------------- public

    def handle(self, command: Any, locked: bool = False) -> dict[str, Any]:
        instruction = self.normalize(command)
        if not instruction:
            return {"spoken": "I didn't catch that.", "status": "empty", "pending_token": None}

        tool, multi_step = self._preflight(instruction)

        if locked:
            if multi_step:
                if any(t in WRITE_TOOLS for t in self._m0_tools(instruction)):
                    return {"spoken": "Your phone is locked, so I can't change anything.",
                            "status": "locked", "pending_token": None}
            elif tool in WRITE_TOOLS:
                return {"spoken": "Your phone is locked, so I can't change anything.",
                        "status": "locked", "pending_token": None}

        if tool is not None and self._requires_confirmation(tool):
            token = str(uuid.uuid4())
            self._pending[token] = _Pending(instruction, time.monotonic())
            return {"spoken": "That needs your confirmation. Should I go ahead?",
                    "status": "needs_confirmation", "pending_token": token}

        result = self.runtime.run(instruction)
        return {"spoken": self._render(result), "status": result.status, "pending_token": None}

    def confirm(self, token: Any, locked: bool = False) -> dict[str, Any]:
        entry = self._take(token)
        if entry is None:
            return {"spoken": "That request has expired.", "status": "expired", "pending_token": None}
        if locked:
            return {"spoken": "Your phone is locked, so I can't change anything.",
                    "status": "locked", "pending_token": None}
        # Full re-validation and re-authorization happen inside run().
        result = self.runtime.run(entry.instruction)
        return {"spoken": self._render(result), "status": result.status, "pending_token": None}

    def decline(self, token: Any) -> dict[str, Any]:
        self._take(token)
        return {"spoken": "Okay, I won't do that.", "status": "cancelled", "pending_token": None}

    def _take(self, token: Any) -> _Pending | None:
        if not isinstance(token, str):
            return None
        entry = self._pending.pop(token, None)
        if entry is None:
            return None
        if time.monotonic() - entry.created_at > CONFIRMATION_TTL_SECONDS:
            return None
        return entry

    def pending_count(self) -> int:
        return len(self._pending)
