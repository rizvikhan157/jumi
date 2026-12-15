"""Slice 7 tests: full license texts of the 22 pinned pip packages bundled.

Proves, with no network, no model weights and no device:
  * every pinned pip package has a full-text section in the bundled notices
    (the appendix to THIRD_PARTY_NOTICES.md, copied byte-identical into the
    APK asset the ThirdPartyNoticesActivity shows) - no package is left as
    an exception, and each section names its PyPI wheel source,
  * each section's license identifier matches the slice-4 verified
    identifier recorded for that package, and the inventory's slice-7
    record lists the same package==version from the same wheel,
  * the requests NOTICE file shipped in its pinned wheel is bundled in
    the requests section,
  * notices/inventory/activity/strings wording matches slice-8 reality:
    the pip texts ARE bundled (slice 7) and the platform-component
    texts ARE bundled too in Appendix 2 (slice 8), and no stale
    current-status "identifier only" claim survives,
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


# The slice-6 pin table (package -> exact version), re-used here so a pin
# change cannot silently desync the bundled-texts guard.
EXPECTED_PINS = {
    "smolagents": "1.23.0",
    "pillow": "11.0.0",
    "pyyaml": "6.0.3",
    "rich": "15.0.0",
    "jinja2": "3.1.6",
    "requests": "2.34.2",
    "huggingface_hub": "2.7.0",
    "certifi": "2026.11.20",
    "charset_normalizer": "3.5.3",
    "colorama": "0.4.6",
    "filelock": "4.5.3",
    "fsspec": "2026.9.0",
    "idna": "3.22",
    "markdown-it-py": "4.3.0",
    "markupsafe": "3.0.3",
    "mdurl": "0.1.2",
    "packaging": "26.4",
    "pygments": "2.21.0",
    "python-dotenv": "1.2.4",
    "tqdm": "4.70.1",
    "typing-extensions": "4.16.0",
    "urllib3": "2.8.0",
}

# The slice-4 verified license identifier for each pinned package. Each
# appendix section heading must carry exactly this identifier.
EXPECTED_IDENTS = {
    "smolagents": "Apache-2.0",
    "pillow": "MIT-CMU",
    "pyyaml": "MIT",
    "rich": "MIT",
    "jinja2": "BSD-3-Clause",
    "requests": "Apache-2.0",
    "huggingface_hub": "Apache-2.0",
    "certifi": "MPL-2.0",
    "charset_normalizer": "MIT",
    "colorama": "BSD",
    "filelock": "MIT",
    "fsspec": "BSD-3-Clause",
    "idna": "BSD-3-Clause",
    "markdown-it-py": "MIT",
    "markupsafe": "BSD-3-Clause",
    "mdurl": "MIT",
    "packaging": "Apache-2.0 OR BSD-2-Clause",
    "pygments": "BSD-2-Clause",
    "python-dotenv": "BSD-3-Clause",
    "tqdm": "MPL-2.0 AND MIT",
    "typing-extensions": "PSF-2.0",
    "urllib3": "MIT",
}

# Slice 40 companions appended to the slice-7 appendix (verbatim from the
# verified Chaquopy-index wheels, not PyPI); the slice-7 record below stays
# historical, so these live outside EXPECTED_PINS/EXPECTED_IDENTS.
COMPANION_PINS = {
    "chaquopy-libjpeg": "1.5.3",
    "chaquopy-freetype": "2.9.1",
    "chaquopy-libyaml": "0.2.5",
}
COMPANION_IDENTS = {
    "chaquopy-libjpeg": "IJG + Modified BSD + zlib",
    "chaquopy-freetype": "FTL",
    "chaquopy-libyaml": "MIT-style",
}

# Slice 64 encryption closure appended to the slice-7 appendix (verbatim
# from the verified wheels named in each section; pycparser is PyPI,
# the rest are Chaquopy-index direct URLs); outside EXPECTED_*/COMPANION_*.
CRYPTO_PINS = {
    "cryptography": "42.0.8",
    "cffi": "1.17.1",
    "chaquopy-libffi": "3.3",
    "pycparser": "2.22",
}
CRYPTO_IDENTS = {
    "cryptography": "Apache-2.0 OR BSD-3-Clause",
    "cffi": "MIT",
    "chaquopy-libffi": "MIT",
    "pycparser": "BSD-3-Clause",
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


def _sections(notices: str):
    """name -> (version, identifier, section_body) from the slice-7 appendix.

    Scoped to the slice-7 appendix region only: slice 8 appended its own
    "Full license text:" sections in Appendix 2, which are guarded by
    test_beast_slice8.py and must not pollute this count.
    """
    start = notices.index(
        "## Appendix - full license texts for the 22 pinned pip packages (slice 7)"
    )
    marker = "## Appendix 2 - full license texts for platform components (slice 8)"
    end = notices.index(marker) if marker in notices else len(notices)
    region = notices[start:end]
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
        sec_end = matches[i + 1].start() if i + 1 < len(matches) else len(region)
        assert name not in sections, f"duplicate full-text section for {name}"
        sections[name] = (version, ident, region[m.start():sec_end])
    return sections


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_every_pinned_package_has_full_text_section():
    root = _repo_root()
    notices = _notices(root)
    assert "## Appendix - full license texts for the 22 pinned pip packages (slice 7)" in notices

    sections = _sections(notices)
    # Guard the guard: exactly one section per pinned package, no extras.
    # Slice 40 supersedes the count: 22 slice-7 sections + 3 companions.
    assert len(sections) == 29, sorted(sections)  # slice 64: 25 + 4 encryption
    assert set(sections) == set(EXPECTED_PINS) | set(COMPANION_PINS) | set(CRYPTO_PINS)
    assert set(sections) == set(EXPECTED_IDENTS) | set(COMPANION_IDENTS) | set(CRYPTO_IDENTS)

    for name, version in EXPECTED_PINS.items():
        sec_version, sec_ident, body = sections[name]
        assert sec_version == version, f"{name}: section version {sec_version} != pinned {version}"
        assert sec_ident == EXPECTED_IDENTS[name], f"{name}: {sec_ident!r} != {EXPECTED_IDENTS[name]!r}"
        # Source wheel named, license file subheading present, text non-trivial.
        assert "Source: PyPI wheel" in body, f"{name}: no PyPI wheel source line"
        assert f"{name}=={version}" in body, f"{name}: source line does not name the pin"
        assert "\n#### " in body, f"{name}: no dist-info license file subheading"
        assert len(body) >= 500, f"{name}: bundled text implausibly short ({len(body)} chars)"
    for name, version in COMPANION_PINS.items():
        sec_version, sec_ident, body = sections[name]
        assert sec_version == version, f"{name}: section version {sec_version} != pinned {version}"
        assert sec_ident == COMPANION_IDENTS[name], f"{name}: {sec_ident!r} != {COMPANION_IDENTS[name]!r}"
        assert "Source: Chaquopy index wheel" in body, f"{name}: no Chaquopy-index source line"
        assert f"{name}=={version}" in body, f"{name}: source line does not name the pin"
        assert "\n#### " in body, f"{name}: no dist-info license file subheading"
        assert len(body) >= 500, f"{name}: bundled text implausibly short ({len(body)} chars)"
    for name, version in CRYPTO_PINS.items():
        sec_version, sec_ident, body = sections[name]
        assert sec_version == version, f"{name}: section version {sec_version} != pinned {version}"
        assert sec_ident == CRYPTO_IDENTS[name], f"{name}: {sec_ident!r} != {CRYPTO_IDENTS[name]!r}"
        assert ("Source: Chaquopy index wheel" in body or "Source: PyPI wheel" in body), f"{name}: no wheel source line"
        assert f"{name}=={version}" in body, f"{name}: source line does not name the pin"
        assert "\n#### " in body, f"{name}: no dist-info license file subheading"
        assert len(body) >= 500, f"{name}: bundled text implausibly short ({len(body)} chars)"


def test_slice7_record_in_inventory_matches_sections():
    root = _repo_root()
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(encoding="utf-8")
    start = inventory.index("**Slice 7 record")
    end = inventory.index("---", start)
    record = inventory[start:end]
    for name, version in EXPECTED_PINS.items():
        assert f"`{name}=={version}` - bundled from PyPI wheel" in record, (
            f"{name}=={version} not recorded as bundled in inventory slice-7 record"
        )
    # No package needed an exception in slice 7.
    assert "No package needed an exception" in record
    assert "- exception" not in record.lower()


def test_requests_notice_is_bundled():
    root = _repo_root()
    sections = _sections(_notices(root))
    assert "requests" in sections
    body = sections["requests"][2]
    # The pinned requests wheel ships LICENSE + NOTICE under dist-info; both
    # file subheadings must appear in its section.
    assert "#### " in body and "LICENSE" in body
    assert "NOTICE" in body, "requests NOTICE file not bundled in its section"


def test_wording_matches_slice7_reality():
    root = _repo_root()
    notices = _notices(root)
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(encoding="utf-8")
    activity = (
        _android(root) / "java/dev/jumi/voice/ThirdPartyNoticesActivity.kt"
    ).read_text(encoding="utf-8")
    strings = (_android(root) / "res/values/strings.xml").read_text(encoding="utf-8")

    nlow = notices.lower()
    assert "shows the full license texts for the" in nlow
    # Platform texts are the one remaining gap and must not be over-claimed.
    assert "their full license texts are now bundled in appendix 2" in nlow
    assert "the full license texts of the four platform components are bundled too" in inventory.lower()
    assert "full license text(s) of all 22 pinned pip packages" in inventory.lower()

    # Activity KDoc: pip texts bundled now; stale pre-slice-7 claim gone.
    assert "the full license texts of the four platform components (CPython 3.11.10 PSF-2.0" in activity
    assert "NOT the full" not in activity

    # The missing-file fallback string must not claim identifiers-only.
    assert "identifiers only" not in strings.lower()


def test_root_and_asset_identical_and_large():
    root = _repo_root()
    asset = _android(root) / "assets/third_party_notices.md"
    assert asset.exists(), "bundled notices asset missing - screen would fail"
    assert asset.read_bytes() == (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    # The appendix must actually be in the shipped asset, not just the repo.
    asset_text = asset.read_text(encoding="utf-8")
    assert len(_sections(asset_text)) == 29  # slice 64 encryption sections appended
    assert asset.stat().st_size >= 150_000, asset.stat().st_size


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
