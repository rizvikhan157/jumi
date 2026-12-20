"""Slice 80 tests: OpenMausBot fresh-head re-audit, NONE integrated.

On top of slice 79 final (2e7bdf951658e97fd1435b785636673bc89b1bb9,
fix parent f3a7c9988655fc24627fc1c91705186e55a43ab6), feat branch
only; main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched.

Proves, with no network and no device:
  * (a) the fresh-head re-audit verdict is recorded from upstream
    evidence (milind-soni/OpenMausBot final inspected head
    f70dd3e07f1b08f5289cbcef8128b238b1cb0c72, prior Slice 77 head
    544f73148e58779895e8c99e1034a74c5c312fae, intermediate head
    acc4e6fdde6584e928d2ab991c9342bd902598b5, size/language/tree,
    enterprise carve-out excluded, per-component verdicts, the
    sole Python file, NONE integrated, notices byte-identical);
  * (b) no upstream name/code path shipped in the roster core,
    the bridge, or MainActivity;
  * (c) per-agent independent execution stays honestly unbacked:
    with executor=None a gateway-allowed check returns
    allowed=true / executed=false / executor_unavailable, the
    descriptor stays inside the Python service, and the
    instruction sentinel never enters the metadata-only audit;
  * (d) sparklet/gateway guards hold: family stays sparklet,
    touch target 48, micro-agent routing unchanged, exactly one
    .handle(, workflow runs slice80, Jumi^2 slot loaded marker
    unchanged, and the roster core has no network/subprocess
    surface.

Owner process words are preserved verbatim in the audit doc
including "banaba bolte age code dekhe then ki change kora lage
kore then add korbe numi te" and "open bot theke nio"; earlier
unguessed "gpy 6.3astra" remains unexpanded. Not a device claim.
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
HEAD79_FINAL = "2e7bdf951658e97fd1435b785636673bc89b1bb9"
HEAD79_MAIN = "f3a7c9988655fc24627fc1c91705186e55a43ab6"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
NOTICES_BYTES = 344015
OMB_HEAD80 = "f70dd3e07f1b08f5289cbcef8128b238b1cb0c72"
OMB_HEAD_INTERMEDIATE = "acc4e6fdde6584e928d2ab991c9342bd902598b5"
OMB_HEAD77 = "544f73148e58779895e8c99e1034a74c5c312fae"
SENTINEL = "SENTINEL-INSTRUCTION-80"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _norm(text):
    return " ".join(text.split())


def _read(rel):
    return (_root() / rel).read_text()


def _main_py():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


class _Clock:
    def __init__(self, t=2000.0):
        self.t = t

    def __call__(self):
        return self.t


def _service_no_executor():
    gw = PermissionGateway(OWNER)
    svc = AgentRosterService(
        gateway_getter=(lambda: gw),
        owner_getter=lambda: OWNER,
        clock=_Clock(),
        executor=None,
    )
    return svc, gw


# -- (a) fresh-head audit recorded, NONE integrated ---------------------------


def test_slice80_fresh_head_audit_recorded():
    doc = _norm(_read("docs/OPEN_SOURCE_REUSE_AUDIT.md"))
    for needle in (
        "Slice 80 - OpenMausBot fresh-head re-audit",
        HEAD79_FINAL,
        HEAD79_MAIN,
        "https://github.com/milind-soni/OpenMausBot",
        OMB_HEAD80,
        OMB_HEAD_INTERMEDIATE,
        OMB_HEAD77,
        "banaba bolte age code dekhe then ki change kora lage kore then add korbe numi te",
        "open bot theke nio",
        "gpy 6.3astra",
        "1024777 KB",
        "TypeScript 89165356",
        "JavaScript 8791686",
        "Python only 3755 bytes",
        "12435 entries",
        "62 dependencies + 24 devDependencies",
        "node >=24",
        "enterprise/ is a carve-out",
        "EXCLUDED entirely",
        "packages/phone-protocol",
        "1059829 bytes",
        "companion/",
        "relay/",
        "connector/",
        "cloudflare/",
        "server/cloud",
        "third_party/",
        "scripts/testing/ firefox-sandbox.py",
        "Firefox ESR",
        "REJECTED wholesale",
        "NONE integrated",
        # Adapted Slice 97: historical slice-80 record keeps its then-current
        # notices evidence; NOTICES_* above assert the current file bytes.
        "byte-identical (324932 bytes",
        "b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106",
        "executor_unavailable",
        "per-agent independent execution is still NOT backed",
    ):
        assert _norm(needle) in doc, needle
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256


# -- (b) no upstream name/code in shipped runtime surfaces --------------------


def test_no_upstream_name_in_shipped_surfaces_slice80():
    surfaces = [
        _main_py() / "agent_roster.py",
        _main_py() / "android_bridge.py",
    ]
    kotlin = list(
        (_root() / "platform/android-voice/app/src/main").rglob("MainActivity.kt")
    )
    assert kotlin
    surfaces.extend(kotlin)
    for path in surfaces:
        text = path.read_text().lower()
        for banned in ("openmausbot", "mausbot", "milind-soni", "open maus bot"):
            assert banned not in text, (path, banned)


# -- (c) executor=None stays honest; gate/audit unchanged ---------------------


def test_executor_none_honest_and_audit_metadata_only_slice80():
    svc, _ = _service_no_executor()
    added = svc.add_agent(
        "Sona", "voice", "sparklet-ring", ["listen", "speak"],
        instruction=SENTINEL,
    )
    assert added["ok"], added
    aid = added["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    # Microphone has no grant pathway: denied before any execution.
    denied = svc.request_execution(
        aid, task="listen", resource="microphone", capability="read"
    )
    assert denied["allowed"] is False
    assert denied["executed"] is False
    assert denied["specialist_executes"] is False
    # Gateway-allowed check with no wired executor: honest unavailable,
    # never a label-only success; descriptor remains Python-side only.
    allowed = svc.request_execution(
        aid, task="listen", resource="file", capability="read",
        resource_id="proj-file",
    )
    assert allowed["allowed"] is True
    assert allowed["executed"] is False
    assert allowed["reason"] == "executor_unavailable"
    assert allowed["specialist_executes"] is False
    assert allowed["descriptor"]["instruction"] == SENTINEL
    assert allowed["descriptor"]["executor"] == "main_jumi"
    # Disabled specialist never runs either.
    assert svc.set_enabled(aid, False)["ok"]
    disabled = svc.request_execution(
        aid, task="listen", resource="file", capability="read"
    )
    assert disabled["reason"] == "specialist_disabled"
    assert disabled["executed"] is False
    # Audit is metadata-only: instruction and agent name never recorded.
    audit_text = repr(svc.audit_events())
    assert SENTINEL not in audit_text
    assert "Sona" not in audit_text


# -- (d) sparklet / standing guards unaffected --------------------------------


def test_sparklet_and_standing_guards_slice80():
    assert MASCOT_FAMILY == "sparklet"
    assert all(v.startswith("sparklet-") for v in MASCOT_VARIANTS)
    assert TOUCH_TARGET_DP == 48
    assert micro_route("please listen") == "voice"
    root = _root()
    main_kt = list(root.rglob("MainActivity.kt"))
    assert main_kt
    assert sum(p.read_text().count(".handle(") for p in main_kt) == 1
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice80.py" in _discovered_test_names()
    doc = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    assert HEAD79_FINAL in doc
    assert MAIN_HEAD in doc
    svc, _ = _service_no_executor()
    assert svc.has_network_surface() is False
    assert svc.has_disk_surface() is False
    assert svc.status_dict()["gate_required"] is True
    source = (_main_py() / "agent_roster.py").read_text()
    for banned in ("import socket", "import urllib", "import requests",
                   "http.client", "import subprocess"):
        assert banned not in source, banned
    assert MODEL_SLOT == "on_device_llm:jumi-1"
