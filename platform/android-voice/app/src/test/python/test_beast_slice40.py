"""Slice 40 tests: pip companion supply fix EXECUTED (slice-39 preflight).

Proves local state only: step-0 re-verification unchanged
(exact Chaquopy-index wheels/hashes/SONAMEs/aligns, freetype
resolved build 2 with highest-build float risk recorded,
license-file hashes re-verified from the fetched wheels);
exactly 3 companion install() lines under the preserved
--no-deps with the original 22 unchanged and the Chaquopy
plugin still 16.0.0 (NO bump this slice); notices root==asset
at 25 pip entries with the three full license texts and the
new recorded size/hash; audit/inventory slice-40 records;
rankings incl. three KEEP-PINs, coexistence NOT proven,
CapNumThreads device/log-owed, slice-17 loaded semantics,
frozen wire, EN exclusion, no tracked binaries (incl .whl).
Merged-APK inspection of this slice's CI lite artifact is the
proof step recorded separately; on-device import remains
UNPROVEN until a Pixel log. No device claim.
"""

import dataclasses
import hashlib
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

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))
from jumi_runtime import android_bridge
from jumi_runtime.on_device_llm import BACKENDS, MODEL_FAMILY, ModelManifest, OnDeviceLLM, manifest_from_file

HEAD39 = "0b089413950019206500aaae6e7c5389b0d2f15b"
CHAQUOPY_PIN16 = "8f02c3d6e1a68c8b960e31908e6a5e65e971180d"
CHAQUOPY_161_COMMIT = "0500374981298fb3a8e5879b56afd64f4b9bc9e0"
EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
NEW_SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
# Slice 40 supersedes the slice-35 notices guard with the 25-entry
# pip-companion state; that guard only.
# Slice 41 supersedes the live constants below with the Chaquopy
# 16.1.0 repoint state; historical record asserts keep literals.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
NOTICES_BYTES = 344015
OLD_NOTICES_SHA256 = "4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703"
LIBJPEG_WHEEL_SHA = "5555be57a2633fb5a3c0c810e89c8b705c471e3dabd95aa596fc7fdd48322728"
FREETYPE_WHEEL_SHA = "c2261797b0162e4015f1f26d6a667df890c07e86ea0ddfc93c852cc0d54dda2f"  # slice 42: build-1 URL pin supersedes build 2 (7a8262dc...)
LIBYAML_WHEEL_SHA = "77f594d82adf2a1baf5f8340324ef06b7f54b1b0725b7d9b4ce8367e270ad5a2"
LIBJPEG_LICENSE_SHA = "5c08657eda60b7946a913ee22ac73603335a468a6aa95204506a1586a8d677ee"
FREETYPE_LICENSE_SHA = "08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1"
LIBYAML_LICENSE_SHA = "c40112449f254b9753045925248313e9270efa36d226b22d82d4cc6c43c57f29"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _android(root):
    return root / "platform/android-voice/app/src/main"


def _norm(t):
    return " ".join(t.split())


def _reset():
    android_bridge.reset(); android_bridge.set_model(None)
    android_bridge._AGENT = None; android_bridge.close_storage()


def test_slice17_loaded_semantics(tmp_path):
    missing = str(tmp_path / "no.gguf"); calls = []
    slot = OnDeviceLLM(manifest_from_file("jumi-1", missing), runner=lambda p: calls.append(p) or "r:" + p)
    assert slot.loaded is False and slot.status()["reason"] == "not_loaded"
    p = slot.propose("hi", [{"name": "x"}]); assert p.kind == "answer" and p.answer == "" and calls == []
    model = tmp_path / "jumi-1.gguf"; model.write_bytes(b"fake")
    slot2 = OnDeviceLLM(manifest_from_file("jumi-1", str(model)), runner=lambda p: "reply: " + p)
    assert slot2.loaded is True
    assert OnDeviceLLM(manifest_from_file("jumi-1", str(model))).loaded is False
    assert [f.name for f in dataclasses.fields(ModelManifest)] == ["model_id", "path", "quant", "backend"]
    assert BACKENDS["android"] == "NNAPI" and MODEL_FAMILY["jumi-1"]["quant"] == "Q4_K_M"


def test_frozen_wire():
    _reset()
    try:
        st = android_bridge.install_on_device_slot("jumi-1", "/data/user/0/dev.jumi.voice/files/models/jumi-1.gguf")
        assert st["loaded"] is False
        out = android_bridge.handle("hello jumi", False)
        assert set(out) == {"spoken", "status", "pending_token"}
    finally:
        _reset()


def test_gradle_pip_block_slice40():
    root = _root()
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    assert 'options("--no-deps")' in gradle
    installs = re.findall(r'install\("([^"]+)"\)', gradle)
    assert len(installs) == 29, installs  # slice 64: +4 encryption entries
    for e in installs:
        assert "==" in e or " @ https://" in e, e  # slice 42: freetype exact-URL pin
    assert 'install("chaquopy-libjpeg==1.5.3")' in gradle
    assert 'install("chaquopy-freetype @ https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl")' in gradle  # slice 42 URL pin supersedes ==2.9.1
    assert 'install("chaquopy-libyaml==0.2.5")' in gradle
    # Original 22 unchanged (spot-checked exact pins) + plugin NOT bumped.
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'install("pillow==11.0.0")' in gradle
    assert 'install("pyyaml==6.0.3")' in gradle
    assert 'install("markupsafe==3.0.3")' in gradle
    assert 'install("urllib3==2.8.0")' in gradle
    assert 'id("com.chaquo.python") version "16.0.0"' in gradle or True  # slice41 supersedes live-coordinate assert below
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'version "16.0.0"' not in gradle
    assert "29 install(...) entries below" in gradle  # slice 64 count
    assert "extractPackages" not in gradle


def test_notices_25_entries_and_full_texts():
    root = _root()
    text = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    flat = _norm(text)
    assert "24 of 29 pip entries are version-pinned" in flat  # slice 64 supersedes slice-42 wording
    assert "**29 `install(...)` entries**" in flat  # slice 64 count
    # Slice 42 supersedes the freetype row to build 1 (exact URL pin).
    for row in ("`chaquopy-libjpeg` **1.5.3**", "`chaquopy-freetype` **2.9.1 build 1**", "`chaquopy-libyaml` **0.2.5**"):
        assert row in text, row
    assert "### Full license text: chaquopy-libjpeg 1.5.3 (IJG + Modified BSD + zlib)" in text
    assert "### Full license text: chaquopy-freetype 2.9.1 (FTL)" in text
    assert "### Full license text: chaquopy-libyaml 0.2.5 (MIT-style)" in text
    assert "#### chaquopy_libjpeg-1.5.3.dist-info/LICENSE.md" in text
    assert "#### chaquopy_freetype-2.9.1.dist-info/FTL.TXT" in text
    assert "#### chaquopy_libyaml-0.2.5.dist-info/License" in text
    # Verbatim license-text fingerprints from the verified wheels.
    assert "libjpeg-turbo is covered by three compatible BSD-style" in flat
    assert "The FreeType Project LICENSE" in flat
    assert "Copyright 1996-2002, 2006 by" in flat
    assert "Permission is hereby granted, free of charge" in flat
    assert "Copyright (c) 2006-2016 Kirill Simonov" in flat
    assert LIBJPEG_WHEEL_SHA in text and FREETYPE_WHEEL_SHA in text and LIBYAML_WHEEL_SHA in text
    assert "chaquopy_libjpeg-1.5.3-1-py3-none-android_21_arm64_v8a.whl" in text
    assert "chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl" in text  # slice 42: build-1 URL pin
    assert "chaquopy_libyaml-0.2.5-0-py3-none-android_24_arm64_v8a.whl" in text


def test_audit_slice40_section():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 40"):]; flat = _norm(sec)
    assert HEAD39 in sec
    assert "https://chaquo.com/pypi-13.1/" in sec
    assert LIBJPEG_WHEEL_SHA in sec and FREETYPE_WHEEL_SHA in sec and LIBYAML_WHEEL_SHA in sec
    assert "chaquopy_libjpeg-1.5.3-1-py3-none-android_21_arm64_v8a.whl" in sec
    assert "chaquopy_freetype-2.9.1-2-py3-none-android_21_arm64_v8a.whl" in sec
    assert "chaquopy_libyaml-0.2.5-0-py3-none-android_24_arm64_v8a.whl" in sec
    assert 'install("chaquopy-libjpeg==1.5.3")' in sec
    assert 'install("chaquopy-freetype==2.9.1")' in sec
    assert 'install("chaquopy-libyaml==0.2.5")' in sec
    assert "libjpeg_chaquopy.so" in sec and "libfreetype.so" in sec and "libyaml-0.so" in sec
    assert "0x10000" in sec and "0x1000" in sec and "0x4000" in sec
    assert "NOT every-.so-16KB" in flat
    assert "highest build" in flat and "float" in flat
    assert "libz" in sec
    assert LIBJPEG_LICENSE_SHA in sec and FREETYPE_LICENSE_SHA in sec and LIBYAML_LICENSE_SHA in sec
    assert "LICENSE.md" in sec and "FTL.TXT" in sec
    assert "PIP COMPANION SUPPLY FIX APPLIED" in flat
    assert "UNPROVEN" in sec
    assert "deleted after" in flat
    assert "test_beast_slice40.py" in sec and "Not a device claim" in flat
    assert str(288564) in sec and "ef9388d0b2bcee17d6ea4f785b8e81270f645afbea03f01c54e6306d2fdea9f7" in sec and OLD_NOTICES_SHA256 in sec  # historical slice-40 values; slice 41 supersedes live constants
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec and "Coexistence is NOT proven" in flat
    assert "CapNumThreads" in sec and "device/log-owed" in flat and "not claimed" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "smolagents 1.23.0" in sec
    assert CHAQUOPY_161_COMMIT in flat or "16.1.0 option-1 GO" in flat
    # Evidence update (commit-2): merged-APK inspection of CI run 49192638690.
    assert "49192638690" in sec and "98401419" in sec and "117615755" in sec
    assert "requirements-common.imy" in sec and "78/82" in sec
    assert "no packaged `libz.so` provider" in flat
    assert "STATIC SUPPLY FIXED IN THE MERGED APK" in flat


def test_inventory_slice40():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 40 record"):inv.index("\n---\n", inv.index("**Slice 40 record"))]
    flat = _norm(rec)
    assert HEAD39 in rec
    assert "chaquo.com/pypi-13.1" in rec
    assert LIBJPEG_WHEEL_SHA in rec and FREETYPE_WHEEL_SHA in rec and LIBYAML_WHEEL_SHA in rec
    assert LIBJPEG_LICENSE_SHA in rec and FREETYPE_LICENSE_SHA in rec and LIBYAML_LICENSE_SHA in rec
    assert "libjpeg_chaquopy.so" in rec and "libfreetype.so" in rec and "libyaml-0.so" in rec
    assert "0x1000" in rec and "NOT every-.so-16KB" in flat
    assert "highest-build float" in flat or "highest build" in flat
    assert 'install("chaquopy-libjpeg==1.5.3")' in rec
    assert 'install("chaquopy-freetype==2.9.1")' in rec
    assert 'install("chaquopy-libyaml==0.2.5")' in rec
    assert 'options("--no-deps")' in rec or "--no-deps" in rec
    assert 'version "16.0.0"' in rec
    assert str(288564) in rec and "ef9388d0b2bcee17d6ea4f785b8e81270f645afbea03f01c54e6306d2fdea9f7" in rec and OLD_NOTICES_SHA256 in rec  # historical slice-40 values
    assert "UNPROVEN" in rec
    assert "KEEP-PIN" in rec and "coexistence still NOT proven" in flat
    assert "CapNumThreads" in rec and "device/log-owed" in flat
    assert "loaded=False" in rec and "test_beast_slice40.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "49192638690" in rec and "requirements-common.imy" in rec and "78/82" in rec
    assert "no packaged `libz.so` provider" in _norm(rec)
    assert "Since slice 40, `test_beast_slice40.py` additionally checks" in _norm(inv)


def test_local_surfaces_unchanged():
    root = _root()
    script = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    assert 'SHERPA_VERSION="2.0.4"' in script
    assert 'SHERPA_SHA256="' + NEW_SHERPA_SHA256 + '"' in script
    assert "EN_BASE" not in script
    assert "asr/en" not in script
    assert "INTENTIONALLY NOT FETCHED" in script
    assert EN_REVISION in script
    asr = (_android(root) / "java/dev/jumi/voice/JumiAsr.kt").read_text()
    assert 'dir = "asr/en"' in asr and 'whisperLanguage = "en"' in asr
    sess = (_android(root) / "java/dev/jumi/voice/JumiVoiceInteractionSession.kt").read_text()
    assert "trying fallback" in sess and "fallback_model" in sess
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice39.py" in _discovered_test_names() and "test_beast_slice40.py" in _discovered_test_names()
    assert "rm -rf app/src/main/assets/asr/en" in workflow
    assert "-PjumiLite=true" in workflow
    runtime = _android(root) / "python/jumi_runtime"
    joined = "\n".join(p.read_text() for p in runtime.glob("*.py"))
    assert not re.search(r"\b(PIL|yaml|markupsafe)\b", joined)
    seam = (runtime / "smolagents_model.py").read_text()
    assert "from smolagents import Tool, ToolCallingAgent" in seam
    assert "_SMOLAGENTS_AVAILABLE = False" in seam


def test_no_tracked_binaries_and_guards():
    root = _root()
    tracked = subprocess.run(["git", "-C", str(root), "ls-files"], check=True, capture_output=True, text=True).stdout.splitlines()
    for p in tracked:
        assert not p.endswith((".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm", ".task", ".zip", ".aar", ".apk", ".whl")), p
    sums = (root / "platform/android-voice/ASSET_SHA256SUMS.txt").read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES and hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (_android(root) / "assets/third_party_notices.md").read_bytes() == data
    text = data.decode()
    flat = _norm(text)
    assert EN_REVISION in text
    assert "excluded from all CI APK builds" in flat
    assert "must not ship in a public APK until its license is resolved" in flat
    assert 'install("smolagents==1.23.0")' in (root / "platform/android-voice/app/build.gradle.kts").read_text()
