"""Slice 121 tests: architecture-audit fixes in the team scheduler.

Base: feat/jumi-beast-architecture HEAD 1d52909. main untouched.
No device/Pixel claim.

Weaknesses found in the Stage C audit and fixed here (one test each):
  1. fail-open: _is_revoked returned False when the roster had no scope
     registry, so a specialist could run without a revoke check. Now
     fail-closed (treated as revoked).
  2. misleading status: plan_status reported the GLOBAL queue/running
     counts instead of the plan's own. Now per-plan.
  3. crash-unsafe import: a malformed numeric field (revision="abc")
     raised ValueError out of import_state instead of failing closed.
  4. orphan tasks: a task whose plan_id was not in the snapshot was
     accepted. Now refused.

All new code is original Jumi code; nothing copied from upstream, no new
dependency, THIRD_PARTY_NOTICES.md unchanged.
"""

import os
import sys
import threading
import time

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime.agent_team import AgentTeamService  # noqa: E402
from jumi_runtime.agent_roster import AgentRosterService  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.specialist_scope import SpecialistScopeRegistry  # noqa: E402

OWNER = "owner-1"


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
        executor=executor,
        scope_registry=scope_registry,
        max_concurrent=max_concurrent,
    )


def _add(svc, name):
    r = svc.add_agent(name, "voice", "sparklet-ring", ["listen"],
                      instruction="do the task")
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    assert svc.grant_scope(aid, resources=("file",),
                           capabilities=("read",))["ok"]
    return aid


# -- 1. fail-closed when no scope registry ---------------------------------

def test_no_scope_registry_fails_closed_slice121():
    calls = []

    def executor(descriptor):
        calls.append(descriptor["agent_id"])
        return {"executed": True, "reason": "ok", "result": "x"}

    svc = _roster(executor, None)
    # Setup note (recovery fix): _add() also calls grant_scope, which
    # honestly refuses without a registry (scope_registry_absent), so
    # this test builds an enabled agent WITHOUT a grant. The point
    # being tested is unchanged: in a team whose roster has no scope
    # registry, the task must fail closed as specialist_revoked and
    # the executor must never be called.
    r = svc.add_agent("Ana", "voice", "sparklet-ring", ["listen"],
                      instruction="do the task")
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    team = AgentTeamService(svc, max_concurrent=2)
    plan = team.create_plan("p1", [
        {"agent_id": aid, "task": "listen", "resource": "file",
         "capability": "read"},
    ])
    assert plan["ok"]
    team.start_plan("p1")
    tid = plan["task_ids"][0]
    assert _wait_until(lambda: team._tasks[tid].state == "failed")
    task = team._tasks[tid]
    assert task.executed is False and task.verified is False
    assert task.reason == "specialist_revoked"
    assert calls == []


# -- 2. per-plan queued/running counts -------------------------------------

def test_plan_status_counts_are_per_plan_slice121():
    reg = SpecialistScopeRegistry()
    gate = threading.Event()

    def executor(descriptor):
        gate.wait(timeout=5.0)
        return {"executed": True, "reason": "ok", "result": "x"}

    svc = _roster(executor, reg, max_concurrent=4)
    a = _add(svc, "Ana")
    b = _add(svc, "Ben")
    team = AgentTeamService(svc, max_concurrent=2)
    p1 = team.create_plan("p1", [
        {"agent_id": a, "task": "listen", "resource": "file",
         "capability": "read"},
    ])
    p2 = team.create_plan("p2", [
        {"agent_id": b, "task": "listen", "resource": "file",
         "capability": "read"},
    ])
    assert p1["ok"] and p2["ok"]
    team.start_plan("p1")
    team.start_plan("p2")
    assert _wait_until(lambda: team.plan_status("p1")["running"] == 1)
    # p1 has 1 running, 0 queued; p2 has 1 running, 0 queued.
    s1 = team.plan_status("p1")
    s2 = team.plan_status("p2")
    assert s1["running"] == 1 and s1["queued"] == 0
    assert s2["running"] == 1 and s2["queued"] == 0
    gate.set()


# -- 3. malformed numeric field fails closed, never raises -----------------

def test_import_state_malformed_revision_fails_closed_slice121():
    team = AgentTeamService(None)
    state = {
        "version": 1, "seq": 1,
        "plans": [{"plan_id": "p", "state": "open", "task_ids": ["p-t1"]}],
        "tasks": [{"task_id": "p-t1", "plan_id": "p", "agent_id": "a",
                   "task": "listen", "state": "queued", "revision": "abc"}],
        "workspaces": {},
    }
    assert team.import_state(state) is False


def test_import_state_negative_attempts_fails_closed_slice121():
    team = AgentTeamService(None)
    state = {
        "version": 1, "seq": 1,
        "plans": [{"plan_id": "p", "state": "open", "task_ids": ["p-t1"]}],
        "tasks": [{"task_id": "p-t1", "plan_id": "p", "agent_id": "a",
                   "task": "listen", "state": "queued", "attempts": -1}],
        "workspaces": {},
    }
    assert team.import_state(state) is False


# -- 4. orphan task refused ------------------------------------------------

def test_import_state_orphan_task_refused_slice121():
    team = AgentTeamService(None)
    state = {
        "version": 1, "seq": 1, "plans": [],
        "tasks": [{"task_id": "x", "plan_id": "ghost", "agent_id": "a",
                   "task": "listen", "state": "queued"}],
        "workspaces": {},
    }
    assert team.import_state(state) is False


def test_import_state_valid_still_works_slice121():
    team = AgentTeamService(None)
    state = {
        "version": 1, "seq": 1,
        "plans": [{"plan_id": "p", "state": "open", "task_ids": ["p-t1"]}],
        "tasks": [{"task_id": "p-t1", "plan_id": "p", "agent_id": "a",
                   "task": "listen", "state": "running", "revision": 2,
                   "attempts": 1, "seq": 1}],
        "workspaces": {},
    }
    assert team.import_state(state) is True
    task = team._tasks["p-t1"]
    assert task.state == "queued"
    assert task.executed is False and task.verified is False
    assert task.reason == "resumed_after_restart"
