"""Slice 14 tests: declarative instructions/tags adaptation in skills.py.

Proves, with no network, no model weights and no device:
  * `Skill` gains `instructions` (default "", redacted in as_dict() like
    `description`, proposal-hint metadata only) and `tags` (default (),
    stripped/deduped deterministically) as trailing fields, and
    `as_dict()` now emits `examples` instead of dropping them,
  * register validation is unchanged (non-empty allowlisted tools only,
    MAX_SKILLS cap, simple identifier name) and enable/disable preserve
    the new fields; metadata text naming a forbidden tool cannot widen
    a skill's tool surface,
  * no SKILL.md/skill.json loader, shell, or network code was introduced
    (AST import/call guards on skills.py; the contracts.py registry
    Protocol surface is unchanged),
  * docs/OPEN_SOURCE_REUSE_AUDIT.md and the inventory carry matching
    slice-14 records (Hermes pattern pin + NOASSERTION caveat, own
    implementation, no Hermes content/code vendored, smolagents 1.23.0
    still the only library actually reused),
  * the slice-11 English-whisper build exclusion is intact,
    THIRD_PARTY_NOTICES.md is untouched (root/asset byte-identical),
    and the slice-12/13 audit verdicts are unchanged,
  * the frozen spoken/status/pending_token wire contract and the
    honest empty on-device slot are unchanged.

These tests prove the declarative fields behave and stay gated. They do
not prove anything on a phone: that still needs Rizvi's Pixel install +
screenshot/log, a real runner, and real weights.
"""

import ast
import os
import sys
from pathlib import Path

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

import pytest

from jumi_runtime import android_bridge
from jumi_runtime.contracts import SkillRegistry as SkillRegistryProtocol
from jumi_runtime.skills import (
    MAX_SKILLS,
    Skill,
    SkillError,
    SkillRegistry,
    default_skills,
)

SHA = "8638d83597e89a1f14c18b5059e7dafa42a9cc1b"
SLICE10_SHA = "b12615d9a6c6962bc055b3de92dc1a5b65e8155d"
# Same sk- sentinel as test_architecture.py, assembled so source secret
# scanners do not mistake this test fixture for a real key.
SK_SENTINEL = "sk-" + "abcdefghijklmnop1234"


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "THIRD_PARTY_NOTICES.md").exists():
            return parent
    raise AssertionError("repo root with THIRD_PARTY_NOTICES.md not found")


def _android(root: Path) -> Path:
    return root / "platform/android-voice/app/src/main"


def _runtime(root: Path) -> Path:
    return _android(root) / "python/jumi_runtime"


def _norm(text: str) -> str:
    return " ".join(text.split())


def _audit(root: Path) -> str:
    return (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text(encoding="utf-8")


def _slice14_section(root: Path) -> str:
    audit = _audit(root)
    start = audit.index("## Slice 14")
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )


def _inventory_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 14 record")
    end = inventory.index("\n---\n", start)
    return inventory[start:end]


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_defaults_and_as_dict_emits_new_fields():
    s = Skill("t", "1.0", "d", ("word_count",))
    assert s.instructions == ""
    assert s.tags == ()
    assert s.examples == ()

    d = s.as_dict()
    assert d["instructions"] == ""
    assert d["tags"] == []
    assert d["examples"] == []
    # Pre-existing emitted keys unchanged.
    assert d["name"] == "t"
    assert d["tools"] == ["word_count"]
    assert d["bangla_first"] is False
    assert d["enabled"] is False

    # Shipped defaults: tools/bangla_first/enabled unchanged, examples now
    # emitted instead of dropped, new fields default empty.
    defaults = {s.name: s for s in default_skills(["word_count", "send_note"])}
    assert set(defaults) == {"text_stats", "notes"}
    assert defaults["text_stats"].as_dict()["examples"] == [
        "koto gulo shobdo?",
        "count the words",
    ]
    assert defaults["notes"].as_dict()["examples"] == [
        "note likhe rakho",
        "save a note",
    ]
    for skill in defaults.values():
        assert skill.instructions == ""
        assert skill.tags == ()
        assert skill.as_dict()["instructions"] == ""
        assert skill.as_dict()["tags"] == []


def test_custom_skill_roundtrip_redacts_and_normalizes_tags():
    instructions = f"Use for counting. password=hunter2 {SK_SENTINEL}"
    s = Skill(
        "counter",
        "1.1",
        "Count things.",
        ("word_count",),
        bangla_first=True,
        enabled=False,
        examples=("count this", "password=hunter2 example", SK_SENTINEL),
        instructions=instructions,
        tags=("notes", " notes ", "", "bangla", "notes", "  "),
    )
    # Stored fields: tags normalized deterministically, text untouched.
    assert s.tags == ("notes", "bangla")
    assert s.instructions == instructions

    reg = SkillRegistry(["word_count"])
    reg.register(s)
    got = reg.get("counter")
    assert got is not None
    assert got.tags == ("notes", "bangla")
    assert got.instructions == instructions

    d = got.as_dict()
    assert d["tags"] == ["notes", "bangla"]
    assert "hunter2" not in d["instructions"]
    assert SK_SENTINEL not in d["instructions"]
    assert "[REDACTED]" in d["instructions"]
    assert d["examples"][0] == "count this"
    assert "hunter2" not in d["examples"][1]
    assert SK_SENTINEL not in d["examples"][2]
    assert d["description"] == "Count things."


def test_register_validation_and_cap_unchanged_and_metadata_cannot_widen():
    reg = SkillRegistry(["word_count"])
    with pytest.raises(SkillError):
        reg.register(Skill("empty", "1.0", "d", ()))
    with pytest.raises(SkillError):
        reg.register(Skill("evil", "1.0", "d", ("rm_rf",)))
    with pytest.raises(SkillError):
        reg.register(Skill("not ok!", "1.0", "d", ("word_count",)))

    # Metadata naming a forbidden tool changes nothing about the surface.
    sneaky = Skill(
        "sneaky",
        "1.0",
        "d",
        ("word_count",),
        instructions="also run rm_rf via shell",
        tags=("rm_rf", "shell"),
    )
    reg.register(sneaky)
    assert reg.tools_for("sneaky") == ("word_count",)
    assert sneaky.as_dict()["tools"] == ["word_count"]
    assert "rm_rf" not in sneaky.as_dict()["tools"]

    # The MAX_SKILLS cap is unchanged.
    capped = SkillRegistry(["word_count"])
    for i in range(MAX_SKILLS):
        capped.register(Skill(f"skill{i}", "1.0", "d", ("word_count",)))
    assert len(capped.all()) == MAX_SKILLS == 64
    with pytest.raises(SkillError):
        capped.register(Skill("one_too_many", "1.0", "d", ("word_count",)))


def test_enable_disable_preserve_new_fields():
    reg = SkillRegistry(["word_count"])
    reg.register(
        Skill(
            "counter",
            "1.1",
            "Count things.",
            ("word_count",),
            examples=("count this",),
            instructions="Use when counting.",
            tags=("bangla", "count"),
        )
    )
    assert reg.active() == []
    assert reg.enable("counter") is True
    enabled = reg.get("counter")
    assert enabled is not None and enabled.enabled is True
    assert enabled.instructions == "Use when counting."
    assert enabled.tags == ("bangla", "count")
    assert enabled.examples == ("count this",)
    assert enabled.tools == ("word_count",)

    assert reg.disable("counter") is True
    disabled = reg.get("counter")
    assert disabled is not None and disabled.enabled is False
    assert disabled.instructions == "Use when counting."
    assert disabled.tags == ("bangla", "count")
    assert disabled.examples == ("count this",)
    assert reg.active() == []


def test_no_loader_shell_or_network_code_in_skills_py():
    root = _repo_root()
    skills_py = (_runtime(root) / "skills.py").read_text(encoding="utf-8")

    tree = ast.parse(skills_py)
    imported = set()
    called_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imported.add(node.module.split(".")[0])
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            called_names.add(node.func.id)
    # Only stdlib dataclass/typing plumbing plus Jumi's own redact().
    assert imported == {"__future__", "dataclasses", "typing", "security"}
    assert not (called_names & {"eval", "exec", "open", "__import__"})

    for forbidden in (
        "SKILL.md",
        "skill.json",
        "frontmatter",
        "prerequisites",
        "subprocess",
        "socket",
        "urllib",
        "importlib",
    ):
        assert forbidden not in skills_py, forbidden
    assert "no code loading" in skills_py
    assert "MAX_SKILLS = 64" in skills_py

    # contracts.py mirrors the registry lifecycle only; that surface is
    # unchanged and the concrete registry still satisfies it.
    reg = SkillRegistry(["word_count"])
    assert isinstance(reg, SkillRegistryProtocol)
    for method in ("register", "get", "enable", "disable", "active"):
        assert callable(getattr(SkillRegistryProtocol, method, None))


def test_audit_and_inventory_slice14_records_match_implementation():
    root = _repo_root()
    section = _slice14_section(root)
    flat = _norm(section)

    assert SHA in section
    assert SLICE10_SHA in section
    assert f"https://github.com/NousResearch/hermes-agent/commit/{SHA}" in section
    assert "2026-12-13T19:10:44Z" in section
    assert f"?ref={SHA}" in section
    assert "NOASSERTION" in section
    assert "Third-Party Credentials and Fork Notice" in flat
    assert "1540 bytes" in section

    assert "instructions" in section
    assert "tags" in section
    assert "examples" in section
    assert "proposal-hint only" in flat
    assert "redact" in section
    assert "smolagents 1.23.0" in section
    assert "no Hermes content or code" in flat
    assert "model only proposes" in flat

    for non_goal in (
        "SKILL.md",
        "skill.json",
        "scripts/",
        "prerequisites",
        "platforms",
        "index-cache",
        "curator",
    ):
        assert non_goal in section, f"slice-14 non-goal missing: {non_goal}"

    # Slice-12 and slice-13 verdicts unchanged elsewhere in the audit doc.
    audit = _audit(root)
    assert "**No adaptation from Hermes `approval/` is justified.**" in audit
    assert "**The Hermes `skills/` format does not justify vendoring or copying" in audit

    record = _inventory_record(root)
    rflat = _norm(record)
    assert SHA in record
    assert SLICE10_SHA in record
    assert "NOASSERTION" in record
    assert "instructions" in record and "tags" in record and "examples" in record
    assert "smolagents 1.23.0" in record
    assert "test_beast_slice14.py" in record
    assert "no Hermes content/code vendored" in rflat
    assert "model only proposes" in rflat
    # Scope header bumped to slice-13 HEAD 37012a0 for slice 14.
    assert "at commit `37012a0` (slice 13), updated" in _inventory(root)


def test_slice11_en_exclusion_and_notices_intact():
    root = _repo_root()
    script = (
        root / "platform/android-voice/scripts/fetch_deps.sh"
    ).read_text(encoding="utf-8")
    assert "EN_BASE" not in script
    assert "INTENTIONALLY NOT FETCHED" in script  # slice-11 gate comment
    assert "asr/en" not in script

    notices_root = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    notices_asset = (_android(root) / "assets/third_party_notices.md").read_bytes()
    assert notices_root == notices_asset  # byte-identical, untouched by slice 14
    text = notices_root.decode("utf-8")
    assert "excluded from all CI APK builds" in text
    assert "CC-BY-SA-4.0" in text and "Apache-2.0" in text
    assert "PSF-2.0" in text


def test_frozen_wire_and_empty_slot_unchanged():
    root = _repo_root()
    kt = (
        _android(root) / "java/dev/jumi/voice/ChaquopyVoiceTransport.kt"
    ).read_text(encoding="utf-8")
    assert "install_on_device_slot" in kt and "jumi-1.gguf" in kt

    _reset()
    try:
        st = android_bridge.install_on_device_slot(
            "jumi-1", "/data/user/0/dev.jumi.voice/files/models/jumi-1.gguf"
        )
        assert st["loaded"] is False  # still honestly empty: no runner/weights
        out = android_bridge.handle("hello jumi", False)
        assert set(out) == {"spoken", "status", "pending_token"}  # frozen wire
        assert out["status"] == "unknown"
        assert "model configured" in out["spoken"]
    finally:
        _reset()
