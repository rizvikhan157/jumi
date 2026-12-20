"""Slice 122 tests: multi-agent team wired into android_bridge.

Base: feat/jumi-beast-architecture HEAD 88c10c3 (Slice 121 audit
fixes). main untouched. No device/Pixel claim.

The AgentTeamService runtime core (Slice 111) was unwired outside
its own tests. This slice binds it into the bridge explicitly:

  * one lazy team bound to the LIVE roster (real SpecialistExecutor
    + shared scope registry), dropped whenever the roster is rebuilt
    in _drop_shared_books();
  * flat-scalar, never-raising, content-free bridge functions:
    agent_team_submit / status / pause / resume / cancel /
    reassign / archive / restore / merge (merge returns the count
    only; verified results stay inside Python);
  * every sub-task still runs the ONE roster gate with
    confirmed=False, instant revoke included. Nothing runs when the
    roster has no executor (NO-RUN), and executed results merge
    only after postcondition verification.

Kotlin transport/UI parity is a follow-up slice; this file proves
the Python bridge wiring deterministically.

All new code is original Jumi code; nothing copied from upstream,
no new dependency, THIRD_PARTY_NOTICES.md unchanged.
"""

import os
import sys
import threading
import time

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge as bridge  # noqa: E402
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


def _roster(executor, scope_registry, max_concurrent=4):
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


def _use_team(team):
    bridge._AGENT_TEAM = team


def _clear_team():
    bridge._AGENT_TEAM = None


# -- 1. default bridge team binds the live roster + shared registry ---------

def test_bridge_default_team_binds_live_roster_slice122():
    bridge.reset()
    assert bridge._AGENT_TEAM is None
    out = bridge.agent_team_status("missing-plan")
    assert out["ok"] is False and out["reason"] == "plan_not_found"
    assert out["gate_required"] is True
    team = bridge._AGENT_TEAM
    assert team is not None
    assert team._roster is bridge._AGENT_ROSTER
    assert team._roster._scope_registry is bridge._SCOPE_REGISTRY
    # Recovery: sequential-first bridge default (matches the live
    # roster's one-in-flight limit; explicit-injection tests below
    # still exercise higher limits inside the service itself).
    assert team._max_concurrent == 1
    _clear_team()


# -- 2. submit runs 2 concurrently, queues the 3rd, merge counts verified --

def test_bridge_submit_runs_two_queues_third_slice122():
    reg = SpecialistScopeRegistry()
    gate = threading.Event()

    def executor(descriptor):
        gate.wait(timeout=5.0)
        return {"status": "succeeded", "verified": True, "ok": True,
                "executed": True, "reason": "ok", "result": "x"}

    svc = _roster(executor, reg, max_concurrent=4)
    a = _add(svc, "Ana")
    b = _add(svc, "Ben")
    c = _add(svc, "Cid")
    _use_team(AgentTeamService(svc, max_concurrent=2))
    try:
        out = bridge.agent_team_submit("p1", f"{a},{b},{c}",
                                       "listen,listen,listen")
        assert out["ok"] is True, out
        assert len(out["task_ids"].split(",")) == 3
        assert _wait_until(
            lambda: bridge.agent_team_status("p1")["running"] == 2
            and bridge.agent_team_status("p1")["queued"] == 1)
        gate.set()
        assert _wait_until(
            lambda: bridge.agent_team_status("p1")["done"] == 3)
        merged = bridge.agent_team_merge("p1")
        assert merged["ok"] is True and merged["count"] == 3
        assert "results" not in merged
    finally:
        gate.set()
        _clear_team()


# -- 3. pause/resume/cancel through the bridge -------------------------------

def test_bridge_pause_resume_cancel_slice122():
    reg = SpecialistScopeRegistry()
    gate = threading.Event()

    def executor(descriptor):
        gate.wait(timeout=5.0)
        return {"status": "succeeded", "verified": True, "ok": True,
                "executed": True, "reason": "ok", "result": "x"}

    svc = _roster(executor, reg, max_concurrent=4)
    a = _add(svc, "Ana")
    b = _add(svc, "Ben")
    _use_team(AgentTeamService(svc, max_concurrent=1))
    try:
        out = bridge.agent_team_submit("p1", f"{a},{b}", "listen,listen")
        assert out["ok"] is True, out
        tids = out["task_ids"].split(",")
        assert _wait_until(
            lambda: bridge.agent_team_status("p1")["running"] == 1)
        paused = bridge.agent_team_pause(tids[1])
        assert paused["ok"] is True, paused
        cancelled = bridge.agent_team_cancel(tids[1])
        # A paused task may refuse cancel in the core; either way it
        # must never run after we release the gate without a resume.
        gate.set()
        assert _wait_until(
            lambda: bridge.agent_team_status("p1")["done"] == 1)
        status = bridge.agent_team_status("p1")
        assert status["paused"] + status["cancelled"] == 1, status
        if cancelled["ok"]:
            assert bridge.agent_team_merge("p1")["count"] == 1
        else:
            resumed = bridge.agent_team_resume(tids[1])
            assert resumed["ok"] is True, resumed
            assert _wait_until(
                lambda: bridge.agent_team_status("p1")["done"] == 2)
    finally:
        gate.set()
        _clear_team()


# -- 4. mid-run revoke through the bridge discards the result ----------------

def test_bridge_midrun_revoke_discards_slice122():
    reg = SpecialistScopeRegistry()
    gate = threading.Event()
    started = threading.Event()

    def executor(descriptor):
        started.set()
        gate.wait(timeout=5.0)
        return {"status": "succeeded", "verified": True, "ok": True,
                "executed": True, "reason": "ok", "result": "x"}

    svc = _roster(executor, reg, max_concurrent=2)
    a = _add(svc, "Ana")
    _use_team(AgentTeamService(svc, max_concurrent=2))
    try:
        out = bridge.agent_team_submit("p1", a, "listen")
        assert out["ok"] is True, out
        assert _wait_until(lambda: started.is_set())
        assert svc.revoke_scope(a)["ok"] is True
        gate.set()
        assert _wait_until(
            lambda: bridge.agent_team_status("p1")["failed"] == 1)
        assert bridge.agent_team_merge("p1")["count"] == 0
    finally:
        gate.set()
        _clear_team()


# -- 5. no executor on the roster means NO-RUN through the bridge ------------

def test_bridge_no_executor_no_run_slice122():
    reg = SpecialistScopeRegistry()
    svc = _roster(None, reg, max_concurrent=2)
    a = _add(svc, "Ana")
    _use_team(AgentTeamService(svc, max_concurrent=2))
    try:
        out = bridge.agent_team_submit("p1", a, "listen")
        assert out["ok"] is True, out
        assert _wait_until(
            lambda: bridge.agent_team_status("p1")["failed"] == 1)
        assert bridge.agent_team_merge("p1")["count"] == 0
    finally:
        _clear_team()


# -- 6. bad submits fail flat, never raise ------------------------------------

def test_bridge_bad_submit_fails_flat_slice122():
    reg = SpecialistScopeRegistry()
    svc = _roster(lambda d: {"status": "succeeded", "verified": True,
                            "ok": True, "executed": True, "reason": "ok",
                            "result": "x"}, reg, max_concurrent=2)
    a = _add(svc, "Ana")
    _use_team(AgentTeamService(svc, max_concurrent=2))
    try:
        bad = bridge.agent_team_submit("p1", a, "listen,listen")
        assert bad["ok"] is False and bad["reason"] == "bad_tasks"
        empty = bridge.agent_team_submit("p2", "", "")
        assert empty["ok"] is False
        good = bridge.agent_team_submit("p3", a, "listen")
        assert good["ok"] is True
        dupe = bridge.agent_team_submit("p3", a, "listen")
        assert dupe["ok"] is False and dupe["reason"] == "plan_exists"
        arch = bridge.agent_team_archive("p3")
        assert arch["ok"] is True, arch
        rest = bridge.agent_team_restore("p3")
        assert rest["ok"] is True, rest
    finally:
        _clear_team()
