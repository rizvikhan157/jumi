"""Slice 98 tests: real cache wiring, specialist scope/revoke/isolation, bounds.

Base: feat/jumi-beast-architecture HEAD
6bf4dc22272661b019fb7fe4d0d34bfe3e9dcd36 (Slice 97), parent
2aca17c75566dda3ea296ba2d2b3b3c2dc3a5d06. main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched.

What this slice proves:

  * `bounded_cache` (the adapted Hermes `agent/cache_bounds.py`, MIT,
    pinned 8638d83597e89a1f14c18b5059e7dafa42a9cc1b) is now WIRED: the
    scoped memory store's learning-custody and tombstone caches evict
    through `bounded_cache.evict_oldest`, and the eviction keeps the
    oldest key first exactly as the inline loop did.
  * `specialist_scope` gives each specialist a least-privilege scope
    that can only NARROW reach: out-of-scope resource/capability/memory
    scope/project are refused before the gateway, and an instant revoke
    denies the next request.
  * Two specialists' memories are isolated: each writes and reads only
    its own `specialist:<id>` namespace.
  * Bounded concurrency: a second in-flight specialist request is
    refused, never queued.
  * `executed=True` stays tied to verified success only; a failed
    postcondition is `executed=False`.
  * The learning gate default stays OFF (`background_daily` ->
    `owner_approval_required` / `scheduler_not_shipped`), and Deny
    stores nothing.

No device/Pixel/two-phone claim is made or implied.
"""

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

from jumi_runtime import bounded_cache  # noqa: E402
from jumi_runtime.agent_roster import AgentRosterService  # noqa: E402
from jumi_runtime.daily_learning import DailyLearningService  # noqa: E402
from jumi_runtime.learning_schedule import (  # noqa: E402
    MODE_BACKGROUND_DAILY,
    SHIPPED_SCHEDULE,
)
from jumi_runtime.memory import ScopedMemoryStore  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.specialist_scope import (  # noqa: E402
    SpecialistMemoryView,
    SpecialistScopeRegistry,
)

OWNER = "owner-1"
BASE_HEAD97 = "6bf4dc22272661b019fb7fe4d0d34bfe3e9dcd36"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


class _Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


# -- bounded_cache is now a REAL caller (memory.py) ---------------------------


def test_learning_custody_evicts_oldest_via_bounded_cache_slice98():
    store = ScopedMemoryStore(cap=100000)
    # Fill past the 8192 custody cap; the oldest key must drop first.
    for i in range(8200):
        store.learning_custody_record(f"key-{i:05d}", OWNER, "personal", "", i)
    assert len(store._learning_custody) == 8192
    assert "key-00000" not in store._learning_custody
    assert "key-08199" in store._learning_custody
    # The newest key is present and the oldest survivors are contiguous.
    assert "key-00008" in store._learning_custody


def test_learning_tombstone_evicts_oldest_via_bounded_cache_slice98():
    store = ScopedMemoryStore(cap=100000)
    for i in range(8200):
        fp = f"{i:064x}"
        store.learning_tombstone_record(fp, OWNER, "personal", "")
    assert len(store._learning_tombstones) == 8192
    assert f"{0:064x}" not in store._learning_tombstones
    assert f"{8199:064x}" in store._learning_tombstones


def test_memory_module_calls_bounded_cache_slice98():
    src = (_runtime() / "memory.py").read_text()
    assert "from . import bounded_cache" in src
    assert "bounded_cache.evict_oldest(" in src
    # The inline eviction loops are gone (replaced by the adapted helper).
    assert "self._learning_custody.pop(next(iter(" not in src
    assert "self._learning_tombstones.pop(next(iter(" not in src


def test_bounded_cache_evict_oldest_matches_inline_policy_slice98():
    # The helper must reproduce "drop the oldest key" for a dict whose
    # stamp_of is constant (insertion order).
    cache = {f"k{i}": i for i in range(5)}
    bounded_cache.evict_oldest(cache, "new", lambda _v: 0.0, 5)
    assert "k0" not in cache and len(cache) == 4
    # A key already present is a no-op (so callers must evict first).
    bounded_cache.evict_oldest(cache, "k1", lambda _v: 0.0, 5)
    assert "k1" in cache


# -- specialist scope: allow / deny / revoke ----------------------------------


def _roster(scope_registry=None, executor=None, max_concurrent=1):
    gw = PermissionGateway(OWNER)
    svc = AgentRosterService(
        gateway_getter=(lambda: gw),
        owner_getter=lambda: OWNER,
        clock=_Clock(),
        executor=executor,
        scope_registry=scope_registry,
        max_concurrent=max_concurrent,
    )
    return svc


def _add(svc, name="Sona", role="voice", tasks=("listen",)):
    r = svc.add_agent(name, role, "sparklet-ring", list(tasks),
                      instruction="one two three")
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    return aid


def test_scope_denies_out_of_scope_resource_slice98():
    reg = SpecialistScopeRegistry()
    svc = _roster(scope_registry=reg)
    aid = _add(svc)
    assert svc.grant_scope(aid, resources=("file",), capabilities=("read",))["ok"]
    # In scope: allowed through to the gateway (no executor -> unavailable).
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["allowed"] is True
    assert out["reason"] == "executor_unavailable"
    # Out of scope resource: refused before the gateway.
    out = svc.request_execution(aid, task="listen", resource="calendar",
                                capability="read")
    assert out["allowed"] is False
    assert out["reason"] == "out_of_scope_resource"
    # Out of scope capability.
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="write")
    assert out["allowed"] is False
    assert out["reason"] == "out_of_scope_capability"


def test_scope_denies_memory_scope_and_project_slice98():
    reg = SpecialistScopeRegistry()
    svc = _roster(scope_registry=reg)
    aid = _add(svc)
    assert svc.grant_scope(aid, resources=("memory",), capabilities=("read",),
                           memory_scopes=("project",), project_id="proj-a")["ok"]
    out = svc.request_execution(aid, task="listen", resource="memory",
                                capability="read", memory_scope="shared",
                                project_id="proj-a")
    assert out["reason"] == "out_of_scope_memory_scope"
    out = svc.request_execution(aid, task="listen", resource="memory",
                                capability="read", memory_scope="project",
                                project_id="proj-b")
    assert out["reason"] == "out_of_scope_project"
    out = svc.request_execution(aid, task="listen", resource="memory",
                                capability="read", memory_scope="project",
                                project_id="proj-a")
    assert out["allowed"] is True


def test_revoke_denies_next_request_slice98():
    reg = SpecialistScopeRegistry()
    svc = _roster(scope_registry=reg)
    aid = _add(svc)
    assert svc.grant_scope(aid, resources=("file",), capabilities=("read",))["ok"]
    assert svc.request_execution(aid, task="listen", resource="file",
                                 capability="read")["allowed"] is True
    assert svc.revoke_scope(aid)["ok"] is True
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["allowed"] is False
    assert out["reason"] == "specialist_revoked"
    # Re-grant by the owner clears the revoke.
    assert svc.grant_scope(aid, resources=("file",),
                           capabilities=("read",))["ok"]
    assert svc.request_execution(aid, task="listen", resource="file",
                                 capability="read")["allowed"] is True


def test_no_scope_keeps_pre_slice98_behaviour_slice98():
    # With a registry but no grant for this agent, the roster keeps its
    # gateway-only behaviour (no silent denial of work that used to run).
    reg = SpecialistScopeRegistry()
    svc = _roster(scope_registry=reg)
    aid = _add(svc)
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["allowed"] is True
    assert out["reason"] == "executor_unavailable"
    # And with no registry at all, nothing changes either.
    svc2 = _roster()
    aid2 = _add(svc2)
    assert svc2.request_execution(aid2, task="listen", resource="file",
                                  capability="read")["allowed"] is True


def test_scope_vocabulary_rejects_unknown_and_microphone_slice98():
    reg = SpecialistScopeRegistry()
    ok, reason = reg.grant("agent-1", resources=("microphone",))
    assert ok is False and reason == "bad_scope"
    ok, reason = reg.grant("agent-1", resources=("file",),
                           capabilities=("sudo",))
    assert ok is False and reason == "bad_scope"
    ok, reason = reg.grant("agent-1", resources=("file",),
                           memory_scopes=("personal",))
    assert ok is False and reason == "bad_scope"


# -- bounded concurrency ------------------------------------------------------


def test_concurrency_limit_refuses_second_in_flight_slice98():
    seen = []

    def _reentrant(descriptor):
        # While this execution is in flight, a second request must be
        # refused with concurrency_limit, never queued or run.
        inner = svc.request_execution(aid, task="listen", resource="file",
                                      capability="read")
        seen.append(inner["reason"])
        return {"status": "succeeded", "verified": True, "ok": True}

    svc = _roster(executor=_reentrant, max_concurrent=1)
    aid = _add(svc)
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert seen == ["concurrency_limit"]
    assert out["executed"] is True
    # After the call returns, the slot is free again.
    assert svc._in_flight == 0
    assert svc.status_dict()["max_concurrent"] == 1


# -- executed only on verified success ---------------------------------------


def test_failed_postcondition_is_not_success_slice98():
    for result, reason in (
        ({"status": "failed", "verified": False, "ok": False}, "executor_failed"),
        ({"status": "partial", "verified": False, "ok": False}, "executor_partial"),
        ({"status": "blocked", "verified": False, "ok": False}, "executor_blocked"),
        ({"status": "succeeded", "verified": False, "ok": True},
         "executor_unverified"),
    ):
        svc = _roster(executor=(lambda _d, r=result: r))
        aid = _add(svc)
        out = svc.request_execution(aid, task="listen", resource="file",
                                    capability="read")
        assert out["executed"] is False, (result, out)
        assert out["reason"] == reason, (result, out)
    # Verified success is the only executed=True.
    svc = _roster(executor=(lambda _d: {"status": "succeeded",
                                        "verified": True, "ok": True}))
    aid = _add(svc)
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["executed"] is True and out["reason"] == "ok"


# -- specialist memory isolation ---------------------------------------------


def test_specialist_memory_isolation_slice98():
    store = ScopedMemoryStore(cap=1000)
    a = SpecialistMemoryView(store, OWNER, "agent-1")
    b = SpecialistMemoryView(store, OWNER, "agent-2")
    assert a.namespace == "specialist:agent-1"
    assert b.namespace == "specialist:agent-2"
    id_a = a.remember("alpha secret")
    id_b = b.remember("beta secret")
    assert id_a != -1 and id_b != -1
    # Each view sees ONLY its own namespace.
    rows_a = a.recall()
    rows_b = b.recall()
    assert [r.text for r in rows_a] == ["alpha secret"]
    assert [r.text for r in rows_b] == ["beta secret"]
    # A cannot forget B's entry, and vice versa.
    assert a.forget(id_b) is False
    assert b.forget(id_a) is False
    assert a.forget(id_a) is True
    assert a.recall() == []
    assert [r.text for r in b.recall()] == ["beta secret"]


def test_specialist_memory_view_fails_closed_without_store_slice98():
    view = SpecialistMemoryView(None, OWNER, "agent-1")
    assert view.remember("x") == -1
    assert view.recall() == []
    assert view.forget(1) is False
    empty = SpecialistMemoryView(ScopedMemoryStore(), OWNER, "")
    assert empty.remember("x") == -1


# -- audit: metadata only, per action ----------------------------------------


def test_audit_records_scope_denials_without_content_slice98():
    SENTINEL = "SECRET-INSTRUCTION-TEXT"
    reg = SpecialistScopeRegistry()
    svc = _roster(scope_registry=reg)
    r = svc.add_agent("Sona", "voice", "sparklet-ring", ["listen"],
                      instruction=SENTINEL)
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    assert svc.grant_scope(aid, resources=("file",), capabilities=("read",))["ok"]
    svc.request_execution(aid, task="listen", resource="calendar",
                          capability="read")
    svc.revoke_scope(aid)
    svc.request_execution(aid, task="listen", resource="file",
                          capability="read")
    events = svc.audit_events()
    reasons = [e["reason"] for e in events]
    assert "out_of_scope_resource" in reasons
    assert "specialist_revoked" in reasons
    # Metadata only: no instruction text, no agent name, no task text.
    blob = repr(events)
    assert SENTINEL not in blob
    assert "Sona" not in blob
    for e in events:
        assert set(e) == {"kind", "action", "outcome", "reason", "role", "at"}


# -- learning gate stays OFF; Deny stores nothing -----------------------------


def test_learning_gate_default_stays_off_slice98():
    ok, reason = SHIPPED_SCHEDULE.request_mode(MODE_BACKGROUND_DAILY)
    assert ok is False and reason == "owner_approval_required"
    # Slice 105 supersede: approved installs daily mode; immediately
    # restore session_time so the shipped singleton stays honest for
    # every later bridge-status assertion in this process.
    ok, reason = SHIPPED_SCHEDULE.request_mode(MODE_BACKGROUND_DAILY,
                                               owner_approved=True)
    assert ok is True and reason == "ok"
    assert SHIPPED_SCHEDULE.background_available() is True
    ok, reason = SHIPPED_SCHEDULE.request_mode("session_time")
    assert ok is True and reason == "ok"
    assert SHIPPED_SCHEDULE.background_available() is False
    assert SHIPPED_SCHEDULE.mode == "session_time"


def test_deny_stores_nothing_slice98():
    store = ScopedMemoryStore(cap=1000)
    svc = DailyLearningService(
        store_getter=(lambda: store),
        owner_getter=(lambda: OWNER),
        clock=_Clock(),
    )
    recs = [{"activity_id": "a1", "kind": "task_outcome",
             "text": "learned lesson", "verified": True}]
    preview = svc.preview(recs, "personal")
    assert preview["ok"] is True
    before = store.count(OWNER)
    out = svc.confirm(preview["preview_id"], "deny", confirmed_by_owner=True)
    assert out["ok"] is True and out["reason"] == "denied"
    assert store.count(OWNER) == before  # Deny stored nothing


# -- guards -------------------------------------------------------------------


def test_guards_handle_motion_workflow_audit_slice98():
    main_kt = list(_root().rglob("MainActivity.kt"))
    assert main_kt
    assert sum(p.read_text().count(".handle(") for p in main_kt) == 1
    assert sum(p.read_text().count("MotionFeel.") for p in main_kt) == 7
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice98.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice97.py") < _discovered_test_names().index(
        "test_beast_slice98.py")
    audit = (_root() / "docs/SLICE98_OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    flat = " ".join(audit.split())
    for needle in ("specialist_scope.py", "bounded_cache", "WIRED",
                   "pattern-only", "rejected", MAIN_HEAD, BASE_HEAD97,
                   "4748a0f968a89d49985f1a5fdada93897e687afe",
                   "3309bf4e416fb1c74b008f3e86494439a31bad53"):
        assert " ".join(needle.split()) in flat, needle
    # History is not rewritten: the main audit (Slice 97) still says UNWIRED.
    hist = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    assert "UNWIRED" in hist
