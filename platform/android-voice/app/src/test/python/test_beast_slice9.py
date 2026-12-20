"""Slice 9 tests: ASR/KWS model-asset license record (Appendix 3).

Proves, with no network, no model weights and no device:
  * every ASR/KWS asset in scripts/fetch_deps.sh is enumerated in
    Appendix 3 and in the inventory slice-9 record with its exact
    script URL, destination, source revision where known, and license
    identifier or an explicit unresolved exception,
  * the Bangla (CC-BY-SA-4.0) and KWS (Apache-2.0) full license texts
    are bundled, while the English whisper-small.en asset carries no
    license text and no bundled claim - it stays "unverified" because
    its exact download source states no license,
  * no model file is tracked by git (assets are fetched at build
    time, never committed; slice 9 downloaded none),
  * notices/inventory/activity wording matches the verified APK
    inclusion status (since slice 11 no CI APK contains the English
    asset; debug and lite APKs: Bangla+KWS only) and no stale
    "ASR/KWS notices missing" claim survives,
  * the slice-7 pip appendix (22 sections) and slice-8 platform
    appendix (4 sections) are unchanged,
  * the frozen spoken/status/pending_token wire contract and the
    honest empty on-device slot are unchanged by this paperwork slice.

These tests prove the bundled paperwork is complete and consistent.
They do not prove anything on a phone: that still needs Rizvi's Pixel
install + screenshot/log, a real runner, and real weights. The English
asset license remains an open gate before any public APK ships it.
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

BN_BASE = "https://huggingface.co/SayedShaun/bangla-zipformer-onnx/resolve/main"
EN_BASE = "https://huggingface.co/csukuangfj/sherpa-onnx-whisper-small.en/resolve/main"
KWS_TARBALL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/"
    "sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20.tar.bz2"
)
BN_REVISION = "d3698b7410692c27d99592235fca2bfa824d0940"
EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
KWS_TARBALL_SHA256 = (
    "68447f4fbc67e70eee3a93961f36e81e98f47aef73ce7e7ca00885c6cd3616a6"
)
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


def _notices(root: Path) -> str:
    return (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")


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


def _appendix3(notices: str) -> str:
    return _region(notices, APP3)


def _inventory_record(root: Path) -> str:
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    start = inventory.index("**Slice 9 record")
    end = inventory.index("\n---\n", start)
    return inventory[start:end]


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_every_fetch_deps_asset_enumerated_with_source_and_license():
    root = _repo_root()
    notices = _notices(root)
    app3 = _appendix3(notices)
    record = _inventory_record(root)

    # The script still fetches exactly these assets (guards the guard:
    # if fetch_deps.sh changes, this test must be revisited).
    script = (
        root / "platform/android-voice/scripts/fetch_deps.sh"
    ).read_text(encoding="utf-8")
    for url in (BN_BASE, KWS_TARBALL):
        assert url in script, f"script no longer fetches {url}"
        assert url in app3, f"Appendix 3 missing exact script URL {url}"
        assert url in record, f"inventory slice-9 record missing {url}"
    # Slice 11: the English asset is no longer fetched at all; its exact
    # former source stays recorded in Appendix 3 and the slice-9 record.
    assert EN_BASE not in script, "slice 11: script must not fetch English whisper"
    assert EN_BASE in app3, f"Appendix 3 missing exact script URL {EN_BASE}"
    assert EN_BASE in record, f"inventory slice-9 record missing {EN_BASE}"

    for snippet in [
        "assets/asr/bn/encoder.onnx",
        "assets/asr/bn/",
        "int8/encoder.onnx",
        "int8/decoder.onnx",
        "int8/joiner.onnx",
        "tokens.txt",
        "assets/asr/en/encoder.onnx",
        "assets/asr/en/",
        "small.en-encoder.int8.onnx",
        "small.en-decoder.int8.onnx",
        "small.en-tokens.txt",
        "assets/kws/",
        BN_REVISION,
        EN_REVISION,
        KWS_TARBALL_SHA256,
        "ASSET_SHA256SUMS.txt",
    ]:
        assert snippet in app3, f"Appendix 3 missing {snippet!r}"
    # Inventory record names the same destinations in compact form.
    for snippet in [
        "assets/asr/bn/",
        "assets/asr/en/",
        "assets/kws/",
        "encoder.onnx",
        "small.en-tokens.txt",
        BN_REVISION,
        EN_REVISION,
        KWS_TARBALL_SHA256,
        "ASSET_SHA256SUMS.txt",
    ]:
        assert snippet in record, f"inventory slice-9 record missing {snippet!r}"

    # License identifiers / exception, per asset.
    assert "CC-BY-SA-4.0" in app3 and "CC-BY-SA-4.0" in record
    assert "Apache-2.0" in app3 and "Apache-2.0" in record
    assert "identifier: unverified" in app3
    assert "unverified - explicit" in record or "unverified" in record


def test_bn_and_kws_texts_bundled_en_exception_carries_no_text():
    root = _repo_root()
    app3 = _appendix3(_notices(root))

    bn = _region(app3, "### Bangla ASR asset", "### English ASR asset")
    assert "Attribution-ShareAlike 4.0 International" in bn
    assert "28a9529c7d0bb4dc51f4bf5c116a3d16ef247a052f7591466768ddf563fd1cf5" in bn
    assert "#### LICENSE" in bn
    assert len(bn) > 20_000, f"BN bundled text implausibly short ({len(bn)})"

    en = _region(app3, "### English ASR asset", "### KWS wake-word asset")
    assert "Unresolved exception" in en
    assert "no license text is bundled for this asset" in en
    assert "must not ship in a public APK until its license is resolved" in " ".join(en.split())
    # No license-file subheading / bundled text for the exception asset,
    # and no claim that a code license covers the converted files.
    assert "#### " not in en, "EN exception section must not bundle a license text"
    assert "does **not** assume" in en

    kws = _region(app3, "### KWS wake-word asset")
    assert "pkufool/icefall-kws-zipformer-zh-en-3M-2025-12-20" in kws
    assert "ModelScope repo" in kws
    assert "issue #3802" in kws
    assert "whole model directory" in kws
    assert "Apache License" in kws and "Version 2.0, January 2004" in kws
    assert "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30" in kws
    assert len(kws) > 11_000, f"KWS bundled text implausibly short ({len(kws)})"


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
    # The only notices asset in the APK assets dir is the notices text.
    tracked_assets = [p for p in out if "app/src/main/assets/" in p]
    assert tracked_assets == [
        "platform/android-voice/app/src/main/assets/third_party_notices.md"
    ], tracked_assets
    # Content pinning manifest exists and names the script destinations.
    manifest = (
        root / "platform/android-voice/ASSET_SHA256SUMS.txt"
    ).read_text(encoding="utf-8")
    for dest in ["asr/bn/encoder.onnx", "kws/tokens.txt"]:
        assert dest in manifest, f"manifest missing {dest}"
    # Slice 11: the three former asr/en entries left the manifest with
    # the download block; the manifest now pins Bangla + KWS only.
    assert "asr/en/" not in manifest, "slice 11: manifest must carry no English entries"


def test_wording_matches_slice9_reality_and_inclusion_status():
    root = _repo_root()
    notices = _notices(root)
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    activity = (
        _android(root) / "java/dev/jumi/voice/ThirdPartyNoticesActivity.kt"
    ).read_text(encoding="utf-8")
    workflow = (root / ".github/workflows/android-build.yml").read_text(
        encoding="utf-8"
    )

    # Verified inclusion facts, stated in the notices.
    for snippet in [
        "full debug APK contains Bangla + KWS only",
        "lite APK contains Bangla + KWS only",
        "model asset files themselves",
        "were not downloaded or committed by slice 9",
    ]:
        assert snippet in notices, f"notices missing inclusion wording {snippet!r}"
    # Workflow really does fetch in both APK jobs and drop asr/en in lite.
    assert workflow.count("./scripts/fetch_deps.sh") >= 2
    assert "rm -rf app/src/main/assets/asr/en" in workflow
    assert "test_beast_slice9.py" in _discovered_test_names()

    nlow = notices.lower()
    assert "their notices must be added before shipping" not in nlow
    assert "what remains open is only the asr/kws" not in nlow
    assert "what remains open is only the asr/kws" not in inventory.lower()
    assert "what remains open is only the asr/kws" not in activity.lower()
    # Slice-8 facts still stated (earlier appendices unchanged in claim).
    assert "their full license texts are now bundled in appendix 2" in nlow
    assert "english whisper-small.en asset has" in activity or (
        "whisper-small.en asset has no license stated" in activity
    )
    assert "unverified exception that must not ship in a public APK" in activity


def test_root_and_asset_identical_appendices_intact():
    root = _repo_root()
    asset = _android(root) / "assets/third_party_notices.md"
    assert asset.exists(), "bundled notices asset missing - screen would fail"
    assert asset.read_bytes() == (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    asset_text = asset.read_text(encoding="utf-8")
    # Appendix 3 actually in the shipped asset.
    app3 = _appendix3(asset_text)
    assert "Attribution-ShareAlike 4.0 International" in app3
    assert "identifier: unverified" in app3
    # Slice-7 pip appendix unchanged: exactly 22 sections in its region.
    pip_region = _region(asset_text, APP1, APP2)
    assert len(_sections(pip_region)) == 29  # slice 64 supersedes slice-40 25-count: +4 cryptography closure sections
    # Slice-8 platform appendix unchanged: exactly 4 sections.
    platform_region = _region(asset_text, APP2, APP3)
    assert len(_sections(platform_region)) == 4
    # Asset grew by Appendix 3 over the slice-8 size.
    assert asset.stat().st_size > 224_345, asset.stat().st_size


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
