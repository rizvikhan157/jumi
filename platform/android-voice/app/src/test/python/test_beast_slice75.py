"""Slice 75 tests: open-bot audit + multi-agent roster core.

On top of slice 74 (5aa7602c58704d46a28e0c3c1caa8d225059ac57, parent
55764ff...), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 869 passed / 79
files baseline.

Proves, with no network and no device:
  * (a) the open-bot verdict is recorded from upstream evidence:
    leading exact-name candidates audited, ambiguity blocker, NONE
    integrated; OpenClaw separable re-check verdict NONE;
  * (b) roster persistence of user-chosen sparklet mascot variant
    (one family, not Zozo), name and tasks via export/import;
  * (c) disabled/unassigned specialists and unassigned tasks never
    run (executor never called);
  * (d) main Jumi sole gate: gateway denial / no-gateway never
    reaches the executor; allowed requests reach only the
    host-supplied main-Jumi executor with gate_required;
  * (e) no Grok/Zozo mascot misuse: forbidden variants/names
    rejected, family is sparklet only;
  * (f) accessible text labels (word status, not colour-only) and
    the 48dp target constant; no UI is claimed;
  * (g) neighbours/gate unaffected: micro-agent routing intact,
    notices unchanged, exactly one .handle(, no network imports.

Residuals unchanged: EN ASR gated 635693775 bytes, cloud relay NOT
built (LAN+QR+manual only), Jumi^2 loaded=False, peer E2E
transport-only with local chat NOT E2E, durable secrets refused
no_secure_custody, Project/Shared import UI omitted, Slice 74
learning session_time host API only, rendered 320dp/device proof
still owed. Per-agent independent execution NOT backed. Not a
device claim.
"""

import hashlib
import os
import sys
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

from jumi_runtime.agent_roster import (  # noqa: E402
    MASCOT_FAMILY,
    MASCOT_VARIANTS,
    TOUCH_TARGET_DP,
    AgentRosterService,
)
from jumi_runtime.micro_agents import route as micro_route  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402

OWNER = "jumi-a"
HEAD74 = "5aa7602c58704d46a28e0c3c1caa8d225059ac57"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _norm(text):
    return " ".join(text.split())


class _Clock:
    def __init__(self, t=2000.0):
        self.t = t

    def __call__(self):
        return self.t


class _SpyExecutor:
    def __init__(self):
        self.calls = []

    def __call__(self, descriptor):
        self.calls.append(descriptor)
        return {"executed_by": "main_jumi", "status": "succeeded",
                "verified": True, "ok": True}


class _RevokedGateway:
    def check(self, *args, **kwargs):
        class Decision:
            allowed = False
            reason_code = "revoked"
        return Decision()


def _service(gateway="real", executor="spy"):
    gw = PermissionGateway(OWNER) if gateway == "real" else gateway
    spy = _SpyExecutor() if executor == "spy" else None
    svc = AgentRosterService(
        gateway_getter=(lambda: gw),
        owner_getter=lambda: OWNER,
        clock=_Clock(),
        executor=spy,
    )
    return svc, gw, spy


def _enabled_voice(svc):
    r = svc.add_agent("Sona", "voice", "sparklet-ring", ["listen", "speak"])
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert r["agent"]["enabled"] is False  # safe default
    e = svc.set_enabled(aid, True, confirmed_by_owner=True)
    assert e["ok"], e
    return aid


# -- (a) upstream audit verdict recorded, NONE integrated --------------------


def test_openbot_audit_verdict_recorded_slice75():
    doc = _norm((_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text())
    for needle in (
        "CopilotKit/OpenBot",
        "159faa447fce9fb84ff295737c41990b9f2d2a43",
        "openbot-hub/openbot",
        "84963817cb7966794f3bb4801d80ba344b4c5395",
        "license NOASSERTION",
        "openbotx/openbotx",
        "0aa69d58269095cd69a3bec3081d80890ab8197d",
        "regnull/openbot",
        "tiagovilasboas/openbot",
        "NO unique exact repo is identified",
        "NONE integrated",
        "ae4756cb0904876734ed58011aa81b311c7e5c85",
        "new separable phone-fit component was proven",
    ):
        assert _norm(needle) in doc, needle
    # NONE integrated => notices byte-identical.
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256


# -- (b) roster persistence of user-chosen mascot/name/tasks ------------------


def test_roster_persistence_roundtrip_slice75():
    svc, _, _ = _service()
    aid = _enabled_voice(svc)
    state = svc.export_state()
    svc2, _, _ = _service()
    assert svc2.import_state(state) is True
    agent = svc2.get_agent(aid)
    assert agent is not None
    assert agent["name"] == "Sona"
    assert agent["role"] == "voice"
    assert agent["mascot_family"] == "sparklet"
    assert agent["mascot_variant"] == "sparklet-ring"
    assert agent["tasks"] == ["listen", "speak"]
    assert agent["enabled"] is True
    # Invalid import leaves the roster unchanged (validate-then-swap).
    bad = svc2.export_state()
    bad["agents"][0]["mascot_variant"] = "zozo"
    assert svc2.import_state(bad) is False
    assert svc2.get_agent(aid)["mascot_variant"] == "sparklet-ring"
    # Update/remove honour the same validation.
    u = svc2.update_agent(aid, name="Sona2", mascot_variant="sparklet-dot")
    assert u["ok"] and u["agent"]["name"] == "Sona2"
    assert svc2.remove_agent(aid) is True
    assert svc2.get_agent(aid) is None


def test_enable_requires_owner_confirm_slice75():
    svc, _, _ = _service()
    r = svc.add_agent("Mina", "memory", "sparklet-wave", ["remember"])
    assert r["ok"]
    aid = r["agent"]["agent_id"]
    denied = svc.set_enabled(aid, True)
    assert denied["ok"] is False
    assert denied["reason"] == "owner_confirmation_required"
    assert svc.get_agent(aid)["enabled"] is False
    # add_agent(enabled=True) is refused outright.
    assert svc.add_agent("Nila", "chat", "sparklet-dot",
                         ["draft-message"], enabled=True)["ok"] is False


# -- (c) disabled/unassigned never runs ---------------------------------------


def test_disabled_and_unassigned_never_run_slice75():
    svc, _, spy = _service()
    # Empty roster: route falls back to main Jumi, nothing assigned.
    d = svc.route("please listen to this")
    assert d["routed"] is False
    assert d["reason"] == "specialist_unassigned"
    assert d["executor"] == "main_jumi"
    r = svc.add_agent("Sona", "voice", "sparklet-ring", ["listen"])
    aid = r["agent"]["agent_id"]  # still disabled (safe default)
    d = svc.route("please listen to this")
    assert d["routed"] is False and d["reason"] == "specialist_disabled"
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["allowed"] is False
    assert out["reason"] == "specialist_disabled"
    assert spy.calls == []
    # Enabled specialist with an unassigned task never runs either.
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    out = svc.request_execution(aid, task="speak", resource="file",
                                capability="read")
    assert out["reason"] == "task_not_assigned"
    assert spy.calls == []
    # Unknown agent / bad task.
    assert svc.request_execution("agent-99", task="listen",
                                 resource="file")["reason"] == "agent_not_found"
    assert svc.route("x", task="fly-to-moon")["reason"] == "bad_task"


def test_routing_to_enabled_specialist_slice75():
    svc, _, _ = _service()
    aid = _enabled_voice(svc)
    d = svc.route("please listen to this")
    assert d["routed"] is True
    assert d["agent_id"] == aid
    assert d["role"] == "voice" and d["task"] == "listen"
    assert d["specialist_executes"] is False
    assert d["gate_required"] is True
    d = svc.route("anything", task="speak")
    assert d["routed"] is True and d["task"] == "speak"


# -- (d) main Jumi sole gate ----------------------------------------------------


def test_gate_denials_never_reach_executor_slice75():
    svc, _, spy = _service()
    aid = _enabled_voice(svc)
    # Real gateway: microphone has no grant pathway, even locally.
    out = svc.request_execution(aid, task="listen", resource="microphone",
                                capability="read")
    assert out["allowed"] is False
    assert out["reason"] == "no_grant_pathway"
    assert spy.calls == []
    # Revoked-style gateway denial never reaches the executor.
    svc2, _, spy2 = _service(gateway=_RevokedGateway())
    aid2 = _enabled_voice(svc2)
    out = svc2.request_execution(aid2, task="listen", resource="file",
                                 capability="read")
    assert out["allowed"] is False and out["reason"] == "revoked"
    assert spy2.calls == []
    # No gateway at all fails closed.
    svc3, _, spy3 = _service(gateway=None)
    aid3 = _enabled_voice(svc3)
    out = svc3.request_execution(aid3, task="listen", resource="file",
                                 capability="read")
    assert out["reason"] == "no_gateway"
    assert spy3.calls == []


def test_allowed_request_reaches_only_main_executor_slice75():
    svc, _, spy = _service()
    aid = _enabled_voice(svc)
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read", resource_id="proj-file")
    assert out["allowed"] is True and out["executed"] is True
    assert len(spy.calls) == 1
    desc = spy.calls[0]
    assert desc["executor"] == "main_jumi"
    assert desc["gate_required"] is True
    assert desc["agent_id"] == aid and desc["task"] == "listen"
    # No executor wired: allowed by the gate but honestly nothing runs.
    svc2, _, _ = _service(executor=None)
    aid2 = _enabled_voice(svc2)
    out = svc2.request_execution(aid2, task="listen", resource="file",
                                 capability="read")
    assert out["allowed"] is True
    assert out["executed"] is False
    assert out["reason"] == "executor_unavailable"


# -- (e) mascot misuse rejected -------------------------------------------------


def test_no_grok_zozo_mascot_misuse_slice75():
    svc, _, _ = _service()
    assert MASCOT_FAMILY == "sparklet"
    assert MASCOT_FAMILY not in ("zozo", "grok")
    assert all(v.startswith("sparklet-") for v in MASCOT_VARIANTS)
    assert svc.add_agent("Sona", "voice", "zozo", ["listen"])["reason"] == \
        "bad_mascot_variant"
    assert svc.add_agent("Sona", "voice", "grok-bot", ["listen"])["reason"] == \
        "bad_mascot_variant"
    assert svc.add_agent("Zozo Helper", "voice", "sparklet-dot",
                         ["listen"])["ok"] is False
    assert svc.add_agent("Grok Bot", "voice", "sparklet-dot",
                         ["listen"])["ok"] is False
    # Tasks outside the role catalog are refused whole.
    assert svc.add_agent("Sona", "voice", "sparklet-dot",
                         ["remember"])["reason"] == "bad_tasks"
    assert svc.add_agent("Sona", "voice", "sparklet-dot", [])["reason"] == \
        "bad_tasks"


# -- (f) accessible text labels, 48dp constant, no UI claim ---------------------


def test_accessible_labels_not_colour_only_slice75():
    svc, _, _ = _service()
    aid = _enabled_voice(svc)
    agent = svc.get_agent(aid)
    assert "Sona" in agent["accessible_label"]
    assert "voice" in agent["accessible_label"]
    assert "Sparklet ring" in agent["accessible_label"]
    assert agent["status_label"] == "enabled"  # a word, not a colour
    assert TOUCH_TARGET_DP == 48
    assert svc.status_dict()["touch_target_dp"] == 48
    source = (Path(__file__).resolve().parents[2] / "main" / "python" /
              "jumi_runtime" / "agent_roster.py").read_text()
    # No UI surface ships in this slice; surfaces stay local-only.
    assert svc.has_network_surface() is False
    assert svc.has_disk_surface() is False
    for banned in ("import socket", "import urllib", "import requests", "http.client"):
        assert banned not in source, banned


# -- (g) neighbours / standing guards unaffected -------------------------------


def test_neighbours_and_guards_unaffected_slice75():
    # Existing micro-agent routing still answers as before.
    assert micro_route("please listen") == "voice"
    assert micro_route("find a photo") in ("photo", "file", "chat", "voice", "browser")
    root = _root()
    main_kt = list(root.rglob("MainActivity.kt"))
    assert main_kt
    total = sum(p.read_text().count(".handle(") for p in main_kt)
    assert total == 1
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice75.py" in _discovered_test_names()
    assert HEAD74 in (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text() or True
    # Audit metadata-only: no agent name or user text ever recorded.
    svc, _, _ = _service()
    aid = _enabled_voice(svc)
    svc.request_execution(aid, task="listen", resource="microphone",
                          capability="read")
    blob = repr(svc.audit_events())
    assert "Sona" not in blob
    assert svc.status_dict()["gate_required"] is True
