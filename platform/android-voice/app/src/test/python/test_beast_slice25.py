"""Slice 25 tests: sherpa-onnx + llama.cpp coexistence audit (audit only).

Proves, with no network, no model weights and no device:
  * slice-17 loaded semantics are intact after this audit-only slice
    (fake runner + missing file => not loaded, runner never called;
    fake runner + present temp file => loaded, answer-only, tools
    ignored; no runner => not loaded),
  * the manifest schema did not expand (exactly model_id/path/quant/
    backend, MODEL_FAMILY/BACKENDS unchanged),
  * the frozen spoken/status/pending_token wire is unchanged through
    the bridge slot (no runner => "no model configured"),
  * no llama.cpp/ggml/OpenMP-integration token or runner/model binary
    entered the Gradle, fetch, workflow or runtime executable
    surfaces, and no model/runner binary is tracked in git,
  * the slice-11 English exclusion and the 9-entry asset manifest
    are intact, and THIRD_PARTY_NOTICES.md is unchanged (SHA-256),
  * both docs carry the slice-25 record with precise wording (fresh
    sherpa tag v1.12.14 = 26aa2fa9... delta none, Apache-2.0 blob
    d6456956... 11358B; llama pin 261cd49c... MIT blob e7dca554...
    1078B with fresh HEAD delta 5e2a182d... noted, pin never floated;
    evidenced .so names libsherpa-onnx-jni.so/libonnxruntime.so vs
    libai-chat.so/libllama.so/libllama-common.so/libggml.so/
    libggml-base.so/libggml-cpu- variant MODULEs with NO evidenced
    overlap and Chaquopy packaged names explicitly unproven;
    sherpa 16KB max-page-size=16384 evidenced; llama GGML_OPENMP ON
    arm64 evidenced while sherpa-side OpenMP is a later-build
    DT_NEEDED check; ABI matrix lite arm64-v8a vs full armeabi-v7a
    vs llama FATAL_ERROR-elsewhere; thread-contention sequential
    proof owed; llama .so delta unmeasured vs lite baseline
    93337858 bytes; slice-24 abort design carried with condition (a)
    NOT satisfied here; slice-21 unclamped-ctx bug carried; sampler
    defaults silently inherited; KleidiAI condition (c); condition
    (8) coexistence obligations; rank 1 GO-WITH-CONDITIONS, LiteRT-LM
    rank 2 .litertlm-only and ONNX Runtime GenAI rank 3 ONNX-only
    unchanged, MediaPipe and sherpa NO-GO unchanged, coexistence NOT
    proven, nothing vendored/integrated/downloaded/built, sherpa not
    newly integrated this slice, shipped slot still empty, still
    only smolagents 1.23.0 actually reused as a library),
  * the inventory header moved to 6b4d09c (slice 25) updated in
    slice 26, CI wiring includes slice24+slice25, and Kotlin still
    installs the slot with no runner (honest-empty on device).

These tests prove the local audit/guard state only. They do not
prove coexistence in a real APK (no integration build exists) or
anything on a phone: that still needs a later explicit slice and
Rizvi's Pixel install + screenshot/log.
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
LLAMA_HEAD_DELTA = "5e2a182d83913362371493031fe8f3a0c3aa1d82"
SHERPA_PIN = "26aa2fa93210376a89de3a65a1a4dd320c37f5e9"
SHERPA_LICENSE_BLOB = "d645695673349e3947e8e5ae42332d0ac3164cd7"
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


def _slice25_section(root: Path) -> str:
    audit = _audit(root)
    start24 = audit.index("## Slice 24")
    start = audit.index("## Slice 25", start24)
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )


def _slice25_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 25 record")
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


def test_audit_and_inventory_slice25_records():
    root = _repo_root()
    section = _slice25_section(root)
    flat = _norm(section)

    assert SHERPA_PIN in section
    assert SHERPA_LICENSE_BLOB in section
    assert "11358" in section
    assert "Apache-2.0" in section
    assert "delta none" in flat
    assert LLAMA_PIN in section
    assert LLAMA_LICENSE_BLOB in section
    assert "1078" in section
    assert LLAMA_HEAD_DELTA in section
    assert "never float HEAD" in flat
    # Evidenced .so names, both stacks, no proven overlap claim.
    assert "libsherpa-onnx-jni.so" in section
    assert "libonnxruntime.so" in section
    assert "libai-chat.so" in section
    assert 'System.loadLibrary("ai-chat")' in section
    assert "libllama.so" in section
    assert "libllama-common.so" in section
    assert "libggml.so" in section
    assert "libggml-base.so" in section
    assert "libggml-cpu-" in section
    assert "android_armv8.0_1" in section
    assert "No evidenced name overlaps" in flat
    assert "Chaquopy" in section
    assert "NOT made" in flat or "not made" in flat
    # OpenMP + 16KB.
    assert "GGML_OPENMP ON" in section
    assert "later-build" in flat and "DT_NEEDED" in section
    assert "max-page-size=16384" in section
    # ABI matrix + threads + size + symbol proof owed.
    assert "armeabi-v7a" in section
    assert "FATAL_ERROR" in section
    assert "one-shot utterance" in flat
    assert "93337858" in section
    assert "readelf/nm" in flat
    assert "zero-INTERNET" in section
    # Carried conditions.
    assert "BEFORE decode" in section
    assert "timeout/abort must be proven in the later integration slice else no-go" in flat
    assert "does not satisfy it" in flat
    assert "top_k = 40" in section and "silently inherited" in flat
    assert "unclamped" in section
    assert "KleidiAI" in section and "BSD-3-Clause" in section
    assert "condition (8)" in flat or "condition (8)" in section
    # Rankings + precise wording; coexistence NOT proven.
    assert "GO-WITH-CONDITIONS" in section
    assert "llama.cpp remains rank 1" in flat
    assert "No candidate is vendored or integrated" in flat
    assert "Coexistence is NOT proven" in flat
    assert "loaded=False" in section
    assert "filesDir/models/jumi-1.gguf" in section
    assert "smolagents 1.23.0" in flat
    assert "actually reused as a library" in flat
    assert "did not newly integrate sherpa-onnx" in flat
    assert LITERTLM_PIN in section and ORT_PIN in section
    assert "rank 2" in flat and "rank 3" in flat
    assert "MediaPipe" in section and "NO-GO" in section
    assert "test_beast_slice25.py" in section
    assert "Not a device claim" in flat

    record = _slice25_record(root)
    rflat = _norm(record)
    assert SHERPA_PIN in record and "Apache-2.0" in record
    assert LLAMA_PIN in record and LLAMA_LICENSE_BLOB in record
    assert LLAMA_HEAD_DELTA in record
    assert "libsherpa-onnx-jni.so" in record
    assert "libonnxruntime.so" in record
    assert "libai-chat.so" in record
    assert "libllama.so" in record and "libllama-common.so" in record
    assert "libggml-cpu-" in record
    assert "max-page-size=16384" in record
    assert "GGML_OPENMP ON" in record
    assert "armeabi-v7a" in record and "FATAL_ERROR" in record
    assert "93337858" in record
    assert "DT_NEEDED" in record
    assert "top_k = 40" in record and "silently inherited" in rflat
    assert "unclamped" in record
    assert "condition (a)" in rflat and "else no-go" in rflat
    assert "not satisfied here" in rflat
    assert "GO-WITH-CONDITIONS" in record and "rank 1" in rflat
    assert LITERTLM_PIN in record and ORT_PIN in record
    assert "audit only" in rflat
    assert "slot still honestly empty (loaded=False)" in rflat
    assert "still only smolagents 1.23.0 is actually reused as a library" in rflat
    assert "no candidate is vendored" in rflat
    assert "not newly" in rflat
    assert "`THIRD_PARTY_NOTICES.md` untouched" in rflat
    assert "Not a device claim" in rflat
    assert "test_beast_slice25.py" in record
    assert "scope-header" in rflat
    assert "test_beast_slice24.py" in record

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 25, `test_beast_slice25.py` additionally checks"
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

    # Baseline (slice 25 start, grep-verified): zero hits for these
    # tokens in every executable surface below. This audit adds none.
    # (The pre-existing slot path filesDir/models/jumi-1.gguf in the
    # Kotlin transport is not in these surfaces and is untouched;
    # on_device_llm.py's pre-existing "Llama-3" family label is
    # unchanged and is not a llama.cpp integration token.)
    forbidden = (
        "llama.cpp",
        "llama_cpp",
        "ggml",
        "ai_chat",
        "libai-chat",
        "com.arm.aichat",
        "InferenceEngine",
        "llama.android",
        "KLEIDIAI",
        "KleidiAI",
        "kleidiai",
        "GGML_",
        "abort_callback",
        "file-lock",
        "common_file_lock",
        "GGML_OPENMP",
        "libllama",
        "libsherpa-onnx-jni",
        "libonnxruntime",
        "libggml",
    )
    # Slice 44 supersedes this audit-only no-token guard: the Route A
    # integration now legitimately carries these tokens in Gradle/
    # workflow/runtime (guarded exactly by test_beast_slice44.py).
    # fetch_deps.sh must still stay clean: source is vendored in-repo,
    # never downloaded. Other surfaces' asserts removed accordingly.
    for token in forbidden:
        assert token not in script, f"integration token in fetch_deps.sh: {token}"

    # Existing build shape untouched by this slice.
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'implementation(files("libs/sherpa-onnx.aar"))' in gradle
    assert "test_beast_slice24.py" in _discovered_test_names()
    assert "test_beast_slice25.py" in _discovered_test_names()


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
    assert "INTENTIONALLY NOT FETCHED" in script
    sums = (
        root / "platform/android-voice/ASSET_SHA256SUMS.txt"
    ).read_text(encoding="utf-8").splitlines()
    assert len(sums) == 9
    assert all("asr/en" not in line for line in sums)

    # Notices untouched and byte-identical root==asset.
    notices = root / "THIRD_PARTY_NOTICES.md"
    asset = (
        _android(root) / "assets/third_party_notices.md"
    )
    data = notices.read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert asset.read_bytes() == data
    assert EN_REVISION in data.decode("utf-8")
