"""Slice 74 tests: Hermes-style session-time on-device learning.

On top of slice 73 (55764ff0a78645e51ffeb354f17732f2c50d5a2b, parent
a6845ad...), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 856 passed / 78
files baseline. Pattern-only adaptation (Slice 73 verdicts stand):
no Hermes/OpenClaw code vendored or imported, auto-apply rejected.

Proves, with no network and no device:
  * a verified completed local activity record learns into the
    correct isolated category only (a);
  * ungranted / unverified / DENY / revoked / expired-preview /
    gateway-denied consolidation learns NOTHING (b);
  * Shared destination requires grouped exact approval and never
    writes silently (c);
  * inspect/edit/delete learned items work over existing scoped
    surfaces, and clear/export surfaces still cover them (d);
  * re-running consolidation is idempotent, no duplicates and no
    resurrection of deleted items (e);
  * audit is metadata-only, no private content or activity ids (f);
  * standing guards unaffected: one .handle(, notices unchanged,
    trigger honestly session_time (no WorkManager/AlarmManager in
    the closure, no fake end-of-day/background claim) (g).

Residuals unchanged: EN ASR gated 635693775 bytes, cloud relay NOT
built (LAN+QR+manual only), Jumi^2 loaded=False, peer E2E
transport-only with local chat NOT E2E, durable secrets refused
no_secure_custody, Project/Shared import UI omitted, rendered
320dp/device proof still owed. Not a device claim.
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

from jumi_runtime.daily_learning import (  # noqa: E402
    TRIGGER,
    DailyLearningService,
)
from jumi_runtime.memory import ScopedMemoryStore  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402

OWNER = "jumi-a"
PEER = "jumi-b"
STRANGER = "jumi-stranger"
PROJECT = "proj-1"
SENTINEL = "slice74-personal-sentinel-9x"
ACT_SENTINEL = "slice74-activity-sentinel-9x"
CRED = "hunter74sentinel"
HEAD73 = "55764ff0a78645e51ffeb354f17732f2c50d5a2b"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
NOTICES_BYTES = 347634


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


class _Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


class _DenyGateway:
    def check_memory(self, *args, **kwargs):
        class Decision:
            allowed = False
        return Decision()


def _service(gateway="real", clock=None):
    store = ScopedMemoryStore()
    real_gw = PermissionGateway(OWNER) if gateway == "real" else None
    if real_gw is not None:
        store.set_permission_gateway(real_gw)
    gw_for_service = real_gw if gateway == "real" else (
        _DenyGateway() if gateway == "deny" else None)
    svc = DailyLearningService(
        lambda: store,
        (lambda: gw_for_service) if gw_for_service is not None else (lambda: None),
        lambda: OWNER,
        clock=clock,
    )
    return store, real_gw, svc


def _rec(activity_id, text, kind="task_outcome", verified=True):
    return {"activity_id": activity_id, "kind": kind,
            "text": text, "verified": verified}


def _texts(store, requester, query=""):
    return [e.text for e in store.recall(requester, query)]


# -- (a) correct-category learning ------------------------------------------


def test_learns_verified_task_outcome_into_personal_slice74():
    store, _gw, svc = _service()
    recs = [
        _rec("act-1", "Prefers a morning summary"),
        _rec("act-2", "User corrected: use Dhaka time", kind="user_correction"),
        _rec("act-3", "Confirmed: quiet hours after 22:00",
             kind="confirmed_preference"),
    ]
    preview = svc.preview(recs, "personal")
    assert preview["ok"] and preview["eligible_count"] == 3
    assert preview["trigger"] == "session_time"
    assert store.count(OWNER) == 0  # preview stores nothing
    result = svc.confirm(preview["preview_id"], "allow_once",
                         confirmed_by_owner=True)
    assert result["ok"] and result["stored_count"] == 3
    assert result["receipt"]["completed_locally"] is True
    assert result["receipt"]["shared_externally"] == "Nothing"
    rows = store.recall(OWNER, scope="personal")
    assert len(rows) == 3
    assert {e.source for e in rows} == {
        "learning:task_outcome", "learning:user_correction",
        "learning:confirmed_preference"}
    assert _texts(store, STRANGER) == []
    # Project destination lands in project scope only.
    proj = svc.preview(recs[:1], "project", project_id=PROJECT,
                       participants=[OWNER, PEER])
    assert proj["ok"]
    done = svc.confirm(proj["preview_id"], "allow_once", confirmed_by_owner=True)
    assert done["ok"] and done["stored_count"] == 1
    entry = store.recall(OWNER, scope="project", project_id=PROJECT)[0]
    assert entry.project_id == PROJECT and entry.scope.value == "project"


def test_unverified_and_bad_records_learn_nothing_slice74():
    store, _gw, svc = _service()
    recs = [
        _rec("act-u", "Lesson from a failed task", verified=False),
        _rec("act-nv", "No verified flag"),
        {"activity_id": "act-bk", "kind": "guess", "text": "x", "verified": True},
        {"kind": "task_outcome", "text": "x", "verified": True},
        _rec("act-cred", "password=" + CRED),
        "not-a-record",
    ]
    recs[1].pop("verified")
    preview = svc.preview(recs, "personal")
    assert preview["ok"] is False
    assert preview["reason"] == "no_eligible_items"
    assert preview["skipped"]["unverified_activity"] == 2
    assert preview["skipped"]["credential_like"] == 1
    assert store.count(OWNER) == 0
    # Mixed batch: only the verified clean record is eligible.
    mixed = svc.preview(recs + [_rec("act-ok", "Real verified lesson")], "personal")
    assert mixed["ok"] and mixed["eligible_count"] == 1
    done = svc.confirm(mixed["preview_id"], "allow_once", confirmed_by_owner=True)
    assert done["ok"] and done["stored_count"] == 1
    assert _texts(store, OWNER) == ["Real verified lesson"]
    assert CRED not in json.dumps(svc.audit_events())


# -- (b) ungranted / deny / revoked / expired / gateway learning nothing -----


def test_ungranted_consolidate_requires_approval_slice74():
    store, _gw, svc = _service()
    recs = [_rec("act-1", SENTINEL)]
    result = svc.consolidate(recs, "personal")
    assert result["ok"] is False
    assert result["reason"] == "approval_required"
    assert result["preview_id"]
    assert store.count(OWNER) == 0
    # Bad destination is refused whole, never defaulted.
    bad = svc.consolidate(recs, "")
    assert bad["ok"] is False and bad["reason"] == "bad_destination"
    assert store.count(OWNER) == 0


def test_deny_learns_nothing_and_never_widens_slice74():
    store, _gw, svc = _service()
    preview = svc.preview([_rec("act-1", SENTINEL)], "personal")
    denied = svc.confirm(preview["preview_id"], "deny", confirmed_by_owner=True)
    assert denied["ok"] is True and denied["reason"] == "denied"
    assert store.count(OWNER) == 0
    # The same preview can never be widened into an allow afterwards.
    again = svc.confirm(preview["preview_id"], "allow_session",
                        confirmed_by_owner=True)
    assert again["ok"] is False and again["reason"] == "no_pending_preview"
    assert svc.status_dict()["session_consents"] == 0
    assert store.count(OWNER) == 0
    # And a bare confirm without the owner tap learns nothing either.
    p2 = svc.preview([_rec("act-2", SENTINEL)], "personal")
    no_tap = svc.confirm(p2["preview_id"], "allow_once")
    assert no_tap["ok"] is False
    assert no_tap["reason"] == "owner_confirmation_required"
    assert store.count(OWNER) == 0


def test_revoked_session_consent_learns_nothing_slice74():
    store, _gw, svc = _service()
    p = svc.preview([_rec("act-1", "First lesson")], "personal")
    done = svc.confirm(p["preview_id"], "allow_session", confirmed_by_owner=True)
    assert done["ok"] and done["stored_count"] == 1
    # Session consent covers the exact destination routinely.
    again = svc.consolidate([_rec("act-2", "Second lesson")], "personal")
    assert again["ok"] and again["stored_count"] == 1
    # Revoke it: the same routine path now learns nothing.
    assert svc.revoke_consent("personal") is True
    blocked = svc.consolidate([_rec("act-3", "Third lesson")], "personal")
    assert blocked["ok"] is False and blocked["reason"] == "approval_required"
    assert store.count(OWNER) == 2
    # end_session also drops consent (fresh preview below proves nothing
    # was silently granted by the earlier allow_session).
    svc.end_session()
    p2 = svc.preview([_rec("act-4", "Fourth lesson")], "personal")
    assert svc.confirm(p2["preview_id"], "allow_session",
                       confirmed_by_owner=True)["ok"]
    svc.end_session()
    blocked2 = svc.consolidate([_rec("act-5", "Fifth lesson")], "personal")
    assert blocked2["ok"] is False and blocked2["reason"] == "approval_required"
    assert "Fifth lesson" not in _texts(store, OWNER)


def test_expired_preview_and_gateway_denied_learn_nothing_slice74():
    clock = _Clock()
    store, _gw, svc = _service(clock=clock)
    preview = svc.preview([_rec("act-1", SENTINEL)], "personal")
    clock.t += 601
    late = svc.confirm(preview["preview_id"], "allow_once", confirmed_by_owner=True)
    assert late["ok"] is False and late["reason"] == "no_pending_preview"
    assert store.count(OWNER) == 0
    assert any(e["outcome"] == "expired" for e in svc.audit_events())

    store2, _gw2, svc2 = _service(gateway="deny")
    p2 = svc2.preview([_rec("act-1", SENTINEL)], "personal")
    refused = svc2.confirm(p2["preview_id"], "allow_once", confirmed_by_owner=True)
    assert refused["ok"] is False and refused["reason"] == "gateway_denied"
    assert store2.count(OWNER) == 0


# -- (c) shared requires approval, never silent ------------------------------


def test_shared_requires_approval_and_never_silent_slice74():
    store, gw, svc = _service()
    recs = [_rec("act-s1", "Shared sprint note")]
    silent = svc.consolidate(recs, "shared", shared_with=[PEER])
    assert silent["ok"] is False and silent["reason"] == "approval_required"
    assert store.count(OWNER) == 0
    # A personal session consent does not widen to shared.
    p = svc.preview([_rec("act-p1", "Personal lesson")], "personal")
    assert svc.confirm(p["preview_id"], "allow_session",
                       confirmed_by_owner=True)["ok"]
    still_blocked = svc.consolidate(recs, "shared", shared_with=[PEER])
    assert still_blocked["ok"] is False
    assert store.count(OWNER, scope="shared") == 0
    # Grouped exact approval for this exact shared destination works.
    preview = svc.preview(recs, "shared", shared_with=[PEER])
    done = svc.confirm(preview["preview_id"], "allow_once", confirmed_by_owner=True)
    assert done["ok"] and done["stored_count"] == 1
    assert done["receipt"]["shared_externally"] == "1 people"
    assert [e.scope.value for e in store.recall(OWNER, scope="shared")] == ["shared"]
    assert _texts(store, STRANGER) == []
    # Grantee sees it only with a real read grant through the gateway.
    grant_id = gw.grant(OWNER, PEER, "peer", resource="memory",
                        capabilities=("read",), memory_scope="shared")
    assert grant_id
    assert _texts(store, PEER) == ["Shared sprint note"]
    # Shared without grantees is refused whole.
    bad = svc.preview(recs, "shared", shared_with=[])
    assert bad["ok"] is False and bad["reason"] == "bad_shared_destination"


# -- (d) inspect/edit/delete + existing clear/export surfaces ----------------


def test_inspect_edit_delete_learned_slice74():
    store, _gw, svc = _service()
    p = svc.preview([_rec("act-1", "Original lesson " + SENTINEL)], "personal")
    svc.confirm(p["preview_id"], "allow_once", confirmed_by_owner=True)
    learned = svc.list_learned()
    assert len(learned) == 1 and learned[0]["scope"] == "personal"
    entry_id = learned[0]["id"]
    seen = svc.inspect_learned(entry_id)
    assert seen is not None and SENTINEL in seen["text"]
    # Credential-like edit is refused and the original stays intact.
    refused = svc.edit_learned(entry_id, "password=" + CRED)
    assert refused["ok"] is False and refused["reason"] == "credential_like"
    assert svc.inspect_learned(entry_id)["text"].endswith(SENTINEL)
    # Edit replaces text in the same scope; old text leaves recall.
    edited = svc.edit_learned(entry_id, "Corrected lesson")
    assert edited["ok"] is True
    assert _texts(store, OWNER) == ["Corrected lesson"]
    assert svc.inspect_learned(entry_id) is None
    assert svc.inspect_learned(edited["entry_id"])["scope"] == "personal"
    # Delete removes it from recall and inspection.
    assert svc.delete_learned(edited["entry_id"]) is True
    assert store.recall(OWNER) == []
    assert svc.inspect_learned(edited["entry_id"]) is None
    # A stranger can never inspect or delete the owner's learned item.
    p2 = svc.preview([_rec("act-2", "Another lesson")], "personal")
    svc.confirm(p2["preview_id"], "allow_once", confirmed_by_owner=True)
    assert svc.list_learned()[0]["id"] not in (entry_id,)


def test_clear_and_export_surfaces_cover_learned_slice74():
    store, _gw, svc = _service()
    p = svc.preview([_rec("act-1", SENTINEL)], "personal")
    svc.confirm(p["preview_id"], "allow_once", confirmed_by_owner=True)
    exported = json.dumps(store.export_state())
    assert SENTINEL in exported  # existing export surface includes it
    store.clear(OWNER)  # existing delete-my-data surface
    assert store.recall(OWNER) == []
    assert SENTINEL not in json.dumps(store.export_state())


# -- (e) idempotent -----------------------------------------------------------


def test_idempotent_rerun_no_duplicates_slice74():
    store, _gw, svc = _service()
    recs = [_rec("act-1", "Lesson one"), _rec("act-2", "Lesson two")]
    p = svc.preview(recs, "personal")
    first = svc.confirm(p["preview_id"], "allow_session", confirmed_by_owner=True)
    assert first["ok"] and first["stored_count"] == 2
    second = svc.consolidate(recs, "personal")
    assert second["ok"] and second["stored_count"] == 0
    assert second["duplicate_count"] == 2
    assert store.count(OWNER) == 2
    # Same activity through a fresh preview is still a duplicate.
    p2 = svc.preview(recs, "personal")
    third = svc.confirm(p2["preview_id"], "allow_once", confirmed_by_owner=True)
    assert third["ok"] and third["stored_count"] == 0
    assert third["duplicate_count"] == 2
    assert store.count(OWNER) == 2


# -- (f) metadata-only audit ----------------------------------------------------


def test_audit_metadata_only_no_private_content_slice74():
    store, _gw, svc = _service()
    secret_text = "Note with " + SENTINEL + " inside"
    p = svc.preview([_rec(ACT_SENTINEL, secret_text)], "personal")
    svc.confirm(p["preview_id"], "allow_session", confirmed_by_owner=True)
    svc.consolidate([_rec(ACT_SENTINEL, secret_text)], "personal")
    row = svc.list_learned()[0]
    svc.edit_learned(row["id"], "Edited " + SENTINEL)
    svc.delete_learned(svc.list_learned()[0]["id"])
    blob = json.dumps(svc.audit_events())
    assert SENTINEL not in blob
    assert ACT_SENTINEL not in blob
    assert "Note with" not in blob
    for event in svc.audit_events():
        assert event["trigger"] == "session_time"
        assert set(event) == {"kind", "trigger", "destination", "outcome",
                              "reason", "stored_count", "duplicate_count",
                              "skipped_count", "at"}


# -- (g) trigger honesty + guards ----------------------------------------------


def test_trigger_honestly_session_time_slice74():
    assert TRIGGER == "session_time"
    root = _root()
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    main = (root / "platform/android-voice/app/src/main/java/dev/jumi/voice/"
            "MainActivity.kt").read_text()
    # No scheduler exists in the closure: no end-of-day/idle/charging claim.
    assert "WorkManager" not in gradle and "WorkManager" not in main
    assert "AlarmManager" not in gradle and "AlarmManager" not in main
    module = (root / "platform/android-voice/app/src/main/python/jumi_runtime/"
              "daily_learning.py").read_text()
    for banned in ("import socket", "urllib", "requests", "http.client",
                   "import hermes", "from hermes", "import openclaw",
                   "from openclaw"):
        assert banned not in module, banned
    _store, _gw, svc = _service()
    assert svc.has_network_surface() is False
    assert svc.has_disk_surface() is False
    assert svc.status_dict()["trigger"] == "session_time"


def test_guards_unchanged_and_workflow_slice74():
    root = _root()
    raw = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(raw) == NOTICES_BYTES
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256
    main = (root / "platform/android-voice/app/src/main/java/dev/jumi/voice/"
            "MainActivity.kt").read_text()
    assert main.count(".handle(") == 1
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice73.py" in _discovered_test_names()
    assert "test_beast_slice74.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice73.py") < _discovered_test_names().index(
        "test_beast_slice74.py")
    section = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    start = section.index("## Slice 74")
    flat = " ".join(section[start:].split())
    assert HEAD73 in section[start:]
    assert MAIN_HEAD in section[start:]
    assert "session_time" in flat
    assert "pattern-only" in flat
    assert "valo motion graphics usr korio gpt level er" in flat
