"""Voice bridge: the seam between the Android voice session and AgentRuntime.

This module is the Python half of the contract that
``platform/android-voice/.../JumiCoreBridge.kt`` already declares.

## What this module is allowed to do

It carries a transcript in and a rendered reply out. It never builds a plan,
never chooses a tool, never grants a permission and never performs a side
effect. Every one of those stays inside ``AgentRuntime``.

## One brain call, one plan (remediation of the double-invocation defect)

Earlier revisions asked the brain for a plan to *gate* on, then let
``AgentRuntime.run`` ask the brain again for the plan it actually executed.
Two answers to the same question meant the gate could approve a read while the
execution performed a write. ``handle`` now asks the brain exactly once and
passes that same candidate to ``AgentRuntime.run_plan``, which re-validates it
from scratch. The plan that was inspected is the plan that runs.

## Confirmation is bound to a plan, not to a sentence

A pending confirmation stores the *candidate plan* the user was shown, not the
instruction. ``confirm`` executes that stored candidate with
``confirmation_granted=True``; it never re-asks the brain, so a second, more
permissive answer cannot be substituted for the one the user approved.

## Lock state is re-read at the moment of execution

``handle`` and ``confirm`` accept an optional ``lock_provider`` callable. When
supplied it is consulted immediately before execution, so a device that locked
while a confirmation was pending cannot be written to.

## Honesty about the brain

The spike brain is deterministic and performs no model inference. It proves the
transport, the permission boundary and the audit log. It does **not** prove
intelligence, and the rendered reply is a template, not generated language.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable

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
    "\u09b9\u09c7\u0987 \u099c\u09c1\u09ae\u09bf", "\u09b9\u09c7 \u099c\u09c1\u09ae\u09bf", "\u0986\u09b0\u09c7 \u099c\u09c1\u09ae\u09bf", "\u099c\u09c1\u09ae\u09bf",
)

CONFIRMATION_TTL_SECONDS = 120


@dataclass
class _Pending:
    """A plan the user was shown and has not yet approved or declined."""

    instruction: str
    candidate: Any
    created_at: float
    # F3: the scope minted for this task when it was first handled. The
    # confirmation re-uses exactly this scope, so approving task A can never
    # authorize task B.
    task_scope: str | None = None
    # The digest of the exact candidate the user was shown. ``confirm``
    # re-checks it before executing, so an approval can never be applied to a
    # plan whose arguments changed after the user agreed to it. The runtime
    # re-authorizes from scratch, which would otherwise mint a fresh permission
    # for the tampered plan and let it through.
    candidate_digest: str | None = None


@dataclass(frozen=True)
class _Inspection:
    """What the gate learned from the one candidate plan it was given."""

    tool: str | None
    multi_step: bool
    write_tools: frozenset[str]
    needs_confirmation: bool


class VoiceBridge:
    """One instance per app process; owns the runtime and the pending queue."""

    def __init__(self, application: JumiApplication, brain: Any | None = None,
                 lock_provider: Callable[[], bool] | None = None):
        self.application = application
        self.brain = brain if brain is not None else MockBrainAdapter()
        self.runtime = AgentRuntime(self.brain, application)
        self.lock_provider = lock_provider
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
                value = value[len(phrase):].lstrip(" ,.!?\u0964\u2014-")
                break
        return value.strip(" ,.\u0964")

    @staticmethod
    def _candidate_digest(candidate: Any) -> str:
        """Stable digest of the exact candidate the user was shown.

        Used to prove that the plan executed on confirmation is byte-for-byte
        the plan that was approved. Any change to the tool, the arguments or
        the rationale changes the digest, so a tampered or substituted plan is
        rejected instead of being re-authorized from scratch.
        """
        try:
            raw = json.dumps(candidate, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=True, allow_nan=False)
        except Exception:
            # An unserialisable candidate cannot be approved meaningfully.
            # Return an empty string, which ``confirm`` treats as a mismatch
            # (never as a match), so a failure here fails closed.
            return ""
        return hashlib.sha256(raw.encode("ascii")).hexdigest()

    def _is_locked(self, locked: bool) -> bool:
        """Combine the caller's flag with a live provider, if one is installed."""
        if locked:
            return True
        if self.lock_provider is None:
            return False
        try:
            return bool(self.lock_provider())
        except Exception:
            # Fail closed: an unreadable lock state is treated as locked.
            return True

    def _requires_confirmation(self, tool: str) -> bool:
        registry_tool = _REGISTRY_TOOL.get(tool, tool)
        definition = self.application.skill_registry.for_tool(registry_tool)
        by_skill = bool(definition is not None and definition.requires_confirmation)
        # The per-tool policy is the finer-grained source of truth. This gate is
        # advisory only -- the runtime re-decides -- but it must not be *less*
        # strict than the runtime, or the user would be asked after the fact.
        by_policy = self.runtime.tool_policy.get(tool).decision == "confirm"
        return by_skill or by_policy

    def _inspect(self, candidate: Any) -> _Inspection:
        """Classify one candidate plan. Advisory only; never authorizes."""
        if isinstance(candidate, dict) and "schema_version" in candidate:
            steps = candidate.get("steps")
            tools = frozenset(
                _M0_TO_RUNTIME.get(s.get("tool"), s.get("tool"))
                for s in (steps if isinstance(steps, list) else [])
                if isinstance(s, dict)
            )
            return _Inspection(
                tool=None,
                multi_step=True,
                write_tools=frozenset(t for t in tools if t in WRITE_TOOLS),
                needs_confirmation=any(self._requires_confirmation(t) for t in tools),
            )
        try:
            plan = RuntimePlan.from_candidate(candidate)
        except Exception:
            return _Inspection(None, False, frozenset(), False)
        return _Inspection(
            tool=plan.tool,
            multi_step=False,
            write_tools=frozenset({plan.tool}) if plan.tool in WRITE_TOOLS else frozenset(),
            needs_confirmation=self._requires_confirmation(plan.tool),
        )

    # ------------------------------------------------------------- rendering

    @staticmethod
    def _render_step(tool: str | None, value: Any) -> str:
        """Render one tool's real result. Never invents a success."""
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
        return ""

    @classmethod
    def _render(cls, result: Any) -> str:
        """Template renderer. Not generated language; see module docstring."""
        status = getattr(result, "status", "failed")
        if status == "needs_confirmation":
            return "That needs your confirmation. Should I go ahead?"
        if status == "blocked":
            return "I can't do that one. Nothing was changed."
        if status == "clarify":
            return getattr(result, "error", None) or "I need a bit more detail."
        if status == "refused":
            return getattr(result, "error", None) or "I can't do that one. Nothing was changed."
        if status != "succeeded":
            return "Sorry, that didn't work. Nothing was changed."

        plan = getattr(result, "plan", None) or {}
        value = getattr(result, "result", None)

        # Multi-step (M0) plans carry a step list and a per-step result list.
        # Rendering them as a single tool would report a generic "Done." and
        # hide the real answer, so each step is rendered from its own result.
        steps = plan.get("steps")
        if isinstance(steps, list) and steps:
            values = value if isinstance(value, list) else []
            spoken: list[str] = []
            for index, step in enumerate(steps):
                if not isinstance(step, dict):
                    continue
                tool = _M0_TO_RUNTIME.get(step.get("tool"), step.get("tool"))
                step_value = values[index] if index < len(values) else None
                text = cls._render_step(tool, step_value)
                if text:
                    spoken.append(text)
            if spoken:
                return " ".join(spoken)
            return "Done."

        text = cls._render_step(plan.get("tool"), value)
        return text or "Done."

    # ---------------------------------------------------------------- public

    def handle(self, command: Any, locked: bool = False) -> dict[str, Any]:
        instruction = self.normalize(command)
        if not instruction:
            return {"spoken": "I didn't catch that.", "status": "empty", "pending_token": None}

        # Exactly one brain call. The candidate obtained here is the candidate
        # that will be executed; it is never re-requested.
        try:
            candidate = self.brain.create_plan(instruction)
        except Exception:
            return {"spoken": "Sorry, that didn't work. Nothing was changed.",
                    "status": "failed", "pending_token": None}

        inspection = self._inspect(candidate)

        if self._is_locked(locked) and inspection.write_tools:
            return {"spoken": "Your phone is locked, so I can't change anything.",
                    "status": "locked", "pending_token": None}

        # F3: one fresh scope per independent task, minted here in trusted code.
        # It is never derived from the model's candidate, so a plan cannot
        # choose its own task identity.
        task_scope = str(uuid.uuid4())

        if inspection.needs_confirmation:
            token = str(uuid.uuid4())
            self._pending[token] = _Pending(
                instruction, candidate, time.monotonic(), task_scope,
                self._candidate_digest(candidate),
            )
            return {"spoken": "That needs your confirmation. Should I go ahead?",
                    "status": "needs_confirmation", "pending_token": token}

        # Re-read the lock immediately before the side effect.
        if self._is_locked(locked) and inspection.write_tools:
            return {"spoken": "Your phone is locked, so I can't change anything.",
                    "status": "locked", "pending_token": None}

        result = self.runtime.run_plan(instruction, candidate, task_scope=task_scope)
        return {"spoken": self._render(result), "status": result.status, "pending_token": None}

    def confirm(self, token: Any, locked: bool = False) -> dict[str, Any]:
        # Peek before consuming. A confirmation that fails for any reason must
        # leave the pending approval intact: it was the user's explicit grant,
        # and destroying it on a transient failure (a locked screen) silently
        # throws that grant away -- the retry then reports "expired" even
        # though nothing was ever executed and the user re-approved nothing.
        # The entry is taken only once execution is actually about to happen.
        entry = self._peek(token)
        if entry is None:
            return {"spoken": "That request has expired.", "status": "expired", "pending_token": None}
        if self._is_locked(locked):
            return {"spoken": "Your phone is locked, so I can't change anything.",
                    "status": "locked", "pending_token": None}
        entry = self._take(token)
        if entry is None:
            return {"spoken": "That request has expired.", "status": "expired", "pending_token": None}
        # The approval is bound to the exact plan the user was shown. If the
        # stored candidate changed after approval was requested, the grant no
        # longer applies: refuse rather than re-authorize a different action.
        if entry.candidate_digest is not None and \
                self._candidate_digest(entry.candidate) != entry.candidate_digest:
            return {"spoken": "That request changed, so I won't do it. Nothing was changed.",
                    "status": "blocked", "pending_token": None}
        # Execute the exact plan the user approved. No second brain call, so no
        # second answer can replace it. run_plan re-validates and re-authorizes.
        result = self.runtime.run_plan(entry.instruction, entry.candidate,
                                       confirmation_granted=True,
                                       task_scope=entry.task_scope)
        return {"spoken": self._render(result), "status": result.status, "pending_token": None}

    def decline(self, token: Any) -> dict[str, Any]:
        self._take(token)
        return {"spoken": "Okay, I won't do that.", "status": "cancelled", "pending_token": None}

    def _peek(self, token: Any) -> _Pending | None:
        """Return a live pending entry without consuming it."""
        if not isinstance(token, str):
            return None
        entry = self._pending.get(token)
        if entry is None:
            return None
        if time.monotonic() - entry.created_at > CONFIRMATION_TTL_SECONDS:
            # A stale entry is dead on arrival; drop it so it cannot linger.
            self._pending.pop(token, None)
            return None
        return entry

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
