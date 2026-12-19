"""Slice 111 tests: bounded multi-agent team orchestration for Jumi.

Base: feat/jumi-beast-architecture HEAD
5d37ad9dc7467603475e8fa16eb3816c31a51937 (Slice 110). main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. No device/Pixel
claim in this slice.

What this slice proves (all deterministic, no network, no device):

  * 3 specialists run CONCURRENTLY on independent sub-tasks under a
    bounded phone-fit concurrency limit; extra tasks wait in a FIFO
    queue;
  * one specialist is REVOKED mid-run and its in-flight result is
    discarded (executed=False, specialist_revoked);
  * one specialist PAUSES mid-run and RESUMES without re-executing the
    tool, finalizing the captured result;
  * main Jumi merges ONLY postcondition-verified results;
  * each agent keeps isolated session/workspace/memory/files;
  * provider switching keeps agent identity/workspace/threads;
  * crash-safe resume: a task that was running at snapshot time is
    restored as queued, never as executed;
  * per-agent budget and context compaction before overflow;
  * cancel / reassign / archive / restore without losing history;
  * audit is metadata-only; no network or disk surface.

All new code is original Jumi code; nothing is copied from any
upstream project, no new dependency is installed, and
THIRD_PARTY_NOTICES.md is unchanged.
"""

import os
import sys
import threading
import time

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime.agent_roster import AgentRosterService  # noqa: E402
from jumi_runtime.agent_team import (  # noqa: E402
    AgentContext,
    AgentTeamService,
    AgentWorkspace,
    DEFAULT_MAX_CONCURRENT,
)
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.specialist_scope import SpecialistScopeRegistry  # noqa: E402

OWNER = "owner-1"


class _Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def _wait_until(pred, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if pred():
            return True
        time.sleep(0.005)
    return pred()


def _roster(executor, scope_registry, max_concurrent=3):
    gw = PermissionGateway(OWNER)
    return AgentRosterService(
        gateway_getter=(lambda: gw),
        owner_getter=lambda: OWNER,
        clock=_Clock(),
        executor=executor,
        scope_registry=scope_registry,
        max_concurrent=max_concurrent,
    )


def _add(svc, name, role="voice", tasks=("listen",)):
    r = svc.add_agent(name, role, "sparklet-ring", list(tasks),
                      instruction="do the task")
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    assert svc.grant_scope(aid, resources=("file",),
                           capabilities=("read",))["ok"]
    return aid


# -- 3 specialists concurrently, one revoked, one paused/resumed ---------------


def test_three_specialists_concurrent_revoke_pause_merge_slice111():
    reg = SpecialistScopeRegistry()
    started = {}
    release = {}
    lock = threading.Lock()

    def executor(descriptor):
        aid = descriptor["agent_id"]
        with lock:
            started.setdefault(aid, threading.Event())
            release.setdefault(aid, threading.Event())
        started[aid].set()
        release[aid].wait(timeout=5.0)
        return {"status": "succeeded", "verified": True, "ok": True,
                "result": f"verified:{aid}"}

    svc = _roster(executor, reg, max_concurrent=3)
    a = _add(svc, "Ana")
    b = _add(svc, "Ben")
    c = _add(svc, "Cid")

    team = AgentTeamService(svc, max_concurrent=3)
    plan = team.create_plan("plan-1", [
        {"agent_id": a, "task": "listen", "resource": "file",
         "capability": "read"},
        {"agent_id": b, "task": "listen", "resource": "file",
         "capability": "read"},
        {"agent_id": c, "task": "listen", "resource": "file",
         "capability": "read"},
    ])
    assert plan["ok"], plan
    tids = plan["task_ids"]
    team.start_plan("plan-1")

    # All three must be in flight at the same time (bounded concurrency).
    assert _wait_until(lambda: all(aid in started for aid in (a, b, c))), \
        "three specialists did not start concurrently"
    assert team.plan_status("plan-1")["running"] == 3

    # Revoke B mid-run; pause C mid-run; let A finish.
    assert svc.revoke_scope(b)["ok"]
    assert team.pause_task(tids[2])["ok"]
    for aid in (a, b, c):
        release[aid].set()

    assert _wait_until(
        lambda: team.plan_status("plan-1")["counts"].get("done", 0) >= 1
        and team.plan_status("plan-1")["counts"].get("failed", 0) >= 1
        and team.plan_status("plan-1")["counts"].get("paused", 0) >= 1
    ), team.plan_status("plan-1")

    # B was revoked mid-run: its result is discarded, never executed.
    b_task = team._tasks[tids[1]]
    assert b_task.state == "failed"
    assert b_task.executed is False and b_task.verified is False
    assert b_task.reason == "specialist_revoked"

    # C was paused mid-run: result captured, not yet claimed.
    c_task = team._tasks[tids[2]]
    assert c_task.state == "paused"
    assert c_task.executed is False
    assert c_task.pending_result is not None

    # Resume C: finalizes the captured result without re-running the tool.
    assert team.resume_task(tids[2])["ok"]
    assert c_task.state == "done"
    assert c_task.executed is True and c_task.verified is True

    # Main Jumi merges ONLY verified results: A and C, never B.
    merged = team.merge_results("plan-1")
    assert merged["ok"] and merged["count"] == 2
    merged_ids = {r["agent_id"] for r in merged["results"]}
    assert merged_ids == {a, c}
    assert b not in merged_ids


# -- FIFO queue + bounded concurrency -----------------------------------------


def test_fifo_queue_and_bounded_concurrency_slice111():
    reg = SpecialistScopeRegistry()
    order = []
    lock = threading.Lock()
    gate = threading.Event()

    def executor(descriptor):
        with lock:
            order.append(descriptor["agent_id"])
        gate.wait(timeout=5.0)
        return {"status": "succeeded", "verified": True, "ok": True,
                "result": "ok"}

    svc = _roster(executor, reg, max_concurrent=4)
    agents = [_add(svc, f"Ag{i}") for i in range(4)]
    team = AgentTeamService(svc, max_concurrent=2)
    assert team._max_concurrent == 2

    plan = team.create_plan("plan-q", [
        {"agent_id": agents[i], "task": "listen", "resource": "file",
         "capability": "read"} for i in range(4)
    ])
    assert plan["ok"]
    team.start_plan("plan-q")

    # Only two run at once; the other two wait in the FIFO queue.
    assert _wait_until(lambda: len(order) == 2)
    assert team.plan_status("plan-q")["running"] == 2
    assert team.plan_status("plan-q")["queued"] == 2
    gate.set()
    assert _wait_until(
        lambda: team.plan_status("plan-q")["counts"].get("done", 0) == 4
    ), team.plan_status("plan-q")
    # FIFO: the first two dispatched are the first two in the plan.
    assert order[:2] == agents[:2]


# -- isolation: session / workspace / memory / files --------------------------


def test_agent_workspaces_are_isolated_slice111():
    reg = SpecialistScopeRegistry()
    svc = _roster(lambda d: {"status": "succeeded", "verified": True,
                             "ok": True}, reg)
    a = _add(svc, "Ana")
    b = _add(svc, "Ben")
    team = AgentTeamService(svc)
    wa = team.workspace_for(a)
    wb = team.workspace_for(b)
    assert wa is not wb
    assert wa.session_id != wb.session_id
    assert wa.workspace_id != wb.workspace_id
    assert wa.thread_id != wb.thread_id
    wa.files["note.txt"] = "A secret"
    wa.memory.append("A memory")
    assert "note.txt" not in wb.files
    assert wb.memory == []
    # Context is per-agent too.
    wa.context.add("A context")
    assert wb.context.snapshot() == []


def test_provider_switch_keeps_identity_workspace_threads_slice111():
    reg = SpecialistScopeRegistry()
    svc = _roster(lambda d: {"status": "succeeded", "verified": True,
                             "ok": True}, reg)
    a = _add(svc, "Ana")
    team = AgentTeamService(svc)
    ws = team.workspace_for(a)
    before = (ws.session_id, ws.workspace_id, ws.thread_id)
    out = team.set_provider(a, "remote-provider-x")
    assert out["ok"] and out["provider"] == "remote-provider-x"
    assert (out["session_id"], out["workspace_id"], out["thread_id"]) == before
    assert ws.provider == "remote-provider-x"


# -- crash-safe resume --------------------------------------------------------


def test_crash_safe_resume_never_marks_running_executed_slice111():
    reg = SpecialistScopeRegistry()
    started = threading.Event()
    release = threading.Event()

    def executor(descriptor):
        started.set()
        release.wait(timeout=5.0)
        return {"status": "succeeded", "verified": True, "ok": True,
                "result": "ok"}

    svc = _roster(executor, reg, max_concurrent=2)
    a = _add(svc, "Ana")
    team = AgentTeamService(svc, max_concurrent=2)
    plan = team.create_plan("plan-c", [
        {"agent_id": a, "task": "listen", "resource": "file",
         "capability": "read"},
    ])
    team.start_plan("plan-c")
    assert started.wait(timeout=5.0)
    # Snapshot while the task is running (simulating a crash).
    snap = team.export_state()
    assert snap["tasks"][0]["state"] == "running"
    release.set()

    # A fresh team restores the snapshot: the running task is queued,
    # never executed, and resumes honestly.
    team2 = AgentTeamService(svc, max_concurrent=2)
    assert team2.import_state(snap) is True
    restored = team2._tasks[snap["tasks"][0]["task_id"]]
    assert restored.state == "queued"
    assert restored.executed is False and restored.verified is False
    assert restored.reason == "resumed_after_restart"
    # Nothing is marked executed until a verified run completes.
    assert team2.merge_results("plan-c")["count"] == 0


def test_import_state_rejects_malformed_slice111():
    reg = SpecialistScopeRegistry()
    svc = _roster(lambda d: {"status": "succeeded", "verified": True,
                             "ok": True}, reg)
    team = AgentTeamService(svc)
    assert team.import_state({"version": 2}) is False
    assert team.import_state({"version": 1, "plans": "x", "tasks": [],
                              "seq": 0}) is False
    assert team.import_state(None) is False


# -- budget + compaction ------------------------------------------------------


def test_per_agent_budget_exhaustion_slice111():
    reg = SpecialistScopeRegistry()
    svc = _roster(lambda d: {"status": "succeeded", "verified": True,
                             "ok": True}, reg, max_concurrent=2)
    a = _add(svc, "Ana")
    team = AgentTeamService(svc, max_concurrent=1, per_agent_budget=1)
    plan = team.create_plan("plan-b", [
        {"agent_id": a, "task": "listen", "resource": "file",
         "capability": "read"},
        {"agent_id": a, "task": "listen", "resource": "file",
         "capability": "read"},
    ])
    team.start_plan("plan-b")
    assert _wait_until(
        lambda: team.plan_status("plan-b")["counts"].get("done", 0) == 1
        and team.plan_status("plan-b")["counts"].get("failed", 0) == 1
    ), team.plan_status("plan-b")
    failed = [t for t in team._tasks.values() if t.state == "failed"]
    assert failed[0].reason == "agent_budget_exhausted"
    assert failed[0].executed is False


def test_context_compacts_before_overflow_slice111():
    ctx = AgentContext(cap_chars=200)
    for i in range(50):
        ctx.add(f"item-{i:03d}-" + "x" * 20)
    assert ctx.compactions > 0
    snap = ctx.snapshot()
    # Newest item is always kept; total stays bounded.
    assert snap[-1].startswith("item-049")
    assert sum(len(x) for x in snap) <= 200 + 64
    assert snap[0].startswith("[compacted")


# -- cancel / reassign / archive / restore ------------------------------------


def test_cancel_reassign_archive_restore_slice111():
    reg = SpecialistScopeRegistry()
    svc = _roster(lambda d: {"status": "succeeded", "verified": True,
                             "ok": True}, reg, max_concurrent=2)
    a = _add(svc, "Ana")
    b = _add(svc, "Ben")
    team = AgentTeamService(svc, max_concurrent=1)
    plan = team.create_plan("plan-l", [
        {"agent_id": a, "task": "listen", "resource": "file",
         "capability": "read"},
        {"agent_id": a, "task": "listen", "resource": "file",
         "capability": "read"},
    ])
    tids = plan["task_ids"]
    # Cancel a queued task.
    assert team.cancel_task(tids[1])["ok"]
    assert team._tasks[tids[1]].state == "cancelled"
    # Reassign a cancelled task is refused (not reassignable).
    assert team.reassign_task(tids[1], b)["ok"] is False
    # Pause then reassign the first task.
    assert team.pause_task(tids[0])["ok"]
    r = team.reassign_task(tids[0], b)
    assert r["ok"] and r["agent_id"] == b and r["revision"] == 2
    # Archive pauses open work; restore re-queues it.
    assert team.archive_plan("plan-l")["ok"]
    assert team.plan_status("plan-l")["state"] == "archived"
    assert team.restore_plan("plan-l")["ok"]
    assert team.plan_status("plan-l")["state"] == "open"


# -- audit metadata-only + no surfaces ----------------------------------------


def test_audit_is_metadata_only_and_no_surfaces_slice111():
    reg = SpecialistScopeRegistry()
    svc = _roster(lambda d: {"status": "succeeded", "verified": True,
                             "ok": True}, reg)
    a = _add(svc, "Ana")
    team = AgentTeamService(svc)
    team.create_plan("plan-a", [
        {"agent_id": a, "task": "listen", "instruction": "SECRET-INSTRUCTION",
         "resource": "file", "capability": "read"},
    ])
    blob = str(team.audit_events())
    assert "SECRET-INSTRUCTION" not in blob
    assert team.has_network_surface() is False
    assert team.has_disk_surface() is False
    assert DEFAULT_MAX_CONCURRENT == 2


def test_plan_requires_explicit_tasks_slice111():
    reg = SpecialistScopeRegistry()
    svc = _roster(lambda d: {"status": "succeeded", "verified": True,
                             "ok": True}, reg)
    team = AgentTeamService(svc)
    assert team.create_plan("", [])["ok"] is False
    assert team.create_plan("p", [])["ok"] is False
    assert team.create_plan("p", [{"agent_id": "", "task": "listen"}])["ok"] is False
    assert team.plan_status("missing")["ok"] is False
