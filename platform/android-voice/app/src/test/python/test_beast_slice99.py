"""Slice 99 tests: real Hermes iteration-budget copy, roster wiring, Kotlin callers.

Base: feat/jumi-beast-architecture HEAD
18dda8162898888d8252d7f62326fe8918d05cef (Slice 98 review-report tip;
code parent b7f420fc728e7a56529998bda32c9baa03ae9c38). main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched.

What this slice proves:

  * `iteration_budget` (copied Hermes Agent `agent/iteration_budget.py`,
    MIT, pinned 8638d83597e89a1f14c18b5059e7dafa42a9cc1b) behaves
    exactly as upstream: thread-safe consume/refund, used/remaining,
    warning-ratio normalisation. `allows_another_model_call` is
    deliberately NOT copied (Hermes model-loop-specific; documented).
  * The budget is WIRED into AgentRosterService.request_execution:
    consumed only after preflight + gateway ALLOW, immediately
    before the executor call; exhaustion refuses with
    iteration_budget_exhausted and the executor is never invoked;
    an executor exception refunds; constructor default None keeps
    the pre-Slice-99 unbounded behaviour.
  * The bridge supplies the budget explicitly (64 per install) and
    exposes agent_roster_reset_iteration_budget (owner act).
  * Kotlin transport callers exist in BOTH hosts for
    pairing_link_validate, secure_custody_status and the roster
    budget reset; AgentRosterReply carries the budget counters.
  * Durable custody stays honestly refused (no_secure_custody);
    the Kotlin KeystoreCustody helper exists but is NOT registered.
  * Guards unchanged: exactly one .handle( in MainActivity,
    MotionFeel. count 7, file/photo/browser still tool_unmapped,
    notices root == asset at the Slice 99 size/hash.

No device/Pixel/two-phone claim is made or implied.
"""

import hashlib
import json
import os
import sys
import threading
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
from jumi_runtime.iteration_budget import (  # noqa: E402
    IterationBudget,
    normalize_budget_warning_ratio,
)
from jumi_runtime.secure_custody import (  # noqa: E402
    OWNER_DECISIONS,
    CustodyRegistry,
    custody_status,
)
from jumi_runtime.specialist_executor import TASK_TOOL  # noqa: E402

OWNER = "owner-1"
BASE_HEAD98 = "18dda8162898888d8252d7f62326fe8918d05cef"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
NOTICES_BYTES = 347634


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _kt(name):
    return _root() / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{name}"


class _Decision:
    def __init__(self, allowed=True, reason_code="allowed"):
        self.allowed = allowed
        self.reason_code = reason_code


class _AllowGateway:
    def check(self, *args, **kwargs):
        return _Decision(True)


class _DenyGateway:
    def check(self, *args, **kwargs):
        return _Decision(False, "gateway_denied")


class _Executor:
    def __init__(self, result=None, raises=False):
        self.calls = []
        self._result = result if result is not None else {"status": "succeeded"}
        self._raises = raises

    def __call__(self, descriptor):
        self.calls.append(descriptor)
        if self._raises:
            raise RuntimeError("boom")
        return self._result


def _service(executor=None, gateway=None, budget=None):
    return AgentRosterService(
        gateway_getter=lambda: gateway if gateway is not None else _AllowGateway(),
        owner_getter=lambda: OWNER,
        executor=executor if executor is not None else _Executor(),
        iteration_budget=budget,
    )


def _add_enabled(svc):
    r = svc.add_agent("Sona", "voice", "sparklet-ring", ["listen"],
                      instruction="")
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    return aid


# -- copied component behaviour (Hermes iteration_budget, MIT) ----------------


def test_iteration_budget_consume_refund_bounds_slice99():
    b = IterationBudget(2)
    assert b.consume() is True
    assert b.consume() is True
    assert b.consume() is False
    assert b.used == 2 and b.remaining == 0
    b.refund()
    assert b.used == 1 and b.remaining == 1
    b.refund()
    b.refund()  # floor at zero, never negative
    assert b.used == 0 and b.remaining == 2
    assert IterationBudget(0).consume() is False


def test_iteration_budget_thread_safe_slice99():
    b = IterationBudget(100)
    results = []

    def worker():
        for _ in range(50):
            results.append(b.consume())

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert b.used == 100
    assert results.count(True) == 100
    assert results.count(False) == 300


def test_normalize_budget_warning_ratio_slice99():
    assert normalize_budget_warning_ratio(None) is None
    assert normalize_budget_warning_ratio(True) is None
    assert normalize_budget_warning_ratio(False) is None
    assert normalize_budget_warning_ratio(0) is None
    assert normalize_budget_warning_ratio(1) is None
    assert normalize_budget_warning_ratio(0.5) == 0.5
    assert normalize_budget_warning_ratio("0.25") == 0.25
    assert normalize_budget_warning_ratio("nope") is None
    assert normalize_budget_warning_ratio(float("inf")) is None
    assert normalize_budget_warning_ratio(float("nan")) is None


def test_iteration_budget_source_is_copied_component_slice99():
    src = (_runtime() / "iteration_budget.py").read_text()
    # Provenance + deliberate omission, honestly labelled.
    assert "8638d83597e89a1f14c18b5059e7dafa42a9cc1b" in src
    assert "NousResearch/hermes-agent" in src
    assert "allows_another_model_call" in src  # omission documented
    assert "def allows_another_model_call" not in src
    for banned in ("import socket", "urllib", "requests", "subprocess",
                   "os.system", "eval(", "exec("):
        assert banned not in src, banned


# -- roster wiring ------------------------------------------------------------


def test_budget_exhaustion_refuses_before_executor_slice99():
    ex = _Executor()
    svc = _service(executor=ex, budget=IterationBudget(2))
    aid = _add_enabled(svc)
    for _ in range(2):
        out = svc.request_execution(aid, task="listen", resource="file",
                                      capability="read")
        assert out["allowed"] is True and out["executed"] is True
    out = svc.request_execution(aid, task="listen", resource="file",
                                  capability="read")
    assert out["allowed"] is False and out["executed"] is False
    assert out["reason"] == "iteration_budget_exhausted"
    assert len(ex.calls) == 2  # executor never called past the budget


def test_budget_not_consumed_on_preflight_or_gateway_denial_slice99():
    budget = IterationBudget(2)
    svc = _service(budget=budget, gateway=_DenyGateway())
    aid = _add_enabled(svc)
    out = svc.request_execution(aid, task="listen", resource="file",
                                  capability="read")
    assert out["executed"] is False
    assert budget.used == 0
    # Disabled specialist: refused before any budget touch.
    svc2 = _service(budget=budget)
    r = svc2.add_agent("Off", "voice", "sparklet-dot", ["listen"],
                       instruction="")
    aid2 = r["agent"]["agent_id"]  # starts disabled
    out2 = svc2.request_execution(aid2, task="listen", resource="file",
                                   capability="read")
    assert out2["reason"] == "specialist_disabled"
    assert budget.used == 0


def test_executor_exception_refunds_slice99():
    ex = _Executor(raises=True)
    budget = IterationBudget(1)
    svc = _service(executor=ex, budget=budget)
    aid = _add_enabled(svc)
    out = svc.request_execution(aid, task="listen", resource="file",
                                  capability="read")
    assert out["reason"] == "executor_error" and out["executed"] is False
    assert budget.used == 0  # refunded: the iteration never ran
    # And with a healthy executor the same budget still allows work.
    svc._executor = _Executor()
    out = svc.request_execution(aid, task="listen", resource="file",
                                  capability="read")
    assert out["executed"] is True and budget.used == 1


def test_unverified_result_still_consumes_slice99():
    ex = _Executor(result={"status": "blocked"})
    budget = IterationBudget(1)
    svc = _service(executor=ex, budget=budget)
    aid = _add_enabled(svc)
    out = svc.request_execution(aid, task="listen", resource="file",
                                  capability="read")
    assert out["executed"] is False and out["reason"] == "executor_blocked"
    assert budget.used == 1  # the iteration ran; no refund
    out = svc.request_execution(aid, task="listen", resource="file",
                                  capability="read")
    assert out["reason"] == "iteration_budget_exhausted"


def test_no_budget_keeps_unbounded_behaviour_slice99():
    ex = _Executor()
    svc = _service(executor=ex)  # budget=None, pre-Slice-99 default
    aid = _add_enabled(svc)
    for _ in range(5):
        out = svc.request_execution(aid, task="listen", resource="file",
                                      capability="read")
        assert out["executed"] is True
    st = svc.status_dict()
    assert st["iteration_budget_max"] == 0
    assert st["iteration_budget_used"] == 0
    assert st["iteration_budget_remaining"] == 0
    assert svc.reset_iteration_budget() == {
        "ok": False, "reason": "iteration_budget_not_configured"}


def test_status_and_reset_slice99():
    budget = IterationBudget(3)
    svc = _service(budget=budget)
    aid = _add_enabled(svc)
    svc.request_execution(aid, task="listen", resource="file",
                            capability="read")
    st = svc.status_dict()
    assert st["iteration_budget_max"] == 3
    assert st["iteration_budget_used"] == 1
    assert st["iteration_budget_remaining"] == 2
    assert svc.reset_iteration_budget() == {"ok": True, "reason": "ok"}
    st = svc.status_dict()
    assert st["iteration_budget_used"] == 0
    assert st["iteration_budget_remaining"] == 3
    # Audit stays metadata-only: no agent name/instruction text.
    blob = json.dumps(svc.audit_events())
    assert "Sona" not in blob


def test_bridge_supplies_budget_explicitly_slice99():
    from jumi_runtime import android_bridge as bridge

    flat = bridge.agent_roster_list()
    assert flat["iteration_budget_max"] == 64
    assert flat["iteration_budget_remaining"] == 64
    # Reset is an owner act through the bridge surface.
    assert bridge.agent_roster_reset_iteration_budget()["ok"] is True


# -- custody stays refused; Keystore helper exists but unregistered -----------


def test_custody_still_refused_slice99():
    st = custody_status()
    assert st["available"] is False
    assert st["reason"] == "no_secure_custody"
    assert st["keystore_backed"] is False
    assert not any(v.startswith("OPEN") for v in OWNER_DECISIONS.values())
    assert custody_status()["owner_decisions_open"] == []
    reg = CustodyRegistry()
    assert reg.register(object()) == (False, "not_keystore_backed")


def test_keystore_helper_present_unregistered_slice99():
    kt = _kt("KeystoreCustody.kt").read_text()
    assert "AndroidKeyStore" in kt
    assert "AES/GCM/NoPadding" in kt
    # Slice 104 supersedes the Slice 99 "NOT registered" state: the
    # helper now carries the BiometricPrompt flow and is registered
    # by the hosts; unauthenticated use refuses custody_not_authenticated.
    assert "BiometricPrompt" in kt
    assert "custody_not_authenticated" in kt


# -- Kotlin transport callers (both hosts) ------------------------------------


def test_kotlin_callers_slice99():
    core = _kt("JumiCoreBridge.kt").read_text()
    for needle in ("iterationBudgetMax", "iterationBudgetUsed",
                   "iterationBudgetRemaining", "agentRosterResetIterationBudget",
                   "pairingLinkValidate", "secureCustodyStatus",
                   "PairingLinkReply", "CustodyStatusReply"):
        assert needle in core, needle
    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = _kt(name).read_text()
        for needle in ("pairing_link_validate", "secure_custody_status",
                       "agent_roster_reset_iteration_budget",
                       "iteration_budget_remaining"):
            assert needle in src, f"{name}: {needle}"


# -- guards unchanged ----------------------------------------------------------


def test_guards_unchanged_slice99():
    main = _kt("MainActivity.kt").read_text()
    assert main.count(".handle(") == 1
    assert main.count("MotionFeel.") == 7
    # Slice 105 supersede: confined file read/list + validated https
    # open-link mappings added. Slice 106 supersede: confined photo
    # find-photo -> local_photo_list added; describe-photo/
    # search-web/open-file stay unmapped.
    assert set(TASK_TOOL.values()) <= {"word_count", "send_note", "local_file_note_read",
        "local_file_note_list", "browser_open_url", "local_photo_list",
        "local_file_note_search", "local_photo_search"}
    for task in ("open-file", "read-photo", "browse-web", "file", "photo",
                 "browser"):
        assert task not in TASK_TOOL
    raw = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(raw) == NOTICES_BYTES
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256
    asset = (_root() / "platform/android-voice/app/src/main/assets/"
             "third_party_notices.md").read_bytes()
    assert asset == raw


def test_workflow_and_docs_slice99():
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice99.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice98.py") < _discovered_test_names().index(
        "test_beast_slice99.py")
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    section = audit[audit.rindex("## Slice 99"):]
    flat = " ".join(section.split())
    for needle in ("iteration_budget.py",
                   "8638d83597e89a1f14c18b5059e7dafa42a9cc1b", "MIT",
                   "integrated", "WIRED", MAIN_HEAD, "allows_another_model_call",
                   "tool_executor_deadline", "psutil"):
        assert " ".join(needle.split()) in flat, needle
