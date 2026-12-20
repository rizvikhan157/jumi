"""Slice 111: bounded multi-agent team orchestration for Jumi.

Main Jumi owns ONE typed plan and delegates explicit sub-tasks to the
owner-chosen specialists in ``AgentRosterService``. Multiple specialists
may work at the SAME TIME on different sub-tasks under a small,
phone-fit concurrency limit; extra sub-tasks wait in a FIFO queue.

What this module is, and what it deliberately is NOT:

  * It is a scheduler + isolation + lifecycle layer. It executes
    NOTHING itself: every sub-task still goes through
    ``AgentRosterService.request_execution`` -> per-specialist scope
    check -> default-deny ``PermissionGateway`` -> allowlisted confined
    tool -> independent postcondition verifier. A specialist can never
    bypass the one gate, and ``executed=True`` is set only when the
    roster reports a verified success.
  * It adds no tool handler, no shell, no socket, no filesystem and no
    network surface. ``has_network_surface`` / ``has_disk_surface`` are
    False. Persistence is the host's snapshot (export_state /
    import_state), exactly like the roster.
  * It is original Jumi-native stdlib code. The multi-agent shapes
    (bounded parallel limit, FIFO task queue, pause/resume/cancel/
    reassign/archive/restore, crash-safe resume, per-agent context
    compaction) were read as PATTERNS from the OpenBot architecture
    docs (docs/architecture/channels-and-messaging.md,
    docs/architecture/agents.md, docs/architecture/providers.md) and
    re-implemented here. OpenBot is PolyForm Noncommercial 1.0.0, so
    NO OpenBot code is copied; this is pattern-only. The per-agent
    iteration budget reuses the already-integrated Hermes MIT
    ``IterationBudget`` (iteration_budget.py, pinned 8638d835).

Invariants enforced here:

  * typed plan -> default-deny gate -> allowlisted tool -> postcondition
    verification -> metadata-only log;
  * scope narrows only (the roster's scope registry is consulted, never
    widened);
  * revoke is instant, including mid-run: the worker re-checks
    revocation before dispatch AND after the gated call returns, and
    discards a result whose specialist was revoked while it ran;
  * executed=True only after verified success;
  * crash-safe: a task that was ``running`` when the snapshot was taken
    is restored as ``queued`` (honest resume), never as executed.

No device/Pixel claim is made or implied.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable

from .iteration_budget import IterationBudget

# Task lifecycle states. Terminal states never re-enter the queue.
TASK_STATES = (
    "queued",
    "running",
    "paused",
    "done",
    "failed",
    "cancelled",
    "archived",
)
_TERMINAL = frozenset({"done", "failed", "cancelled"})

# Phone-fit default: two specialists at once. The owner may raise it,
# but the roster's own concurrency limit is the hard ceiling.
DEFAULT_MAX_CONCURRENT = 2
_MAX_CONCURRENT_CEILING = 4

# Per-agent context cap (characters) and per-agent iteration budget.
DEFAULT_CONTEXT_CAP = 4000
DEFAULT_PER_AGENT_BUDGET = 8

_AUDIT_CAP = 1000

# Recovery (multi-agent workspace): UI labels map ONLY onto the
# actual seated states above. This runtime has no distinct state
# for PLANNING / WAITING_PERMISSION / VERIFYING: planning is plan
# creation by main_jumi, the permission check happens inside
# roster.request_execution, and verification happens inside
# _finalize_from_result. The workspace projection must therefore
# never invent those labels. ``done`` is COMPLETED only when the
# task is executed AND verified; anything else stays honest.
TASK_UI_LABELS = {
    "queued": "QUEUED",
    "running": "RUNNING",
    "paused": "PAUSED",
    "failed": "FAILED",
    "cancelled": "CANCELLED",
    "archived": "ARCHIVED",
}

# Presentation accent token per ACTUAL roster role (never a role
# claim): browser/search-like cyan, file/code-like violet,
# chat/draft-like blue, memory/recall-like green. Unmapped roles
# stay neutral. Accents are metadata for the UI badge only.
ROLE_ACCENTS = {
    "browser": "cyan",
    "file": "violet",
    "chat": "blue",
    "memory": "green",
}


def task_ui_label(state: str, executed: bool, verified: bool) -> tuple[str, bool]:
    """Map a seated task state to (ui_label, completed).

    completed is True only for done + executed + verified, which
    is exactly the merge rule. A done-but-unverified row (only
    reachable via a hand-built snapshot) is DONE_UNVERIFIED and
    never completed.
    """
    if state == "done":
        if executed and verified:
            return "COMPLETED", True
        return "DONE_UNVERIFIED", False
    return TASK_UI_LABELS.get(state, str(state or "").upper()), False


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


class AgentContext:
    """Bounded per-agent context with compaction before overflow.

    Keeps the newest items and folds older ones into a single marker so
    a long-running specialist cannot grow its context without limit.
    Compaction is deterministic and never drops the newest item.
    """

    def __init__(self, cap_chars: int = DEFAULT_CONTEXT_CAP) -> None:
        self.cap = max(200, int(cap_chars))
        self._items: list[str] = []
        self.compactions = 0

    def _size(self) -> int:
        return sum(len(x) for x in self._items)

    def add(self, text: Any) -> None:
        self._items.append(str(text))
        self._compact_if_needed()

    def _compact_if_needed(self) -> None:
        while self._size() > self.cap and len(self._items) > 1:
            half = len(self._items) // 2
            kept = self._items[half:]
            dropped = len(self._items) - len(kept)
            self._items = [f"[compacted {dropped} earlier items]"] + kept
            self.compactions += 1
            if len(self._items) <= 1:
                break

    def snapshot(self) -> list[str]:
        return list(self._items)

    def restore(self, items: Any) -> None:
        if isinstance(items, list):
            self._items = [str(x) for x in items][-64:]
            self._compact_if_needed()


class AgentWorkspace:
    """Isolated session / workspace / memory / files for one specialist.

    Identity is derived from the agent id and is STABLE across a
    provider switch: changing the provider changes only ``provider``,
    never the session, workspace or thread id.
    """

    def __init__(
        self,
        agent_id: str,
        provider: str = "local",
        context_cap: int = DEFAULT_CONTEXT_CAP,
    ) -> None:
        self.agent_id = agent_id
        self.session_id = f"session:{agent_id}"
        self.workspace_id = f"workspace:{agent_id}"
        self.thread_id = f"thread:{agent_id}"
        self.provider = str(provider or "local")
        self.files: dict[str, Any] = {}
        self.memory: list[str] = []
        self.context = AgentContext(context_cap)

    def set_provider(self, provider: Any) -> None:
        """Switch provider while keeping identity/workspace/threads."""
        self.provider = str(provider or "local")

    def as_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "session_id": self.session_id,
            "workspace_id": self.workspace_id,
            "thread_id": self.thread_id,
            "provider": self.provider,
            "files": dict(self.files),
            "memory": list(self.memory),
            "context": self.context.snapshot(),
        }


@dataclass
class SubTask:
    tid: str
    plan_id: str
    agent_id: str
    tname: str
    instruction: str = ""
    resource: str = "file"
    capability: str = "read"
    resource_id: str = ""
    state: str = "queued"
    revision: int = 1
    executed: bool = False
    verified: bool = False
    reason: str = ""
    result: Any = None
    pending_result: Any = None
    attempts: int = 0
    seq: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.tid,
            "plan_id": self.plan_id,
            "agent_id": self.agent_id,
            "task": self.tname,
            "instruction": self.instruction,
            "resource": self.resource,
            "capability": self.capability,
            "resource_id": self.resource_id,
            "state": self.state,
            "revision": self.revision,
            "executed": self.executed,
            "verified": self.verified,
            "reason": self.reason,
            "result": self.result,
            "attempts": self.attempts,
            "seq": self.seq,
        }


class AgentTeamService:
    """Bounded, crash-safe multi-agent scheduler over the roster."""

    def __init__(
        self,
        roster: Any,
        *,
        max_concurrent: int = DEFAULT_MAX_CONCURRENT,
        clock: Callable[[], float] | None = None,
        context_cap: int = DEFAULT_CONTEXT_CAP,
        per_agent_budget: int = DEFAULT_PER_AGENT_BUDGET,
        audit_cap: int = _AUDIT_CAP,
    ) -> None:
        self._roster = roster
        self._max_concurrent = max(
            1, min(_MAX_CONCURRENT_CEILING, int(max_concurrent))
        )
        self._clock = clock or time.monotonic
        self._context_cap = max(200, int(context_cap))
        self._per_agent_budget_max = max(1, int(per_agent_budget))
        self._audit_cap = max(1, int(audit_cap))

        self._lock = threading.RLock()
        self._plans: dict[str, dict[str, Any]] = {}
        self._tasks: dict[str, SubTask] = {}
        self._queue: deque[str] = deque()
        self._running: set[str] = set()
        self._workspaces: dict[str, AgentWorkspace] = {}
        self._budgets: dict[str, IterationBudget] = {}
        self._seq = 0
        self._audit: list[dict[str, Any]] = []

    # -- plumbing -----------------------------------------------------------

    def _now(self) -> float:
        return float(self._clock())

    def _record(self, action: str, outcome: str, reason: str,
                agent_id: str = "") -> None:
        # Metadata only: ids, states and fixed reason tokens. Never an
        # instruction, task text, result body or user content.
        self._audit.append({
            "kind": "agent_team",
            "action": action,
            "outcome": outcome,
            "reason": reason,
            "agent_id": agent_id,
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

    def _is_revoked(self, agent_id: str) -> bool:
        registry = getattr(self._roster, "_scope_registry", None)
        if registry is None:
            # No scope registry means no revoke check is possible:
            # fail closed (treated as revoked), never fail open.
            return True
        try:
            return bool(registry.is_revoked(agent_id))
        except Exception:  # noqa: BLE001 - fault fails closed
            return True

    def _workspace_for(self, agent_id: str) -> AgentWorkspace:
        ws = self._workspaces.get(agent_id)
        if ws is None:
            ws = AgentWorkspace(agent_id, context_cap=self._context_cap)
            self._workspaces[agent_id] = ws
        return ws

    def _budget_for(self, agent_id: str) -> IterationBudget:
        budget = self._budgets.get(agent_id)
        if budget is None:
            budget = IterationBudget(self._per_agent_budget_max)
            self._budgets[agent_id] = budget
        return budget

    # -- public workspace / provider surface --------------------------------

    def workspace_for(self, agent_id: Any) -> AgentWorkspace | None:
        aid = _clean(agent_id)
        if not aid:
            return None
        with self._lock:
            return self._workspace_for(aid)

    def set_provider(self, agent_id: Any, provider: Any) -> dict[str, Any]:
        """Switch one specialist's provider; identity/workspace/threads stay."""
        aid = _clean(agent_id)
        if not aid:
            return {"ok": False, "reason": "bad_agent"}
        with self._lock:
            ws = self._workspace_for(aid)
            ws.set_provider(provider)
        self._record("set_provider", "updated", "ok", aid)
        return {
            "ok": True,
            "reason": "ok",
            "agent_id": aid,
            "provider": ws.provider,
            "session_id": ws.session_id,
            "workspace_id": ws.workspace_id,
            "thread_id": ws.thread_id,
        }

    # -- typed plan ---------------------------------------------------------

    def create_plan(self, plan_id: Any, tasks: Any) -> dict[str, Any]:
        """Main Jumi owns one typed plan of explicit sub-tasks."""
        pid = _clean(plan_id)
        if not pid or not isinstance(tasks, (list, tuple)) or not tasks:
            self._record("create_plan", "refused", "bad_plan")
            return {"ok": False, "reason": "bad_plan", "plan_id": pid,
                    "task_ids": []}
        with self._lock:
            if pid in self._plans:
                return {"ok": False, "reason": "plan_exists", "plan_id": pid,
                        "task_ids": []}
            built: list[SubTask] = []
            for raw in tasks:
                if not isinstance(raw, dict):
                    self._record("create_plan", "refused", "bad_task")
                    return {"ok": False, "reason": "bad_task", "plan_id": pid,
                            "task_ids": []}
                agent_id = _clean(raw.get("agent_id"))
                task = _clean(raw.get("task")).lower()
                if not agent_id or not task:
                    self._record("create_plan", "refused", "bad_task")
                    return {"ok": False, "reason": "bad_task", "plan_id": pid,
                            "task_ids": []}
                self._seq += 1
                built.append(SubTask(
                    tid=f"{pid}-t{self._seq}",
                    plan_id=pid,
                    agent_id=agent_id,
                    tname=task,
                    instruction=_clean(raw.get("instruction")),
                    resource=_clean(raw.get("resource")) or "file",
                    capability=_clean(raw.get("capability")) or "read",
                    resource_id=_clean(raw.get("resource_id")),
                    seq=self._seq,
                ))
            for st in built:
                self._tasks[st.tid] = st
                self._queue.append(st.tid)
            self._plans[pid] = {
                "plan_id": pid,
                "owner": "main_jumi",
                "state": "open",
                "task_ids": [st.tid for st in built],
                "created_at": self._now(),
            }
        self._record("create_plan", "created", "ok")
        return {"ok": True, "reason": "ok", "plan_id": pid,
                "task_ids": [st.tid for st in built]}

    def plan_status(self, plan_id: Any) -> dict[str, Any]:
        pid = _clean(plan_id)
        with self._lock:
            plan = self._plans.get(pid)
            if plan is None:
                return {"ok": False, "reason": "plan_not_found"}
            counts: dict[str, int] = {}
            for tid in plan["task_ids"]:
                st = self._tasks.get(tid)
                if st is not None:
                    counts[st.state] = counts.get(st.state, 0) + 1
            return {
                "ok": True,
                "reason": "ok",
                "plan_id": pid,
                "state": plan["state"],
                "counts": counts,
                "queued": counts.get("queued", 0),
                "running": counts.get("running", 0),
            }

    def workspace_projection(self, plan_id: Any) -> dict[str, Any]:
        """Metadata-only per-task projection for the workspace UI.

        Identity comes from the roster's public agent record (name,
        role, mascot variant); state comes from the seated task
        record. Instructions, executor results, pending results
        and resource ids never leave Python through this surface:
        the UI renders verified runtime events only, and a task is
        COMPLETED only when executed and verified (see
        task_ui_label). The timeline is the metadata-only audit
        log (action/outcome/reason/agent_id/at), capped at the
        newest 50 events.
        """
        pid = _clean(plan_id)
        with self._lock:
            plan = self._plans.get(pid)
            if plan is None:
                return {"ok": False, "reason": "plan_not_found",
                        "plan_id": pid, "tasks": [], "counts": {},
                        "total": 0, "verified_done": 0, "timeline": []}
            getter = getattr(self._roster, "get_agent", None)
            rows: list[dict[str, Any]] = []
            counts: dict[str, int] = {}
            verified_done = 0
            for tid in plan["task_ids"]:
                st = self._tasks.get(tid)
                if st is None:
                    continue
                counts[st.state] = counts.get(st.state, 0) + 1
                label, completed = task_ui_label(
                    st.state, st.executed, st.verified)
                if completed:
                    verified_done += 1
                pub: dict[str, Any] = {}
                if callable(getter):
                    try:
                        got = getter(st.agent_id)
                    except Exception:  # noqa: BLE001 - fault stays local
                        got = None
                    if isinstance(got, dict):
                        pub = got
                role = _clean(pub.get("role"))
                rows.append({
                    "task_id": st.tid,
                    "agent_id": st.agent_id,
                    "agent_name": _clean(pub.get("name")),
                    "role": role,
                    "accent": ROLE_ACCENTS.get(role, "neutral"),
                    "mascot_variant": _clean(pub.get("mascot_variant")),
                    "task": st.tname,
                    "resource": st.resource,
                    "capability": st.capability,
                    "revision": st.revision,
                    "attempts": st.attempts,
                    "state": st.state,
                    "ui_label": label,
                    "executed": bool(st.executed),
                    "verified": bool(st.verified),
                    "completed": bool(completed),
                    "active": st.state == "running",
                    "reason": st.reason,
                })
            timeline = [dict(e) for e in self._audit][-50:]
            return {"ok": True, "reason": "ok", "plan_id": pid,
                    "tasks": rows, "counts": counts, "total": len(rows),
                    "verified_done": verified_done, "timeline": timeline}

    # -- dispatch -----------------------------------------------------------

    def start_plan(self, plan_id: Any) -> dict[str, Any]:
        pid = _clean(plan_id)
        with self._lock:
            if pid not in self._plans:
                return {"ok": False, "reason": "plan_not_found"}
        self._dispatch()
        return {"ok": True, "reason": "ok", "plan_id": pid}

    def _dispatch(self) -> None:
        with self._lock:
            while self._queue and len(self._running) < self._max_concurrent:
                tid = self._queue.popleft()
                task = self._tasks.get(tid)
                if task is None or task.state != "queued":
                    continue
                task.state = "running"
                task.attempts += 1
                self._running.add(tid)
                t = threading.Thread(
                    target=self._run_task, args=(tid,), daemon=True
                )
                t.start()

    def _run_task(self, tid: str) -> None:
        try:
            self._execute(tid)
        finally:
            with self._lock:
                self._running.discard(tid)
            self._dispatch()

    def _finish(self, task: SubTask, state: str, *, executed: bool,
                verified: bool, reason: str, result: Any = None) -> None:
        task.state = state
        task.executed = bool(executed)
        task.verified = bool(verified)
        task.reason = reason
        task.result = result
        task.pending_result = None

    def _finalize_from_result(self, task: SubTask, result: Any) -> None:
        if not isinstance(result, dict):
            self._finish(task, "failed", executed=False, verified=False,
                         reason="executor_unverified")
            return
        executed = bool(result.get("executed")) and result.get("reason") == "ok"
        if executed:
            self._finish(task, "done", executed=True, verified=True,
                         reason="ok", result=result.get("result"))
        else:
            self._finish(task, "failed", executed=False, verified=False,
                         reason=str(result.get("reason") or "not_executed"))

    def _execute(self, tid: str) -> None:
        with self._lock:
            task = self._tasks.get(tid)
            if task is None or task.state != "running":
                return
            agent_id = task.agent_id
            if self._is_revoked(agent_id):
                self._finish(task, "failed", executed=False, verified=False,
                             reason="specialist_revoked")
                self._record("execute", "denied", "specialist_revoked", agent_id)
                return
            budget = self._budget_for(agent_id)
            if not budget.consume():
                self._finish(task, "failed", executed=False, verified=False,
                             reason="agent_budget_exhausted")
                self._record("execute", "refused", "agent_budget_exhausted",
                             agent_id)
                return
            ws = self._workspace_for(agent_id)
            # Compaction happens before the dispatch, so the context
            # never overflows the per-agent cap.
            ws.context.add(f"task:{task.tname}")
            handoff = {
                "plan_id": task.plan_id,
                "task_id": task.tid,
                "agent_id": agent_id,
                "task": task.tname,
                "instruction": task.instruction,
                "resource": task.resource,
                "capability": task.capability,
                "resource_id": task.resource_id,
                "revision": task.revision,
            }
        # The gated call runs outside the lock so specialists can work
        # at the same time. It still goes through the ONE roster gate.
        try:
            result = self._roster.request_execution(
                agent_id,
                task=task.tname,
                resource=task.resource,
                capability=task.capability,
                resource_id=task.resource_id,
                confirmed=False,
            )
        except Exception:  # noqa: BLE001 - fault fails closed
            budget.refund()
            with self._lock:
                self._finish(task, "failed", executed=False, verified=False,
                             reason="executor_error")
            self._record("execute", "failed", "executor_error", agent_id)
            return
        with self._lock:
            if task.state == "cancelled":
                self._record("execute", "cancelled", "cancelled", agent_id)
                return
            if self._is_revoked(agent_id):
                # Revoked while the gated call was in flight: the result
                # is discarded and never reported as executed.
                self._finish(task, "failed", executed=False, verified=False,
                             reason="specialist_revoked")
                self._record("execute", "denied", "specialist_revoked",
                             agent_id)
                return
            if task.state == "paused":
                # Paused mid-run: keep the result pending, do not claim
                # success. Resume finalizes it without re-running.
                task.pending_result = result
                task.executed = False
                task.verified = False
                task.reason = "paused"
                self._record("execute", "paused", "paused", agent_id)
                return
            self._finalize_from_result(task, result)
            self._record(
                "execute",
                "executed" if task.executed else "not_executed",
                task.reason,
                agent_id,
            )

    # -- lifecycle: pause / resume / cancel / reassign ----------------------

    def pause_task(self, task_id: Any) -> dict[str, Any]:
        tid = _clean(task_id)
        with self._lock:
            task = self._tasks.get(tid)
            if task is None:
                return {"ok": False, "reason": "task_not_found"}
            if task.state not in ("queued", "running"):
                return {"ok": False, "reason": "task_not_pausable"}
            task.state = "paused"
            task.reason = "paused"
        self._record("pause", "paused", "ok", task.agent_id)
        return {"ok": True, "reason": "ok", "task_id": tid}

    def resume_task(self, task_id: Any) -> dict[str, Any]:
        tid = _clean(task_id)
        with self._lock:
            task = self._tasks.get(tid)
            if task is None:
                return {"ok": False, "reason": "task_not_found"}
            if task.state != "paused":
                return {"ok": False, "reason": "task_not_paused"}
            if task.pending_result is not None:
                # A result captured before the pause is finalized here,
                # so the tool is not executed a second time.
                self._finalize_from_result(task, task.pending_result)
                self._record("resume", "finalized", task.reason, task.agent_id)
                return {"ok": True, "reason": "ok", "task_id": tid,
                        "state": task.state}
            task.state = "queued"
            task.reason = ""
            if tid not in self._queue:
                self._queue.append(tid)
        self._record("resume", "queued", "ok", task.agent_id)
        self._dispatch()
        return {"ok": True, "reason": "ok", "task_id": tid, "state": "queued"}

    def cancel_task(self, task_id: Any) -> dict[str, Any]:
        tid = _clean(task_id)
        with self._lock:
            task = self._tasks.get(tid)
            if task is None:
                return {"ok": False, "reason": "task_not_found"}
            if task.state in _TERMINAL:
                return {"ok": False, "reason": "task_already_terminal"}
            task.state = "cancelled"
            task.executed = False
            task.verified = False
            task.reason = "cancelled"
            task.pending_result = None
        self._record("cancel", "cancelled", "ok", task.agent_id)
        return {"ok": True, "reason": "ok", "task_id": tid}

    def reassign_task(self, task_id: Any, new_agent_id: Any) -> dict[str, Any]:
        tid = _clean(task_id)
        new_aid = _clean(new_agent_id)
        with self._lock:
            task = self._tasks.get(tid)
            if task is None:
                return {"ok": False, "reason": "task_not_found"}
            if not new_aid:
                return {"ok": False, "reason": "bad_agent"}
            if task.state not in ("paused", "queued", "failed"):
                return {"ok": False, "reason": "task_not_reassignable"}
            task.agent_id = new_aid
            task.revision += 1
            task.state = "queued"
            task.executed = False
            task.verified = False
            task.reason = ""
            task.pending_result = None
            if tid not in self._queue:
                self._queue.append(tid)
        self._record("reassign", "queued", "ok", new_aid)
        self._dispatch()
        return {"ok": True, "reason": "ok", "task_id": tid,
                "agent_id": new_aid, "revision": task.revision}

    # -- archive / restore --------------------------------------------------

    def archive_plan(self, plan_id: Any) -> dict[str, Any]:
        pid = _clean(plan_id)
        with self._lock:
            plan = self._plans.get(pid)
            if plan is None:
                return {"ok": False, "reason": "plan_not_found"}
            plan["state"] = "archived"
            for tid in plan["task_ids"]:
                task = self._tasks.get(tid)
                if task is not None and task.state in ("queued", "running",
                                                       "paused"):
                    task.state = "paused"
                    task.reason = "archived"
        self._record("archive", "archived", "ok")
        return {"ok": True, "reason": "ok", "plan_id": pid}

    def restore_plan(self, plan_id: Any) -> dict[str, Any]:
        pid = _clean(plan_id)
        with self._lock:
            plan = self._plans.get(pid)
            if plan is None:
                return {"ok": False, "reason": "plan_not_found"}
            plan["state"] = "open"
            for tid in plan["task_ids"]:
                task = self._tasks.get(tid)
                if (task is not None and task.state == "paused"
                        and task.reason == "archived"):
                    task.state = "queued"
                    task.reason = ""
                    if tid not in self._queue:
                        self._queue.append(tid)
        self._record("restore", "restored", "ok")
        self._dispatch()
        return {"ok": True, "reason": "ok", "plan_id": pid}

    # -- merge: only postcondition-verified results -------------------------

    def merge_results(self, plan_id: Any) -> dict[str, Any]:
        """Main Jumi merges ONLY verified, executed results."""
        pid = _clean(plan_id)
        with self._lock:
            plan = self._plans.get(pid)
            if plan is None:
                return {"ok": False, "reason": "plan_not_found", "results": []}
            merged: list[dict[str, Any]] = []
            for tid in plan["task_ids"]:
                task = self._tasks.get(tid)
                if (task is not None and task.state == "done"
                        and task.executed and task.verified):
                    merged.append({
                        "task_id": task.tid,
                        "agent_id": task.agent_id,
                        "task": task.tname,
                        "result": task.result,
                    })
        return {"ok": True, "reason": "ok", "plan_id": pid,
                "results": merged, "count": len(merged)}

    # -- crash-safe snapshot ------------------------------------------------

    def export_state(self) -> dict[str, Any]:
        with self._lock:
            return {
                "version": 1,
                "seq": self._seq,
                "plans": [
                    {
                        "plan_id": p["plan_id"],
                        "owner": p["owner"],
                        "state": p["state"],
                        "task_ids": list(p["task_ids"]),
                    }
                    for p in self._plans.values()
                ],
                "tasks": [t.as_dict() for t in self._tasks.values()],
                "workspaces": {
                    aid: ws.as_dict()
                    for aid, ws in self._workspaces.items()
                },
            }

    def import_state(self, state: Any) -> bool:
        """Validate-then-swap. A task that was running resumes as queued."""
        if not isinstance(state, dict) or state.get("version") != 1:
            return False
        plans_raw = state.get("plans")
        tasks_raw = state.get("tasks")
        seq = state.get("seq")
        if (not isinstance(plans_raw, list) or not isinstance(tasks_raw, list)
                or not isinstance(seq, int) or isinstance(seq, bool) or seq < 0):
            return False
        plans: dict[str, dict[str, Any]] = {}
        for p in plans_raw:
            if not isinstance(p, dict):
                return False
            pid = _clean(p.get("plan_id"))
            tids = p.get("task_ids")
            if (not pid or not isinstance(tids, list)
                    or p.get("state") not in ("open", "archived")):
                return False
            plans[pid] = {
                "plan_id": pid,
                "owner": "main_jumi",
                "state": p["state"],
                "task_ids": [str(x) for x in tids],
                "created_at": self._now(),
            }
        tasks: dict[str, SubTask] = {}
        for row in tasks_raw:
            if not isinstance(row, dict):
                return False
            tid = _clean(row.get("task_id"))
            pid = _clean(row.get("plan_id"))
            aid = _clean(row.get("agent_id"))
            tname = _clean(row.get("task")).lower()
            st = _clean(row.get("state"))
            if (not tid or not pid or not aid or not tname
                    or st not in TASK_STATES or tid in tasks):
                return False
            if pid not in plans:
                # Orphan task: its plan is not in the snapshot. Refuse
                # the whole import (fail closed, never accept silently).
                return False
            # Crash-safe: a task that was running when the snapshot was
            # taken is restored as queued, never as executed.
            executed = bool(row.get("executed"))
            verified = bool(row.get("verified"))
            reason = _clean(row.get("reason"))
            if st == "running":
                st = "queued"
                executed = False
                verified = False
                reason = "resumed_after_restart"
            if st != "done":
                executed = False
                verified = False
            # Numeric fields must be valid non-negative integers.
            # Malformed values (e.g. revision="abc") or negatives fail
            # the whole import closed instead of raising out of here.
            _rev_raw = row.get("revision") or 1
            _att_raw = row.get("attempts") or 0
            _seq_raw = row.get("seq") or 0
            if (isinstance(_rev_raw, bool) or isinstance(_att_raw, bool)
                    or isinstance(_seq_raw, bool)):
                return False
            if any(isinstance(_v, float) and not _v.is_integer()
                   for _v in (_rev_raw, _att_raw, _seq_raw)):
                return False
            try:
                _revision = int(_rev_raw)
                _attempts = int(_att_raw)
                _task_seq = int(_seq_raw)
            except (TypeError, ValueError, OverflowError):
                return False
            if _revision < 0 or _attempts < 0 or _task_seq < 0:
                return False
            tasks[tid] = SubTask(
                tid=tid,
                plan_id=pid,
                agent_id=aid,
                tname=tname,
                instruction=_clean(row.get("instruction")),
                resource=_clean(row.get("resource")) or "file",
                capability=_clean(row.get("capability")) or "read",
                resource_id=_clean(row.get("resource_id")),
                state=st,
                revision=_revision,
                executed=executed,
                verified=verified,
                reason=reason,
                result=row.get("result"),
                attempts=_attempts,
                seq=_task_seq,
            )
        workspaces: dict[str, AgentWorkspace] = {}
        ws_raw = state.get("workspaces")
        if isinstance(ws_raw, dict):
            for aid, w in ws_raw.items():
                if not isinstance(w, dict):
                    continue
                ws = AgentWorkspace(str(aid), provider=w.get("provider", "local"),
                                    context_cap=self._context_cap)
                if isinstance(w.get("files"), dict):
                    ws.files = dict(w["files"])
                if isinstance(w.get("memory"), list):
                    ws.memory = [str(x) for x in w["memory"]]
                ws.context.restore(w.get("context"))
                workspaces[str(aid)] = ws
        with self._lock:
            self._plans = plans
            self._tasks = tasks
            self._workspaces = workspaces
            self._budgets = {}
            self._running = set()
            self._queue = deque(
                t.tid for t in sorted(tasks.values(), key=lambda x: x.seq)
                if t.state == "queued"
            )
            self._seq = max(seq, max((t.seq for t in tasks.values()), default=0))
        self._record("import_state", "imported", "ok")
        return True

    def resume_pending(self) -> dict[str, Any]:
        """Re-enqueue every queued task and dispatch (honest resume)."""
        with self._lock:
            for t in sorted(self._tasks.values(), key=lambda x: x.seq):
                if t.state == "queued" and t.tid not in self._queue:
                    self._queue.append(t.tid)
            pending = len(self._queue)
        self._dispatch()
        return {"ok": True, "reason": "ok", "pending": pending}


__all__ = [
    "AgentContext",
    "AgentTeamService",
    "AgentWorkspace",
    "DEFAULT_CONTEXT_CAP",
    "DEFAULT_MAX_CONCURRENT",
    "DEFAULT_PER_AGENT_BUDGET",
    "ROLE_ACCENTS",
    "SubTask",
    "TASK_STATES",
    "TASK_UI_LABELS",
    "task_ui_label",
]
