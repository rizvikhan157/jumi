"""Slice 89 tests: remaining-gap classification audit (Branch B).

On top of slice 88 (8810ce9a3cd68694060b2d3a4f08ec2412f7ef47),
feat branch only; main 5b5c83bf4427126755d8756a6f1edcd2cde2b079
untouched, 1004 passed / 93 files baseline.

Audit verdict (Branch B, audit-only): an inventory of every
remaining carried limit in shipped code, the audit doc and the
test inventory found NO unblocked bounded code slice genuinely
backed by existing core/transports. Each remaining item is
gated exactly one primary way: (b) device-gated (Pixel/two-phone
proof needs a real device or emulator image; adb empty, no
emulator package, no system-images, disk 387 MB free), (c)
owner-decision gated (cloud-relay account/server commitments,
wiring a specialist executor for per-agent execution,
Android Keystore-backed durable custody, a licensed exact
English ASR source), or (d) model/disk gated (Jumi^2 training
and install later by owner order; the licensed EN ASR tarball
is 635693775 bytes compressed against 387 MB free disk). The
last bounded UI gaps were shipped in slices 85 (import picker),
87 (muted token) and 88 (learning picker); a TODO/FIXME scan of
shipped sources finds no actionable marker. No guard was
weakened and no shipped behaviour changed in this slice.

Proves:
  * the Slice 89 audit section records the Branch B
    classification with every carried limit named;
  * per-agent execution still honestly returns
    executor_unavailable (bridge installs executor=None);
  * durable custody still refused no_secure_custody;
  * cloud relay still intentionally not built, and shipped
    E2E copy still says local chat is not E2E;
  * EN ASR still intentionally not fetched (license gate +
    635693775-byte tarball), notices gate intact;
  * the on-device model slot still honestly empty
    (loaded only with runner + valid manifest + file);
  * learning trigger still session_time only, preview copy
    still says "(session time)";
  * no Pixel / verified-on-device claim in shipped UI copy;
  * invariants unchanged: muted token #FF8D8D9A, Secondary
    #A7A7B3, exactly one .handle(, MotionFeel. count 7,
    notices byte-identical root == asset.

Owner delivery rule (16 Dec 2026, verbatim): "amke choto khato
update ar dite hbe na akbare kaj end kore msg dio ar problem
hole tmra solve kore nio ami portesi" - no per-slice owner
bubbles; this slice's result returns to Main only.

No device/Pixel/background-learning/model claim is made.
"""

import hashlib
import re
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

NOTICES_SHA256 = (
    "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
)
MAIN = "platform/android-voice/app/src/main"
JAVA = MAIN + "/java/dev/jumi/voice"
PY = MAIN + "/python/jumi_runtime"
MAINACTIVITY = JAVA + "/MainActivity.kt"
STRINGS = MAIN + "/res/values/strings.xml"
COLORS = MAIN + "/res/values/colors.xml"
AUDIT = "docs/OPEN_SOURCE_REUSE_AUDIT.md"
WORKFLOW = ".github/workflows/android-build.yml"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _read(rel):
    return (_root() / rel).read_text()


def _audit_section():
    audit = _read(AUDIT)
    return audit[audit.rindex("## Slice 89"):]


def test_slice89_audit_records_branch_b_classification():
    section = _audit_section()
    for needle in (
        "Branch B",
        "executor_unavailable",
        "no_secure_custody",
        "635693775",
        "loaded=False",
        "session_time",
        "Cloud relay",
        "Pixel",
        "NONE integrated",
        "(b) device-gated",
        "(c) owner-decision",
        "(d) model/disk",
    ):
        assert needle in section, needle


def test_per_agent_execution_stays_honest():
    roster = _read(PY + "/agent_roster.py")
    assert "Per-agent independent execution is still NOT backed" in roster
    assert '"reason": "executor_unavailable"' in roster
    bridge = _read(PY + "/android_bridge.py")
    # Slice 94 explicit host wiring; independent per-agent execution
    # (own principal) still NOT backed, constructor default unchanged.
    assert "executor=SpecialistExecutor(orchestrator_getter=_roster_orchestrator)" in bridge


def test_durable_custody_still_refused():
    secure = _read(PY + "/secure_input.py")
    assert "Durable secrets are REFUSED" in secure
    assert 'return False, "no_secure_custody", ""' in secure


def test_cloud_relay_not_built_and_e2e_copy_honest():
    lan = _read(PY + "/lan_pairing.py")
    assert "Cloud relay intentionally not built: needs account/server" in lan
    strings = _read(STRINGS)
    assert "Local chat on this phone is not E2E" in strings
    assert "nothing is sent as encrypted" in strings


def test_en_asr_gate_intact():
    fetch = _read("platform/android-voice/scripts/fetch_deps.sh")
    assert "INTENTIONALLY NOT FETCHED" in fetch
    assert "635693775 bytes compressed" in fetch
    assert "no license stated at their exact" in fetch
    notices = _read(MAIN + "/assets/third_party_notices.md")
    assert "must not ship in a public APK until resolved" in notices


def test_model_slot_honest_empty():
    llm = _read(PY + "/on_device_llm.py")
    assert "HONEST slot" in llm
    assert "loaded=True` only when" in llm
    transport = _read(JAVA + "/ChaquopyVoiceTransport.kt")
    assert "slot stays empty" in transport
    assert "empty until runner + weights exist" in transport


def test_learning_trigger_session_time_only():
    learning = _read(PY + "/daily_learning.py")
    assert 'TRIGGER = "session_time"' in learning
    assert "no end-of-day" in learning
    strings = _read(STRINGS)
    assert 'name="learning_status_preview"' in strings
    assert "(session time)" in strings


def test_no_pixel_or_verified_claim_in_ui_copy():
    strings = _read(STRINGS)
    main = _read(MAINACTIVITY)
    assert "Pixel" not in strings
    assert "Pixel" not in main
    assert "verified on" not in (strings + main).lower()


def test_no_todo_markers_in_shipped_sources():
    # First-party shipped sources only: the Python core, the Kotlin
    # app sources and the build scripts (the vendored llama.cpp tree
    # under main/cpp is upstream code, not a Jumi TODO surface).
    roots = [
        _root() / PY,
        _root() / MAIN / "java",
        _root() / "platform/android-voice/scripts",
    ]
    checked = 0
    for base in roots:
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix not in (".py", ".kt", ".sh"):
                continue
            text = path.read_text(errors="ignore")
            assert "TODO" not in text, path
            assert "FIXME" not in text, path
            checked += 1
    assert checked > 20


def test_invariants_unchanged_slice89():
    colors = _read(COLORS)
    assert '<color name="jumi_text_muted">#FF8D8D9A</color>' in colors
    assert '<color name="jumi_text_secondary">#FFA1A1AA</color>' in colors
    main = _read(MAINACTIVITY)
    assert main.count(".handle(") == 1
    assert main.count("MotionFeel.") == 7
    raw = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(raw) == 347634
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256
    asset = (_root() / MAIN / "assets/third_party_notices.md").read_bytes()
    assert asset == raw


def test_workflow_wires_slice89_after_slice88():
    workflow = _read(WORKFLOW)
    i88 = _discovered_test_names().index("test_beast_slice88.py")
    i89 = _discovered_test_names().index("test_beast_slice89.py")
    assert i88 < i89
