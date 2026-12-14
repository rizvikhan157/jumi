"""Slice 4 tests: license notices reality + Kotlin slot wiring contract.

Proves, with no network and no model weights:
  * every pip `install(...)` entry in build.gradle.kts is named in the root
    THIRD_PARTY_NOTICES.md (so the notices file cannot silently drift),
  * the notices file and the dependency inventory describe slice-3/4 reality
    (bundled smolagents closure, feat branch scope) and neither over-claims the
    in-app notices screen: slice 5 implemented the screen, and slice 7
    bundled the full license texts of the 22 pinned pip packages into it,
    while platform-component texts were identifier-only until slice 8,
  * the Kotlin Chaquopy transport's configure() still installs durable
    storage AND now installs the honest on-device slot (jumi-1, future
    gguf path, no runner) before any turn,
  * calling the bridge slot exactly the way Kotlin now does (model_id +
    path, runner defaulted) stays honest: valid, not loaded, and the
    runtime still answers "no model configured".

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


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_every_pip_install_is_named_in_third_party_notices():
    root = _repo_root()
    build = (
        root
        / "platform/android-voice/app/build.gradle.kts"
    ).read_text(encoding="utf-8")
    installs = re.findall(r'install\("([^"]+)"\)', build)
    # Guard the guard: the closure list must actually be found (22 at f4440a0).
    assert len(installs) >= 20, installs
    notices = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8").lower()
    for entry in installs:
        name = entry.split("==")[0].split(" @ ")[0].strip().lower()  # slice 42: freetype exact-URL pin
        assert name in notices, f"{name} missing from THIRD_PARTY_NOTICES.md"


def test_notices_and_inventory_match_slice4_reality():
    root = _repo_root()
    notices = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    inventory = (
        root / "docs/DEPENDENCY_LICENSE_INVENTORY.md"
    ).read_text(encoding="utf-8")

    # Pinned component and its license, stated in both places.
    assert "smolagents" in notices and "1.23.0" in notices
    assert "Apache-2.0" in notices
    assert "feat/jumi-beast-architecture" in inventory
    assert "THIRD_PARTY_NOTICES.md" in inventory

    # Slice 7 reality (updated from the slice-4/5 assertions): both files must
    # say the in-app screen is implemented AND now shows the full license
    # texts of the 22 pinned pip packages, while platform-component texts
    # were identifier-only until slice 8. The slice-4 wording "not yet implemented" is
    # superseded for the screen itself; it must not return as a live claim,
    # and neither file may claim the platform texts are bundled.
    for text in (notices, inventory):
        lowered = text.lower()
        assert "thirdpartynoticesactivity" in lowered
        assert "full license texts" in lowered
        assert "in-app" in lowered
    assert "shows the full license texts for the" in notices.lower()
    assert "their full license texts are now bundled in appendix 2" in notices.lower()
    assert "the full license texts of the four platform components are bundled too" in inventory.lower()

    # The stale pre-slice-3 claims must not come back as live claims.
    # (The inventory may quote the old ZERO line once, explicitly marked
    # as no longer true of the APK - a standalone claim line is banned.)
    assert not re.search(
        r"^\*\*Third-party runtime dependencies: ZERO\.\*\*$", inventory, re.M
    )
    assert "agent/jumi-architecture-15day" not in inventory


def test_kotlin_configure_installs_storage_and_on_device_slot():
    root = _repo_root()
    kt = (
        root
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/"
        "ChaquopyVoiceTransport.kt"
    ).read_text(encoding="utf-8")
    # Slice-2 behaviour preserved.
    assert "configure_storage" in kt
    assert "jumi-memory.db" in kt and "jumi-vault.db" in kt
    # Slice-4 wiring: honest slot, jumi-1, future weights path, no runner arg.
    assert "install_on_device_slot" in kt
    assert '"jumi-1"' in kt
    assert "jumi-1.gguf" in kt
    assert "models/" in kt


def test_bridge_slot_two_arg_call_like_kotlin_stays_honest():
    _reset()
    try:
        # Exactly the shape Kotlin now uses: (model_id, path), runner default.
        st = android_bridge.install_on_device_slot(
            "jumi-1", "/data/user/0/dev.jumi.voice/files/models/jumi-1.gguf"
        )
        assert st["model_id"] == "jumi-1"
        assert st["loaded"] is False  # honest empty slot: no runner, no weights
        assert st["valid"] is True
        out = android_bridge.handle("hello jumi", False)
        assert set(out) == {"spoken", "status", "pending_token"}  # frozen wire
        assert out["status"] == "unknown"
        assert "model configured" in out["spoken"]
    finally:
        _reset()
