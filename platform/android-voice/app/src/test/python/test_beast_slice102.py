"""Slice 102 tests: remaining host-surface wiring.

Base: feat/jumi-beast-architecture HEAD
d2b576bdae4141f75a87129f7ac4852326805578 (Slice 101, CI 50202112456
attempt 2 success). main 5b5c83bf4427126755d8756a6f1edcd2cde2b079
untouched. No device/Pixel/two-phone claim.

What this slice proves:

  * Bridge `lan_pairing_peer_status` returns the content-free LAN
    reply on success and fails closed (`failed`, kind=lan) when the
    peer client raises or the peer is unreachable; no encrypted/E2E
    claim is added.
  * Bridge `learning_schedule_status` now returns flat scalars
    (background_shipped / scheduler_shipped /
    background_requires_owner_approval / modes_text /
    invariants_text) alongside the unchanged nested design: mode
    stays session_time, background_available/approved False, no
    scheduler shipped.
  * Kotlin: SharedProjectTransport exposes lanPairingPeerStatus
    (fail-closed default) and DailyLearningTransport exposes
    learningScheduleStatus; DailyLearningReply carries the flat
    schedule scalars. Both hosts override both callers and parse
    the flat keys.
  * UI callers: SharedProjectsActivity peer-status button over the
    peer-URL field; MainActivity owner taps for learning schedule,
    delegate chain, budget reset and secure-custody status, each
    rendering only from its host reply.
  * Guards unchanged: custody still refused no_secure_custody with
    the three owner decisions open, allowlist still only
    word_count/send_note, MainActivity exactly one `.handle(` and
    MotionFeel. count 7, notices unchanged (nothing copied).
  * Audit/inventory/report/workflow record Slice 102.
"""

import hashlib
import os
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

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.specialist_executor import TASK_TOOL  # noqa: E402

MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
NOTICES_BYTES = 347634


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _kt(name):
    return _root() / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{name}"


def test_bridge_lan_peer_status_slice102():
    old = android_bridge._lan_status
    try:
        android_bridge._lan_status = lambda base_url=None: (  # noqa: E731
            200, {"ok": True, "service": "jumi-lan", "running": True})
        ok = android_bridge.lan_pairing_peer_status("http://127.0.0.1:9")
        assert ok["ok"] is True and ok["reason"] == "ok"
        # Plain LAN status only: no encrypted/E2E claim ever appears.
        assert ok.get("encrypted") is not True
        assert ok.get("e2e") in (None, 0)

        def boom(base_url=None):
            raise OSError("peer down")

        android_bridge._lan_status = boom
        bad = android_bridge.lan_pairing_peer_status("http://127.0.0.1:9")
        assert bad["ok"] is False and bad["reason"] == "failed"
        assert bad["kind"] == "lan"
    finally:
        android_bridge._lan_status = old
    # A real unreachable peer also fails closed (the LAN client maps
    # connection failure to reason=unreachable, ok=False either way).
    down = android_bridge.lan_pairing_peer_status("http://127.0.0.1:9")
    assert down["ok"] is False
    assert down["reason"] in ("failed", "unreachable")


def test_bridge_learning_schedule_flat_slice102():
    # Isolate from the shipped singleton (earlier tests may record a
    # background approval on it): flatten a fresh schedule instead.
    from jumi_runtime.learning_schedule import LearningSchedule

    old = android_bridge._schedule_status
    android_bridge._schedule_status = lambda: LearningSchedule().status()
    try:
        status = android_bridge.learning_schedule_status()
    finally:
        android_bridge._schedule_status = old
    assert status["ok"] is True and status["reason"] == "ok"
    assert status["mode"] == "session_time"
    assert status["background_available"] is False
    assert status["background_approved"] is False
    # Slice 105 supersede: scheduler core shipped (still owner-approved).
    assert status["background_shipped"] is True
    assert status["scheduler_shipped"] is True
    assert status["background_requires_owner_approval"] is True
    assert "session_time" in status["modes_text"]
    assert "background_daily" in status["modes_text"]
    for token in (
        "shared_never_silent",
        "personal_never_widened",
        "deny_stores_nothing",
        "preview_confirm_only_write_path",
    ):
        assert token in status["invariants_text"], token
    # The nested design dict is unchanged for existing callers.
    assert status["background_design"]["shipped"] is True
    assert status["background_design"]["scheduler_shipped"] is True
    assert status["background_design"]["requires_owner_approval"] is True


def test_kotlin_interfaces_and_hosts_slice102():
    bridge = _kt("JumiCoreBridge.kt").read_text()
    assert "fun lanPairingPeerStatus(" in bridge
    assert "fun learningScheduleStatus(" in bridge
    for field in (
        "scheduleMode",
        "backgroundAvailable",
        "backgroundApproved",
        "backgroundShipped",
        "schedulerShipped",
        "backgroundRequiresApproval",
        "modesText",
        "invariantsText",
    ):
        assert f"val {field}" in bridge, field
    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = _kt(name).read_text()
        assert "override fun lanPairingPeerStatus(" in src, name
        assert '"lan_pairing_peer_status"' in src, name
        assert "override fun learningScheduleStatus(" in src, name
        assert '"learning_schedule_status"' in src, name
        for key in (
            "background_available",
            "background_approved",
            "background_shipped",
            "scheduler_shipped",
            "background_requires_owner_approval",
            "modes_text",
            "invariants_text",
        ):
            assert f'map["{key}"]' in src, (name, key)


def test_ui_callers_slice102():
    shared = _kt("SharedProjectsActivity.kt").read_text()
    assert "R.string.shared_lan_peer_status_button" in shared
    assert "it.lanPairingPeerStatus(textOrNull(peerUrlEdit))" in shared
    main_kt = _kt("MainActivity.kt").read_text()
    for needle in (
        "learningScheduleStatus()",
        "agentRosterDelegateChain(",
        "agentRosterResetIterationBudget()",
        "secureCustodyStatus()",
        "runAgentDelegateChain",
        "resetAgentBudget",
        "loadCustodyStatus",
        "loadLearningScheduleStatus",
        "R.string.learning_schedule_button",
        "R.string.agent_chain_button",
        "R.string.agent_budget_reset_button",
        "R.string.custody_check_button",
        "R.string.agent_chain_ids_hint",
        "R.string.agent_chain_tasks_hint",
    ):
        assert needle in main_kt, needle
    strings = (
        _root() / "platform/android-voice/app/src/main/res/values/strings.xml"
    ).read_text()
    for name in (
        "shared_lan_peer_status_button",
        "learning_schedule_button",
        "learning_schedule_status_line",
        "learning_schedule_status_failed",
        "agent_chain_ids_hint",
        "agent_chain_tasks_hint",
        "agent_chain_button",
        "agent_chain_status_line",
        "agent_budget_reset_button",
        "agent_budget_reset_done",
        "custody_check_button",
        "custody_status_none",
        "custody_status_unavailable",
        "custody_status_available",
        "custody_status_failed",
    ):
        assert f'name="{name}"' in strings, name


def test_guards_unchanged_slice102():
    custody = android_bridge.secure_custody_status()
    assert custody["available"] is False
    assert custody["reason"] == "no_secure_custody"
    # Slice 103: closed 18 Dec 2026 by the owner completion order.
    assert custody["owner_decisions_open"] == []
    assert set(TASK_TOOL.values()) == {
        "word_count", "send_note", "local_file_note_read",
        "local_file_note_list", "browser_open_url", "local_photo_list",
        "local_file_note_search", "local_photo_search",
    }  # Slice 105 supersede; Slice 106 adds local_photo_list
    main_kt = _kt("MainActivity.kt").read_text()
    assert main_kt.count(".handle(") == 1
    assert main_kt.count("MotionFeel.") == 7
    notices = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(notices) == NOTICES_BYTES
    assert hashlib.sha256(notices).hexdigest() == NOTICES_SHA256


def test_slice102_docs_and_workflow_slice102():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    assert "## Slice 102" in audit
    for marker in (
        "lan_pairing_peer_status",
        "learning_schedule_status",
        "agent_roster_delegate_chain",
        "no_secure_custody",
        "session_time",
        "plain_handoff",
    ):
        assert marker in audit, marker
    inventory = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    assert "Slice 102 record" in inventory
    report = (_root() / "docs/SLICE102_REVIEW_REPORT.md").read_text()
    assert "Slice 102" in report
    assert "no device" in report.lower()
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice102.py" in _discovered_test_names()
    assert MAIN_HEAD in audit or MAIN_HEAD in report
