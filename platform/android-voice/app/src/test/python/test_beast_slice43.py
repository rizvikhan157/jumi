"""Slice 43 tests: AUDIT-ONLY llama.cpp integration plan (no integration).

Proves local state only: the execution-ready plan for the later
rank-1 text-only runner integration slice is settled from
slices 16-42 evidence (exact pin KEEP-PIN not moved, vendoring
surface at a new cpp/ root, Jumi-owned bridge decision with
Route A/B, KleidiAI fetch handling, ABI matrix, contract
wiring, conditions (a)/(b)/(c), coexistence checks, CI proof
and rollback); verdict READY-FOR-LATER-EXPLICIT-INTEGRATION-
SLICE (plan only, execution remains a later explicit slice);
slice-17 loaded semantics, frozen wire, EN exclusion, no
tracked binaries, no llama token in the executable surfaces
(baseline-grep zero). Not device-verified; no device claim.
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

HEAD42 = "b34e20c5a2b32a817a2a18e75f7940f9566dc4d7"
FREETYPE_URL = "https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl"
EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
NEW_SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
LLAMA_LICENSE_BLOB = "e7dca554bcb802f98408383a864404e3aa4eacca"
KLEIDIAI_MD5 = "05f1953428ffe8e8c7f585dc6d508887"
# Slice 43 does not edit notices; the slice-42 state stands.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = "7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3"
NOTICES_BYTES = 346030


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


def test_audit_slice43_section():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 43"):]; flat = _norm(sec)
    assert HEAD42 in sec
    assert "385a0710352c1ab4c4f081655a418e9dd7fd5c51" in sec
    assert "49198337697" in sec and "98539886" in sec and "117756745" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert LLAMA_LICENSE_BLOB in sec and "1078" in sec
    assert "KEEP-PIN" in sec and "pin is NOT moved" in flat
    assert "READY-FOR-LATER-EXPLICIT-INTEGRATION-SLICE" in sec
    assert "platform/android-voice/app/src/main/cpp/third_party/llama.cpp" in sec
    assert "jumi_llama_jni.cpp" in sec
    assert "Route A (recommended)" in sec and "Route B (fallback)" in sec
    assert "5675" in sec
    for name in ["download.cpp", "hf-cache.cpp", "http.h", "file-lock.cpp", "cpp-httplib"]:
        assert name in sec, name
    assert "GOES WITH the download trim" in flat
    assert KLEIDIAI_MD5 in sec and "v1.32.0" in sec and "GGML_CPU_KLEIDIAI OFF" in sec
    assert "android_armv8.0_1" in sec and "android_armv9.2_2" in sec
    assert "armeabi-v7a" in sec and "FATAL_ERROR" in sec
    assert "llama_model_chat_template" in sec and "llama_chat_apply_template" in sec
    assert "llama_process" in sec and "grammar" in flat
    assert "top_k=40" in sec and "unclamped" in flat
    assert "data BEFORE decode" in flat and "return 2" in flat
    assert "82/82" in sec and "0x4000" in sec
    assert str(NOTICES_BYTES) in sec and NOTICES_SHA256 in sec
    assert "339MB" in sec
    assert "Coexistence is NOT proven" in flat
    assert "CapNumThreads" in sec and "not claimed" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "smolagents 1.23.0" in sec
    assert "test_beast_slice43.py" in sec and "Not a device claim" in flat
    assert "unproven" in flat


def test_inventory_slice43():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 43 record"):inv.index("\n---\n", inv.index("**Slice 43 record"))]
    flat = _norm(rec)
    assert HEAD42 in rec
    assert LLAMA_PIN in rec and LITERTLM_PIN in rec and ORT_PIN in rec
    assert LLAMA_LICENSE_BLOB in rec and KLEIDIAI_MD5 in rec
    assert "READY-FOR-LATER-EXPLICIT-INTEGRATION-SLICE" in rec
    assert "app/src/main/cpp/third_party/llama.cpp" in rec and "jumi_llama_jni.cpp" in rec
    assert "download.cpp" in rec and "file-lock.cpp" in rec
    assert "49198337697" in rec and "98539886" in rec and "82/82" in rec
    assert "installed BEFORE decode" in flat
    assert str(NOTICES_BYTES) in rec and NOTICES_SHA256 in rec
    assert "UNPROVEN" in rec and "KEEP-PIN" in rec and "coexistence still NOT proven" in flat
    assert "CapNumThreads" in rec and "not claimed" in flat
    assert "loaded=False" in rec and "test_beast_slice43.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "Since slice 43, `test_beast_slice43.py` additionally checks" in _norm(inv)
    assert "scope-header assertions in `test_beast_slice13.py` through `test_beast_slice42.py`" in flat


def test_no_integration_surface_slice43():
    root = _root()
    # Slice 44 supersedes this slice-43 audit-only guard: the planned
    # integration has now landed (Route A), so the executable surfaces
    # legitimately carry the tokens and the cpp/ root exists. The
    # exact new surfaces are guarded by test_beast_slice44.py; here
    # only the still-true remainder stands: fetch_deps.sh stays clean
    # (vendored in-repo, never downloaded) and no ai_chat/example code
    # was vendored.
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    script = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "GGML_" in gradle and "llama.cpp" in gradle
    assert "261cd49c" not in gradle and "ai_chat" not in gradle
    assert "GGML_" not in script and "llama.cpp" not in script
    assert "cmake;3.22.1" in workflow and "ndk;27.0.12077973" in workflow
    assert (_android(root) / "cpp/third_party/llama.cpp").exists()
    assert (_android(root) / "cpp/jumi_llama_jni.cpp").exists()


def test_gradle_pip_block_unchanged_slice43():
    root = _root()
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'options("--no-deps")' in gradle
    installs = re.findall(r'install\("([^"]+)"\)', gradle)
    assert len(installs) == 29, installs  # slice 64 count
    url_entries = [e for e in installs if " @ https://" in e]
    assert url_entries == ["chaquopy-freetype @ " + FREETYPE_URL, "cryptography @ https://chaquo.com/pypi-13.1/cryptography/cryptography-42.0.8-0-cp311-cp311-android_24_arm64_v8a.whl", "cffi @ https://chaquo.com/pypi-13.1/cffi/cffi-1.17.1-1-cp311-cp311-android_24_arm64_v8a.whl", "chaquopy-libffi @ https://chaquo.com/pypi-13.1/chaquopy-libffi/chaquopy_libffi-3.3-1-py3-none-android_21_arm64_v8a.whl", "pycparser @ https://files.pythonhosted.org/packages/13/a3/a812df4e2dd5696d1f351d58b8fe16a405b234ad2886a0dab9183fb78109/pycparser-2.22-py3-none-any.whl"], url_entries  # slice 64 URL pins
    assert 'install("chaquopy-libjpeg==1.5.3")' in gradle
    assert 'install("chaquopy-libyaml==0.2.5")' in gradle
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'install("pillow==11.0.0")' in gradle
    assert 'version = "3.11"' in gradle
    assert "extractPackages" not in gradle
    assert 'listOf("arm64-v8a")' in gradle and "armeabi-v7a" in gradle
    assert "minSdk = 26" in gradle and "compileSdk = 34" in gradle and "targetSdk = 34" in gradle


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
    assert "test_beast_slice42.py" in _discovered_test_names() and "test_beast_slice43.py" in _discovered_test_names()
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
