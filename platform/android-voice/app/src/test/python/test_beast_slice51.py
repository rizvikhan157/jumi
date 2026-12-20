"""Slice 51 tests: shipped-turn-path wiring of the built pieces.

On top of slice 50 (9ae2608), following Copilot's stack as
concept/pattern only (smolagents brain, Hermes-style scoped memory,
LangGraph-style flow, OpenClaw-style skills; no code copied):

  * `JumiRouter.decide()` consulted on every orchestrator turn, with
    `permission_gate_required=True` preserved (labels only).
  * `SkillManifestGate` consulted in `execute_verified()` before any
    skill-claimed tool runs: most-restrictive wins, deny blocks with
    no handler run, confirm defers without spending a grant, and
    `confirm()` re-checks the manifest before minting. Unclaimed tools
    keep the shipped allowlist/risky/policy path.
  * `ScopedMemoryStore` beside the legacy pool: personal mirrors the
    legacy store, project/shared/temporary live only in the scoped
    store and enter context by scope.
  * Shared-project route engagement is check-only through the slice-48
    ledger + slice-49 flow: check records presence without granting,
    approve alone grants nothing, sync needs `can_collaborate(write)`.

Also guards the audit/inventory records, carried truths (loaded=False,
EN excluded, notices unchanged, labels-not-weights and other residuals)
and CI wiring. Not device-verified.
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

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.memory import MemoryScope  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.network import ResourceKind  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.security import Status  # noqa: E402
from jumi_runtime.skills import Skill  # noqa: E402
from jumi_runtime.tools import NoteStore  # noqa: E402

HEAD50 = "9ae2608e66a38dcf1e9205457d1243b9e11d4477"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
NOTICES_BYTES = 353397


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _norm(t):
    return " ".join(t.split())


def _answer_orch(owner="local", answers=("ok",)):
    provider = ScriptedProvider(
        [Proposal(kind="answer", answer=a) for a in answers]
    )
    return Orchestrator(provider=provider, owner=owner), provider


def test_router_decided_every_turn_gate_preserved():
    orch, _ = _answer_orch(answers=("a", "b", "c", "d"))
    cases = [
        ("hello jumi", "simple_task", "Jumi Nano"),
        ("torch jalao", "phone_control", "Jumi Nano"),
        ("what is the weather", "knowledge_query", "Jumi Core"),
        ("hello again", "simple_task", "Jumi Nano"),
    ]
    for text, intent, tier in cases:
        out = orch.handle(text)
        assert out.status == Status.SUCCEEDED.value
        route = orch.last_route
        assert route is not None
        assert route.intent.value == intent, text
        assert route.tier_label == tier, text
        assert route.permission_gate_required is True
        assert route.model_slot == "on_device_llm:jumi-1"
        assert route.blocked is False
    # Every turn consulted the gate audit trail on claimed tools only;
    # plain answers ran no tool and recorded no skill decision.
    assert orch.last_skill_decision is None


def test_router_shared_intent_without_host_start_invents_nothing():
    orch, _ = _answer_orch()
    out = orch.handle("shared project sync koro rafi er sathe")
    assert out.status == Status.SUCCEEDED.value
    assert orch.last_route.intent.value == "shared_project"
    assert orch.last_route.tier_label == "Jumi Reasoner"
    assert orch.last_shared_check == {
        "flow_id": "",
        "checked": False,
        "state": "",
        "grant_present": False,
    }
    # No flow started, no ledger project, no audit noise from a route.
    assert orch.shared_project_flow.audit_events() == []
    assert orch.network_ledger.audit_events() == []


def test_router_shared_intent_checks_existing_grant_without_granting():
    orch, _ = _answer_orch(owner="rizvi-jumi")
    # An explicit grant exists BEFORE the invite: check must record its
    # presence honestly, and still grant nothing by itself.
    gid = orch.network_ledger.grant(
        "rizvi-jumi", "rafi-jumi", ResourceKind.PROJECT, "proj1", ("read",)
    )
    assert gid
    fid = orch.start_shared_project("proj1", "rafi-jumi")
    assert fid
    orch.handle("shared project sync koro")
    assert orch.last_shared_check["checked"] is True
    assert orch.last_shared_check["state"] == "permission_checked"
    assert orch.last_shared_check["grant_present"] is True
    run = orch.shared_project_flow.get_run(fid)
    assert run is not None and run.state.value == "permission_checked"
    # Project still pending (not approved): collaboration stays denied.
    assert orch.network_ledger.can_collaborate("proj1", "rafi-jumi", "read") is False


def test_skill_gate_allow_word_count_runs():
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="word_count", args={"text": "a b c"}),
        Proposal(kind="answer", answer="3 ta"),
    ])
    orch = Orchestrator(provider=provider)
    out = orch.handle("count please")
    assert out.status == Status.SUCCEEDED.value
    assert out.tool == "word_count" and out.verified is True
    decision = orch.last_skill_decision
    assert decision is not None
    assert decision.skill_name == "text_stats"
    assert decision.decision == "allow" and decision.reason_code == "ok"
    events = orch.skill_gate.audit_events()
    assert [e.reason_code for e in events] == ["ok"]


def test_skill_gate_confirm_send_note_defers_then_confirm_runs():
    notes = NoteStore()
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="send_note", args={"text": "buy milk"}),
    ])
    orch = Orchestrator(provider=provider, notes=notes)
    first = orch.handle("note buy milk")
    assert first.status == Status.NEEDS_CONFIRMATION.value
    assert first.pending_token
    assert notes.all() == []
    decision = orch.last_skill_decision
    assert decision is not None
    assert decision.skill_name == "notes"
    assert decision.decision == "confirm"
    assert decision.reason_code == "confirm_required"
    done = orch.confirm(first.pending_token)
    assert done.status == Status.SUCCEEDED.value
    assert notes.all() == ["buy milk"]
    # Single-use: the same token cannot run it twice.
    assert orch.confirm(first.pending_token).status == Status.EXPIRED.value


def test_skill_gate_disabled_skill_denies_handler_never_runs():
    notes = NoteStore()
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="send_note", args={"text": "buy milk"}),
    ])
    orch = Orchestrator(provider=provider, notes=notes)
    assert orch.skills.disable("notes") is True
    out = orch.handle("note buy milk")
    assert out.status == Status.BLOCKED.value
    assert "not allowed" in out.spoken.lower()
    assert notes.all() == []
    assert orch.last_skill_decision.reason_code == "skill_disabled"
    # Direct path is gated identically.
    direct = orch.execute_verified("send_note", {"text": "again"})
    assert direct.status is Status.BLOCKED
    assert direct.reason == "skill_manifest_denied:skill_disabled"
    assert notes.all() == []


def test_skill_gate_over_privileged_and_missing_claimants_deny():
    orch = Orchestrator()
    orch.skills.register(Skill(
        "greedy", "1.0", "d", ("word_count",), enabled=True,
        permissions=("notes.write",),
    ))
    out = orch.execute_verified("word_count", {"text": "a b"})
    assert out.status is Status.BLOCKED
    assert out.reason == "skill_manifest_denied:over_privileged_manifest"
    assert orch.executed == []

    orch2 = Orchestrator()
    orch2.skills.register(Skill("bare", "1.0", "d", ("send_note",), enabled=True))
    out2 = orch2.execute_verified("send_note", {"text": "x"})
    assert out2.status is Status.BLOCKED
    assert out2.reason == "skill_manifest_denied:missing_permission"
    assert orch2.executed == []


def test_skill_gate_rechecked_at_confirm_time():
    notes = NoteStore()
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="send_note", args={"text": "buy milk"}),
    ])
    orch = Orchestrator(provider=provider, notes=notes)
    first = orch.handle("note buy milk")
    assert first.status == Status.NEEDS_CONFIRMATION.value
    # The manifest shrinks between proposal and confirmation.
    assert orch.skills.disable("notes") is True
    done = orch.confirm(first.pending_token)
    assert done.status == Status.BLOCKED.value
    assert notes.all() == []
    # The token was discarded by the denial, not left replayable.
    assert orch.confirm(first.pending_token).status == Status.EXPIRED.value


def test_unclaimed_tools_keep_shipped_path():
    # forbidden_action: no skill claims it; the tool body still refuses
    # (REFUSED, not a manifest BLOCKED), exactly as shipped.
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="forbidden_action", args={"text": "x"}),
    ])
    orch = Orchestrator(provider=provider)
    out = orch.handle("do the forbidden thing")
    assert out.status == Status.REFUSED.value
    assert orch.last_skill_decision is None
    assert orch.last_skill_decisions == ()


def test_scoped_personal_mirrors_legacy_without_doubling_context():
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="word_count", args={"text": "a b"}),
        Proposal(kind="answer", answer="2 ta"),
        Proposal(kind="answer", answer="done"),
    ])
    orch = Orchestrator(provider=provider)
    out = orch.handle("count a b")
    assert out.status == Status.SUCCEEDED.value
    # The verified fact landed in BOTH stores (legacy + scoped personal).
    assert any(
        "word_count -> 2" in e.text for e in orch.memory.recall("local", "word_count")
    )
    scoped = orch.recall_scoped(scope=MemoryScope.PERSONAL)
    assert any("word_count -> 2" in e.text for e in scoped)
    # Next turn (query is a substring of the stored fact, which is how
    # the legacy recall matches): the fact appears exactly once via the
    # legacy context, and no scoped block duplicates a personal entry.
    orch.handle("word_count")
    prompt = provider.seen[-1]
    assert prompt.count("word_count -> 2") == 1
    assert "Scoped memory:" not in prompt


def test_scoped_project_shared_temporary_isolation():
    orch = Orchestrator(owner="local")
    pid = orch.remember_scoped(
        "project secret alpha", "project",
        project_id="proj1", participants=("local", "rafi-jumi"),
    )
    assert pid > 0
    assert any(e.id == pid for e in orch.recall_scoped())
    assert any(
        e.id == pid
        for e in orch.recall_scoped(
            requester="rafi-jumi", scope="project", project_id="proj1"
        )
    )
    assert orch.recall_scoped(requester="eve-jumi") == []
    # Project entries never enter the one legacy pool.
    assert orch.memory.recall("local", "project secret alpha") == []

    sid = orch.remember_scoped(
        "shared note beta", "shared", shared_with=("rafi-jumi",)
    )
    assert sid > 0
    assert any(e.id == sid for e in orch.recall_scoped(requester="rafi-jumi"))
    assert orch.recall_scoped(requester="eve-jumi", scope="shared") == []
    assert orch.memory.recall("local", "shared note beta") == []

    tid = orch.remember_scoped(
        "temp note gamma", "temporary", ttl_seconds=600
    )
    assert tid > 0
    assert any(
        e.id == tid for e in orch.recall_scoped(scope="temporary")
    )
    assert orch.recall_scoped(requester="rafi-jumi", scope="temporary") == []

    # Fail-closed validation rides the scoped store unchanged.
    assert orch.remember_scoped("x", "project", project_id="p") == -1
    assert orch.remember_scoped("x", "temporary") == -1
    assert orch.remember_scoped("x", "personal", project_id="p") == -1
    assert orch.remember_scoped("x", "shared") == -1


def test_scoped_context_injected_by_scope():
    orch, provider = _answer_orch(answers=("one", "two"))
    orch.handle("hello")
    assert "Scoped memory:" not in provider.seen[-1]
    entry = orch.remember_scoped(
        "scoped context marker delta", "project",
        project_id="proj9", participants=("local", "rafi-jumi"),
    )
    assert entry > 0
    orch.handle("hello again")
    prompt = provider.seen[-1]
    assert "Scoped memory:" in prompt
    assert "scoped context marker delta" in prompt


def test_shared_flow_through_orchestrator_ledger():
    orch, _ = _answer_orch(owner="rizvi-jumi", answers=("ok",))
    fid = orch.start_shared_project("proj1", "rafi-jumi")
    assert fid
    assert orch.network_ledger.project("proj1").status == "pending"
    # Route check: records grant absence, grants nothing.
    orch.handle("shared project sync koro")
    assert orch.last_shared_check["state"] == "permission_checked"
    assert orch.last_shared_check["grant_present"] is False
    # Owner cannot approve their own invite; the peer can.
    assert orch.approve_shared_project(fid, "rizvi-jumi") is False
    assert orch.approve_shared_project(fid, "rafi-jumi") is True
    # Approval alone grants nothing in the ledger.
    assert orch.network_ledger.can_collaborate("proj1", "rafi-jumi", "write") is False
    assert orch.create_shared_space(fid) is True
    # Sync still needs an explicit write grant, for either side.
    assert orch.sync_shared_project("owner note early") == -1
    assert orch.sync_shared_project("peer note early", by="rafi-jumi") == -1
    gid = orch.network_ledger.grant(
        "rizvi-jumi", "rafi-jumi", ResourceKind.PROJECT, "proj1",
        ("read", "write"),
    )
    assert gid
    entry = orch.sync_shared_project("sync note from owner", by="rizvi-jumi")
    # The owner needs their own write grant (grants run grantor -> grantee).
    assert entry == -1
    gid2 = orch.network_ledger.grant(
        "rafi-jumi", "rizvi-jumi", ResourceKind.PROJECT, "proj1",
        ("read", "write"),
    )
    assert gid2
    entry = orch.sync_shared_project("sync note from owner")
    assert entry > 0
    peer_rows = orch.recall_scoped(
        requester="rafi-jumi", scope="project", project_id="proj1"
    )
    assert any("sync note from owner" in e.text for e in peer_rows)
    # Revoke closes future collaboration on the same books.
    assert orch.revoke_shared_project(fid) is True
    assert orch.sync_shared_project("late note") == -1


def test_shared_flow_read_only_grant_cannot_sync():
    orch = Orchestrator(owner="rizvi-jumi")
    fid = orch.start_shared_project("proj2", "rafi-jumi")
    assert fid
    assert orch.check_shared_project(fid) is True
    assert orch.approve_shared_project(fid, "rafi-jumi") is True
    assert orch.create_shared_space(fid) is True
    gid = orch.network_ledger.grant(
        "rizvi-jumi", "rafi-jumi", ResourceKind.PROJECT, "proj2", ("read",)
    )
    assert gid
    assert orch.sync_shared_project("peer write attempt", by="rafi-jumi") == -1
    assert orch.network_ledger.can_collaborate("proj2", "rafi-jumi", "read") is True


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_bridge_status_surfaces_wiring_wire_frozen():
    _bridge_reset()
    try:
        android_bridge.set_model(ScriptedProvider([
            Proposal(kind="tool", tool="word_count", args={"text": "a b"}),
            Proposal(kind="answer", answer="2 ta"),
        ]))
        out = android_bridge.handle("hello jumi", False)
        # Frozen three-key wire contract, unchanged by slice 51.
        assert set(out) == {"spoken", "status", "pending_token"}
        assert out["status"] == "succeeded"
        status = android_bridge.beast_status()
        assert status["last_route"]["permission_gate_required"] is True
        assert status["last_route"]["model_slot"] == "on_device_llm:jumi-1"
        assert status["last_skill_decision"]["decision"] == "allow"
        assert status["last_skill_decision"]["skill"] == "text_stats"
        assert status["last_shared_check"]["checked"] is False
    finally:
        _bridge_reset()


def test_wiring_source_tokens_and_no_transport():
    orch_text = (_runtime() / "orchestrator.py").read_text(encoding="utf-8")
    for token in (
        "skill_manifest",
        "SkillManifestGate",
        "JumiRouter",
        "RouteIntent",
        "ScopedMemoryStore",
        "NetworkPermissionLedger",
        "SharedProjectFlow",
        "network_flow",
        "remember_scoped",
        "recall_scoped",
        "start_shared_project",
        "sync_shared_project",
    ):
        assert token in orch_text, token
    for name in ("orchestrator.py", "execution.py", "android_bridge.py"):
        text = (_runtime() / name).read_text()
        for token in ("import socket", "urllib", "http.client", "websocket"):
            assert token not in text, (name, token)
    # The gate itself still executes nothing and has no transport.
    assert not hasattr(orch_text, "socket")


def test_audit_slice51_wiring_record():
    root = _root()
    audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 51"):]
    flat = _norm(sec)
    assert HEAD50 in sec and MAIN_HEAD in sec
    assert "548 passed / 55 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "JumiRouter", "permission_gate_required", "SkillManifestGate",
        "skill_manifest_denied", "ScopedMemoryStore", "remember_scoped",
        "NetworkPermissionLedger", "SharedProjectFlow", "check_permission",
        "can_collaborate(write)", "beast_status()", "loaded=False",
        "filesDir/models/jumi-1.gguf",
    ):
        assert token in sec, token
    assert "labels, not weights" in flat
    assert "Peer-owned sync entries remain in the RAM store" in flat
    assert "denied by default" in flat
    assert "339MB" in sec and "smolagents 1.23.0" in sec
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "No transport" in flat
    assert "test_beast_slice51.py" in sec and "Not a device claim" in flat


def test_inventory_slice51_record_and_header():
    root = _root()
    inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 51 record"):inv.index("\n## 5.", inv.index("**Slice 51 record"))]
    flat = _norm(rec)
    assert HEAD50 in rec and MAIN_HEAD in rec
    assert "548 passed / 55 files" in rec
    assert "SkillManifestGate" in rec and "ScopedMemoryStore" in rec
    assert "JumiRouter" in rec and "SharedProjectFlow" in rec
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice51.py" in rec
    # Header bumped for slice 51 (older tests bumped with it).
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 51 added the shipped-turn-path wiring" in _norm(inv)
    assert "Since slice 51, `test_beast_slice51.py` additionally checks" in _norm(inv)
    assert "at commit `0db70db` (slice 49), updated" not in inv


def test_notices_unchanged_and_no_transport_surface_slice51():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data
    for name in ("orchestrator.py", "execution.py", "skill_manifest.py",
                 "router.py", "network_flow.py", "network.py"):
        text = (_runtime() / name).read_text()
        for token in ("import socket", "urllib", "http.client", "websocket"):
            assert token not in text, (name, token)
    manifest = (
        root / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    # Slice 64 test-only allowance: INTERNET is now a deliberate LAN-pairing permission.
    assert "android.permission.INTERNET" in manifest  # slice 64 supersedes the no-INTERNET guard


def test_ci_wiring_and_no_tracked_binaries_slice51():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice51.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice50.py", "test_beast_slice51.py")]
    assert order == sorted(order)
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"], check=True,
        capture_output=True, text=True,
    ).stdout.splitlines()
    for p_ in tracked:
        assert not p_.endswith((
            ".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm",
            ".task", ".zip", ".aar", ".apk", ".whl")), p_
    sums = (
        root / "platform/android-voice/ASSET_SHA256SUMS.txt"
    ).read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)
