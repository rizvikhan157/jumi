"""Slice 44 tests: EXECUTION llama.cpp rank-1 Route A integration.

Proves local state only: the vendored source-only subtree at the
exact pin (403 files, no tracked binaries, vendor trim patch),
Route A bridge (no llama-common, no grammar, explicit sampler
incl. seed, ctx clamp to trained, abort callback installed
BEFORE decode + watchdog atomic flip + return 2 abandonment,
CHATML fallback), KleidiAI OFF, arm64-only guard with armeabi-v7a
honestly loaded=False, android-cpu -> CPU backend mapping with
BACKENDS unchanged, slice-17 loaded semantics, frozen wire,
EN exclusion, condition (a) wiring-proven/runtime-owed,
condition (b) transferred, condition (c) notices landed.
Not device-verified; no device claim.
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

HEAD43 = "94a798d75acc423597b1901c907d7b5a06fc945a"
FREETYPE_URL = "https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl"
EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
NEW_SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
LLAMA_LICENSE_BLOB = "e7dca554bcb802f98408383a864404e3aa4eacca"
LLAMA_LICENSE_SHA256 = "94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d"
KLEIDIAI_MD5 = "05f1953428ffe8e8c7f585dc6d508887"
# Slice 44 lands the llama.cpp MIT Appendix 2 text (condition c);
# this state supersedes the slice-42/43 291104B state.
NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
NOTICES_BYTES = 344015
OLD_NOTICES_SHA256 = "8af00233b40c39a36994618da82e415adcafd33b37c6a2f036b4720bec82e1b2"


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


def test_frozen_wire_and_native_runner(tmp_path):
    _reset()
    try:
        st = android_bridge.install_on_device_slot("jumi-1", "/data/user/0/dev.jumi.voice/files/models/jumi-1.gguf")
        assert st["loaded"] is False
        out = android_bridge.handle("hello jumi", False)
        assert set(out) == {"spoken", "status", "pending_token"}
    finally:
        _reset()
    # make_native_runner: prompt->str only; failure degrades to "".
    class FakeNative:
        def generate(self, prompt):
            return "ans:" + prompt
    class BoomNative:
        def generate(self, prompt):
            raise RuntimeError("boom")
    assert android_bridge.make_native_runner(FakeNative())("hi") == "ans:hi"
    assert android_bridge.make_native_runner(BoomNative())("hi") == ""
    # android-cpu platform -> CPU backend label, BACKENDS unchanged.
    model = tmp_path / "jumi-1.gguf"; model.write_bytes(b"fake")
    _reset()
    try:
        st = android_bridge.install_on_device_slot(
            "jumi-1", str(model), runner=android_bridge.make_native_runner(FakeNative()),
            platform="android-cpu")
        assert st["loaded"] is True and st["backend"] == "CPU"
        assert manifest_from_file("jumi-1", str(model), platform="android-cpu").backend == "CPU"
        assert BACKENDS == {"android": "NNAPI", "ios": "CoreML", "windows": "DirectML", "linux": "CPU"}
    finally:
        _reset()


def test_audit_slice44_section():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 44"):]; flat = _norm(sec)
    assert HEAD43 in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert LLAMA_LICENSE_BLOB in sec and "1078" in sec and LLAMA_LICENSE_SHA256 in sec
    assert "403 files" in sec
    assert "platform/android-voice/app/src/main/cpp/third_party/llama.cpp" in sec
    assert "jumi_llama_jni.cpp" in sec and "libjumi_llama_jni.so" in sec
    assert "Route A" in sec and "NO llama-common" in flat
    assert "llama_model_chat_template" in sec and "llama_chat_apply_template" in sec
    assert "use_jinja=false" in flat and "CHATML" in sec
    assert "llama_process" in sec and "grammar" in flat
    assert "top_k=40" in sec and "top_p=0.95" in sec and "min_p=0.05" in sec and "temp=0.80" in sec
    assert "seed 42" in flat and "llama_model_n_ctx_train" in sec and "unclamped" in flat
    assert "BEFORE" in flat and "return 2" in flat and "abandonment" in flat
    assert KLEIDIAI_MD5 in sec and "GGML_CPU_KLEIDIAI=OFF" in sec
    assert "armeabi-v7a" in sec and "option (1)" in flat
    assert "android-cpu" in sec and "BACKENDS" in sec and "NNAPI" in sec
    assert "27.0.12077973" in sec and "3.22.1" in sec and "android-26" in sec
    assert "max-page-size=16384" in sec
    assert str(NOTICES_BYTES) in sec and NOTICES_SHA256 in sec
    assert "291104" in sec and OLD_NOTICES_SHA256 in sec
    assert "98539886" in sec
    assert "Coexistence is NOT proven" in flat
    assert "CapNumThreads" in sec and "not claimed" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "339MB" in sec
    assert "smolagents 1.23.0" in sec
    assert "test_beast_slice44.py" in sec and "Not a device" in flat
    assert "RUNTIME PROOF" in flat and "transfers to the weights slice" in flat
    # Evidence update (CI 49232155624 merged lite inspection)
    assert "49232155624" in sec and "3fe71078585fdaed8684d9b9497727be03c941f1" in sec
    assert "104494302" in sec and "16726011603" in sec and "jumi-voice-debug-apk-lite" in sec
    assert "123699357" in sec and "16724489485" in sec and "NOT downloaded" in sec
    assert "+5954416" in sec and "162436622" in sec and "3fb80bb9c53b029e5a8b9b11a4f12fc2373ae9d708ef56cb4371788c62352779" in sec
    assert "94/94" in sec and "94 total" in flat and "12 new" in flat
    assert "libjumi_llama_jni.so" in sec and "41328" in sec and "libllama.so" in sec and "5262256" in sec
    assert "libggml-base.so" in sec and "1204936" in sec and "libomp.so" in sec and "961440" in sec
    assert "1533 strong" in flat and "430 ggml-cpu variant-vs-variant" in flat
    assert "1103" in sec and "551 strong symbols shared by the ggml-base/sherpa-cxx" in flat
    assert "1102 weak-symbol" in flat and "ZERO" in sec and "API symbol collisions" in flat
    assert "libonnxruntime.so" in sec and "22249552" in sec and "libsherpa-onnx-c-api.so" in sec and "6535656" in sec
    assert "one-sided" in flat and "exactly one" in flat
    assert "7 backend-DL" in flat or "7 variants" in flat or "android_armv8.0_1" in sec
    assert "0 KleidiAI strings" in sec
    assert "root==asset" in flat and "asr/en" in sec and "no INTERNET" in flat
    assert "wiring PROVEN" in flat and "RUNTIME NOT PROVEN" in flat
    assert "advancing to decode use remains NO-GO" in flat
    assert "(b) REAL-GGUF CHAT TEMPLATE: NOT PROVEN" in flat
    assert "(c) APPENDIX 2 FROM THE REAL BUILD: PROVEN" in flat
    assert "Not device-verified" in flat and "no Pixel step is due" in flat
    assert "smolagents 1.23.0" in sec and "Chaquopy 16.1.0" in sec


def test_inventory_slice44():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 44 record"):inv.index("\n---\n", inv.index("**Slice 44 record")) if "\n---\n" in inv[inv.index("**Slice 44 record"):] else len(inv)]
    flat = _norm(rec)
    assert HEAD43 in rec
    assert LLAMA_PIN in rec and LITERTLM_PIN in rec and ORT_PIN in rec
    assert LLAMA_LICENSE_BLOB in rec and LLAMA_LICENSE_SHA256 in rec and KLEIDIAI_MD5 in rec
    assert "third_party/llama.cpp" in rec and "jumi_llama_jni.cpp" in rec and "403 files" in rec
    assert "GGML_CPU_KLEIDIAI=OFF" in rec and "armeabi-v7a" in rec
    assert "android-cpu" in rec and "BACKENDS" in rec
    assert "BEFORE decode" in flat or "installed BEFORE" in flat
    assert str(NOTICES_BYTES) in rec and NOTICES_SHA256 in rec and OLD_NOTICES_SHA256 in rec
    assert "UNPROVEN" in rec and "KEEP-PIN" in rec and "coexistence NOT proven" in flat
    assert "CapNumThreads" in rec and "not claimed" in flat
    assert "loaded=False" in rec and "test_beast_slice44.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "Since slice 44, `test_beast_slice44.py` additionally checks" in _norm(inv)
    assert "test_beast_slice13.py` through `test_beast_slice43.py`" in flat
    assert "49232155624" in rec and "104494302" in rec and "16726011603" in rec
    assert "123699357" in rec and "16724489485" in rec
    assert "+5954416" in rec and "162436622" in rec and "3fb80bb9c53b029e5a8b9b11a4f12fc2373ae9d708ef56cb4371788c62352779" in rec
    assert "94/94" in rec and "12 new llama-family" in flat
    assert "1533 strong duplicates" in flat and "430 ggml-cpu variant-vs-variant" in flat
    assert "1102 weak" in flat and "ZERO ggml_/llama_/sherpa API collisions" in flat
    assert "one-sided OpenMP" in flat or "single provider" in flat
    assert "root==asset" in flat and "asr/en 0" in flat and "no INTERNET" in flat
    assert "WIRING proven" in flat and "RUNTIME NOT PROVEN" in flat or "RUNTIME NOT PROVEN" in rec
    assert "NO-GO until weights-slice runtime abort proof" in flat
    assert "NOT PROVEN" in rec and "loaded=False" in rec
    assert "0 KleidiAI strings" in rec


def test_vendored_surface_slice44():
    root = _root()
    cpp = _android(root) / "cpp"
    third = cpp / "third_party/llama.cpp"
    files = [p for p in third.rglob("*") if p.is_file()]
    assert len(files) == 403, len(files)
    for p in files:
        assert p.suffix not in {".so", ".gguf", ".a", ".o", ".whl", ".zip", ".aar", ".apk", ".onnx", ".litertlm", ".task"}, p
    lic = (third / "LICENSE").read_bytes()
    assert len(lic) == 1078 and hashlib.sha256(lic).hexdigest() == LLAMA_LICENSE_SHA256
    assert (third / "include/llama.h").exists()
    assert (third / "ggml/include/ggml.h").exists()
    assert (third / "ggml/src/ggml.c").exists()
    assert (third / "ggml/src/ggml-cpu/CMakeLists.txt").exists()
    assert not (third / "tools").exists() and not (third / "common").exists()
    assert not (third / "examples").exists() and not (third / "tests").exists()
    vendor_cmake = (third / "vendor/CMakeLists.txt").read_text()
    assert "beast slice 44" in vendor_cmake and "LLAMA_BUILD_COMMON" in vendor_cmake
    assert not (third / "vendor/nlohmann").exists()
    assert not (third / "vendor/cpp-httplib").exists()


def test_bridge_routeA_slice44():
    root = _root(); cpp = _android(root) / "cpp"
    bridge = (cpp / "jumi_llama_jni.cpp").read_text()
    # Slice-46 honest maintenance: the slice-44 bridge logic was
    # extracted into the shared host-compilable core (behavior
    # unchanged); the bridge is now a thin JNI wrapper. Ordering and
    # sampler assertions therefore read bridge+core combined, with
    # the abort-before-init ordering asserted inside the core.
    core_h = (cpp / "jumi_llama_core.h").read_text()
    core = (cpp / "jumi_llama_core.cpp").read_text()
    both = bridge + "\n" + core_h + "\n" + core
    assert "#include <jni.h>" in bridge and "#include <android/log.h>" in bridge
    assert "#include <jni.h>" not in core_h + core and "#include <android/log.h>" not in core_h + core
    assert "jumi_llama_core.h" in bridge and "load_engine" in bridge and "generate_text" in bridge
    assert "llama+ggml ONLY" in bridge or "llama + ggml ONLY" in bridge
    # abort callback installed BEFORE decode/init (slice 24 design)
    i_cb = core.index("ctx_params.abort_callback = abort_callback")
    i_init = core.index("llama_init_from_model")
    assert i_cb < i_init
    assert "abort_callback_data" in core and "&engine.abort" in core
    assert "std::atomic" in both and "watchdog" in both
    assert "rc == 2" in both and "abandonment" in both
    for fn in ["llama_sampler_init_top_k", "llama_sampler_init_top_p",
               "llama_sampler_init_min_p", "llama_sampler_init_temp",
               "llama_sampler_init_dist", "llama_sampler_chain_init"]:
        assert fn in core, fn
    assert "llama_sampler_init_grammar(" not in both
    assert "llama_model_n_ctx_train" in core and "std::min(n_ctx" in core
    assert "llama_model_chat_template" in core and "llama_chat_apply_template" in core
    assert "<|im_start|>user" in core
    assert "llama_process" in core and "LLAMA_PROCESS_TYPE_DECODE" in core
    assert "Java_dev_jumi_voice_JumiLlamaNative_nativeGenerate" in bridge
    assert "#include <common.h>" not in both
    top = (cpp / "CMakeLists.txt").read_text()
    assert "LLAMA_BUILD_COMMON OFF" in top and "GGML_CPU_KLEIDIAI OFF" in top
    assert "GGML_CPU_KLEIDIAI=ON" not in top and "KLEIDIAI ON" not in top
    assert "GGML_BACKEND_DL ON" in top and "GGML_CPU_ALL_VARIANTS ON" in top
    assert "max-page-size=16384" in top
    assert 'ANDROID_ABI STREQUAL "arm64-v8a"' in top
    assert "armeabi-v7a" in top and "loaded=False" in top
    assert "add_library(jumi_llama_jni SHARED jumi_llama_jni.cpp jumi_llama_core.cpp)" in top


def test_kotlin_python_gradle_wiring_slice44():
    root = _root()
    kt = (_android(root) / "java/dev/jumi/voice/JumiLlamaNative.kt").read_text()
    assert '"arm64-v8a"' in kt and 'loadLibrary' in kt and '"jumi_llama_jni"' in kt
    assert "REQUESTED_CTX = 2048" in kt and "MAX_TOKENS = 256" in kt
    assert "TIMEOUT_MS = 30000L" in kt and "SEED = 42" in kt
    transport = (_android(root) / "java/dev/jumi/voice/ChaquopyVoiceTransport.kt").read_text()
    assert "make_native_runner" in transport and '"android-cpu"' in transport
    assert "JumiLlamaNative.init" in transport and "loadModel" in transport
    bridge_py = (_android(root) / "python/jumi_runtime/android_bridge.py").read_text()
    assert "def make_native_runner" in bridge_py
    assert 'platform: Any = "android"' in bridge_py
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    assert 'ndkVersion = "27.0.12077973"' in gradle
    assert 'version = "3.22.1"' in gradle
    assert '"-DGGML_CPU_KLEIDIAI=OFF"' in gradle and '"-DLLAMA_BUILD_COMMON=OFF"' in gradle
    assert '"-DGGML_BACKEND_DL=ON"' in gradle and '"-DGGML_CPU_ALL_VARIANTS=ON"' in gradle
    assert "max-page-size" not in gradle  # 16KB flag lives in top CMakeLists
    assert 'listOf("arm64-v8a")' in gradle and "armeabi-v7a" in gradle
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice44.py" in _discovered_test_names()
    assert '"cmake;3.22.1"' in workflow and '"ndk;27.0.12077973"' in workflow
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'options("--no-deps")' in gradle
    installs = re.findall(r'install\("([^"]+)"\)', gradle)
    assert len(installs) == 29, installs  # slice 64 count
    assert [e for e in installs if " @ https://" in e] == ["chaquopy-freetype @ " + FREETYPE_URL, "cryptography @ https://chaquo.com/pypi-13.1/cryptography/cryptography-42.0.8-0-cp311-cp311-android_24_arm64_v8a.whl", "cffi @ https://chaquo.com/pypi-13.1/cffi/cffi-1.17.1-1-cp311-cp311-android_24_arm64_v8a.whl", "chaquopy-libffi @ https://chaquo.com/pypi-13.1/chaquopy-libffi/chaquopy_libffi-3.3-1-py3-none-android_21_arm64_v8a.whl", "pycparser @ https://files.pythonhosted.org/packages/13/a3/a812df4e2dd5696d1f351d58b8fe16a405b234ad2886a0dab9183fb78109/pycparser-2.22-py3-none-any.whl"]  # slice 64 URL pins


def test_local_surfaces_unchanged_slice44():
    root = _root()
    script = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    assert 'SHERPA_VERSION="2.0.4"' in script
    assert 'SHERPA_SHA256="' + NEW_SHERPA_SHA256 + '"' in script
    assert "EN_BASE" not in script and "asr/en" not in script
    assert "INTENTIONALLY NOT FETCHED" in script and EN_REVISION in script
    # fetch_deps never gains a llama download (Route A vendors source in-repo)
    assert "llama.cpp" not in script and "261cd49c" not in script
    asr = (_android(root) / "java/dev/jumi/voice/JumiAsr.kt").read_text()
    assert 'dir = "asr/en"' in asr and 'whisperLanguage = "en"' in asr
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "rm -rf app/src/main/assets/asr/en" in workflow
    assert "-PjumiLite=true" in workflow
    runtime = _android(root) / "python/jumi_runtime"
    joined = "\n".join(p.read_text() for p in runtime.glob("*.py"))
    assert not re.search(r"\b(PIL|yaml|markupsafe)\b", joined)


def test_no_tracked_binaries_and_guards_slice44():
    root = _root()
    tracked = subprocess.run(["git", "-C", str(root), "ls-files"], check=True, capture_output=True, text=True).stdout.splitlines()
    for p in tracked:
        assert not p.endswith((".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm", ".task", ".zip", ".aar", ".apk", ".whl")), p
    sums = (root / "platform/android-voice/ASSET_SHA256SUMS.txt").read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES and hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (_android(root) / "assets/third_party_notices.md").read_bytes() == data
    text = data.decode(); flat = _norm(text)
    assert EN_REVISION in text
    assert "excluded from all CI APK builds" in flat
    assert "must not ship in a public APK until its license is resolved" in flat
    assert "Copyright (c) 2023-2026 The ggml authors" in text
    assert LLAMA_PIN in text
    # Route A: no KleidiAI / common-vendor license texts shipped
    assert "Full license text: llama.cpp" in text
    assert "KleidiAI is OFF" in text  # notices record the KleidiAI OFF decision row
