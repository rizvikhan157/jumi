"""Slice 123 tests: Kotlin/UI parity for the multi-agent team bridge.

Base: feat/jumi-beast-architecture HEAD 6e9a02e (Slice 122 bridge
wiring). main untouched. No device/Pixel claim.

Slice 122 bound AgentTeamService into android_bridge with flat
agent_team_* functions but left Kotlin transport/UI parity as a
follow-up. This slice mirrors the Slice 110 specialist-scope
pattern for the team surface:

  * JumiCoreBridge.AgentRosterReply gains flat team scalars
    (plan_id/task_id/task_ids + queued/running/done/failed/paused/
    cancelled counts; verified sub-task results never cross).
  * AgentRosterTransport gains fail-closed defaults for
    agentTeamSubmit/Status/Pause/Resume/Cancel/Reassign/Archive/
    Restore/Merge; BOTH hosts (direct Chaquopy + reflective
    JumiRuntime) override them onto the Python agent_team_*
    functions with the same host-invoked-only rule.
  * MainActivity details panel: owner-typed plan/agent/task inputs,
    one 48dp button per team act, counts rendered only from the
    host reply. Strings live in strings.xml like every other act.

Proven here: source parity in all five files, the flat bridge
contract the Kotlin parser consumes (exact keys, gate_required,
merge counts verified only), a pause -> reassign -> run-on-the-new
-agent lifecycle through the bridge, and archive/restore counts.

All new code is original Jumi code; nothing copied from upstream,
no new dependency, notices unchanged.
"""

import os
import sys
import threading
import time
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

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

TEAM_FNS = (
    "agent_team_submit", "agent_team_status", "agent_team_pause",
    "agent_team_resume", "agent_team_cancel", "agent_team_reassign",
    "agent_team_archive", "agent_team_restore", "agent_team_merge",
)
TEAM_METHODS = (
    "agentTeamSubmit", "agentTeamStatus", "agentTeamPause",
    "agentTeamResume", "agentTeamCancel", "agentTeamReassign",
    "agentTeamArchive", "agentTeamRestore", "agentTeamMerge",
)
FLAT_KEYS = {
    "ok", "reason", "plan_id", "task_id", "task_ids", "queued",
    "running", "done", "failed", "paused", "cancelled", "count",
    "gate_required",
}


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _kt(name):
    return _root() / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{name}"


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


def _ok_executor(descriptor):
    return {"status": "succeeded", "verified": True, "ok": True,
            "executed": True, "reason": "ok", "result": "x"}


# -- 1. Kotlin/UI source parity (Slice 110 pattern, both hosts) -------------

def test_kotlin_team_parity_sources_slice123():
    core = _kt("JumiCoreBridge.kt").read_text()
    for field in ("val planId: String", "val taskId: String",
                  "val taskIds: String", "val queued: Int",
                  "val running: Int", "val done: Int", "val failed: Int",
                  "val paused: Int", "val cancelled: Int"):
        assert field in core, field
    for method in TEAM_METHODS:
        assert f"fun {method}(" in core, method

    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = _kt(host).read_text()
        for fn, method in zip(TEAM_FNS, TEAM_METHODS):
            assert f'"{fn}"' in src, (host, fn)
            assert f"override fun {method}(" in src, (host, method)
        for key in ('"plan_id"', '"task_id"', '"task_ids"', '"queued"',
                    '"running"', '"done"', '"failed"', '"paused"',
                    '"cancelled"'):
            assert key in src, (host, key)

    main = _kt("MainActivity.kt").read_text()
    for method in TEAM_METHODS:
        assert f".{method}(" in main, method
    for handler in ("submitAgentTeam", "showAgentTeamStatus",
                    "pauseAgentTeamTask", "resumeAgentTeamTask",
                    "cancelAgentTeamTask", "reassignAgentTeamTask",
                    "archiveAgentTeamPlan", "restoreAgentTeamPlan",
                    "mergeAgentTeamPlan", "renderAgentTeam"):
        assert handler in main, handler
    assert "R.string.agent_team_status_line" in main

    strings = (_root() / "platform/android-voice/app/src/main/res/values/"
               "strings.xml").read_text()
    for name in ("agent_team_plan_hint", "agent_team_agent_ids_hint",
                 "agent_team_tasks_hint", "agent_team_task_hint",
                 "agent_team_new_agent_hint", "agent_team_submit_button",
                 "agent_team_status_button", "agent_team_pause_button",
                 "agent_team_resume_button", "agent_team_cancel_button",
                 "agent_team_reassign_button", "agent_team_archive_button",
                 "agent_team_restore_button", "agent_team_merge_button",
                 "agent_team_status_line"):
        assert f'name="{name}"' in strings, name

    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice123.py" in _discovered_test_names()
    assert "AgentTeamContractTest.kt" in workflow


# -- 2. flat contract the Kotlin parser consumes ------------------------------

def test_bridge_team_flat_contract_slice123():
    reg = SpecialistScopeRegistry()
    svc = _roster(_ok_executor, reg, max_concurrent=2)
    a = _add(svc, "Ana")
    _use_team(AgentTeamService(svc, max_concurrent=2))
    try:
        out = bridge.agent_team_submit("p1", a, "listen")
        assert out["ok"] is True, out
        assert set(out.keys()) == FLAT_KEYS, sorted(out.keys())
        assert out["gate_required"] is True
        assert out["plan_id"] == "p1"
        assert len(out["task_ids"].split(",")) == 1
        assert "results" not in out
        assert _wait_until(
            lambda: bridge.agent_team_status("p1")["done"] == 1)
        merged = bridge.agent_team_merge("p1")
        assert set(merged.keys()) == FLAT_KEYS, sorted(merged.keys())
        assert merged["ok"] is True and merged["count"] == 1
        assert merged["done"] == 1
        missing = bridge.agent_team_status("nope")
        assert missing["ok"] is False
        assert missing["reason"] == "plan_not_found"
        assert missing["gate_required"] is True
        assert missing["done"] == 0 and missing["count"] == 0
        bad_merge = bridge.agent_team_merge("nope")
        assert bad_merge["ok"] is False and bad_merge["count"] == 0
    finally:
        _clear_team()


# -- 3. pause -> reassign -> the new agent runs it ----------------------------

def test_bridge_team_reassign_runs_on_new_agent_slice123():
    reg = SpecialistScopeRegistry()
    gate = threading.Event()
    ran_on = []

    def executor(descriptor):
        gate.wait(timeout=5.0)
        ran_on.append(descriptor["agent_id"])
        return {"status": "succeeded", "verified": True, "ok": True,
                "executed": True, "reason": "ok", "result": "x"}

    svc = _roster(executor, reg, max_concurrent=4)
    ana = _add(svc, "Ana")
    ben = _add(svc, "Ben")
    cid = _add(svc, "Cid")
    _use_team(AgentTeamService(svc, max_concurrent=1))
    try:
        out = bridge.agent_team_submit("p1", f"{ana},{cid}",
                                       "listen,listen")
        assert out["ok"] is True, out
        tids = out["task_ids"].split(",")
        assert _wait_until(
            lambda: bridge.agent_team_status("p1")["running"] == 1)
        paused = bridge.agent_team_pause(tids[1])
        assert paused["ok"] is True, paused
        moved = bridge.agent_team_reassign(tids[1], ben)
        assert moved["ok"] is True, moved
        assert moved["task_id"] == tids[1]
        gate.set()
        assert _wait_until(
            lambda: bridge.agent_team_status("p1")["done"] == 2)
        assert ben in ran_on, ran_on
        assert cid not in ran_on, ran_on
        assert bridge.agent_team_merge("p1")["count"] == 2
    finally:
        gate.set()
        _clear_team()


# -- 4. archive/restore + flat failures on missing ids ------------------------

def test_bridge_team_archive_restore_and_missing_slice123():
    reg = SpecialistScopeRegistry()
    svc = _roster(_ok_executor, reg, max_concurrent=2)
    a = _add(svc, "Ana")
    _use_team(AgentTeamService(svc, max_concurrent=2))
    try:
        out = bridge.agent_team_submit("p1", a, "listen")
        assert out["ok"] is True, out
        assert _wait_until(
            lambda: bridge.agent_team_status("p1")["done"] == 1)
        arch = bridge.agent_team_archive("p1")
        assert arch["ok"] is True and arch["done"] == 1, arch
        rest = bridge.agent_team_restore("p1")
        assert rest["ok"] is True and rest["done"] == 1, rest
        for fn, args in (
            (bridge.agent_team_pause, ("missing-task",)),
            (bridge.agent_team_resume, ("missing-task",)),
            (bridge.agent_team_cancel, ("missing-task",)),
            (bridge.agent_team_reassign, ("missing-task", a)),
            (bridge.agent_team_archive, ("missing-plan",)),
            (bridge.agent_team_restore, ("missing-plan",)),
        ):
            reply = fn(*args)
            assert reply["ok"] is False, (fn.__name__, reply)
            assert reply["gate_required"] is True
            assert set(reply.keys()) == FLAT_KEYS, (fn.__name__, reply)
    finally:
        _clear_team()
