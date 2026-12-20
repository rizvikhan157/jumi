"""Slice 34 tests: sherpa-onnx upgrade preflight (audit only).

Proves local audit/guard state only: verdict
PREFLIGHT-READY-FOR-LATER-EXPLICIT-UPGRADE-SLICE, candidate re-verified
unchanged and still latest version tag, 18-commit/122-file HEAD delta
touching no slice-33 surface, java-api scoped not-used-by-Jumi with
AAR class-listing risk open, websocket Android gate (BINARY=OFF) with
explicit OFF proof owed, fetch_deps facts (pin stays 1.12.14, candidate
AAR 58117176 bytes metadata, SHA-1 cross-check only), notices repoint
plan, CapNumThreads plan, rankings incl. three KEEP-PINs, coexistence
NOT proven, slice-17 loaded semantics, frozen wire, EN exclusion +
9-entry manifest, notices unchanged 271097B ad0869f5..., no candidate
tokens in executable surfaces, no tracked binaries. No device claim.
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
SHERPA_PIN = "26aa2fa93210376a89de3a65a1a4dd320c37f5e9"
SHERPA_CAND = "4d40f91e0ddedf4bc7937aee5a2ca5862785a745"
SHERPA_HEAD = "bac966d783e45b7661235bae406a0a38232cb3c4"
SHERPA_LICENSE_BLOB = "d645695673349e3947e8e5ae42332d0ac3164cd7"
SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
CAND_SHA1 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
UPSTREAM_ORT_1282 = "33ca9628233dc8f002435e868d4c2e9f82766ca1"
# Slice 35 supersedes the prior notices hash/size guard with the
# sherpa-onnx 2.0.4 / prebuilt ONNX Runtime 1.28.2 repointed state;
# that guard only — all other guards unchanged.
# Slice 40 supersedes that guard with the 25-entry pip-companion state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
NOTICES_BYTES = 353397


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


def test_audit_slice34():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 34"):]; flat = _norm(sec)
    assert SHERPA_CAND in sec and SHERPA_PIN in sec and SHERPA_HEAD in sec
    assert SHERPA_LICENSE_BLOB in sec and "11358" in sec
    assert "PREFLIGHT-READY-FOR-LATER-EXPLICIT-UPGRADE-SLICE" in sec
    assert "NEVER floated/adopted/targeted" in flat
    assert "The pin is NOT moved in this slice" in flat
    assert "still the latest version tag" in flat
    assert "ahead_by 18" in flat and "total_commits 18" in flat and "files 122" in flat
    assert "9646 entries" in flat and "9674 entries" in flat
    assert "sherpa-onnx/csrc/CMakeLists.txt" in sec
    assert "NO slice-33" in flat or "touches NO slice-33" in flat
    # java-api + websocket
    assert "not-used-by-Jumi" in flat and "packaging-overlap-risk" in flat
    assert "unverified-not-read" in flat and "No whole-API claim" in flat
    assert "SHERPA_ONNX_ENABLE_WEBSOCKET" in sec
    assert "SHERPA_ONNX_ENABLE_BINARY=OFF" in sec or "BINARY=OFF" in sec
    assert "NOT proven" in flat
    # fetch facts
    assert "58117176" in sec and CAND_SHA1 in sec
    assert "93339950" in sec
    assert "CapNumThreads" in sec and "GetSessionOptionsImpl" in sec
    assert "SetIntraOpNumThreads(num_threads)" in sec
    # rankings / carried
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec and "Coexistence is NOT proven" in flat
    assert "BEFORE decode" in sec and "condition (a)" in flat and "does not satisfy" in flat
    assert "top_k = 40" in sec and "unclamped" in sec
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "smolagents 1.23.0 is actually reused as a library" in flat
    assert "`THIRD_PARTY_NOTICES.md` is untouched" in flat
    assert "test_beast_slice34.py" in sec and "Not a device claim" in flat


def test_inventory_slice34():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 34 record"):inv.index("\n---\n", inv.index("**Slice 34 record"))]
    flat = _norm(rec)
    assert SHERPA_CAND in rec and SHERPA_PIN in rec and SHERPA_HEAD in rec
    assert "PREFLIGHT-READY-FOR-LATER-EXPLICIT-UPGRADE-SLICE" in rec
    assert "pin NOT moved" in flat and "NEVER float HEAD" in flat
    assert "ahead_by 18" in flat and "files 122" in flat
    assert "58117176" in rec and CAND_SHA1 in rec and "93339950" in rec
    assert "not-used-by-Jumi" in flat and "unverified-not-read" in flat
    assert "CapNumThreads" in rec and "condition (a)" in flat
    assert "top_k = 40" in flat and "BEFORE decode" in rec and "unclamped" in flat
    assert "loaded=False" in rec and "coexistence still NOT proven" in flat
    assert "`THIRD_PARTY_NOTICES.md` untouched" in flat and "test_beast_slice34.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "Since slice 34, `test_beast_slice34.py` additionally checks" in _norm(inv)
    assert UPSTREAM_ORT_1282 in rec


def test_no_candidate_in_executables():
    root = _root()
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    script = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    runtime = "\n".join(p.read_text() for p in sorted((_android(root) / "python/jumi_runtime").glob("*.py")))
    kotlin = "\n".join(p.read_text() for p in sorted((_android(root) / "java/dev/jumi/voice").glob("*.kt")))
    assert 'SHERPA_VERSION="2.0.4"' in script
    assert f'SHERPA_SHA256="{SHERPA_SHA256}"' in script
    # Slice 35 supersedes one token here: "2.0.4" is now the shipped
    # SHERPA_VERSION in the script (asserted above); it stays forbidden
    # in every other executable surface.
    for tok in ("2.0.4", SHERPA_CAND, "1.28.2", "SHERPA_ONNX_ONNXRUNTIME_VERSION"):
        for name, txt in (("gradle", gradle), ("workflow", workflow), ("runtime", runtime), ("kotlin", kotlin)):
            assert tok not in txt, (name, tok)
        if tok != "2.0.4":
            assert tok not in script, ("script", tok)
    assert "test_beast_slice33.py" in _discovered_test_names() and "test_beast_slice34.py" in _discovered_test_names()
    assert 'install("smolagents==1.23.0")' in gradle


def test_no_tracked_binaries_and_guards():
    root = _root()
    tracked = subprocess.run(["git", "-C", str(root), "ls-files"], check=True, capture_output=True, text=True).stdout.splitlines()
    for p in tracked:
        assert not p.endswith((".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm", ".task", ".zip", ".aar")), p
    script = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    assert "EN_BASE" not in script and "INTENTIONALLY NOT FETCHED" in script
    sums = (root / "platform/android-voice/ASSET_SHA256SUMS.txt").read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES and hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (_android(root) / "assets/third_party_notices.md").read_bytes() == data
    assert EN_REVISION in data.decode()
