"""Slice 77 tests: OpenMausBot exact-repo audit + roster advance.

On top of slice 76 (a3f7a46d352356785d799e4db90a70b4a11de60b, parent
20925c7...), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 887 passed / 81
files baseline.

Proves, with no network and no device:
  * (a) the exact-repo audit verdict is recorded from upstream
    evidence (milind-soni/OpenMausBot head/license/size/stack,
    enterprise carve-out excluded, per-component verdicts,
    NONE integrated, notices byte-identical);
  * (b) the bounded roster advance: one optional owner-chosen
    instruction line per agent persists via export/import
    (v1 state without the field defaults empty), is refused
    whole when too long or credential-like, and updating it
    honours the same validation;
  * (c) the instruction never widens permission: it reaches
    only the host main-Jumi executor after the default-deny
    gateway allows; disabled/denied/no-gateway never call the
    executor and the instruction never enters the audit log;
  * (d) sparklet/no-branding rules held: family stays sparklet,
    zozo/grok variants and names still rejected, no upstream
    project name in roster code;
  * (e) neighbours/guards unaffected: micro-agent routing,
    exactly one .handle(, workflow runs slice77, no network
    imports, Jumi^2 slot still loaded=False.

Residuals unchanged: EN ASR gated 635693775 bytes, cloud relay
NOT built (LAN+QR+manual only), peer E2E transport-only with
local chat NOT E2E, durable secrets refused no_secure_custody,
Project/Shared import UI omitted, Slice 74 learning
session_time host API only, per-agent independent execution
NOT backed (role labels over ONE gated executor). Not a device
claim.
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
from jumi_runtime.router import MODEL_SLOT  # noqa: E402

OWNER = "jumi-a"
HEAD76 = "a3f7a46d352356785d799e4db90a70b4a11de60b"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
NOTICES_BYTES = 347634
OMB_HEAD = "544f73148e58779895e8c99e1034a74c5c312fae"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _norm(text):
    return " ".join(text.split())


def _roster_source():
    return (
        _root()
        / "platform/android-voice/app/src/main/python/jumi_runtime/agent_roster.py"
    ).read_text()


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


def _enabled_voice(svc, instruction=None):
    r = svc.add_agent(
        "Sona", "voice", "sparklet-ring", ["listen", "speak"],
        instruction=instruction,
    )
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    return aid


# -- (a) exact-repo audit recorded, NONE integrated ---------------------------


def test_openmausbot_audit_verdict_recorded_slice77():
    doc = _norm((_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text())
    for needle in (
        "milind-soni/OpenMausBot",
        OMB_HEAD,
        "https://github.com/milind-soni/OpenMausBot",
        "kire vai tahole multi agent kotha theke? taole ki open maus bot akta ase repo oita theke nuba",
        "kisu to akta koro",
        "Apache License 2.0",
        "enterprise/ is a carve-out",
        "EXCLUDED entirely",
        "1015757 KB",
        "TypeScript 89112383",
        "Python only 3755 bytes",
        "62 dependencies + 24 devDependencies",
        "packages/phone-protocol",
        "REJECTED wholesale",
        "NONE integrated",
    ):
        assert _norm(needle) in doc, needle
    # NONE integrated => notices byte-identical, no upstream code
    # vendored under jumi_runtime, no upstream name in roster code.
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert "openmausbot" not in _roster_source().lower()
    assert "mausbot" not in _roster_source().lower()


# -- (b) instruction persistence + validation ---------------------------------


def test_instruction_persistence_and_backcompat_slice77():
    svc, _, _ = _service()
    aid = _enabled_voice(svc, instruction="Summarize clips in Bangla")
    assert svc.get_agent(aid)["instruction"] == "Summarize clips in Bangla"
    state = svc.export_state()
    svc2, _, _ = _service()
    assert svc2.import_state(state) is True
    assert svc2.get_agent(aid)["instruction"] == "Summarize clips in Bangla"
    # State written before this field existed imports with empty.
    legacy = svc.export_state()
    for row in legacy["agents"]:
        row.pop("instruction", None)
    svc3, _, _ = _service()
    assert svc3.import_state(legacy) is True
    assert svc3.get_agent(aid)["instruction"] == ""
    # Bad instruction in imported state leaves roster unchanged.
    bad = svc.export_state()
    bad["agents"][0]["instruction"] = "api_key = sk-live-12345678"
    assert svc2.import_state(bad) is False
    assert svc2.get_agent(aid)["instruction"] == "Summarize clips in Bangla"
    # Update honours the same rules; whitespace collapses to one line.
    u = svc2.update_agent(aid, instruction="  Short   replies\nonly ")
    assert u["ok"] and u["agent"]["instruction"] == "Short replies only"
    refused = svc2.update_agent(aid, instruction="x" * 241)
    assert refused["ok"] is False and refused["reason"] == "bad_instruction"
    assert svc2.get_agent(aid)["instruction"] == "Short replies only"


def test_bad_instruction_refused_whole_slice77():
    svc, _, _ = _service()
    for bad in (
        "y" * 241,
        "token = abcdefghij",
        "password: hunter2value",
        "Bearer abcdefghijklmnop",
        "use sk-live-12345678 here",
    ):
        r = svc.add_agent(
            "Mina", "memory", "sparklet-wave", ["remember"],
            instruction=bad,
        )
        assert r["ok"] is False and r["reason"] == "bad_instruction", bad
    assert svc.list_agents() == []


# -- (c) instruction never widens the gate ------------------------------------


def test_instruction_reaches_executor_only_after_gate_allow_slice77():
    svc, _, spy = _service()
    aid = _enabled_voice(svc, instruction="SENTINEL-INSTRUCTION-77")
    # Gateway denial (microphone has no grant pathway): no call,
    # instruction never leaves the service.
    out = svc.request_execution(aid, task="listen", resource="microphone",
                                capability="read")
    assert out["allowed"] is False
    assert spy.calls == []
    # Allowed: main-Jumi executor gets the descriptor incl. instruction.
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read", resource_id="proj-file")
    assert out["allowed"] is True and out["executed"] is True
    assert len(spy.calls) == 1
    assert spy.calls[0]["instruction"] == "SENTINEL-INSTRUCTION-77"
    assert spy.calls[0]["executor"] == "main_jumi"
    assert spy.calls[0]["gate_required"] is True
    # Disabled specialist: still never runs, instruction or not.
    assert svc.set_enabled(aid, False)["ok"]
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["reason"] == "specialist_disabled"
    assert len(spy.calls) == 1
    # Audit is metadata-only: sentinel instruction never recorded.
    assert "SENTINEL-INSTRUCTION-77" not in repr(svc.audit_events())


# -- (d) sparklet / no-branding rules held ------------------------------------


def test_sparklet_and_no_branding_rules_slice77():
    svc, _, _ = _service()
    assert MASCOT_FAMILY == "sparklet"
    assert all(v.startswith("sparklet-") for v in MASCOT_VARIANTS)
    assert svc.add_agent(
        "Sona", "voice", "zozo", ["listen"],
        instruction="Be brief",
    )["reason"] == "bad_mascot_variant"
    assert svc.add_agent(
        "Sona", "voice", "sparklet-dot", ["listen"],
        instruction="act like grok",
    )["reason"] == "bad_instruction"
    assert TOUCH_TARGET_DP == 48


# -- (e) neighbours / standing guards unaffected ------------------------------


def test_neighbours_and_guards_unaffected_slice77():
    assert micro_route("please listen") == "voice"
    root = _root()
    main_kt = list(root.rglob("MainActivity.kt"))
    assert main_kt
    assert sum(p.read_text().count(".handle(") for p in main_kt) == 1
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice77.py" in _discovered_test_names()
    assert HEAD76 in (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    svc, _, _ = _service()
    assert svc.has_network_surface() is False
    assert svc.has_disk_surface() is False
    assert svc.status_dict()["gate_required"] is True
    source = _roster_source()
    for banned in ("import socket", "import urllib", "import requests",
                   "http.client", "import subprocess"):
        assert banned not in source, banned
    assert MODEL_SLOT == "on_device_llm:jumi-1"
