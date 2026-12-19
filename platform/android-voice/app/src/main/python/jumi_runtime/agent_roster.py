"""Slice 75: user-chosen multi-agent roster (host-invoked core only).

Rizvi's orders honoured here: multi-agent must be seated in the
architecture, not UI only ("ata just ui ux e dibe na architecture eo
dhukao"); the user himself chooses each specialist's mascot, name and
tasks ("user k option dibe je kon mascot selet korbe kon agent er nam
ki ki kaj korbe o shob dibe"); and every specialist shares ONE simple
mascot family, Grok-like only in simplicity - explicitly NOT Zozo
(Zozo stays the Jumi companion) and with no Grok name/logo/copy.

Honest bounds, stated in code rather than implied:

  * Specialist agents are role labels over the ONE existing gated
    executor. This module executes nothing itself and creates no new
    principal: a specialist request is preflighted against the
    existing default-deny PermissionGateway as the local owner (the
    same check the orchestrator and daily_learning already run) and,
    only when the gateway allows, handed to a host-supplied executor
    which is main Jumi's execution path. Per-agent independent
    execution is NOT backed and is never claimed; there is no
    label-only "agent ran" success - with no executor wired the
    result is executor_unavailable and nothing runs.
  * Main Jumi is the sole planning/permission gate. DENY paths stay
    denied: a disabled or unassigned specialist never runs, an
    unassigned task never runs, a gateway denial (including the
    no-grant microphone/contacts pathways) never reaches the
    executor, and no gateway means fail-closed no_gateway.
  * Defaults are safe: the roster starts empty and new agents start
    disabled; enabling needs explicit owner confirmation.
  * Slice 77 adds one optional owner-chosen instruction line per
    agent (max 240 chars, credential-like text refused). It is
    carried only inside the descriptor handed to the host main-
    Jumi executor AFTER the gateway allows, and never widens any
    permission: disabled/denied requests never reach an executor,
    so their instruction never leaves this service either.
  * Slice 79 wires this core into the phone: bridge host functions
    (android_bridge.agent_roster_*) plus the details-panel
    multi-agent setup surface in MainActivity, where the owner
    chooses name/sparklet variant/role/tasks/instruction/on-off.
    Persistence is export_state/import_state carried by the host's
    shared-books SQLite snapshot (optional agent_roster section,
    slice 79) and restored at configure_storage; the service itself
    still writes no disk and no network. Chat turns remain main
    Jumi's gated path with the routed specialist as a label.
    Per-agent independent execution is still NOT backed: specialists
    have no principal of their own and never bypass the one gate.

  * Slice 92 hardens the executor contract only (no new tool, no
    execution claim): ``executed=True`` is returned ONLY on a
    verified success result from the host executor (an Outcome /
    dict with status succeeded/success/ok and no explicit
    verified=False or ok=False, or a dict with both verified and
    ok explicitly True). BLOCKED, NEEDS_CONFIRMATION, partial,
    refused, failed or otherwise unverified results - and an
    executor that raises - yield ``executed=False`` with a fixed
    honest reason (executor_blocked, executor_needs_confirmation,
    executor_failed, executor_partial, executor_unverified or
    executor_error). The bridge deliberately keeps executor=None:
    status_dict derives ``executor_wired`` from
    ``self._executor is not None``, which feeds the bridge flat
    reply, the Kotlin executorWired flag and the
    agent_status_line string - installing even an honest stub
    would flip ``executor_wired`` to true on every shipped
    surface and falsely claim a wired specialist executor.

  * Slice 94 (owner decision "Explicit wiring Slice 94 banao")
    supersedes the slice-92 stub-vs-None shipped choice with
    EXPLICIT host wiring only: android_bridge constructs this
    service with specialist_executor.SpecialistExecutor, whose
    allowlisted voice/memory/chat text tasks run through main
    Jumi's Orchestrator.execute_verified under the unchanged
    slice-92 contract above. The constructor default stays
    executor=None = nothing runs (no auto-wire inversion), so
    executor_wired is honest only where a host truly wired an
    executor; file/photo/browser tasks remain unavailable
    (tool_unmapped). Per-agent independent execution is still NOT
    backed - one gate, one executor path, specialists are labels
    with gated allowlisted tasks, never their own principal.

  * Slice 98 adds per-specialist least-privilege scope, instant
    revoke and bounded concurrency (specialist_scope.py). A scope
    can only NARROW reach: an out-of-scope or revoked request is
    refused BEFORE the gateway and BEFORE any executor. No scope
    registered for an agent = no opinion, so the pre-Slice-98
    gateway-only behaviour is preserved exactly. A second in-flight
    specialist request is refused (concurrency_limit), never queued.

  * Slice 99 adds a bounded specialist-iteration budget (the
    adapted Hermes ``IterationBudget``, iteration_budget.py, MIT,
    pinned 8638d835). The budget is consumed only after every
    preflight check and a gateway ALLOW, immediately before the
    executor call; an exhausted budget refuses with
    iteration_budget_exhausted and the executor is never called.
    An executor exception refunds (the iteration never ran). The
    constructor default stays None = unbounded (pre-Slice-99
    behaviour); the bridge supplies a budget explicitly.

Pattern sources (Slice 75 audit, see docs/OPEN_SOURCE_REUSE_AUDIT.md):
open-bot candidates audited upstream, NONE integrated (server/TS
monorepos, no separable phone-fit component); OpenClaw separable
verdicts from Slice 73 stand. This roster is original stdlib code.
"""

from __future__ import annotations

import re
import time
from typing import Any, Callable

from .iteration_budget import IterationBudget
from .micro_agents import route as _micro_route

# One simple geometric mascot family for ALL specialists. Variants are
# plain spark marks (dot/ring/kite/wave), text-labelled, never a
# character: visually distinct from Zozo by construction, and the
# variant allowlist rejects any zozo/grok variant outright.
MASCOT_FAMILY = "sparklet"
MASCOT_VARIANTS = (
    "sparklet-dot",
    "sparklet-ring",
    "sparklet-kite",
    "sparklet-wave",
)
MASCOT_LABELS = {
    "sparklet-dot": "Sparklet dot",
    "sparklet-ring": "Sparklet ring",
    "sparklet-kite": "Sparklet kite",
    "sparklet-wave": "Sparklet wave",
}
_FORBIDDEN_MASCOT_WORDS = ("zozo", "grok")

# Future UI touches must keep >= 48dp targets; no UI ships here.
TOUCH_TARGET_DP = 48

# Slice 100: bounded sequential delegation. A chain may hand work
# specialist-to-specialist at most this many hops, in order, through
# the same preflight/scope/gateway/budget checks per hop.
MAX_DELEGATION_HOPS = 4

ROLES = ("voice", "memory", "file", "photo", "browser", "chat")

TASK_CATALOG: dict[str, tuple[str, ...]] = {
    "voice": ("listen", "speak"),
    "memory": ("remember", "recall", "forget"),
    "file": ("read-file", "organize-files", "search-files"),
    "photo": ("find-photo", "describe-photo", "search-photos"),
    "browser": ("search-web", "open-link"),
    "chat": ("draft-message", "summarize-chat"),
}

TASK_ROLE: dict[str, str] = {
    task: role for role, tasks in TASK_CATALOG.items() for task in tasks
}

_TASK_KEYWORDS: dict[str, tuple[str, ...]] = {
    "listen": ("listen", "shuno", "শোনো"),
    "speak": ("speak", "bolo", "বলো", "কথা বল"),
    "remember": ("remember", "mone rakho", "মনে রাখ"),
    "recall": ("recall", "মনে কর", "mone koro"),
    "forget": ("forget", "vule jao", "ভুলে"),
    "read-file": ("read file", "open file", "file খোল", "file poro"),
    "organize-files": ("organize file", "sort file", "folder sajao"),
    "search-files": ("search files", "find note", "file khujo", "নোট খুঁজ"),
    "find-photo": ("find photo", "photo khujo", "ছবি খুঁজ"),
    "search-photos": ("search photos", "photo search", "ছবি সার্চ"),
    "describe-photo": ("describe photo", "what is in this photo"),
    "search-web": ("search web", "browse", "ওয়েব খুঁজ", "google"),
    "open-link": ("open link", "website", "ওয়েবসাইট খোল"),
    "draft-message": ("draft message", "write a message", "msg lekho"),
    "summarize-chat": ("summarize chat", "summary of chat", "চ্যাট সামার"),
}

_NAME_MAX = 40
_TASKS_MAX = 8
_AUDIT_CAP = 1000


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _bad_mascot_word(text: str) -> bool:
    low = text.lower()
    return any(w in low for w in _FORBIDDEN_MASCOT_WORDS)


def _valid_name(name: Any) -> str:
    text = _clean(name)
    if not text or len(text) > _NAME_MAX or _bad_mascot_word(text):
        return ""
    return text


def _valid_tasks(role: str, tasks: Any) -> tuple[str, ...] | None:
    if not isinstance(tasks, (list, tuple, set, frozenset)):
        return None
    items = [_clean(t).lower() for t in tasks]
    if not items or len(items) > _TASKS_MAX:
        return None
    if any(not t for t in items) or len(set(items)) != len(items):
        return None
    allowed = TASK_CATALOG.get(role, ())
    if any(t not in allowed for t in items):
        return None
    return tuple(items)


_INSTRUCTION_MAX = 240
_CREDENTIAL_RES = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b(?:password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]", re.I),
    re.compile(r"\bBearer\s+\S+", re.I),
    re.compile(r"\b(?:sk-|ghp_|github_pat_|AKIA|AIza|xox[bpars]-)[A-Za-z0-9_-]{8,}"),
)


def _clean_instruction(value: Any) -> str | None:
    """Owner-chosen one-line instruction; None means refuse whole."""
    if value is None:
        return ""
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if not text:
        return ""
    if len(text) > _INSTRUCTION_MAX:
        return None
    if any(ord(c) < 32 for c in text):
        return None
    if _bad_mascot_word(text):
        return None
    if any(rx.search(text) for rx in _CREDENTIAL_RES):
        return None
    return text


# -- Slice 92: executor-result contract (fail-closed) -----------------------
# A host executor result counts as executed ONLY when it carries an
# explicit verified-success shape. Anything else - BLOCKED,
# NEEDS_CONFIRMATION, partial, refused, failed, a legacy
# {"executed_by": ...} dict with no status/verified/ok claim, None,
# or a non-dict/non-Outcome value - is executed=False. Reasons are
# fixed tokens derived from a small status vocabulary; arbitrary
# executor text is never echoed into the reason or the audit.
_EXECUTOR_SUCCESS_STATUSES = frozenset({"succeeded", "success", "ok"})
_EXECUTOR_FAILURE_REASONS = {
    "blocked": "executor_blocked",
    "needs_confirmation": "executor_needs_confirmation",
    "failed": "executor_failed",
    "failure": "executor_failed",
    "error": "executor_failed",
    "refused": "executor_refused",
    "denied": "executor_denied",
    "partial": "executor_partial",
    "locked": "executor_failed",
    "expired": "executor_failed",
    "clarify": "executor_unverified",
    "empty": "executor_unverified",
    "unknown": "executor_unverified",
    "tool_unmapped": "tool_unmapped",
    "unmapped": "tool_unmapped",
}


def _executor_verified_success(result: Any) -> tuple[bool, str]:
    """(verified_success, honest_reason) for one executor result.

    Success requires: a status of succeeded/success/ok (Outcome
    enum, plain string, or dict ``status``) with no explicit
    ``verified=False`` / ``ok=False``, OR a dict carrying both
    ``verified=True`` and ``ok=True`` with no failure status.
    PARTIAL is deliberately not full success here.
    """
    status_raw: Any = None
    verified_flag: Any = None
    ok_flag: Any = None
    if isinstance(result, dict):
        status_raw = result.get("status")
        verified_flag = result.get("verified")
        ok_flag = result.get("ok")
    elif result is not None and hasattr(result, "status"):
        status_attr = getattr(result, "status")
        status_raw = getattr(status_attr, "value", status_attr)
        verified_flag = getattr(result, "verified", None)
        ok_flag = getattr(result, "ok", None)
    else:
        return False, "executor_unverified"
    status = str(status_raw or "").strip().lower()
    if status in _EXECUTOR_SUCCESS_STATUSES:
        if verified_flag is False or ok_flag is False:
            return False, "executor_unverified"
        return True, "ok"
    if status:
        return False, _EXECUTOR_FAILURE_REASONS.get(
            status, "executor_unverified")
    if verified_flag is True and ok_flag is True:
        return True, "ok"
    if ok_flag is False:
        return False, "executor_failed"
    return False, "executor_unverified"


class AgentRosterService:
    """Persisted-by-host roster of user-chosen specialist agents."""

    def __init__(
        self,
        gateway_getter: Callable[[], Any] | None = None,
        owner_getter: Callable[[], Any] | None = None,
        clock: Callable[[], float] | None = None,
        executor: Callable[[dict[str, Any]], Any] | None = None,
        audit_cap: int = _AUDIT_CAP,
        scope_registry: Any = None,
        max_concurrent: int = 1,
        iteration_budget: Any = None,
    ) -> None:
        self._gateway_getter = gateway_getter or (lambda: None)
        self._owner_getter = owner_getter or (lambda: "local")
        self._clock = clock or time.monotonic
        # Host-supplied MAIN Jumi executor. None = nothing can run;
        # the roster never executes specialist work itself.
        self._executor = executor
        self._audit_cap = max(1, int(audit_cap))
        # Slice 98: optional per-specialist least-privilege scope book.
        # None keeps the pre-Slice-98 gateway-only behaviour exactly.
        self._scope_registry = scope_registry
        # Slice 98: bounded concurrency between specialists. One
        # specialist execution in flight at a time by default; a
        # second concurrent request is refused, never queued.
        self._max_concurrent = max(1, int(max_concurrent))
        # Slice 99: optional bounded specialist-iteration budget
        # (adapted Hermes IterationBudget, MIT). None keeps the
        # pre-Slice-99 unbounded behaviour exactly.
        self._iteration_budget = iteration_budget
        self._in_flight = 0
        self._agents: dict[str, dict[str, Any]] = {}
        self._seq = 0
        self._audit: list[dict[str, Any]] = []

    # -- plumbing -----------------------------------------------------------

    def _now(self) -> float:
        return float(self._clock())

    def _owner(self) -> str:
        return _clean(self._owner_getter()) or "local"

    def _record(self, action: str, outcome: str, reason: str,
                role: str = "") -> None:
        # Metadata only: role/outcome/reason/counts - never agent
        # names, task text or user content.
        self._audit.append({
            "kind": "agent_roster",
            "action": action,
            "outcome": outcome,
            "reason": reason,
            "role": role,
            "at": self._now(),
        })
        while len(self._audit) > self._audit_cap:
            del self._audit[0]

    def audit_events(self) -> list[dict[str, Any]]:
        return [dict(e) for e in self._audit]

    def has_network_surface(self) -> bool:
        return False

    def has_disk_surface(self) -> bool:
        return False

    # -- roster CRUD ----------------------------------------------------------

    def _public(self, agent: dict[str, Any]) -> dict[str, Any]:
        label = MASCOT_LABELS.get(agent["mascot_variant"], MASCOT_LABELS["sparklet-dot"])
        status = "enabled" if agent["enabled"] else "disabled"
        return {
            "agent_id": agent["agent_id"],
            "name": agent["name"],
            "role": agent["role"],
            "mascot_family": MASCOT_FAMILY,
            "mascot_variant": agent["mascot_variant"],
            # Text label for screen readers; status is a word, never
            # colour-only.
            "accessible_label": (
                f"{label} icon for {agent['name']}, {agent['role']} "
                f"specialist, {status}"
            ),
            "status_label": status,
            "tasks": list(agent["tasks"]),
            "instruction": agent.get("instruction", ""),
            "enabled": bool(agent["enabled"]),
            "executor": "main_jumi",
            "gate_required": True,
        }

    def add_agent(self, name: Any, role: Any, mascot_variant: Any,
                  tasks: Any, *, enabled: Any = False,
                  instruction: Any = None) -> dict[str, Any]:
        base = {"ok": False, "reason": "", "agent": None}
        name_clean = _valid_name(name)
        role_clean = _clean(role).lower()
        variant = _clean(mascot_variant).lower()
        if not name_clean or role_clean not in ROLES:
            self._record("add", "refused", "bad_agent")
            return {**base, "reason": "bad_agent"}
        if variant not in MASCOT_VARIANTS or _bad_mascot_word(variant):
            self._record("add", "refused", "bad_mascot_variant", role_clean)
            return {**base, "reason": "bad_mascot_variant"}
        valid_tasks = _valid_tasks(role_clean, tasks)
        if valid_tasks is None:
            self._record("add", "refused", "bad_tasks", role_clean)
            return {**base, "reason": "bad_tasks"}
        instruction_clean = _clean_instruction(instruction)
        if instruction_clean is None:
            self._record("add", "refused", "bad_instruction", role_clean)
            return {**base, "reason": "bad_instruction"}
        if enabled is True:
            self._record("add", "refused", "enable_requires_owner_confirm",
                         role_clean)
            return {**base, "reason": "enable_requires_owner_confirm"}
        self._seq += 1
        agent_id = f"agent-{self._seq}"
        agent = {
            "agent_id": agent_id,
            "name": name_clean,
            "role": role_clean,
            "mascot_variant": variant,
            "tasks": valid_tasks,
            "instruction": instruction_clean,
            "enabled": False,  # safe default: nothing runs unassigned
        }
        self._agents[agent_id] = agent
        self._record("add", "added", "ok", role_clean)
        return {**base, "ok": True, "reason": "ok",
                "agent": self._public(agent)}

    def update_agent(self, agent_id: Any, *, name: Any = None,
                     role: Any = None, mascot_variant: Any = None,
                     tasks: Any = None,
                     instruction: Any = None) -> dict[str, Any]:
        base = {"ok": False, "reason": "", "agent": None}
        agent = self._agents.get(_clean(agent_id))
        if agent is None:
            return {**base, "reason": "agent_not_found"}
        new_name = agent["name"] if name is None else _valid_name(name)
        new_role = agent["role"] if role is None else _clean(role).lower()
        new_variant = (agent["mascot_variant"] if mascot_variant is None
                       else _clean(mascot_variant).lower())
        if not new_name or new_role not in ROLES:
            self._record("update", "refused", "bad_agent", agent["role"])
            return {**base, "reason": "bad_agent"}
        if new_variant not in MASCOT_VARIANTS or _bad_mascot_word(new_variant):
            self._record("update", "refused", "bad_mascot_variant", new_role)
            return {**base, "reason": "bad_mascot_variant"}
        new_instruction = agent.get("instruction", "") if instruction is None \
            else _clean_instruction(instruction)
        if new_instruction is None:
            self._record("update", "refused", "bad_instruction", new_role)
            return {**base, "reason": "bad_instruction"}
        new_tasks = _valid_tasks(new_role, tasks) if tasks is not None else \
            _valid_tasks(new_role, agent["tasks"])
        if new_tasks is None:
            self._record("update", "refused", "bad_tasks", new_role)
            return {**base, "reason": "bad_tasks"}
        agent.update({"name": new_name, "role": new_role,
                      "mascot_variant": new_variant, "tasks": new_tasks,
                      "instruction": new_instruction})
        self._record("update", "updated", "ok", new_role)
        return {**base, "ok": True, "reason": "ok",
                "agent": self._public(agent)}

    def remove_agent(self, agent_id: Any) -> bool:
        agent = self._agents.pop(_clean(agent_id), None)
        if agent is not None:
            self._record("remove", "removed", "ok", agent["role"])
        return agent is not None

    def set_enabled(self, agent_id: Any, enabled: Any, *,
                    confirmed_by_owner: Any = False) -> dict[str, Any]:
        agent = self._agents.get(_clean(agent_id))
        if agent is None:
            return {"ok": False, "reason": "agent_not_found", "agent": None}
        if enabled is True and confirmed_by_owner is not True:
            self._record("set_enabled", "refused",
                         "owner_confirmation_required", agent["role"])
            return {"ok": False, "reason": "owner_confirmation_required",
                    "agent": self._public(agent)}
        agent["enabled"] = enabled is True
        self._record("set_enabled", "updated", "ok", agent["role"])
        return {"ok": True, "reason": "ok", "agent": self._public(agent)}

    def get_agent(self, agent_id: Any) -> dict[str, Any] | None:
        agent = self._agents.get(_clean(agent_id))
        return self._public(agent) if agent is not None else None

    def list_agents(self) -> list[dict[str, Any]]:
        return [self._public(a) for a in self._agents.values()]

    def status_dict(self) -> dict[str, Any]:
        agents = list(self._agents.values())
        return {
            "mascot_family": MASCOT_FAMILY,
            "agents": len(agents),
            "enabled": sum(1 for a in agents if a["enabled"]),
            "disabled": sum(1 for a in agents if not a["enabled"]),
            "gate_required": True,
            "executor_wired": self._executor is not None,
            "touch_target_dp": TOUCH_TARGET_DP,
            "scope_enforced": self._scope_registry is not None,
            "max_concurrent": self._max_concurrent,
            "iteration_budget_max": (
                int(self._iteration_budget.max_total)
                if self._iteration_budget is not None else 0),
            "iteration_budget_used": (
                int(self._iteration_budget.used)
                if self._iteration_budget is not None else 0),
            "iteration_budget_remaining": (
                int(self._iteration_budget.remaining)
                if self._iteration_budget is not None else 0),
        }

    # -- Slice 98: per-specialist scope + revoke (owner acts) ---------------

    def grant_scope(self, agent_id: Any, *, resources: Any = None,
                    capabilities: Any = None, memory_scopes: Any = None,
                    project_id: Any = "") -> dict[str, Any]:
        """Owner grants (or re-grants) one specialist's least-privilege scope."""
        if self._scope_registry is None:
            return {"ok": False, "reason": "scope_registry_absent"}
        agent = self._agents.get(_clean(agent_id))
        if agent is None:
            return {"ok": False, "reason": "agent_not_found"}
        ok, reason = self._scope_registry.grant(
            agent["agent_id"], resources=resources,
            capabilities=capabilities, memory_scopes=memory_scopes,
            project_id=project_id,
        )
        self._record("grant_scope", "updated" if ok else "refused", reason,
                     agent["role"])
        return {"ok": ok, "reason": reason}

    def revoke_scope(self, agent_id: Any) -> dict[str, Any]:
        """Instant revoke: the next request for this agent is denied."""
        if self._scope_registry is None:
            return {"ok": False, "reason": "scope_registry_absent"}
        agent = self._agents.get(_clean(agent_id))
        if agent is None:
            return {"ok": False, "reason": "agent_not_found"}
        ok = self._scope_registry.revoke(agent["agent_id"])
        self._record("revoke_scope", "revoked" if ok else "refused",
                     "ok" if ok else "bad_agent", agent["role"])
        return {"ok": bool(ok), "reason": "ok" if ok else "bad_agent"}

    def scope_status(self, agent_id: Any) -> dict[str, Any]:
        """Content-free scope view for the host (no instruction, no text)."""
        if self._scope_registry is None:
            return {"enforced": False, "reason": "scope_registry_absent"}
        agent = self._agents.get(_clean(agent_id))
        if agent is None:
            return {"enforced": True, "reason": "agent_not_found"}
        scope = self._scope_registry.scope_for(agent["agent_id"])
        return {
            "enforced": True,
            "reason": "ok",
            "revoked": self._scope_registry.is_revoked(agent["agent_id"]),
            "scope": scope.as_dict() if scope is not None else None,
        }

    # -- routing (label + assignment only; execution stays main Jumi) -------

    def _fallback(self, role_hint: str, task: str, reason: str) -> dict[str, Any]:
        return {
            "routed": False,
            "agent_id": "",
            "role": role_hint,
            "task": task,
            "reason": reason,
            "executor": "main_jumi",
            "specialist_executes": False,
            "gate_required": True,
        }

    def route(self, text: Any, task: Any = None) -> dict[str, Any]:
        wanted_task = _clean(task).lower() if task is not None else ""
        if task is not None and wanted_task not in TASK_ROLE:
            return self._fallback("", wanted_task, "bad_task")
        if not wanted_task:
            low = str(text or "").lower()
            for cand_task, words in _TASK_KEYWORDS.items():
                if any(w in low for w in words):
                    wanted_task = cand_task
                    break
        if wanted_task:
            role = TASK_ROLE[wanted_task]
            assigned = [a for a in self._agents.values()
                        if a["role"] == role and wanted_task in a["tasks"]]
            enabled = [a for a in assigned if a["enabled"]]
            if enabled:
                picked = enabled[0]
                return {
                    "routed": True,
                    "agent_id": picked["agent_id"],
                    "role": role,
                    "task": wanted_task,
                    "reason": "routed",
                    "executor": "main_jumi",
                    "specialist_executes": False,
                    "gate_required": True,
                }
            if assigned:
                return self._fallback(role, wanted_task, "specialist_disabled")
            return self._fallback(role, wanted_task, "specialist_unassigned")
        hint = _micro_route(str(text or ""))
        if hint not in ROLES:
            hint = "chat"
        assigned = [a for a in self._agents.values()
                    if a["role"] == hint and a["enabled"]]
        if assigned:
            picked = assigned[0]
            return {
                "routed": True,
                "agent_id": picked["agent_id"],
                "role": hint,
                "task": "",
                "reason": "routed",
                "executor": "main_jumi",
                "specialist_executes": False,
                "gate_required": True,
            }
        any_role = [a for a in self._agents.values() if a["role"] == hint]
        reason = "specialist_disabled" if any_role else "specialist_unassigned"
        return self._fallback(hint, "", reason)

    # -- gated execution request (main Jumi sole gate) ------------------------

    def _gateway(self) -> Any:
        try:
            return self._gateway_getter()
        except Exception:  # noqa: BLE001 - fault fails closed
            return None

    def request_execution(self, agent_id: Any, *, task: Any,
                          resource: Any, capability: Any = "read",
                          resource_id: Any = "", memory_scope: Any = "",
                          project_id: Any = "", confirmed: Any = False,
                          now: float | None = None) -> dict[str, Any]:
        agent = self._agents.get(_clean(agent_id))
        task_clean = _clean(task).lower()
        base = {
            "allowed": False,
            "executed": False,
            "reason": "",
            "agent_id": agent["agent_id"] if agent else "",
            "role": agent["role"] if agent else "",
            "task": task_clean,
            "executor": "main_jumi",
            "specialist_executes": False,
            "gate_required": True,
        }
        if agent is None:
            self._record("request_execution", "refused", "agent_not_found")
            return {**base, "reason": "agent_not_found"}
        if not agent["enabled"]:
            self._record("request_execution", "refused",
                         "specialist_disabled", agent["role"])
            return {**base, "reason": "specialist_disabled"}
        if task_clean not in agent["tasks"]:
            self._record("request_execution", "refused",
                         "task_not_assigned", agent["role"])
            return {**base, "reason": "task_not_assigned"}
        # Slice 98: least-privilege scope + instant revoke. A revoked
        # specialist or an out-of-scope request is refused BEFORE the
        # gateway and BEFORE any executor, so a scope can only ever
        # narrow reach. No scope registered = no opinion (pre-Slice-98
        # behaviour preserved).
        if self._scope_registry is not None:
            try:
                scope_ok, scope_reason = self._scope_registry.check(
                    agent["agent_id"],
                    resource=_clean(resource),
                    capability=_clean(capability),
                    memory_scope=_clean(memory_scope),
                    project_id=_clean(project_id),
                )
            except Exception:  # noqa: BLE001 - fault fails closed
                scope_ok, scope_reason = False, "scope_error"
            if not scope_ok:
                self._record("request_execution", "denied", scope_reason,
                             agent["role"])
                return {**base, "reason": scope_reason}
        # Slice 98: bounded concurrency. A second in-flight specialist
        # request is refused, never queued and never run in parallel.
        if self._in_flight >= self._max_concurrent:
            self._record("request_execution", "refused",
                         "concurrency_limit", agent["role"])
            return {**base, "reason": "concurrency_limit"}
        gateway = self._gateway()
        if gateway is None:
            self._record("request_execution", "refused", "no_gateway",
                         agent["role"])
            return {**base, "reason": "no_gateway"}
        try:
            decision = gateway.check(
                self._owner(), "local", resource, capability,
                resource_id=resource_id, memory_scope=memory_scope,
                project_id=project_id, confirmed=confirmed,
                now=self._now() if now is None else float(now),
            )
            allowed = bool(getattr(decision, "allowed", False))
            reason = _clean(getattr(decision, "reason_code", "")) or \
                ("allowed" if allowed else "gateway_denied")
        except Exception:  # noqa: BLE001 - fault fails closed
            allowed, reason = False, "gateway_error"
        if not allowed:
            self._record("request_execution", "denied", reason, agent["role"])
            return {**base, "reason": reason}
        descriptor = {
            "agent_id": agent["agent_id"],
            "name": agent["name"],
            "role": agent["role"],
            "task": task_clean,
            "instruction": agent.get("instruction", ""),
            "resource": _clean(resource),
            "capability": _clean(capability),
            "resource_id": _clean(resource_id),
            "memory_scope": _clean(memory_scope),
            "project_id": _clean(project_id),
            "executor": "main_jumi",
            "gate_required": True,
            "gateway_reason": reason,
        }
        if self._executor is None:
            self._record("request_execution", "allowed_no_executor",
                         "executor_unavailable", agent["role"])
            return {**base, "allowed": True,
                    "reason": "executor_unavailable",
                    "descriptor": descriptor}
        # Slice 99: bounded specialist iterations. Consume only now -
        # after preflight, scope and a gateway ALLOW - so refusals
        # never eat budget, and an exhausted budget never calls the
        # executor. An executor exception refunds below (the
        # iteration never ran); any executor return keeps the consume.
        budget = self._iteration_budget
        if budget is not None:
            try:
                consumed = bool(budget.consume())
            except Exception:  # noqa: BLE001 - fault fails closed
                consumed = False
            if not consumed:
                self._record("request_execution", "refused",
                             "iteration_budget_exhausted", agent["role"])
                return {**base, "reason": "iteration_budget_exhausted"}
        self._in_flight += 1
        try:
            result = self._executor(descriptor)
        except Exception:  # noqa: BLE001 - fault fails closed, no leak
            if budget is not None:
                try:
                    budget.refund()
                except Exception:  # noqa: BLE001 - refund fault stays silent
                    pass
            self._record("request_execution", "executor_not_executed",
                         "executor_error", agent["role"])
            return {**base, "allowed": True, "executed": False,
                    "reason": "executor_error",
                    "descriptor": descriptor, "result": None}
        finally:
            self._in_flight = max(0, self._in_flight - 1)
        verified_ok, verdict_reason = _executor_verified_success(result)
        if not verified_ok:
            # Slice 92: a BLOCKED / NEEDS_CONFIRMATION / failed /
            # unverified executor return is never label-only success.
            self._record("request_execution", "executor_not_executed",
                         verdict_reason, agent["role"])
            return {**base, "allowed": True, "executed": False,
                    "reason": verdict_reason,
                    "descriptor": descriptor, "result": result}
        self._record("request_execution", "executed", "ok", agent["role"])
        return {**base, "allowed": True, "executed": True, "reason": "ok",
                "descriptor": descriptor, "result": result}

    def delegate_chain(
        self, steps: Any, *, resource: Any, capability: Any = "read",
        resource_id: Any = "", confirmed: Any = False,
    ) -> dict[str, Any]:
        """Slice 100: bounded sequential multi-specialist delegation.

        `steps` is a short sequence of (agent_id, task) hops. Each
        hop runs the full request_execution path in order - enabled
        and assigned checks, scope check (which can only narrow),
        bounded concurrency, gateway ALLOW, iteration budget, then
        the one host executor - so delegation can never widen what
        any single specialist may reach: the resource/capability
        are the same for every hop and each hop is re-gated on its
        own. The chain stops at the first hop that did not execute
        (denied, unmapped, unconfirmed, unverified), and executed
        is True only when every hop executed verified. No agent
        name, instruction or result body is echoed - hop summaries
        carry ids/roles/tasks and fixed reason tokens only.
        Pattern source (original Jumi code, no copy): an audited
        upstream bounded-delegation walk (see
        docs/OPEN_SOURCE_REUSE_AUDIT.md, Slice 100) bounds hand-off
        chains and never widens authority across a hop.
        """
        cleaned: list[tuple[str, str]] = []
        valid = (
            isinstance(steps, (list, tuple))
            and 1 <= len(steps) <= MAX_DELEGATION_HOPS
        )
        if valid:
            for step in steps:
                if not isinstance(step, (list, tuple)) or len(step) != 2:
                    valid = False
                    break
                hop_agent = _clean(step[0])
                hop_task = _clean(step[1]).lower()
                if not hop_agent or not hop_task:
                    valid = False
                    break
                cleaned.append((hop_agent, hop_task))
        if not valid:
            self._record("delegate_chain", "refused", "bad_chain")
            return {"allowed": False, "executed": False,
                    "reason": "bad_chain", "agent_id": "", "role": "",
                    "task": "", "hops": []}
        hops: list[dict[str, Any]] = []
        allowed_all = True
        reason = "ok"
        for hop_agent, hop_task in cleaned:
            result = self.request_execution(
                hop_agent, task=hop_task, resource=resource,
                capability=capability, resource_id=resource_id,
                confirmed=confirmed,
            )
            hop = {
                "agent_id": str(result.get("agent_id") or hop_agent),
                "role": str(result.get("role") or ""),
                "task": hop_task,
                "allowed": bool(result.get("allowed")),
                "executed": bool(result.get("executed")),
                "reason": str(result.get("reason") or ""),
            }
            hops.append(hop)
            allowed_all = allowed_all and hop["allowed"]
            if not hop["executed"]:
                reason = hop["reason"] or "chain_hop_not_executed"
                break
        executed = (
            len(hops) == len(cleaned)
            and all(hop["executed"] for hop in hops)
        )
        if executed:
            reason = "ok"
        self._record(
            "delegate_chain",
            "executed" if executed else "refused", reason,
        )
        return {
            "allowed": allowed_all,
            "executed": executed,
            "reason": reason,
            "agent_id": hops[0]["agent_id"] if hops else "",
            "role": hops[-1]["role"] if hops else "",
            "task": hops[-1]["task"] if hops else "",
            "hops": hops,
        }

    def reset_iteration_budget(self) -> dict[str, Any]:
        """Owner act: replace the iteration budget with a fresh one.

        Only meaningful when a budget was supplied (the bridge's
        explicit wiring). Metadata-only audit; no agent is named.
        """
        budget = self._iteration_budget
        if budget is None:
            return {"ok": False,
                    "reason": "iteration_budget_not_configured"}
        try:
            self._iteration_budget = IterationBudget(int(budget.max_total))
        except Exception:  # noqa: BLE001 - fault fails closed
            return {"ok": False, "reason": "iteration_budget_reset_failed"}
        self._record("iteration_budget_reset", "ok", "ok")
        return {"ok": True, "reason": "ok"}

    # -- host persistence (snapshot dict; service writes no disk) -------------

    def export_state(self) -> dict[str, Any]:
        return {
            "version": 1,
            "seq": self._seq,
            "agents": [
                {
                    "agent_id": a["agent_id"],
                    "name": a["name"],
                    "role": a["role"],
                    "mascot_variant": a["mascot_variant"],
                    "tasks": list(a["tasks"]),
                    "instruction": a.get("instruction", ""),
                    "enabled": bool(a["enabled"]),
                }
                for a in self._agents.values()
            ],
        }

    def import_state(self, state: Any) -> bool:
        """Validate-then-swap; any invalid row leaves roster unchanged."""
        if not isinstance(state, dict) or state.get("version") != 1:
            return False
        rows = state.get("agents")
        seq = state.get("seq")
        if not isinstance(rows, list) or not isinstance(seq, int) or seq < 0 or isinstance(seq, bool):
            return False
        built: dict[str, dict[str, Any]] = {}
        max_seq = 0
        for row in rows:
            if not isinstance(row, dict):
                return False
            agent_id = _clean(row.get("agent_id"))
            name_clean = _valid_name(row.get("name"))
            role_clean = _clean(row.get("role")).lower()
            variant = _clean(row.get("mascot_variant")).lower()
            valid_tasks = _valid_tasks(role_clean, row.get("tasks"))
            instruction_clean = _clean_instruction(row.get("instruction", ""))
            if (not agent_id.startswith("agent-") or agent_id in built
                    or not name_clean or role_clean not in ROLES
                    or variant not in MASCOT_VARIANTS
                    or _bad_mascot_word(variant)
                    or valid_tasks is None
                    or instruction_clean is None
                    or not isinstance(row.get("enabled"), bool)):
                return False
            try:
                num = int(agent_id.split("-", 1)[1])
            except Exception:  # noqa: BLE001
                return False
            if num <= 0:
                return False
            max_seq = max(max_seq, num)
            built[agent_id] = {
                "agent_id": agent_id,
                "name": name_clean,
                "role": role_clean,
                "mascot_variant": variant,
                "tasks": valid_tasks,
                "instruction": instruction_clean,
                "enabled": bool(row["enabled"]),
            }
        if seq < max_seq:
            return False
        self._agents = built
        self._seq = seq
        self._record("import_state", "imported", "ok")
        return True
