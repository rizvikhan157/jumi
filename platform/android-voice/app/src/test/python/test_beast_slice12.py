"""Slice 12 tests: Hermes approval/ module file-level reuse audit.

Proves, with no network, no model weights and no device:
  * docs/OPEN_SOURCE_REUSE_AUDIT.md slice-12 section pins Hermes main
    HEAD at the fresh full SHA, re-verifies the LICENSE at that exact
    SHA (MIT text + Fork Notice, SPDX NOASSERTION persists), names the
    chosen module (approval/) with rationale, defers skills/
    explicitly, carries a per-file verdict for every approval/ file,
    compares against Jumi's policy/security gate code, and concludes
    honestly that no adaptation is justified (no slice-13 adaptation),
  * the inventory slice-12 record matches (same SHA, module, verdict),
  * no Hermes code is vendored in this repo (no copied paths, no pip
    installs, no runtime imports); smolagents 1.23.0 is still the only
    library actually reused,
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

APPROVAL_FILES = [
    "approval/__init__.py",
    "approval/clarify_batch.py",
    "approval/clarify_gateway.py",
    "approval/context.py",
    "approval/detection/__init__.py",
    "approval/detection/ansi_c.py",
    "approval/detection/applescript.py",
    "approval/detection/config_set.py",
    "approval/detection/deny_projection.py",
    "approval/detection/env_split.py",
    "approval/detection/fetch_exec.py",
    "approval/detection/git_options.py",
    "approval/detection/grep_spans.py",
    "approval/detection/hermes_store.py",
    "approval/detection/home_fold.py",
    "approval/detection/parser_budget.py",
    "approval/detection/patterns.py",
    "approval/detection/pipe_launchers.py",
    "approval/detection/quoted_args.py",
    "approval/detection/quoted_newlines.py",
    "approval/detection/remote_vcs.py",
    "approval/detection/self_repo_guard.py",
    "approval/detection/shell_heredoc.py",
    "approval/detection/shell_tokens.py",
    "approval/detection/sudo_stdin.py",
    "approval/detection/variation_selectors.py",
    "approval/detection/windows_hardline.py",
    "approval/detection/wmic.py",
    "approval/detection/wrappers.py",
    "approval/floors.py",
    "approval/gate.py",
    "approval/gateway_wait.py",
    "approval/human_input_hooks.py",
    "approval/human_wait.py",
    "approval/notify_lease.py",
    "approval/prompt.py",
    "approval/provenance.py",
    "approval/slash_confirm.py",
    "approval/smart.py",
    "approval/threat_patterns.py",
    "approval/write_approval.py",
    "approval/yolo.py",
]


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


def _slice12_section(root: Path) -> str:
    audit = _audit(root)
    start = audit.index("## Slice 12")
    return audit[start:]


def _inventory_record(root: Path) -> str:
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    start = inventory.index("**Slice 12 record")
    end = inventory.index("\n---\n", start)
    return inventory[start:end]


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_audit_slice12_pin_license_and_module_choice():
    root = _repo_root()
    section = _slice12_section(root)
    flat = _norm(section)

    assert SHA in section
    assert SLICE10_SHA in section  # delta vs slice-10 pin stated
    assert f"https://github.com/NousResearch/hermes-agent/commit/{SHA}" in section
    assert "2026-12-13T19:10:44Z" in section
    # License re-verified at the exact SHA; NOASSERTION caveat persists.
    assert f"?ref={SHA}" in section
    assert "NOASSERTION" in section
    assert "Third-Party Credentials and Fork Notice" in section
    assert "1540 bytes" in section
    # Chosen module + rationale; skills/ explicitly deferred.
    assert "Chosen: **`approval/`**" in section
    assert "42 files" in section
    assert "`skills/`** was **not** audited" in section or "skills/` is explicitly deferred" in _norm(
        _inventory_record(root)
    )


def test_audit_slice12_per_file_verdicts_and_jumi_comparison():
    root = _repo_root()
    section = _slice12_section(root)

    for name in APPROVAL_FILES:
        assert name in section, f"slice-12 audit missing per-file row: {name}"
    assert len(APPROVAL_FILES) == 42

    # Verdict vocabulary present for each class.
    assert section.count("inseparable") >= 20
    assert "shell-only pattern" in section
    assert "**duplicate**" in section
    # Honest sampling limits stated.
    assert "was **not**" in section and "cloned" in section
    assert "not** read line-by-line in full" in section

    # Explicit comparison against current Jumi gate code surfaces.
    assert "policy.py" in section and "ToolPolicyTable" in section
    assert "security.py" in section and "Allowlist" in section
    assert "execution.py" in section and "VerifiedExecutor" in section
    assert "redact()" in section

    # Overall verdict + the ONE slice-13 recommendation (honest none).
    assert "**No adaptation from Hermes `approval/` is justified.**" in section
    assert "Slice-13 recommendation" in section
    assert "Honestly none" in section
    assert "smolagents 1.23.0" in section


def test_inventory_slice12_record_matches_audit():
    root = _repo_root()
    record = _inventory_record(root)

    assert SHA in record
    assert SLICE10_SHA in record
    assert "`approval/`" in record
    assert "NOASSERTION" in record
    assert "no adaptation justified" in _norm(record).lower() or (
        "No adaptation" in record
    )
    assert "smolagents 1.23.0" in record
    assert "test_beast_slice12.py" in record
    # Slice-10 pins/verdicts unchanged elsewhere in both docs.
    audit = _audit(root)
    assert SLICE10_SHA in audit and "1d87327f74b72c7d976b35a80071b09a7f3e9e18" in audit


def test_no_vendored_hermes_code_and_smolagents_only_reused_library():
    root = _repo_root()
    out = subprocess.run(
        ["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.splitlines()

    for path in out:
        low = path.lower()
        assert "hermes-agent" not in low and "nousresearch" not in low, path
        assert not low.startswith("approval/"), f"vendored Hermes approval path: {path}"
        assert "/approval/" not in low and "detection/patterns" not in low, path

    gradle = (
        root / "platform/android-voice/app/build.gradle.kts"
    ).read_text(encoding="utf-8")
    assert "smolagents==1.23.0" in gradle
    assert "hermes" not in gradle.lower()

    runtime = _android(root) / "python/jumi_runtime"
    for py in runtime.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        assert "hermes_agent" not in text and "nousresearch" not in text, py.name


def test_slice11_en_exclusion_and_notices_intact():
    root = _repo_root()
    script = (
        root / "platform/android-voice/scripts/fetch_deps.sh"
    ).read_text(encoding="utf-8")
    assert "EN_BASE" not in script
    assert "INTENTIONALLY NOT FETCHED" in script  # slice-11 gate comment; comment may name small.en
    assert "asr/en" not in script

    notices_root = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    notices_asset = (
        _android(root) / "assets/third_party_notices.md"
    ).read_bytes()
    assert notices_root == notices_asset  # byte-identical, untouched by slice 12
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
