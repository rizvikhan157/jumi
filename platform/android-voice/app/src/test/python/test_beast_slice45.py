"""Slice 45 tests: AUDIT-ONLY weights/runtime-proof plan (no weights).

Proves local state only: the execution-ready plan for the later
weights/runtime-proof slice pins a license-clean test GGUF by
size+sha256 (primary bartowski SmolLM2-135M Q4_K_M), keeps the
synthetic-GGUF route as fallback only (no gguf-py vendored),
defines the counted host-harness method for condition (a)
runtime abort and condition (b) chat-template/fallback proof,
decides the libomp Appendix-2 entry INTO the later slice, and
carries slice-44 verdicts unchanged (94/94, duplicates NOT
zero, a wiring-proven/runtime-not, b not proven, c proven +
libomp residual); slice-17 loaded semantics, frozen wire, EN
exclusion, no test-GGUF token in executable surfaces, no
tracked binaries. Not device-verified; no device claim.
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

HEAD44 = "328dce97dae429a250352f4972481f7307219d36"
FREETYPE_URL = "https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl"
EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
NEW_SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
BART_SHA256 = "2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d"
BART_SIZE = 105454432
UNSLOTH_SHA256 = "ed5fa30c487b282ec156c29062f1222e5c20875a944ac98289dbd242e947f747"
UNSLOTH_SIZE = 105454144
OFFICIAL360_SHA256 = "48ab3034d0dd401fbc721eb1df3217902fee7dab9078992d66431f09b7750201"
OFFICIAL360_SIZE = 386404992
QWEN_SHA256 = "9ee36184e616dfc76df4f5dd66f908dbde6979524ae36e6cefb67f532f798cb8"
QWEN_SIZE = 415182688
# Slice 45 does not edit notices; the slice-44 state stands.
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
        assert BACKENDS == {"android": "NNAPI", "ios": "CoreML", "windows": "DirectML", "linux": "CPU"}
    finally:
        _reset()


def test_audit_slice45_section():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 45"):]; flat = _norm(sec)
    assert HEAD44 in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "49254770406" in sec and "485 passed" in flat
    assert "94/94" in sec and "1533 strong" in flat
    assert "430 ggml-cpu variant-vs-variant" in flat and "1103 STL/ABI" in flat
    assert "1102 weak" in flat and "ZERO" in sec and "API symbol collisions" in flat
    assert "one-sided" in flat and "exactly one" in flat
    assert str(NOTICES_BYTES) in sec and NOTICES_SHA256 in sec and "root==asset" in flat
    assert "asr/en" in sec and "no INTERNET" in flat and "+5954416" in sec
    assert "wiring PROVEN" in flat and "RUNTIME NOT PROVEN" in flat
    assert "decode advancement NO-GO" in flat
    assert "(b): real-GGUF chat template NOT PROVEN" in flat
    assert "(c): Appendix-2 PROVEN" in flat and "0 KleidiAI strings" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "339MB" in sec
    assert "smolagents 1.23.0" in sec and "Chaquopy 16.1.0" in sec and "sherpa-onnx 2.0.4" in flat
    assert "test_beast_slice45.py" in sec and "Not a device" in flat
    # Plan substance: test-GGUF selection pinned by size+sha256
    assert "bartowski/SmolLM2-135M-Instruct-GGUF" in sec
    assert "SmolLM2-135M-Instruct-Q4_K_M.gguf" in sec
    assert str(BART_SIZE) in sec and BART_SHA256 in sec and "apache-2.0" in sec
    assert str(UNSLOTH_SIZE) in sec and UNSLOTH_SHA256 in sec
    assert str(OFFICIAL360_SIZE) in sec and OFFICIAL360_SHA256 in sec
    assert str(QWEN_SIZE) in sec and QWEN_SHA256 in sec
    assert "HuggingFaceTB/SmolLM2-135M-Instruct" in flat and "401" in sec
    assert "GGUF_MAGIC" in sec and "GGUF_VERSION 3" in sec and "gguf-py" in sec
    assert "Template-absent variant" in flat
    assert "callback counter > 0" in flat and "returns 2" in flat and "abandonment" in flat
    assert "llama_model_chat_template" in sec and "llama_chat_apply_template" in sec
    assert "use_jinja=false" in flat and "<|im_start|>user" in sec
    assert "ADD THE ENTRY" in flat and "961440" in sec
    assert "READY-FOR-LATER-WEIGHTS-RUNTIME-PROOF-SLICE" in sec


def test_inventory_slice45():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 45 record"):inv.index("\n---\n", inv.index("**Slice 45 record"))]
    flat = _norm(rec)
    assert HEAD44 in rec
    assert LLAMA_PIN in rec and LITERTLM_PIN in rec and ORT_PIN in rec
    assert "bartowski/SmolLM2-135M-Instruct-GGUF" in rec
    assert "SmolLM2-135M-Instruct-Q4_K_M.gguf" in rec
    assert str(BART_SIZE) in rec and BART_SHA256 in rec and "apache-2.0" in rec
    assert str(UNSLOTH_SIZE) in rec and UNSLOTH_SHA256 in rec
    assert str(OFFICIAL360_SIZE) in rec and OFFICIAL360_SHA256 in rec
    assert "gguf-py" in rec and "GGUF_MAGIC" in rec and "GGUF_VERSION 3" in rec
    assert "callback counter >0" in flat or "callback counter" in flat
    assert "llama_model_chat_template" in rec and "llama_chat_apply_template" in rec
    assert "961440" in rec and "libomp" in flat
    assert "94/94" in rec and "1533 strong" in flat and "430 variant-vs-variant" in flat
    assert "1102 weak" in flat and "zero ggml_/llama_/sherpa API collisions" in flat
    assert "wiring PROVEN" in flat and "RUNTIME NOT PROVEN" in flat
    assert "decode advancement NO-GO" in flat
    assert "NOT PROVEN" in rec and "loaded=False" in rec and "filesDir/models/jumi-1.gguf" in rec
    assert "0 KleidiAI strings" in rec
    assert str(NOTICES_BYTES) in rec and NOTICES_SHA256 in rec
    assert "READY-FOR-LATER-WEIGHTS-RUNTIME-PROOF-SLICE" in rec
    assert "test_beast_slice45.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "slice 45 added the weights/runtime-proof" in _norm(inv)
    assert "Since slice 45, `test_beast_slice45.py` additionally checks" in _norm(inv)


def test_testgguf_tokens_absent_from_surfaces_slice45():
    root = _root()
    surfaces = [
        (root / "platform/android-voice/app/build.gradle.kts").read_text(),
        (root / "platform/android-voice/scripts/fetch_deps.sh").read_text(),
        (_android(root) / "cpp/jumi_llama_jni.cpp").read_text(),
        (_android(root) / "cpp/CMakeLists.txt").read_text(),
        (_android(root) / "java/dev/jumi/voice/JumiLlamaNative.kt").read_text(),
        (_android(root) / "java/dev/jumi/voice/ChaquopyVoiceTransport.kt").read_text(),
        # Slice-46 maintenance: the CI workflow host-proof step
        # intentionally carries the pinned test-GGUF download
        # (URL/size/sha256) so CI can verify before running; the
        # workflow is therefore excluded HERE and guarded positively
        # by test_beast_slice46.py. Every executable/app surface
        # below (incl. the extracted core) must stay token-free.
        (_android(root) / "cpp/jumi_llama_core.h").read_text(),
        (_android(root) / "cpp/jumi_llama_core.cpp").read_text(),
        (_android(root) / "cpp/host_test/host_main.cpp").read_text(),
        (_android(root) / "cpp/host_test/strip_chat_template.py").read_text(),
    ]
    runtime = _android(root) / "python/jumi_runtime"
    surfaces += [p.read_text() for p in runtime.glob("*.py")]
    joined = "\n".join(surfaces)
    for tok in ["SmolLM2", "bartowski", "unsloth", str(BART_SIZE), BART_SHA256]:
        assert tok not in joined, tok


def test_bridge_and_vendored_citations_slice45():
    root = _root()
    cpp = _android(root) / "cpp"
    bridge = (cpp / "jumi_llama_jni.cpp").read_text()
    # Slice-46 honest maintenance (same extraction as slice44's
    # guard): bridge logic now lives in the shared core; ordering
    # asserted inside the core, JNI surface asserted in the bridge.
    core_h = (cpp / "jumi_llama_core.h").read_text()
    core = (cpp / "jumi_llama_core.cpp").read_text()
    both = bridge + "\n" + core_h + "\n" + core
    i_cb = core.index("ctx_params.abort_callback = abort_callback")
    i_init = core.index("llama_init_from_model")
    assert i_cb < i_init
    assert "abort_callback_data" in core and "&engine.abort" in core
    assert "std::atomic" in both and "watchdog" in both
    assert "rc == 2" in both and "abandonment" in both
    assert "llama_process" in core and "LLAMA_PROCESS_TYPE_DECODE" in core
    assert "llama_model_chat_template" in core and "llama_chat_apply_template" in core
    assert "<|im_start|>user" in core
    assert "llama_model_n_ctx_train" in core
    assert "#include <common.h>" not in both and "#include <jni.h>" in bridge
    assert "#include <jni.h>" not in core_h + core and "#include <android/log.h>" not in core_h + core
    third = cpp / "third_party/llama.cpp"
    files = [p for p in third.rglob("*") if p.is_file()]
    assert len(files) == 403, len(files)
    assert not (third / "tools").exists() and not (third / "common").exists()
    gguf_h = (third / "ggml/include/gguf.h").read_text()
    assert 'GGUF_MAGIC' in gguf_h and "GGUF_VERSION 3" in gguf_h
    llama_h = (third / "include/llama.h").read_text()
    assert "llama_model_chat_template" in llama_h
    found = [p for p in third.rglob("*") if p.is_file() and (p.suffix == ".py" and "gguf" in p.name.lower())]
    assert found == [], found


def test_gradle_pins_unchanged_slice45():
    root = _root()
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'options("--no-deps")' in gradle
    assert 'ndkVersion = "27.0.12077973"' in gradle
    assert 'version = "3.22.1"' in gradle
    assert '"-DGGML_CPU_KLEIDIAI=OFF"' in gradle and '"-DLLAMA_BUILD_COMMON=OFF"' in gradle
    installs = re.findall(r'install\("([^"]+)"\)', gradle)
    assert len(installs) == 29, installs  # slice 64 count
    assert [e for e in installs if " @ https://" in e] == ["chaquopy-freetype @ " + FREETYPE_URL, "cryptography @ https://chaquo.com/pypi-13.1/cryptography/cryptography-42.0.8-0-cp311-cp311-android_24_arm64_v8a.whl", "cffi @ https://chaquo.com/pypi-13.1/cffi/cffi-1.17.1-1-cp311-cp311-android_24_arm64_v8a.whl", "chaquopy-libffi @ https://chaquo.com/pypi-13.1/chaquopy-libffi/chaquopy_libffi-3.3-1-py3-none-android_21_arm64_v8a.whl", "pycparser @ https://files.pythonhosted.org/packages/13/a3/a812df4e2dd5696d1f351d58b8fe16a405b234ad2886a0dab9183fb78109/pycparser-2.22-py3-none-any.whl"]  # slice 64 URL pins
    top = (_android(root) / "cpp/CMakeLists.txt").read_text()
    assert "LLAMA_BUILD_COMMON OFF" in top and "GGML_CPU_KLEIDIAI OFF" in top
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice45.py" in _discovered_test_names() and "test_beast_slice44.py" in _discovered_test_names()
    assert '"cmake;3.22.1"' in workflow and '"ndk;27.0.12077973"' in workflow


def test_local_surfaces_unchanged_slice45():
    root = _root()
    script = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    assert 'SHERPA_VERSION="2.0.4"' in script
    assert 'SHERPA_SHA256="' + NEW_SHERPA_SHA256 + '"' in script
    assert "EN_BASE" not in script and "asr/en" not in script
    assert "INTENTIONALLY NOT FETCHED" in script and EN_REVISION in script
    assert "llama.cpp" not in script and "261cd49c" not in script
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "rm -rf app/src/main/assets/asr/en" in workflow
    assert "-PjumiLite=true" in workflow
    runtime = _android(root) / "python/jumi_runtime"
    joined = "\n".join(p.read_text() for p in runtime.glob("*.py"))
    assert not re.search(r"\b(PIL|yaml|markupsafe)\b", joined)


def test_no_tracked_binaries_and_guards_slice45():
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
    assert LLAMA_PIN in text
