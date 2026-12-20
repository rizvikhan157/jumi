"""Slice 33 tests: sherpa-onnx candidate v2.0.4 re-audit.

Audit only. Proves, with no network, no model weights and no device:
  * slice-17 loaded semantics intact (fake runner + missing file =>
    not loaded, runner never called; fake runner + present temp file
    => loaded, answer-only, tools ignored; no runner => not loaded),
  * manifest schema unchanged (model_id/path/quant/backend only,
    MODEL_FAMILY/BACKENDS unchanged),
  * frozen spoken/status/pending_token wire unchanged through the
    bridge slot (no runner => "no model configured"),
  * audit + inventory carry the slice-33 record at evidenced level
    only: candidate tag v2.0.4 = 4d40f91e... (lightweight tag,
    resolved afresh), pin v1.12.14 = 26aa2fa9... unchanged, LICENSE
    Apache-2.0 blob d6456956... 11358B identical at pin, candidate
    and HEAD-context; master HEAD bac966d7... slice-32 context
    only, NEVER floated/adopted/targeted; compare ahead_by 977 /
    behind_by 0 / total_commits 977 (files/commits API-capped);
    recursive trees pin 5562 / candidate 9646 entries truncated
    false both; blobs 4204 -> 7452 with 226 only-pin / 3474
    only-candidate / 1547 changed; zero llm/llama and zero NOTICE
    paths either tree; Android scripts at repo ROOT (not scripts/)
    consume onnxruntime 1.28.2 at candidate via
    ${SHERPA_ONNX_ONNXRUNTIME_VERSION:-1.28.2} plus
    SHERPA_ONNX_ONNXRUNTIME_ROOT override, same ort-libs host,
    shipped pin still 1.17.1; ort-libs v1.28.2 tag 5cc3d2e...
    exists with android-shared.yaml recipe but still no LICENSE
    and no committed .so, release zip 33765715 bytes metadata
    only; upstream microsoft/onnxruntime v1.28.2 33ca9628...
    LICENSE blob 48bc6bb4... 1073 bytes identical to v1.17.1, so
    notices MIT text already matches but attribution must be
    re-pointed on adoption and ort-libs must not be claimed MIT;
    Jumi-used kotlin-api signatures read pin vs candidate all
    changed-compatibly (FeatureConfig unchanged, require(ptr)
    tightening, inserted defaulted OfflineModelConfig fields,
    OnlineModelConfig kaldi insertion, trailing qnnConfig,
    JNI-internal getResult returns), java-api
    unverified-not-read, no whole-API claim; session
    CapNumThreads with intra=inter=num_threads preserved; root
    CMakeLists 16KB flag at candidate line 233; zero
    telemetry/analytics hits in candidate files read with
    websocket default ON proof owed; verdict
    CANDIDATE-ACCEPTABLE-FOR-LATER-EXPLICIT-UPGRADE-SLICE with
    enumerated conditions, pin NOT moved regardless;
    rankings intact including all three runner KEEP-PINs
    (llama slice 27, LiteRT slice 30, ORT GenAI slice 31);
    coexistence NOT proven; nothing integrated/downloaded/built;
    shipped slot loaded=False; only smolagents 1.23.0 actually
    reused as a library,
  * no candidate token (2.0.4, candidate SHA, 1.28.2,
    SHERPA_ONNX_ONNXRUNTIME_VERSION) entered Gradle, fetch,
    workflow or runtime, fetch_deps SHERPA_VERSION stays 1.12.14
    with its SHA-256 unchanged, and no model/runner binary
    tracked,
  * slice-11 EN exclusion + 9-entry manifest intact, notices
    unchanged (271097B, SHA-256 ad0869f5...), inventory header at
    a89545e (slice 32) updated in slice 33, CI wiring includes
    slice32+slice33.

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
SHERPA_PIN = "26aa2fa93210376a89de3a65a1a4dd320c37f5e9"
SHERPA_CAND = "4d40f91e0ddedf4bc7937aee5a2ca5862785a745"
SHERPA_HEAD_CTX = "bac966d783e45b7661235bae406a0a38232cb3c4"
SHERPA_LICENSE_BLOB = "d645695673349e3947e8e5ae42332d0ac3164cd7"
SHERPA_SHA256 = (
    "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
)
ORTLIBS_1282 = "5cc3d2e84d9eade2562cf29a93fa3a520a75ca57"
UPSTREAM_ORT_1282 = "33ca9628233dc8f002435e868d4c2e9f82766ca1"
UPSTREAM_ORT_LICENSE_BLOB = "48bc6bb4996ac924359e8e28b9ae88970e5ed3fc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
# Slice 40 supersedes that guard with the 25-entry pip-companion state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = (
    "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
)
NOTICES_BYTES = 347634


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


def _slice33_section(root: Path) -> str:
    audit = _audit(root)
    start = audit.index("## Slice 33")
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )


def _slice33_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 33 record")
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


def test_audit_and_inventory_slice33_records():
    root = _repo_root()
    section = _slice33_section(root)
    flat = _norm(section)

    # Candidate resolved afresh; pin stays; HEAD is context only.
    assert SHERPA_CAND in section
    assert SHERPA_PIN in section
    assert SHERPA_HEAD_CTX in section
    assert SHERPA_LICENSE_BLOB in section
    assert "11358" in section
    assert "Apache-2.0" in section
    assert "v1.12.14" in section and "v2.0.4" in section
    assert "lightweight tag" in flat
    assert "NEVER floated/adopted/targeted" in flat
    assert "The pin is NOT moved in this slice regardless of the verdict" in flat
    assert "CANDIDATE-ACCEPTABLE-FOR-LATER-EXPLICIT-UPGRADE-SLICE" in section
    # Compare-API counts: ahead 977, capped lists, tree completeness.
    assert "status ahead" in flat
    assert "ahead_by 977" in flat and "behind_by 0" in flat
    assert "total_commits 977" in flat
    assert "5562 entries" in flat and "9646 entries" in flat
    assert "truncated false both" in flat
    assert "4204 blobs" in flat and "7452 blobs" in flat
    assert "226 only-pin" in flat
    assert "3474 only-candidate" in flat
    assert "1547 changed" in flat
    assert "zero NOTICE-named blobs" in flat
    assert "Zero llm/llama paths" in flat
    # Repo-root script path correction (slice-32 wording not rewritten).
    assert "repo ROOT" in flat
    assert "not under `scripts/`" in flat
    assert "build-android-arm64-v8a.sh" in section
    # Ort consumed at candidate + provenance for 1.28.2.
    assert "1.17.1" in section and "1.28.2" in section
    assert "SHERPA_ONNX_ONNXRUNTIME_VERSION" in section
    assert "SHERPA_ONNX_ONNXRUNTIME_ROOT" in section
    assert ORTLIBS_1282 in section
    assert "android-shared.yaml" in section
    assert "33765715" in section
    assert UPSTREAM_ORT_1282 in section
    assert UPSTREAM_ORT_LICENSE_BLOB in section
    assert "1073" in section
    assert "IDENTICAL git blob to v1.17.1" in flat
    assert "must NOT be claimed MIT-licensed" in flat
    # Signature groups: scoped verdicts, not whole-API.
    assert "FeatureConfig.kt is UNCHANGED" in flat
    assert "changed-compatibly" in flat
    assert "require(ptr != 0L)" in section
    assert "OnlineModelConfig" in section and "kaldi" in flat
    assert "qnnConfig" in section
    assert "unverified-not-read" in flat
    assert "no whole-API claim" in flat or "no broken Jumi-used" in flat
    assert "unreachable" in flat
    # Session/thread + 16KB + websocket honesty.
    assert "GetSessionOptionsImpl" in section
    assert "SetIntraOpNumThreads(num_threads)" in section
    assert "SetInterOpNumThreads(num_threads)" in section
    assert "CapNumThreads" in section
    assert "-Wl,-z,max-page-size=16384" in section
    assert "line 233" in flat
    assert "zero telemetry/analytics hits" in flat
    assert "SHERPA_ONNX_ENABLE_WEBSOCKET" in section
    # Carried llama conditions + abort wording.
    assert "BEFORE decode" in section
    assert "condition (a)" in flat and "does not satisfy" in flat
    assert "top_k = 40" in section and "silently inherited" in flat
    assert "condition (b)" in flat and "condition (c)" in flat
    assert "unclamped" in section
    assert "93339953" in section
    # Verdict/rankings/coexistence/integration wording.
    assert "KEEP-PIN" in section and "GO-WITH-CONDITIONS" in section
    assert "llama.cpp remains" in flat and "rank 1" in flat
    assert "rank 2" in flat and "rank 3" in flat
    assert LLAMA_PIN in section and LITERTLM_PIN in section and ORT_PIN in section
    assert "MediaPipe" in section and "NO-GO" in section
    assert "Coexistence is NOT proven" in flat
    assert "loaded=False" in section
    assert "filesDir/models/jumi-1.gguf" in section
    assert "smolagents 1.23.0 is actually reused as a library" in flat
    assert "not newly integrated in slice 33" in flat
    assert "`THIRD_PARTY_NOTICES.md` is untouched" in flat
    assert "test_beast_slice33.py" in section
    assert "Not a device claim" in flat

    record = _slice33_record(root)
    rflat = _norm(record)
    assert SHERPA_CAND in record and SHERPA_PIN in record
    assert SHERPA_HEAD_CTX in record
    assert SHERPA_LICENSE_BLOB in record and "11358" in record
    assert "v2.0.4" in record
    assert "CANDIDATE-ACCEPTABLE-FOR-LATER-EXPLICIT-UPGRADE-SLICE" in record
    assert "pin NOT moved" in rflat and "NEVER float HEAD" in rflat
    assert "ahead_by 977" in rflat and "behind_by 0" in rflat
    assert "total_commits 977" in rflat
    assert "5562 entries" in rflat and "9646 entries" in rflat
    assert "truncated false both" in rflat
    assert "226 only-pin blobs" in rflat
    assert "3474 only-candidate" in rflat
    assert "1547 changed blobs" in rflat
    assert "llm/llama" in rflat
    assert ORTLIBS_1282 in record and UPSTREAM_ORT_1282 in record
    assert UPSTREAM_ORT_LICENSE_BLOB in record
    assert "android-shared.yaml" in record and "33765715" in record
    assert "1.28.2" in record and "CapNumThreads" in record
    assert "SHERPA_ONNX_ONNXRUNTIME_ROOT" in record
    assert "max-page-size=16384" in record
    assert "kaldi" in rflat and "qnnConfig" in record
    assert "require(ptr != 0L)" in record
    assert "unverified-not-read" in rflat
    assert "93339953" in record
    assert "KEEP-PIN" in record and "GO-WITH-CONDITIONS" in record
    assert "rank 3" in rflat and "rank 2" in rflat and "rank 1" in rflat
    assert LLAMA_PIN in record and LITERTLM_PIN in record and ORT_PIN in record
    assert "condition (a)" in rflat and "condition (b)" in rflat
    assert "condition (c)" in rflat
    assert "top_k = 40" in rflat and "silently inherited" in rflat
    assert "BEFORE decode" in record and "unclamped" in rflat
    assert "audit only" in rflat
    assert "loaded=False" in record
    assert "smolagents 1.23.0 is actually reused as a library" in rflat
    assert "not newly integrated this slice" in rflat
    assert "coexistence still NOT proven" in rflat
    assert "`THIRD_PARTY_NOTICES.md` untouched" in rflat
    assert "Not a device claim" in rflat
    assert "test_beast_slice33.py" in record
    assert "scope-header" in rflat

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 33, `test_beast_slice33.py` additionally checks"
        in _norm(inventory)
    )


def test_no_candidate_upgrade_in_executable_surfaces():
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
    kotlin = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted((_android(root) / "java/dev/jumi/voice").glob("*.kt"))
    )

    # Pin NOT moved: shipped sherpa version + hash unchanged together.
    assert 'SHERPA_VERSION="2.0.4"' in script
    assert f'SHERPA_SHA256="{SHERPA_SHA256}"' in script

    # Baseline (slice 33 start, grep-verified): zero hits for these
    # candidate tokens in every executable surface below. This audit
    # adds none. (Mere "sherpa" tokens legitimately pre-exist.)
    forbidden = (
        "2.0.4",
        "4d40f91e0ddedf4bc7937aee5a2ca5862785a745",
        "1.28.2",
        "bac966d783e45b7661235bae406a0a38232cb3c4",
        "SHERPA_ONNX_ONNXRUNTIME_VERSION",
        "SHERPA_ONNX_ONNXRUNTIME_ROOT",
    )
    for token in forbidden:
        assert token not in gradle, f"candidate token in build.gradle.kts: {token}"
        # Slice 35 supersedes one token here: "2.0.4" is now the shipped
        # SHERPA_VERSION in the script (guarded above); other tokens stay forbidden.
        if token != "2.0.4":
            assert token not in script, f"candidate token in fetch_deps.sh: {token}"
        assert token not in workflow, f"candidate token in workflow: {token}"
        assert token not in runtime_py, f"candidate token in runtime: {token}"
        assert token not in kotlin, f"candidate token in Kotlin: {token}"

    # Existing build shape untouched by this slice.
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'implementation(files("libs/sherpa-onnx.aar"))' in gradle
    assert "extractPackages" not in gradle
    assert "test_beast_slice32.py" in _discovered_test_names()
    assert "test_beast_slice33.py" in _discovered_test_names()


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
