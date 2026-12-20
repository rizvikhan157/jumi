"""Slice 30 tests: LiteRT-LM pin-vs-fresh-HEAD delta assessment.

Audit only. Proves, with no network, no model weights and no device:
  * slice-17 loaded semantics intact (fake runner + missing file =>
    not loaded, runner never called; fake runner + present temp file
    => loaded, answer-only, tools ignored; no runner => not loaded),
  * manifest schema unchanged (model_id/path/quant/backend only,
    MODEL_FAMILY/BACKENDS unchanged),
  * frozen spoken/status/pending_token wire unchanged through the
    bridge slot (no runner => "no model configured"),
  * audit + inventory carry the slice-30 record at evidenced level
    only: audit target remains exact pin 61c2248d... (LICENSE
    Apache-2.0 blob 261eeb9e... 11357B), fresh HEAD 4491d04a...
    recorded as delta only, NEVER float HEAD, never the audit
    target; compare API ahead_by 3 / behind_by 0 / total_commits 3 /
    files 50 (FST/GemmaModelConstraintProvider purge +
    --experimental_gpu_kernel_batch_size CLI flag); recursive-tree
    blob diff pin 2445 entries / HEAD 2424 entries, truncated false
    both, 17 removed + 33 modified blobs = 50, zero Kotlin/LICENSE/
    Maven-doc changes (all 22 .kt, LICENSE, getting_started.md,
    dependency_maven_integration.md, Kotlin/JNI BUILD blobs
    identical); automaticToolCalling still defaults true (force
    false + empty tools stands), still no Kotlin timeout API
    evidenced (wrapper timeout via cancelProcess stands), Maven
    coordinate com.google.ai.edge.litertlm:litertlm-android unchanged
    (pin exact, never latest.release), .litertlm + chatTemplate and
    SamplerConfig bounds unchanged, Kotlin network/telemetry greps
    carried by blob identity with native bodies NOT read; no
    slice-19 condition invalidated; verdict KEEP-PIN with pin NOT
    moved regardless of verdict; rank 1 llama GO-WITH-CONDITIONS,
    LiteRT-LM rank 2 .litertlm-only, ORT GenAI rank 3 ONNX-only,
    MediaPipe/sherpa-as-runner NO-GO unchanged; coexistence NOT
    proven; nothing vendored/integrated/downloaded/built; sherpa not
    newly integrated; shipped slot loaded=False; still only
    smolagents 1.23.0 actually reused as a library; explicit
    not-read list (no file bodies at fresh HEAD were read),
  * no LiteRT-LM token entered Gradle, fetch, workflow or runtime,
    and no model/runner binary tracked,
  * slice-11 EN exclusion + 9-entry manifest intact, notices
    unchanged (271097B, SHA-256 ad0869f5...), inventory header at
    5d60e1c (slice 29) updated in slice 30, CI wiring includes
    slice29+slice30.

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
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
LITERTLM_LICENSE_BLOB = "261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64"
LITERTLM_HEAD_DELTA = "4491d04ab93a83543d997944540b3a8f503eb712"
LITERTLM_COMMIT_1 = "644308d784aed7e670f1705fbc8f407ed85938f0"
LITERTLM_COMMIT_2 = "73da6b250a1dbcf467a02ae22e055231b3110fea"
ENGINE_BLOB = "ed56d517d44cc50f5b19913c0e76eadd28771c37"
CONVERSATION_BLOB = "aa4a9d38b06014f15c185fdb28ab6323ccf381c1"
SESSION_BLOB = "a6aebfdb76a22c19d6e47e998b50af524d40f6d1"
CONFIG_BLOB = "3f9953b5c893da36c591349263c254409927cb07"
MESSAGE_BLOB = "e59fab0e6942876d34bfed611026428f1139e242"
TOOL_BLOB = "13c1bbe319579f2d8d631ffaa7ff71c2191ecc1a"
RESPONSE_FORMAT_BLOB = "61c859faaa227706c5e146f5dcf0b3e61487055c"
NATIVE_LOADER_BLOB = "3516b25c55ec6a2c30c79a0d8280750db662f759"
GETTING_STARTED_BLOB = "fb1722e1422c801eba12ad3a55af11c3be5f7390"
MAVEN_DOC_BLOB = "c52ec2475f74c5dca7c6a5d2108114362ee99aae"
KOTLIN_BUILD_BLOB = "bfe625b2377258b3a72793042879bb0a5f5c2004"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
# Slice 40 supersedes that guard with the 25-entry pip-companion state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = (
    "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
)
NOTICES_BYTES = 347634
REMOVED_BLOBS = (
    "cmake/patches/stubs/gemma_model_constraint_provider.cc",
    "prebuilt/android_arm64/libGemmaModelConstraintProvider.so",
    "prebuilt/android_x86_64/libGemmaModelConstraintProvider.so",
    "prebuilt/ios_arm64/libGemmaModelConstraintProvider.dylib",
    "prebuilt/linux_arm64/libGemmaModelConstraintProvider.so",
    "prebuilt/windows_arm64/libGemmaModelConstraintProvider.dll",
    "runtime/components/constrained_decoding/fst_constraint_config.h",
    "runtime/components/constrained_decoding/gemma_model_constraint_provider.h",
    "runtime/components/constrained_decoding/proto/BUILD",
)
MODIFIED_BLOBS = (
    "runtime/components/constrained_decoding/BUILD",
    "runtime/components/constrained_decoding/constraint_provider_config.h",
    "runtime/conversation/model_data_processor/gemma4_data_processor.cc",
    "runtime/conversation/model_data_processor/function_gemma_data_processor.cc",
    "runtime/engine/engine_settings.cc",
    "runtime/engine/litert_lm_main.cc",
    "runtime/engine/shared_flags.cc",
    "build_config/BUILD",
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


def _slice30_section(root: Path) -> str:
    audit = _audit(root)
    start29 = audit.index("## Slice 29", audit.index("## Slice 28"))
    start = audit.index("## Slice 30", start29)
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )


def _slice30_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 30 record")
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


def test_audit_and_inventory_slice30_records():
    root = _repo_root()
    section = _slice30_section(root)
    flat = _norm(section)

    # Pin stays the audit target; HEAD is delta only, never floated.
    assert LITERTLM_PIN in section
    assert LITERTLM_LICENSE_BLOB in section
    assert "11357" in section
    assert "Apache-2.0" in section
    assert LITERTLM_HEAD_DELTA in section
    assert "NEVER float HEAD" in flat
    assert "Fresh HEAD is delta only, never the audit target" in flat
    assert "pin is NOT moved in this slice regardless of the verdict" in flat
    # Compare-API delta: 3 commits, 50 files, native purge + CLI flag.
    assert "ahead_by 3" in flat
    assert "behind_by 0" in flat
    assert "total_commits 3" in flat
    assert "files 50" in flat
    assert LITERTLM_COMMIT_1 in section
    assert LITERTLM_COMMIT_2 in section
    for name in REMOVED_BLOBS:
        assert name in section, name
    for name in MODIFIED_BLOBS:
        assert name in section, name
    assert "2445 entries" in flat
    assert "2424 entries" in flat
    assert "truncated false both" in flat
    # Jumi-relevant blobs identical pin vs HEAD.
    for blob in (
        ENGINE_BLOB,
        CONVERSATION_BLOB,
        SESSION_BLOB,
        CONFIG_BLOB,
        MESSAGE_BLOB,
        TOOL_BLOB,
        RESPONSE_FORMAT_BLOB,
        NATIVE_LOADER_BLOB,
        GETTING_STARTED_BLOB,
        MAVEN_DOC_BLOB,
        KOTLIN_BUILD_BLOB,
    ):
        assert blob in section, blob
    assert "All 22 `.kt` files" in section
    assert "blob-unchanged" in flat
    assert "blob-identical" in flat
    # Per-surface answers carried unchanged from slice 19.
    assert "automaticToolCalling still defaults to true" in flat
    assert "automaticToolCalling=false" in section
    assert "ToolManager.execute" in section
    assert "never wire ToolManager.execute to real tools" in flat
    assert "cancelProcess" in section
    assert "Still no Kotlin timeout API" in flat
    assert "com.google.ai.edge.litertlm:litertlm-android" in section
    assert "pin an exact version, never latest.release" in flat
    assert ".litertlm" in section and "chatTemplate" in section
    assert "SamplerConfig" in section
    assert "maxOutputToken" in section
    assert "zero hits besides license-header links" in flat
    assert "native" in flat and "NOT proven" in flat
    # Carried llama conditions + verdict wording.
    assert "BEFORE decode" in section
    assert "condition (a)" in flat
    assert "does not satisfy it" in flat
    assert "top_k = 40" in section and "silently inherited" in flat
    assert "condition (b)" in flat
    assert "condition (c)" in flat
    assert "unclamped" in section
    assert "93339862" in section
    assert "No slice-19 condition" in flat
    assert "is invalidated by this delta" in flat
    # Not-read list is explicit: blob identity, not re-reads.
    assert "No file bodies at fresh HEAD were read" in flat
    assert "NOT re-read" in flat
    # Verdict + precise wording; coexistence NOT proven.
    assert "KEEP-PIN" in section
    assert "NEW-PIN-CANDIDATE-NEEDS-REAUDIT is" in flat
    assert "not triggered" in flat
    assert "GO-WITH-CONDITIONS" in section
    assert "llama.cpp remains rank 1" in flat
    assert "no candidate is vendored or integrated" in flat
    assert "Coexistence is NOT proven" in flat
    assert "loaded=False" in section
    assert "filesDir/models/jumi-1.gguf" in section
    assert "smolagents 1.23.0" in flat
    assert "actually reused as a library" in flat
    assert "did not newly integrate" in flat
    assert LLAMA_PIN in section and ORT_PIN in section
    assert "rank 2" in flat and "rank 3" in flat
    assert "MediaPipe" in section and "NO-GO" in section
    assert "test_beast_slice30.py" in section
    assert "Not a device claim" in flat

    record = _slice30_record(root)
    rflat = _norm(record)
    assert LITERTLM_PIN in record
    assert LITERTLM_HEAD_DELTA in record
    assert LITERTLM_LICENSE_BLOB in record
    assert "11357" in record
    assert "KEEP-PIN" in record
    assert "pin NOT moved regardless" in rflat
    assert "NEVER float HEAD" in rflat
    assert "never the audit target" in rflat
    assert "ahead_by 3" in rflat and "behind_by 0" in rflat
    assert "total_commits 3" in rflat
    assert LITERTLM_COMMIT_1 in record and LITERTLM_COMMIT_2 in record
    for name in REMOVED_BLOBS[:3]:
        assert name in record, name
    for name in MODIFIED_BLOBS[:4]:
        assert name in record, name
    assert "2445 entries" in rflat and "2424 entries" in rflat
    assert "truncated false both" in rflat
    for blob in (ENGINE_BLOB, CONVERSATION_BLOB, SESSION_BLOB, CONFIG_BLOB):
        assert blob in record, blob
    assert "All 22 `.kt` files" in record or "all 22" in rflat
    assert "blob-identical" in rflat
    assert "automaticToolCalling still defaults true" in rflat
    assert "still no Kotlin timeout API evidenced" in rflat
    assert "com.google.ai.edge.litertlm:litertlm-android" in record
    assert "never latest.release" in rflat
    assert "93339862" in record
    assert "GO-WITH-CONDITIONS" in record and "rank 2" in rflat
    assert LITERTLM_PIN in record and ORT_PIN in record and LLAMA_PIN in record
    assert "condition (a) still owed" in rflat or "condition (a)" in rflat
    assert "top_k = 40" in rflat and "silently inherited" in rflat
    assert "condition (b)" in rflat and "condition (c)" in rflat
    assert "audit only" in rflat
    assert "loaded=False" in record
    assert "smolagents 1.23.0 is actually reused as a library" in rflat
    assert "no candidate is vendored" in rflat or "No candidate vendored" in record
    assert "not newly integrated this slice" in rflat
    assert "coexistence still NOT proven" in rflat
    assert "`THIRD_PARTY_NOTICES.md` untouched" in rflat
    assert "Not a device claim" in rflat
    assert "test_beast_slice30.py" in record
    assert "scope-header" in rflat

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 30, `test_beast_slice30.py` additionally checks"
        in _norm(inventory)
    )


def test_no_litertlm_integration_in_executable_surfaces():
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

    # Baseline (slice 30 start, grep-verified): zero hits for these
    # tokens in every executable surface below. This audit adds none.
    forbidden = (
        "litertlm",
        "LiteRtLm",
        "litert_lm",
        "litertlm_jni",
        "com.google.ai.edge",
        "automaticToolCalling",
        "cancelProcess",
        "GemmaModelConstraintProvider",
        "libGemmaModelConstraintProvider",
        "fst_constraint",
        "experimental_gpu_kernel_batch_size",
    )
    for token in forbidden:
        assert token not in gradle, f"integration token in build.gradle.kts: {token}"
        assert token not in script, f"integration token in fetch_deps.sh: {token}"
        assert token not in workflow, f"integration token in workflow: {token}"
        assert token not in runtime_py, f"integration token in runtime: {token}"

    # Existing build shape untouched by this slice.
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'implementation(files("libs/sherpa-onnx.aar"))' in gradle
    assert "extractPackages" not in gradle
    assert "test_beast_slice29.py" in _discovered_test_names()
    assert "test_beast_slice30.py" in _discovered_test_names()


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
            (".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm", ".task", ".zip", ".aar")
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

    # Notices UNCHANGED at slice-29 state and byte-identical root==asset.
    notices = root / "THIRD_PARTY_NOTICES.md"
    asset = _android(root) / "assets/third_party_notices.md"
    data = notices.read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert asset.read_bytes() == data
    assert EN_REVISION in data.decode("utf-8")
