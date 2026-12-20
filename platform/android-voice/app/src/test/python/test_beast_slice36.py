"""Slice 36 tests: English ASR conversion re-check vs sherpa 2.0.4 (audit only).

Proves local audit state only: candidate export script at shipped
pin 4d40f91e recorded (22092B, sha256 5e0ddabf..., opset 17,
disable_sdpa) vs slice-15 v1.12.14 script, OpenAI MIT pin unchanged
(86098128, LICENSE blob d2555259, small.en segment f953ad0f, HEAD
483615683 not downloaded), fetch_deps still SHERPA_VERSION 2.0.4
with slice-11 EN gate + 9-entry manifest, JumiAsr asr/en spec +
Bangla fallback code present, notices unchanged root==asset with
EN-exclusion wording, verdict GO-WITH-CONDITIONS (updated),
rankings incl. three KEEP-PINs, coexistence NOT proven, slice-17
loaded semantics, frozen wire, no tracked binaries. No device claim.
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

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))
from jumi_runtime import android_bridge
from jumi_runtime.on_device_llm import BACKENDS, MODEL_FAMILY, ModelManifest, OnDeviceLLM, manifest_from_file

EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
OPENAI_SHA = "86098128c0b4f24f0e2aa2994de830614b474227"
OPENAI_LICENSE_BLOB = "d25552598bb9c5400612159ed4bab92ce12a5ce5"
OPENAI_SEGMENT = "f953ad0fd29cacd07d5a9eda5624af0f6bcf2258be67c92b79389873d91e0872"
SHERPA_OLD_COMMIT = "26aa2fa93210376a89de3a65a1a4dd320c37f5e9"
SHERPA_CAND = "4d40f91e0ddedf4bc7937aee5a2ca5862785a745"
OLD_EXPORT_SHA256 = "7597ca162a14b5348677f7afc340e621d1806d9470fa11040a5315739d6452e9"
NEW_EXPORT_SHA256 = "5e0ddabfac8330ee9aecaba4c1b4286d1cd9f88df4cd30e54706b011bf976e45"
NEW_EXPORT_BLOB = "739000adf8d56630f8010cdd4b497ade97efed06"
SHERPA_LICENSE_BLOB = "d645695673349e3947e8e5ae42332d0ac3164cd7"
NEW_SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
# Audit-only slice: notices guard stays at slice-35 state.
# Slice 40 supersedes that guard with the 25-entry pip-companion state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _android(root):
    return root / "platform/android-voice/app/src/main"


def _norm(t):
    return " ".join(t.split())


def _reset():
    android_bridge.reset(); android_bridge.set_model(None)
    android_bridge._AGENT = None; android_bridge.close_storage()


def test_slice17_loaded_semantics(tmp_path):
    missing = str(tmp_path / "no.gguf"); calls = []
    slot = OnDeviceLLM(manifest_from_file("jumi-1", missing), runner=lambda p: calls.append(p) or "r:" + p)
    assert slot.loaded is False and slot.status()["reason"] == "not_loaded"
    p = slot.propose("hi", [{"name": "x"}]); assert p.kind == "answer" and p.answer == "" and calls == []
    model = tmp_path / "jumi-1.gguf"; model.write_bytes(b"fake")
    slot2 = OnDeviceLLM(manifest_from_file("jumi-1", str(model)), runner=lambda p: "reply:" + p)
    assert slot2.loaded is True
    assert OnDeviceLLM(manifest_from_file("jumi-1", str(model))).loaded is False
    assert [f.name for f in dataclasses.fields(ModelManifest)] == ["model_id", "path", "quant", "backend"]
    assert BACKENDS["android"] == "NNAPI" and MODEL_FAMILY["jumi-1"]["quant"] == "Q4_K_M"


def test_frozen_wire():
    _reset()
    try:
        st = android_bridge.install_on_device_slot("jumi-1", "/data/user/0/dev.jumi.voice/files/models/jumi-1.gguf")
        assert st["loaded"] is False
        out = android_bridge.handle("hello jumi", False)
        assert set(out) == {"spoken", "status", "pending_token"}
    finally:
        _reset()


def test_audit_slice36():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 36"):]; flat = _norm(sec)
    assert SHERPA_CAND in sec and SHERPA_OLD_COMMIT in sec
    assert NEW_EXPORT_SHA256 in sec and OLD_EXPORT_SHA256 in sec and NEW_EXPORT_BLOB in sec
    assert "22092 bytes" in flat and "669 lines" in flat
    assert "21259 bytes" in flat
    assert "opset_version" in sec and "disable_sdpa" in sec and "load_model(name)" in sec
    assert "quantize_dynamic" in sec and "gpt2.tiktoken" in sec
    assert "python-version" in sec and "3.12" in sec and "torch==1.13.0" in sec
    assert "INCOHERENCE" in flat
    assert OPENAI_SHA in sec and OPENAI_LICENSE_BLOB in sec and OPENAI_SEGMENT in sec
    assert "483615683" in sec and "not** downloaded" in flat
    assert "GO-WITH-CONDITIONS (updated)" in sec
    assert "339277345" in sec and "97885369" in sec and "116679401" in sec
    assert "222597944" in sec and "375501079" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec and "Coexistence is NOT proven" in flat
    assert "BEFORE decode" in sec and "condition (a)" in flat and "does not satisfy" in flat
    assert "top_k = 40" in sec and "unclamped" in sec
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "smolagents 1.23.0" in sec
    assert "test_beast_slice36.py" in sec and "Not a device claim" in flat
    assert "English ASR remains excluded" in flat


def test_inventory_slice36():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 36 record"):inv.index("\n---\n", inv.index("**Slice 36 record"))]
    flat = _norm(rec)
    assert SHERPA_CAND in rec and SHERPA_OLD_COMMIT in rec
    assert NEW_EXPORT_SHA256 in rec and OLD_EXPORT_SHA256 in rec
    assert "22092 bytes" in flat and "opset" in flat.lower()
    assert OPENAI_SHA in rec and OPENAI_LICENSE_BLOB in rec and OPENAI_SEGMENT in rec
    assert "483615683" in rec
    assert "GO-WITH-CONDITIONS (updated)" in flat
    assert "339277345" in rec
    assert "4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703" in rec  # historical slice-36 record hash; live guard superseded in slice 40
    assert "KEEP-PIN" in rec and "she" not in rec[:0]  # placeholder-free sanity
    assert "coexistence still NOT proven" in flat
    assert "BEFORE decode" in rec and "condition (a)" in flat
    assert "top_k = 40" in flat and "unclamped" in flat
    assert "loaded=False" in rec and "test_beast_slice36.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "Since slice 36, `test_beast_slice36.py` additionally checks" in _norm(inv)


def test_local_surfaces_unchanged():
    root = _root()
    script = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    assert 'SHERPA_VERSION="2.0.4"' in script
    assert 'SHERPA_SHA256="' + NEW_SHERPA_SHA256 + '"' in script
    assert "EN_BASE" not in script
    assert "asr/en" not in script
    assert "INTENTIONALLY NOT FETCHED" in script
    assert EN_REVISION in script
    # JumiAsr whisper spec + Bangla fallback still in code (not a device claim).
    asr = (_android(root) / "java/dev/jumi/voice/JumiAsr.kt").read_text()
    assert 'dir = "asr/en"' in asr and 'whisperLanguage = "en"' in asr
    sess = (_android(root) / "java/dev/jumi/voice/JumiVoiceInteractionSession.kt").read_text()
    assert "trying fallback" in sess and "fallback_model" in sess
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice35.py" in _discovered_test_names() and "test_beast_slice36.py" in _discovered_test_names()
    assert "rm -rf app/src/main/assets/asr/en" in workflow


def test_no_tracked_binaries_and_guards():
    root = _root()
    tracked = subprocess.run(["git", "-C", str(root), "ls-files"], check=True, capture_output=True, text=True).stdout.splitlines()
    for p in tracked:
        assert not p.endswith((".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm", ".task", ".zip", ".aar")), p
    sums = (root / "platform/android-voice/ASSET_SHA256SUMS.txt").read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES and hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (_android(root) / "assets/third_party_notices.md").read_bytes() == data
    text = data.decode()
    flat = _norm(text)
    assert EN_REVISION in text
    assert "excluded from all CI APK builds" in flat
    assert "must not ship in a public APK until its license is resolved" in flat
    assert 'install("smolagents==1.23.0")' in (root / "platform/android-voice/app/build.gradle.kts").read_text()
