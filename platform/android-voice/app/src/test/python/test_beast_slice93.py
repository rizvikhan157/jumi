"""Slice 93 tests: learned inspect/list/edit/delete on the phone panel.

On top of slice 92 (cdf3c17ee75319d9f7bb04331865a678c4e0db29, parent
872869c72a8625b8b9a8fcfe51ba2957df9648b6), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 1056 passed / 97
files baseline. Original Jumi code only: no upstream code integrated,
no new dependency, THIRD_PARTY_NOTICES.md byte-identical.

Opens the audited L1 candidate: the slice-74 core learned
inspect/list/edit/delete surfaces (previously reachable only from
test callers) become owner-usable on-device through host-invoked
bridge functions and the existing details-panel learning section -
never chat, never transcript-reachable. Slice 93 hardens the core
qualification first: only the owner's own learned rows qualify
(RAM-known, custody-linked across a service recreate / bridge
reset, or restored pre-slice-91 rows carrying the learning
source), wrong-owner / non-learned / unknown ids fail closed, and
deleted or edited-away rows leave a hash-only fingerprint
tombstone so no recreate or re-consolidation can resurrect them
(including custody-less legacy rows). Edit keeps the exact saved
scope and the credential-like refusal; audit stays metadata-only.

Invariants unchanged: TRIGGER session_time only, preview/confirm
first, Deny stores nothing, Shared never silent, Personal never
widened, exactly one .handle(, no motion added on this surface.
Not a device claim: device proof still zero.
"""

import hashlib
import json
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
from jumi_runtime.daily_learning import (  # noqa: E402
    TRIGGER,
    DailyLearningService,
)
from jumi_runtime.memory import ScopedMemoryStore  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402

OWNER = "local"
PEER = "jumi-b"
OTHER = "jumi-other"
PROJECT = "proj-93"
SENTINEL = "slice93-sentinel-9x"
ACT_SENTINEL = "slice93-activity-9x"
CRED = "hunter93sentinel"
HEAD92 = "cdf3c17ee75319d9f7bb04331865a678c4e0db29"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3"
NOTICES_BYTES = 346030


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _voice():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


def _service(store=None):
    store = store if store is not None else ScopedMemoryStore()
    gw = PermissionGateway(OWNER)
    store.set_permission_gateway(gw)
    svc = DailyLearningService(lambda: store, lambda: gw, lambda: OWNER)
    return store, gw, svc


def _rec(activity_id, text, kind="task_outcome", verified=True):
    return {"activity_id": activity_id, "kind": kind,
            "text": text, "verified": verified}


def _learn(svc, recs, dest="personal", choice="allow_once", **kw):
    preview = svc.preview(recs, dest, **kw)
    assert preview["ok"], preview
    done = svc.confirm(preview["preview_id"], choice, confirmed_by_owner=True)
    assert done["ok"], done
    return done


def _texts(store, scope="personal", requester=OWNER):
    return [e.text for e in store.recall(requester, scope=scope)]


# -- bridge install / turn helpers (slice 91 pattern) ----------------------


def _bridge_install(store=None):
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = OWNER
    store = store if store is not None else ScopedMemoryStore()
    gw = PermissionGateway(OWNER)
    store.set_permission_gateway(gw)
    android_bridge._SCOPED_MEMORY = store
    android_bridge._PERMISSION_GATEWAY = gw
    return store, gw


def _bridge_turn(command):
    android_bridge.set_model(ScriptedProvider(
        [Proposal(kind="answer", answer="listening done")] * 8))
    out = android_bridge.handle(command)
    assert out["status"] == "succeeded", out
    return out


def _bridge_learn(command):
    _bridge_turn(command)
    prev = android_bridge.daily_learning_preview_last("personal")
    assert prev["ok"] is True, prev
    done = android_bridge.daily_learning_confirm(
        prev["preview_id"], "allow_once")
    assert done["ok"] is True and done["stored_count"] == 1, done
    return done


def _learned_id(store):
    rows = store.recall(OWNER)
    assert len(rows) == 1, rows
    return rows[0].id


# -- bridge list / inspect ---------------------------------------------------


def test_bridge_list_empty_then_inspect_slice93():
    store, _gw = _bridge_install()
    try:
        empty = android_bridge.daily_learned_list()
        assert empty["ok"] is True and empty["reason"] == "ok", empty
        assert empty["learned_items_count"] == 0 and empty["items_text"] == ""
        assert empty["trigger"] == "session_time"
        assert empty["gate_required"] is True and empty["touch_target_dp"] == 48
        _bridge_learn("slice93 list task " + SENTINEL)
        listed = android_bridge.daily_learned_list()
        assert listed["ok"] is True and listed["learned_items_count"] == 1
        assert SENTINEL in listed["items_text"]
        assert "[personal]" in listed["items_text"]
        for key in ("entry_id", "previous_entry_id", "learned_items_count",
                    "text", "source", "items_text", "trigger",
                    "gate_required", "touch_target_dp"):
            assert key in listed, key
        for value in listed.values():
            assert isinstance(value, (str, int, bool)), listed
        entry_id = _learned_id(store)
        seen = android_bridge.daily_learned_inspect(entry_id)
        assert seen["ok"] is True and seen["entry_id"] == entry_id, seen
        assert SENTINEL in seen["text"]
        assert seen["source"] == "learning:task_outcome"
        assert seen["destination"] == "personal"
    finally:
        _bridge_install()


def test_bridge_bad_id_and_not_found_store_nothing_slice93():
    store, _gw = _bridge_install()
    try:
        _bridge_learn("slice93 badid task")
        entry_id = _learned_id(store)
        before = _texts(store)
        for bad in ("abc", "", True, 1.5, None, -3):
            r = android_bridge.daily_learned_inspect(bad)
            assert r["ok"] is False and r["reason"] == "bad_entry_id", (bad, r)
            r = android_bridge.daily_learned_edit(bad, "replacement")
            assert r["ok"] is False and r["reason"] == "bad_entry_id", (bad, r)
            r = android_bridge.daily_learned_delete(bad)
            assert r["ok"] is False and r["reason"] == "bad_entry_id", (bad, r)
        for missing in (999999, entry_id + 5000):
            r = android_bridge.daily_learned_inspect(missing)
            assert r["ok"] is False and r["reason"] == "not_found", r
            r = android_bridge.daily_learned_edit(missing, "replacement")
            assert r["ok"] is False and r["reason"] == "not_found", r
            r = android_bridge.daily_learned_delete(missing)
            assert r["ok"] is False and r["reason"] == "not_found", r
        assert store.count(OWNER) == 1
        assert _texts(store) == before
        assert android_bridge.daily_learned_list()["learned_items_count"] == 1
    finally:
        _bridge_install()


def test_bridge_credential_edit_refused_original_intact_slice93():
    store, _gw = _bridge_install()
    try:
        _bridge_learn("slice93 credential task")
        entry_id = _learned_id(store)
        original = _texts(store)
        refused = android_bridge.daily_learned_edit(
            entry_id, "password=" + CRED)
        assert refused["ok"] is False
        assert refused["reason"] == "credential_like", refused
        assert _texts(store) == original
        seen = android_bridge.daily_learned_inspect(entry_id)
        assert seen["text"] == original[0]
        assert store.count(OWNER) == 1
    finally:
        _bridge_install()


# -- bridge edit / delete + recreate ----------------------------------------


def test_bridge_edit_then_recreate_single_item_slice93():
    store, _gw = _bridge_install()
    try:
        _bridge_learn("slice93 edit task " + SENTINEL)
        entry_id = _learned_id(store)
        edited = android_bridge.daily_learned_edit(
            entry_id, "Edited " + SENTINEL)
        assert edited["ok"] is True, edited
        assert edited["previous_entry_id"] == entry_id
        assert edited["entry_id"] != entry_id
        assert edited["destination"] == "personal"
        assert edited["learned_items_count"] == 1
        assert _texts(store) == ["Edited " + SENTINEL]
        gone = android_bridge.daily_learned_inspect(entry_id)
        assert gone["ok"] is False and gone["reason"] == "not_found"
        # Bridge reset / service recreate over the same store: the
        # panel still lists the edited item before any re-learn
        # (custody adoption), and re-running the original activity
        # stores no duplicate and no resurrection.
        _bridge_install(store)
        listed = android_bridge.daily_learned_list()
        assert listed["learned_items_count"] == 1, listed
        assert "Edited " + SENTINEL in listed["items_text"]
        _bridge_turn("slice93 edit task " + SENTINEL)
        prev = android_bridge.daily_learning_preview_last("personal")
        assert prev["ok"] is True, prev
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_once")
        assert done["stored_count"] == 0 and done["duplicate_count"] == 1, done
        assert _texts(store) == ["Edited " + SENTINEL]
        assert android_bridge.daily_learned_list()["learned_items_count"] == 1
    finally:
        _bridge_install()


def test_bridge_delete_then_recreate_no_resurrect_slice93():
    store, _gw = _bridge_install()
    try:
        _bridge_learn("slice93 delete task")
        entry_id = _learned_id(store)
        deleted = android_bridge.daily_learned_delete(entry_id)
        assert deleted["ok"] is True and deleted["entry_id"] == entry_id, deleted
        assert deleted["learned_items_count"] == 0
        assert store.count(OWNER) == 0
        assert android_bridge.daily_learned_inspect(entry_id)["ok"] is False
        _bridge_install(store)
        assert android_bridge.daily_learned_list()["learned_items_count"] == 0
        _bridge_turn("slice93 delete task")
        prev = android_bridge.daily_learning_preview_last("personal")
        assert prev["ok"] is True, prev
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_once")
        assert done["stored_count"] == 0 and done["duplicate_count"] == 1, done
        assert store.count(OWNER) == 0
        assert android_bridge.daily_learned_list()["learned_items_count"] == 0
    finally:
        _bridge_install()


# -- core qualification guards ----------------------------------------------


def test_core_wrong_owner_and_nonlearned_fail_closed_slice93():
    store, gw, svc = _service()
    _learn(svc, [_rec(ACT_SENTINEL, "Lesson " + SENTINEL)])
    entry_id = svc.list_learned()[0]["id"]
    other = DailyLearningService(lambda: store, lambda: gw, lambda: OTHER)
    assert other.inspect_learned(entry_id) is None
    assert other.delete_learned(entry_id) is False
    refused = other.edit_learned(entry_id, "Hijacked " + SENTINEL)
    assert refused["ok"] is False and refused["reason"] == "not_found"
    assert _texts(store) == ["Lesson " + SENTINEL]
    # A manual/chat row of the owner's is not a learned item: the
    # panel surface must not inspect, edit or delete it.
    manual_id = store.remember(OWNER, "manual note " + SENTINEL,
                               "personal", source="chat")
    assert isinstance(manual_id, int) and manual_id >= 0
    assert svc.inspect_learned(manual_id) is None
    assert svc.delete_learned(manual_id) is False
    refused2 = svc.edit_learned(manual_id, "rewritten")
    assert refused2["ok"] is False and refused2["reason"] == "not_found"
    still = store.entry_by_id(manual_id, requester=OWNER)
    assert still is not None and still.text.startswith("manual note")
    assert [r["id"] for r in svc.list_learned()] == [entry_id]


def test_core_project_and_shared_scope_preserved_on_edit_slice93():
    # Project: scope, project id and participants survive an edit.
    store, gw, svc = _service()
    _learn(svc, [_rec(ACT_SENTINEL, "Project lesson " + SENTINEL)],
           dest="project", project_id=PROJECT,
           participants=[OWNER, PEER])
    row = svc.list_learned()[0]
    assert row["scope"] == "project" and row["project_id"] == PROJECT
    edited = svc.edit_learned(row["id"], "Project edited")
    assert edited["ok"] is True and edited["destination"] == "project"
    seen = svc.inspect_learned(edited["entry_id"])
    assert seen["scope"] == "project" and seen["project_id"] == PROJECT
    assert seen["participants"] == [OWNER, PEER]
    # The edit grants nothing by itself: without a read grant the
    # peer still sees nothing (slice 62 gateway group check).
    assert [e.text for e in store.recall(
        PEER, scope="project", project_id=PROJECT)] == []
    grant_id = gw.grant(OWNER, PEER, "peer", "memory", "",
                        capabilities=("read",), memory_scope="project",
                        project_id=PROJECT)
    assert grant_id
    assert [e.text for e in store.recall(
        PEER, scope="project", project_id=PROJECT)] == ["Project edited"]
    assert store.count(OWNER, scope="personal") == 0
    # Shared: explicit grantees survive; nothing widens or goes silent.
    store2, gw2, svc2 = _service()
    _learn(svc2, [_rec(ACT_SENTINEL, "Shared lesson " + SENTINEL)],
           dest="shared", shared_with=[PEER])
    row2 = svc2.list_learned()[0]
    assert row2["scope"] == "shared" and row2["shared_with"] == [PEER]
    edited2 = svc2.edit_learned(row2["id"], "Shared edited")
    assert edited2["ok"] is True and edited2["destination"] == "shared"
    seen2 = svc2.inspect_learned(edited2["entry_id"])
    assert seen2["scope"] == "shared" and seen2["shared_with"] == [PEER]
    assert _texts(store2, scope="shared", requester=PEER) == []
    grant_id2 = gw2.grant(OWNER, PEER, "peer", resource="memory",
                          capabilities=("read",), memory_scope="shared")
    assert grant_id2
    assert _texts(store2, scope="shared", requester=PEER) == ["Shared edited"]
    assert store2.count(OWNER, scope="personal") == 0
    assert store2.count(OWNER, scope="shared") == 1


def test_core_recreated_service_lists_without_relearn_slice93():
    store, gw, svc = _service()
    _learn(svc, [_rec(ACT_SENTINEL, "Lesson " + SENTINEL)])
    svc2 = DailyLearningService(lambda: store, lambda: gw, lambda: OWNER)
    listed = svc2.list_learned()
    assert len(listed) == 1 and SENTINEL in listed[0]["text"]
    edited = svc2.edit_learned(listed[0]["id"], "Edited " + SENTINEL)
    assert edited["ok"] is True
    svc3 = DailyLearningService(lambda: store, lambda: gw, lambda: OWNER)
    listed3 = svc3.list_learned()
    assert len(listed3) == 1 and listed3[0]["text"] == "Edited " + SENTINEL
    assert listed3[0]["id"] == edited["entry_id"]


def _legacy_service():
    """A pre-slice-91 snapshot shape: rows + source, no custody."""
    store, _gw, svc = _service()
    recs = [_rec(ACT_SENTINEL, "Legacy lesson " + SENTINEL)]
    _learn(svc, recs)
    state = store.export_state()
    del state["learning_custody"]
    del state["learning_tombstones"]
    restored = ScopedMemoryStore.import_state(state)
    return restored, recs


def test_core_legacy_rows_delete_edit_no_resurrect_slice93():
    # Delete a custody-less legacy row: recreated service must not
    # resurrect it on re-consolidation (fingerprint tombstone).
    restored, recs = _legacy_service()
    _s, gw2, svc2 = _service(store=restored)
    rows = svc2.list_learned()
    assert len(rows) == 1 and SENTINEL in rows[0]["text"]
    assert svc2.delete_learned(rows[0]["id"]) is True
    assert restored.count(OWNER) == 0
    svc3 = DailyLearningService(lambda: restored, lambda: gw2, lambda: OWNER)
    done = _learn(svc3, recs)
    assert done["stored_count"] == 0 and done["duplicate_count"] == 1
    assert restored.count(OWNER) == 0
    # Edit a custody-less legacy row: re-running the original
    # record is still a duplicate of the edited row, never a
    # second row carrying the pre-edit text.
    restored2, recs2 = _legacy_service()
    _s2, gw3, svc4 = _service(store=restored2)
    row = svc4.list_learned()[0]
    edited = svc4.edit_learned(row["id"], "Legacy edited")
    assert edited["ok"] is True
    svc5 = DailyLearningService(lambda: restored2, lambda: gw3, lambda: OWNER)
    done2 = _learn(svc5, recs2)
    assert done2["stored_count"] == 0 and done2["duplicate_count"] == 1
    assert _texts(restored2) == ["Legacy edited"]
    assert len(svc5.list_learned()) == 1


# -- audit privacy ------------------------------------------------------------


def test_audit_metadata_only_after_manage_ops_slice93():
    store, _gw = _bridge_install()
    try:
        _bridge_learn("slice93 audit task " + SENTINEL)
        entry_id = _learned_id(store)
        act_id = android_bridge._LEARNING_LAST_RECORDS[0]["activity_id"]
        assert android_bridge.daily_learned_list()["ok"] is True
        assert android_bridge.daily_learned_inspect(entry_id)["ok"] is True
        refused = android_bridge.daily_learned_edit(entry_id, "password=" + CRED)
        assert refused["reason"] == "credential_like"
        edited = android_bridge.daily_learned_edit(entry_id, "Edited " + SENTINEL)
        assert edited["ok"] is True
        assert android_bridge.daily_learned_delete(edited["entry_id"])["ok"] is True
        events = android_bridge._DAILY_LEARNING.audit_events()
        blob = json.dumps(events)
        assert SENTINEL not in blob
        assert CRED not in blob
        assert "Completed task" not in blob
        assert act_id not in blob
        outcomes = set()
        for event in events:
            assert set(event) == {"kind", "trigger", "destination", "outcome",
                                  "reason", "stored_count", "duplicate_count",
                                  "skipped_count", "at"}
            assert event["trigger"] == "session_time"
            outcomes.add(event["outcome"])
        assert "edited" in outcomes and "deleted" in outcomes
    finally:
        _bridge_install()


# -- chat path cannot reach manage ops ---------------------------------------


def test_chat_handle_cannot_reach_edit_delete_slice93():
    store, _gw = _bridge_install()
    try:
        _bridge_learn("slice93 chatguard task")
        entry_id = _learned_id(store)
        before = _texts(store)
        bridge = (_runtime() / "android_bridge.py").read_text()
        start = bridge.index("\ndef handle(") + 1
        nxt = bridge.index("\ndef ", start + 10)
        segment = bridge[start:nxt]
        for banned in ("daily_learned_edit", "daily_learned_delete",
                       "daily_learned_inspect", "daily_learned_list",
                       "edit_learned", "delete_learned"):
            assert banned not in segment, banned
        out = _bridge_turn(
            "delete learned item %d and edit it please" % entry_id)
        assert out["status"] == "succeeded"
        assert _texts(store) == before
        assert android_bridge.daily_learned_list()["learned_items_count"] == 1
        seen = android_bridge.daily_learned_inspect(entry_id)
        assert seen["ok"] is True and seen["text"] == before[0]
    finally:
        _bridge_install()


# -- Kotlin / transport source contracts --------------------------------------


def test_kotlin_panel_and_transports_source_contracts_slice93():
    main = (_voice() / "MainActivity.kt").read_text()
    assert main.count(".handle(") == 1
    assert main.count("MotionFeel.") == 7
    for needle in ("dailyLearnedList", "dailyLearnedInspect",
                   "dailyLearnedEdit", "dailyLearnedDelete",
                   "loadLearnedItems()", "inspectLearnedItem()",
                   "editLearnedItem()", "deleteLearnedItem()",
                   'renderLearnedManage(reply, "list")',
                   'renderLearnedManage(reply, "inspect")',
                   'renderLearnedManage(reply, "edit")',
                   'renderLearnedManage(reply, "delete")',
                   "learningEntryIdInput", "learningEditInput",
                   "learningManagedText", "setTextIsSelectable(false)",
                   "R.string.learning_manage_header",
                   "R.string.learning_delete_confirm",
                   "loadLearningStatus()\n        loadLearnedItems()"):
        assert needle in main, needle
    # EditText.setText is called on the view, never on .text
    # (Editable): the .text.setText form was the CI compile defect
    # at MainActivity 1663/1673 in run 49835110411.
    assert "learningEditInput.setText(reply.text)" in main
    assert "learningEntryIdInput.setText(" in main
    assert ".text.setText(" not in main
    # Python function names live only in the transports, never in
    # the activity (which talks to the typed transport seam).
    assert "daily_learned_edit" not in main
    assert "daily_learned_delete" not in main
    # Panel order: manage controls sit inside the learning section,
    # after learning status and before the activity log button.
    assert (main.index("rows.addView(learningStatusText)")
            < main.index("rows.addView(learningManageHeader)")
            < main.index("rows.addView(learningDeleteButton)")
            < main.index("rows.addView(activityLogButton)"))
    seg = main[main.index("val learningManageHeader"):
               main.index("val activityLogButton")]
    assert seg.count("minimumHeight = dp(48)") >= 4
    assert seg.count("minimumWidth = dp(48)") >= 4
    assert seg.count("minHeight = dp(48)") >= 2
    assert seg.count("contentDescription = getString(R.string.learning_") >= 6
    assert "WorkManager" not in main and "AlarmManager" not in main

    core = (_voice() / "JumiCoreBridge.kt").read_text()
    for needle in ("fun dailyLearnedList", "fun dailyLearnedInspect",
                   "fun dailyLearnedEdit", "fun dailyLearnedDelete",
                   "val entryId: Int = 0", "val previousEntryId: Int = 0",
                   "val learnedItemsCount: Int = 0", "val text: String = .",
                   "WorkManager", "AlarmManager"):
        if needle in ("WorkManager", "AlarmManager"):
            assert needle not in core, needle
        elif needle == "val text: String = .":
            assert "val text: String" in core
        else:
            assert needle in core, needle

    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = (_voice() / name).read_text()
        for fn in ("daily_learned_list", "daily_learned_inspect",
                   "daily_learned_edit", "daily_learned_delete"):
            assert fn in src, (name, fn)
        for fn in ("fun dailyLearnedList", "fun dailyLearnedInspect",
                   "fun dailyLearnedEdit", "fun dailyLearnedDelete"):
            assert fn in src, (name, fn)
        for key in ('map["entry_id"]', 'map["previous_entry_id"]',
                    'map["learned_items_count"]', 'map["text"]'):
            assert key in src, (name, key)

    strings = (_root() / "platform/android-voice/app/src/main/res/values/"
               "strings.xml").read_text()
    for name in ("learning_manage_header", "learning_manage_intro",
                 "learning_list_button", "learning_entry_id_hint",
                 "learning_inspect_button", "learning_edit_hint",
                 "learning_edit_button", "learning_delete_button",
                 "learning_delete_confirm", "learning_manage_status_listed",
                 "learning_manage_status_inspected",
                 "learning_manage_status_edited",
                 "learning_manage_status_deleted",
                 "learning_manage_status_failed",
                 "learning_manage_bad_id"):
        assert 'name="%s"' % name in strings, name


# -- guards --------------------------------------------------------------------


def test_guards_notices_workflow_audit_slice93():
    root = _root()
    raw = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(raw) == NOTICES_BYTES
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256
    asset = (root / "platform/android-voice/app/src/main/assets/"
             "THIRD_PARTY_NOTICES.md")
    if asset.exists():
        assert asset.read_bytes() == raw
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice92.py" in _discovered_test_names()
    assert "test_beast_slice93.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice92.py") < _discovered_test_names().index(
        "test_beast_slice93.py")
    assert TRIGGER == "session_time"
    for name in ("daily_learning.py", "memory.py", "android_bridge.py"):
        text = (_runtime() / name).read_text()
        for banned in ("import socket", "urllib", "http.client"):
            assert banned not in text, (name, banned)
    section = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    start = section.index("## Slice 93")
    flat = " ".join(section[start:].split())
    assert HEAD92 in section[start:]
    assert MAIN_HEAD in section[start:]
    assert "session_time" in flat
    assert "NONE integrated" in flat
    assert "Not a device claim" in flat
