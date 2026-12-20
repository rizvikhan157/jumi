"""Slice 39 tests: pip-companion preflight + Chaquopy 16.1.0 check (audit only).

Proves local audit state only: Chaquopy pip index exact-pin
candidates for chaquopy-libjpeg 1.5.3 / chaquopy-freetype 2.9.1
(build 2) / chaquopy-libyaml 0.2.5 with wheel hashes, SONAMEs,
LOAD aligns (freetype 0x1000 exception recorded) and bundled
license files; consumer Requires-Dist re-verified; zero pip
transitives declared by the companions; Chaquopy 16.1.0
package-target.sh passing $LDFLAGS (option 1 GO, script-level
only); slice-38 scoped verdicts carried (BROKEN-BY-EVIDENCE
static, device UNPROVEN), rankings incl. three KEEP-PINs,
coexistence NOT proven, CapNumThreads device/log-owed,
slice-17 loaded semantics, frozen wire, EN exclusion, notices
unchanged, no tracked binaries (incl .whl). No device claim.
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

HEAD38 = "edbc9715d88c6412061103b750a3d9e09c1712ff"
CHAQUOPY_PIN16 = "8f02c3d6e1a68c8b960e31908e6a5e65e971180d"
CHAQUOPY_161_COMMIT = "0500374981298fb3a8e5879b56afd64f4b9bc9e0"
EN_REVISION = "d9533f69affd85061aee349af7fea5cb2996dbbe"
NEW_SHERPA_SHA256 = "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
# Audit-only slice: notices guard stays at slice-35 state.
# Slice 40 supersedes that guard with the 25-entry pip-companion state; that guard only.
# Slice 44 supersedes notices (llama.cpp MIT Appendix 2): new size/hash.
NOTICES_SHA256 = "7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3"
NOTICES_BYTES = 346030
LIBJPEG_WHEEL_SHA = "5555be57a2633fb5a3c0c810e89c8b705c471e3dabd95aa596fc7fdd48322728"
FREETYPE_WHEEL_SHA = "7a8262dc69d1bbf7209b3b7576744743670bd5a8cba48c7d8f08c151943ccbc7"
LIBYAML_WHEEL_SHA = "77f594d82adf2a1baf5f8340324ef06b7f54b1b0725b7d9b4ce8367e270ad5a2"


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


def test_audit_slice39_part_a_pip_preflight():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 39"):]; flat = _norm(sec)
    assert HEAD38 in sec
    assert "https://chaquo.com/pypi-13.1/" in sec
    assert "chaquopy_libjpeg-1.5.3-1-py3-none-android_21_arm64_v8a.whl" in sec
    assert LIBJPEG_WHEEL_SHA in sec and "176242" in sec
    assert "chaquopy_freetype-2.9.1-2-py3-none-android_21_arm64_v8a.whl" in sec
    assert FREETYPE_WHEEL_SHA in sec and "533849" in sec
    assert "chaquopy_libyaml-0.2.5-0-py3-none-android_24_arm64_v8a.whl" in sec
    assert LIBYAML_WHEEL_SHA in sec and "58012" in sec
    assert 'install("chaquopy-libjpeg==1.5.3")' in sec
    assert 'install("chaquopy-freetype==2.9.1")' in sec
    assert 'install("chaquopy-libyaml==0.2.5")' in sec
    assert ">=2.9.1" in sec and ">=1.5.3" in sec and ">=0.2.5" in sec
    assert "pillow>=10.0.1" in sec
    assert "pillow-11.0.0-0-cp311-cp311-android_24_arm64_v8a.whl" in sec
    assert "pyyaml-6.0.3-0-cp311-cp311-android_24_arm64_v8a.whl" in sec
    assert "libjpeg_chaquopy.so" in sec and "libfreetype.so" in sec and "libyaml-0.so" in sec
    assert "483520" in sec and "834864" in sec and "193040" in sec
    assert "0x10000" in sec and "0x1000" in sec and "0x4000" in sec
    assert "LICENSE.md" in sec and "FTL.TXT" in sec
    assert "5c08657e" in sec and "08c13575" in sec and "c4011244" in sec
    assert "libz.so" in sec
    assert "zero" in flat and "transitive" in flat
    assert "PREFLIGHT-READY-FOR-LATER-EXPLICIT-PIP-FIX-SLICE" in sec
    assert "BROKEN-BY-EVIDENCE" in sec and "UNPROVEN" in sec
    assert "deleted after inspection" in flat
    assert "test_beast_slice39.py" in sec and "Not a device claim" in flat
    assert "272038" in sec


def test_audit_slice39_part_b_chaquopy161():
    root = _root(); audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 39"):]; flat = _norm(sec)
    assert CHAQUOPY_PIN16 in sec and CHAQUOPY_161_COMMIT in sec
    assert "package-target.sh" in sec and "$LDFLAGS" in sec
    assert "max-page-size=16384" in sec
    assert "linked in 16 KB" in flat
    assert "dbbc8236" in sec and "99b8a249" in sec and "56ff9782" in sec
    assert "GO via Chaquopy" in sec
    assert "option (2)" in flat and "option (4)" in flat
    assert "AndroidPlatform.loadNativeLibs()" in sec
    assert "exclusion remains **rejected**" in flat
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec and "Coexistence is NOT proven" in flat
    assert "CapNumThreads" in sec and "device/log-owed" in flat and "not claimed" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "smolagents 1.23.0" in sec


def test_inventory_slice39():
    root = _root(); inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 39 record"):inv.index("\n---\n", inv.index("**Slice 39 record"))]
    flat = _norm(rec)
    assert HEAD38 in rec
    assert "chaquo.com/pypi-13.1" in rec
    assert LIBJPEG_WHEEL_SHA in rec and FREETYPE_WHEEL_SHA in rec and LIBYAML_WHEEL_SHA in rec
    assert CHAQUOPY_161_COMMIT in rec and CHAQUOPY_PIN16 in rec
    assert "package-target.sh" in rec and "$LDFLAGS" in rec and "max-page-size=16384" in rec
    assert "PREFLIGHT-READY-FOR-LATER-EXPLICIT-PIP-FIX-SLICE" in rec
    assert "BROKEN-BY-EVIDENCE" in flat and "UNPROVEN" in flat
    assert ">=1.5.3" in rec and ">=2.9.1" in rec and ">=0.2.5" in rec
    assert "FTL.TXT" in rec and "08c13575" in rec
    assert "0x1000" in rec
    assert "272038" in rec and "4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703" in rec  # historical record; live guard superseded in slice 40
    assert "KEEP-PIN" in rec and "coexistence still NOT proven" in flat
    assert "CapNumThreads" in rec and "device/log-owed" in flat
    assert "loaded=False" in rec and "test_beast_slice39.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "Since slice 39, `test_beast_slice39.py` additionally checks" in _norm(inv)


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
    assert "test_beast_slice38.py" in _discovered_test_names() and "test_beast_slice39.py" in _discovered_test_names()
    assert "rm -rf app/src/main/assets/asr/en" in workflow
    assert "-PjumiLite=true" in workflow
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    assert 'options("--no-deps")' in gradle
    assert 'install("pillow==11.0.0")' in gradle
    assert 'install("pyyaml==6.0.3")' in gradle
    assert 'install("markupsafe==3.0.3")' in gradle
    # Audit-only slice: companions NOT yet installed, Chaquopy pin NOT moved.
    # Slice 40 supersedes the audit-only absence asserts: companions installed, plugin still 16.0.0.
    assert 'install("chaquopy-libjpeg==1.5.3")' in gradle and 'install("chaquopy-freetype @ https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl")' in gradle  # slice 42 URL pin supersedes ==2.9.1
    assert 'install("chaquopy-libyaml==0.2.5")' in gradle and "extractPackages" not in gradle
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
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
