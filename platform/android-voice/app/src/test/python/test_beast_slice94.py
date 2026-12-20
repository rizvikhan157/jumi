"""Slice 94 tests: explicit specialist-executor wiring (owner decision).

On top of slice 93 fix (7d7f2d69b0089bfb3b6357d8cca0ccbedfbd6710,
CI 49865566461 attempt 1 4/4; 1069 passed / 98 files baseline),
feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Owner tap
verbatim: "Explicit wiring Slice 94 banao" (17 Dec 2026 Asia/Dhaka).

Design proven here: android_bridge EXPLICITLY supplies
specialist_executor.SpecialistExecutor when constructing the roster
service; AgentRosterService's constructor default stays
executor=None = nothing runs (no auto-wire inversion).
executor_wired is true only because the host truly wired it.
Allowlisted voice/memory/chat text tasks run only through the one
existing Orchestrator.execute_verified path (manifest -> default-
deny gateway -> allowlisted handler -> independent verifier) under
unchanged slice-92 semantics: executed=True only on verified
success; partial/BLOCKED/NEEDS_CONFIRMATION/failure/exception/
missing-key all yield executed=False with fixed honest tokens and
no verbatim outcome-reason echo. File/photo/browser tasks remain
unavailable (tool_unmapped). send_note stays CONFIRM ->
needs_confirmation, never auto-confirmed. Books-absent installs
fail closed (no RAM-default Orchestrator).

Adapted-original provenance: original Jumi-native code after
read-only review of an external proposal patch (sha256
cb5463a78339212c1945cc4a06651dd7cea40177e6c5e3180450f5d20189406,
stale base ff4f6648245a7c3e5f7d5fe03f0b67c9b517bdf2, rejected
as-is). Upstream NONE integrated, no new dependency,
THIRD_PARTY_NOTICES.md byte-identical. Owner process preserved:
"banaba bolte age code dekhe then ki change kora lage kore then
add korbe numi te".

Unchanged invariants: default-deny gateway sole authority,
fail-closed preflight (executor spy/orchestrator never called on
denials), metadata-only audit, DENY never widened, Personal never
widened, Shared never silent, learning session_time only, exactly
one .handle(, MotionFeel count 7. No device/Pixel claim;
per-agent independent execution (own principal) still NOT backed.
"""

import hashlib
import inspect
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

from jumi_runtime.agent_roster import AgentRosterService  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.security import Outcome, Status  # noqa: E402
from jumi_runtime.shared_books import make_shared_books  # noqa: E402
from jumi_runtime.specialist_executor import (  # noqa: E402
    ROLE_TOOLS,
    TASK_TOOL,
    SpecialistExecutor,
    default_orchestrator,
)

OWNER = "jumi-a"
SECRET_DETAIL = "verifier_failed_detail_xyz_94"
SENTINEL = "slice94-sentinel-instruction"
HEAD93 = "7d7f2d69b0089bfb3b6357d8cca0ccbedfbd6710"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
PATCH_SHA256 = "cb5463a78339212c1945cc4a06651dd7cea40177e6c5e3180450f5d20189406"
NOTICES_SHA256 = "217e7225e676ba7c06544f6471a9ff58f8d227400c13b8b98cb4a4ae2ba689e1"
NOTICES_BYTES = 336336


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


class _FakeOrchestrator:
    """Records execute_verified calls; returns/raises a fixed outcome."""

    def __init__(self, outcome=None, raises=False):
        self.calls = []
        self.outcome = outcome
        self.raises = raises

    def execute_verified(self, tool, args):
        self.calls.append((tool, dict(args)))
        if self.raises:
            raise RuntimeError(SECRET_DETAIL)
        return self.outcome


class _RevokedGateway:
    def check(self, *args, **kwargs):
        class Decision:
            allowed = False
            reason_code = "revoked"
        return Decision()


def _service(executor, gateway="real", role="voice", tasks=("listen",),
             instruction="one two three", name="Sona"):
    gw = PermissionGateway(OWNER) if gateway == "real" else gateway
    svc = AgentRosterService(
        gateway_getter=(lambda: gw),
        owner_getter=lambda: OWNER,
        clock=_Clock(),
        executor=executor,
    )
    r = svc.add_agent(name, role, "sparklet-ring", list(tasks),
                      instruction=instruction)
    assert r["ok"], r
    aid = r["agent"]["agent_id"]
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    return svc, aid


def _descriptor(role="voice", task="listen", instruction="one two"):
    return {"agent_id": "agent-1", "name": "Sona", "role": role,
            "task": task, "instruction": instruction, "resource": "file",
            "capability": "read", "executor": "main_jumi",
            "gate_required": True}


# -- allowlist mapping at the executor boundary --------------------------------


def test_allowlist_maps_tasks_and_refuses_unmapped_slice94():
    fake = _FakeOrchestrator(Outcome(Status.SUCCEEDED, "done"))
    ex = SpecialistExecutor(orchestrator=fake)
    out = ex(_descriptor())
    assert out == {"status": "succeeded", "verified": True, "ok": True,
                   "reason": "ok", "tool": "word_count"}
    assert fake.calls == [("word_count", {"text": "one two"})]
    # memory remember maps to send_note (gated path, fake succeeds here).
    out = ex(_descriptor(role="memory", task="remember"))
    assert out["tool"] == "send_note" and out["status"] == "succeeded"

    # Slice 105 supersede: read-file/organize-files now map to the
    # confined note tools (fake proves mapping + args below); they
    # were unmapped in Slice 94. Slice 106 supersede: photo
    # find-photo now maps to the confined photo metadata tools.
    # open-link without a url field, describe-photo and
    # search-web stay honestly unmapped.
    out = ex(_descriptor(role="file", task="read-file", instruction="a.txt"))
    assert out["tool"] == "local_file_note_read" and out["status"] == "succeeded", out
    assert fake.calls[-1] == ("local_file_note_read", {"filename": "a.txt"})
    out = ex(_descriptor(role="file", task="organize-files"))
    assert out["tool"] == "local_file_note_list" and out["status"] == "succeeded", out
    assert fake.calls[-1] == ("local_file_note_list", {})
    out = ex({"role": "browser", "task": "open-link", "instruction": "x",
              "url": "https://example.com/"})
    assert out["tool"] == "browser_open_url" and out["status"] == "succeeded", out
    assert fake.calls[-1] == ("browser_open_url", {"url": "https://example.com/"})
    # Slice 106 supersede: find-photo lists the confined folder,
    # or reports metadata for one named confined photo.
    out = ex(_descriptor(role="photo", task="find-photo", instruction="one two"))
    assert out["tool"] == "local_photo_list" and out["status"] == "succeeded", out
    assert fake.calls[-1] == ("local_photo_list", {})
    out = ex(_descriptor(role="photo", task="find-photo", instruction="cat.jpg"))
    assert out["tool"] == "local_photo_info" and out["status"] == "succeeded", out
    assert fake.calls[-1] == ("local_photo_info", {"filename": "cat.jpg"})
    calls_before = list(fake.calls)
    for desc in (
        _descriptor(role="photo", task="describe-photo"),
        _descriptor(role="browser", task="search-web"),
        _descriptor(role="browser", task="open-link"),
        _descriptor(role="voice", task="remember"),   # role mismatch
        _descriptor(role="voice", task="fly-to-moon"),  # unknown task
        _descriptor(instruction=""),                  # no mapped text
        _descriptor(instruction="   "),
        "not-a-dict",
        {},
    ):
        out = ex(desc)
        assert out["status"] == "tool_unmapped", (desc, out)
        assert out["verified"] is False and out["ok"] is False
        assert out["reason"] in ("tool_unmapped", "executor_unavailable")
    assert fake.calls == calls_before  # orchestrator never approached
    # Slice 105 supersede: file/browser roles now reach their one gated
    # tool each. Slice 106 supersede: photo reaches the confined
    # metadata tools (list + info); no library/vision tool is faked.
    assert ROLE_TOOLS["file"] == frozenset({"local_file_note_read", "local_file_note_list", "local_file_note_search"})
    assert ROLE_TOOLS["photo"] == frozenset({"local_photo_list", "local_photo_info", "local_photo_search"})
    # Slice 108 supersede: owner-configured search joins the role.
    assert ROLE_TOOLS["browser"] == frozenset(
        {"browser_open_url", "browser_search_web"})
    assert TASK_TOOL["listen"] == "word_count"


# -- slice-92 semantics through the wired executor ------------------------------


def test_verified_success_only_executes_slice94():
    fake = _FakeOrchestrator(Outcome(Status.SUCCEEDED, "done"))
    svc, aid = _service(SpecialistExecutor(orchestrator=fake))
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["allowed"] is True and out["executed"] is True
    assert out["reason"] == "ok"
    assert out["specialist_executes"] is False
    assert svc.status_dict()["executor_wired"] is True
    assert fake.calls == [("word_count", {"text": "one two three"})]


def test_real_orchestrator_word_count_executes_slice94():
    svc, aid = _service(
        SpecialistExecutor(orchestrator=Orchestrator(owner=OWNER)))
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["allowed"] is True and out["executed"] is True, out
    assert out["reason"] == "ok"


def test_partial_blocked_confirm_and_failures_fixed_tokens_slice94():
    cases = [
        (Status.PARTIAL, "executor_partial"),
        (Status.BLOCKED, "executor_blocked"),
        (Status.NEEDS_CONFIRMATION, "executor_needs_confirmation"),
        (Status.FAILED, "executor_failed"),
        (Status.REFUSED, "executor_refused"),
        (Status.UNKNOWN, "executor_unverified"),
    ]
    for status, reason in cases:
        fake = _FakeOrchestrator(Outcome(status, SECRET_DETAIL))
        svc, aid = _service(SpecialistExecutor(orchestrator=fake),
                            instruction=SENTINEL)
        out = svc.request_execution(aid, task="listen", resource="file",
                                    capability="read")
        assert out["allowed"] is True, (status, out)
        assert out["executed"] is False, (status, out)
        assert out["reason"] == reason, (status, out)
        # No verbatim outcome-reason echo anywhere in the result/audit.
        assert SECRET_DETAIL not in repr(out)
        assert SECRET_DETAIL not in repr(svc.audit_events())
        assert SENTINEL not in repr(svc.audit_events())


def test_send_note_confirm_never_auto_executes_slice94():
    # Real gated path: send_note is CONFIRM policy; without an owner
    # session allow execute_verified returns needs_confirmation.
    svc, aid = _service(
        SpecialistExecutor(orchestrator=Orchestrator(owner=OWNER)),
        role="memory", tasks=("remember",), instruction="buy milk")
    out = svc.request_execution(aid, task="remember", resource="file",
                                capability="read")
    assert out["allowed"] is True
    assert out["executed"] is False
    assert out["reason"] == "executor_needs_confirmation"
    assert out["result"]["tool"] == "send_note"


def test_orchestrator_exception_and_missing_key_never_execute_slice94():
    fake = _FakeOrchestrator(raises=True)
    svc, aid = _service(SpecialistExecutor(orchestrator=fake),
                        instruction=SENTINEL)
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["executed"] is False
    assert out["reason"] == "executor_failed"  # executor fixed token
    assert SECRET_DETAIL not in repr(out)
    assert SECRET_DETAIL not in repr(svc.audit_events())

    # Legacy / missing-key shapes from a hand executor (slice-92 contract).
    for result, reason in (
        ({"executed_by": "main_jumi"}, "executor_unverified"),
        (None, "executor_unverified"),
        ({}, "executor_unverified"),
    ):
        svc2, aid2 = _service(lambda _d, r=result: r)
        out2 = svc2.request_execution(aid2, task="listen", resource="file",
                                      capability="read")
        assert out2["executed"] is False and out2["reason"] == reason, out2

    def _boom(_descriptor):
        raise RuntimeError(SECRET_DETAIL)

    svc3, aid3 = _service(_boom)
    out3 = svc3.request_execution(aid3, task="listen", resource="file",
                                  capability="read")
    assert out3["executed"] is False and out3["reason"] == "executor_error"
    assert SECRET_DETAIL not in repr(out3)


# -- preflight: orchestrator/executor never reached on denials -------------------


def test_preflight_denials_never_reach_orchestrator_slice94():
    fake = _FakeOrchestrator(Outcome(Status.SUCCEEDED, "done"))
    svc, aid = _service(SpecialistExecutor(orchestrator=fake))
    assert svc.set_enabled(aid, False)["ok"]
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["reason"] == "specialist_disabled" and out["executed"] is False
    assert svc.set_enabled(aid, True, confirmed_by_owner=True)["ok"]
    out = svc.request_execution(aid, task="speak", resource="file",
                                capability="read")
    assert out["reason"] == "task_not_assigned"
    out = svc.request_execution("agent-99", task="listen", resource="file")
    assert out["reason"] == "agent_not_found"
    out = svc.request_execution(aid, task="listen",
                                resource="microphone", capability="read")
    assert out["allowed"] is False and out["reason"] == "no_grant_pathway"
    assert fake.calls == []

    fake2 = _FakeOrchestrator(Outcome(Status.SUCCEEDED, "done"))
    svc2, aid2 = _service(SpecialistExecutor(orchestrator=fake2),
                          gateway=_RevokedGateway())
    out = svc2.request_execution(aid2, task="listen", resource="file",
                                 capability="read")
    assert out["allowed"] is False and out["reason"] == "revoked"
    assert fake2.calls == []

    fake3 = _FakeOrchestrator(Outcome(Status.SUCCEEDED, "done"))
    svc3, aid3 = _service(SpecialistExecutor(orchestrator=fake3),
                          gateway=None)
    out = svc3.request_execution(aid3, task="listen", resource="file",
                                 capability="read")
    assert out["reason"] == "no_gateway"
    assert fake3.calls == []


# -- constructor default vs explicit host wiring ----------------------------------


def test_constructor_none_default_still_no_run_slice94():
    sig = inspect.signature(AgentRosterService.__init__)
    assert sig.parameters["executor"].default is None
    svc, aid = _service(None, instruction=SENTINEL)
    assert svc.status_dict()["executor_wired"] is False
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["allowed"] is True and out["executed"] is False
    assert out["reason"] == "executor_unavailable"


def test_explicit_bridge_wiring_source_slice94():
    bridge = (_runtime() / "android_bridge.py").read_text()
    assert "executor=SpecialistExecutor(orchestrator_getter=_roster_orchestrator)" in bridge
    assert "def _roster_orchestrator" in bridge
    assert "default_orchestrator(" in bridge
    assert '"executor_wired": bool(status.get("executor_wired"))' in bridge
    # The shipped bridge service is built through the wiring helper.
    assert "def _new_roster_service" in bridge


# -- books-installed guard ----------------------------------------------------------


def test_books_absent_guard_fail_closed_slice94():
    assert default_orchestrator() is None
    assert default_orchestrator(scoped_memory=object()) is None
    assert default_orchestrator(network_ledger=object(),
                                shared_project_flow=object()) is None
    scoped, ledger, flow = make_shared_books()
    orch = default_orchestrator(scoped_memory=scoped,
                                network_ledger=ledger,
                                shared_project_flow=flow)
    assert isinstance(orch, Orchestrator)
    # Executor with getter returning None (books absent at host).
    direct = SpecialistExecutor(orchestrator_getter=lambda: None)(_descriptor())
    assert direct["status"] == "tool_unmapped"
    assert direct["reason"] == "executor_unavailable"
    svc, aid = _service(SpecialistExecutor(orchestrator_getter=lambda: None))
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["allowed"] is True and out["executed"] is False
    assert out["reason"] == "tool_unmapped"


# -- bridge end-to-end over installed books ------------------------------------------


def test_bridge_configured_books_execute_allowlisted_slice94():
    from jumi_runtime import android_bridge

    def _reset():
        android_bridge.reset()
        android_bridge.set_model(None)
        android_bridge._AGENT = None
        android_bridge.close_storage()
        android_bridge._OWNER = "local"
        android_bridge._PERMISSION_GATEWAY = PermissionGateway("local")

    _reset()
    try:
        # Books absent: host-wired but honestly unavailable.
        assert android_bridge._AGENT_ROSTER.status_dict()["executor_wired"] is True
        with tempfile.TemporaryDirectory() as td:
            db = str(Path(td) / "books.db")
            assert android_bridge.configure_storage(
                owner="local", shared_books_path=db) is True
            added = android_bridge.agent_roster_add(
                "Sona94", "voice", "sparklet-ring", "listen, speak",
                "one two three")
            assert added["ok"] is True, added
            aid = added["agent_id"]
            assert android_bridge.agent_roster_set_enabled(
                aid, "true", "true")["ok"] is True
            out = android_bridge.agent_roster_execute(aid, "listen",
                                                      "file", "read")
            assert out["allowed"] is True, out
            assert out["executed"] is True, out
            assert out["reason"] == "ok", out
            assert out["executor_wired"] is True
            assert "descriptor" not in out
            # File role is mapped (Slice 105) but this host install has
            # no notes writer configured, so the tool is absent from the
            # registry and execution still fails closed, never executed.
            added_f = android_bridge.agent_roster_add(
                "Fila94", "file", "sparklet-dot", "read-file", "some text")
            assert added_f["ok"] is True, added_f
            fid = added_f["agent_id"]
            assert android_bridge.agent_roster_set_enabled(
                fid, "true", "true")["ok"] is True
            fout = android_bridge.agent_roster_execute(fid, "read-file",
                                                       "file", "read")
            assert fout["allowed"] is True, fout
            assert fout["executed"] is False
            assert fout["reason"] in ("tool_unmapped", "executor_blocked")
    finally:
        _reset()


# -- audit + surface guards -------------------------------------------------------------


def test_audit_metadata_only_slice94():
    fake = _FakeOrchestrator(Outcome(Status.SUCCEEDED, "done"))
    svc, aid = _service(SpecialistExecutor(orchestrator=fake),
                        instruction=SENTINEL, name="Sona94")
    out = svc.request_execution(aid, task="listen", resource="file",
                                capability="read")
    assert out["executed"] is True
    blob = repr(svc.audit_events())
    assert SENTINEL not in blob
    assert "Sona94" not in blob
    assert "listen" not in blob
    assert "one two three" not in blob


def test_no_network_or_shell_surface_slice94():
    src = (_runtime() / "specialist_executor.py").read_text()
    for banned in ("import socket", "import urllib", "urlopen",
                   "import requests", "httpx", "import subprocess",
                   "import os", "import sys", "open("):
        assert banned not in src, banned
    assert "execute_verified" in src
    svc, _aid = _service(None)
    assert svc.has_network_surface() is False
    assert svc.has_disk_surface() is False


def test_guards_notices_handle_workflow_and_audit_slice94():
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    main_kt = list(_root().rglob("MainActivity.kt"))
    assert main_kt
    assert sum(p.read_text().count(".handle(") for p in main_kt) == 1
    assert sum(p.read_text().count("MotionFeel.") for p in main_kt) == 7
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice94.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice93.py") < _discovered_test_names().index("test_beast_slice94.py")
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    section = audit[audit.rindex("## Slice 94"):]
    flat = " ".join(section.split())
    for needle in (
        "Explicit wiring Slice 94 banao",
        PATCH_SHA256,
        "executor_partial",
        "executor_needs_confirmation",
        "tool_unmapped",
        "executor_wired",
        "NONE integrated",
        "banaba bolte age code dekhe then ki change kora lage kore then add korbe numi te",
        HEAD93,
        MAIN_HEAD,
    ):
        assert " ".join(needle.split()) in flat, needle
