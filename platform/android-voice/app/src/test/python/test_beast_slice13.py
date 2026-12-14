"""Slice 13 tests: Hermes skills/ content-format comparison vs Jumi skills.

Proves, with no network, no model weights and no device:
  * docs/OPEN_SOURCE_REUSE_AUDIT.md slice-13 section pins Hermes main
    HEAD at the fresh full SHA (unchanged from the slice-12 pin),
    re-verifies the LICENSE at that exact SHA (MIT text + Fork Notice,
    SPDX NOASSERTION persists, no sample content may be copied),
    records the skills/ structure counts (388 entries / 300 blobs /
    43 SKILL.md skills / 12 categories + AGENTS.md + index-cache),
    the format schema (frontmatter fields, body guidance, semantic
    activation, no permission allowlist, filesystem discovery via the
    one loader agent/skill_utils.py), the honest sampling limits
    (12 of 43 sampled, all 12 categories), and a field-by-field
    comparison against Jumi's skills.py with verdicts,
  * the inventory slice-13 record matches (same SHA, verdicts),
  * no Hermes skill content/code is vendored in this repo (no copied
    skills/ library paths, no SKILL.md, no index-cache, no pip
    installs, no runtime imports); smolagents 1.23.0 is still the only
    library actually reused,
  * the slice-12 approval/ verdicts are unchanged,
  * the slice-11 English-whisper build exclusion is intact,
  * THIRD_PARTY_NOTICES.md appendices are intact and the root/asset
    copies are byte-identical (this slice bundles nothing new),
  * the frozen spoken/status/pending_token wire contract and the
    honest empty on-device slot are unchanged by this audit slice.

These tests prove the audit paperwork is complete and consistent.
They do not prove anything on a phone: that still needs Rizvi's Pixel
install + screenshot/log, a real runner, and real weights.
"""

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge

SHA = "8638d83597e89a1f14c18b5059e7dafa42a9cc1b"
SLICE10_SHA = "b12615d9a6c6962bc055b3de92dc1a5b65e8155d"


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "THIRD_PARTY_NOTICES.md").exists():
            return parent
    raise AssertionError("repo root with THIRD_PARTY_NOTICES.md not found")


def _android(root: Path) -> Path:
    return root / "platform/android-voice/app/src/main"


def _norm(text: str) -> str:
    return " ".join(text.split())


def _audit(root: Path) -> str:
    return (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text(encoding="utf-8")


def _slice13_section(root: Path) -> str:
    audit = _audit(root)
    start = audit.index("## Slice 13")
    return audit[start:]


def _inventory_record(root: Path) -> str:
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    start = inventory.index("**Slice 13 record")
    end = inventory.index("\n---\n", start)
    return inventory[start:end]


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_audit_slice13_pin_license_and_structure():
    root = _repo_root()
    section = _slice13_section(root)
    flat = _norm(section)

    assert SHA in section
    assert SLICE10_SHA in section  # delta vs slice-10 pin stated
    assert "unchanged from the slice-12 pin" in flat
    assert f"https://github.com/NousResearch/hermes-agent/commit/{SHA}" in section
    assert "2026-12-13T19:10:44Z" in section
    # License re-verified at the exact SHA; NOASSERTION caveat persists.
    assert f"?ref={SHA}" in section
    assert "NOASSERTION" in section
    assert "Third-Party Credentials and Fork Notice" in section
    assert "1540 bytes" in section
    # Explicit no-copy line for this slice (format comparison only).
    assert "no sample skill content may be copied into Jumi" in flat

    # Structure counts from the untruncated recursive tree.
    assert "388" in section and "300" in section
    assert "43" in section and "SKILL.md" in section
    assert "AGENTS.md" in section and "index-cache" in section
    assert "anthropics_skills_skills_.json" in section
    assert "lobehub_index.json" in section
    assert "creative" in section and "153" in section


def test_audit_slice13_schema_sampling_and_comparison():
    root = _repo_root()
    section = _slice13_section(root)
    flat = _norm(section)

    # Format schema fields, from AGENTS.md + samples + the one loader.
    for field in (
        "name",
        "description",
        "version",
        "author",
        "license",
        "platforms",
        "metadata.hermes.tags",
        "related_skills",
        "requires_toolsets",
        "prerequisites.commands",
        "environments",
        "supersedes",
        "upstream_skill",
    ):
        assert field in section, f"slice-13 schema field missing: {field}"
    assert "agent/skill_utils.py" in section
    assert "parse_frontmatter" in section
    assert "no explicit trigger field" in flat
    assert "no permission allowlist" in flat.lower() or (
        "declares no permission" in flat
    )
    assert "filesystem" in flat.lower()  # discovery, not a bundled index

    # Honest sampling limits.
    assert "12 of the 43" in flat
    assert "all 12 categories" in flat
    assert "not** read" in section or "were **not** read" in flat

    # Comparison against current Jumi skills.py surface.
    assert "jumi_runtime/skills.py" in section or "`skills.py`" in section
    assert "bangla_first" in section
    assert "MAX_SKILLS" in section
    assert "dropped by `as_dict()`" in section
    assert "no `skill.json` parser" in flat

    # Verdict vocabulary for each class.
    assert section.count("already covered") >= 2
    assert "pattern worth adapting" in section
    assert "conflict with Jumi gates" in section
    assert "content-only, not applicable" in section or (
        "content-only" in section
    )

    # Overall verdict + the ONE slice-14 recommendation.
    assert "**The Hermes `skills/` format does not justify vendoring or copying" in section
    assert "Slice-14 recommendation" in section
    assert "instructions" in section
    assert "smolagents 1.23.0" in section

    # Slice-12 approval verdicts unchanged elsewhere in the audit doc.
    assert "**No adaptation from Hermes `approval/` is justified.**" in _audit(root)


def test_inventory_slice13_record_matches_audit():
    root = _repo_root()
    record = _inventory_record(root)
    flat = _norm(record)

    assert SHA in record
    assert SLICE10_SHA in record
    assert "NOASSERTION" in record
    assert "388" in record and "300" in record and "43" in record
    assert "no vendoring" in flat.lower()
    assert "smolagents 1.23.0" in record
    assert "test_beast_slice13.py" in record
    # Scope header bumped to slice 16 HEAD ff06c73 by slice 17 (minimal
    # update: the scope line moved on; this test's guards are preserved).
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    assert "at commit `f57c664` (slice 52), updated" in inventory
    # Slice-12 pin/verdicts unchanged elsewhere in both docs.
    assert SHA in _audit(root) and SLICE10_SHA in _audit(root)


def test_no_vendored_hermes_skills_and_smolagents_only_reused_library():
    root = _repo_root()
    out = subprocess.run(
        ["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.splitlines()

    for path in out:
        low = path.lower()
        assert "hermes-agent" not in low and "nousresearch" not in low, path
        assert not low.startswith("skills/"), f"vendored Hermes skills path: {path}"
        assert "/skills/" not in low, f"vendored skill library path: {path}"
        assert not low.endswith("skill.md"), f"vendored SKILL.md: {path}"
        assert "index-cache" not in low, f"vendored index-cache: {path}"

    gradle = (
        root / "platform/android-voice/app/build.gradle.kts"
    ).read_text(encoding="utf-8")
    assert "smolagents==1.23.0" in gradle
    assert "hermes" not in gradle.lower()

    runtime = _android(root) / "python/jumi_runtime"
    for py in runtime.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        assert "hermes_agent" not in text and "nousresearch" not in text, py.name

    # Jumi's own skills record remains declarative-only (no loader).
    skills_py = (runtime / "skills.py").read_text(encoding="utf-8")
    assert "no code loading" in skills_py
    assert "MAX_SKILLS = 64" in skills_py


def test_slice11_en_exclusion_and_notices_intact():
    root = _repo_root()
    script = (
        root / "platform/android-voice/scripts/fetch_deps.sh"
    ).read_text(encoding="utf-8")
    assert "EN_BASE" not in script
    assert "INTENTIONALLY NOT FETCHED" in script  # slice-11 gate comment
    assert "asr/en" not in script

    notices_root = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    notices_asset = (
        _android(root) / "assets/third_party_notices.md"
    ).read_bytes()
    assert notices_root == notices_asset  # byte-identical, untouched by slice 13
    text = notices_root.decode("utf-8")
    assert "excluded from all CI APK builds" in text
    # Appendices intact: pip-22, platform-4, Bangla + KWS model texts.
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
