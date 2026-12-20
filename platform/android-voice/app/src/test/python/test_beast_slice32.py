"""Slice 32 tests: sherpa-onnx pin-vs-fresh-HEAD delta.

Audit only. Proves, with no network, no model weights and no device:
  * slice-17 loaded semantics intact (fake runner + missing file =>
    not loaded, runner never called; fake runner + present temp file
    => loaded, answer-only, tools ignored; no runner => not loaded),
  * manifest schema unchanged (model_id/path/quant/backend only,
    MODEL_FAMILY/BACKENDS unchanged),
  * frozen spoken/status/pending_token wire unchanged through the
    bridge slot (no runner => "no model configured"),
  * audit + inventory carry the slice-32 record at evidenced level
    only: exact pin tag v1.12.14 = 26aa2fa9... (LICENSE Apache-2.0
    blob d6456956... 11358B identical at pin and HEAD); fresh HEAD
    bac966d7... (2026-12-12) recorded as delta only, NEVER float
    HEAD, never the audit target; compare status ahead, ahead_by
    995 / behind_by 0 / total_commits 995 (files/commits lists
    API-capped at 300/250); recursive trees pin 5562 / HEAD 9674
    entries truncated false both; blobs 4204 -> 7477 with 226
    only-pin / 3499 only-HEAD / 1560 changed; latest version-tag
    context v2.0.4 (2026-12-09) and releases/latest js-vad recorded
    only, not targeted; Android scripts' consumed onnxruntime
    version 1.17.1 hard-coded at pin -> env-overridable default
    1.28.2 at HEAD (same ort-libs host), so the slice-29 1.17.1 MIT
    attribution would need redoing on adoption; kotlin-api/java-api/
    JNI ASR-KWS bindings changed with every Jumi-used field
    evidenced still present at HEAD but full compatibility NOT
    proven; session.cc still intra=inter=num_threads in
    GetSessionOptionsImpl with new CapNumThreads capping; root
    CMakeLists 16KB -Wl,-z,max-page-size=16384 present at pin and
    HEAD; zero NOTICE blobs either tree; zero telemetry/analytics/
    socket hits in the HEAD files read; zero llm/llama paths either
    tree; verdict NEW-PIN-CANDIDATE-NEEDS-REAUDIT with pin NOT moved
    regardless of verdict; rankings intact including all three
    runner KEEP-PINs (llama slice 27, LiteRT slice 30, ORT GenAI
    slice 31), MediaPipe/sherpa-as-runner NO-GO unchanged;
    coexistence NOT proven; nothing vendored/integrated/downloaded/
    built; sherpa not newly integrated; shipped slot loaded=False;
    still only smolagents 1.23.0 actually reused as a library;
    explicit not-read list recorded,
  * no sherpa-upgrade token (1.28.2, v2.0.4, bac966d7...,
    SHERPA_ONNX_ONNXRUNTIME_VERSION) entered Gradle, fetch,
    workflow or runtime, fetch_deps SHERPA_VERSION stays 1.12.14,
    and no model/runner binary tracked,
  * slice-11 EN exclusion + 9-entry manifest intact, notices
    unchanged (271097B, SHA-256 ad0869f5...), inventory header at
    e29e4b6 (slice 31) updated in slice 32, CI wiring includes
    slice31+slice32.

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
SHERPA_HEAD = "bac966d783e45b7661235bae406a0a38232cb3c4"
SHERPA_LICENSE_BLOB = "d645695673349e3947e8e5ae42332d0ac3164cd7"
SHERPA_SHA256 = (
    "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
)
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
# Slice 40 supersedes that guard with the 25-entry pip-companion state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = (
    "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
)
NOTICES_BYTES = 353397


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


def _slice32_section(root: Path) -> str:
    audit = _audit(root)
    start = audit.index("## Slice 32")
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )


def _slice32_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 32 record")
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


def test_audit_and_inventory_slice32_records():
    root = _repo_root()
    section = _slice32_section(root)
    flat = _norm(section)

    # Pin stays the audit target; HEAD is delta only, never floated.
    assert SHERPA_PIN in section
    assert SHERPA_HEAD in section
    assert SHERPA_LICENSE_BLOB in section
    assert "11358" in section
    assert "Apache-2.0" in section
    assert "v1.12.14" in section
    assert "v2.0.4" in section
    assert "js-vad" in section
    assert "NEVER floated/adopted/targeted" in flat
    assert "The pin is NOT moved in this slice regardless of the verdict" in flat
    assert "NEW-PIN-CANDIDATE-NEEDS-REAUDIT" in section
    # Compare-API delta: ahead 995, capped lists, tree completeness.
    assert "status ahead" in flat
    assert "ahead_by 995" in flat
    assert "behind_by 0" in flat
    assert "total_commits 995" in flat
    assert "5562 entries" in flat
    assert "9674 entries" in flat
    assert "truncated false both" in flat
    assert "4204 blobs" in flat
    assert "7477 blobs" in flat
    assert "226 only-pin" in flat
    assert "3499 only-HEAD" in flat
    assert "1560 changed" in flat
    # Per-surface (a): ort version default changed at HEAD only.
    assert "1.17.1" in section
    assert "1.28.2" in section
    assert "SHERPA_ONNX_ONNXRUNTIME_VERSION" in section
    assert "NOT carry" in flat
    # Per-surface (b): bindings changed, Jumi fields evidenced present.
    assert "FeatureConfig.kt is UNCHANGED" in flat
    assert "OfflineRecognizer.kt CHANGED" in flat
    assert "KeywordSpotter.kt" in section
    assert "featConfig" in section and "keywordsThreshold" in section
    assert "Full signature" in flat or "full compatibility unproven" in flat
    # Per-surface (c): session intra=inter=num_threads + capping.
    assert "GetSessionOptionsImpl" in section
    assert "SetIntraOpNumThreads(num_threads)" in section
    assert "SetInterOpNumThreads(num_threads)" in section
    assert "CapNumThreads" in section
    # Per-surface (d)/(e)/(f): 16KB flag, LICENSE/NOTICE, telemetry.
    assert "-Wl,-z,max-page-size=16384" in section
    assert "zero NOTICE-named blobs" in flat
    assert "zero llm/llama paths" in flat
    # Carried llama conditions + abort wording.
    assert "BEFORE decode" in section
    assert "condition (a)" in flat
    assert "does not satisfy it" in flat
    assert "top_k = 40" in section and "silently inherited" in flat
    assert "condition (b)" in flat
    assert "condition (c)" in flat
    assert "unclamped" in section
    assert "93339920" in section
    # Verdict + precise wording; coexistence NOT proven; not integrated.
    assert "KEEP-PIN" in section
    assert "GO-WITH-CONDITIONS" in section
    assert "llama.cpp remains" in flat and "rank 1" in flat
    assert "rank 2" in flat and "rank 3" in flat
    assert LLAMA_PIN in section and LITERTLM_PIN in section and ORT_PIN in section
    assert "MediaPipe" in section and "NO-GO" in section
    assert "Coexistence is NOT proven" in flat
    assert "loaded=False" in section
    assert "filesDir/models/jumi-1.gguf" in section
    assert "smolagents 1.23.0 is actually reused as a library" in flat
    assert "was not newly integrated in" in flat
    assert "`THIRD_PARTY_NOTICES.md` is untouched" in flat
    assert "test_beast_slice32.py" in section
    assert "Not a device claim" in flat

    record = _slice32_record(root)
    rflat = _norm(record)
    assert SHERPA_PIN in record
    assert SHERPA_HEAD in record
    assert SHERPA_LICENSE_BLOB in record
    assert "11358" in record
    assert "v2.0.4" in record
    assert "NEW-PIN-CANDIDATE-NEEDS-REAUDIT" in record
    assert "pin NOT moved regardless of verdict" in rflat
    assert "NEVER float HEAD" in rflat
    assert "ahead_by 995" in rflat and "behind_by 0" in rflat
    assert "total_commits 995" in rflat
    assert "5562 entries" in rflat and "9674 entries" in rflat
    assert "truncated false both" in rflat
    assert "226 only-pin blobs" in rflat
    assert "3499 only-HEAD blobs" in rflat
    assert "1560 changed blobs" in rflat
    assert "1.28.2" in record and "CapNumThreads" in record
    assert "max-page-size=16384" in record
    assert "llm/llama" in record
    assert "93339920" in record
    assert "KEEP-PIN" in record
    assert "GO-WITH-CONDITIONS" in record and "rank 3" in rflat and "rank 2" in rflat
    assert LLAMA_PIN in record and LITERTLM_PIN in record and ORT_PIN in record
    assert "condition (a)" in rflat
    assert "top_k = 40" in rflat and "silently inherited" in rflat
    assert "condition (b)" in rflat and "condition (c)" in rflat
    assert "BEFORE decode" in record
    assert "audit only" in rflat
    assert "loaded=False" in record
    assert "smolagents 1.23.0 is actually reused as a library" in rflat
    assert "not newly integrated this slice" in rflat
    assert "coexistence still NOT proven" in rflat
    assert "`THIRD_PARTY_NOTICES.md` untouched" in rflat
    assert "Not a device claim" in rflat
    assert "test_beast_slice32.py" in record
    assert "scope-header" in rflat

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 32, `test_beast_slice32.py` additionally checks"
        in _norm(inventory)
    )


def test_no_sherpa_upgrade_in_executable_surfaces():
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

    # Pin NOT moved: shipped sherpa version + hash unchanged.
    assert 'SHERPA_VERSION="2.0.4"' in script
    assert f'SHERPA_SHA256="{SHERPA_SHA256}"' in script

    # Baseline (slice 32 start, grep-verified): zero hits for these
    # upgrade tokens in every executable surface below. This audit
    # adds none. (Mere "sherpa" tokens legitimately pre-exist.)
    forbidden = (
        "1.28.2",
        "v2.0.4",
        "bac966d783e45b7661235bae406a0a38232cb3c4",
        "SHERPA_ONNX_ONNXRUNTIME_VERSION",
    )
    for token in forbidden:
        assert token not in gradle, f"upgrade token in build.gradle.kts: {token}"
        assert token not in script, f"upgrade token in fetch_deps.sh: {token}"
        assert token not in workflow, f"upgrade token in workflow: {token}"
        assert token not in runtime_py, f"upgrade token in runtime: {token}"

    # Existing build shape untouched by this slice.
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'implementation(files("libs/sherpa-onnx.aar"))' in gradle
    assert "extractPackages" not in gradle
    assert "test_beast_slice31.py" in _discovered_test_names()
    assert "test_beast_slice32.py" in _discovered_test_names()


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
