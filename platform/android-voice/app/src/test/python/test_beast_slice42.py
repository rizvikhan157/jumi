"""Slice 42 tests: freetype build-1 exact-URL pin EXECUTED + libz verdict.

Proves local state only: Step-0 candidate verification recorded
(build 1 arm64 LOAD 0x10000 vs build 2 0x1000, identical
METADATA/FTL/symbols, resolver proof that == cannot pin build 1,
Chaquopy pip-20.1 direct-URL support with arm64-first order);
only the freetype Gradle spec moved to the exact build-1 URL
under preserved --no-deps (25 installs, plugin still 16.1.0);
notices root==asset repointed with FTL unchanged at the new
recorded size/hash; libz recorded as NDK system supply with no
packaged provider; audit/inventory slice-42 records; rankings
incl. three KEEP-PINs, coexistence NOT proven, CapNumThreads
device/log-owed, slice-17 loaded semantics, frozen wire, EN
exclusion, no tracked binaries. CI merged-APK re-proof is
recorded separately after the commit-1 CI run; on-device
operation remains UNPROVEN until a Pixel log. No device claim.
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

HEAD41 = "56241738a47916422fc4547c90daf67722dfa600"
FREETYPE_URL = "https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl"
B1_WHEEL_SHA = "c2261797b0162e4015f1f26d6a667df890c07e86ea0ddfc93c852cc0d54dda2f"
B2_WHEEL_SHA = "7a8262dc69d1bbf7209b3b7576744743670bd5a8cba48c7d8f08c151943ccbc7"
B1_SO_SHA = "3103254a90125d454eb8820a4dd677529523405a9b849907f5902a5790306a58"
FTL_SHA = "08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1"
PILLOW_WHEEL_SHA = "c40b2d55a04720f60792769717c54442924dfb776d73a4312e9c2e7ae6aee3dc"
CHQ_COMMIT = "0500374981298fb3a8e5879b56afd64f4b9bc9e0"
EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
NEW_SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
# Slice 42 supersedes the slice-41 notices guard with the
# freetype build-1 URL-pin state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = "217e7225e676ba7c06544f6471a9ff58f8d227400c13b8b98cb4a4ae2ba689e1"
NOTICES_BYTES = 336336
OLD_NOTICES_SHA256 = "2f1ba1c7edfbd0a318a88126559e50a220b762c1c00eb5983a079595958921d0"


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


def test_gradle_freetype_url_pin_slice42():
    root = _root()
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'options("--no-deps")' in gradle
    installs = re.findall(r'install\("([^"]+)"\)', gradle)
    assert len(installs) == 29, installs  # slice 64: +cryptography closure
    for e in installs:
        assert "==" in e or " @ https://" in e, e
    url_entries = [e for e in installs if " @ https://" in e]
    assert url_entries == ["chaquopy-freetype @ " + FREETYPE_URL, "cryptography @ https://chaquo.com/pypi-13.1/cryptography/cryptography-42.0.8-0-cp311-cp311-android_24_arm64_v8a.whl", "cffi @ https://chaquo.com/pypi-13.1/cffi/cffi-1.17.1-1-cp311-cp311-android_24_arm64_v8a.whl", "chaquopy-libffi @ https://chaquo.com/pypi-13.1/chaquopy-libffi/chaquopy_libffi-3.3-1-py3-none-android_21_arm64_v8a.whl", "pycparser @ https://files.pythonhosted.org/packages/13/a3/a812df4e2dd5696d1f351d58b8fe16a405b234ad2886a0dab9183fb78109/pycparser-2.22-py3-none-any.whl"], url_entries  # slice 64: freetype + 4 cryptography-closure URL pins
    assert 'install("chaquopy-freetype==2.9.1")' not in gradle
    assert 'install("chaquopy-libjpeg==1.5.3")' in gradle
    assert 'install("chaquopy-libyaml==0.2.5")' in gradle
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'install("pillow==11.0.0")' in gradle
    assert 'version = "3.11"' in gradle
    assert "29 install(...) entries below" in gradle  # slice 64 count
    assert "extractPackages" not in gradle


def test_notices_freetype_build1_repoint():
    root = _root()
    text = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    flat = _norm(text)
    assert FREETYPE_URL in text
    assert B1_WHEEL_SHA in text and B1_SO_SHA in text
    assert "24 of 29 pip entries are version-pinned" in flat  # slice 64 wording
    assert "exact direct-URL pinned" in flat  # slice 64 wording (5 URL-pinned entries)
    assert "`chaquopy-freetype` **2.9.1 build 1**" in text
    assert "LOAD align 0x10000" in flat
    assert "### Full license text: chaquopy-freetype 2.9.1 (FTL)" in text
    assert "chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl" in text
    assert "7a8262dc69d1bbf7209b3b7576744743670bd5a8cba48c7d8f08c151943ccbc7" not in text
    assert "build 2's 0x1000" in flat or "build 2" in flat
    assert "no packaged" in flat and "libz.so" in text


def test_audit_slice42_section():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 42"):]; flat = _norm(sec)
    assert HEAD41 in sec
    assert B1_WHEEL_SHA in sec and B2_WHEEL_SHA in sec and B1_SO_SHA in sec
    assert FTL_SHA in sec and PILLOW_WHEEL_SHA in sec and CHQ_COMMIT in sec
    assert "1122992" in sec and "0x10000" in sec and "0x1000" in sec
    assert "27 undefined" in flat
    assert "name==version" in sec and "TreeSet" in sec and "android_abis[0]" in sec
    assert "edc153571ec1441890b2779dcbd94c7bde71a6aee9cddaac042f40aa6187bdc0" in sec
    assert "f5966d17b2e1ac48491c52d87d548451aa2eebf78c748290330d2123d05d2f26" in sec
    assert "FT_CONFIG_OPTION_USE_BZIP2" in sec
    assert "since API level 3" in flat and "no packaged provider" in flat
    assert FREETYPE_URL in sec
    assert str(NOTICES_BYTES) in sec and NOTICES_SHA256 in sec and OLD_NOTICES_SHA256 in sec
    assert str(289859) in sec
    assert "Relink/rebuild" in sec and "vendored wheel" in flat
    assert "UNPROVEN" in sec
    assert "deleted after" in flat
    assert "test_beast_slice42.py" in sec and "Not a device claim" in flat
    assert "pending CI" in flat
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec and "Coexistence is NOT proven" in flat
    assert "CapNumThreads" in sec and "device/log-owed" in flat and "not claimed" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "smolagents 1.23.0" in sec
    assert "libz" in sec
    # Evidence update (commit-2): merged-APK inspection of CI run 49197860446.
    assert "49197860446" in sec and "98539851" in sec and "117756846" in sec
    assert "385a0710352c1ab4c4f081655a418e9dd7fd5c51" in sec
    assert "82/82" in sec and "a05a7bb35f5935a61f35a30ebdbbb402e1796f936f877a8a3b990acbec15b85d" in sec
    assert "PROVEN by the CI build" in flat


def test_inventory_slice42():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 42 record"):inv.index("\n---\n", inv.index("**Slice 42 record"))]
    flat = _norm(rec)
    assert HEAD41 in rec
    assert B1_WHEEL_SHA in rec and B2_WHEEL_SHA in rec and B1_SO_SHA in rec
    assert FTL_SHA in rec and PILLOW_WHEEL_SHA in rec and CHQ_COMMIT in rec
    assert FREETYPE_URL in rec
    assert "0x10000" in rec and "1122992" in rec
    assert "system-supply by design" in flat
    assert str(NOTICES_BYTES) in rec and NOTICES_SHA256 in rec and OLD_NOTICES_SHA256 in rec
    assert "UNPROVEN" in rec
    assert "KEEP-PIN" in rec and "coexistence still NOT proven" in flat
    assert "CapNumThreads" in rec and "device/log-owed" in flat
    assert "loaded=False" in rec and "test_beast_slice42.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "Since slice 42, `test_beast_slice42.py` additionally checks" in _norm(inv)
    assert "49197860446" in rec and "82/82" in rec and "a05a7bb35f5935a61f35a30ebdbbb402e1796f936f877a8a3b990acbec15b85d" in rec
    assert "PROVEN by the CI build" in _norm(rec)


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
    assert "test_beast_slice41.py" in _discovered_test_names() and "test_beast_slice42.py" in _discovered_test_names()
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
