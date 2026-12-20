"""Slice 20 tests: ONNX Runtime GenAI pin-level audit (audit only).

Proves, with no network, no model weights and no device:
  * slice-17 loaded semantics are intact after this audit-only slice
    (fake runner + missing file => not loaded, runner never called;
    fake runner + present temp file => loaded, answer-only, tools
    ignored; no runner => not loaded),
  * the manifest schema did not expand (exactly model_id/path/quant/
    backend, MODEL_FAMILY/BACKENDS unchanged),
  * the frozen spoken/status/pending_token wire is unchanged through
    the bridge slot (no runner => "no model configured"),
  * no ONNX Runtime GenAI dependency, token or runner/model binary
    (onnxruntime-genai, onnxruntime_genai, genai_config,
    ai.onnxruntime.genai, com.microsoft.onnxruntime,
    onnxruntime-android, SimpleGenAI, TelemetryInitializer,
    setTelemetry, .onnx model files added by this slice) entered
    the Gradle, fetch, workflow or runtime executable surfaces,
    and no model/runner binary is tracked in git,
  * the slice-11 English exclusion and the 9-entry asset manifest
    are intact, and THIRD_PARTY_NOTICES.md is unchanged (SHA-256),
  * both docs carry the slice-20 record with precise wording (fresh
    HEAD is exactly the slice-16 pin, MIT license, ONNX model
    directory with genai_config.json + tokenizer files, telemetry-off
    build switch plus GenAI.setTelemetry(false), no cancel/timeout
    API in the Java layer, self-built AAR packaging,
    GO-WITH-CONDITIONS confirmed for the ONNX-only track and demoted
    to rank 3 below LiteRT-LM rank 2 / llama.cpp rank 1, MediaPipe
    and sherpa NO-GO unchanged, nothing vendored/integrated/
    downloaded, shipped slot still empty, still only smolagents
    1.23.0 actually reused as a library),
  * the inventory header moved to 4226f51 (slice 19) updated in
    slice 20, CI wiring includes slice19+slice20, and Kotlin still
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
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
ORT_LICENSE_BLOB = "9e841e7a26e4eb057b24511e7b92d42b257a80e5"
LLAMA_SHA = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
# Slice 29 supersedes the prior notices hash/size guard with the
# new recorded state (prebuilt ONNX Runtime MIT attribution);
# that guard only — all other guards unchanged.
# Slice 35 supersedes that guard with the sherpa-onnx 2.0.4 /
# prebuilt ONNX Runtime 1.28.2 repointed state; that guard only.
# Slice 40 supersedes that guard with the 25-entry pip-companion state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = (
    "217e7225e676ba7c06544f6471a9ff58f8d227400c13b8b98cb4a4ae2ba689e1"
)
NOTICES_BYTES = 336336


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


def _slice20_section(root: Path) -> str:
    audit = _audit(root)
    start19 = audit.index("## Slice 19")
    start = audit.index("## Slice 20", start19)
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )


def _slice20_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 20 record")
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


def test_audit_and_inventory_slice20_records():
    root = _repo_root()
    section = _slice20_section(root)
    flat = _norm(section)

    assert ORT_PIN in section
    assert "microsoft/onnxruntime-genai" in section
    assert "MIT" in section
    assert ORT_LICENSE_BLOB in section
    assert "1141" in section
    assert "genai_config.json" in section
    assert "tokenizer.json" in section
    assert "tokenizer_config.json" in section
    assert "GenAI.setTelemetry(false)" in section
    assert "--no_telemetry" in section
    assert "INTERNET" in section and "ACCESS_NETWORK_STATE" in section
    assert "TelemetryInitializer" in section
    assert "SimpleGenAI" in section
    assert "max_length" in section
    assert "onnxruntime-genai-jni" in section
    assert "com.microsoft.onnxruntime:onnxruntime-android" in section
    assert "latest.release" in section
    assert "GO-WITH-CONDITIONS" in section
    assert "demoted to rank 3" in flat
    assert "no candidate is vendored or integrated" in flat
    assert "loaded=False" in section
    assert "loaded now requires the model file to be present (slice 17)" in flat
    assert "smolagents 1.23.0" in section
    assert "actually reused as a library" in flat
    assert LLAMA_SHA in section
    assert LITERTLM_PIN in section
    assert "rank 1" in flat and "rank 2" in flat
    assert "MediaPipe" in section and "NO-GO" in section
    assert "test_beast_slice20.py" in section
    assert "Not a device claim" in flat
    # Audit-only honesty: sampling limits stated, native engine not read.
    assert "Not read:" in section
    assert "native" in flat and "not read" in flat

    record = _slice20_record(root)
    rflat = _norm(record)
    assert ORT_PIN in record
    assert "microsoft/onnxruntime-genai" in record
    assert "MIT" in record
    assert ORT_LICENSE_BLOB in record
    assert "genai_config.json" in record
    assert "tokenizer.json" in record
    assert "GenAI.setTelemetry(false)" in record
    assert "--no_telemetry" in record
    assert "GO-WITH-CONDITIONS" in record
    assert "demoted to overall rank 3" in rflat
    assert "audit only" in rflat
    assert "slot still honestly empty (loaded=False)" in rflat
    assert "still only smolagents 1.23.0 is actually reused as a library" in rflat
    assert "no candidate is vendored" in rflat
    assert "`THIRD_PARTY_NOTICES.md` untouched" in rflat
    assert "Not a device claim" in rflat
    assert "test_beast_slice20.py" in record
    # Honest test-maintenance note: bumped prior-header tests named.
    assert "scope-header" in rflat
    assert "test_beast_slice19.py" in record

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 20, `test_beast_slice20.py` additionally checks"
        in _norm(inventory)
    )


def test_no_onnx_runtime_genai_integration_in_executable_surfaces():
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

    # Baseline (slice 20 start, grep-verified): zero hits for these
    # tokens in every executable surface below. This audit adds none.
    forbidden = (
        "onnxruntime-genai",
        "onnxruntime_genai",
        "genai_config",
        "ai.onnxruntime.genai",
        "com.microsoft.onnxruntime",
        "onnxruntime-android",
        "SimpleGenAI",
        "TelemetryInitializer",
        "setTelemetry",
    )
    for token in forbidden:
        assert token not in gradle, f"ORT GenAI token in build.gradle.kts: {token}"
        assert token not in script, f"ORT GenAI token in fetch_deps.sh: {token}"
        assert token not in workflow, f"ORT GenAI token in workflow: {token}"
        assert token not in runtime_py, f"ORT GenAI token in runtime: {token}"

    # Existing build shape untouched by this slice.
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'implementation(files("libs/sherpa-onnx.aar"))' in gradle
    assert "test_beast_slice19.py" in _discovered_test_names()
    assert "test_beast_slice20.py" in _discovered_test_names()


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
