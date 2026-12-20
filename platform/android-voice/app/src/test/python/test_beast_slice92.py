"""Slice 92 tests: multiagent executor contract hardening.

On top of slice 91 (872869c72a8625b8b9a8fcfe51ba2957df9648b6, parent
ae8940af8fb5a210d7e2b1b56432ad00c667daf6), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 1043 passed / 96
files baseline. Original Jumi code only: no upstream code integrated,
no new dependency, THIRD_PARTY_NOTICES.md byte-identical.

Intentional contract change (pre-92 behaviour was unconditional):
request_execution used to return executed=True / reason=ok for ANY
executor return value, including BLOCKED and NEEDS_CONFIRMATION.
Slice 92 returns executed=True ONLY on a verified success result
(Outcome/dict status succeeded/success/ok with no explicit
verified=False or ok=False, or a dict with both verified and ok
explicitly True). BLOCKED, NEEDS_CONFIRMATION, partial, refused,
failed, legacy unverified shapes (e.g. {"executed_by": ...} alone),
None/non-dict returns and executor exceptions all yield
executed=False with a fixed honest reason. The slice75/77 spy
executors now return the verified-success shape, which is exactly
the old-semantics expectation updated for the new contract.

Stub-vs-None decision: the bridge keeps executor=None. Evidence:
status_dict derives executor_wired from ``self._executor is not
None``; android_bridge._agent_roster_flat copies that flag, Kotlin
parses it into executorWired, and agent_status_line prints it.
Installing even an honest tool_unmapped stub would flip
executor_wired to true on every shipped surface and falsely claim
a wired specialist executor. So the contract is hardened and
spy-proven in the core, with no shipped executor installed.

Unchanged: fail-closed preflight (disabled / unassigned /
no-gateway / gateway-deny / microphone no_grant_pathway never call
the executor), no-executor executor_unavailable honesty,
metadata-only audit, no new tool handler, no per-agent execution
claim, no instruction-to-model wiring, no UI/picker work, no
principal/grant redesign. Not a device claim: device proof zero,
Jumi^2 loaded=False.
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

from jumi_runtime.agent_roster import AgentRosterService  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.security import Outcome, Status  # noqa: E402

OWNER = "jumi-a"
SENTINEL = "slice92-sentinel-instruction-9x"
SECRET_TEXT = "slice92-secret-boom-9x"
HEAD91 = "872869c72a8625b8b9a8fcfe51ba2957df9648b6"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


class _Clock:
    def __init__(self, t=2000.0):
        self.t = t

    def __call__(self):
        return self.t


class _Executor:
    """Recording executor returning a fixed shape (or raising)."""

    def __init__(self, result=None, raises=False):
        self.calls = []
        self.result = result
        self.raises = raises

    def __call__(self, descriptor):
        self.calls.append(descriptor)
        if self.raises:
            raise RuntimeError(SECRET_TEXT)
        return self.result


class _RevokedGateway:
    def check(self, *args, **kwargs):
        class Decision:
            allowed = False
            reason_code = "revoked"
        return Decision()


def _service(executor, gateway="real", instruction=""):
    gw = PermissionGateway(OWNER) if gateway == "real" else gateway
    svc = AgentRosterService(
        gateway_getter=(lambda: gw),
        owner_getter=lambda: OWNER,
        clock=_Clock(),
        executor=executor,
    )
    r = svc.add_agent("Sona", "voice", "sparklet-ring",
                      ["listen", "speak"], instruction=instruction)
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    return svc, aid


def _run(executor, **kw):
    svc, aid = _service(executor, **kw)
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read", resource_id="proj-file")
    return svc, out


# -- verified success only ----------------------------------------------------


def test_verified_success_dict_executes_slice92():
    ex = _Executor({"status": "succeeded", "verified": True, "ok": True,
                    "executed_by": "main_jumi"})
    _svc, out = _run(ex)
    assert out["allowed"] is True and out["executed"] is True
    assert out["reason"] == "ok"
    assert out["specialist_executes"] is False
    assert out["gate_required"] is True
    assert len(ex.calls) == 1


def test_verified_plus_ok_dict_without_status_executes_slice92():
    ex = _Executor({"verified": True, "ok": True})
    _svc, out = _run(ex)
    assert out["executed"] is True and out["reason"] == "ok"


def test_outcome_succeeded_object_executes_slice92():
    ex = _Executor(Outcome(Status.SUCCEEDED, "done"))
    _svc, out = _run(ex)
    assert out["executed"] is True and out["reason"] == "ok"


def test_legacy_unverified_shape_no_longer_executes_slice92():
    # Pre-92 this {"executed_by": ...} shape returned executed=True.
    ex = _Executor({"executed_by": "main_jumi"})
    _svc, out = _run(ex)
    assert out["allowed"] is True
    assert out["executed"] is False
    assert out["reason"] == "executor_unverified"
    assert len(ex.calls) == 1


# -- failure-shaped results never execute -------------------------------------


def test_blocked_and_needs_confirmation_never_execute_slice92():
    cases = [
        ({"status": "blocked"}, "executor_blocked"),
        ({"status": "needs_confirmation"}, "executor_needs_confirmation"),
        (Outcome(Status.BLOCKED, "tool_denied_by_policy"), "executor_blocked"),
        (Outcome(Status.NEEDS_CONFIRMATION, "approval_required"),
         "executor_needs_confirmation"),
    ]
    for result, reason in cases:
        ex = _Executor(result)
        _svc, out = _run(ex)
        assert out["allowed"] is True, (result, out)
        assert out["executed"] is False, (result, out)
        assert out["reason"] == reason, (result, out)
        assert out["result"] is result
        assert len(ex.calls) == 1


def test_failed_partial_refused_and_unmapped_never_execute_slice92():
    cases = [
        ({"status": "failed"}, "executor_failed"),
        ({"ok": False}, "executor_failed"),
        ({"status": "partial"}, "executor_partial"),
        (Outcome(Status.PARTIAL, "half"), "executor_partial"),
        ({"status": "refused"}, "executor_refused"),
        ({"status": "tool_unmapped"}, "tool_unmapped"),
        ({"status": "mystery-state"}, "executor_unverified"),
    ]
    for result, reason in cases:
        ex = _Executor(result)
        _svc, out = _run(ex)
        assert out["executed"] is False and out["reason"] == reason, (result, out)


def test_unverified_and_contradictory_results_never_execute_slice92():
    cases = [
        None,
        {},
        "done",
        42,
        {"status": "succeeded", "verified": False},
        {"status": "succeeded", "ok": False},
        {"verified": True},          # verified alone is not enough
        {"ok": True},                # ok alone is not enough
        # (blocked-with-verified-flags is covered above: status wins,
        # yielding executor_blocked, never executed)
    ]
    for result in cases:
        ex = _Executor(result)
        _svc, out = _run(ex)
        assert out["executed"] is False, (result, out)
        assert out["reason"] == "executor_unverified", (result, out)


def test_executor_exception_fails_closed_without_leak_slice92():
    ex = _Executor(raises=True)
    svc, out = _run(ex, instruction=SENTINEL)
    assert out["allowed"] is True
    assert out["executed"] is False
    assert out["reason"] == "executor_error"
    assert out["result"] is None
    blob = repr(out) + repr(svc.audit_events())
    assert SECRET_TEXT not in blob
    assert SENTINEL not in repr(svc.audit_events())


# -- fail-closed preflight: executor never called ------------------------------


def test_preflight_denials_never_call_executor_slice92():
    ex = _Executor({"status": "succeeded", "verified": True, "ok": True})
    svc, aid = _service(ex)
    # Disabled specialist.
    assert svc.set_enabled(aid, False)["ok"]
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["reason"] == "specialist_disabled" and out["executed"] is False
    assert ex.calls == []
    # Re-enable, then unassigned task.
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    out = svc.request_execution(aid, task="read-file", resource="file",
                                capability="read")
    assert out["reason"] == "task_not_assigned"
    # Unknown agent.
    out = svc.request_execution("agent-99", task="listen", resource="file")
    assert out["reason"] == "agent_not_found"
    # Microphone: no grant pathway even for the local owner.
    out = svc.request_execution(aid, task="listen", resource="microphone",
                                capability="read")
    assert out["allowed"] is False and out["reason"] == "no_grant_pathway"
    assert ex.calls == []


def test_gateway_denied_and_no_gateway_never_call_executor_slice92():
    ex = _Executor({"status": "succeeded", "verified": True, "ok": True})
    _svc, aid = _service(ex, gateway=_RevokedGateway())
    out = _svc.request_execution(aid, task="listen", resource="file",
                                 capability="read")
    assert out["allowed"] is False and out["reason"] == "revoked"
    assert ex.calls == []

    ex2 = _Executor({"status": "succeeded", "verified": True, "ok": True})
    svc2, aid2 = _service(ex2, gateway=None)
    out = svc2.request_execution(aid2, task="listen", resource="file",
                                 capability="read")
    assert out["reason"] == "no_gateway"
    assert ex2.calls == []


# -- no-executor honesty preserved (stub-vs-None decision) --------------------


def test_no_executor_still_unavailable_and_unwired_slice92():
    svc, aid = _service(None, instruction=SENTINEL)
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["allowed"] is True
    assert out["executed"] is False
    assert out["reason"] == "executor_unavailable"
    assert svc.status_dict()["executor_wired"] is False
    # Shipped surfaces that would flip if a stub were installed:
    bridge = (_runtime() / "android_bridge.py").read_text()
    # Slice 94 supersedes the slice-92 shipped executor=None choice
    # with EXPLICIT host wiring (owner decision); the constructor
    # default semantics proven above (executor=None -> unavailable)
    # are unchanged.
    assert "executor=SpecialistExecutor(orchestrator_getter=_roster_orchestrator)" in bridge
    assert '"executor_wired": bool(status.get("executor_wired"))' in bridge
    strings = (_root() /
               "platform/android-voice/app/src/main/res/values/strings.xml").read_text()
    assert "Specialist executor wired:" in strings
    core_bridge = list(_root().rglob("JumiCoreBridge.kt"))
    assert core_bridge
    assert "val executorWired: Boolean = false" in core_bridge[0].read_text()


# -- audit stays metadata-only --------------------------------------------------


def test_audit_metadata_only_across_outcomes_slice92():
    for result in ({"status": "succeeded", "verified": True, "ok": True},
                   {"status": "blocked"},
                   {"executed_by": "main_jumi"}):
        ex = _Executor(result)
        svc, out = _run(ex, instruction=SENTINEL)
        assert out["descriptor"]["instruction"] == SENTINEL
        blob = repr(svc.audit_events())
        assert SENTINEL not in blob
        assert "Sona" not in blob
        assert "listen" not in blob


# -- standing guards ------------------------------------------------------------


def test_guards_notices_handle_and_audit_section_slice92():
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    main_kt = list(_root().rglob("MainActivity.kt"))
    assert main_kt
    assert sum(p.read_text().count(".handle(") for p in main_kt) == 1
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice92.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice91.py") < _discovered_test_names().index("test_beast_slice92.py")
    roster_src = (_runtime() / "agent_roster.py").read_text()
    assert "Per-agent independent execution is still NOT backed" in roster_src
    assert '"reason": "executor_unavailable"' in roster_src
    assert "executed=True" in roster_src  # contract documented in docstring
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    section = audit[audit.rindex("## Slice 92"):]
    for needle in ("executor_blocked", "executor_needs_confirmation",
                   "executor_unverified", "executor_error",
                   "executor=None", "executor_wired", "NONE integrated",
                   HEAD91, MAIN_HEAD):
        assert needle in section, needle
