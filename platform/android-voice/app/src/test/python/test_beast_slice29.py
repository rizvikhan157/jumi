"""Slice 29 tests: prebuilt ONNX Runtime MIT attribution in notices.

Implementation (license attribution only). Proves, with no network,
no model weights and no device:
  * slice-17 loaded semantics intact (fake runner + missing file =>
    not loaded, runner never called; fake runner + present temp file
    => loaded, answer-only, tools ignored; no runner => not loaded),
  * manifest schema unchanged (model_id/path/quant/backend only,
    MODEL_FAMILY/BACKENDS unchanged),
  * frozen spoken/status/pending_token wire unchanged through the
    bridge slot (no runner => "no model configured"),
  * both bundled notices files carry the verbatim upstream ONNX
    Runtime v1.17.1 MIT text (commit 8f5c79c..., LICENSE blob
    48bc6bb4..., 1073 bytes, SHA-256 2f07c727...) fetched only as
    that single small file (blob SHA-1 and byte size verified, no
    zip/.so/model/tarball downloaded), root==asset at the new
    recorded size/hash (271097 bytes), sherpa-onnx Apache-2.0 full
    text still present, intact and distinct (MIT section after the
    sherpa record, before Appendix 3),
  * the attribution entry states exactly the evidenced facts: prebuilt
    ONNX Runtime 1.17.1 libonnxruntime.so as consumed by the
    sherpa-onnx pin via csukuangfj/onnxruntime-libs v1.17.1 release,
    ort-libs tag itself has no LICENSE/Android recipe and no
    committed .so (slice 28, chain ends there), it does NOT claim
    that repo is MIT-licensed as a repo, and binary-internal
    provenance is still unproven (readelf/nm still owed),
  * audit + inventory carry the slice-29 record (no new component
    integrated, no runtime change), rankings + KEEP-PIN intact
    (llama pin NOT moved, NEVER float HEAD), coexistence NOT proven,
  * prior notices-hash guards in slice15..slice28 minimally updated
    to the new recorded state with a slice-29-supersedes comment
    (that guard only), scope headers bumped to 5c6661b (slice 28),
  * no onnxruntime-libs/libonnxruntime token entered Gradle, fetch,
    workflow or runtime, and no model/runner binary tracked,
  * slice-11 EN exclusion + 9-entry manifest intact, inventory
    header at 5c6661b (slice 28) updated in slice 29, CI wiring
    includes slice28+slice29.

These tests prove the local attribution/guard state only. They do
not prove coexistence in a real APK (no integration build exists)
or anything on a phone: that still needs a later explicit slice and
Rizvi's Pixel install + screenshot/log.
"""

import dataclasses
import hashlib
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
    str(Path(__file__).resolve().parents[2] / "main" / "python"),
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
ORTLIBS_TAG_COMMIT = "067e50a187992178764cf66faa38b79bdb92c71b"
UPSTREAM_COMMIT = "8f5c79cb63f09ef1302e85081093a3fe4da1bc7d"
# Slice 35 repointed notices values (UPSTREAM_COMMIT above stays the
# historical slice-29 audit-section value).
UPSTREAM_COMMIT_1282 = "33ca9628233dc8f002435e868d4c2e9f82766ca1"
ORTLIBS_1282_TAG_COMMIT = "5cc3d2e84d9eade2562cf29a93fa3a520a75ca57"
UPSTREAM_LICENSE_BLOB = "48bc6bb4996ac924359e8e28b9ae88970e5ed3fc"
UPSTREAM_LICENSE_BYTES = 1073
UPSTREAM_LICENSE_SHA256 = (
    "2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c"
)
MIT_TEXT = (
    "MIT License\n"
    "\n"
    "Copyright (c) Microsoft Corporation\n"
    "\n"
    "Permission is hereby granted, free of charge, to any person obtaining a copy\n"
    "of this software and associated documentation files (the \"Software\"), to deal\n"
    "in the Software without restriction, including without limitation the rights\n"
    "to use, copy, modify, merge, publish, distribute, sublicense, and/or sell\n"
    "copies of the Software, and to permit persons to whom the Software is\n"
    "furnished to do so, subject to the following conditions:\n"
    "\n"
    "The above copyright notice and this permission notice shall be included in all\n"
    "copies or substantial portions of the Software.\n"
    "\n"
    "THE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR\n"
    "IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,\n"
    "FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE\n"
    "AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER\n"
    "LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,\n"
    "OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE\n"
    "SOFTWARE.\n"
)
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


def _slice29_section(root: Path) -> str:
    audit = _audit(root)
    start28 = audit.index("## Slice 28", audit.index("## Slice 27"))
    start = audit.index("## Slice 29", start28)
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(encoding="utf-8")


def _slice29_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 29 record")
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


def test_upstream_mit_text_definition_verified():
    data = MIT_TEXT.encode("utf-8")
    assert len(data) == UPSTREAM_LICENSE_BYTES
    blob = hashlib.sha1(
        b"blob " + str(len(data)).encode() + b"\x00" + data
    ).hexdigest()
    assert blob == UPSTREAM_LICENSE_BLOB
    assert hashlib.sha256(data).hexdigest() == UPSTREAM_LICENSE_SHA256


def test_notices_carry_verbatim_mit_in_both_files_new_hash():
    root = _repo_root()
    notices = root / "THIRD_PARTY_NOTICES.md"
    asset = _android(root) / "assets/third_party_notices.md"
    data = notices.read_bytes()
    text = data.decode("utf-8")
    asset_text = asset.read_bytes().decode("utf-8")

    # New recorded size/hash, root==asset byte-identical.
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert asset.read_bytes() == data

    # Verbatim upstream MIT text in BOTH files, exactly once each.
    assert text.count(MIT_TEXT) == 1
    assert asset_text.count(MIT_TEXT) == 1

    # Platform table row + Appendix 2 entry, precisely worded.
    assert "Prebuilt ONNX Runtime 1.28.2 `libonnxruntime.so`" in text
    assert "csukuangfj/onnxruntime-libs v1.28.2 release" in text
    assert UPSTREAM_COMMIT_1282 in text
    assert ORTLIBS_1282_TAG_COMMIT in text
    assert UPSTREAM_LICENSE_BLOB in text
    assert UPSTREAM_LICENSE_SHA256 in text
    assert "does NOT claim the csukuangfj/onnxruntime-libs repository" in _norm(text)
    assert "is MIT-licensed as a repo" in _norm(text)
    assert "binary-internal provenance" in text
    assert "still unproven" in text
    assert "readelf/nm on the actual candidate `libonnxruntime.so`" in _norm(text)

    # Sherpa Apache-2.0 record still present, intact and distinct;
    # ordering: sherpa record, then MIT section, then Appendix 3.
    assert "Full license text: sherpa-onnx 2.0.4 (Apache-2.0)" in text
    assert "Apache License" in text and "Version 2.0" in text
    assert "Full license text: prebuilt ONNX Runtime 1.28.2" in text
    i_sherpa = text.index("Full license text: sherpa-onnx 2.0.4 (Apache-2.0)")
    i_mit = text.index("Full license text: prebuilt ONNX Runtime 1.28.2")
    i_app3 = text.index("## Appendix 3")
    assert i_sherpa  < i_mit < i_app3


def test_audit_and_inventory_slice29_records():
    root = _repo_root()
    section = _slice29_section(root)
    flat = _norm(section)

    # Scope: attribution only, nothing integrated/changed/downloaded beyond LICENSE.
    assert "license attribution only" in flat
    assert "No new component is" in flat and "integrated" in flat
    assert "does NOT re-audit provenance" in flat
    assert "Fetched ONLY the single upstream LICENSE text" in flat
    assert UPSTREAM_COMMIT in section
    assert UPSTREAM_LICENSE_BLOB in section
    assert UPSTREAM_LICENSE_SHA256 in section
    assert "1073 bytes" in flat
    assert "blob SHA-1" in flat
    assert SHERPA_PIN in section
    assert ORTLIBS_TAG_COMMIT in section
    assert "onnxruntime_version=1.17.1" in section
    assert "no LICENSE, no" in flat or "has no LICENSE" in flat
    assert "no Android build recipe" in flat
    # Notices change + precise non-claims.
    assert "prebuilt ONNX Runtime 1.17.1" in flat
    assert "does NOT claim the csukuangfj/onnxruntime-libs" in flat
    assert "MIT-licensed as a repo" in flat
    assert "binary-internal provenance" in flat and "still unproven" in flat
    assert "readelf/nm" in flat
    assert "271097" in section  # historical slice-29 state
    assert "ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5" in section  # historical slice-29 state
    assert "sherpa-onnx Apache-2.0" in flat
    assert "intact and distinct" in flat
    assert "test_beast_slice29.py" in section
    # Verdict + precise wording; coexistence NOT proven; KEEP-PIN.
    assert "KEEP-PIN" in section
    assert "NEVER float HEAD" in flat
    assert "pin NOT moved" in flat
    assert "GO-WITH-CONDITIONS" in section
    assert "llama.cpp remains rank 1" in flat
    assert "Coexistence is NOT proven" in flat
    assert "loaded=False" in section
    assert "filesDir/models/jumi-1.gguf" in section
    assert "smolagents 1.23.0" in flat
    assert "actually reused as a library" in flat
    assert "not newly integrated" in flat
    assert LITERTLM_PIN in section and ORT_PIN in section
    assert LLAMA_PIN in section
    assert "rank 2" in flat and "rank 3" in flat
    assert "MediaPipe" in section and "NO-GO" in section
    assert "Not a device claim" in flat
    assert "BEFORE decode" in section
    assert "condition (a)" in flat
    assert "top_k = 40" in section and "silently inherited" in flat
    assert "condition (b)" in flat and "condition (c)" in flat
    assert "unclamped" in section

    record = _slice29_record(root)
    rflat = _norm(record)
    assert UPSTREAM_COMMIT in record
    assert UPSTREAM_LICENSE_BLOB in record
    assert UPSTREAM_LICENSE_SHA256 in record
    assert ORTLIBS_TAG_COMMIT in record
    assert SHERPA_PIN in record
    assert "271097" in record  # historical slice-29 state
    assert "ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5" in record  # historical slice-29 state
    assert "root==asset" in rflat
    assert "does" in rflat and "NOT claim that repo is MIT-licensed as a repo" in rflat
    assert "binary-internal" in rflat and "still unproven" in rflat
    assert "KEEP-PIN" in record
    assert "NEVER float HEAD" in rflat and "NOT moved" in rflat
    assert "GO-WITH-CONDITIONS" not in record or "rank" in rflat
    assert LLAMA_PIN in record
    assert "coexistence still NOT proven" in rflat
    assert "loaded=False" in record
    assert "smolagents 1.23.0 is actually reused as a library" in rflat
    assert "not newly integrated this slice" in rflat
    assert "Not a device" in rflat
    assert "test_beast_slice29.py" in record
    assert "top_k = 40" in rflat and "silently inherited" in rflat
    assert "condition (b)" in rflat and "condition (c)" in rflat

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 29, `test_beast_slice29.py` additionally checks"
        in _norm(inventory)
    )
    # Section 3 prebuilt row carries MIT attribution + upstream pin/blob.
    # Slice 35 supersedes the section-3 row version (1.17.1 -> 1.28.2);
    # the historical slice-29 record text above is unchanged.
    assert "Prebuilt ONNX Runtime 1.28.2 `libonnxruntime.so`" in inventory
    assert UPSTREAM_LICENSE_BLOB in inventory


def test_prior_hash_guards_superseded_only_for_notices():
    root = _repo_root()
    base = root / "platform/android-voice/app/src/test/python"
    for n in (15, 20, 28):
        t = (base / f"test_beast_slice{n}.py").read_text(encoding="utf-8")
        assert "Slice 29 supersedes" in t
        assert NOTICES_SHA256 in t
        assert f"NOTICES_BYTES = {NOTICES_BYTES}" in t
    # Scope headers bumped in an older slice test as a spot check.
    t13 = (base / "test_beast_slice13.py").read_text(encoding="utf-8")
    assert "at commit `29dbbb8` (slice 60), updated" in t13


def test_no_prebuilt_integration_in_executable_surfaces():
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

    # Baseline (slice 29 start, grep-verified in slice 28): zero hits
    # for these tokens in every executable surface. Attribution adds none
    # there; tokens live only in docs/tests/notices as required.
    forbidden = (
        "onnxruntime-libs",
        "libonnxruntime",
        "onnxruntime-android",
        "onnxruntime==1.17.1",  # slice 64 test-only narrowing: bare 1.17.1 now matches cffi 1.17.1 (unrelated)
        "csukuangfj/onnxruntime",
        "SHERPA_ONNXRUNTIME",
        "onnxruntime_USE_OPENMP",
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
    assert "test_beast_slice28.py" in _discovered_test_names()
    assert "test_beast_slice29.py" in _discovered_test_names()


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

    # Notices at new recorded state and byte-identical root==asset.
    notices = root / "THIRD_PARTY_NOTICES.md"
    asset = _android(root) / "assets/third_party_notices.md"
    data = notices.read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert asset.read_bytes() == data
    assert EN_REVISION in data.decode("utf-8")
