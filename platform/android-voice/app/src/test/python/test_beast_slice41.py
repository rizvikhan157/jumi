"""Slice 41 tests: Chaquopy 16.1.0 plugin bump EXECUTED (slice-38 option 1).

Proves local state only: Step-0 re-verification unchanged
(tag 16.1.0 = commit 05003749..., package-target.sh passes
$LDFLAGS, android-env.sh exports max-page-size=16384, changelog
#1324 16 KB mode, LICENSE.txt byte-identical blob/sha,
CPython 3.11.10 micro unchanged); plugin-coordinate-only Gradle
bump with the 25-entry pip block under preserved --no-deps
unchanged; notices root==asset repointed to 16.1.0 with license
texts unchanged at the new recorded size/hash; audit/inventory
slice-41 records; rankings incl. three KEEP-PINs, coexistence
NOT proven, CapNumThreads device/log-owed, slice-17 loaded
semantics, frozen wire, EN exclusion, no tracked binaries.
CI merged-APK shim re-proof is recorded separately after the
commit-1 CI run; on-device operation remains UNPROVEN until a
Pixel log. No device claim.
"""

import dataclasses
import hashlib
import os
import re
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

HEAD40 = "6e72d311a0bd1828ff5b370b04ca7b9be02aed15"
CHAQ161_COMMIT = "0500374981298fb3a8e5879b56afd64f4b9bc9e0"
CHAQ_LICENSE_BLOB = "d1d406923181acdce84d3d98939ad30d5e3865fa"
CHAQ_LICENSE_SHA = "338d9a4f0a43079c18d24e374443cc6f1065234668f488b4c559650eb7b60f17"
EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
NEW_SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
# Slice 41 supersedes the slice-40 notices guard with the
# Chaquopy 16.1.0 repoint state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
NOTICES_BYTES = 353397
OLD_NOTICES_SHA256 = "ef9388d0b2bcee17d6ea4f785b8e81270f645afbea03f01c54e6306d2fdea9f7"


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
    slot2 = OnDeviceLLM(manifest_from_file("jumi-1", str(model)), runner=lambda p: "reply: " + p)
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


def test_gradle_plugin_bump_slice41():
    root = _root()
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'version "16.0.0"' not in gradle
    assert 'options("--no-deps")' in gradle
    installs = re.findall(r'install\("([^"]+)"\)', gradle)
    assert len(installs) == 29, installs  # slice 64: +cryptography/cffi/libffi/pycparser
    for e in installs:
        assert "==" in e or " @ https://" in e, e  # slice 42: freetype exact-URL pin
    assert 'install("chaquopy-libjpeg==1.5.3")' in gradle
    assert 'install("chaquopy-freetype @ https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl")' in gradle  # slice 42 URL pin supersedes ==2.9.1
    assert 'install("chaquopy-libyaml==0.2.5")' in gradle
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'install("pillow==11.0.0")' in gradle
    assert 'version = "3.11"' in gradle
    assert "29 install(...) entries below" in gradle  # slice 64 count
    assert "extractPackages" not in gradle


def test_notices_chaquopy_161_repoint():
    root = _root()
    text = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    flat = _norm(text)
    assert "### Full license text: Chaquopy 16.1.0 (MIT)" in text
    assert CHAQ161_COMMIT in text
    assert CHAQ_LICENSE_BLOB in text and CHAQ_LICENSE_SHA in text
    assert "byte-identical" in flat
    assert 'PYTHON_VERSIONS.put("3.11.10", "1")' in text
    assert "CPython 3.11.10" in text
    assert "24 of 29 pip entries are version-pinned" in flat  # slice 64: 5 exact-URL pinned  # slice 42 supersedes slice-40/41 wording
    assert "### Full license text: chaquopy-libjpeg 1.5.3" in text
    assert "### Full license text: Chaquopy 16.0.0 (MIT)" not in text


def test_audit_slice41_section():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 41"):]; flat = _norm(sec)
    assert HEAD40 in sec
    assert CHAQ161_COMMIT in sec
    assert CHAQ_LICENSE_BLOB in sec and CHAQ_LICENSE_SHA in sec
    assert "byte-identical" in flat
    assert "$LDFLAGS" in sec and "-Wl,-z,max-page-size=16384" in sec
    assert "#1324" in sec and "16 KB mode" in flat
    assert 'PYTHON_VERSIONS.put("3.11.10", "1")' in sec
    assert str(NOTICES_BYTES) in sec and NOTICES_SHA256 in sec and OLD_NOTICES_SHA256 in sec
    assert str(288564) in sec
    assert "option (2) relink" in flat and "Option (3) exclusion remains REJECTED" in flat
    assert "UNPROVEN" in sec
    assert "deleted after" in flat
    assert "test_beast_slice41.py" in sec and "Not a device claim" in flat
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec and "Coexistence is NOT proven" in flat
    assert "CapNumThreads" in sec and "device/log-owed" in flat and "not claimed" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "smolagents 1.23.0" in sec
    assert "libz" in sec
    # Evidence update (commit-2): merged-APK inspection of CI run 49194928684.
    assert "49194928684" in sec and "98402179" in sec and "117617136" in sec
    assert "4151809bfba40dbdbc0095907944cf6f516fddc3" in sec
    assert "libcrypto_chaquopy.so" in sec and "3784" in sec and "3768" in sec
    assert "81/82" in sec and "NOT every-.so-16KB" in flat
    assert "21ef23ee332dc0c406d1ea0e1a0ebdb4f9251d478604361d5ae2c140399c325d" in sec
    assert "option (1) is PROVEN by the CI build" in flat


def test_inventory_slice41():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 41 record"):inv.index("\n---\n", inv.index("**Slice 41 record"))]
    flat = _norm(rec)
    assert HEAD40 in rec
    assert CHAQ161_COMMIT in rec
    assert CHAQ_LICENSE_BLOB in rec and CHAQ_LICENSE_SHA in rec
    assert "byte-identical" in flat
    assert "-Wl,-z,max-page-size=16384" in rec and "#1324" in rec
    assert 'version "16.0.0"' in rec and 'version "16.1.0"' in rec
    assert str(NOTICES_BYTES) in rec and NOTICES_SHA256 in rec and OLD_NOTICES_SHA256 in rec
    assert "UNPROVEN" in rec
    assert "KEEP-PIN" in rec and "coexistence still NOT proven" in flat
    assert "CapNumThreads" in rec and "device/log-owed" in flat
    assert "loaded=False" in rec and "test_beast_slice41.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "Since slice 41, `test_beast_slice41.py` additionally checks" in _norm(inv)
    assert "49194928684" in rec and "81/82" in rec and "21ef23ee332dc0c406d1ea0e1a0ebdb4f9251d478604361d5ae2c140399c325d" in rec
    assert "option (1) PROVEN by build" in _norm(rec)


def test_local_surfaces_unchanged():
    root = _root()
    script = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    assert 'SHERPA_VERSION="2.0.4"' in script
    assert 'SHERPA_SHA256="' + NEW_SHERPA_SHA256 + '"' in script
    assert "EN_BASE" not in script
    assert "asr/en" not in script
    assert "INTENTIONALLY NOT FETCHED" in script
    assert EN_REVISION in script
    asr = (_android(root) / "java/dev/jumi/voice/JumiAsr.kt").read_text()
    assert 'dir = "asr/en"' in asr and 'whisperLanguage = "en"' in asr
    sess = (_android(root) / "java/dev/jumi/voice/JumiVoiceInteractionSession.kt").read_text()
    assert "trying fallback" in sess and "fallback_model" in sess
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice40.py" in _discovered_test_names() and "test_beast_slice41.py" in _discovered_test_names()
    assert "rm -rf app/src/main/assets/asr/en" in workflow
    assert "-PjumiLite=true" in workflow
    runtime = _android(root) / "python/jumi_runtime"
    joined = "\n".join(p.read_text() for p in runtime.glob("*.py"))
    assert not re.search(r"\b(PIL|yaml|markupsafe)\b", joined)
    seam = (runtime / "smolagents_model.py").read_text()
    assert "from smolagents import Tool, ToolCallingAgent" in seam
    assert "_SMOLAGENTS_AVAILABLE = False" in seam


def test_no_tracked_binaries_and_guards():
    root = _root()
    tracked = subprocess.run(["git", "-C", str(root), "ls-files"], check=True, capture_output=True, text=True).stdout.splitlines()
    for p in tracked:
        assert not p.endswith((".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm", ".task", ".zip", ".aar", ".apk", ".whl")), p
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
