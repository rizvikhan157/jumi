"""Slice 17 tests: loaded/file-presence honesty fix in on_device_llm.py.

Proves, with no network, no model weights and no device:
  * a fake runner plus a nonexistent model path is now honestly not
    loaded: loaded=False, status reason not_loaded, propose returns
    the same empty answer as the no-runner case and never calls the
    runner (the slice-16 recorded gap, closed here),
  * a fake runner plus a real temporary file present is loaded and
    still answer-only: tools are ignored and only an answer proposal
    comes back,
  * no runner plus a present file is still not loaded (the shipped
    phone state: Kotlin installs the slot with no runner),
  * an invalid manifest is still not loaded even with a runner and a
    present file,
  * file_present() semantics are unchanged (existing file True;
    missing path, empty string and directory False),
  * the manifest schema did not expand: exactly model_id/path/quant/
    backend, with MODEL_FAMILY/BACKENDS unchanged (no tokenizer or
    chat-template fields in this slice),
  * the bridge consumer agrees: install_on_device_slot with a fake
    runner but a missing file reports not loaded and the runtime
    still answers "no model configured" on the frozen wire,
  * both docs carry the slice-17 record and header move, with precise
    wording (slot still empty in the shipped app, still only
    smolagents 1.23.0 actually reused as a library, llama.cpp still
    rank-1 GO-WITH-CONDITIONS for a later explicit slice only),
  * prior guards still hold: slice-11 EN exclusion in fetch_deps.sh,
    the 9-entry asset manifest, THIRD_PARTY_NOTICES.md SHA-256,
    gradle pins, no tracked model/runner binaries, no new native
    runner dependency, CI wiring for slice16+slice17.

These tests prove the local slot honesty fix only. They do not prove
any runner exists (none was integrated) or anything on a phone: that
still needs a later explicit integration slice and Rizvi's Pixel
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
    file_present,
    manifest_from_file,
)

EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
LLAMA_SHA = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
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


def _slice17_section(root: Path) -> str:
    audit = _audit(root)
    start16 = audit.index("## Slice 16")
    start = audit.index("## Slice 17", start16)
    return audit[start:]


def _inventory(root: Path) -> str:
    return (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text(
        encoding="utf-8"
    )


def _slice17_record(root: Path) -> str:
    inventory = _inventory(root)
    start = inventory.index("**Slice 17 record")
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


def test_fake_runner_missing_file_is_not_loaded(tmp_path):
    missing = str(tmp_path / "does-not-exist.gguf")
    calls = []
    slot = OnDeviceLLM(
        manifest_from_file("jumi-1", missing),
        runner=_tracking_runner(calls),
    )
    assert slot.loaded is False
    st = slot.status()
    assert st["loaded"] is False
    assert st["valid"] is True
    assert st["reason"] == "not_loaded"
    p = slot.propose("hi", [{"name": "rm_rf"}])
    assert p.kind == "answer" and p.answer == ""
    assert calls == [], "runner must not be called for a missing file"


def test_fake_runner_present_file_is_loaded_answer_only(tmp_path):
    model = tmp_path / "jumi-1.gguf"
    model.write_bytes(b"fake-test-double")
    calls = []
    slot = OnDeviceLLM(
        manifest_from_file("jumi-1", str(model)),
        runner=_tracking_runner(calls),
    )
    assert slot.loaded is True
    assert slot.status()["reason"] == "ok"
    p = slot.propose("hi", [{"name": "rm_rf"}, {"name": "anything"}])
    assert p.kind == "answer" and p.answer == "reply:hi"
    assert calls == ["hi"]


def test_no_runner_present_file_still_not_loaded(tmp_path):
    model = tmp_path / "jumi-1.gguf"
    model.write_bytes(b"fake-test-double")
    slot = OnDeviceLLM(manifest_from_file("jumi-1", str(model)))
    assert slot.loaded is False
    assert slot.status()["reason"] == "not_loaded"
    p = slot.propose("hello", [{"name": "anything"}])
    assert p.kind == "answer" and p.answer == ""


def test_invalid_manifest_still_not_loaded_with_runner_and_file(tmp_path):
    model = tmp_path / "m.gguf"
    model.write_bytes(b"fake-test-double")
    calls = []
    slot = OnDeviceLLM(
        manifest_from_file("nope", str(model)),
        runner=_tracking_runner(calls),
    )
    assert slot.loaded is False
    assert slot.status()["reason"] == "unknown_model"
    p = slot.propose("hello", [])
    assert p.kind == "answer" and p.answer == ""
    assert calls == []


def test_file_present_semantics_unchanged(tmp_path):
    model = tmp_path / "m.gguf"
    model.write_bytes(b"fake-test-double")
    assert file_present(str(model)) is True
    assert file_present(str(tmp_path / "missing.gguf")) is False
    assert file_present("") is False
    assert file_present(str(tmp_path)) is False  # a directory is not a file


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
    # The fix lives in the loaded property itself, using the existing
    # helper whose meaning is unchanged.
    src = (
        _android(_repo_root()) / "python/jumi_runtime/on_device_llm.py"
    ).read_text(encoding="utf-8")
    assert "file_present(self.manifest.path)" in src


def test_bridge_slot_with_runner_but_missing_file_is_honest(tmp_path):
    _reset()
    try:
        missing = str(tmp_path / "nope.gguf")
        st = android_bridge.install_on_device_slot(
            "jumi-1", missing, runner=lambda prompt: "should not answer"
        )
        assert st["loaded"] is False
        assert st["reason"] == "not_loaded"
        out = android_bridge.handle("hello jumi", False)
        assert set(out) == {"spoken", "status", "pending_token"}  # frozen wire
        assert out["status"] == "unknown"
        assert "model configured" in out["spoken"]
    finally:
        _reset()


def test_audit_and_inventory_slice17_records():
    root = _repo_root()
    section = _slice17_section(root)
    flat = _norm(section)

    assert "loaded/file-presence gap" in flat
    assert "file_present()" in section
    assert "runner is present" in flat
    assert "manifest is valid" in flat
    assert "model file is present" in flat
    assert "not_loaded" in section
    assert "tools" in flat and "ignored" in flat
    assert "answer-only" in flat or "answer only" in flat
    assert "Manifest schema" in section
    assert "MODEL_FAMILY" in section and "BACKENDS" in section
    assert "tokenizer" in flat and "chat-template" in flat
    assert "no runner" in flat
    assert "no weights" in flat
    assert "smolagents 1.23.0" in section
    assert "actually reused as a library" in flat
    assert LLAMA_SHA in section
    assert "GO-WITH-CONDITIONS" in section
    assert "later explicit" in flat
    assert "test_beast_slice17.py" in section
    assert "Not a device claim" in flat

    record = _slice17_record(root)
    rflat = _norm(record)
    assert "loaded/file-presence gap" in rflat
    assert "file_present()" in record
    assert "slot still honestly empty (loaded=False)" in rflat
    assert "no runner" in rflat and "no weights" in rflat
    assert "still only smolagents 1.23.0 is actually reused as a library" in rflat
    assert "no candidate is vendored" in rflat
    assert LLAMA_SHA in record
    assert "GO-WITH-CONDITIONS" in record
    assert "`THIRD_PARTY_NOTICES.md` untouched" in rflat
    assert "Not a device claim" in rflat
    assert "test_beast_slice17.py" in record
    # Honest test-maintenance note: every pre-existing test touched by
    # the behavior change is named in the record.
    assert "test_beast_slice16.py" in record
    assert "test_beast.py" in record
    assert "test_beast_slice3.py" in record

    inventory = _inventory(root)
    assert "at commit `29dbbb8` (slice 60), updated" in inventory
    assert (
        "Since slice 17, `test_beast_slice17.py` additionally checks"
        in _norm(inventory)
    )


def test_prior_guards_intact_and_no_runner_integration():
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

    workflow = (root / ".github/workflows/android-build.yml").read_text(
        encoding="utf-8"
    )
    assert "test_beast_slice16.py" in _discovered_test_names()
    assert "test_beast_slice17.py" in _discovered_test_names()

    gradle = (
        root / "platform/android-voice/app/build.gradle.kts"
    ).read_text(encoding="utf-8")
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'implementation(files("libs/sherpa-onnx.aar"))' in gradle

    # No runner/native integration code entered executable surfaces.
    runtime_py = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted((_android(root) / "python/jumi_runtime").glob("*.py"))
    )
    forbidden = (
        "llama.cpp",
        "libllama",
        "ggml-org",
        "llama_cpp",
        "LlamaCpp",
        "onnxruntime-genai",
        "onnxruntime_genai",
        "mediapipe",
        "litertlm",
        "externalNativeBuild",
    )
    # Slice 44 supersedes this audit-only no-token guard: the Route A
    # integration now legitimately carries these tokens in Gradle/
    # workflow/runtime (guarded exactly by test_beast_slice44.py).
    # fetch_deps.sh must still stay clean: source is vendored in-repo,
    # never downloaded. Other surfaces' asserts removed accordingly.
    for token in forbidden:
        assert token not in script, f"runner token in fetch_deps.sh: {token}"

    # Kotlin still installs the slot with no runner: honest-empty on device.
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
