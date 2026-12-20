"""Slice 11 tests: English whisper-small.en excluded from all CI APK builds.

Proves, with no network, no model weights and no device:
  * scripts/fetch_deps.sh no longer fetches the English whisper asset
    (no EN_BASE, no small.en download, no asr/en destination), while the
    Bangla and KWS fetches and the SHA-256 manifest verification remain,
  * no workflow or Gradle step re-adds the English assets (the lite
    job's old `rm -rf asr/en` step may stay as a harmless no-op),
  * ASSET_SHA256SUMS.txt carries no asr/en entries any more (9 entries:
    4 Bangla + 5 KWS) and matches what the script fetches,
  * the notices (root and byte-identical in-app asset) state the
    excluded-from-builds gate - not merely must-not-ship advice -
    while the Bangla CC-BY-SA-4.0 and KWS Apache-2.0 texts and the
    pip (22) and platform (4) appendices stay intact,
  * the inventory slice-11 record matches the re-check evidence and
    mechanism, and the slice-10 audit doc keeps its pinned SHAs and
    verdicts unchanged,
  * no model file is tracked by git,
  * the frozen spoken/status/pending_token wire contract and the
    honest empty on-device slot are unchanged.

These tests prove the build/record state, not phone behaviour: that
still needs Rizvi's Pixel install + screenshot/log. English ASR is
absent from CI builds until a verifiable license or an own licensed
conversion exists.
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

EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
APP3 = "## Appendix 3 - ASR/KWS model-asset license record (slice 9)"
APP2 = "## Appendix 2 - full license texts for platform components (slice 8)"
APP1 = "## Appendix - full license texts for the 22 pinned pip packages (slice 7)"


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "THIRD_PARTY_NOTICES.md").exists():
            return parent
    raise AssertionError("repo root with THIRD_PARTY_NOTICES.md not found")


def _android(root: Path) -> Path:
    return root / "platform/android-voice/app/src/main"


def _norm(text: str) -> str:
    return " ".join(text.split())


def _region(text: str, start_marker: str, end_marker=None) -> str:
    start = text.index(start_marker)
    end = text.index(end_marker) if end_marker and end_marker in text else len(text)
    return text[start:end]


def _sections(region: str):
    matches = list(
        re.finditer(
            r"^### Full license text: (\S+) (\S+) \((.*)\)$",
            region,
            flags=re.M,
        )
    )
    sections = {}
    for i, m in enumerate(matches):
        name, version, ident = m.group(1), m.group(2), m.group(3)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(region)
        assert name not in sections, f"duplicate full-text section for {name}"
        sections[name] = (version, ident, region[m.start():end])
    return sections


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_fetch_deps_no_longer_fetches_english_whisper():
    root = _repo_root()
    script = (
        root / "platform/android-voice/scripts/fetch_deps.sh"
    ).read_text(encoding="utf-8")

    # The English download is gone: no base URL, no fetched filenames,
    # no destination directory created for it.
    assert "EN_BASE" not in script, "slice 11: EN_BASE must be removed from fetch_deps.sh"
    assert "small.en-" not in script, "slice 11: script must not download small.en files"
    assert "asr/en" not in script, "slice 11: script must not write to asr/en"
    assert "sherpa-onnx-whisper-small.en" not in script
    # The dated gate comment explains why, and how the asset may return.
    assert "INTENTIONALLY NOT FETCHED" in script
    assert "2026-12-14" in script
    assert EN_REVISION in script

    # Bangla + KWS fetches and manifest verification remain intact.
    assert 'BN_BASE="https://huggingface.co/SayedShaun/bangla-zipformer-onnx/resolve/main"' in script
    assert "kws-zipformer-zh-en-3M-2025-12-20.tar.bz2" in script
    assert 'fetch "$BN_BASE/int8/$f.onnx"' in script
    assert "sha256sum -c" in script
    assert "ASSET_SHA256SUMS.txt" in script


def test_no_workflow_or_gradle_step_readds_english_assets():
    root = _repo_root()
    workflow = (root / ".github/workflows/android-build.yml").read_text(
        encoding="utf-8"
    )
    gradle = (
        root / "platform/android-voice/app/build.gradle.kts"
    ).read_text(encoding="utf-8")

    # No fetch URL for the English model anywhere in workflow/Gradle.
    for text, label in ((workflow, "workflow"), (gradle, "build.gradle.kts")):
        assert "EN_BASE" not in text, f"{label} must not reference EN_BASE"
        assert "small.en-" not in text, f"{label} must not fetch small.en files"
        assert "sherpa-onnx-whisper-small.en" not in text or label == "workflow", label

    # Both APK jobs still go through fetch_deps.sh (now EN-free), and
    # the lite job's delete step remains as a harmless no-op.
    assert workflow.count("./scripts/fetch_deps.sh") >= 2
    assert "rm -rf app/src/main/assets/asr/en" in workflow
    # This test file is wired into CI exactly like prior slices.
    assert "test_beast_slice11.py" in _discovered_test_names()


def test_manifest_matches_script_reality_no_english_entries():
    root = _repo_root()
    manifest = (
        root / "platform/android-voice/ASSET_SHA256SUMS.txt"
    ).read_text(encoding="utf-8")
    entries = [l for l in manifest.splitlines() if l.strip()]
    assert len(entries) == 9, f"expected 9 manifest entries, got {len(entries)}"
    assert "asr/en/" not in manifest, "slice 11: manifest must carry no English entries"
    for dest in [
        "asr/bn/encoder.onnx",
        "asr/bn/decoder.onnx",
        "asr/bn/joiner.onnx",
        "asr/bn/tokens.txt",
        "kws/encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx",
        "kws/tokens.txt",
        "kws/keywords.txt",
    ]:
        assert dest in manifest, f"manifest missing {dest}"


def test_notices_state_excluded_gate_texts_intact():
    root = _repo_root()
    notices = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    asset = _android(root) / "assets/third_party_notices.md"
    assert asset.exists(), "bundled notices asset missing - screen would fail"
    assert asset.read_bytes() == (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    flat = _norm(notices)

    # EN gate wording = excluded from builds, not merely advice.
    app3 = _region(notices, APP3)
    en = _region(app3, "### English ASR asset", "### KWS wake-word asset")
    en_flat = _norm(en)
    assert "excluded from all CI APK builds" in flat
    assert "no CI APK contains the English assets" in flat
    assert "no CI-produced APK (full debug or lite) contains it" in en_flat
    assert "must not be re-added until a verifiable license" in en_flat
    assert "own licensed conversion" in en_flat
    assert EN_REVISION in en
    # Slice-9 exception honesty preserved; still no bundled EN text.
    assert "Unresolved exception" in en
    assert "no license text is bundled for this asset" in en
    assert "must not ship in a public APK until its license is resolved" in en_flat
    assert "#### " not in en, "EN section must not bundle a license text"
    assert "does **not** assume" in en
    # Inclusion wording matches slice-11 reality, stale claim gone.
    assert "full debug APK contains Bangla + KWS only" in notices
    assert "lite APK contains Bangla + KWS only" in notices
    assert "full debug APK contains the Bangla, English and KWS assets" not in notices

    # BN + KWS bundled texts intact.
    bn = _region(app3, "### Bangla ASR asset", "### English ASR asset")
    assert "Attribution-ShareAlike 4.0 International" in bn
    assert "28a9529c7d0bb4dc51f4bf5c116a3d16ef247a052f7591466768ddf563fd1cf5" in bn
    assert len(bn) > 20_000, f"BN bundled text implausibly short ({len(bn)})"
    kws = _region(app3, "### KWS wake-word asset")
    assert "Apache License" in kws and "Version 2.0, January 2004" in kws
    assert "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30" in kws
    assert len(kws) > 11_000, f"KWS bundled text implausibly short ({len(kws)})"

    # Pip (22) and platform (4) appendices intact in the shipped asset.
    asset_text = asset.read_text(encoding="utf-8")
    pip_region = _region(asset_text, APP1, APP2)
    assert len(_sections(pip_region)) == 29  # slice 64 supersedes slice-40 25-count: +4 cryptography closure sections
    platform_region = _region(asset_text, APP2, APP3)
    assert len(_sections(platform_region)) == 4

    # Activity KDoc states the slice-11 exclusion, keeping prior truths.
    activity = (
        _android(root) / "java/dev/jumi/voice/ThirdPartyNoticesActivity.kt"
    ).read_text(encoding="utf-8")
    assert "excluded from all CI APK builds" in activity
    assert "whisper-small.en asset has no license stated" in activity
    assert "unverified exception that must not ship in a public APK" in activity


def test_inventory_slice11_record_and_audit_unchanged():
    root = _repo_root()
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    _rs = inventory.index("**Slice 11 record")
    record = inventory[_rs:inventory.index("\n---\n", _rs)]
    flat_rec = _norm(record)
    # Re-check evidence.
    assert EN_REVISION in record
    assert "cardData" in record and "null" in record
    assert "README.md" in record and "LICENSE" in record and "404" in record
    assert "small.en-encoder.int8.onnx" in record
    # Mechanism + consequence.
    assert "fetch_deps.sh" in record and "ASSET_SHA256SUMS.txt" in record
    assert "12 -> 9" in record
    assert "CI-produced" in record and "contains the English assets any more" in flat_rec
    assert "JumiAsr.load" in record and "falls back to the Bangla model" in flat_rec
    assert "own licensed" in record
    assert "not a device claim" in flat_rec
    # Living sections state the excluded reality, gate phrase preserved.
    flat_inv = _norm(inventory)
    assert "must not ship in a public APK until resolved" in flat_inv
    assert "excluded from all CI APK builds since slice 11" in flat_inv
    assert "full debug APK: Bangla + English + KWS" not in inventory

    # Slice-10 audit doc: pinned SHAs, licenses and verdicts unchanged.
    audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text(
        encoding="utf-8"
    )
    flat = _norm(audit)
    for sha in [
        "b12615d9a6c6962bc055b3de92dc1a5b65e8155d",
        "1d87327f74b72c7d976b35a80071b09a7f3e9e18",
        "b87aff279222ebf269f228651120043023c749bf",
    ]:
        assert sha in audit, f"audit missing pinned SHA {sha}"
    assert "pattern-only" in flat and "incompatible" in flat
    assert "NOASSERTION" in audit
    assert "must not ship in a public APK until resolved" in flat
    assert "Slice 11 later enforced this gate in the build" in flat


def test_no_model_files_tracked_by_git():
    root = _repo_root()
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert out, "git ls-files returned nothing"
    for path in out:
        assert not path.endswith(".onnx"), f"model file tracked: {path}"
        assert "app/src/main/assets/asr/" not in path, f"ASR asset tracked: {path}"
        assert "app/src/main/assets/kws/" not in path, f"KWS asset tracked: {path}"
        assert not path.endswith(".tar.bz2"), f"model tarball tracked: {path}"
    tracked_assets = [p for p in out if "app/src/main/assets/" in p]
    assert tracked_assets == [
        "platform/android-voice/app/src/main/assets/third_party_notices.md"
    ], tracked_assets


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
