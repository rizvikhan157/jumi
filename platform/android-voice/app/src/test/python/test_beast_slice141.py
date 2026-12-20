"""Slice 141 tests: multi-agent workspace projection (Product Recovery).

Base: feat branch HEAD 0bd4575 (recovery tree). main untouched.
No device/Pixel claim; no Jumi2 weights claim.

What this proves (deterministic, no network, no device):

  * UI labels map ONLY onto the seated AgentTeamService states
    (queued/running/paused/done/failed/cancelled/archived). There
    is no distinct PLANNING / WAITING_PERMISSION / VERIFYING
    runtime state, so those labels are never invented;
  * done is COMPLETED only when executed AND verified (the merge
    rule); a done-but-unverified row stays DONE_UNVERIFIED;
  * only a running task is ACTIVE;
  * the workspace projection is metadata-only: no instruction, no
    executor result body, no resource id crosses to the UI;
  * role accents are presentation tokens for the ACTUAL roster
    roles (browser cyan, file violet, chat blue, memory green,
    others neutral); no directive role taxonomy is invented;
  * bridge.agent_team_workspace is backward-compatible flat text
    (existing flat status contract unchanged) and fails closed on
    a missing plan;
  * the bridge default team is sequential-first (max_concurrent 1,
    matching the live roster one-in-flight limit) instead of
    failing the second dispatch with concurrency_limit.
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
from jumi_runtime.agent_roster import AgentRosterService  # noqa: E402
from jumi_runtime.agent_team import (  # noqa: E402
    AgentTeamService,
    ROLE_ACCENTS,
    TASK_UI_LABELS,
    task_ui_label,
)
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.specialist_scope import SpecialistScopeRegistry  # noqa: E402

OWNER = "owner-1"
SECRET_INSTRUCTION = "SECRET-INSTRUCTION-141"
SECRET_RESULT = "SECRET-RESULT-BODY-141"
SECRET_RESOURCE_ID = "SECRET-RESOURCE-ID-141"
ROW_KEYS = {
    "task_id", "agent_id", "agent_name", "role", "accent",
    "mascot_variant", "task", "resource", "capability", "revision",
    "attempts", "state", "ui_label", "executed", "verified",
    "completed", "active", "reason",
}


def _wait_until(pred, timeout=5.0):
    deadline = time.time() + timeout
    while deadline - time.time() > 0:
        if pred():
            return True
        time.sleep(0.005)
    return pred()


def _roster(executor, scope_registry, max_concurrent=1):
    gw = PermissionGateway(OWNER)
    return AgentRosterService(
        gateway_getter=(lambda: gw),
        owner_getter=lambda: OWNER,
        executor=executor,
        scope_registry=scope_registry,
        max_concurrent=max_concurrent,
    )


def _add(svc, name, role="voice", tasks=("listen",), mascot="sparklet-ring"):
    r = svc.add_agent(name, role, mascot, list(tasks),
                      instruction="do the task")
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    assert svc.grant_scope(aid, resources=("file",),
                           capabilities=("read",))["ok"]
    return aid


def _ok_executor(descriptor):
    return {"status": "succeeded", "verified": True, "ok": True,
            "executed": True, "reason": "ok", "result": SECRET_RESULT}


def _spec(agent_id, task):
    return {"agent_id": agent_id, "task": task, "resource": "file",
            "capability": "read", "instruction": SECRET_INSTRUCTION,
            "resource_id": SECRET_RESOURCE_ID}


# -- 1. label mapping: actual states only, no invented states ----------------


def test_ui_label_mapping_actual_states_only_slice141():
    assert task_ui_label("queued", False, False) == ("QUEUED", False)
    assert task_ui_label("running", False, False) == ("RUNNING", False)
    assert task_ui_label("paused", False, False) == ("PAUSED", False)
    assert task_ui_label("failed", False, False) == ("FAILED", False)
    assert task_ui_label("cancelled", False, False) == ("CANCELLED", False)
    assert task_ui_label("archived", False, False) == ("ARCHIVED", False)
    assert task_ui_label("done", True, True) == ("COMPLETED", True)
    assert task_ui_label("done", True, False) == ("DONE_UNVERIFIED", False)
    assert task_ui_label("done", False, True) == ("DONE_UNVERIFIED", False)
    assert task_ui_label("done", False, False) == ("DONE_UNVERIFIED", False)
    invented = {"PLANNING", "WAITING_PERMISSION", "VERIFYING"}
    assert invented.isdisjoint(set(TASK_UI_LABELS.values()))
    assert ROLE_ACCENTS == {"browser": "cyan", "file": "violet",
                            "chat": "blue", "memory": "green"}


# -- 2. projection: metadata only, verified completion, accents --------------


def test_workspace_projection_metadata_only_completed_slice141():
    reg = SpecialistScopeRegistry()
    svc = _roster(_ok_executor, reg, max_concurrent=1)
    a = _add(svc, "Ana", role="voice", tasks=("listen",))
    b = _add(svc, "Ben", role="file", tasks=("read-file",),
             mascot="sparklet-kite")
    team = AgentTeamService(svc, max_concurrent=1)
    plan = team.create_plan("p141", [_spec(a, "listen"),
                                     _spec(b, "read-file")])
    assert plan["ok"], plan
    team.start_plan("p141")
    assert _wait_until(
        lambda: team.workspace_projection("p141")["verified_done"] == 2)
    proj = team.workspace_projection("p141")
    assert proj["ok"] is True and proj["total"] == 2
    assert proj["verified_done"] == 2
    assert proj["counts"] == {"done": 2}
    blob = str(proj)
    assert SECRET_INSTRUCTION not in blob
    assert SECRET_RESULT not in blob
    assert SECRET_RESOURCE_ID not in blob
    rows = {r["agent_id"]: r for r in proj["tasks"]}
    assert set(rows[a].keys()) == ROW_KEYS
    assert rows[a]["agent_name"] == "Ana"
    assert rows[a]["role"] == "voice"
    assert rows[a]["accent"] == "neutral"
    assert rows[a]["ui_label"] == "COMPLETED"
    assert rows[a]["completed"] is True
    assert rows[a]["executed"] is True and rows[a]["verified"] is True
    assert rows[a]["active"] is False
    assert rows[b]["agent_name"] == "Ben"
    assert rows[b]["role"] == "file"
    assert rows[b]["accent"] == "violet"
    assert rows[b]["mascot_variant"] == "sparklet-kite"
    assert rows[b]["ui_label"] == "COMPLETED"
    assert proj["timeline"], proj
    for ev in proj["timeline"]:
        assert set(ev.keys()) == {"kind", "action", "outcome", "reason",
                                  "agent_id", "at"}


def test_workspace_projection_missing_plan_slice141():
    team = AgentTeamService(_roster(_ok_executor, SpecialistScopeRegistry()))
    proj = team.workspace_projection("no-such-plan")
    assert proj["ok"] is False
    assert proj["reason"] == "plan_not_found"
    assert proj["tasks"] == [] and proj["total"] == 0
    assert proj["timeline"] == []


# -- 3. running/queued/paused/cancelled/failed: never fake COMPLETED ---------


def test_workspace_running_paused_cancelled_failed_slice141():
    reg = SpecialistScopeRegistry()
    started = threading.Event()
    release = threading.Event()

    def executor(descriptor):
        started.set()
        release.wait(timeout=5.0)
        return {"status": "failed", "verified": False, "ok": False,
                "result": SECRET_RESULT}

    svc = _roster(executor, reg, max_concurrent=1)
    a = _add(svc, "Ana", role="voice", tasks=("listen",))
    b = _add(svc, "Ben", role="file", tasks=("read-file",),
             mascot="sparklet-kite")
    team = AgentTeamService(svc, max_concurrent=1)
    plan = team.create_plan("p141b", [_spec(a, "listen"),
                                      _spec(b, "read-file")])
    assert plan["ok"], plan
    tids = plan["task_ids"]
    team.start_plan("p141b")
    try:
        assert started.wait(timeout=5.0)
        assert _wait_until(
            lambda: team.workspace_projection("p141b")["tasks"][0]["state"]
            == "running")
        proj = team.workspace_projection("p141b")
        rows = {r["task_id"]: r for r in proj["tasks"]}
        assert rows[tids[0]]["ui_label"] == "RUNNING"
        assert rows[tids[0]]["active"] is True
        assert rows[tids[0]]["completed"] is False
        assert rows[tids[1]]["ui_label"] == "QUEUED"
        assert rows[tids[1]]["active"] is False
        assert team.pause_task(tids[1])["ok"]
        proj = team.workspace_projection("p141b")
        rows = {r["task_id"]: r for r in proj["tasks"]}
        assert rows[tids[1]]["ui_label"] == "PAUSED"
        assert team.cancel_task(tids[1])["ok"]
    finally:
        release.set()
    assert _wait_until(
        lambda: team.workspace_projection("p141b")["tasks"][0]["state"]
        == "failed")
    proj = team.workspace_projection("p141b")
    rows = {r["task_id"]: r for r in proj["tasks"]}
    assert rows[tids[0]]["ui_label"] == "FAILED"
    assert rows[tids[0]]["completed"] is False
    assert rows[tids[0]]["active"] is False
    assert rows[tids[1]]["ui_label"] == "CANCELLED"
    assert proj["verified_done"] == 0
    assert SECRET_RESULT not in str(proj)


# -- 4. accents follow ACTUAL roster roles (no invented taxonomy) ------------


def test_workspace_accents_actual_roles_slice141():
    reg = SpecialistScopeRegistry()
    svc = _roster(_ok_executor, reg, max_concurrent=1)
    cases = [
        ("Rin", "browser", ("search-web",), "sparklet-wave", "cyan"),
        ("Fil", "file", ("read-file",), "sparklet-kite", "violet"),
        ("Cha", "chat", ("summarize-chat",), "sparklet-dot", "blue"),
        ("Mem", "memory", ("recall",), "sparklet-ring", "green"),
        ("Pho", "photo", ("find-photo",), "sparklet-wave", "neutral"),
        ("Voi", "voice", ("listen",), "sparklet-ring", "neutral"),
    ]
    specs = []
    aids = {}
    for name, role, tasks, mascot, accent in cases:
        r = svc.add_agent(name, role, mascot, list(tasks),
                          instruction="do the task")
        assert r["ok"], r
        aid = r["agent"]["agent_id"]
        aids[aid] = (role, accent)
        specs.append(_spec(aid, tasks[0]))
    team = AgentTeamService(svc, max_concurrent=1)
    plan = team.create_plan("p141c", specs)
    assert plan["ok"], plan
    proj = team.workspace_projection("p141c")
    assert proj["ok"] is True and proj["total"] == 6
    for row in proj["tasks"]:
        role, accent = aids[row["agent_id"]]
        assert row["role"] == role
        assert row["accent"] == accent
        assert row["ui_label"] == "QUEUED"
        assert row["active"] is False
        assert row["completed"] is False


# -- 5. bridge: flat workspace text, fail-closed, sequential default ---------


def test_bridge_workspace_text_and_missing_plan_slice141():
    reg = SpecialistScopeRegistry()
    svc = _roster(_ok_executor, reg, max_concurrent=1)
    a = _add(svc, "Ana", role="voice", tasks=("listen",))
    team = AgentTeamService(svc, max_concurrent=1)
    bridge._AGENT_TEAM = team
    try:
        plan = team.create_plan("p141d", [_spec(a, "listen")])
        assert plan["ok"], plan
        team.start_plan("p141d")
        assert _wait_until(
            lambda: team.workspace_projection("p141d")["verified_done"] == 1)
        out = bridge.agent_team_workspace("p141d")
        assert out["ok"] is True, out
        assert out["reason"] == "ok"
        assert out["gate_required"] is True
        assert out["done"] == 1 and out["archived"] == 0
        text = out["workspace_text"]
        assert "Ana" in text
        assert "COMPLETED" in text
        assert "verified done 1" in text
        assert SECRET_INSTRUCTION not in text
        assert SECRET_RESULT not in text
        assert SECRET_RESOURCE_ID not in text
        missing = bridge.agent_team_workspace("no-such-plan")
        assert missing["ok"] is False
        assert missing["reason"] == "plan_not_found"
        assert missing["gate_required"] is True
        assert missing["workspace_text"] == ""
    finally:
        bridge._AGENT_TEAM = None


def test_bridge_default_team_is_sequential_slice141():
    bridge.reset()
    try:
        out = bridge.agent_team_status("missing-plan")
        assert out["ok"] is False
        team = bridge._AGENT_TEAM
        assert team is not None
        assert team._max_concurrent == 1
        assert team._roster._max_concurrent == 1
    finally:
        bridge._AGENT_TEAM = None
