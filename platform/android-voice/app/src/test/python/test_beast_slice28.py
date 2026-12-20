"""Slice 28 tests: onnxruntime prebuilt provenance / source-level OpenMP.

Audit only. Proves, with no network, no model weights and no device:
  * slice-17 loaded semantics intact (fake runner + missing file =>
    not loaded, runner never called; fake runner + present temp file
    => loaded, answer-only, tools ignored; no runner => not loaded),
  * manifest schema unchanged (model_id/path/quant/backend only,
    MODEL_FAMILY/BACKENDS unchanged),
  * frozen spoken/status/pending_token wire unchanged through the
    bridge slot (no runner => "no model configured"),
  * audit + inventory carry the slice-28 record at evidenced level
    only: sherpa pin scripts set onnxruntime_version=1.17.1 and
    download csukuangfj/onnxruntime-libs v1.17.1
    (onnxruntime-android-1.17.1.zip, 25166852 bytes metadata only);
    ort-libs tag v1.17.1 = 067e50a... with NO LICENSE file, NO
    committed .so and NO Android build recipe in its 8-entry tree
    (5 workflows searched, zero OpenMP/android hits) — the evidence
    chain ends at the missing Android build recipe hop; upstream
    microsoft/onnxruntime v1.17.1 = 8f5c79c... LICENSE MIT blob
    48bc6bb4... 1073B, build.py zero openmp hits / no --use_openmp,
    root CMake no onnxruntime_USE_OPENMP option (DNNL_OPENMP/TVM
    hits only), threadpool option onnxruntime_USE_LOCK_FREE_QUEUE
    OFF, MLAS via ORT threadpool — source-level only, NOT
    binary-proven, readelf/nm on libonnxruntime.so still owed;
    sherpa session.cc sets BOTH SetIntraOpNumThreads and
    SetInterOpNumThreads to caller num_threads (Jumi ASR 2, KWS 1,
    code-evidenced only); prebuilt MIT attribution missing from
    notices/inventory, recorded as a later obligation with notices
    untouched; rankings + KEEP-PIN intact (llama pin NOT moved,
    NEVER float HEAD), coexistence NOT proven, APK delta vs lite
    baseline 93337881B owed; nothing vendored/integrated/downloaded
    (no binary/tarball); sherpa not newly integrated; shipped slot
    loaded=False; still only smolagents 1.23.0 actually reused,
  * no onnxruntime-libs/libonnxruntime token entered Gradle, fetch,
    workflow or runtime, and no model/runner binary tracked,
  * slice-11 EN exclusion + 9-entry manifest intact, notices
    unchanged (268170B, SHA-256), inventory header at 03cf950
    (slice 27) updated in slice 28, CI wiring includes
    slice27+slice28.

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
SHERPA_LICENSE_BLOB = "d645695673349e3947e8e5ae42332d0ac3164cd7"
ORTLIBS_TAG_COMMIT = "067e50a187992178764cf66faa38b79bdb92c71b"
ORTLIBS_ZIP_BYTES = "25166852"
UPSTREAM_COMMIT = "8f5c79cb63f09ef1302e85081093a3fe4da1bc7d"
UPSTREAM_LICENSE_BLOB = "48bc6bb4996ac924359e8e28b9ae88970e5ed3fc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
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


def _slice28_section(root: Path) -> str:
    audit = _audit(root)
    start27 = audit.index("## Slice 27", audit.index("## Slice 26"))
    start = audit.index("## Slice 28", start27)
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(encoding="utf-8")


def _slice28_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 28 record")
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


def test_audit_and_inventory_slice28_records():
    root = _repo_root()
    section = _slice28_section(root)
    flat = _norm(section)

    # Step 0: sherpa pin pointers, verified not assumed.
    assert SHERPA_PIN in section
    assert SHERPA_LICENSE_BLOB in section
    assert "onnxruntime_version=1.17.1" in section
    assert "onnxruntime-android-${onnxruntime_version}.zip" in section
    assert "SHERPA_ONNXRUNTIME_LIB_DIR" in section
    # Part A: ort-libs tag/tree/assets, recipe missing at the tag.
    assert ORTLIBS_TAG_COMMIT in section
    assert ORTLIBS_ZIP_BYTES in section
    assert "8 entries" in flat
    assert "NO `LICENSE` file at this ref" in flat
    assert "NO `.so` binary is committed in the" in flat
    assert "zero" in flat and "OpenMP tokens" in flat
    assert "no Android workflow at tag v1.17.1" in flat
    assert "evidence chain ends at this missing Android build recipe hop" in flat
    assert "NOT a binary-proven" in flat
    # Part B: upstream hop, source-level only.
    assert UPSTREAM_COMMIT in section
    assert UPSTREAM_LICENSE_BLOB in section
    assert "1073" in section
    assert "0 openmp hits" in flat or "grep for openmp returns 0 hits" in flat
    assert "no `--use_openmp` argument" in flat
    assert "NO `onnxruntime_USE_OPENMP` option" in flat
    assert "onnxruntime_USE_LOCK_FREE_QUEUE" in section
    assert "OFF" in section
    # Part C: sherpa session thread settings, code-evidenced only.
    assert "SetIntraOpNumThreads(num_threads)" in section
    assert "SetInterOpNumThreads(num_threads)" in section
    assert "KwsEngine.kt" in section
    # Part D: attribution gap recorded, notices untouched.
    assert "MISSING in both files" in flat
    assert "later-integration-slice obligation" in flat
    assert "93337881" in section
    # Verdict + precise wording; coexistence NOT proven; KEEP-PIN.
    assert "KEEP-PIN" in section
    assert "NEVER float HEAD" in flat
    assert "pin NOT moved in this slice" in flat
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
    assert "test_beast_slice28.py" in section
    assert "Not a device claim" in flat
    assert "BEFORE decode" in section
    assert "condition (a)" in flat
    assert "top_k = 40" in section and "silently inherited" in flat
    assert "condition (b)" in flat and "condition (c)" in flat
    assert "unclamped" in section

    record = _slice28_record(root)
    rflat = _norm(record)
    assert ORTLIBS_TAG_COMMIT in record
    assert UPSTREAM_COMMIT in record
    assert UPSTREAM_LICENSE_BLOB in record
    assert "1073" in record
    assert ORTLIBS_ZIP_BYTES in record
    assert "8 entries, truncated false" in rflat
    assert "NO LICENSE file at the" in rflat
    assert "evidence chain ends at the missing Android build recipe hop" in rflat
    assert "no `onnxruntime_USE_OPENMP` option" in rflat
    assert "SetIntraOpNumThreads(num_threads)" in record
    assert "SetInterOpNumThreads(num_threads)" in record
    assert "93337881" in record
    assert "KEEP-PIN" in record
    assert "NEVER float HEAD" in rflat and "pin NOT moved" in rflat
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
    assert "test_beast_slice28.py" in record
    assert "scope-header" in rflat
    assert "test_beast_slice27.py" in record
    assert "top_k = 40" in rflat and "silently inherited" in rflat

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 28, `test_beast_slice28.py` additionally checks"
        in _norm(inventory)
    )


def test_no_onnxruntime_prebuilt_integration_in_executable_surfaces():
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

    # Baseline (slice 28 start, grep-verified): zero hits for these
    # tokens in every executable surface below. This audit adds none.
    forbidden = (
        "onnxruntime-libs",
        "libonnxruntime",
        "onnxruntime-android",
        "onnxruntime==1.17.1",  # slice 64 test-only narrowing: bare 1.17.1 now matches cffi 1.17.1 (unrelated)
        "csukuangfj/onnxruntime",
        "SHERPA_ONNXRUNTIME",
        "onnxruntime_USE_OPENMP",
        "SetIntraOpNumThreads",
        "SetInterOpNumThreads",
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
    assert "test_beast_slice27.py" in _discovered_test_names()
    assert "test_beast_slice28.py" in _discovered_test_names()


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
