"""Slice 91 tests: learning recall + restart idempotency fixes.

On top of slice 90 (ae8940af8fb5a210d7e2b1b56432ad00c667daf6, parent
ff4f6648245a7c3e5f7d5fe03f0b67c9b517bdf2), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 1028 passed / 95
files baseline. Original Jumi code only: no upstream code integrated,
no new dependency, THIRD_PARTY_NOTICES.md byte-identical.

Fixes the two defects proven by CEO QA at ae8940af:

  * Flag 1 (Personal recall): a learned Personal item was written
    only to the scoped store, while prompt context recalled
    Personal from the legacy store and _scoped_context_block
    excluded Personal on the assumption legacy already carried
    it - false for learned items. Slice 91 admits Personal rows
    into the scoped context block under build_context's own
    guards (gateway personal-read fail-closed, dedup against the
    legacy texts actually rendered this turn), so learned
    Personal enters later prompts exactly once and
    turn-mirrored Personal still appears exactly once via legacy.
  * Flag 2 (restart idempotency): learned candidate keys lived
    only in a RAM set, so bridge reset / service recreate over
    the same store duplicated rows. Slice 91 carries candidate-key
    custody on the ScopedMemoryStore itself (sha256 fingerprints
    only, never text; deleted keys stay as tombstones, edited
    keys retarget, clear(owner) prunes) plus an existing-row
    fingerprint backstop for pre-91 snapshots. Dropping the books
    (fresh store) drops custody, and re-storing after that
    genuine drop is acceptable by design.

Invariants unchanged: TRIGGER session_time only, preview/confirm
first, Deny stores nothing, Shared never silent, Personal never
widened, credential-like refused, metadata-only audit, exactly one
.handle(, no WorkManager/AlarmManager claim. Not a device claim:
device proof still zero.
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
from jumi_runtime.memory import MemoryScope, ScopedMemoryStore  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402

OWNER = "local"
PEER = "jumi-b"
PROJECT = "proj-91"
SENTINEL = "slice91-personal-sentinel-9x"
ACT_SENTINEL = "slice91-activity-sentinel-9x"
HEAD90 = "ae8940af8fb5a210d7e2b1b56432ad00c667daf6"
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


class _DenyGateway:
    def check_memory(self, *args, **kwargs):
        class Decision:
            allowed = False
        return Decision()


def _service(store=None, gw=None):
    store = store if store is not None else ScopedMemoryStore()
    gw = gw if gw is not None else PermissionGateway(OWNER)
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


def _orch(store, gw, answers=("ok",)):
    provider = ScriptedProvider(
        [Proposal(kind="answer", answer=a) for a in answers]
    )
    orch = Orchestrator(
        provider=provider, owner=OWNER,
        scoped_memory=store, permission_gateway=gw,
    )
    return orch, provider


# -- Flag 1: learned Personal reaches the prompt, exactly once ---------------


def test_learned_personal_enters_prompt_exactly_once_slice91():
    store, gw, svc = _service()
    _learn(svc, [_rec(ACT_SENTINEL, "Prefers " + SENTINEL + " summaries")])
    assert _texts(store) == ["Prefers " + SENTINEL + " summaries"]
    orch, provider = _orch(store, gw)
    # Learned Personal is scoped-store only: no legacy mirror exists,
    # so the scoped-block admission is the only path into context.
    assert orch.memory.recall(OWNER, SENTINEL) == []
    orch.handle("hello from rizvi")
    prompt = provider.seen[-1]
    assert "Scoped memory:" in prompt
    assert prompt.count(SENTINEL) == 1


def test_turn_mirrored_personal_still_exactly_once_slice91():
    # Control: slice51 behaviour must survive - a mirrored Personal
    # fact renders via legacy only, never doubled by the scoped block.
    store, gw, _svc = _service()
    orch, provider = _orch(store, gw, answers=("done",))
    marker = "slice91fact mirrored marker"
    assert orch.remember_scoped(marker, MemoryScope.PERSONAL) > 0
    assert orch.memory.recall(OWNER, "slice91fact")
    orch.handle("slice91fact")
    prompt = provider.seen[-1]
    assert prompt.count(marker) == 1
    assert "Scoped memory:" not in prompt


def test_learned_project_still_enters_prompt_slice91():
    # Control: Project learned recall is unchanged by slice 91.
    store, gw, svc = _service()
    _learn(svc, [_rec("act-proj91", "Project " + SENTINEL + " plan")],
           dest="project", project_id=PROJECT, participants=[OWNER, PEER])
    orch, provider = _orch(store, gw)
    orch.handle("hello from rizvi")
    prompt = provider.seen[-1]
    assert "Scoped memory:" in prompt
    assert prompt.count(SENTINEL) == 1
    assert orch.memory.recall(OWNER, SENTINEL) == []


def test_personal_gateway_denied_never_reaches_prompt_slice91():
    store, gw, svc = _service()
    _learn(svc, [_rec(ACT_SENTINEL, "Secret " + SENTINEL + " preference")])
    orch, provider = _orch(store, _DenyGateway())
    orch.handle("hello from rizvi")
    prompt = provider.seen[-1]
    assert SENTINEL not in prompt


# -- Flag 2: restart / recreate cannot duplicate ------------------------------


def test_recreated_service_direct_no_duplicate_slice91():
    store, gw, svc = _service()
    recs = [_rec(ACT_SENTINEL, "Lesson " + SENTINEL)]
    first = _learn(svc, recs)
    assert first["stored_count"] == 1
    svc2 = DailyLearningService(lambda: store, lambda: gw, lambda: OWNER)
    second = _learn(svc2, recs)
    assert second["stored_count"] == 0
    assert second["duplicate_count"] == 1
    assert store.count(OWNER) == 1
    # Adoption: the recreated service can inspect its existing item.
    learned = svc2.list_learned()
    assert len(learned) == 1 and SENTINEL in learned[0]["text"]


def test_same_service_idempotent_control_slice91():
    store, _gw, svc = _service()
    recs = [_rec("act-91a", "Lesson one 91"), _rec("act-91b", "Lesson two 91")]
    first = _learn(svc, recs, choice="allow_session")
    assert first["stored_count"] == 2
    second = svc.consolidate(recs, "personal")
    assert second["ok"] and second["stored_count"] == 0
    assert second["duplicate_count"] == 2
    assert store.count(OWNER) == 2


def test_deleted_not_resurrected_same_and_after_recreate_slice91():
    store, gw, svc = _service()
    recs = [_rec(ACT_SENTINEL, "Doomed " + SENTINEL)]
    _learn(svc, recs)
    entry_id = svc.list_learned()[0]["id"]
    assert svc.delete_learned(entry_id) is True
    assert store.count(OWNER) == 0
    again = _learn(svc, recs)
    assert again["stored_count"] == 0 and again["duplicate_count"] == 1
    svc2 = DailyLearningService(lambda: store, lambda: gw, lambda: OWNER)
    after = _learn(svc2, recs)
    assert after["stored_count"] == 0 and after["duplicate_count"] == 1
    assert store.count(OWNER) == 0


def test_edited_not_duplicated_after_recreate_slice91():
    store, gw, svc = _service()
    recs = [_rec(ACT_SENTINEL, "Original " + SENTINEL)]
    _learn(svc, recs)
    entry_id = svc.list_learned()[0]["id"]
    edited = svc.edit_learned(entry_id, "Edited " + SENTINEL)
    assert edited["ok"] is True
    svc2 = DailyLearningService(lambda: store, lambda: gw, lambda: OWNER)
    again = _learn(svc2, recs)
    assert again["stored_count"] == 0 and again["duplicate_count"] == 1
    assert _texts(store) == ["Edited " + SENTINEL]


def test_books_drop_allows_restore_slice91():
    _store1, _gw1, svc1 = _service()
    recs = [_rec(ACT_SENTINEL, "Lesson " + SENTINEL)]
    _learn(svc1, recs)
    # Genuine books drop: a fresh store carries no rows and no
    # custody, so storing the identical record again is acceptable.
    store2, _gw2, svc2 = _service()
    done = _learn(svc2, recs)
    assert done["stored_count"] == 1
    assert _texts(store2) == ["Lesson " + SENTINEL]


def test_clear_allows_relearn_after_drop_slice91():
    store, gw, svc = _service()
    recs = [_rec(ACT_SENTINEL, "Lesson " + SENTINEL)]
    _learn(svc, recs)
    store.clear(OWNER)
    assert store.count(OWNER) == 0
    # Custody was pruned with the rows: a recreated service (fresh
    # RAM keys, as after a bridge reset) may store the record again
    # - a genuine drop, by design. The ORIGINAL service still holds
    # its RAM key, so its own re-run stays a duplicate (slice 74
    # lifetime semantics, unchanged).
    assert _learn(svc, recs)["stored_count"] == 0
    svc2 = DailyLearningService(lambda: store, lambda: gw, lambda: OWNER)
    done = _learn(svc2, recs)
    assert done["stored_count"] == 1
    assert store.count(OWNER) == 1


def test_snapshot_restore_no_duplicate_slice91():
    store, gw, svc = _service()
    recs = [_rec(ACT_SENTINEL, "Lesson " + SENTINEL)]
    _learn(svc, recs)
    restored = ScopedMemoryStore.import_state(store.export_state())
    _s2, gw2, svc2 = _service(store=restored, gw=PermissionGateway(OWNER))
    done = _learn(svc2, recs)
    assert done["stored_count"] == 0 and done["duplicate_count"] == 1
    assert restored.count(OWNER) == 1
    assert gw2 is not gw


def test_old_snapshot_without_custody_dedup_by_fingerprint_slice91():
    store, _gw, svc = _service()
    recs = [_rec(ACT_SENTINEL, "Lesson " + SENTINEL)]
    _learn(svc, recs)
    state = store.export_state()
    del state["learning_custody"]  # pre-slice-91 snapshot shape
    restored = ScopedMemoryStore.import_state(state)
    _s2, _gw2, svc2 = _service(store=restored, gw=PermissionGateway(OWNER))
    done = _learn(svc2, recs)
    assert done["stored_count"] == 0 and done["duplicate_count"] == 1
    assert restored.count(OWNER) == 1
    assert len(svc2.list_learned()) == 1


# -- Flag 2 through the shipped bridge path -----------------------------------


def _bridge_install():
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


def _bridge_turn(command):
    android_bridge.set_model(ScriptedProvider(
        [Proposal(kind="answer", answer="listening done")] * 8))
    out = android_bridge.handle(command)
    assert out["status"] == "succeeded", out
    return out


def test_bridge_reset_identical_rerecord_stores_once_slice91():
    store, _gw = _bridge_install()
    try:
        _bridge_turn("slice91 reset summary task")
        prev = android_bridge.daily_learning_preview_last("personal")
        assert prev["ok"] is True, prev
        done = android_bridge.daily_learning_confirm(
            prev["preview_id"], "allow_once")
        assert done["ok"] is True and done["stored_count"] == 1, done
        assert store.count(OWNER) == 1
        # Bridge reset: new DailyLearningService, retained records
        # cleared, but the scoped books (store object) survive -
        # exactly the QA Flag 2 path.
        android_bridge.reset()
        _bridge_turn("slice91 reset summary task")
        prev2 = android_bridge.daily_learning_preview_last("personal")
        assert prev2["ok"] is True, prev2
        done2 = android_bridge.daily_learning_confirm(
            prev2["preview_id"], "allow_once")
        assert done2["ok"] is True, done2
        assert done2["stored_count"] == 0, done2
        assert done2["duplicate_count"] == 1, done2
        assert store.count(OWNER) == 1
    finally:
        _bridge_install()


# -- audit / custody privacy, guards ------------------------------------------


def test_audit_and_custody_metadata_only_slice91():
    store, gw, svc = _service()
    _learn(svc, [_rec(ACT_SENTINEL, "Note with " + SENTINEL + " inside")])
    svc2 = DailyLearningService(lambda: store, lambda: gw, lambda: OWNER)
    _learn(svc2, [_rec(ACT_SENTINEL, "Note with " + SENTINEL + " inside")])
    blob = json.dumps(svc.audit_events()) + json.dumps(svc2.audit_events())
    assert SENTINEL not in blob
    assert ACT_SENTINEL not in blob
    assert "Note with" not in blob
    for event in svc2.audit_events():
        assert event["trigger"] == "session_time"
    # Custody persists hashes only: 64-hex keys, no activity id, and
    # the activity id appears nowhere in the exported store state.
    custody = store.export_state()["learning_custody"]
    assert len(custody) == 1
    key = custody[0]["key"]
    assert len(key) == 64 and all(c in "0123456789abcdef" for c in key)
    assert key != ACT_SENTINEL
    assert ACT_SENTINEL not in json.dumps(store.export_state())


def test_guards_notices_workflow_slice91():
    root = _root()
    raw = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(raw) == NOTICES_BYTES
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256
    asset = (root / "platform/android-voice/app/src/main/assets/"
             "THIRD_PARTY_NOTICES.md")
    if asset.exists():
        assert asset.read_bytes() == raw
    main = (root / "platform/android-voice/app/src/main/java/dev/jumi/voice/"
            "MainActivity.kt").read_text()
    assert main.count(".handle(") == 1
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice90.py" in _discovered_test_names()
    assert "test_beast_slice91.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice90.py") < _discovered_test_names().index(
        "test_beast_slice91.py")
    assert TRIGGER == "session_time"
    for name in ("daily_learning.py", "orchestrator.py", "memory.py"):
        text = (_runtime() / name).read_text()
        for banned in ("import socket", "urllib", "http.client"):
            assert banned not in text, (name, banned)
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    assert "WorkManager" not in gradle and "AlarmManager" not in gradle
    assert "WorkManager" not in main and "AlarmManager" not in main
    section = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    start = section.index("## Slice 91")
    flat = " ".join(section[start:].split())
    assert HEAD90 in section[start:]
    assert MAIN_HEAD in section[start:]
    assert "session_time" in flat
    assert "NONE integrated" in flat
    assert "Not a device claim" in flat
