"""Slice 27 tests: llama.cpp pin-vs-fresh-HEAD delta assessment.

Audit only. Proves, with no network, no model weights and no device:
  * slice-17 loaded semantics intact (fake runner + missing file =>
    not loaded, runner never called; fake runner + present temp file
    => loaded, answer-only, tools ignored; no runner => not loaded),
  * manifest schema unchanged (model_id/path/quant/backend only,
    MODEL_FAMILY/BACKENDS unchanged),
  * frozen spoken/status/pending_token wire unchanged through the
    bridge slot (no runner => "no model configured"),
  * audit + inventory carry the slice-27 record at evidenced level
    only: audit target remains exact pin 261cd49c... (LICENSE MIT
    blob e7dca554... 1078B), fresh HEAD 5e2a182d... recorded as
    delta only, NEVER float HEAD, never the audit target; compare
    API ahead_by 3 / behind_by 0 / total_commits 3 / files 5, all
    OpenCL backend files (ggml-opencl.cpp, gemv_noshuffle_q4_k_f32.cl,
    quant_a_q8_1.cl, ops.h, mul_mat_adreno.cpp); recursive-tree blob
    diff 5675 entries both sides, truncated false both, zero
    Jumi-relevant changed paths incl. all 98 examples/llama.android/
    files and llama.h / ggml-cpu abort-poll / common sampling+chat+
    download+http+file-lock / backend-DL / KleidiAI CMake blobs
    identical; abort/timeout unchanged with no new timeout/cancel
    API evidenced, slice-24 BEFORE decode design carried with
    condition (a) still owed; sampling top_k = 40 silently
    inherited; chat-template condition (b); armeabi FATAL_ERROR
    still present; slice-21 unclamped ctx bug still present in the
    example bridge; download/http/file-lock trim surface, 7
    backend-DL variants and licenses unchanged; no slice 21-26
    condition invalidated; verdict KEEP-PIN with pin NOT moved
    regardless of verdict; rank 1 GO-WITH-CONDITIONS, LiteRT-LM
    rank 2 .litertlm-only, ORT GenAI rank 3 ONNX-only,
    MediaPipe/sherpa NO-GO unchanged; coexistence NOT proven;
    nothing vendored/integrated/downloaded/built; sherpa not newly
    integrated; shipped slot loaded=False; still only smolagents
    1.23.0 actually reused as a library; explicit not-read list
    (no file bodies at fresh HEAD were read),
  * no llama.cpp/OpenCL .so or token entered Gradle, fetch,
    workflow or runtime, and no model/runner binary tracked,
  * slice-11 EN exclusion + 9-entry manifest intact, notices
    unchanged (268170B, SHA-256), inventory header at 6e3921e
    (slice 26) updated in slice 27, CI wiring includes
    slice26+slice27.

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
LLAMA_COMMIT_1 = "539e713d69f5551e4babf0959c5745b798f59366"
LLAMA_COMMIT_2 = "9e3fbd30fd3a8d5e4d09049115a1a2289b29d168"
LLAMA_H_BLOB = "b4a6ee628e7ced63793a28911ad9ea01cb47c234"
GGML_CPU_C_BLOB = "2dcb345ae7ac9bb1ba68a41dd44c5b6b9d7afdb0"
AI_CHAT_BLOB = "33151203577657cf09a1aa2272260873670ec10d"
GGML_CPU_CMAKE_BLOB = "172789bd70fa474948fadb67edf7af365a093d9f"
SAMPLING_BLOB = "078bfd984f424573199841633a7fb419ea5d5591"
CHAT_BLOB = "6420652ef3b2eca3d99fa830eaf3b1215c553a2d"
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
OPENCL_CHANGED = (
    "ggml/src/ggml-opencl/ggml-opencl.cpp",
    "ggml/src/ggml-opencl/kernels/gemv_noshuffle_q4_k_f32.cl",
    "ggml/src/ggml-opencl/kernels/quant_a_q8_1.cl",
    "ggml/src/ggml-opencl/ops.h",
    "ggml/src/ggml-opencl/ops/mul_mat_adreno.cpp",
)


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


def _slice27_section(root: Path) -> str:
    audit = _audit(root)
    start26 = audit.index("## Slice 26", audit.index("## Slice 25"))
    start = audit.index("## Slice 27", start26)
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )


def _slice27_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 27 record")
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


def test_audit_and_inventory_slice27_records():
    root = _repo_root()
    section = _slice27_section(root)
    flat = _norm(section)

    # Pin stays the audit target; HEAD is delta only, never floated.
    assert LLAMA_PIN in section
    assert LLAMA_LICENSE_BLOB in section
    assert "1078" in section
    assert "MIT" in section
    assert LLAMA_HEAD_DELTA in section
    assert "NEVER float HEAD" in flat
    assert "fresh HEAD is never the audit target" in flat
    assert "pin is NOT moved in this slice regardless of the verdict" in flat
    # Compare-API delta: 3 commits, 5 files, all OpenCL backend.
    assert "ahead_by 3" in flat
    assert "behind_by 0" in flat
    assert "total_commits 3" in flat
    assert "files 5" in flat
    assert LLAMA_COMMIT_1 in section
    assert LLAMA_COMMIT_2 in section
    for name in OPENCL_CHANGED:
        assert name in section, name
    assert "5675 entries" in flat
    assert "truncated false both" in flat
    # Jumi-relevant blobs identical pin vs HEAD.
    for blob in (
        LLAMA_H_BLOB,
        GGML_CPU_C_BLOB,
        AI_CHAT_BLOB,
        GGML_CPU_CMAKE_BLOB,
        SAMPLING_BLOB,
        CHAT_BLOB,
    ):
        assert blob in section, blob
    assert "98 files" in section
    assert "blob-unchanged" in flat
    assert "blob-identical" in flat
    # Per-surface answers carried unchanged from slices 21-26.
    assert "no new timeout/cancel API is evidenced in the delta" in flat
    assert "BEFORE decode" in section
    assert "timeout/abort must be proven in the later integration slice else no-go" in flat
    assert "does not satisfy it" in flat
    assert "top_k = 40" in section and "silently inherited" in flat
    assert "condition (b)" in flat
    assert "FATAL_ERROR is still present" in flat
    assert "unclamped" in section
    assert "still present in the example bridge" in flat
    assert "condition (c) resolves" in flat
    assert "File-lock goes with the download trim" in flat
    assert "licenses/LICENSE-jsonhpp" in section
    assert "vendor/wuffs/LICENSE" in section
    assert "No slice 21-26 condition" in flat
    assert "is invalidated by this delta" in flat
    assert "93337922" in section
    # Not-read list is explicit: blob identity, not re-reads.
    assert "No file bodies at fresh HEAD were read" in flat
    assert "NOT re-read" in flat
    # Verdict + precise wording; coexistence NOT proven.
    assert "KEEP-PIN" in section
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
    assert "test_beast_slice27.py" in section
    assert "Not a device claim" in flat

    record = _slice27_record(root)
    rflat = _norm(record)
    assert LLAMA_PIN in record
    assert LLAMA_HEAD_DELTA in record
    assert LLAMA_LICENSE_BLOB in record
    assert "1078" in record
    assert "KEEP-PIN" in record
    assert "pin NOT moved regardless of verdict" in rflat
    assert "NEVER float HEAD" in rflat
    assert "never the audit target" in rflat
    assert "ahead_by 3" in rflat and "behind_by 0" in rflat
    assert "total_commits 3" in rflat
    assert LLAMA_COMMIT_1 in record and LLAMA_COMMIT_2 in record
    for name in OPENCL_CHANGED:
        assert name in record, name
    assert "5675 entries both sides, truncated false both" in rflat
    for blob in (LLAMA_H_BLOB, GGML_CPU_C_BLOB, AI_CHAT_BLOB, GGML_CPU_CMAKE_BLOB):
        assert blob in record, blob
    assert "all 98 files" in rflat
    assert "blob-identical" in rflat
    assert "top_k = 40" in rflat and "silently inherited" in rflat
    assert "condition b" in rflat and "condition c" in rflat
    assert "condition (a) still owed" in rflat or "condition (a)" in rflat
    assert "FATAL_ERROR still present" in rflat
    assert "unclamped ctx bug still present" in rflat
    assert "93337922" in record
    assert "GO-WITH-CONDITIONS" in record and "rank 1" in rflat
    assert LITERTLM_PIN in record and ORT_PIN in record
    assert "audit only" in rflat
    assert "slot still honestly empty (loaded=False)" in rflat
    assert "still only smolagents 1.23.0 is actually reused as a library" in rflat
    assert "no candidate is vendored" in rflat
    assert "not newly integrated this slice" in rflat
    assert "coexistence still NOT proven" in rflat
    assert "`THIRD_PARTY_NOTICES.md` untouched" in rflat
    assert "Not a device claim" in rflat
    assert "test_beast_slice27.py" in record
    assert "scope-header" in rflat
    assert "test_beast_slice26.py" in record

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 27, `test_beast_slice27.py` additionally checks"
        in _norm(inventory)
    )


def test_no_llama_opencl_integration_in_executable_surfaces():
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

    # Baseline (slice 27 start, grep-verified): zero hits for these
    # tokens in every executable surface below. This audit adds none.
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
        "libggml",
        "ggml-opencl",
        "ggml_opencl",
        "mul_mat_adreno",
        "quant_a_q8_1",
        "gemv_noshuffle",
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
    assert "extractPackages" not in gradle
    assert "test_beast_slice26.py" in _discovered_test_names()
    assert "test_beast_slice27.py" in _discovered_test_names()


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
