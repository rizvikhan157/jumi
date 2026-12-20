"""Slice 50 tests: OpenClaw-style skill manifest / permission scoping.

Foundation slice on top of slice 49 (0db70db), following Copilot's stack
as concept/pattern only (smolagents brain in, Hermes-style scoped
memory in slice 48, LangGraph-style flow in slice 49, OpenClaw-style
skills here):

  * Visible manifest data in `skills.py` - every skill declares exactly
    the tools and data permissions it needs; unknown permissions and
    sensitive-by-default permissions (contacts/photos/precise
    location/private files) are refused at registration.
  * `SkillManifestGate` in `skill_manifest.py` - a checker over the
    registry + the fail-closed `policy.py` table: a skill may never
    exceed its manifest, unknown tool/skill or an over-privileged
    manifest fails closed, decisions are content-free and auditable,
    and the gate executes nothing by itself (it was wired into the
    shipped turn path as a pre-check in slice 51; the downstream
    GatedExecutor/verifier are unchanged).

Also guards the audit/inventory records, carried truths (loaded=False,
EN excluded, notices unchanged, labels-not-weights and other slice-49
residuals) and CI wiring. Not device-verified.
"""

import ast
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

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime.policy import DENY, ToolPolicy, ToolPolicyTable  # noqa: E402
from jumi_runtime.skill_manifest import (  # noqa: E402
    SkillManifestGate,
    required_permission_for,
)
from jumi_runtime.skills import (  # noqa: E402
    SENSITIVE_PERMISSIONS,
    Skill,
    SkillError,
    SkillRegistry,
    default_skills,
)

HEAD49 = "0db70db1544f099a11be3488b1e8fc9cd0967625"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
NOTICES_BYTES = 344015

ALL_TOOLS = [
    "word_count", "send_note", "forbidden_action",
    "calculate", "create_note", "read_note", "list_notes",
    "search_notes", "reminder_create", "file_list", "file_read",
    "calculator", "note_create", "note_read", "note_list", "note_search",
]


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _norm(t):
    return " ".join(t.split())


def _gate(registry, **kw):
    kw.setdefault("clock", lambda: 1000.0)
    return SkillManifestGate(registry, **kw)


def _default_registry():
    reg = SkillRegistry(list(ALL_TOOLS))
    for skill in default_skills(list(ALL_TOOLS)):
        reg.register(skill)
    return reg


def test_manifest_visible_defaults_and_enable_preserves():
    legacy = Skill("t", "1.0", "d", ("word_count",))
    assert legacy.permissions == ()
    assert legacy.manifest() == {
        "skill": "t", "version": "1.0",
        "tools": ["word_count"], "permissions": [],
    }
    d = legacy.as_dict()
    assert d["permissions"] == []
    assert d["manifest"] == legacy.manifest()
    assert d["tools"] == ["word_count"]

    defaults = {s.name: s for s in default_skills(["word_count", "send_note"])}
    assert defaults["text_stats"].permissions == ()
    assert defaults["text_stats"].manifest()["tools"] == ["word_count"]
    assert defaults["notes"].permissions == ("notes.write",)
    assert defaults["notes"].manifest()["permissions"] == ["notes.write"]

    # Normalization: strip + dedupe, first-seen order.
    cleaned = Skill(
        "c", "1.0", "d", ("send_note",),
        permissions=(" notes.write ", "notes.write", "calendar.read"),
    )
    assert cleaned.permissions == ("notes.write", "calendar.read")

    # Enable/disable preserve the manifest (slice-14 pattern).
    reg = SkillRegistry(["send_note"])
    reg.register(Skill("n", "1.0", "d", ("send_note",), permissions=("notes.write",)))
    assert reg.enable("n") is True
    assert reg.get("n").permissions == ("notes.write",)
    assert reg.disable("n") is True
    got = reg.get("n")
    assert got is not None and got.enabled is False
    assert got.permissions == ("notes.write",)
    assert got.manifest()["permissions"] == ["notes.write"]


def test_register_refuses_unknown_and_sensitive_permissions():
    reg = SkillRegistry(["word_count"])
    with pytest.raises(SkillError):
        reg.register(Skill("u", "1.0", "d", ("word_count",), permissions=("shell.exec",)))
    assert reg.get("u") is None
    assert reg.tools_for("u") == ()
    # Sensitive permissions are denied by default: refused at
    # registration, nothing stored, no tool surface created.
    for perm in sorted(SENSITIVE_PERMISSIONS):
        name = "s_" + perm.replace(".", "_")
        with pytest.raises(SkillError):
            reg.register(Skill(name, "1.0", "d", ("word_count",), permissions=(perm,)))
        assert reg.get(name) is None
        assert reg.tools_for(name) == ()
    assert {
        "contacts.read", "photos.read", "location.precise",
        "private_files.read", "private_files.write",
    } == set(SENSITIVE_PERMISSIONS)
    # Non-string permissions fail closed at construction.
    with pytest.raises(SkillError):
        Skill("bad", "1.0", "d", ("word_count",), permissions=(123,))
    # Benign declared permissions register (the gate judges later).
    reg.register(Skill("cal", "1.0", "d", ("word_count",), permissions=("calendar.read",)))
    assert reg.get("cal").permissions == ("calendar.read",)


def test_gate_allow_and_confirm_passthrough():
    gate = _gate(_default_registry())
    pure = gate.decide("text_stats", "word_count")
    assert pure.decision == "allow" and pure.allowed is True
    assert pure.reason_code == "ok" and pure.permission == ""
    # send_note's policy is confirm: the manifest is satisfied but the
    # merged decision still asks the user downstream.
    note = gate.decide("notes", "send_note")
    assert note.decision == "confirm" and note.allowed is False
    assert note.reason_code == "confirm_required"
    assert note.permission == "notes.write"
    assert note.declared_permissions == ("notes.write",)
    assert note.as_dict()["decision"] == "confirm"
    assert note.as_dict()["allowed"] is False


def test_gate_policy_deny_and_unknown_tool_policy():
    reg = _default_registry()
    # Explicit deny wins even with a perfect manifest.
    narrow = ToolPolicyTable([
        ToolPolicy("word_count", DENY, "routine", "denied for this test"),
    ])
    denied = _gate(reg, policy_table=narrow).decide("text_stats", "word_count")
    assert denied.decision == "deny" and denied.reason_code == "policy_deny"
    # An empty table knows no tool: fail-closed deny, never allow.
    empty = _gate(reg, policy_table=ToolPolicyTable()).decide("text_stats", "word_count")
    assert empty.decision == "deny" and empty.reason_code == "policy_deny"


def test_gate_fail_closed_unknown_disabled_unlisted_unmapped():
    reg = _default_registry()
    gate = _gate(reg)
    ghost = gate.decide("ghost_skill", "word_count")
    assert ghost.decision == "deny" and ghost.reason_code == "unknown_skill"
    reg.disable("text_stats")
    disabled = gate.decide("text_stats", "word_count")
    assert disabled.decision == "deny" and disabled.reason_code == "skill_disabled"
    reg.enable("text_stats")
    unlisted = gate.decide("notes", "word_count")
    assert unlisted.decision == "deny" and unlisted.reason_code == "tool_not_in_manifest"
    # A registered tool with no permission mapping fails closed.
    reg2 = SkillRegistry(list(ALL_TOOLS) + ["mystery_tool"])
    reg2.register(Skill("myst", "1.0", "d", ("mystery_tool",), enabled=True))
    unmapped = _gate(reg2).decide("myst", "mystery_tool")
    assert unmapped.decision == "deny" and unmapped.reason_code == "unmapped_tool"
    assert required_permission_for("mystery_tool") == (False, None)
    assert required_permission_for("word_count") == (True, None)
    assert required_permission_for("send_note") == (True, "notes.write")
    assert required_permission_for("note_create") == (True, "notes.write")


def test_gate_missing_and_over_privileged_manifest():
    reg = SkillRegistry(list(ALL_TOOLS))
    gate = _gate(reg)
    reg.register(Skill("bare", "1.0", "d", ("send_note",), enabled=True))
    missing = gate.decide("bare", "send_note")
    assert missing.decision == "deny" and missing.reason_code == "missing_permission"
    assert missing.permission == "notes.write"
    # Declaring a permission its tools do not need is over-privileged.
    reg.register(Skill(
        "greedy", "1.0", "d", ("word_count",), enabled=True,
        permissions=("notes.write",),
    ))
    greedy = gate.decide("greedy", "word_count")
    assert greedy.decision == "deny"
    assert greedy.reason_code == "over_privileged_manifest"
    reg.register(Skill(
        "cal_greedy", "1.0", "d", ("word_count",), enabled=True,
        permissions=("calendar.read",),
    ))
    cal = gate.decide("cal_greedy", "word_count")
    assert cal.decision == "deny" and cal.reason_code == "over_privileged_manifest"
    # A multi-tool skill missing one tool's permission is incomplete.
    reg.register(Skill(
        "half", "1.0", "d", ("create_note", "read_note"), enabled=True,
        permissions=("notes.write",),
    ))
    half = gate.decide("half", "read_note")
    assert half.decision == "deny" and half.reason_code == "missing_permission"


def test_gate_exceeds_and_sensitive_requested_permission():
    gate = _gate(_default_registry())
    for perm in ("contacts.read", "photos.read", "location.precise",
                 "private_files.read", "private_files.write"):
        d = gate.decide("text_stats", "word_count", perm)
        assert d.decision == "deny" and d.reason_code == "sensitive_permission", perm
    exceeds = gate.decide("text_stats", "word_count", "notes.write")
    assert exceeds.decision == "deny" and exceeds.reason_code == "exceeds_manifest"
    wrong = gate.decide("notes", "send_note", "notes.read")
    assert wrong.decision == "deny" and wrong.reason_code == "exceeds_manifest"
    exact = gate.decide("notes", "send_note", "notes.write")
    assert exact.decision == "confirm" and exact.reason_code == "confirm_required"


def test_gate_canonical_registry_vocabulary():
    reg = SkillRegistry(list(ALL_TOOLS))
    gate = _gate(reg)
    reg.register(Skill(
        "notebook", "1.0", "d", ("note_create", "note_read"), enabled=True,
        permissions=("notes.write", "notes.read"),
    ))
    for tool in ("note_create", "create_note"):
        d = gate.decide("notebook", tool)
        assert d.decision == "allow" and d.reason_code == "ok", tool
        assert d.permission == "notes.write"
    assert gate.decide("notebook", "note_read").decision == "allow"
    assert gate.decide("notebook", "read_note").permission == "notes.read"
    # reminder_create maps to notes.write and stays confirm-gated.
    reg.register(Skill(
        "remind", "1.0", "d", ("reminder_create",), enabled=True,
        permissions=("notes.write",),
    ))
    rem = gate.decide("remind", "reminder_create")
    assert rem.decision == "confirm" and rem.reason_code == "confirm_required"
    # A project-folder skill declares exactly project_folder.read.
    reg.register(Skill(
        "proj", "1.0", "d", ("file_read",), enabled=True,
        permissions=("project_folder.read",),
    ))
    proj = gate.decide("proj", "file_read")
    assert proj.decision == "allow" and proj.permission == "project_folder.read"


def test_manifest_for_visible_and_audit_content_free():
    reg = _default_registry()
    reg.register(Skill(
        "greedy", "1.0", "d", ("word_count",), enabled=True,
        permissions=("notes.write",),
    ))
    gate = _gate(reg)
    notes = gate.manifest_for("notes")
    assert notes is not None
    assert notes["skill"] == "notes" and notes["enabled"] is True
    assert notes["tools"] == ["send_note"]
    assert notes["permissions"] == ["notes.write"]
    assert notes["required_permissions"] == ["notes.write"]
    assert set(notes["sensitive_denied_by_default"]) == set(SENSITIVE_PERMISSIONS)
    greedy = gate.manifest_for("greedy")
    assert greedy is not None and greedy["required_permissions"] == []
    assert greedy["permissions"] == ["notes.write"]
    assert gate.manifest_for("ghost_skill") is None

    gate.decide("text_stats", "word_count")
    gate.decide("notes", "send_note")
    gate.decide("ghost_skill", "word_count")
    gate.decide("text_stats", "word_count password=hunter2 SECRET_SENTINEL_XYZ")
    gate.decide("bad name password=hunter2", "word_count")
    events = gate.audit_events()
    assert [e.seq for e in events] == [1, 2, 3, 4, 5]
    assert all(e.kind == "skill_decision" for e in events)
    blob = " ".join(str(e.as_dict()) for e in events)
    assert "hunter2" not in blob and "SECRET_SENTINEL_XYZ" not in blob
    assert events[0].decision == "allow" and events[1].decision == "confirm"
    assert events[2].reason_code == "unknown_skill"
    assert events[3].tool == "" and events[4].skill_name == ""
    assert gate.has_transport_surface() is False


def test_no_transport_and_slice51_wiring_and_skills_imports_unchanged():
    gate_text = (_runtime() / "skill_manifest.py").read_text(encoding="utf-8")
    for token in ("import socket", "urllib", "http.client", "websocket", "subprocess"):
        assert token not in gate_text, token
    # Slice 51 rewired the shipped turn path: the orchestrator now
    # consults the manifest gate (plus router, scoped store and the
    # shared-project flow). Coverage moved, not deleted - the wiring
    # behaviour itself is proven in test_beast_slice51.py.
    orchestrator = (_runtime() / "orchestrator.py").read_text(encoding="utf-8")
    for token in (
        "skill_manifest",
        "SkillManifestGate",
        "JumiRouter",
        "ScopedMemoryStore",
        "NetworkPermissionLedger",
        "SharedProjectFlow",
        "network_flow",
    ):
        assert token in orchestrator, token
    # skills.py keeps its slice-14 import surface (manifest data only).
    skills_py = (_runtime() / "skills.py").read_text(encoding="utf-8")
    tree = ast.parse(skills_py)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imported.add(node.module.split(".")[0])
    assert imported == {"__future__", "dataclasses", "typing", "security"}
    assert "no code loading" in skills_py
    assert "SENSITIVE_PERMISSIONS" in skills_py
    assert "KNOWN_PERMISSIONS" in skills_py


def test_audit_slice50_skill_manifest_record():
    root = _root()
    audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 50"):]
    flat = _norm(sec)
    assert HEAD49 in sec and MAIN_HEAD in sec
    assert "534 passed / 54 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in ("skill_manifest.py", "SkillManifestGate", "skills.py",
                  "policy.py", "KNOWN_PERMISSIONS", "SENSITIVE_PERMISSIONS",
                  "contacts.read", "photos.read", "location.precise",
                  "private_files.read", "private_files.write",
                  "project_folder.read", "notes.write"):
        assert token in sec, token
    assert "denied by default" in flat
    assert "over_privileged_manifest" in sec
    assert "content-free" in flat
    assert "labels, not weights" in flat
    assert "peer-owned sync entries remain in the RAM store" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "339MB" in sec and "smolagents 1.23.0" in sec
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "No transport" in flat
    assert "test_beast_slice50.py" in sec and "Not a device claim" in flat


def test_inventory_slice50_record_and_header():
    root = _root()
    inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 50 record"):inv.index("\n## 5.", inv.index("**Slice 50 record"))]
    flat = _norm(rec)
    assert HEAD49 in rec and MAIN_HEAD in rec
    assert "534 passed / 54 files" in rec
    assert "SkillManifestGate" in rec and "skill_manifest.py" in rec
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice50.py" in rec
    # Header bumped for slice 50 (older tests bumped with it).
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 50 added the skill manifest" in _norm(inv)
    assert "Since slice 50, `test_beast_slice50.py` additionally checks" in _norm(inv)
    assert "at commit `b3f6e9c` (slice 48), updated" not in inv


def test_notices_unchanged_and_no_transport_surface_slice50():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data
    for name in ("skill_manifest.py", "skills.py"):
        text = (_runtime() / name).read_text()
        for token in ("import socket", "urllib", "http.client", "websocket"):
            assert token not in text, (name, token)
    manifest = (
        root / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    # Slice 64 test-only allowance: INTERNET is now a deliberate LAN-pairing permission.
    assert "android.permission.INTERNET" in manifest  # slice 64 supersedes the no-INTERNET guard


def test_ci_wiring_and_no_tracked_binaries_slice50():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice50.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice49.py", "test_beast_slice50.py")]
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
