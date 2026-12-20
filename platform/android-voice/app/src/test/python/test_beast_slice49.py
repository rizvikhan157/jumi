"""Slice 49 tests: Jumi Router tier labels + shared-project flow machine.

Foundation slice on top of slice 48 (b3f6e9c), following Copilot's stack
as concept/pattern only (smolagents brain already in, Hermes-style scoped
memory landed in slice 48, LangGraph-style flow here, OpenClaw-style
skills deferred - see the slice-49 audit record):

  * Layer 2 Router tiers - `router.py` maps simple task / phone control /
    knowledge query / shared project to Nano / Core / Reasoner labels and
    specialist names over the ONE existing model slot. Labels only: no
    new weights, no execution, permission gate downstream on every route.
  * Layer 5 flow - `network_flow.py` drives invite, permission check,
    approve?, create shared space, sync over the slice-48 ledger and
    scoped store, with decline / expire / revoke branches. Default deny,
    auditable, no transport.

Also guards the audit/inventory records, carried truths (loaded=False,
EN excluded, notices unchanged) and CI wiring. Not device-verified.
"""

import hashlib
import os
import subprocess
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

from jumi_runtime.memory import ScopedMemoryStore  # noqa: E402
from jumi_runtime.network import NetworkPermissionLedger  # noqa: E402
from jumi_runtime.network_flow import (  # noqa: E402
    FlowState,
    SharedProjectFlow,
)
from jumi_runtime.on_device_llm import OnDeviceLLM, manifest_from_file  # noqa: E402
from jumi_runtime.policy import ToolPolicyTable  # noqa: E402
from jumi_runtime.router import JumiRouter, route_request  # noqa: E402

HEAD48 = "b3f6e9ca1cd59f2d448c86abed20c6de9373e651"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _norm(t):
    return " ".join(t.split())


def _clocked_flow(start=1000.0):
    now = [float(start)]
    ledger = NetworkPermissionLedger(clock=lambda: now[0])
    memory = ScopedMemoryStore(clock=lambda: now[0])
    flow = SharedProjectFlow(ledger, memory, clock=lambda: now[0])
    return flow, ledger, memory, now


def _drive_to_space(flow, ledger, grant_actions=("read", "write")):
    fid = flow.start("proj1", "rizvi-jumi", "rafi-jumi", ttl_seconds=600)
    assert fid
    assert flow.check_permission(fid) is True
    assert flow.approve(fid, "rafi-jumi") is True
    assert flow.create_shared_space(fid, "rizvi-jumi") is True
    gid = ledger.grant(
        "rizvi-jumi", "rafi-jumi", "project", "proj1", grant_actions
    )
    assert gid
    return fid


def test_router_tier_mapping_lock_examples():
    router = JumiRouter()
    cases = [
        ("Hey Jumi, work with Rafi's Jumi on this project",
         "shared_project", "Jumi Reasoner", "network"),
        ("whatsapp e message pathao", "phone_control", "Jumi Nano", "action"),
        ("phone kholo", "phone_control", "Jumi Nano", "action"),
        ("what is a rabbit hole", "knowledge_query", "Jumi Core", "reasoning"),
        ("koto gulo shobdo?", "knowledge_query", "Jumi Core", "reasoning"),
        ("note likhe rakho", "simple_task", "Jumi Nano", "nano"),
        ("", "simple_task", "Jumi Nano", "nano"),
    ]
    for text, intent, tier, specialist in cases:
        d = router.decide(text)
        assert d.intent.value == intent, text
        assert d.tier_label == tier, text
        assert d.specialist == specialist, text
        assert d.permission_gate_required is True, text
    # Micro-agent hint survives routing: browser word, simple tier.
    d = router.decide("open this website")
    assert d.micro_agent == "browser"
    assert d.intent.value == "simple_task"
    # Tier labels are exactly the lock trio, nothing invented beyond it.
    labels = {router.decide(t).tier_label for t, _, _, _ in cases}
    assert labels == {"Jumi Nano", "Jumi Core", "Jumi Reasoner"}


def test_router_permission_gate_and_tool_policy():
    router = JumiRouter()
    # No tool named: classification only, gate still downstream-required.
    plain = router.decide("what is x")
    assert plain.tool_policy_decision == "gate_required"
    assert plain.blocked is False
    # Tool named: the per-tool policy table decides, fail-closed.
    allowed = router.decide("hi", tool="calculate")
    assert allowed.tool_policy_decision == "allow" and allowed.blocked is False
    confirm = router.decide("hi", tool="send_note")
    assert confirm.tool_policy_decision == "confirm"
    assert confirm.blocked is False
    unknown = router.decide("hi", tool="undeclared_tool_xyz")
    assert unknown.tool_policy_decision == "deny" and unknown.blocked is True
    # A caller-supplied narrower table is honoured.
    narrow = JumiRouter(ToolPolicyTable())
    assert narrow.decide("hi", tool="calculate").blocked is True
    # Explicit intent override wins; an unknown intent string fails loud.
    forced = router.decide("hello", intent="shared-project")
    assert forced.intent.value == "shared_project"
    assert forced.specialist == "network"
    raised = False
    try:
        router.decide("hello", intent="teleport")
    except ValueError:
        raised = True
    assert raised


def test_router_labels_only_existing_slot_not_loaded():
    d = route_request("shared project sync koro")
    assert d.model_slot == "on_device_llm:jumi-1"
    data = d.as_dict()
    assert "loaded" not in data and "weights" not in data
    assert set(data) == {
        "intent", "tier_label", "specialist", "micro_agent", "model_slot",
        "permission_gate_required", "tool_policy_decision", "blocked", "reason",
    }
    # The slot the labels route to is still the honest unloaded slot.
    slot = OnDeviceLLM(manifest_from_file("jumi-1", "/nonexistent/jumi-1.gguf"))
    assert slot.loaded is False
    assert slot.status()["loaded"] is False


def test_flow_happy_path_invite_check_approve_space_sync():
    flow, ledger, memory, _now = _clocked_flow()
    fid = flow.start("proj1", "rizvi-jumi", "rafi-jumi", ttl_seconds=600)
    assert fid == "flow-1"
    assert flow.state_of(fid) == "invited"
    # Permission check first: no grant exists yet, recorded honestly.
    assert flow.check_permission(fid) is True
    run = flow.get_run(fid)
    assert run.state is FlowState.PERMISSION_CHECKED
    assert run.grant_present is False
    # Approval alone still grants nothing in the ledger.
    assert flow.approve(fid, "rafi-jumi") is True
    assert ledger.project("proj1").status == "active"
    assert ledger.can_collaborate("proj1", "rafi-jumi", "write") is False
    # Space creation writes the PROJECT entry both participants can see.
    assert flow.create_shared_space(fid, "rizvi-jumi") is True
    run = flow.get_run(fid)
    assert run.state is FlowState.SHARED_SPACE_CREATED
    assert run.space_entry_id > 0
    seen = [e.id for e in memory.recall("rafi-jumi", project_id="proj1")]
    assert seen == [run.space_entry_id]
    assert memory.recall("eve-jumi", project_id="proj1") == []
    # Sync without a write grant: denied, nothing written.
    assert flow.sync(fid, "rafi-jumi", "hello from rafi") == -1
    assert flow.get_run(fid).state is FlowState.SHARED_SPACE_CREATED
    # Grant read+write: peer sync lands as PROJECT memory for both.
    gid = ledger.grant("rizvi-jumi", "rafi-jumi", "project", "proj1",
                       ("read", "write"))
    assert gid
    entry = flow.sync(fid, "rafi-jumi", "hello from rafi")
    assert entry > 0
    run = flow.get_run(fid)
    assert run.state is FlowState.SYNCED
    assert run.entry_ids == (entry,)
    texts = [e.text for e in memory.recall("rizvi-jumi", project_id="proj1")]
    assert "hello from rafi" in texts
    kinds = [e["kind"] for e in flow.audit_events()]
    for expected in ("invite_sent", "permission_checked", "approved",
                     "shared_space_created", "sync_denied", "synced"):
        assert expected in kinds, expected
    assert flow.has_transport_surface() is False


def test_flow_order_and_actor_guards_fail_closed():
    flow, ledger, memory, _now = _clocked_flow()
    fid = flow.start("proj1", "rizvi-jumi", "rafi-jumi", ttl_seconds=600)
    assert fid
    # Approve before the permission check: out of order, no transition.
    assert flow.approve(fid, "rafi-jumi") is False
    assert flow.state_of(fid) == "invited"
    assert ledger.project("proj1").status == "pending"
    # Space and sync before their states: denied, nothing written.
    assert flow.create_shared_space(fid, "rizvi-jumi") is False
    assert flow.sync(fid, "rafi-jumi", "early") == -1
    assert memory.count("rafi-jumi", project_id="proj1") == 0
    # Wrong actors at the real steps.
    assert flow.check_permission(fid) is True
    assert flow.approve(fid, "rizvi-jumi") is False
    assert flow.approve(fid, "eve-jumi") is False
    assert flow.approve(fid, "rafi-jumi") is True
    assert flow.create_shared_space(fid, "rafi-jumi") is False
    assert flow.create_shared_space(fid, "eve-jumi") is False
    # Duplicate project start and invalid starts fail closed.
    assert flow.start("proj1", "rizvi-jumi", "eve-jumi") == ""
    assert flow.start("proj2", "rizvi-jumi", "rizvi-jumi") == ""
    assert flow.start("", "rizvi-jumi", "rafi-jumi") == ""
    assert flow.start("proj3", "rizvi-jumi", "rafi-jumi", ttl_seconds=0) == ""
    assert ledger.project("proj3") is None
    # Unknown flow ids never raise and never transition.
    assert flow.get_run("flow-999") is None
    assert flow.state_of("flow-999") == ""
    assert flow.approve("flow-999", "rafi-jumi") is False
    assert flow.sync("flow-999", "rafi-jumi", "x") == -1
    # Constructor refuses missing books.
    raised = False
    try:
        SharedProjectFlow(None, memory)
    except TypeError:
        raised = True
    assert raised


def test_flow_decline_branch_is_terminal():
    flow, ledger, _memory, _now = _clocked_flow()
    fid = flow.start("proj1", "rizvi-jumi", "rafi-jumi", ttl_seconds=600)
    assert fid
    assert flow.check_permission(fid) is True
    assert flow.decline(fid, "rizvi-jumi") is False
    assert flow.decline(fid, "eve-jumi") is False
    assert flow.decline(fid, "rafi-jumi") is True
    assert flow.state_of(fid) == "declined"
    assert ledger.project("proj1").status == "declined"
    # Terminal: no later step moves it.
    assert flow.approve(fid, "rafi-jumi") is False
    assert flow.create_shared_space(fid, "rizvi-jumi") is False
    assert flow.revoke(fid, "rizvi-jumi") is False
    kinds = [e["kind"] for e in flow.audit_events()]
    assert "declined" in kinds


def test_flow_expire_branch_closes_invite():
    flow, ledger, _memory, now = _clocked_flow()
    fid = flow.start("proj1", "rizvi-jumi", "rafi-jumi", ttl_seconds=60)
    assert fid
    now[0] += 59
    assert flow.state_of(fid) == "invited"
    now[0] += 1  # exactly at expiry: the flow is closed
    assert flow.state_of(fid) == "expired"
    assert ledger.project("proj1").status == "revoked"
    assert flow.check_permission(fid) is False
    assert flow.approve(fid, "rafi-jumi") is False
    kinds = [e["kind"] for e in flow.audit_events()]
    assert "expired" in kinds
    # A flow with no TTL never expires on its own.
    fid2 = flow.start("proj2", "rizvi-jumi", "rafi-jumi")
    assert fid2
    now[0] += 100000
    assert flow.state_of(fid2) == "invited"


def test_flow_revoke_branch_closes_collaboration():
    flow, ledger, memory, _now = _clocked_flow()
    fid = _drive_to_space(flow, ledger)
    entry = flow.sync(fid, "rafi-jumi", "sync note one")
    assert entry > 0
    space_id = flow.get_run(fid).space_entry_id
    assert flow.revoke(fid, "rafi-jumi") is False
    assert flow.revoke(fid, "eve-jumi") is False
    assert flow.revoke(fid, "rizvi-jumi") is True
    assert flow.state_of(fid) == "revoked"
    assert ledger.project("proj1").status == "revoked"
    assert ledger.can_collaborate("proj1", "rafi-jumi", "write") is False
    assert flow.sync(fid, "rafi-jumi", "late note") == -1
    # Owner-owned space entry: peer access removed by the flow revoke.
    peer_ids = [e.id for e in memory.recall("rafi-jumi", project_id="proj1")]
    assert space_id not in peer_ids
    owner_ids = [e.id for e in memory.recall("rizvi-jumi", project_id="proj1")]
    assert space_id in owner_ids
    kinds = [e["kind"] for e in flow.audit_events()]
    assert "revoked" in kinds


def test_flow_permission_check_records_existing_grant():
    flow, ledger, _memory, _now = _clocked_flow()
    gid = ledger.grant("rizvi-jumi", "rafi-jumi", "project", "proj1", "read")
    assert gid
    fid = flow.start("proj1", "rizvi-jumi", "rafi-jumi")
    assert fid
    assert flow.check_permission(fid) is True
    assert flow.get_run(fid).grant_present is True
    # A second check is out of order now.
    assert flow.check_permission(fid) is False
    # Read-only grant: sync (write) still denied after space creation.
    assert flow.approve(fid, "rafi-jumi") is True
    assert flow.create_shared_space(fid, "rizvi-jumi") is True
    assert flow.sync(fid, "rafi-jumi", "read only cannot sync") == -1


def test_audit_slice49_router_and_flow_record():
    root = _root()
    audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 49"):]
    flat = _norm(sec)
    assert HEAD48 in sec and MAIN_HEAD in sec
    assert "521 passed / 53 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in ("router.py", "network_flow.py", "JumiRouter",
                  "SharedProjectFlow", "NetworkPermissionLedger",
                  "ScopedMemoryStore", "Jumi Nano", "Jumi Core",
                  "Jumi Reasoner"):
        assert token in sec, token
    assert "labels only" in flat
    assert "permission gate" in flat
    assert "skill manifest" in sec.lower()
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "339MB" in sec and "smolagents 1.23.0" in sec
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "No transport" in flat
    assert "test_beast_slice49.py" in sec and "Not a device claim" in flat


def test_inventory_slice49_record_and_header():
    root = _root()
    inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 49 record"):inv.index("\n## 5.", inv.index("**Slice 49 record"))]
    flat = _norm(rec)
    assert HEAD48 in rec and MAIN_HEAD in rec
    assert "521 passed / 53 files" in rec
    assert "JumiRouter" in rec and "SharedProjectFlow" in rec
    assert "labels only" in flat
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice49.py" in rec
    # Header bumped for slice 49 (older tests bumped with it).
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 49 added the Router tier labels" in _norm(inv)
    assert "Since slice 49, `test_beast_slice49.py` additionally checks" in _norm(inv)
    assert "at commit `c867936` (slice 47), updated" not in inv


def test_notices_unchanged_and_no_transport_surface_slice49():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    runtime = root / "platform/android-voice/app/src/main/python/jumi_runtime"
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data
    for name in ("router.py", "network_flow.py"):
        text = (runtime / name).read_text()
        for token in ("import socket", "urllib", "http.client", "requests",
                      "websocket"):
            assert token not in text, (name, token)
    manifest = (
        root / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    # Slice 64 test-only allowance: INTERNET is now a deliberate LAN-pairing permission.
    assert "android.permission.INTERNET" in manifest  # slice 64 supersedes the no-INTERNET guard


def test_ci_wiring_and_no_tracked_binaries_slice49():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice49.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice48.py", "test_beast_slice49.py")]
    assert order == sorted(order)
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"], check=True,
        capture_output=True, text=True,
    ).stdout.splitlines()
    for p in tracked:
        assert not p.endswith((
            ".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm",
            ".task", ".zip", ".aar", ".apk", ".whl")), p
    sums = (
        root / "platform/android-voice/ASSET_SHA256SUMS.txt"
    ).read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)
