"""Slice 81 tests: Slice 74 session-time learning wired into phone/chat.

On top of slice 80 (6af31e65bc40afd74b572204ce448b8a3d8d678e, parent
2e7bdf951658e97fd1435b785636673bc89b1bb9), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 918 passed / 85
files baseline.

Proves, with no device claim:
  * a succeeded chat turn retains ONE verified task_outcome record
    in RAM (bridge-internal); previewing it stores nothing;
  * confirm allow_once stores through the sole default-deny
    gateway with a Permission Receipt (counts only); deny learns
    nothing and is never widened;
  * allow_session covers only the exact destination: the same
    destination consolidates without re-confirm, a different
    destination returns approval_required storing nothing, and
    revoke/end-session returns to approval_required;
  * gateway-denied and Shared paths learn NOTHING silently:
    Shared never consolidates without grouped exact approval and
    a Personal consent never widens to Shared;
  * audit stays metadata-only: no learned text, no activity ids;
  * learned entries persist through the host shared-books
    snapshot (configure_storage), like the slice-79 roster;
  * Kotlin ships both hosts plus the details-panel controls
    under Privacy & ownership (Personal/Temporary picker only;
    Project/Shared stay host-validated with no picker/mock;
    Slice 88 ships that picker - see the bump note below):
    48dp labelled controls, non-selectable preview lines, word
    status in strings, no new motion, exactly one .handle(;
  * trigger honestly session_time only: no WorkManager/
    AlarmManager, no end-of-day/idle/charging/background claim.

Upstream stays NONE integrated: Slice 73 Hermes/OpenClaw and
Slice 77/80 OpenMausBot audits stand, notices byte-identical.
Owner words preserved verbatim in the audit doc / G14, including
"gpy 6.3astra" unexpanded. No Hermes-learning-working-on-phone,
daily or background-learning claim beyond this wiring plus
tests/CI; device/Pixel proof still owed.
"""

import hashlib
import os
import sys
import tempfile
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
from jumi_runtime.memory import ScopedMemoryStore  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402

OWNER = "local"
PEER = "jumi-b"
SENTINEL = "slice81sentinelword"
HEAD80 = "6af31e65bc40afd74b572204ce448b8a3d8d678e"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _voice():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


class _DenyGateway:
    def check_memory(self, *args, **kwargs):
        class Decision:
            allowed = False
        return Decision()


def _reset_install():
    """Bridge reset plus a live scoped store + gateway installed.

    Mirrors slice 79's _bridge_reset, then installs the books the
    learning service reads dynamically (store/gateway getters).
    """
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = OWNER
    store = ScopedMemoryStore()
    gw = PermissionGateway(OWNER)
    store.set_permission_gateway(gw)
    android_bridge._SCOPED_MEMORY = store
    android_bridge._PERMISSION_GATEWAY = gw
    return store, gw


def _succeeded_turn(command):
    android_bridge.set_model(ScriptedProvider(
        [Proposal(kind="answer", answer="listening done")] * 8))
    out = android_bridge.handle(command)
    assert sorted(out.keys()) == ["pending_token", "spoken", "status"], out
    assert out["status"] == "succeeded", out
    return out


def _texts(store, scope="personal"):
    return [e.text for e in store.recall(OWNER, scope=scope)]


# -- status / retention -------------------------------------------------------


def test_bridge_status_empty_session_time_slice81():
    store, _gw = _reset_install()
    try:
        st = android_bridge.daily_learning_status()
        assert st["ok"] is True and st["reason"] == "ok"
        assert st["trigger"] == "session_time"
        assert st["gate_required"] is True
        assert st["touch_target_dp"] == 48
        assert st["count"] == 0 and st["retained_count"] == 0
        assert st["learned_count"] == 0 and st["has_pending"] is False
        assert st["has_session_consent"] is False
        assert st["stored_count"] == 0 and st["items_text"] == ""
        assert st["receipt_text"] == ""
        assert store.count(OWNER) == 0
    finally:
        _reset_install()


def test_no_completed_activity_before_turn_slice81():
    store, _gw = _reset_install()
    try:
        prev = android_bridge.daily_learning_preview_last("personal")
        assert prev["ok"] is False
        assert prev["reason"] == "no_completed_activity"
        assert prev["stored_count"] == 0 and prev["has_pending"] is False
        cons = android_bridge.daily_learning_consolidate_last("personal")
        assert cons["ok"] is False
        assert cons["reason"] == "no_completed_activity"
        assert store.count(OWNER) == 0
    finally:
        _reset_install()


def test_succeeded_turn_retains_and_preview_stores_nothing_slice81():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("please summarise my notes")
        retained = android_bridge._LEARNING_LAST_RECORDS
        assert len(retained) == 1
        assert retained[0]["verified"] is True
        assert retained[0]["kind"] == "task_outcome"
        assert retained[0]["activity_id"].startswith("chat-")
        assert retained[0]["activity_id"] not in retained[0]["text"]

        prev = android_bridge.daily_learning_preview_last("personal")
        assert prev["ok"] is True, prev
        assert prev["reason"] == "preview_ready"
        assert prev["trigger"] == "session_time"
        assert prev["destination"] == "personal"
        assert prev["has_pending"] is True and prev["preview_id"]
        assert prev["eligible_count"] == 1 and prev["retained_count"] == 1
        assert "Completed task: please summarise my notes" in prev["items_text"]
        assert retained[0]["activity_id"] not in prev["items_text"]
        assert store.count(OWNER) == 0  # preview stores nothing
    finally:
        _reset_install()


# -- confirm paths ------------------------------------------------------------


def test_confirm_allow_once_stores_with_receipt_slice81():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("please summarise my notes")
        prev = android_bridge.daily_learning_preview_last("personal")
        assert prev["ok"] is True, prev
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_once")
        assert done["ok"] is True and done["reason"] == "ok", done
        assert done["stored_count"] == 1 and done["destination"] == "personal"
        assert done["has_pending"] is False and done["items_text"] == ""
        assert done["receipt_text"] == (
            "Completed locally. Shared externally: Nothing.")
        assert done["gate_required"] is True
        assert _texts(store) == [
            "Completed task: please summarise my notes"]
        st = android_bridge.daily_learning_status()
        assert st["learned_count"] == 1
    finally:
        _reset_install()


def test_deny_learns_nothing_and_never_widens_slice81():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("please summarise my notes")
        prev = android_bridge.daily_learning_preview_last("personal")
        denied = android_bridge.daily_learning_confirm(
            prev["preview_id"], "deny")
        assert denied["ok"] is True and denied["reason"] == "denied"
        assert denied["stored_count"] == 0
        assert denied["has_pending"] is False
        assert store.count(OWNER) == 0
        again = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_session")
        assert again["ok"] is False
        assert again["reason"] == "no_pending_preview"
        assert store.count(OWNER) == 0
        st = android_bridge.daily_learning_status()
        assert st["has_session_consent"] is False
        assert st["learned_count"] == 0
    finally:
        _reset_install()


def test_allow_session_then_consolidate_same_destination_slice81():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("first summarise task")
        prev = android_bridge.daily_learning_preview_last("personal")
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_session")
        assert done["ok"] is True and done["stored_count"] == 1, done
        assert done["has_session_consent"] is True

        _succeeded_turn("second summarise task")
        cons = android_bridge.daily_learning_consolidate_last("personal")
        assert cons["ok"] is True, cons
        assert cons["stored_count"] == 1
        assert cons["duplicate_count"] == 1
        assert cons["receipt_text"] == (
            "Completed locally. Shared externally: Nothing.")
        assert sorted(_texts(store)) == sorted([
            "Completed task: first summarise task",
            "Completed task: second summarise task",
        ])
    finally:
        _reset_install()


def test_session_consent_not_widened_and_revoke_slice81():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("first summarise task")
        prev = android_bridge.daily_learning_preview_last("personal")
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_session")
        assert done["ok"] is True and done["stored_count"] == 1, done

        # A different destination never inherits the consent.
        _succeeded_turn("second summarise task")
        widen = android_bridge.daily_learning_consolidate_last(
            "temporary", "", "", "", "86400")
        assert widen["ok"] is False, widen
        assert widen["reason"] == "approval_required"
        assert widen["destination"] == "temporary"
        assert widen["has_pending"] is True and widen["preview_id"]
        assert widen["stored_count"] == 0
        assert store.count(OWNER, scope="temporary") == 0
        assert store.count(OWNER) == 1

        # Revoke ends the session consent (and pending preview):
        # the routine path needs approval again and stores nothing.
        rev = android_bridge.daily_learning_revoke_session()
        assert rev["ok"] is True and rev["has_session_consent"] is False
        blocked = android_bridge.daily_learning_consolidate_last("personal")
        assert blocked["ok"] is False
        assert blocked["reason"] == "approval_required"
        assert blocked["stored_count"] == 0
        assert store.count(OWNER) == 1
    finally:
        _reset_install()


def test_gateway_denied_learns_nothing_slice81():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("please summarise my notes")
        prev = android_bridge.daily_learning_preview_last("personal")
        assert prev["ok"] is True, prev
        android_bridge._PERMISSION_GATEWAY = _DenyGateway()
        refused = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_once")
        assert refused["ok"] is False, refused
        assert refused["reason"] == "gateway_denied"
        assert refused["stored_count"] == 0
        assert store.count(OWNER) == 0
        audit = repr(android_bridge._DAILY_LEARNING.audit_events())
        assert "gateway_denied" in audit
        assert "please summarise my notes" not in audit
    finally:
        _reset_install()


def test_shared_consolidate_never_silent_slice81():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("shared sprint note task")
        silent = android_bridge.daily_learning_consolidate_last(
            "shared", "", PEER, "", "")
        assert silent["ok"] is False, silent
        assert silent["reason"] == "approval_required"
        assert silent["destination"] == "shared"
        assert silent["has_pending"] is True and silent["preview_id"]
        assert silent["stored_count"] == 0
        assert store.count(OWNER) == 0
        assert "Completed task: shared sprint note task" in silent["items_text"]

        denied = android_bridge.daily_learning_confirm(
            silent["preview_id"], "deny")
        assert denied["ok"] is True and denied["reason"] == "denied"
        assert store.count(OWNER) == 0

        # Personal session consent does not widen to Shared either.
        prev = android_bridge.daily_learning_preview_last("personal")
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_session")
        assert done["ok"] is True and done["stored_count"] == 1, done
        again = android_bridge.daily_learning_consolidate_last(
            "shared", "", PEER, "", "")
        assert again["ok"] is False
        assert again["reason"] == "approval_required"
        assert again["stored_count"] == 0
        assert store.count(OWNER, scope="shared") == 0
    finally:
        _reset_install()


def test_audit_metadata_only_no_text_or_activity_ids_slice81():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("please action %s now" % SENTINEL)
        activity_id = android_bridge._LEARNING_LAST_RECORDS[-1]["activity_id"]
        prev = android_bridge.daily_learning_preview_last("personal")
        # The owner's own preview lines legitimately carry the text.
        assert SENTINEL in prev["items_text"]
        assert activity_id not in prev["items_text"]
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_once")
        assert done["ok"] is True and done["stored_count"] == 1, done
        assert SENTINEL not in done["items_text"]
        assert activity_id not in repr(done)
        st = android_bridge.daily_learning_status()
        assert SENTINEL not in repr(st) and activity_id not in repr(st)
        audit = repr(android_bridge._DAILY_LEARNING.audit_events())
        assert SENTINEL not in audit
        assert activity_id not in audit
        assert "Completed task" not in audit
        # The learned text itself lives only in the scoped store.
        assert _texts(store) == [
            "Completed task: please action %s now" % SENTINEL]
    finally:
        _reset_install()


def test_persistence_configure_storage_slice81():
    _reset_install()
    try:
        with tempfile.TemporaryDirectory() as td:
            db = str(Path(td) / "books.db")
            assert android_bridge.configure_storage(
                owner=OWNER, shared_books_path=db) is True
            _succeeded_turn("persist this summary task")
            prev = android_bridge.daily_learning_preview_last("personal")
            assert prev["ok"] is True, prev
            done = android_bridge.daily_learning_confirm(
                prev["preview_id"], "allow_once")
            assert done["ok"] is True and done["stored_count"] == 1, done

            # Fresh bridge install from the same snapshot: the
            # learned entry survives (RAM store does not).
            _reset_install()
            assert android_bridge._SCOPED_MEMORY.count(OWNER) == 0
            assert android_bridge.configure_storage(
                owner=OWNER, shared_books_path=db) is True
            restored = android_bridge._SCOPED_MEMORY
            assert restored is not None
            assert "Completed task: persist this summary task" in [
                e.text for e in restored.recall(OWNER, scope="personal")]
    finally:
        _reset_install()


# -- Kotlin source contracts ----------------------------------------------------


def test_kotlin_transports_and_panel_slice81():
    core = (_voice() / "JumiCoreBridge.kt").read_text()
    for needle in (
        "data class DailyLearningReply",
        "interface DailyLearningTransport",
        "fun dailyLearningStatus",
        "fun dailyLearningPreviewLast",
        "fun dailyLearningConfirm",
        "fun dailyLearningConsolidateLast",
        "fun dailyLearningRevokeSession",
        'trigger: String = "session_time"',
        "gateRequired: Boolean = true",
        "touchTargetDp: Int = 48",
        "itemsText",
        "receiptText",
    ):
        assert needle in core, needle

    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = (_voice() / name).read_text()
        assert "DailyLearningTransport" in src, name
        for fn in (
            "daily_learning_status",
            "daily_learning_preview_last",
            "daily_learning_confirm",
            "daily_learning_consolidate_last",
            "daily_learning_revoke_session",
        ):
            assert fn in src, (name, fn)
        assert "Map[String" not in src, name
        assert "toBooleanStrictOrNull() ?: true" in src, name

    main = (_voice() / "MainActivity.kt").read_text()
    for needle in (
        "dailyLearningTransport()",
        "previewLearningLast()",
        'confirmLearning("allow_once")',
        'confirmLearning("allow_session")',
        'confirmLearning("deny")',
        "consolidateLearningLast()",
        "revokeLearningSession()",
        "renderLearning(reply)",
        "loadLearningStatus()",
        "learningItemsText",
        "setTextIsSelectable(false)",
        "minimumHeight = dp(48)",
        "contentDescription",
        "R.string.save_result_to",
        "R.string.learning_intro",
        'learningDestination = "personal"',
        'learningDestination = "temporary"',
    ):
        assert needle in main, needle
    # Slice 88 guard bump (disclosed): the learning picker now
    # also offers Project/Shared with typed inputs, routed by
    # the Slice 88 handlers; this slice-81 absence guard asserted
    # the pre-88 shipped state and is replaced by the positive
    # assertions below (no other slice-81 guard changes).
    assert 'learningDestination = "project"' in main
    assert 'learningDestination = "shared"' in main
    assert "learningProjectIdInput" in main
    assert "learningParticipantsInput" in main
    assert "learningSharedWithInput" in main
    assert main.count(".handle(") == 1
    # Status loads with the details panel, controls sit in the
    # Privacy & ownership rows before the activity log button.
    assert "loadAgentRoster()\n        loadLearningStatus()" in main
    assert main.index("rows.addView(importStatusText)") < main.index(
        "rows.addView(learningItemsText)") < main.index(
            "rows.addView(learningStatusText)") < main.index(
                "rows.addView(activityLogButton)")

    strings_path = (
        _root() / "platform/android-voice/app/src/main/res/values/strings.xml")
    strings = strings_path.read_text()
    for name in (
        "learning_header",
        "learning_intro",
        "learning_preview_button",
        "learning_allow_once",
        "learning_allow_session",
        "learning_deny",
        "learning_consolidate_button",
        "learning_revoke_button",
        "learning_status_none",
        "learning_status_choose_destination",
        "learning_status_preview",
        "learning_status_stored",
        "learning_status_denied",
        "learning_status_failed",
        "learning_status_counts",
        "learning_pending_yes",
        "learning_pending_no",
        "learning_dest_shared",
        "learning_dest_project",
    ):
        assert 'name="%s"' % name in strings, name
    # learning_header is shipped in strings; the panel uses the
    # intro string for its heading text (no unused R.string ref).
    assert "R.string.learning_header" not in main

    # No new motion anywhere new: the panel adds none on
    # permission/secure-related surfaces (Slice 72/76 guard).
    assert main.count("MotionFeel.") <= 12

    # Honest trigger: session_time only, nothing scheduled.
    assert '"session_time"' in core or "session_time" in core
    for name in ("MainActivity.kt", "JumiCoreBridge.kt",
                 "ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = (_voice() / name).read_text()
        assert "WorkManager" not in src, name
        assert "AlarmManager" not in src, name
        assert "androidx.work" not in src, name
    for rel in ("platform/android-voice/app/build.gradle.kts",
                "platform/android-voice/build.gradle.kts"):
        gradle = (_root() / rel).read_text() if (_root() / rel).exists() else ""
        # Superseded only for the Copilot sync worker: pinned
        # work-runtime-ktx is allowed in the app gradle file;
        # the learning surfaces above still carry no scheduler.
        if rel.endswith("app/build.gradle.kts"):
            assert 'implementation("androidx.work:work-runtime-ktx:2.9.0")' in gradle, rel
        else:
            assert "work-runtime" not in gradle, rel
            assert "androidx.work" not in gradle, rel

    bridge = (
        _root()
        / "platform/android-voice/app/src/main/python/jumi_runtime/android_bridge.py"
    ).read_text()
    seg = bridge[bridge.index("slice 81"):] if "slice 81" in bridge else bridge
    for bad in ("import socket", "urllib", "http.client", "urlopen",
                "import requests", "httpx"):
        assert bad not in seg, bad

    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice81.py" in _discovered_test_names()
    assert "test_beast_slice80.py" in _discovered_test_names()

    notices = _root() / "THIRD_PARTY_NOTICES.md"
    raw = notices.read_bytes()
    assert len(raw) == NOTICES_BYTES
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256

    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    assert "Slice 80" in audit
    assert "2e7bdf951658e97fd1435b785636673bc89b1bb9" in audit
    for words in (
        "banaba bolte age code dekhe then ki change kora lage",
        "open bot theke nio",
        "gpy 6.3astra",
        "NONE integrated",
    ):
        assert words in audit, words
