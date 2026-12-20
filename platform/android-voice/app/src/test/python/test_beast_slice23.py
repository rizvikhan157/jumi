"""Slice 23 tests: KleidiAI license/provenance + llama-common
download/http trim-surface audit (audit only).

Proves, with no network, no model weights and no device:
  * slice-17 loaded semantics are intact after this audit-only slice
    (fake runner + missing file => not loaded, runner never called;
    fake runner + present temp file => loaded, answer-only, tools
    ignored; no runner => not loaded),
  * the manifest schema did not expand (exactly model_id/path/quant/
    backend, MODEL_FAMILY/BACKENDS unchanged),
  * the frozen spoken/status/pending_token wire is unchanged through
    the bridge slot (no runner => "no model configured"),
  * no llama.cpp/KleidiAI dependency, token or runner/model binary
    (llama.cpp, llama_cpp, ggml, ai_chat, com.arm.aichat,
    InferenceEngine, llama.android, KLEIDIAI, KleidiAI, GGML_,
    .gguf/.so model files added by this slice) entered the Gradle,
    fetch, workflow or runtime executable surfaces, and no
    model/runner binary is tracked in git,
  * the slice-11 English exclusion and the 9-entry asset manifest
    are intact, and THIRD_PARTY_NOTICES.md is unchanged (SHA-256),
  * both docs carry the slice-23 record with precise wording (fresh
    HEAD is exactly the slice-16 pin, MIT license, KleidiAI
    FetchContent v1.32.0 exact URL + MD5 05f1953428ffe8e8c7f585dc6d508887,
    ARM-software/kleidiai read-only mirror of gitlab.arm.com,
    LICENSES/Apache-2.0.txt + LICENSES/BSD-3-Clause.txt blobs/hashes
    with the BSD un-filled-template caveat, tarball NOT downloaded,
    GGML_CPU_KLEIDIAI OFF fallback with unproven perf, llama-common
    compiling download.cpp/hf-cache.cpp/http.h with cpp-httplib
    PRIVATE, arg.cpp/preset.cpp callers bounded by read + code
    search, trim list recorded, file-lock.cpp NOT verified,
    ggml_abort_callback CPU-only header evidence, sampler defaults
    top_k = 40 / top_p = 0.95 / min_p = 0.05 / temp = 0.80 silently
    inherited, GGUF-internal chat template via
    llama_model_chat_template with CHATML fallback, slice-21
    unclamped-ctx bug carried forward, rank 1 remains
    GO-WITH-CONDITIONS, LiteRT-LM rank 2 .litertlm-only and ONNX
    Runtime GenAI rank 3 ONNX-only unchanged, MediaPipe and sherpa
    NO-GO unchanged, nothing vendored/integrated/downloaded, shipped
    slot still empty, still only smolagents 1.23.0 actually reused
    as a library),
  * the inventory header moved to 317b255 (slice 22) updated in
    slice 23, CI wiring includes slice22+slice23, and Kotlin still
    installs the slot with no runner (honest-empty on device).

These tests prove the local audit/guard state only. They do not
prove any runner exists (none was integrated) or anything on a
phone: that still needs a later explicit slice and Rizvi's Pixel
install + screenshot/log.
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

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge
from jumi_runtime.on_device_llm import (
    BACKENDS,
    MODEL_FAMILY,
    ModelManifest,
    OnDeviceLLM,
    manifest_from_file,
)

EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LLAMA_LICENSE_BLOB = "e7dca554bcb802f98408383a864404e3aa4eacca"
KLEIDIAI_MD5 = "05f1953428ffe8e8c7f585dc6d508887"
KLEIDIAI_URL = (
    "https://github.com/ARM-software/kleidiai/releases/download/"
    "v1.32.0/kleidiai-v1.32.0-src.tar.gz"
)
KLEIDIAI_TAG_OBJECT = "7b7359975b54e5beb1d8f388bb5dd178f87a6a8e"
KLEIDIAI_APACHE_BLOB = "137069b823873b8bcf42979bcf8e9371052d26a2"
KLEIDIAI_APACHE_SHA256 = (
    "074e6e32c86a4c0ef8b3ed25b721ca23aca83df277cd88106ef7177c354615ff"
)
KLEIDIAI_BSD_BLOB = "ea890afbc70c94011b765722a95e2c8c7d4f1233"
KLEIDIAI_BSD_SHA256 = (
    "5a93d5831e1297ab10fe643e1a631e83be392896da14ee2951285a79012df69d"
)
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
# Slice 29 supersedes the prior notices hash/size guard with the
# new recorded state (prebuilt ONNX Runtime MIT attribution);
# that guard only — all other guards unchanged.
# Slice 35 supersedes that guard with the sherpa-onnx 2.0.4 /
# prebuilt ONNX Runtime 1.28.2 repointed state; that guard only.
# Slice 40 supersedes that guard with the 25-entry pip-companion state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = (
    "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
)
NOTICES_BYTES = 330095


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "THIRD_PARTY_NOTICES.md").exists():
            return parent
    raise AssertionError("repo root with THIRD_PARTY_NOTICES.md not found")


def _android(root: Path) -> Path:
    return root / "platform/android-voice/app/src/main"


def _norm(text: str) -> str:
    return " ".join(text.split())


def _audit(root: Path) -> str:
    return (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text(encoding="utf-8")


def _slice23_section(root: Path) -> str:
    audit = _audit(root)
    start22 = audit.index("## Slice 22")
    start = audit.index("## Slice 23", start22)
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )


def _slice23_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 23 record")
    end = inventory.index("\n---\n", start)
    return inventory[start:end]

def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def _tracking_runner(calls):
    def run(prompt):
        calls.append(prompt)
        return "reply:" + prompt

    return run


def test_slice17_loaded_semantics_intact(tmp_path):
    missing = str(tmp_path / "does-not-exist.gguf")
    calls = []
    slot = OnDeviceLLM(
        manifest_from_file("jumi-1", missing),
        runner=_tracking_runner(calls),
    )
    assert slot.loaded is False
    assert slot.status()["reason"] == "not_loaded"
    p = slot.propose("hi", [{"name": "rm_rf"}])
    assert p.kind == "answer" and p.answer == ""
    assert calls == [], "runner must not be called for a missing file"

    model = tmp_path / "jumi-1.gguf"
    model.write_bytes(b"fake-test-double")
    calls2 = []
    slot2 = OnDeviceLLM(
        manifest_from_file("jumi-1", str(model)),
        runner=_tracking_runner(calls2),
    )
    assert slot2.loaded is True
    p2 = slot2.propose("hi", [{"name": "rm_rf"}, {"name": "anything"}])
    assert p2.kind == "answer" and p2.answer == "reply:hi"
    assert calls2 == ["hi"]  # tools ignored: answer-only proposal

    slot3 = OnDeviceLLM(manifest_from_file("jumi-1", str(model)))
    assert slot3.loaded is False  # shipped phone state: no runner


def test_manifest_schema_and_families_unchanged():
    fields = [f.name for f in dataclasses.fields(ModelManifest)]
    assert fields == ["model_id", "path", "quant", "backend"]
    assert MODEL_FAMILY["jumi-1"] == {
        "params_b": 4,
        "footprint_gb": 3.0,
        "quant": "Q4_K_M",
    }
    assert BACKENDS == {
        "android": "NNAPI",
        "ios": "CoreML",
        "windows": "DirectML",
        "linux": "CPU",
    }


def test_frozen_wire_unchanged_through_bridge_slot():
    _reset()
    try:
        st = android_bridge.install_on_device_slot(
            "jumi-1", "/data/user/0/dev.jumi.voice/files/models/jumi-1.gguf"
        )
        assert st["loaded"] is False  # honest-empty shipped slot
        out = android_bridge.handle("hello jumi", False)
        assert set(out) == {"spoken", "status", "pending_token"}  # frozen wire
        assert out["status"] == "unknown"
        assert "model configured" in out["spoken"]
    finally:
        _reset()

def test_audit_and_inventory_slice23_records():
    root = _repo_root()
    section = _slice23_section(root)
    flat = _norm(section)

    assert LLAMA_PIN in section
    assert "ggml-org/llama.cpp" in section
    assert "MIT" in section
    assert LLAMA_LICENSE_BLOB in section
    assert "1078" in section
    assert "delta none" in flat
    # Part A: KleidiAI FetchContent, provenance, license (audit only).
    assert "KleidiAI" in section
    assert "v1.32.0" in section
    assert KLEIDIAI_MD5 in section
    assert "FetchContent" in section
    assert KLEIDIAI_URL in section
    assert "ARM-software/kleidiai" in section
    assert "gitlab.arm.com/kleidi/kleidiai" in section
    assert "read-only mirror" in flat
    assert KLEIDIAI_TAG_OBJECT in section
    assert "LICENSES/Apache-2.0.txt" in section
    assert "LICENSES/BSD-3-Clause.txt" in section
    assert KLEIDIAI_APACHE_BLOB in section
    assert KLEIDIAI_BSD_BLOB in section
    assert KLEIDIAI_APACHE_SHA256 in section
    assert KLEIDIAI_BSD_SHA256 in section
    assert "10280" in section
    assert "1460" in section
    assert "<year> <owner>" in section
    assert "un-filled template" in flat
    assert "Fujitsu" in section
    assert "Meta Platforms" in section
    assert "tarball itself was NOT downloaded" in flat
    assert "GGML_CPU_KLEIDIAI OFF" in section
    assert "performance cost of the OFF fallback is unproven" in flat
    # Part B: llama-common download/http trim surface.
    assert "download.cpp" in section
    assert "hf-cache.cpp" in section
    assert "http.h" in section
    assert "cpp-httplib" in section and "PRIVATE" in section
    assert "vendor::nlohmann" in section
    assert "vendor::sheredom" in section
    assert "BUILD_SHARED_LIBS" in section
    assert "common_download_file_single" in section
    assert "common_remote_get_content" in section
    assert "common_download_run_tasks" in section
    assert "common_download_get_hf_plan" in section
    assert "common_download_resolve_path" in section
    assert "common_docker_resolve_model" in section
    assert "auth.docker.io" in section
    assert "get_repo_files" in section
    assert "common_http_client" in section
    assert "CPPHTTPLIB_OPENSSL_SUPPORT" in section
    assert "HTTP_PROXY" in section
    assert "NO_PROXY" in section
    assert "arg.cpp" in section
    assert "preset.cpp" in section
    assert "common_models_handler_apply" in section
    assert "LLAMA_BUILD_SERVER" in section
    assert "file-lock.cpp" in section
    assert "NOT verified" in section
    assert "ZERO" in section
    assert "trim" in flat

    # Carried slice-21/22 findings.
    assert "ggml_abort_callback" in section
    assert "llama_set_abort_callback" in section
    assert "CPU execution" in flat
    assert "llama_sampler_init_grammar" in section
    assert "top_k = 40" in section
    assert "top_p = 0.95" in section
    assert "min_p = 0.05" in section
    assert "temp = 0.80" in section
    assert "sparams.temp = temp" in section
    assert "silently inherited" in flat
    assert "llama_model_chat_template" in section
    assert "CHATML" in section
    assert "use_jinja=false" in section
    assert "GGUF-internal" in section
    assert "android_armv8.0_1" in section
    assert "android_armv9.2_2" in section
    assert "7 Android CPU backend variants" in flat
    assert "unclamped" in section
    # Rankings unchanged, precise audit-only wording.
    assert "GO-WITH-CONDITIONS" in section
    assert "llama.cpp remains rank 1" in flat
    assert "No candidate is vendored or integrated" in flat
    assert "loaded=False" in section
    assert "filesDir/models/jumi-1.gguf" in section
    assert "smolagents 1.23.0" in section
    assert "actually reused as a library" in flat
    assert LITERTLM_PIN in section
    assert ORT_PIN in section
    assert "rank 2" in flat and "rank 3" in flat
    assert "MediaPipe" in section and "NO-GO" in section
    assert "test_beast_slice23.py" in section
    assert "Not a device claim" in flat
    assert "Not read:" in section
    assert "native core" in flat

    record = _slice23_record(root)
    rflat = _norm(record)
    assert LLAMA_PIN in record
    assert "ggml-org/llama.cpp" in record
    assert "MIT" in record
    assert LLAMA_LICENSE_BLOB in record
    assert "KleidiAI" in record and "v1.32.0" in record
    assert KLEIDIAI_MD5 in record
    assert KLEIDIAI_URL in record
    assert "ARM-software/kleidiai" in record
    assert KLEIDIAI_TAG_OBJECT in record
    assert KLEIDIAI_APACHE_BLOB in record
    assert KLEIDIAI_BSD_BLOB in record
    assert KLEIDIAI_APACHE_SHA256 in record
    assert KLEIDIAI_BSD_SHA256 in record
    assert "un-filled template" in rflat
    assert "NOT downloaded" in record
    assert "GGML_CPU_KLEIDIAI OFF" in record
    assert "download.cpp" in record
    assert "arg.cpp" in record and "preset.cpp" in record
    assert "common_download_run_tasks" in record
    assert "get_repo_files" in record
    assert "HTTP_PROXY" in record
    assert "common_models_handler_apply" in record
    assert "ggml_abort_callback" in record
    assert "llama_set_abort_callback" in record
    assert "llama_model_chat_template" in record
    assert "CHATML" in record
    assert "top_k = 40" in record
    assert "silently inherited" in rflat
    assert "unclamped" in record
    assert "GO-WITH-CONDITIONS" in record
    assert "rank 1 remains" in rflat
    assert LITERTLM_PIN in record
    assert ORT_PIN in record
    assert "audit only" in rflat
    assert "slot still honestly empty (loaded=False)" in rflat
    assert "still only smolagents 1.23.0 is actually reused as a library" in rflat
    assert "no candidate is vendored" in rflat
    assert "`THIRD_PARTY_NOTICES.md` untouched" in rflat
    assert "Not a device claim" in rflat
    assert "test_beast_slice23.py" in record
    assert "scope-header" in rflat
    assert "test_beast_slice22.py" in record

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 23, `test_beast_slice23.py` additionally checks"
        in _norm(inventory)
    )


def test_no_llamacpp_integration_in_executable_surfaces():
    root = _repo_root()

    gradle = (
        root / "platform/android-voice/app/build.gradle.kts"
    ).read_text(encoding="utf-8")
    script = (
        root / "platform/android-voice/scripts/fetch_deps.sh"
    ).read_text(encoding="utf-8")
    workflow = (root / ".github/workflows/android-build.yml").read_text(
        encoding="utf-8"
    )
    runtime_py = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted((_android(root) / "python/jumi_runtime").glob("*.py"))
    )

    # Baseline (slice 23 start, grep-verified): zero hits for these
    # tokens in every executable surface below. This audit adds none.
    # (The pre-existing slot path filesDir/models/jumi-1.gguf in the
    # Kotlin transport is not in these surfaces and is untouched.)
    forbidden = (
        "llama.cpp",
        "llama_cpp",
        "ggml",
        "ai_chat",
        "com.arm.aichat",
        "InferenceEngine",
        "llama.android",
        "KLEIDIAI",
        "KleidiAI",
        "kleidiai",
        "GGML_", 
    )
    # Slice 44 supersedes this audit-only no-token guard: the Route A
    # integration now legitimately carries these tokens in Gradle/
    # workflow/runtime (guarded exactly by test_beast_slice44.py).
    # fetch_deps.sh must still stay clean: source is vendored in-repo,
    # never downloaded. Other surfaces' asserts removed accordingly.
    for token in forbidden:
        assert token not in script, f"llama.cpp token in fetch_deps.sh: {token}"

    # Existing build shape untouched by this slice.
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'implementation(files("libs/sherpa-onnx.aar"))' in gradle
    assert "test_beast_slice22.py" in _discovered_test_names()
    assert "test_beast_slice23.py" in _discovered_test_names()


def test_no_tracked_model_or_runner_binaries():
    root = _repo_root()
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert tracked
    for path in tracked:
        assert not path.endswith(
            (".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm", ".task")
        ), path
    tracked_assets = [p for p in tracked if "app/src/main/assets/" in p]
    assert tracked_assets == [
        "platform/android-voice/app/src/main/assets/third_party_notices.md"
    ]


def test_prior_guards_intact_en_exclusion_and_notices():
    root = _repo_root()

    # Slice-11 EN exclusion + 9-entry manifest intact.
    script = (
        root / "platform/android-voice/scripts/fetch_deps.sh"
    ).read_text(encoding="utf-8")
    assert "EN_BASE" not in script
    assert "sherpa-onnx-whisper-small.en" not in script
    assert "asr/en" not in script
    assert "INTENTIONALLY NOT FETCHED" in script
    assert EN_REVISION in script
    manifest = (
        root / "platform/android-voice/ASSET_SHA256SUMS.txt"
    ).read_text(encoding="utf-8")
    entries = [line for line in manifest.splitlines() if line.strip()]
    assert len(entries) == 9
    assert "asr/en/" not in manifest and "small.en" not in manifest

    # Notices untouched by this slice (exact SHA-256 + size, root==asset).
    root_bytes = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    asset_bytes = (_android(root) / "assets/third_party_notices.md").read_bytes()
    assert root_bytes == asset_bytes
    assert len(root_bytes) == NOTICES_BYTES
    assert hashlib.sha256(root_bytes).hexdigest() == NOTICES_SHA256


def test_kotlin_still_installs_honest_empty_slot():
    root = _repo_root()
    kt = (
        _android(root) / "java/dev/jumi/voice/ChaquopyVoiceTransport.kt"
    ).read_text(encoding="utf-8")
    assert "install_on_device_slot" in kt and "jumi-1.gguf" in kt
    _reset()
    try:
        st = android_bridge.install_on_device_slot(
            "jumi-1", "/data/user/0/dev.jumi.voice/files/models/jumi-1.gguf"
        )
        assert st["loaded"] is False
    finally:
        _reset()
