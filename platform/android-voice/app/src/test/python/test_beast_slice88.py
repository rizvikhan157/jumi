"""Slice 88 tests: learning Project/Shared picker (Branch A).

On top of slice 87 (02e89a9d6e4731e621e01bc737738b49a78d098b,
parent 00263b1 Slice 86), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 990 passed /
92 files baseline. Muted token stays #FF8D8D9A (no token change;
the slice 86/87 ref-inventory guards are bumped 32 -> 35 only
because the three new learning hint inputs reuse that token,
disclosed in those files and in the audit doc).

Audit verdict (Branch A, core backed): the Slice 74
DailyLearningService already validates all four destinations
(_valid_destination: project needs id + participants incl.
owner, shared needs explicit grantees, temporary needs a
positive TTL), executes only after owner confirmation
(allow_once / allow_session / deny, gateway-checked, atomic
rollback on store refusal), and both Kotlin transports plus
the bridge already carried destination/project/shared/
participants/ttl params. Only the shipped Kotlin learning
panel offered Personal/Temporary and sent empty params.
Slice 88 therefore ships the picker (separate from the
Slice 85 import picker/state), routing per destination:
Personal sends no project/shared params, Project sends
project params only, Shared shared params only, Temporary
TTL 86400. No core change was needed.

Proves, with no device claim:
  * Project/Shared/Temporary learning end to end through the
    bridge into isolated scopes only; preview stores nothing;
  * DENY and missing owner confirmation write nothing;
    Shared never consolidates silently; Personal session
    consent never widens to Project/Shared; allow_session
    covers the exact project destination only;
  * bad project/shared/temporary destinations refuse whole;
  * audit/status stay metadata-only (no text, no activity ids);
  * Kotlin: picker + typed inputs in the learning panel only,
    import panel counts unchanged, both transport signatures,
    handler routing, labels, clear-on-stored-success only,
    48dp + contentDescriptions, no new motion, one .handle(;
  * trigger honestly session_time: no background/daily claim,
    no WorkManager/AlarmManager;
  * muted token unchanged #FF8D8D9A; notices byte-identical;
    NONE upstream integrated.

No Pixel/device/background-learning claim is made or implied.
"""

import hashlib
import os
import re
import sys
import time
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
PROJECT = "proj-88"
SENTINEL = "slice88sentinelword"
NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
NOTICES_BYTES = 347634


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _voice():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


def _reset_install():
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


def _texts(store, requester, scope=None, project_id=""):
    return [e.text for e in store.recall(
        requester, scope=scope, project_id=project_id)]


# -- Project destination -------------------------------------------------------


def test_project_learning_via_bridge_stores_project_only_slice88():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("plan the sprint board task")
        prev = android_bridge.daily_learning_preview_last(
            "project", PROJECT, "", "%s, %s" % (OWNER, PEER), "")
        assert prev["ok"] is True and prev["reason"] == "preview_ready", prev
        assert prev["destination"] == "project"
        assert prev["trigger"] == "session_time"
        assert store.count(OWNER) == 0  # preview stores nothing

        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_once")
        assert done["ok"] is True and done["stored_count"] == 1, done
        assert done["destination"] == "project"
        assert done["receipt_text"] == (
            "Completed locally. Shared externally: 2 people.")
        assert done["items_text"] == ""
        entry = store.recall(OWNER, scope="project", project_id=PROJECT)[0]
        assert entry.scope.value == "project"
        assert entry.project_id == PROJECT
        assert set(entry.participants) == {OWNER, PEER}
        assert store.count(OWNER, scope="personal") == 0
        assert store.count(OWNER, scope="shared") == 0
        assert store.count(OWNER, scope="temporary") == 0
    finally:
        _reset_install()


def test_bad_project_destination_refuses_whole_slice88():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("plan the sprint board task")
        # Participants must include the owner.
        bad_people = android_bridge.daily_learning_preview_last(
            "project", PROJECT, "", PEER, "")
        assert bad_people["ok"] is False, bad_people
        assert bad_people["reason"] == "bad_project_destination"
        assert bad_people["stored_count"] == 0
        assert bad_people["has_pending"] is False
        # Project id is required.
        bad_id = android_bridge.daily_learning_preview_last(
            "project", "", "", OWNER, "")
        assert bad_id["ok"] is False
        assert bad_id["reason"] == "bad_project_destination"
        assert store.count(OWNER) == 0
        assert store.count(OWNER, scope="project", project_id=PROJECT) == 0
    finally:
        _reset_install()


def test_allow_session_exact_project_only_slice88():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("first project lesson task")
        prev = android_bridge.daily_learning_preview_last(
            "project", PROJECT, "", "%s, %s" % (OWNER, PEER), "")
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_session")
        assert done["ok"] is True and done["stored_count"] == 1, done

        # Exact same destination consolidates without re-prompt.
        _succeeded_turn("second project lesson task")
        cons = android_bridge.daily_learning_consolidate_last(
            "project", PROJECT, "", "%s, %s" % (OWNER, PEER), "")
        assert cons["ok"] is True and cons["stored_count"] == 1, cons
        assert store.count(OWNER, scope="project", project_id=PROJECT) == 2

        # A different project id never inherits the consent.
        _succeeded_turn("third project lesson task")
        other = android_bridge.daily_learning_consolidate_last(
            "project", "proj-other", "", "%s, %s" % (OWNER, PEER), "")
        assert other["ok"] is False, other
        assert other["reason"] == "approval_required"
        assert other["stored_count"] == 0
        assert store.count(OWNER, scope="project", project_id="proj-other") == 0
    finally:
        _reset_install()


# -- Shared destination --------------------------------------------------------


def test_shared_learning_never_silent_slice88():
    store, gw = _reset_install()
    try:
        _succeeded_turn("shared sprint note task")
        silent = android_bridge.daily_learning_consolidate_last(
            "shared", "", PEER, "", "")
        assert silent["ok"] is False, silent
        assert silent["reason"] == "approval_required"
        assert silent["destination"] == "shared"
        assert silent["stored_count"] == 0
        assert store.count(OWNER) == 0

        denied = android_bridge.daily_learning_confirm(
            silent["preview_id"], "deny")
        assert denied["ok"] is True and denied["reason"] == "denied"
        assert store.count(OWNER) == 0

        # Grouped exact approval for this shared destination works.
        prev = android_bridge.daily_learning_preview_last(
            "shared", "", PEER, "", "")
        assert prev["ok"] is True and prev["has_pending"] is True, prev
        assert store.count(OWNER) == 0  # preview stores nothing
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_once")
        assert done["ok"] is True and done["stored_count"] == 1, done
        assert done["receipt_text"] == (
            "Completed locally. Shared externally: 1 people.")
        rows = store.recall(OWNER, scope="shared")
        assert [e.scope.value for e in rows] == ["shared"]
        assert rows[0].shared_with == (PEER,)
        assert store.count(OWNER, scope="personal") == 0
        # Grantee sees it only with a real read grant.
        assert _texts(store, PEER) == []
        grant_id = gw.grant(OWNER, PEER, "peer", resource="memory",
                            capabilities=("read",), memory_scope="shared")
        assert grant_id
        assert _texts(store, PEER) == ["Completed task: shared sprint note task"]
    finally:
        _reset_install()


def test_bad_shared_destination_refuses_whole_slice88():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("shared sprint note task")
        bad = android_bridge.daily_learning_preview_last(
            "shared", "", "", "", "")
        assert bad["ok"] is False, bad
        assert bad["reason"] == "bad_shared_destination"
        assert bad["stored_count"] == 0 and bad["has_pending"] is False
        # Owner-only grantees do not count as shared.
        own = android_bridge.daily_learning_preview_last(
            "shared", "", OWNER, "", "")
        assert own["ok"] is False
        assert own["reason"] == "bad_shared_destination"
        assert store.count(OWNER) == 0
    finally:
        _reset_install()


# -- Temporary destination -----------------------------------------------------


def test_temporary_learning_ttl_slice88():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("temporary reminder lesson task")
        # Core requires a positive TTL for Temporary (no silent default
        # at the service layer; the bridge/Kotlin send 86400).
        recs = list(android_bridge._LEARNING_LAST_RECORDS)
        direct = android_bridge._DAILY_LEARNING.preview(recs, "temporary")
        assert direct["ok"] is False, direct
        assert direct["reason"] == "bad_temporary_destination"
        assert store.count(OWNER) == 0

        prev = android_bridge.daily_learning_preview_last(
            "temporary", "", "", "", "86400")
        assert prev["ok"] is True and prev["destination"] == "temporary", prev
        before = time.time()
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_once")
        assert done["ok"] is True and done["stored_count"] == 1, done
        rows = store.recall(OWNER, scope="temporary")
        assert len(rows) == 1
        assert rows[0].expires_at is not None
        assert before + 86400 - 5 <= rows[0].expires_at <= before + 86400 + 600
        assert store.count(OWNER, scope="personal") == 0
    finally:
        _reset_install()


# -- Confirmation discipline ---------------------------------------------------


def test_no_confirmation_and_deny_write_nothing_slice88():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("project lesson needs approval")
        prev = android_bridge.daily_learning_preview_last(
            "project", PROJECT, "", "%s, %s" % (OWNER, PEER), "")
        assert prev["ok"] is True, prev
        # Service-level confirm without owner confirmation: fail closed.
        refused = android_bridge._DAILY_LEARNING.confirm(
            prev["preview_id"], "allow_once")
        assert refused["ok"] is False, refused
        assert refused["reason"] == "owner_confirmation_required"
        assert store.count(OWNER) == 0
        # The pending preview survives, and Deny still learns nothing.
        denied = android_bridge.daily_learning_confirm(
            prev["preview_id"], "deny")
        assert denied["ok"] is True and denied["reason"] == "denied"
        assert denied["stored_count"] == 0
        assert store.count(OWNER) == 0
        assert store.count(OWNER, scope="project", project_id=PROJECT) == 0
        st = android_bridge.daily_learning_status()
        assert st["learned_count"] == 0 and st["has_session_consent"] is False
    finally:
        _reset_install()


def test_personal_consent_never_widens_slice88():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("first personal lesson task")
        prev = android_bridge.daily_learning_preview_last("personal")
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_session")
        assert done["ok"] is True and done["stored_count"] == 1, done

        _succeeded_turn("second personal lesson task")
        widened_project = android_bridge.daily_learning_consolidate_last(
            "project", PROJECT, "", "%s, %s" % (OWNER, PEER), "")
        assert widened_project["ok"] is False, widened_project
        assert widened_project["reason"] == "approval_required"
        assert widened_project["stored_count"] == 0
        assert store.count(OWNER, scope="project", project_id=PROJECT) == 0

        widened_shared = android_bridge.daily_learning_consolidate_last(
            "shared", "", PEER, "", "")
        assert widened_shared["ok"] is False
        assert widened_shared["reason"] == "approval_required"
        assert store.count(OWNER, scope="shared") == 0
        assert store.count(OWNER, scope="personal") == 1
    finally:
        _reset_install()


def test_audit_metadata_only_slice88():
    store, _gw = _reset_install()
    try:
        _succeeded_turn("please action %s now" % SENTINEL)
        activity_id = android_bridge._LEARNING_LAST_RECORDS[-1]["activity_id"]
        prev = android_bridge.daily_learning_preview_last(
            "project", PROJECT, "", "%s, %s" % (OWNER, PEER), "")
        assert SENTINEL in prev["items_text"]  # owner's own preview only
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
        assert "project" in audit and "session_time" in audit
    finally:
        _reset_install()


# -- Kotlin surface --------------------------------------------------------------


def test_kotlin_learning_picker_surface_slice88():
    main = (_voice() / "MainActivity.kt").read_text()

    # Learning panel segment: picker + inputs under learning's own label.
    seg_start = main.index("val learningIntroText")
    seg = main[seg_start:main.index("val activityLogButton", seg_start)]
    for needle in (
        "R.string.learning_dest_project",
        "R.string.learning_dest_shared",
        "R.string.import_project_hint",
        "R.string.import_participants_hint",
        "R.string.import_shared_with_hint",
        'learningDestination = "personal"',
        'learningDestination = "temporary"',
        'learningDestination = "project"',
        'learningDestination = "shared"',
        "learningProjectIdInput",
        "learningParticipantsInput",
        "learningSharedWithInput",
        "val learningProjectButton",
        "val learningSharedButton",
        "val learningSaveLabel",
    ):
        assert needle in seg, needle
    assert seg.count('learningDestination = "project"') == 1
    assert seg.count('learningDestination = "shared"') == 1
    assert seg.count("dp(48)") >= 12
    assert seg.count("contentDescription") >= 10
    save_at = seg.index("val learningSaveLabel")
    assert seg.index("val learningProjectButton") > save_at
    assert seg.index("val learningSharedButton") > save_at
    # Slice 105 supersede: the panel now carries the owner-tap daily
    # approval (background_daily mode + turnDailyLearningOn) - a
    # daily run happens only after that tap and nothing saves
    # automatically. No WorkManager/AlarmManager surface in this
    # segment; the alarm lives in DailyLearningScheduler.kt.
    assert "background_daily" in seg
    assert "turnDailyLearningOn" in seg
    assert "R.string.learning_daily_on_button" in seg
    assert seg.lower().count("background") == seg.count("background_daily")
    assert "workmanager" not in seg.lower()
    assert "alarmmanager" not in seg.lower()

    # Import panel unchanged: exactly its Slice 85 buttons/inputs.
    imp_start = main.index("val importMemoryButton")
    imp = main[imp_start:main.index("val learningIntroText", imp_start)]
    for needle in ('importDestination = "personal"',
                   'importDestination = "temporary"',
                   'importDestination = "project"',
                   'importDestination = "shared"'):
        assert imp.count(needle) == 1, needle
    assert imp.count("val importProjectButton") == 1
    assert imp.count("val importSharedButton") == 1
    assert "learningProjectButton" not in imp
    assert "learningSharedButton" not in imp

    # Handler routing: helpers + preview + consolidate send only the
    # chosen destination's params; Temporary sends TTL 86400.
    h_start = main.index("private fun learningTtlText")
    handler = main[h_start:main.index("private fun revokeLearningSession",
                                      h_start)]
    assert handler.count('destination == "project"') >= 2
    assert handler.count('destination == "shared"') >= 1
    assert 'destination == "temporary"' in handler
    assert '"86400"' in handler
    assert "learningProjectIdText(destination)" in handler
    assert "learningParticipantsText(destination)" in handler
    assert "learningSharedWithText(destination)" in handler
    assert "learningTtlText(destination)" in handler
    assert 'destination, "", "", "",' not in handler
    assert "projectId, sharedWithText" in handler
    assert "participantsText, ttlText" in handler
    assert "addChatBubble" not in handler
    # Preview handler still gates on a chosen destination first.
    assert "learning_status_choose_destination" in handler

    # Destination labels: explicit project/shared branches.
    label_start = main.index("private fun learningDestinationLabel")
    label = main[label_start:main.index("private fun learningTtlText",
                                        label_start)]
    assert '"project" ->' in label and '"shared" ->' in label
    assert '"temporary" ->' in label
    assert "learning_dest_project" in label
    assert "learning_dest_shared" in label

    # Inputs clear only on stored success (renderLearning).
    r_start = main.index("private fun renderLearning")
    r_seg = main[r_start:main.index("R.string.learning_status_stored",
                                    r_start)]
    assert r_seg.count(".text.clear()") == 3
    assert r_seg.index("if (stored)") < r_seg.index(
        "learningProjectIdInput.text.clear()")
    for field in ("learningParticipantsInput", "learningSharedWithInput"):
        assert "%s.text.clear()" % field in r_seg

    # Rows order: the four destinations + inputs stack before Allow.
    asm = main.index("rows.addView(learningPersonalButton)")
    order = [main.index(name, asm) for name in (
        "rows.addView(learningTemporaryButton)",
        "rows.addView(learningProjectButton)",
        "rows.addView(learningSharedButton)",
        "rows.addView(learningProjectIdInput)",
        "rows.addView(learningParticipantsInput)",
        "rows.addView(learningSharedWithInput)",
        "rows.addView(learningAllowOnceButton)",
        "rows.addView(learningAllowSessionButton)",
        "rows.addView(learningDenyButton)",
        "rows.addView(learningConsolidateButton)",
        "rows.addView(learningRevokeButton)",
        "rows.addView(learningStatusText)",
    )]
    assert order == sorted(order)

    # No new motion; exactly one .handle(.
    assert main.count("MotionFeel.") == 7
    assert main.count(".handle(") == 1


def test_both_transports_carry_destination_params_slice88():
    core = (_voice() / "JumiCoreBridge.kt").read_text()
    iface = core[core.index("interface DailyLearningTransport"):]
    for needle in ("projectId: String", "sharedWithText: String",
                   "participantsText: String", "ttlText: String",
                   "fun dailyLearningPreviewLast",
                   "fun dailyLearningConsolidateLast"):
        assert needle in iface.split("Slice 84")[0], needle

    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        text = (_voice() / host).read_text()
        seg = text[text.index("fun dailyLearningPreviewLast"):]
        seg = seg[:seg.index("dailyLearningStatus") + 200] \
            if "dailyLearningStatus" in seg[200:] else seg[:4000]
        for fn in ("daily_learning_preview_last",
                   "daily_learning_consolidate_last"):
            assert fn in seg, (host, fn)
        assert '"daily_learning_preview_last", destination, projectId,' in text, host
        assert '"daily_learning_consolidate_last", destination, projectId,' in text, host
        assert "sharedWithText, participantsText, ttlText" in text, host


# -- Wording / token / guards -----------------------------------------------------


def test_session_time_wording_slice88():
    strings = (
        _root() / "platform/android-voice/app/src/main/res/values/strings.xml"
    ).read_text()
    named = re.findall(r'name="(learning_[^"]*)">([^<]*)</string>', strings)
    assert named, "learning strings present"
    # Slice 105 supersede: the approved daily-learning strings may
    # say "daily" (exactly the on-button and the due line, which
    # states nothing is saved automatically). Every other learning
    # string stays session-time wording: no background, end-of-day
    # or while-charging claim anywhere.
    daily_allowed = {"learning_daily_on_button", "learning_daily_due_line"}
    for name, value in named:
        low = value.lower()
        assert "background" not in low, value
        assert "end of day" not in low, value
        assert "while charging" not in low, value
        if name in daily_allowed:
            assert "daily" in low, value
        else:
            assert "daily" not in low, value
    due_value = re.search(
        r'name="learning_daily_due_line">([^<]*)</string>', strings)
    assert due_value and "nothing is saved automatically" in due_value.group(1)
    preview_value = re.search(
        r'name="learning_status_preview">([^<]*)</string>', strings)
    assert preview_value and "(session time)" in preview_value.group(1)
    for name in ("MainActivity.kt", "JumiCoreBridge.kt",
                 "ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = (_voice() / name).read_text()
        assert "WorkManager" not in src, name
        assert "AlarmManager" not in src, name
        assert "androidx.work" not in src, name


def test_muted_token_unchanged_inventory_slice88():
    colors = (
        _root() / "platform/android-voice/app/src/main/res/values/colors.xml"
    ).read_text()
    parsed = dict(re.findall(
        r'<color name="([^"]+)">#FF([0-9A-Fa-f]{6})</color>', colors))
    assert parsed["jumi_text_muted"] == "8D8D9A"
    assert parsed["jumi_text_secondary"] == "A1A1AA"
    assert parsed["jumi_text"] == "FFFFFF"
    assert parsed["jumi_muted"] == "A1A1AA"
    # Slice 88 disclosed bump: 32 (Slice 87) + 3 new learning hint
    # inputs reusing jumi_text_muted = 35; MainActivity 29 -> 32.
    # Slice 93 disclosed bump: 35 + 3 new learned-manage panel
    # text colours reusing jumi_text_muted = 38; MainActivity
    # 32 -> 35.
    # Slice 105 disclosed bump: 38 + 4 new custody/relay panel
    # muted usages in MainActivity = 42; MainActivity 35 -> 39.
    # Slice 109 disclosed bump: 42 + 3 new search/photo panel
    # muted usages in MainActivity = 45; MainActivity 39 -> 42.
    # Slice 137 disclosed bump: 45 + 1 new relay sync text
    # muted usage in MainActivity = 46; MainActivity 42 -> 43.
    # Slice 139 disclosed bump: 50 + 3 new group panel muted
        # usages in MainActivity (intro, members, status) = 53;
        # MainActivity 47 -> 50.
        # Slice 138 disclosed bump: 46 + 4 new invite panel muted
        # usages in MainActivity (intro, status, row number, avatar
        # fill) = 50; MainActivity 43 -> 47.
        # Slice 140 disclosed bump: 53 + 5 new picker/member muted
        # usages in MainActivity = 58; MainActivity 50 -> 55.
        # Token value unchanged (#FF8D8D9A).
    per_file = {}
    total = 0
    for path in sorted(_voice().glob("*.kt")):
        text = path.read_text(errors="ignore")
        assert "R.color.jumi_muted" not in text, path
        n = text.count("R.color.jumi_text_muted")
        if n:
            per_file[path.name] = n
            total += n
    assert total == 59  # Slice 140 bump -> 58; relay-token episode: +1 token field muted hint -> 59
    assert per_file == {"MainActivity.kt": 56,  # Slice 140: 55; relay-token episode: +1 token field = 56
                        "SharedProjectsActivity.kt": 2,
                        "QrScanActivity.kt": 1}


def test_guards_notices_workflow_slice88():
    notices = _root() / "THIRD_PARTY_NOTICES.md"
    raw = notices.read_bytes()
    assert len(raw) == NOTICES_BYTES
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256

    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice88.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice87.py") < _discovered_test_names().index(
        "test_beast_slice88.py")

    main = (_voice() / "MainActivity.kt").read_text()
    assert main.count(".handle(") == 1
    assert main.count("MotionFeel.") == 7

    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    assert "Slice 88" in audit
    for words in (
        "A: #8D8D9A recommended bosao",
        "banaba bolte age code dekhe then ki change kora lage",
        "gpy 6.3astra",
        "NONE integrated",
    ):
        assert words in audit, words
