"""Slice 5 tests: in-app THIRD_PARTY_NOTICES screen, wired honestly.

Proves, with no network, no model weights and no device:
  * the APK-bundled asset copy (app/src/main/assets/third_party_notices.md)
    is byte-identical to the repo-root THIRD_PARTY_NOTICES.md, so the screen
    cannot silently drift from the maintained notices file,
  * every pip `install(...)` entry in build.gradle.kts is named in the
    bundled asset the screen actually shows,
  * ThirdPartyNoticesActivity reads that asset (with an honest missing-file
    fallback), is registered in the manifest, and is reachable from
    MainActivity via its string-resource button,
  * the notices file and the dependency inventory describe slice-7 reality:
    the in-app screen is implemented and shows the full license texts of
    the 22 pinned pip packages (bundled in slice 7); platform-component
    texts were identifier-only until slice 8, and the earlier wording that the screen
    was not yet implemented must not come back as a live claim,
  * the frozen spoken/status/pending_token wire contract and the honest
    empty on-device slot are unchanged by this read-only screen.

These tests prove the CODE PATH and the paperwork consistency. They do not
prove anything on a phone: that still needs Rizvi's Pixel install +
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


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "THIRD_PARTY_NOTICES.md").exists():
            return parent
    raise AssertionError("repo root with THIRD_PARTY_NOTICES.md not found")


def _android(root: Path) -> Path:
    return root / "platform/android-voice/app/src/main"


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_bundled_asset_is_byte_identical_to_root_notices():
    root = _repo_root()
    asset = _android(root) / "assets/third_party_notices.md"
    assert asset.exists(), "bundled notices asset missing - screen would fail"
    assert asset.read_bytes() == (root / "THIRD_PARTY_NOTICES.md").read_bytes()


def test_bundled_asset_names_every_pip_install():
    root = _repo_root()
    build = (
        root / "platform/android-voice/app/build.gradle.kts"
    ).read_text(encoding="utf-8")
    installs = re.findall(r'install\("([^"]+)"\)', build)
    assert len(installs) >= 20, installs  # guard the guard (22 at f4440a0)
    asset = (
        _android(root) / "assets/third_party_notices.md"
    ).read_text(encoding="utf-8").lower()
    for entry in installs:
        name = entry.split("==")[0].split(" @ ")[0].strip().lower()  # slice 42: freetype exact-URL pin
        assert name in asset, f"{name} missing from bundled notices asset"


def test_activity_reads_asset_with_honest_fallback():
    root = _repo_root()
    kt = (
        _android(root)
        / "java/dev/jumi/voice/ThirdPartyNoticesActivity.kt"
    ).read_text(encoding="utf-8")
    assert "AppCompatActivity" in kt
    assert 'ASSET_NAME = "third_party_notices.md"' in kt
    assert "assets.open(ASSET_NAME)" in kt
    assert "R.string.third_party_notices_missing" in kt
    assert "setTextIsSelectable(true)" in kt
    assert "ScrollView" in kt
    # The missing-file fallback must not pretend the notices were shown.
    strings = (_android(root) / "res/values/strings.xml").read_text(
        encoding="utf-8"
    )
    assert 'name="third_party_notices_missing"' in strings
    assert 'name="third_party_notices_title"' in strings
    assert 'name="third_party_notices_button"' in strings


def test_screen_is_registered_and_reachable_from_main():
    root = _repo_root()
    manifest = (_android(root) / "AndroidManifest.xml").read_text(
        encoding="utf-8"
    )
    assert ".ThirdPartyNoticesActivity" in manifest
    assert "@string/third_party_notices_title" in manifest

    main = (
        _android(root) / "java/dev/jumi/voice/MainActivity.kt"
    ).read_text(encoding="utf-8")
    assert "ThirdPartyNoticesActivity::class.java" in main
    assert "R.string.third_party_notices_button" in main


def test_notices_and_inventory_honest_about_full_texts():
    root = _repo_root()
    notices = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    inventory = (
        root / "docs/DEPENDENCY_LICENSE_INVENTORY.md"
    ).read_text(encoding="utf-8")

    for text in (notices, inventory):
        lowered = text.lower()
        # Slice-7 reality, stated in both places: the screen exists...
        assert "thirdpartynoticesactivity" in lowered
        assert "in-app" in lowered
        # ...and shows the full license texts of the pinned pip packages,
        # while platform-component texts were identifier-only (bundled in slice 8).
        assert "full license texts" in lowered
    assert "shows the full license texts for the" in notices.lower()
    assert "their full license texts are now bundled in appendix 2" in notices.lower()
    assert "the full license texts of the four platform components are bundled too" in inventory.lower()

    # The slice-4 live claim "the in-app screen is not yet implemented"
    # must not survive as a present-tense statement after slice 5.
    assert "in-app third-party notices screen is **not yet implemented**" not in notices
    assert "in-app screen is still\nnot yet implemented" not in inventory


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
