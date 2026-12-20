"""Slice 31 tests: ONNX Runtime GenAI pin-vs-fresh-HEAD delta.

Audit only. Proves, with no network, no model weights and no device:
  * slice-17 loaded semantics intact (fake runner + missing file =>
    not loaded, runner never called; fake runner + present temp file
    => loaded, answer-only, tools ignored; no runner => not loaded),
  * manifest schema unchanged (model_id/path/quant/backend only,
    MODEL_FAMILY/BACKENDS unchanged),
  * frozen spoken/status/pending_token wire unchanged through the
    bridge slot (no runner => "no model configured"),
  * audit + inventory carry the slice-31 record at evidenced level
    only: audit target remains exact pin 13c2f68d... (LICENSE MIT
    blob 9e841e7a... 1141B), fresh HEAD is exactly the pin recorded
    as delta only, NEVER float HEAD, never the audit target;
    compare API status identical, ahead_by 0 / behind_by 0 /
    total_commits 0 / files 0; recursive-tree blob diff pin 1968
    entries / HEAD 1968 entries, truncated false both, 0 only-pin
    blobs, 0 only-HEAD blobs, 0 changed blobs; VERSION_INFO blob
    10b50671... 10 bytes 0.20.0-dev; latest release v0.20.0
    (2026-11-14) context only, not targeted; still no
    cancel/abort/timeout API in the Java layer, still no
    grammar/tool-execution API beyond getBotTokenId/getEotTokenId
    token-id getters, telemetry-off route unchanged
    (--no_telemetry plus GenAI.setTelemetry(false)), packaging
    still self-built AAR only evidenced with no published GenAI
    AAR Maven coordinate evidenced, 56 genai_config.json paths
    each side, max_length behaviour unchanged; no slice-20
    condition invalidated; verdict KEEP-PIN with pin NOT moved
    regardless of verdict; rank 1 llama GO-WITH-CONDITIONS,
    LiteRT-LM rank 2 .litertlm-only (slice-30 KEEP-PIN), ORT
    GenAI rank 3 ONNX-only, MediaPipe/sherpa-as-runner NO-GO
    unchanged; coexistence NOT proven; nothing
    vendored/integrated/downloaded/built; sherpa not newly
    integrated; shipped slot loaded=False; still only smolagents
    1.23.0 actually reused as a library; explicit not-read list
    (no changed-path bodies exist, no unchanged relevant body
    re-read at HEAD except the 10-byte VERSION_INFO check),
  * no ONNX Runtime GenAI token entered Gradle, fetch, workflow
    or runtime, and no model/runner binary tracked,
  * slice-11 EN exclusion + 9-entry manifest intact, notices
    unchanged (271097B, SHA-256 ad0869f5...), inventory header at
    8045afd (slice 30) updated in slice 31, CI wiring includes
    slice30+slice31.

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
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
ORT_HEAD = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
ORT_LICENSE_BLOB = "9e841e7a26e4eb057b24511e7b92d42b257a80e5"
VERSION_INFO_BLOB = "10b5067180b8adb297628032ffb17d11a7b6bd4a"
MODEL_BLOB = "558bb2593e486a320d740f2d009735dbdb7b6b2d"
CONFIG_BLOB = "1b9aa83141e88ea411270c7544488010b57ecf51"
GENERATOR_PARAMS_BLOB = "9e9f820ec1a43504104c16d6edb46e20077d8f1b"
GENERATOR_BLOB = "946ed15d9f89b16dee69c7ad3eb4c6e0d364dde4"
TOKENIZER_BLOB = "03f20f963b8ba8f930f902ff721ad475e9259ead"
GENAI_BLOB = "09f102ee5f97f7cd6daf0a2cd5896c5cdb9d4e18"
SIMPLE_GENAI_BLOB = "8939dbea3d7c3159a0e6fb3314f857e089d3e4fd"
TELEMETRY_INIT_BLOB = "fc045295807ed9cd6f562d6893c23a30b10e1172"
TELEMETRY_BRIDGE_BLOB = "c2dcfb15d0c8008206ebe71fe92177091eafb911"
JAVA_README_BLOB = "f02a92414ad3caeb560447a34f47a38739d40410"
MANIFEST_EMPTY_BLOB = "94cbbcfc396aca20240417158bac4d52ba4e1a14"
MANIFEST_TELEMETRY_BLOB = "e6c9af9029f02793dec29c3a30767c19316e9c9f"
ANDROID_BUILD_MD_BLOB = "69a7521810a681f3ccbd6e46fdd190e4cb0f1d93"
BUILD_ANDROID_GRADLE_BLOB = "d46a30d7e1dd0d5987e1b66dded924758d0a06f2"
BUILD_AAR_PACKAGE_BLOB = "682c86206e556a4e94819c6dbbc488789d6515ab"
GENERATION_TEST_BLOB = "f9a7ffe5e3d814026f79a6035afe1d314756be0e"
GENERATOR_PARAMS_TEST_BLOB = "3806b4775e2e1ae71f54b24e85bc55c30e539d74"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
# Slice 40 supersedes that guard with the 25-entry pip-companion state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = (
    "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
)
NOTICES_BYTES = 344015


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


def _slice31_section(root: Path) -> str:
    audit = _audit(root)
    start = audit.index("## Slice 31")
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )


def _slice31_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 31 record")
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


def test_audit_and_inventory_slice31_records():
    root = _repo_root()
    section = _slice31_section(root)
    flat = _norm(section)

    # Pin stays the audit target; HEAD is the pin itself, never floated.
    assert ORT_PIN in section
    assert ORT_HEAD in section
    assert ORT_LICENSE_BLOB in section
    assert "1141" in section
    assert "MIT" in section
    assert VERSION_INFO_BLOB in section
    assert "0.20.0-dev" in section
    assert "v0.20.0" in section
    assert "2026-11-14" in section
    assert "Fresh HEAD is exactly the pin" in flat
    assert "NEVER float HEAD" in flat
    assert "pin is NOT moved in this slice regardless of the verdict" in flat
    # Compare-API delta: identical, zero ahead, zero files.
    assert "status identical" in flat
    assert "ahead_by 0" in flat
    assert "behind_by 0" in flat
    assert "total_commits 0" in flat
    assert "files 0" in flat
    assert "1968 entries" in flat
    assert "truncated false both" in flat
    assert "0 only-pin blobs" in flat
    assert "0 only-HEAD blobs" in flat
    assert "0 changed blobs" in flat
    assert "56 genai_config.json" in flat
    # Jumi-relevant blobs identical pin vs HEAD (same commit).
    for blob in (
        MODEL_BLOB,
        CONFIG_BLOB,
        GENERATOR_PARAMS_BLOB,
        GENERATOR_BLOB,
        TOKENIZER_BLOB,
        GENAI_BLOB,
        SIMPLE_GENAI_BLOB,
        TELEMETRY_INIT_BLOB,
        TELEMETRY_BRIDGE_BLOB,
        JAVA_README_BLOB,
        MANIFEST_EMPTY_BLOB,
        MANIFEST_TELEMETRY_BLOB,
        ANDROID_BUILD_MD_BLOB,
        BUILD_ANDROID_GRADLE_BLOB,
        BUILD_AAR_PACKAGE_BLOB,
        GENERATION_TEST_BLOB,
        GENERATOR_PARAMS_TEST_BLOB,
    ):
        assert blob in section, blob
    assert "blob-unchanged" in flat
    assert "blob-identical" in flat
    # Per-surface answers carried unchanged from slice 20.
    assert "still zero hits" in flat
    assert "no cancel/abort/timeout API" in flat
    assert "getBotTokenId()/getEotTokenId()" in section
    assert "--no_telemetry" in section
    assert "GenAI.setTelemetry(false)" in section
    assert "INTERNET" in section and "ACCESS_NETWORK_STATE" in section
    assert "native default remains NOT proven" in flat
    assert "self-built AAR only evidenced" in flat
    assert "no published GenAI AAR Maven coordinate" in flat
    assert "applyChatTemplate" in section
    assert "max_length" in section
    assert "GenAIException" in section
    # Carried llama conditions + verdict wording.
    assert "BEFORE decode" in section
    assert "condition (a)" in flat
    assert "does not satisfy it" in flat
    assert "top_k = 40" in section and "silently inherited" in flat
    assert "condition (b)" in flat
    assert "condition (c)" in flat
    assert "unclamped" in section
    assert "93339965" in section
    # Not-read list is explicit: zero delta, no re-reads.
    assert "No changed-path bodies exist to read" in flat
    assert "no unchanged relevant body was re-read at HEAD" in flat
    assert "10-byte VERSION_INFO" in flat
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
    assert "was not newly integrated in this slice" in flat
    assert LLAMA_PIN in section and LITERTLM_PIN in section
    assert "rank 2" in flat and "rank 3" in flat
    assert "MediaPipe" in section and "NO-GO" in section
    assert "test_beast_slice31.py" in section
    assert "Not a device claim" in flat

    record = _slice31_record(root)
    rflat = _norm(record)
    assert ORT_PIN in record
    assert ORT_HEAD in record
    assert ORT_LICENSE_BLOB in record
    assert "1141" in record
    assert VERSION_INFO_BLOB in record
    assert "0.20.0-dev" in record
    assert "v0.20.0" in record
    assert "KEEP-PIN" in record
    assert "pin NOT moved regardless of verdict" in rflat
    assert "NEVER float HEAD" in rflat
    assert "fresh HEAD is exactly the pin" in rflat
    assert "status identical" in rflat
    assert "ahead_by 0" in rflat and "behind_by 0" in rflat
    assert "total_commits 0" in rflat and "files 0" in rflat
    assert "1968 entries" in rflat
    assert "truncated false both" in rflat
    assert "0 only-pin blobs" in rflat and "0 changed blobs" in rflat
    for blob in (MODEL_BLOB, CONFIG_BLOB, GENERATOR_BLOB, TOKENIZER_BLOB, GENAI_BLOB):
        assert blob in record, blob
    assert "blob-identical" in rflat
    assert "still no cancel/abort/timeout API" in rflat
    assert "getBotTokenId/getEotTokenId" in record
    assert "--no_telemetry" in record
    assert "GenAI.setTelemetry(false)" in record
    assert "self-built AAR only evidenced" in rflat
    assert "no published GenAI AAR Maven coordinate evidenced" in rflat
    assert "56 paths each side" in rflat
    assert "max_length" in record and "GenAIException" in record
    assert "93339965" in record
    assert "GO-WITH-CONDITIONS" in record and "rank 3" in rflat and "rank 2" in rflat
    assert LLAMA_PIN in record and LITERTLM_PIN in record and ORT_PIN in record
    assert "condition (a)" in rflat
    assert "top_k = 40" in rflat and "silently inherited" in rflat
    assert "condition (b)" in rflat and "condition (c)" in rflat
    assert "audit only" in rflat
    assert "loaded=False" in record
    assert "smolagents 1.23.0 is actually reused as a library" in rflat
    assert "No candidate vendored/integrated" in record
    assert "not newly integrated this slice" in rflat
    assert "coexistence still NOT proven" in rflat
    assert "`THIRD_PARTY_NOTICES.md` untouched" in rflat
    assert "Not a device claim" in rflat
    assert "test_beast_slice31.py" in record
    assert "scope-header" in rflat

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 31, `test_beast_slice31.py` additionally checks"
        in _norm(inventory)
    )


def test_no_ort_genai_integration_in_executable_surfaces():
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

    # Baseline (slice 31 start, grep-verified): zero hits for these
    # tokens in every executable surface below. This audit adds none.
    forbidden = (
        "onnxruntime-genai",
        "ai.onnxruntime.genai",
        "SimpleGenAI",
        "onnxruntime_genai",
        "GenAI.setTelemetry",
        "no_telemetry",
        "onnxruntime-genai-jni",
        "OgaLoadImagesFromPixels",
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
    assert "test_beast_slice30.py" in _discovered_test_names()
    assert "test_beast_slice31.py" in _discovered_test_names()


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
