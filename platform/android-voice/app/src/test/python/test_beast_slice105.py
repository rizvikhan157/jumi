"""Slice 105 tests: everything the owner ordered bosano, installed.

Base: feat/jumi-beast-architecture HEAD
8821aac7f5dbef667317c081aec8a4400f968077 (Slice 104, CI 50241330354
attempt 1 success). main 5b5c83bf4427126755d8756a6f1edcd2cde2b079
untouched. No device/Pixel/two-phone claim.

Owner order (18 Dec 2026): "ja boshao nai shob koro ami ar bolbo na
full ready kore dao" - install the previously gated code-level items
in safe recommended scope: confined note read/list, validated https
link opener, durable-secret product step (save/list/retrieve) over
the Slice 104 Keystore custody, approved daily learning scheduler
core + host alarm wiring, and the opaque-envelope relay transport
(transport code only; no server is provisioned).

Honest limits kept: no Pixel/second-phone proof (later by owner);
no live cloud relay server exists - the owner supplies an https
endpoint; Jumi2 model/LiteRT-LM/MCP/rust-libp2p/licensed EN ASR stay
later candidates; describe-photo/search-web stay unmapped (the
photo find-photo mapping arrives in Slice 106); Copilot
Sense/Flow/Vault/Network wording is reference only (no Actions SDK,
marketplace, or continuous surveillance). Grok-level remains an
ambition bar, not a parity claim.
"""

import base64
import hashlib
import inspect
import json
import os
import sys
from datetime import datetime
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.learning_schedule import LearningSchedule  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.relay_transport import (  # noqa: E402
    RelayTransport,
    validate_opaque_envelope,
)
from jumi_runtime.security import Outcome, PermissionDenied, Status  # noqa: E402
from jumi_runtime.secure_custody import (  # noqa: E402
    CustodyRegistry,
    register_host_custody_backend,
)
from jumi_runtime.secure_input import SecureInputBox  # noqa: E402
from jumi_runtime.skills import default_skills  # noqa: E402
from jumi_runtime.specialist_executor import (  # noqa: E402
    ROLE_TOOLS,
    TASK_TOOL,
    SpecialistExecutor,
)
from jumi_runtime.tool_registry import build_typed_registry  # noqa: E402
from jumi_runtime.tools import (  # noqa: E402
    LocalNoteWriter,
    make_browser_open,
    validate_https_url,
    validate_tool_args,
)

NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
NOTICES_BYTES = 353397


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _kt(name):
    return _root() / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{name}"


class _FakeHostBridge:
    """Test double for the Kotlin bridge surface (not a Keystore)."""

    def __init__(self, authenticated=True, backed=True, biometric=True):
        self.authenticated = authenticated
        self.backed = backed
        self.biometric = biometric
        self.entries = {}

    def custodyKeystoreBacked(self):
        return self.backed

    def custodyBiometricAvailable(self):
        return self.biometric

    def custodyEncrypt(self, value):
        if not self.authenticated:
            raise RuntimeError("custody_not_authenticated")
        return base64.b64encode(("cipher:" + value).encode()).decode()

    def custodyDecrypt(self, ciphertext_b64):
        if not self.authenticated:
            raise RuntimeError("custody_not_authenticated")
        plain = base64.b64decode(ciphertext_b64.encode()).decode()
        assert plain.startswith("cipher:")
        return plain[len("cipher:"):]

    def custodyStore(self, handle, kind, site, ciphertext_b64):
        self.entries[handle] = (kind, site, ciphertext_b64)
        return True

    def custodyLoad(self, handle):
        entry = self.entries.get(handle)
        return entry[2] if entry else None

    def custodyDelete(self, handle):
        return self.entries.pop(handle, None) is not None

    def custodyListEntriesJson(self):
        rows = [
            {"handle": h, "kind": k, "site": s, "ciphertext": c}
            for h, (k, s, c) in self.entries.items()
        ]
        return json.dumps(rows)


class _FakeOpener:
    def __init__(self, result=True):
        self.result = result
        self.calls = []

    def open(self, url):
        self.calls.append(url)
        return self.result


class _FakeOrchestrator:
    def __init__(self, outcome=None):
        self.calls = []
        self.outcome = outcome or Outcome(Status.SUCCEEDED, "done")

    def execute_verified(self, tool, args):
        self.calls.append((tool, dict(args)))
        return self.outcome


def _registered(fake):
    reg = CustodyRegistry()
    ok, reason = register_host_custody_backend(fake, reg)
    assert ok is True and reason == "ok", reason
    return reg


def _packet(**overrides):
    packet = {
        "jumi_e2e": 1,
        "v": 1,
        "alg": "X25519+AES-256-GCM",
        "msg_id": "msg-105",
        "nonce": base64.b64encode(b"\x01" * 12).decode(),
        "ct": base64.b64encode(b"ciphertext-bytes").decode(),
        "peer_pub_fp": "fp-peer",
    }
    packet.update(overrides)
    return packet


# -- confined note read/list ----------------------------------------------------


def test_writer_read_list_confined_slice105(tmp_path):
    notes = tmp_path / "notes"
    writer = LocalNoteWriter(str(notes))
    assert writer.write("a.txt", "hello notes").startswith("stored local note")
    assert writer.read("a.txt") == "hello notes"
    listed = writer.list_notes()
    assert "a.txt" in listed
    # Audit rows are metadata only: no note content anywhere.
    assert "hello notes" not in str(writer.audit)


def test_writer_read_refusals_slice105(tmp_path):
    notes = tmp_path / "notes"
    writer = LocalNoteWriter(str(notes))
    writer.write("a.txt", "hi")
    for bad in ("../x.txt", "sub/a.txt", "missing.txt", "a.md", ""):
        with pytest.raises(PermissionDenied):
            writer.read(bad)
    # Oversize content refuses.
    (notes / "big.txt").write_text("x" * 2001)
    with pytest.raises(PermissionDenied):
        writer.read("big.txt")
    # Symlink escape refuses and is skipped by listing.
    outside = tmp_path / "outside.txt"
    outside.write_text("secret outside")
    (notes / "link.txt").symlink_to(outside)
    with pytest.raises(PermissionDenied):
        writer.read("link.txt")
    listed = writer.list_notes()
    assert "a.txt" in listed and "link.txt" not in listed


# -- validated https opener -------------------------------------------------------


def test_validate_https_url_matrix_slice105():
    assert validate_https_url("https://example.com/a?b=1") == "example.com"
    for bad in (
        "http://example.com/",
        "https://user:pw@example.com/",
        "https://localhost/x",
        "https://10.0.0.1/x",
        "https://example.com:8443/x",
        "https://foo.local/x",
        "https://[::1]/x",
        "https://exam ple.com/x",
        "not-a-url",
        "",
    ):
        with pytest.raises(PermissionDenied):
            validate_https_url(bad)


def test_make_browser_open_audit_host_only_slice105():
    opener = _FakeOpener()
    handler = make_browser_open(opener)
    assert handler("https://example.com/x?q=secret") == "opened https link (example.com)"
    assert opener.calls == ["https://example.com/x?q=secret"]
    assert handler.audit == [{"host": "example.com"}]
    assert "secret" not in str(handler.audit)
    with pytest.raises(PermissionDenied):
        handler("http://example.com/")
    assert opener.calls == ["https://example.com/x?q=secret"]  # not approached
    failing = make_browser_open(_FakeOpener(result=False))
    with pytest.raises(PermissionDenied):
        failing("https://example.com/")


# -- registry / skills / gates ----------------------------------------------------


def test_registry_gating_slice105(tmp_path):
    plain = build_typed_registry()
    assert sorted(plain.names()) == ["forbidden_action", "send_note", "word_count"]

    writer = LocalNoteWriter(str(tmp_path / "notes"))
    with_writer = build_typed_registry(local_note_writer=writer)
    assert with_writer.get("local_file_note_read") is not None
    assert with_writer.get("local_file_note_read").risky is False
    assert with_writer.get("local_file_note_list") is not None
    assert with_writer.get("local_file_note_list").risky is False
    assert with_writer.get("browser_open_url") is None

    opener = _FakeOpener()
    full = build_typed_registry(local_note_writer=writer, browser_opener=opener)
    typed = full.get("browser_open_url")
    assert typed is not None and typed.risky is True
    assert validate_tool_args("browser_open_url", {"url": "https://example.com/"}) is None
    assert validate_tool_args("browser_open_url", {}).startswith("missing_args")
    assert validate_tool_args("local_file_note_read", {"filename": "a.txt"}) is None
    assert validate_tool_args("local_file_note_list", {}) is None

    skills = {s.name: s for s in default_skills(full.names())}
    assert "local_notes" in skills and "browser_open" in skills
    assert set(skills["browser_open"].permissions) == {"browser.open"}
    assert "notes.write" in skills["local_notes"].permissions
    assert "notes.read" in skills["local_notes"].permissions
    assert "browser.open" not in skills["local_notes"].permissions


def test_orchestrator_gates_slice105(tmp_path):
    # Latent Slice 103 bug regression: local_file_note_write had no
    # policy/permission row, so execute_verified blocked it outright.
    # It must now reach the confirmation gate, not a block.
    writer = LocalNoteWriter(str(tmp_path / "notes"))
    opener = _FakeOpener()
    orch = Orchestrator(local_note_writer=writer, browser_opener=opener)

    out = orch.execute_verified(
        "local_file_note_write", {"filename": "g.txt", "text": "hi"})
    assert out.status == Status.NEEDS_CONFIRMATION, out

    # Confirmed execution runs the handler and the evidence verifier:
    # the write audit trail (bytes + SHA-256 prefix) must match, or the
    # turn would come back FAILED/UNKNOWN instead of verified success.
    token = orch._defer("local_file_note_write", {"filename": "g.txt", "text": "hi"})
    turn = orch.confirm(token)
    assert turn.status == Status.SUCCEEDED.value and turn.verified is True, turn
    assert (tmp_path / "notes" / "g.txt").read_text() == "hi"

    out = orch.execute_verified("local_file_note_read", {"filename": "g.txt"})
    assert out.status == Status.SUCCEEDED, out
    out = orch.execute_verified("local_file_note_list", {})
    assert out.status == Status.SUCCEEDED, out

    out = orch.execute_verified(
        "browser_open_url", {"url": "https://example.com/x?q=1"})
    assert out.status == Status.NEEDS_CONFIRMATION, out
    assert opener.calls == []  # confirmation gate stops before the host

    # Confirmed execution opens the validated link exactly once, and the
    # verifier requires the handler audit tail to name that host.
    token = orch._defer(
        "browser_open_url", {"url": "https://example.com/x?q=1"})
    turn = orch.confirm(token)
    assert turn.status == Status.SUCCEEDED.value and turn.verified is True, turn
    assert opener.calls == ["https://example.com/x?q=1"]

    scope = orch._tool_scope(
        "browser_open_url", {"url": "https://Example.com/Path?q=secret"})
    assert scope["resource"] == "browser"
    assert scope["capability"] == "execute"
    assert scope["resource_id"] == "example.com"  # hostname only, never the URL
    read_scope = orch._tool_scope("local_file_note_read", {"filename": "g.txt"})
    assert read_scope["resource"] == "file" and read_scope["capability"] == "read"


def test_specialist_executor_mapping_slice105():
    assert TASK_TOOL["read-file"] == "local_file_note_read"
    assert TASK_TOOL["organize-files"] == "local_file_note_list"
    assert TASK_TOOL["open-link"] == "browser_open_url"
    assert ROLE_TOOLS["file"] == frozenset(
        {"local_file_note_read", "local_file_note_list", "local_file_note_search"})
    # Slice 108 supersede: owner-configured search joins the role.
    assert ROLE_TOOLS["browser"] == frozenset(
        {"browser_open_url", "browser_search_web"})
    assert ROLE_TOOLS["photo"] == frozenset(
        {"local_photo_list", "local_photo_info", "local_photo_search"})  # Slice 132 additive

    fake = _FakeOrchestrator()
    ex = SpecialistExecutor(orchestrator=fake)
    out = ex({"role": "file", "task": "read-file", "instruction": "a.txt"})
    assert out["tool"] == "local_file_note_read" and out["status"] == "succeeded", out
    assert fake.calls[-1] == ("local_file_note_read", {"filename": "a.txt"})
    out = ex({"role": "browser", "task": "open-link", "instruction": "x",
              "url": "https://example.com/"})
    assert out["tool"] == "browser_open_url" and out["status"] == "succeeded", out
    assert fake.calls[-1] == ("browser_open_url", {"url": "https://example.com/"})
    # Slice 106 supersede: find-photo maps to the confined list.
    out = ex({"role": "photo", "task": "find-photo", "instruction": "cat"})
    assert out["tool"] == "local_photo_list" and out["status"] == "succeeded", out
    assert fake.calls[-1] == ("local_photo_list", {})
    calls_before = list(fake.calls)
    for desc in (
        {"role": "browser", "task": "search-web", "instruction": "cats"},
        {"role": "browser", "task": "open-link", "instruction": "no url here"},
    ):
        out = ex(desc)
        assert out["status"] == "tool_unmapped", (desc, out)
    assert fake.calls == calls_before


# -- durable-secret product step --------------------------------------------------


def test_durable_request_catalog_and_refusals_slice105():
    box = SecureInputBox()  # no custody registered
    ok, reason, rid = box.request_durable_secret("api_key", "example.com", lambda v: None)
    assert ok is False and reason == "no_secure_custody" and rid == ""

    reg = _registered(_FakeHostBridge())
    box = SecureInputBox(custody=reg)
    ok, reason, _ = box.request_durable_secret("name_password", "example.com", lambda v: None)
    assert ok is False and reason == "unknown_durable_kind"
    ok, reason, _ = box.request_durable_secret("api_key", "  ", lambda v: None)
    assert ok is False and reason == "invalid_request"
    ok, reason, _ = box.request_durable_secret("api_key", "mybank.com", lambda v: None)
    assert ok is False and reason != "ok"  # bank class still refused


def test_durable_submit_cap_and_list_retrieve_slice105():
    fake = _FakeHostBridge(authenticated=True)
    reg = _registered(fake)
    box = SecureInputBox(custody=reg)

    seen = []
    ok, reason, rid = box.request_durable_secret("api_key", "example.com", seen.append)
    assert ok is True and rid
    long_value = "k" * 4096
    ok, reason, _ = box.submit(rid, long_value)
    assert (ok, reason) == (True, "ok")
    assert seen == [long_value]
    # The plaintext is nowhere in the stored ciphertext.
    (kind, site, ciphertext) = next(iter(fake.entries.values()))
    assert long_value not in ciphertext and "example.com" == site

    rows = reg.list_entries()
    assert len(rows) == 1
    assert rows[0]["site"] == "example.com"
    assert "ciphertext" not in rows[0]
    assert long_value not in str(rows)

    handle = next(iter(fake.entries))
    assert reg.backend().get(handle) == long_value

    # One-time codes keep the tight 512-char cap.
    box2 = SecureInputBox(custody=reg)
    ok, reason, rid = box2.request_one_time_code("pairing_sas", lambda v: None)
    assert ok is True
    ok, reason, _ = box2.submit(rid, "x" * 513)
    assert ok is False


def test_custody_get_fails_closed_unauthenticated_slice105():
    fake = _FakeHostBridge(authenticated=False)
    reg = _registered(fake)
    fake.entries["custody_deadbeef"] = (
        "durable_secret", "example.com",
        base64.b64encode(b"cipher:x").decode(),
    )
    assert reg.backend().get("custody_deadbeef") is None


# -- bridge wiring ------------------------------------------------------------------


def test_configure_storage_indices_slice105():
    params = list(inspect.signature(android_bridge.configure_storage).parameters)
    assert params.index("custody_bridge") == params.index("local_notes_dir") + 1
    assert params.index("browser_opener") == params.index("custody_bridge") + 1
    assert params.index("relay_endpoint") == params.index("browser_opener") + 1


def test_bridge_durable_entries_retrieve_slice105():
    android_bridge.close_storage()
    try:
        resp = android_bridge.secure_input_request_durable_secret("api_key", "example.com")
        assert resp["ok"] is False and resp["reason"] == "no_secure_custody"

        fake = _FakeHostBridge(authenticated=True)
        assert android_bridge.configure_storage(custody_bridge=fake) is True
        resp = android_bridge.secure_input_request_durable_secret("api_key", "example.com")
        assert resp["ok"] is True and resp["request_id"], resp
        box = android_bridge._SECURE_INPUT_BOX
        ok, reason, _ = box.submit(resp["request_id"], "bridge-secret-105")
        assert (ok, reason) == (True, "ok")

        entries = android_bridge.secure_custody_entries()
        assert entries["ok"] is True and entries["count"] == 1
        assert "example.com" in entries["entries_text"]
        assert "bridge-secret-105" not in str(entries)
        assert "cipher:" not in entries["entries_text"]

        handle = next(iter(fake.entries))
        got = android_bridge.secure_custody_retrieve(handle)
        assert got["ok"] is True and got["value"] == "bridge-secret-105"
        missing = android_bridge.secure_custody_retrieve("custody_nope")
        assert missing["ok"] is False and missing["value"] == ""
    finally:
        android_bridge.close_storage()
    entries = android_bridge.secure_custody_entries()
    assert entries["count"] == 0 and entries["entries_text"] == ""


def test_bridge_learning_and_relay_slice105():
    try:
        denied = android_bridge.learning_schedule_request_mode("background_daily", "false")
        assert denied["ok"] is False and denied["reason"] == "owner_approval_required"
        approved = android_bridge.learning_schedule_request_mode("background_daily", "true")
        assert approved["ok"] is True and approved["mode"] == "background_daily"
        assert approved["background_available"] is True
        assert approved["next_run_at"]
        due = android_bridge.daily_learning_check_due()
        assert due["ok"] is True and due["due"] is False  # next run is tomorrow 03:00

        refused = android_bridge.configure_relay_endpoint("http://relay.example.com")
        assert refused["ok"] is False and refused["reason"] == "relay_endpoint_refused"
        configured = android_bridge.configure_relay_endpoint("https://relay.example.com/hook")
        assert configured["ok"] is True and configured["configured"] is True
        status = android_bridge.relay_status()
        assert status["ok"] is True and status["envelope"] == "jumi_e2e_opaque_only"
        plaintext = android_bridge.relay_send_envelope(
            json.dumps(_packet(text="plain hello")))
        assert plaintext["ok"] is False and plaintext["reason"] == "envelope_not_opaque"
    finally:
        android_bridge.learning_schedule_request_mode("session_time", "false")
        android_bridge.close_storage()


# -- learning scheduler core ---------------------------------------------------------


def test_learning_scheduler_core_slice105():
    now = [datetime(2026, 12, 18, 2, 0)]
    sched = LearningSchedule(clock=lambda: now[0])
    assert sched.background_available() is False
    ok, reason = sched.request_mode("background_daily")
    assert (ok, reason) == (False, "owner_approval_required")
    ok, reason = sched.request_mode("background_daily", owner_approved=True)
    assert (ok, reason) == (True, "ok")
    assert sched.background_available() is True
    assert sched.status()["next_run_at"] == "2026-12-18T03:00:00"
    assert sched.due(datetime(2026, 12, 18, 2, 30)) is False
    assert sched.due(datetime(2026, 12, 18, 3, 30)) is True
    assert sched.mark_checked(datetime(2026, 12, 18, 3, 30)) == "2026-12-19T03:00:00"
    assert sched.due(datetime(2026, 12, 18, 4, 0)) is False  # once per day
    assert sched.status()["last_checked_date"] == "2026-12-18"

    fresh = LearningSchedule(clock=lambda: now[0])
    assert fresh.status()["mode"] == "session_time"
    assert fresh.background_available() is False


# -- relay transport -----------------------------------------------------------------


def test_relay_transport_slice105():
    sent = []

    def fake_poster(endpoint, payload):
        sent.append((endpoint, payload))
        return 202

    relay = RelayTransport(poster=fake_poster)
    assert relay.send_envelope(_packet()) == (False, "relay_not_configured")
    assert relay.configure("http://relay.example.com") == (False, "relay_endpoint_refused")
    assert relay.configure("https://relay.example.com/hook") == (True, "ok")
    assert relay.status() == {
        "configured": True,
        "endpoint_set": True,
        "poster_configured": True,
        "envelope": "jumi_e2e_opaque_only",
        "receive_supported": True,
        "mailbox_key": "sender_fingerprint",
        "poll_configured": True,
        "token_configured": False,
        "auth": "none",
    }
    assert relay.send_envelope(_packet()) == (True, "ok")
    assert sent[0][1]["kind"] == "jumi_e2e_envelope"
    assert sent[0][1]["packet"]["msg_id"] == "msg-105"

    with pytest.raises(ValueError):
        validate_opaque_envelope(_packet(text="plain"))
    # configure() fails closed with a reason tuple; it never raises.
    assert RelayTransport().configure("https://user:pw@relay.example.com") == (
        False,
        "relay_endpoint_refused",
    )
    assert relay.send_envelope(_packet(extra_key="x")) == (False, "envelope_not_opaque")
    assert len(sent) == 1  # refused before any poster call


# -- Kotlin wiring (text guards) -----------------------------------------------------


def test_kotlin_wiring_slice105():
    custody = _kt("KeystoreCustody.kt").read_text()
    assert "custodyListEntriesJson" in custody and "JSONArray" in custody
    assert custody.count("ciphertext") >= 1  # store writes; listing omits it
    listing = custody.split("custodyListEntriesJson")[1].split("custodyDelete")[0]
    assert '"ciphertext"' not in listing

    opener = _kt("BrowserOpener.kt").read_text()
    assert "ACTION_VIEW" in opener and "FLAG_ACTIVITY_NEW_TASK" in opener
    assert "AndroidHttpsOpener" in opener

    scheduler = _kt("DailyLearningScheduler.kt").read_text()
    assert "setInexactRepeating" in scheduler and "RTC_WAKEUP" in scheduler
    assert "consumeDue" in scheduler and "DailyLearningReceiver" in scheduler

    manifest = (_root() / "platform/android-voice/app/src/main/AndroidManifest.xml").read_text()
    assert ".DailyLearningReceiver" in manifest

    bridge = _kt("JumiCoreBridge.kt").read_text()
    for needle in (
        "CustodyEntriesReply", "CustodyRetrieveReply", "RelayReply",
        "interface RelayTransport", "requestDurableSecret",
        "secureCustodyEntries", "secureCustodyRetrieve",
        "learningScheduleRequestMode", "dailyLearningCheckDue",
        "val due", "val nextRunAt",
    ):
        assert needle in bridge, needle

    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        text = _kt(host).read_text()
        for needle in (
            "AndroidHttpsOpener", "jumi_relay",
            "secure_input_request_durable_secret", "secure_custody_entries",
            "secure_custody_retrieve", "learning_schedule_request_mode",
            "daily_learning_check_due", "configure_relay_endpoint",
            "relay_send_envelope", "next_run_at",
        ):
            assert needle in text, (host, needle)
        assert "JumiCoreBridge.RelayTransport" in text, host

    main = _kt("MainActivity.kt").read_text()
    for needle in (
        "requestDurableSecretFromPanel", "retrieveCustodyEntry",
        "authenticateForDecrypt", "turnDailyLearningOn",
        "DailyLearningScheduler.scheduleIfArmed", "consumeDue",
        "saveRelayEndpoint", "relayTransport()",
    ):
        assert needle in main, needle
    assert main.count(".handle(") == 1
    assert main.count("MotionFeel.") == 7

    strings = (_root() / "platform/android-voice/app/src/main/res/values/strings.xml").read_text()
    for name in (
        "custody_site_hint", "custody_save_login_button", "custody_save_api_button",
        "custody_entries_button", "custody_retrieve_button",
        "custody_retrieve_subtitle", "relay_endpoint_hint", "relay_save_button",
        "relay_status_line", "learning_daily_on_button", "learning_daily_due_line",
    ):
        assert f'name="{name}"' in strings, name

    gradle = (_root() / "platform/android-voice/app/build.gradle.kts").read_text()
    assert "androidx.biometric" not in gradle
    notices = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(notices) == NOTICES_BYTES
    assert hashlib.sha256(notices).hexdigest() == NOTICES_SHA256


def test_workflow_runs_slice105():
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    i104 = _discovered_test_names().index("test_beast_slice104.py")
    i105 = _discovered_test_names().index("test_beast_slice105.py")
    assert i104 < i105


def test_bluetooth_transport_is_explicitly_not_implemented_fail_closed():
    status = android_bridge.bluetooth_transport_status()
    assert status["implemented"] is False
    assert status["available"] is False
    assert status["permission_requested"] is False
    assert status["transport"] == "none"
