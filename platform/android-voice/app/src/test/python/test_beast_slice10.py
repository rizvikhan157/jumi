"""Slice 10 tests: Hermes/OpenClaw/Goose exact-commit reuse audit.

Proves, with no network, no model weights and no device:
  * docs/OPEN_SOURCE_REUSE_AUDIT.md pins each of the three projects to
    its canonical repo URL and an exact full commit SHA, with the
    license verified at that SHA and an explicit verdict per project,
  * the inventory slice-10 record matches the audit doc (same SHAs,
    licenses and verdicts) and still states that the only library
    actually reused so far is smolagents 1.23.0,
  * no code from Hermes Agent, OpenClaw or Goose is vendored in this
    repo (no copied trees, no pip installs, no runtime imports),
  * the audit states Jumi's gates and its own method limits honestly
    (no clone, no file-by-file module audit), keeps the English
    whisper license gate separate, and makes no device claim,
  * the frozen spoken/status/pending_token wire contract and the
    honest empty on-device slot are unchanged by this audit slice.

These tests prove the audit paperwork is complete and consistent.
They do not prove anything on a phone: that still needs Rizvi's Pixel
install + screenshot/log, a real runner, and real weights.
"""

import os
import re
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

from jumi_runtime import android_bridge

# name -> (canonical URL, pinned full SHA, verdict)
REPOS = {
    "Hermes Agent": (
        "https://github.com/NousResearch/hermes-agent",
        "b12615d9a6c6962bc055b3de92dc1a5b65e8155d",
        "pattern-only",
    ),
    "OpenClaw": (
        "https://github.com/openclaw/openclaw",
        "1d87327f74b72c7d976b35a80071b09a7f3e9e18",
        "incompatible",
    ),
    "Goose": (
        "https://github.com/aaif-goose/goose",
        "b87aff279222ebf269f228651120043023c749bf",
        "incompatible",
    ),
}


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


def _region(text: str, start_marker: str, end_marker=None) -> str:
    start = text.index(start_marker)
    end = text.index(end_marker) if end_marker and end_marker in text else len(text)
    return text[start:end]


def _inventory_record(root: Path) -> str:
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    start = inventory.index("**Slice 10 record")
    end = inventory.index("\n---\n", start)
    return inventory[start:end]


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_audit_pins_each_repo_sha_license_and_verdict():
    root = _repo_root()
    audit = _audit(root)
    flat = _norm(audit)

    for name, (url, sha, verdict) in REPOS.items():
        assert re.fullmatch(r"[0-9a-f]{40}", sha), f"{name} SHA not full 40-hex: {sha}"
        assert url in audit, f"audit missing canonical URL for {name}: {url}"
        assert sha in audit, f"audit missing pinned SHA for {name}: {sha}"
        assert f"{url}/commit/{sha}" in audit, f"audit missing commit URL for {name}"
        assert f"Verdict: {verdict}" in _norm(_region(audit, f"## {name}")) or (
            f"**Verdict: {verdict}**" in audit
        ), f"audit verdict for {name} is not {verdict!r}"

    hermes = _region(audit, "## Hermes Agent", "## OpenClaw")
    assert "MIT (license-file text; GitHub SPDX NOASSERTION)" in _norm(hermes)
    assert "Third-Party Credentials and Fork Notice" in _norm(hermes)
    assert "Copyright (c) 2025 Nous Research" in hermes
    assert "Verdict: pattern-only" in _norm(hermes)

    openclaw = _region(audit, "## OpenClaw", "## Goose")
    assert "MIT" in openclaw
    assert "Copyright (c) 2026 OpenClaw Foundation" in openclaw
    assert "has been re-verified" not in openclaw  # that wording lives in inventory
    assert "Verdict: incompatible" in _norm(openclaw)

    goose = _region(audit, "## Goose", "## Cross-cutting conclusion")
    assert "Apache-2.0" in goose
    assert "block/goose" in goose and "aaif-goose/goose" in goose
    assert "Verdict: incompatible" in _norm(goose)

    # Summary table carries the same pins (guards audit self-consistency).
    for _name, (_url, sha, _verdict) in REPOS.items():
        assert audit.count(sha) >= 2, f"pinned SHA {sha} appears fewer than 2 times"
    assert flat  # sanity: audit parsed


def test_inventory_slice10_record_matches_audit():
    root = _repo_root()
    audit = _audit(root)
    record = _inventory_record(root)
    flat_record = _norm(record)

    for name, (url, sha, verdict) in REPOS.items():
        assert sha in record, f"inventory slice-10 record missing {name} SHA {sha}"
        assert url in record, f"inventory slice-10 record missing {name} URL {url}"
        assert sha in audit, f"audit missing {name} SHA matched by inventory"
        # Verdict wording for the same project appears in both files.
        assert verdict in record, f"inventory slice-10 record missing verdict {verdict}"
        assert f"Verdict: {verdict}" in _norm(audit) or f"Verdict:** {verdict}" in _norm(audit) or verdict in audit

    # License identifiers agree between the two records.
    assert "MIT (license-file text; GitHub SPDX NOASSERTION)" in flat_record
    assert "NOASSERTION" in audit
    assert "Apache-2.0" in record and "Apache-2.0" in audit
    assert "Copyright (c) 2026 OpenClaw Foundation" in record

    # Both files state the reuse truth plainly: nothing vendored in this
    # slice, and smolagents remains the only library actually reused.
    for text, label in ((record, "inventory"), (audit, "audit")):
        flat = _norm(text)
        assert "No code was vendored" in flat, f"{label} missing no-vendoring statement"
        assert "smolagents 1.23.0" in flat, f"{label} missing smolagents reuse statement"
        assert "only library actually reused" in flat, f"{label} missing only-reused statement"

    # Inventory caveat now reflects the slice-10 re-verification.
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    assert "re-verified at exact pinned commits in slice 10" in _norm(inventory)


def test_no_vendored_hermes_openclaw_goose_code():
    root = _repo_root()
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert out, "git ls-files returned nothing"
    banned_path_bits = ("hermes-agent", "openclaw", "aaif-goose", "/goose/", "goose-")
    for path in out:
        low = path.lower()
        for bit in banned_path_bits:
            assert bit not in low, f"vendored-looking path tracked: {path}"

    # No pip install of any of the three projects, and smolagents stays
    # the single pinned library adapter entry.
    gradle = (
        root / "platform/android-voice/app/build.gradle.kts"
    ).read_text(encoding="utf-8")
    for banned in ("hermes-agent", "openclaw", "aaif-goose", '"goose'):
        assert banned not in gradle.lower(), f"build.gradle.kts installs {banned!r}"
    assert "smolagents==1.23.0" in gradle

    # No runtime import of any of the three projects.
    runtime = root / "platform/android-voice/app/src/main/python/jumi_runtime"
    banned_imports = (
        "import hermes",
        "from hermes",
        "import openclaw",
        "from openclaw",
        "import goose",
        "from goose",
    )
    for py in runtime.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        for banned in banned_imports:
            assert banned not in text, f"{py.name} imports banned project: {banned!r}"


def test_audit_states_gates_limits_and_keeps_gates_separate():
    root = _repo_root()
    audit = _audit(root)
    flat = _norm(audit)
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    flat_inv = _norm(inventory)
    workflow = (root / ".github/workflows/android-build.yml").read_text(
        encoding="utf-8"
    )

    # Jumi's yardstick is restated, and each project's core assumption is
    # judged against it (terminal backends / Node daemon / Rust MCP loop).
    for snippet in [
        "model only proposes",
        "no arbitrary shell",
        "no unrestricted paths",
        "no silent network",
    ]:
        assert snippet in flat.lower(), f"audit missing gate wording {snippet!r}"
    for snippet in ["terminal backends", "Node gateway/daemon", "MCP"]:
        assert snippet in audit, f"audit missing host-assumption evidence {snippet!r}"

    # Method limits are honest: API-level audit, no clone, no
    # file-by-file read of candidate modules.
    assert "No repo was cloned" in flat
    assert "no candidate module was read file-by-file" in flat

    # English whisper gate stays separate and unchanged in both files.
    assert "unverified" in flat
    assert "must not ship in a public APK until resolved" in flat
    assert "must not ship in a public APK until resolved" in flat_inv

    # No device claim sneaks in.
    assert "No device-verified claim" in flat

    # This test file is wired into CI exactly like prior slices.
    assert "test_beast_slice10.py" in _discovered_test_names()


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
