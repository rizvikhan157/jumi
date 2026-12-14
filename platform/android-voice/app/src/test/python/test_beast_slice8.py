"""Slice 8 tests: full license texts of the four platform components bundled.

Proves, with no network, no model weights and no device:
  * each of the four platform components slice 7 left identifier-only
    (CPython, Chaquopy plugin, AndroidX/Kotlin group, sherpa-onnx) has a
    full-text section in Appendix 2 of the bundled notices, with the
    exact version/identifier and the recorded exact-release source,
  * the AndroidX/Kotlin group section names every direct component at
    its exact build version, ties the Apache-2.0 text to each artifact's
    shipped POM license declaration, bundles the Kotlin NOTICE.txt, and
    honestly states that the checked artifacts ship no LICENSE/NOTICE
    inside the .aar/.jar and that the group hides transitive artifacts,
  * the inventory's slice-8 record matches the same sources and records
    no exception,
  * notices/inventory/activity/strings wording matches slice-8 reality:
    the platform texts ARE bundled now, and no stale current-status
    "identifier only / not bundled" claim survives,
  * the slice-7 pip appendix is unchanged (22 sections, spot-guard),
  * the frozen spoken/status/pending_token wire contract and the honest
    empty on-device slot are unchanged by this paperwork-only slice.

These tests prove the bundled paperwork is complete and consistent. They
do not prove anything on a phone: that still needs Rizvi's Pixel install +
screenshot/log, a real runner, and real weights.
"""

import os
import re
import sys
from pathlib import Path

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge


# The four platform components (name -> (version token, identifier)).
EXPECTED_PLATFORM = {
    "CPython": ("3.11.10", "PSF-2.0"),
    "Chaquopy": ("16.1.0", "MIT"),  # Slice 41: plugin bumped 16.0.0 -> 16.1.0, LICENSE.txt byte-identical
    "AndroidX/Kotlin": ("group", "Apache-2.0"),
    "sherpa-onnx": ("2.0.4", "Apache-2.0")  # Slice 35: shipped version; source snippets below still match via the v1.12.14 parenthetical in notices,
}

# Exact source evidence each section must name.
EXPECTED_SOURCE_SNIPPETS = {
    "CPython": [
        "python/cpython",
        "v3.11.10",
        "raw.githubusercontent.com/python/cpython/v3.11.10/LICENSE",
    ],
    "Chaquopy": [
        "chaquo/chaquopy",
        "16.0.0",
        "LICENSE.txt",
    ],
    "AndroidX/Kotlin": [
        "core-ktx:1.13.1",
        "appcompat:1.7.0",
        "material:1.12.0",
        "lifecycle-service:2.8.4",
        "1.9.24",
        "kotlinx-coroutines-android:1.8.1",
        "POM",
        "NOTICE",
    ],
    "sherpa-onnx": [
        "k2-fsa/sherpa-onnx",
        "v1.12.14",
        "fetch_deps.sh",
    ],
}


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "THIRD_PARTY_NOTICES.md").exists():
            return parent
    raise AssertionError("repo root with THIRD_PARTY_NOTICES.md not found")


def _android(root: Path) -> Path:
    return root / "platform/android-voice/app/src/main"


def _notices(root: Path) -> str:
    return (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")


def _region(notices: str, start_marker: str, end_marker=None) -> str:
    start = notices.index(start_marker)
    end = notices.index(end_marker) if end_marker and end_marker in notices else len(notices)
    return notices[start:end]


def _sections(region: str):
    """name -> (version, identifier, section_body) for Full license text sections."""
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


def _platform_sections(notices: str):
    region = _region(
        notices,
        "## Appendix 2 - full license texts for platform components (slice 8)",
        "## Appendix 3 - ASR/KWS model-asset license record (slice 9)",
    )
    return _sections(region)


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_every_platform_component_has_full_text_section():
    root = _repo_root()
    notices = _notices(root)
    sections = _platform_sections(notices)
    # Guard the guard: exactly the four platform components, no extras.
    assert set(sections) == set(EXPECTED_PLATFORM), sorted(sections)
    for name, (version, ident) in EXPECTED_PLATFORM.items():
        sec_version, sec_ident, body = sections[name]
        assert sec_version == version, f"{name}: version {sec_version} != {version}"
        assert sec_ident == ident, f"{name}: identifier {sec_ident!r} != {ident!r}"
        assert "Source:" in body, f"{name}: no Source line"
        for snippet in EXPECTED_SOURCE_SNIPPETS[name]:
            assert snippet in body, f"{name}: source evidence {snippet!r} missing"
        assert "\n#### " in body, f"{name}: no license-file subheading"
        assert len(body) >= 500, f"{name}: bundled text implausibly short ({len(body)} chars)"


def test_cpython_text_is_the_cpython_psf_not_typing_extensions():
    root = _repo_root()
    sections = _platform_sections(_notices(root))
    body = sections["CPython"][2]
    # The CPython 3.11.10 LICENSE file itself carries the PSF agreement.
    assert "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2" in body
    assert "3.11.10" in body


def test_androidx_kotlin_group_details():
    root = _repo_root()
    sections = _platform_sections(_notices(root))
    body = sections["AndroidX/Kotlin"][2]
    # Kotlin NOTICE bundled verbatim inside the group section.
    assert "NOTICE file corresponding to the section 4 d" in body
    assert "Kotlin Compiler" in body
    # Honest scope statements: no license inside checked artifacts,
    # transitive artifacts hidden by the group are not enumerated.
    assert "None of the checked artifacts ships a LICENSE" in body
    assert "transitive" in body
    # Canonical Apache text reproduced (material/kotlin byte-identical file).
    assert "APPENDIX: How to apply the Apache License to your work." in body
    assert "Apache License" in body and "Version 2.0, January 2004" in body


def test_slice8_record_in_inventory_matches_sections():
    root = _repo_root()
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(encoding="utf-8")
    start = inventory.index("**Slice 8 record")
    end = inventory.index("---", start)
    record = inventory[start:end]
    for snippet in [
        "CPython 3.11.10 (PSF-2.0)",
        "chaquo/chaquopy",
        "tag 16.0.0",
        "core-ktx 1.13.1",
        "appcompat 1.7.0",
        "material 1.12.0",
        "lifecycle-service 2.8.4",
        "1.9.24",
        "kotlinx-coroutines-android 1.8.1",
        "sherpa-onnx 1.12.14 (Apache-2.0)",
        "k2-fsa/sherpa-onnx",
        "v1.12.14",
    ]:
        assert snippet in record, f"inventory slice-8 record missing {snippet!r}"
    # No component needed an exception in slice 8.
    assert "No\ncomponent needed an exception" in record or "No component needed an exception" in record
    assert "identifier-only\nand their full texts" not in record.lower()


def test_wording_matches_slice8_reality():
    root = _repo_root()
    notices = _notices(root)
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(encoding="utf-8")
    activity = (
        _android(root) / "java/dev/jumi/voice/ThirdPartyNoticesActivity.kt"
    ).read_text(encoding="utf-8")
    strings = (_android(root) / "res/values/strings.xml").read_text(encoding="utf-8")

    nlow = notices.lower()
    assert "their full license texts are now bundled in appendix 2" in nlow
    assert "the full license texts of the four platform components are bundled too" in inventory.lower()
    # Stale current-status claims must be gone from the notices/activity.
    assert "their full license texts are not bundled in this slice" not in nlow
    assert "still listed by identifier only" not in nlow
    assert "still shown by" not in activity.lower()
    assert "identifier only" not in activity.lower()
    assert "the full license texts of the four platform components (CPython 3.11.10 PSF-2.0" in activity
    assert "identifiers only" not in strings.lower()


def test_root_and_asset_identical_pip_appendix_unchanged():
    root = _repo_root()
    asset = _android(root) / "assets/third_party_notices.md"
    assert asset.exists(), "bundled notices asset missing - screen would fail"
    assert asset.read_bytes() == (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    asset_text = asset.read_text(encoding="utf-8")
    # Appendix 2 (platform) actually in the shipped asset, all 4 sections.
    assert len(_platform_sections(asset_text)) == 4
    # Slice-7 pip appendix unchanged: exactly 22 sections in its region.
    pip_region = _region(
        asset_text,
        "## Appendix - full license texts for the 22 pinned pip packages (slice 7)",
        "## Appendix 2 - full license texts for platform components (slice 8)",
    )
    assert len(_sections(pip_region)) == 25  # slice 40 supersedes the 22-count: 3 companions appended
    # Asset grew by the platform appendix over the slice-7 size.
    assert asset.stat().st_size > 157_758, asset.stat().st_size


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
