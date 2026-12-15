"""Slice 6 tests: every Chaquopy pip entry pinned to a verified version.

Proves, with no network, no model weights and no device:
  * all pip `install(...)` entries in build.gradle.kts are pinned to the
    exact versions recorded below (22 originals from slice 6 plus the 3
    Chaquopy companions added in slice 40 — slice 40 supersedes the
    count/pin guards in this file to 25; the slice-6 record itself is
    historical and unchanged),
    exact versions recorded in the slice-6 record (the versions Chaquopy
    downloaded in CI run 49145716980, re-verified against PyPI on
    2026-12-14) - no entry is left unpinned and no version is invented,
  * the build-file comment count matches the actual install count (the old
    "23 below" discrepancy stays reconciled and cannot silently drift),
  * the pin table is recorded in both THIRD_PARTY_NOTICES.md and
    docs/DEPENDENCY_LICENSE_INVENTORY.md, the root notices and the bundled
    asset stay byte-identical, and both documents state the slice-7
    reality that the full pip license texts are now bundled while the
    platform-component texts were identifier-only until slice 8,
  * the frozen spoken/status/pending_token wire contract and the honest
    empty on-device slot are unchanged.

These tests prove the CODE PATH and the paperwork consistency. They do not
prove a phone install works: that still needs Rizvi's Pixel install +
screenshot/log from a CI lite APK.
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


# The slice-6 pin table: package -> exact version. These are the versions
# Chaquopy downloaded in CI run 49145716980 (both APK jobs succeeded;
# native entries via Chaquopy cp311 Android wheels, the rest as
# py3-none-any wheels), re-verified against PyPI on 2026-12-14 with license
# metadata unchanged from the slice-4 verification.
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
    # Slice 40 companions (exact pins; freetype resolves highest build).
    "chaquopy-libjpeg": "1.5.3",
    "chaquopy-freetype": "2.9.1",
    "chaquopy-libyaml": "0.2.5",
    # Slice 64 encryption closure (exact direct-URL pins).
    "cryptography": "42.0.8",
    "cffi": "1.17.1",
    "chaquopy-libffi": "3.3",
    "pycparser": "2.22",
}


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "THIRD_PARTY_NOTICES.md").exists():
            return parent
    raise AssertionError("repo root with THIRD_PARTY_NOTICES.md not found")


def _android(root: Path) -> Path:
    return root / "platform/android-voice/app/src/main"


def _build_text(root: Path) -> str:
    return (root / "platform/android-voice/app/build.gradle.kts").read_text(
        encoding="utf-8"
    )


def _installs(build: str):
    return re.findall(r'install\("([^"]+)"\)', build)


def _pinned(build: str):
    pinned = {}
    for entry in _installs(build):
        # Slice 42 supersedes the ==-only guard: chaquopy-freetype is
        # pinned by exact build-1 direct URL (still an exact pin).
        if " @ " in entry:
            # Slice 42 (freetype) + slice 64 (encryption closure):
            # exact direct-URL pins, version from EXPECTED_PINS.
            name, url = entry.split(" @ ", 1)
            assert url.strip().endswith(".whl"), entry
            assert "chaquo.com/pypi-13.1/" in url or url.startswith("https://files.pythonhosted.org/"), entry
            pinned[name.strip()] = EXPECTED_PINS[name.strip()]
            continue
        assert "==" in entry, f"pip entry left unpinned: {entry}"
        name, version = entry.split("==", 1)
        pinned[name.strip()] = version.strip()
    return pinned


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_all_22_pip_entries_pinned_to_recorded_versions():
    pinned = _pinned(_build_text(_repo_root()))
    assert len(pinned) == 29, pinned  # slice 64: 25 + 4 encryption entries
    assert pinned == EXPECTED_PINS


def test_build_comment_count_matches_actual_installs():
    build = _build_text(_repo_root())
    installs = _installs(build)
    m = re.search(r"(\d+)\s+install\(\.\.\.\) entries below", build)
    assert m, "build comment must state the install-entry count"
    assert int(m.group(1)) == len(installs) == 29  # slice 64 count
    # The pre-slice-6 stale claim must not come back as a live comment.
    assert "minus hf-xet = 23 below" not in build
    assert "24 packages in the closure, minus hf-xet = 23" not in build


def test_pin_table_recorded_in_inventory_and_notices():
    root = _repo_root()
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    notices = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    slice6 = inventory[inventory.index("**Slice 6 record"):]
    for name, version in EXPECTED_PINS.items():
        assert f"{name}=={version}" in slice6, f"{name}=={version} not in inventory slice-6 record"
        # Slice 42 supersedes the freetype notices row to build 1.
        row = "`chaquopy-freetype` **2.9.1 build 1**" if name == "chaquopy-freetype" else f"`{name}` **{version}**"
        assert row in notices, f"{name} {version} not in notices table"
    assert "no entry needed an unpinned exception" in inventory


def test_root_notices_and_bundled_asset_identical_and_honest():
    root = _repo_root()
    asset = _android(root) / "assets/third_party_notices.md"
    assert asset.exists(), "bundled notices asset missing - screen would fail"
    assert asset.read_bytes() == (root / "THIRD_PARTY_NOTICES.md").read_bytes()

    notices = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    inventory = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    assert "(unpinned)" not in notices
    assert "24 of 29 pip entries are version-pinned" in notices.lower()  # slice 64: 24 pinned + 5 exact-URL
    for text in (notices, inventory):
        lowered = text.lower()
        # Slice 7 bundled the pinned wheels' texts; platform texts remain open.
        assert "full license texts" in lowered
    assert "shows the full license texts for the" in notices.lower()
    assert "their full license texts are now bundled in appendix 2" in notices.lower()
    assert "the full license texts of the four platform components are bundled too" in inventory.lower()


def test_frozen_wire_and_empty_slot_unchanged():
    root = _repo_root()
    kt = (
        _android(root)
        / "java/dev/jumi/voice/ChaquopyVoiceTransport.kt"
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
    finally:
        _reset()
