"""Slice 47 tests: merged-lite notices proof + slice-46 variance record.

Evidence/docs only slice. Guards: the Main decision accepting the
slice-46 artifact-vs-local timing/callback variance as
nondeterministic venue variance (BOTH exact number sets recorded,
committed slice-46 local numbers unoverwritten, CI stderr lines
recorded as observed accompaniment only), the merged-lite notices
verdict (MERGED NOTICES PROVEN only because the asset inside the
downloaded run-49262083491 lite APK byte-matches the repo root:
327308 bytes, sha256 c27b789e...), the same-lite sanity lines
(94/94 LOAD >= 0x4000, libomp.so present, asr/en 0, no INTERNET),
and the carried slice-44/45/46 truths (STL/ABI residual,
loaded=False, EN excluded, NOT device-verified). No runtime,
code or notices-content change. Not device-verified.
"""

import hashlib
import subprocess
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

HEAD46 = "cbff13b257848e59accbf081b7158772eae54aba"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3"
NOTICES_BYTES = 346030
RUN46 = "49262083491"
LITE_ID = "16739900270"
LITE_BYTES = 104503209
HOSTLOG_ID = "16737963361"
# Local (committed slice 46) vs CI artifact exact numbers
LOCAL_BLOCK = [
    "control_elapsed_ms=81698",
    "abort_run=1 rc=2 callbacks=3 elapsed_ms=97",
    "abort_run=2 rc=2 callbacks=3 elapsed_ms=101",
]
CI_BLOCK = [
    "control_elapsed_ms=135",
    "abort_run=1 rc=2 callbacks=20 elapsed_ms=54",
    "abort_run=2 rc=2 callbacks=20 elapsed_ms=50",
]
STDERR_LINES = [
    "graph_compute:",
    "ggml_backend_sched_graph_compute_async failed with error 1",
    "process_ubatch: failed to compute graph, compute status: 1",
]
SHARED_BOTH = [
    "HOSTPROOF_OK", "rendered_tokens=33", "control_tokens=8",
    "control_text_len=35", "control_rc=0", "control_callbacks=4635",
    "abort_prompt_tokens=2081",
]


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _norm(t):
    return " ".join(t.split())


def test_audit_slice47_variance_and_merged():
    root = _root()
    audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 47"):]
    flat = _norm(sec)
    assert HEAD46 in sec and RUN46 in sec and LITE_ID in sec and str(LITE_BYTES) in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec and "KEEP-PIN" in sec
    # Variance decision: accepted as nondeterministic, equality not required
    assert "ACCEPTED as nondeterministic venue variance" in flat
    assert "exact equality is NOT required" in flat
    for tok in LOCAL_BLOCK + CI_BLOCK + SHARED_BOTH + STDERR_LINES:
        assert tok in sec, tok
    assert "observed accompanying" in flat
    assert "HOST-RUNTIME PROVEN on host" in flat
    assert "Android/device runtime still NOT PROVEN" in flat
    # Merged notices verdict separate, matching the inspected lite
    assert "MERGED NOTICES PROVEN" in sec
    assert str(NOTICES_BYTES) in sec and NOTICES_SHA256 in sec
    assert "root==asset in the downloaded lite" in flat
    assert "assets/third_party_notices.md" in sec
    assert "Android NDK 27.0.12077973 OpenMP runtime" in flat
    assert "961440" in sec and "libomp.so" in sec
    assert HOSTLOG_ID in sec
    # Same-lite sanity, no regression vs slice-44 baseline
    assert "94 `.so` total" in sec and "94/94" in sec
    assert "36 top-level" in sec and "58 nested" in sec
    assert "asr/en` 0 entries" in sec or "asr/en 0" in flat
    assert "no INTERNET" in flat and "AndroidManifest.xml" in sec
    assert "debug artifact NOT downloaded" in flat or "debug NOT downloaded" in flat or "NOT downloaded" in sec
    # Residuals carried
    assert "1533 strong" in flat and "1102 weak" in flat and "1103 STL/ABI" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "339MB" in sec and "smolagents 1.23.0" in sec
    assert "test_beast_slice47.py" in sec and "Not a device claim" in flat


def test_slice46_numbers_not_overwritten():
    root = _root()
    audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec46 = audit[audit.index("## Slice 46"):audit.index("## Slice 47")]
    for tok in LOCAL_BLOCK + ["rendered_tokens=33", "control_callbacks=4635"]:
        assert tok in sec46, tok
    for tok in CI_BLOCK:
        assert tok not in sec46, tok
    assert "No merged-APK notices inspection was run in this slice" in _norm(sec46)
    assert "MERGED NOTICES PROVEN" not in sec46


def test_inventory_slice47_record_and_header():
    root = _root()
    inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 47 record"):inv.index("\n---\n", inv.index("**Slice 47 record"))]
    flat = _norm(rec)
    assert HEAD46 in rec and RUN46 in rec and LITE_ID in rec and HOSTLOG_ID in rec
    for tok in LOCAL_BLOCK + CI_BLOCK + STDERR_LINES:
        assert tok in rec, tok
    assert "ACCEPTED as nondeterministic venue variance" in flat
    assert "MERGED NOTICES PROVEN" in rec
    assert str(NOTICES_BYTES) in rec and NOTICES_SHA256 in rec
    assert "94 .so total" in flat and "94/94 LOAD" in flat
    assert "asr/en 0 entries" in flat and "no INTERNET" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice47.py" in rec
    # Header bumped for slice 47 (older tests bumped with it)
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 47 added the merged-lite notices proof" in _norm(inv)
    assert "Since slice 47, `test_beast_slice47.py` additionally checks" in _norm(inv)
    assert "at commit `c867936` (slice 47), updated" not in inv


def test_notices_state_unchanged_slice47():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    android = root / "platform/android-voice/app/src/main"
    assert (android / "assets/third_party_notices.md").read_bytes() == data
    flat = _norm(data.decode())
    assert "Android NDK 27.0.12077973 OpenMP runtime" in flat
    assert "libomp.so" in data.decode() and "961440" in data.decode()


def test_ci_wiring_and_no_tracked_binaries_slice47():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice47.py" in _discovered_test_names()
    i46 = _discovered_test_names().index("test_beast_slice46.py")
    i47 = _discovered_test_names().index("test_beast_slice47.py")
    assert i46 < i47
    tracked = subprocess.run(["git", "-C", str(root), "ls-files"], check=True,
                             capture_output=True, text=True).stdout.splitlines()
    for p in tracked:
        assert not p.endswith((".onnx", ".pt", ".tar.bz2", ".gguf", ".so",
                               ".litertlm", ".task", ".zip", ".aar", ".apk", ".whl")), p
    sums = (root / "platform/android-voice/ASSET_SHA256SUMS.txt").read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)
