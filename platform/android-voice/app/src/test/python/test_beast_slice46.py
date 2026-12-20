"""Slice 46 tests: EXECUTION weights/runtime proof (conditions a+b).

Proves local state only: the shared host-compilable core extracted
from the slice-44 JNI bridge (counted abort callback installed
before init, explicit sampler, ctx clamp, template + CHATML
fallback in the core; bridge is a thin JNI wrapper), the host
harness sources + stdlib strip script, the CI host-proof wiring
(pinned test GGUF downloaded to runner temp only, size+sha256
verified, no tokens), the libomp Appendix-2 notices entry
(327308B state, root==asset), slice-17 loaded semantics, frozen
wire, EN exclusion, no test-GGUF token in app surfaces, no
tracked binaries. The runtime numbers themselves live in the
CI host-runtime-proof log; this file guards that the recorded
evidence (audit/inventory) carries them exactly. Not
device-verified; no device claim.
"""

import dataclasses
import hashlib
import os
import re
import struct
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

HEAD45 = "b722cd2d7c6c26d22d7fdbec2cae161a5c47124f"
FREETYPE_URL = "https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl"
EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
NEW_SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
BART_SHA256 = "2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d"
BART_SIZE = 105454432
GGUF_URL = "https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/resolve/main/SmolLM2-135M-Instruct-Q4_K_M.gguf"
NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
NOTICES_BYTES = 347634
OLD_NOTICES_SHA256 = "3721072bf418b64471101164a05b7514fb0dd2defb850f1737f7849714d41a43"
LIBOMP_BLOB = "9907566382922012bef0c339f7b2b757c0f43e92"
LIBOMP_SHA256 = "fdad1758a9e1f9d5a81e18879b3406772115edc92c24bfa36b70c654f325e8e4"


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

    class FakeNative:
        def generate(self, prompt):
            return "ans:" + prompt

    class BoomNative:
        def generate(self, prompt):
            raise RuntimeError("boom")

    assert android_bridge.make_native_runner(FakeNative())("hi") == "ans:hi"
    assert android_bridge.make_native_runner(BoomNative())("hi") == ""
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


def test_audit_slice46_section():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 46"):]; flat = _norm(sec)
    assert HEAD45 in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    assert GGUF_URL in sec and str(BART_SIZE) in sec and BART_SHA256 in sec and "apache-2.0" in sec
    # Exact local host-proof numbers (own-temp run, hash verified first)
    assert "HOSTPROOF_OK" in sec
    assert "rendered_tokens=33" in sec
    assert "control_tokens=8" in sec and "control_text_len=35" in sec
    assert "control_callbacks=4635" in sec and "control_elapsed_ms=81698" in sec
    assert "abort_prompt_tokens=2081" in sec
    assert "abort_run=1 rc=2 callbacks=3 elapsed_ms=97" in sec
    assert "abort_run=2 rc=2 callbacks=3 elapsed_ms=101" in sec
    assert "STRIPPED keys=1" in sec
    # Condition verdicts, separately
    assert "HOST-RUNTIME PROVEN" in flat
    assert "Android/device runtime still NOT PROVEN" in flat
    assert "TEMPLATE PLUMBING PROVEN on the test GGUF" in flat
    assert "libomp Appendix-2 entry ADDED" in flat
    assert str(NOTICES_BYTES) in sec and NOTICES_SHA256 in sec and "293735" in sec and OLD_NOTICES_SHA256 in sec
    assert LIBOMP_BLOB in sec and LIBOMP_SHA256 in sec and "961440" in sec and "llvmorg-18.1.8" in sec
    assert "94/94" in sec and "1533 strong" in flat and "1102 weak" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "339MB" in sec
    assert "smolagents 1.23.0" in sec and "Chaquopy 16.1.0" in sec and "sherpa-onnx 2.0.4" in flat
    assert "test_beast_slice46.py" in sec and "Not a device" in flat


def test_inventory_slice46_record_and_header():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 46 record"):inv.index("\n---\n", inv.index("**Slice 46 record"))]
    flat = _norm(rec)
    assert HEAD45 in rec
    assert BART_SHA256 in rec and str(BART_SIZE) in rec
    assert str(NOTICES_BYTES) in rec and NOTICES_SHA256 in rec
    assert "293735" in rec and OLD_NOTICES_SHA256 in rec
    assert "HOSTPROOF_OK" in rec and "rendered_tokens=33" in rec
    assert "abort_run=1 rc=2 callbacks=3 elapsed_ms=97" in rec
    assert "abort_run=2 rc=2 callbacks=3 elapsed_ms=101" in rec
    assert "control_tokens=8" in rec and LIBOMP_BLOB in rec and LIBOMP_SHA256 in rec
    assert "HOST-RUNTIME PROVEN" in flat and "NOT PROVEN" in flat
    assert "loaded=False" in rec and "test_beast_slice46.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "slice 46 EXECUTED the weights/runtime-proof" in _norm(inv)
    assert "Since slice 46, `test_beast_slice46.py` additionally checks" in _norm(inv)


def test_core_extraction_slice46():
    root = _root(); cpp = _android(root) / "cpp"
    core_h = (cpp / "jumi_llama_core.h").read_text()
    core = (cpp / "jumi_llama_core.cpp").read_text()
    bridge = (cpp / "jumi_llama_jni.cpp").read_text()
    both = bridge + "\n" + core_h + "\n" + core
    # Core must compile host-side: no JNI / Android surfaces in it
    # (bare words in comments are not includes; assert the include form).
    assert "#include jni.h>" not in core_h + core
    assert "#include <android/log.h>" not in core_h + core
    assert "#include <jni.h>" in bridge and "#include <android/log.h>" in bridge
    assert "#include <common.h>" not in both
    # Counted abort callback installed BEFORE init (ordering in core)
    assert "callback_count" in core_h and "fetch_add" in core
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
    assert "llama_chat_apply_template" in core and "add_ass" in core  # legacy non-jinja apply path
    assert "<|im_start|>user\\n" in core and "<|im_start|>assistant\\n" in core
    assert "llama_process" in core and "LLAMA_PROCESS_TYPE_DECODE" in core
    # Thin JNI wrapper: all four exports delegate to the core
    for fn in ["Java_dev_jumi_voice_JumiLlamaNative_nativeInit",
               "Java_dev_jumi_voice_JumiLlamaNative_nativeLoad",
               "Java_dev_jumi_voice_JumiLlamaNative_nativeGenerate",
               "Java_dev_jumi_voice_JumiLlamaNative_nativeUnload"]:
        assert fn in bridge, fn
    assert "load_engine" in bridge and "generate_text" in bridge and "free_engine" in bridge
    top = (cpp / "CMakeLists.txt").read_text()
    assert "add_library(jumi_llama_jni SHARED jumi_llama_jni.cpp jumi_llama_core.cpp)" in top
    assert "LLAMA_BUILD_COMMON OFF" in top and "GGML_CPU_KLEIDIAI OFF" in top


def test_host_harness_slice46(tmp_path):
    root = _root(); host = _android(root) / "cpp/host_test"
    cmake = (host / "CMakeLists.txt").read_text()
    for opt in ["GGML_CPU_KLEIDIAI OFF", "GGML_OPENMP OFF", "LLAMA_BUILD_COMMON OFF",
                "GGML_BACKEND_DL OFF", "GGML_CPU_ALL_VARIANTS OFF"]:
        assert opt in cmake, opt
    assert "FetchContent_Declare" not in cmake and "FetchContent_MakeAvailable" not in cmake
    assert "add_subdirectory(../third_party/llama.cpp" in cmake
    assert "jumi_host_proof" in cmake and "jumi_llama_core.cpp" in cmake
    main = (host / "host_main.cpp").read_text()
    for tok in ["HOSTPROOF_OK", "decode_tokens_rc", "chat_template_of",
                "format_prompt_for_model", "fallback", "deadline_ms=50"]:
        assert tok in main, tok
    for tok in ["template_present", "control_generates", "abort%d_return2",
                "abort%d_counter_pos", "abort%d_bounded",
                "stripped_template_absent", "fallback_chatml_exact"]:
        assert tok in main, tok
    # Strip script: exercise it on a minimal synthetic GGUF v3 in temp.
    strip = host / "strip_chat_template.py"
    src_text = strip.read_text()
    assert "chat_template" in src_text and "GGUF" in src_text
    def gguf_str(s):
        b = s.encode()
        return struct.pack("<Q", len(b)) + b
    kv_key = "tokenizer.chat_template"
    data = (b"GGUF" + struct.pack("<I", 3) + struct.pack("<Q", 0) + struct.pack("<Q", 1)
            + gguf_str(kv_key) + struct.pack("<I", 8) + gguf_str("tmpl"))
    src = tmp_path / "tiny.gguf"; dst = tmp_path / "tiny-out.gguf"
    src.write_bytes(data)
    out = subprocess.run([sys.executable, str(strip), str(src), str(dst)],
                         check=True, capture_output=True, text=True)
    assert "STRIPPED keys=1" in out.stdout
    got = dst.read_bytes()
    assert len(got) == len(data)
    assert b"tokenizer.chat_template" not in got and b"tokenizer.Xhat_template" in got
    assert b"tmpl" in got


def test_ci_wiring_slice46():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "Host runtime proof (beast slice 46)" in workflow
    assert GGUF_URL in workflow
    assert str(BART_SIZE) in workflow and BART_SHA256 in workflow
    assert "sha256sum -c" in workflow
    assert "strip_chat_template.py" in workflow and "jumi_host_proof" in workflow
    assert "host-runtime-proof-log" in workflow
    assert "test_beast_slice46.py" in _discovered_test_names()
    assert "HF_TOKEN" not in workflow and "Authorization:" not in workflow
    assert "nproc" in workflow


def test_no_testgguf_tokens_in_app_surfaces_slice46():
    root = _root()
    surfaces = [
        (root / "platform/android-voice/app/build.gradle.kts").read_text(),
        (root / "platform/android-voice/scripts/fetch_deps.sh").read_text(),
        (_android(root) / "cpp/jumi_llama_jni.cpp").read_text(),
        (_android(root) / "cpp/jumi_llama_core.h").read_text(),
        (_android(root) / "cpp/jumi_llama_core.cpp").read_text(),
        (_android(root) / "cpp/CMakeLists.txt").read_text(),
        (_android(root) / "cpp/host_test/CMakeLists.txt").read_text(),
        (_android(root) / "cpp/host_test/host_main.cpp").read_text(),
        (_android(root) / "cpp/host_test/strip_chat_template.py").read_text(),
        (_android(root) / "java/dev/jumi/voice/JumiLlamaNative.kt").read_text(),
        (_android(root) / "java/dev/jumi/voice/ChaquopyVoiceTransport.kt").read_text(),
    ]
    runtime = _android(root) / "python/jumi_runtime"
    surfaces += [p.read_text() for p in runtime.glob("*.py")]
    joined = "\n".join(surfaces)
    for tok in ["SmolLM2", "bartowski", "unsloth", str(BART_SIZE), BART_SHA256]:
        assert tok not in joined, tok


def test_notices_libomp_slice46():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES and hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (_android(root) / "assets/third_party_notices.md").read_bytes() == data
    text = data.decode(); flat = _norm(text)
    assert "Android NDK 27.0.12077973 OpenMP runtime" in flat
    assert "libomp.so" in text and "961440" in text
    assert LIBOMP_BLOB in text and LIBOMP_SHA256 in text and "llvmorg-18.1.8" in text
    assert "Apache-2.0 WITH LLVM-exception" in flat
    assert "separate residual" in flat and "libc++" in text
    assert "261cd49cda06bcecb74380acc9c6565a22fd0a79" in text


def test_no_tracked_binaries_and_pins_slice46():
    root = _root()
    tracked = subprocess.run(["git", "-C", str(root), "ls-files"], check=True, capture_output=True, text=True).stdout.splitlines()
    for p in tracked:
        assert not p.endswith((".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm", ".task", ".zip", ".aar", ".apk", ".whl")), p
    sums = (root / "platform/android-voice/ASSET_SHA256SUMS.txt").read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'options("--no-deps")' in gradle
    assert 'ndkVersion = "27.0.12077973"' in gradle
    assert 'version = "3.22.1"' in gradle
    installs = re.findall(r'install\("([^"]+)"\)', gradle)
    assert len(installs) == 29, installs  # slice 64 count
    assert [e for e in installs if " @ https://" in e] == ["chaquopy-freetype @ " + FREETYPE_URL, "cryptography @ https://chaquo.com/pypi-13.1/cryptography/cryptography-42.0.8-0-cp311-cp311-android_24_arm64_v8a.whl", "cffi @ https://chaquo.com/pypi-13.1/cffi/cffi-1.17.1-1-cp311-cp311-android_24_arm64_v8a.whl", "chaquopy-libffi @ https://chaquo.com/pypi-13.1/chaquopy-libffi/chaquopy_libffi-3.3-1-py3-none-android_21_arm64_v8a.whl", "pycparser @ https://files.pythonhosted.org/packages/13/a3/a812df4e2dd5696d1f351d58b8fe16a405b234ad2886a0dab9183fb78109/pycparser-2.22-py3-none-any.whl"]  # slice 64 URL pins
    script = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    assert 'SHERPA_VERSION="2.0.4"' in script
    assert 'SHERPA_SHA256="' + NEW_SHERPA_SHA256 + '"' in script
    assert "EN_BASE" not in script and "asr/en" not in script and EN_REVISION in script
    third = _android(root) / "cpp/third_party/llama.cpp"
    files = [p for p in third.rglob("*") if p.is_file()]
    assert len(files) == 403, len(files)
    assert not (third / "tools").exists() and not (third / "common").exists()
