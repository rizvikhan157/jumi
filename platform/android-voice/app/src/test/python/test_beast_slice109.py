"""Slice 109 tests: why Jumi could not beat Wabi yet, and the
code-fixable part of that, solved.

Base: feat/jumi-beast-architecture HEAD
1f0cb21992a34077a3e3a9a313f45433e2f7f26b (Slice 108, CI
50280373213 attempt 1 success). main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. No
device/Pixel claim in this slice.

Owner order (18 Dec 2026): "jodi na pare kno parlo na karon
dekho and solve koro" - find why Jumi cannot compete yet and
solve what code can solve. Gap audit (docs/SLICE109_REVIEW_REPORT.md):

  (a) code-fixable now, installed here:
    * search-web had NO Kotlin caller/UI/startup restore, so
      the Slice-108 Python provider could never be configured
      on a phone. Both hosts + bridge seam + details UI now
      mirror the relay endpoint path exactly. Default stays
      unconfigured fail-closed; the template is never echoed.
    * photos had no user entry path into the confined folder.
      A user-action-only system Photo Picker now copies the
      single picked image (capped, magic-byte extension)
      into jumi-photos. No permission, no MediaStore scan.
    * the only Pixel install checklist was stale M4 dev33.
      docs/PIXEL_PROOF_CHECKLIST.md now matches the CI
      artifacts + SHA-256 Report steps.
  (b) owner-stage later by standing lock: Pixel proof itself,
      Jumi2 training/install.
  (c) needs a supplied provider/endpoint/key/license:
      live search template, relay server, vision provider,
      licensed EN ASR. None invented or downloaded here.

All new code is original Jumi code; nothing is copied from any
upstream project, no new dependency is installed, and
THIRD_PARTY_NOTICES.md is unchanged.
"""

import hashlib
import os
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

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.search_web import SearchWebProvider  # noqa: E402
from jumi_runtime.security import PermissionDenied  # noqa: E402
from jumi_runtime.tool_registry import build_typed_registry  # noqa: E402
from jumi_runtime.tools import ConfinedPhotoReader  # noqa: E402

NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
NOTICES_BYTES = 353397
GOOD_TEMPLATE = "https://search.example.com/find?q={query}"
PNG_HEAD = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
JPEG_HEAD = b"\xff\xd8\xff\xe0" + b"\x00" * 28


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _kotlin(name):
    path = (
        _root()
        / "platform/android-voice/app/src/main/java/dev/jumi/voice"
        / name
    )
    return path.read_text()


def test_search_default_stays_unconfigured_and_tool_absent():
    provider = SearchWebProvider()
    assert provider.configured is False
    assert provider.status()["configured"] is False
    reg = build_typed_registry(search_provider=provider)
    assert "browser_search_web" not in reg.names()


def test_bridge_configure_search_web_roundtrip_never_echoes_template():
    provider = android_bridge._SEARCH_PROVIDER
    provider.reset()
    try:
        bad = android_bridge.configure_search_web("http://example.com/{query}")
        assert bad["ok"] is False
        assert android_bridge.search_web_status()["configured"] is False
        good = android_bridge.configure_search_web(GOOD_TEMPLATE)
        assert good["ok"] is True
        status = android_bridge.search_web_status()
        assert status["configured"] is True
        assert GOOD_TEMPLATE not in str(status)
        assert "search.example.com" not in str(status)
        # A refused re-configure keeps the working config.
        refused = android_bridge.configure_search_web("not a url")
        assert refused["ok"] is False
        assert android_bridge.search_web_status()["configured"] is True
    finally:
        provider.reset()


def test_kotlin_search_caller_wired_on_both_hosts_and_ui():
    bridge = _kotlin("JumiCoreBridge.kt")
    assert "interface SearchWebTransport" in bridge
    assert "data class SearchWebReply" in bridge
    assert "fun configureSearchWeb" in bridge
    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = _kotlin(host)
        assert "SearchWebTransport" in src, host
        assert "configure_search_web" in src, host
        assert "search_web_status" in src, host
        # Startup restore reads the same prefs the UI writes.
        assert '"jumi_search"' in src, host
        assert '"template"' in src, host
    main = _kotlin("MainActivity.kt")
    assert "searchWebTransport()" in main
    assert "saveSearchTemplate" in main
    assert "loadSearchStatus()" in main
    assert '"jumi_search"' in main
    strings = (
        _root()
        / "platform/android-voice/app/src/main/res/values/strings.xml"
    ).read_text()
    for key in (
        "search_template_hint",
        "search_save_button",
        "search_status_none",
        "search_status_line",
    ):
        assert key in strings, key
    # No provider/template/key is hard-coded anywhere in Kotlin.
    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt", "MainActivity.kt"):
        assert "search.example.com" not in _kotlin(host), host


def test_photo_picker_is_user_action_only_and_confined():
    main = _kotlin("MainActivity.kt")
    assert "PickVisualMedia" in main
    assert "PickVisualMediaRequest" in main
    assert "ImageOnly" in main
    assert "importPickedPhoto" in main
    assert "pickedPhotoExtension" in main
    assert "jumi-photos" in main
    assert "8L * 1024 * 1024" in main
    assert "MediaStore." not in main
    assert "android.provider.MediaStore" not in main
    manifest = (
        _root()
        / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    for forbidden in ("READ_MEDIA_IMAGES", "READ_EXTERNAL_STORAGE"):
        assert forbidden not in manifest
    strings = (
        _root()
        / "platform/android-voice/app/src/main/res/values/strings.xml"
    ).read_text()
    for key in (
        "photo_picker_button",
        "photo_picker_none",
        "photo_picker_saved",
        "photo_picker_failed",
    ):
        assert key in strings, key


def test_picked_names_are_accepted_by_confined_reader(tmp_path):
    photos = tmp_path / "jumi-photos"
    photos.mkdir()
    (photos / "picked-1730000000000.png").write_bytes(PNG_HEAD)
    (photos / "picked-1730000000001.jpg").write_bytes(JPEG_HEAD)
    reader = ConfinedPhotoReader(str(photos))
    listed = reader.list_photos()
    assert "picked-1730000000000.png" in listed
    assert "picked-1730000000001.jpg" in listed
    info = reader.photo_info("picked-1730000000000.png")
    assert "png" in info
    # Extension/content disagreement (or a forged name) refuses.
    (photos / "picked-fake.png").write_bytes(JPEG_HEAD)
    try:
        reader.photo_info("picked-fake.png")
        raise AssertionError("mismatched extension must refuse")
    except PermissionDenied:
        pass


def test_pixel_checklist_matches_current_ci_artifacts():
    doc = (_root() / "docs/PIXEL_PROOF_CHECKLIST.md").read_text()
    assert "jumi-voice-debug-apk-lite" in doc
    assert "jumi-voice-debug-apk" in doc
    assert "Report lite APK" in doc
    assert "sha256" in doc.lower()
    assert "No device proof exists yet" in doc
    # The stale M4 Drive file must not be presented as current.
    assert "1bz-Wfmwat4oUBPhbWfrQYnyN3Yfjewv1" not in doc


def test_en_asr_still_absent_and_unlicensed_in_notices():
    notices = (_root() / "THIRD_PARTY_NOTICES.md").read_text(errors="replace")
    assert "unverified (exception)" in notices
    assets = _root() / "platform/android-voice/app/src/main/assets"
    assert not (assets / "asr" / "en").exists()
    fetch = (
        _root() / "platform/android-voice/scripts/fetch_deps.sh"
    ).read_text()
    assert "INTENTIONALLY NOT FETCHED" in fetch


def test_workflow_runs_slice109_and_uploads_both_apks():
    wf = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice109.py" in _discovered_test_names()
    assert "jumi-voice-debug-apk-lite" in wf
    assert "jumi-voice-debug-apk" in wf


def test_notices_unchanged():
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
