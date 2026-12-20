"""Slice 37 tests: merged lite-APK binary/manifest inspection (audit only).

Proves local audit state only: CI run 49185113520 lite artifact
(API zip 97885278 bytes, extracted APK 147096357 bytes) inspected
in own temp and deleted, 79 counting-nested .so inventory (12
direct lib + 12 bootstrap-native + 7 pip + 48 stdlib-imy, all
AArch64, no runner .so), 76-vs-3 LOAD-alignment split (three
3688-byte Chaquopy shims at 0x1000), libonnxruntime DT_NEEDED
with no libomp/libgomp in any of the 79, unresolved pip
libjpeg_chaquopy/libfreetype/libyaml-0 supply question, 0
defined-dynsym overlaps, merged-manifest permissions with no
android.permission.INTERNET (scoped claim), asr/en 0 entries
with BN 4 + KWS 5 by listing, notices asset 272038 bytes,
rankings incl. three KEEP-PINs, coexistence NOT proven,
CapNumThreads observation device/log-owed, slice-17 loaded
semantics, frozen wire, no tracked binaries. No device claim.
"""

import dataclasses
import hashlib
import os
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

RUN_ID = "49185113520"
HEAD36 = "3b9aa69b731a57f215d62495cb5ca5ce2d21e564"
APK_SHA256 = "53b7e7fcb9f446876816b88b5bec85f519607d531cf9047094e0f9165f0c08a9"
EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
SHERPA_CAND = "4d40f91e0ddedf4bc7937aee5a2ca5862785a745"
NEW_SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
# Audit-only slice: notices guard stays at slice-35 state.
# Slice 40 supersedes that guard with the 25-entry pip-companion state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095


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
    slot2 = OnDeviceLLM(manifest_from_file("jumi-1", str(model)), runner=lambda p: "reply:" + p)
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


def test_audit_slice37():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 37"):]; flat = _norm(sec)
    assert RUN_ID in sec and HEAD36 in sec
    assert "97885278" in sec and "147096357" in sec and APK_SHA256 in sec
    assert "928 entries" in flat and "entries total 24" in flat
    assert "79 packaged" in flat and "counting nested" in flat
    assert "lib/arm64-v8a/" in sec and "bootstrap-native" in sec
    assert "libonnxruntime.so" in sec and "libsherpa-onnx-jni.so" in sec
    assert "libpython3.11.so" in sec and "libchaquopy_java.so" in sec
    assert "requirements-common.imy" in sec and "stdlib-arm64-v8a.imy" in sec
    assert "PIL/_imaging.so" in sec and "markupsafe/_speedups.so" in sec and "yaml/_yaml.so" in sec
    assert "AArch64" in sec
    assert "0x4000" in sec and "0x1000" in sec and "76 of 79" in flat
    assert "libcrypto_chaquopy.so" in sec and "libssl_chaquopy.so" in sec and "libsqlite3_chaquopy.so" in sec
    assert "3688" in sec
    assert "libjpeg_chaquopy.so" in sec and "libfreetype.so" in sec and "libyaml-0.so" in sec
    assert "no DT_NEEDED entry named" in flat and "libomp.so" in sec and "libgomp.so" in sec
    assert "2219" in sec and "5377" in sec and "1655" in sec
    assert "0 overlapping defined-symbol" in flat
    assert "android.permission.RECORD_AUDIO" in sec
    assert "android.permission.FOREGROUND_SERVICE_MICROPHONE" in sec
    assert "android.permission.MANAGE_VOICE_KEYPHRASES" in sec
    assert "no `android.permission.INTERNET`" in flat
    assert "ACCESS_NETWORK_STATE" in sec
    assert "4.0.0-dev37-lite" in sec
    assert "`assets/asr/en` — 0 entries" in flat
    assert "72828389" in sec and "4599656" in sec
    assert "272038" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec and "Coexistence is NOT proven" in flat
    assert "CapNumThreads" in sec and "device/log-owed" in flat and "not claimed" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "smolagents 1.23.0" in sec
    assert "test_beast_slice37.py" in sec and "Not a device claim" in flat
    assert "deleted after inspection" in flat
    assert "debug artifact was not" in flat


def test_inventory_slice37():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 37 record"):inv.index("\n---\n", inv.index("**Slice 37 record"))]
    flat = _norm(rec)
    assert RUN_ID in rec and HEAD36 in rec
    assert "97885278" in rec and "147096357" in rec and APK_SHA256 in rec
    assert "79 counting nested" in flat
    assert "0x1000" in rec and "libcrypto_chaquopy.so" in rec and "3688" in rec
    assert "libjpeg_chaquopy.so" in rec and "libfreetype.so" in rec and "libyaml-0.so" in rec
    assert "no `android.permission.INTERNET`" in flat
    assert "272038" in rec and "4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703" in rec  # historical record; live guard superseded in slice 40
    assert "KEEP-PIN" in rec and "coexistence still NOT proven" in flat
    assert "CapNumThreads" in rec and "device/log-owed" in flat
    assert "loaded=False" in rec and "test_beast_slice37.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "Since slice 37, `test_beast_slice37.py` additionally checks" in _norm(inv)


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
    assert "test_beast_slice36.py" in _discovered_test_names() and "test_beast_slice37.py" in _discovered_test_names()
    assert "rm -rf app/src/main/assets/asr/en" in workflow
    assert "-PjumiLite=true" in workflow


def test_no_tracked_binaries_and_guards():
    root = _root()
    tracked = subprocess.run(["git", "-C", str(root), "ls-files"], check=True, capture_output=True, text=True).stdout.splitlines()
    for p in tracked:
        assert not p.endswith((".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm", ".task", ".zip", ".aar", ".apk")), p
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
