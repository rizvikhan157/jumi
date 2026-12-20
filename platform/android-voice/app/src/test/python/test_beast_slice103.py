"""Slice 103 tests: closed owner decisions + first gated file tool.

Base: feat/jumi-beast-architecture HEAD
7ac05d7e5b69c9ec2d1786865bc47f09e94d21bf (Slice 102, CI 50204805898
attempt 1 success). main 5b5c83bf4427126755d8756a6f1edcd2cde2b079
untouched. No device/Pixel/two-phone claim.

What this slice proves (and what it honestly does NOT claim):

  * The three Keystore owner decisions are CLOSED (18 Dec 2026 owner
    completion order, recommended package) and the approved durable
    types are site-bound service login + API key only. The shipped
    custody registry still has NO backend registered, so the shipped
    box still refuses durable secrets with `no_secure_custody` and
    `keystore_backed` stays False. Closing a decision is not custody.
  * `local_file_note_write` exists only when a host supplies a
    `LocalNoteWriter` confined to its own notes directory. Bare .txt
    filenames only; traversal, absolute paths, backslashes, dot-dot,
    oversize names/text, existing files and symlink escapes are
    refused. Writes are verified by re-read (size + SHA-256); audit
    and the returned string carry metadata only, never note content.
    The tool is risky, so the normal permission gate still applies.
  * Orchestrator maps the tool to file/write in both gateway decision
    and tool scope; the default registry without a writer is exactly
    the shipped word_count/send_note/forbidden_action set.
  * Learning stays `session_time` only (no scheduler shipped) and
    pairing stays `plain_handoff` (no relay), as decided.
  * Kotlin: Keystore helper spec now encodes per-use biometric-bound
    unlock but stays NOT registered; both hosts pass the app-private
    jumi-notes directory as the new 8th configure_storage argument.

No device/Pixel/two-phone claim is made or implied.
"""

import hashlib
import inspect
import os
import sys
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
from jumi_runtime.security import PermissionDenied  # noqa: E402
from jumi_runtime.secure_custody import (  # noqa: E402
    APPROVED_DURABLE_TYPES,
    OWNER_DECISIONS,
    PROPOSED_DURABLE_TYPES,
    custody_status,
)
from jumi_runtime.secure_input import (  # noqa: E402
    KIND_DURABLE_SECRET,
    SecureInputBox,
)
from jumi_runtime.skills import default_skills  # noqa: E402
from jumi_runtime.specialist_executor import TASK_TOOL  # noqa: E402
from jumi_runtime.tool_registry import build_typed_registry  # noqa: E402
from jumi_runtime.tools import LocalNoteWriter, build_registry, validate_tool_args  # noqa: E402

MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
NOTICES_BYTES = 353397


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _kt(name):
    return _root() / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{name}"


# -- custody decisions closed, shipped custody still refused ----------------


def test_owner_decisions_closed_but_shipped_custody_still_refused_slice103():
    assert set(OWNER_DECISIONS) == {
        "unlock_policy",
        "backup_recovery",
        "allowed_secret_types",
    }
    for value in OWNER_DECISIONS.values():
        assert value.startswith("CLOSED 2026-12-18"), value
    assert APPROVED_DURABLE_TYPES == PROPOSED_DURABLE_TYPES
    assert APPROVED_DURABLE_TYPES == ("site_bound_service_login", "api_key")

    status = custody_status()
    assert status["owner_decisions_open"] == []
    assert status["approved_durable_types"] == [
        "site_bound_service_login", "api_key"
    ]
    # No backend is registered in the shipped registry: closing the
    # decisions alone stores nothing.
    assert status["available"] is False
    assert status["reason"] == "no_secure_custody"
    assert status["keystore_backed"] is False

    bridge_status = android_bridge.secure_custody_status()
    assert bridge_status["ok"] is True
    assert bridge_status["available"] is False
    assert bridge_status["reason"] == "no_secure_custody"
    assert bridge_status["owner_decisions_open"] == []

    box = SecureInputBox()
    ok, reason, rid = box.begin(
        KIND_DURABLE_SECRET, "API key", "example.com", "login", "Save",
        lambda v: None,
    )
    assert ok is False and reason == "no_secure_custody" and rid == ""


def test_learning_stays_session_time_only_slice103():
    fresh = LearningSchedule().status()
    assert fresh["mode"] == "session_time"
    assert fresh["background_available"] is False
    assert fresh["background_approved"] is False
    # Slice 105 supersede: design shipped as scheduler core.
    assert fresh["background_design"]["shipped"] is True


# -- local note writer --------------------------------------------------------


def test_local_note_writer_success_and_audit_has_no_content_slice103(tmp_path):
    notes = tmp_path / "notes"
    writer = LocalNoteWriter(str(notes))
    body = "a perfectly ordinary local note body"
    result = writer.write("hello.txt", body)
    assert result.startswith("stored local note (")
    assert body not in result
    assert (notes / "hello.txt").read_text() == body
    audit = writer.audit()
    assert len(audit) == 1
    assert audit[0]["filename"] == "hello.txt"
    assert audit[0]["bytes"] == len(body.encode("utf-8"))
    assert len(audit[0]["sha256"]) == 12
    assert body not in str(audit)


def test_local_note_writer_refuses_unsafe_names_and_text_slice103(tmp_path):
    writer = LocalNoteWriter(str(tmp_path / "notes"))
    bad_names = [
        "../escape.txt",
        "..\\escape.txt",
        "/tmp/escape.txt",
        "sub/dir.txt",
        "a\\b.txt",
        ".hidden.txt",
        "no_extension",
        "x..txt",
        "trailing.txt ",
        "",
        "a" * 61 + ".txt",
        "bad name.txt",
        "bangla-নোট.txt",
        None,
        123,
    ]
    for name in bad_names:
        with pytest.raises(PermissionDenied):
            writer.write(name, "hello")
    bad_texts = ["", "   ", "x" * 2001, "has\x00nul", None, 42]
    for text in bad_texts:
        with pytest.raises(PermissionDenied):
            writer.write("ok.txt", text)
    assert writer.audit() == []
    assert not (tmp_path / "notes" / "ok.txt").exists()


def test_local_note_writer_refuses_existing_and_symlink_escape_slice103(tmp_path):
    notes = tmp_path / "notes"
    notes.mkdir()
    writer = LocalNoteWriter(str(notes))
    assert writer.write("once.txt", "first").startswith("stored local note")
    with pytest.raises(PermissionDenied):
        writer.write("once.txt", "second")
    assert (notes / "once.txt").read_text() == "first"

    outside = tmp_path / "outside.txt"
    outside.write_text("outside original")
    link = notes / "link.txt"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable")
    with pytest.raises(PermissionDenied):
        writer.write("link.txt", "overwrite attempt")
    assert outside.read_text() == "outside original"


# -- registry gating ----------------------------------------------------------


def test_default_registry_unchanged_without_writer_slice103():
    reg = build_typed_registry()
    assert reg.names() == ["forbidden_action", "send_note", "word_count"]
    assert reg.get("local_file_note_write") is None
    specs, _handlers = build_registry()
    assert sorted(s.name for s in specs) == [
        "forbidden_action", "send_note", "word_count"
    ]
    # Slice 103 mapping held then; Slice 105 adds confined file/browser
    # task mappings, Slice 106 adds find-photo -> local_photo_list
    # (describe-photo/search-web stay unmapped there).
    assert set(TASK_TOOL.values()) == {
        "word_count", "send_note", "local_file_note_read",
        "local_file_note_list", "browser_open_url", "local_photo_list",
        "local_file_note_search", "local_photo_search",
    }
    # No local_notes skill without the tool.
    skill_names = [s.name for s in default_skills(reg.names())]
    assert "local_notes" not in skill_names


def test_registry_with_writer_registers_risky_tool_slice103(tmp_path):
    writer = LocalNoteWriter(str(tmp_path / "notes"))
    reg = build_typed_registry(local_note_writer=writer)
    assert "local_file_note_write" in reg.names()
    typed = reg.typed("local_file_note_write")
    assert typed is not None and typed.spec.risky is True
    assert {p.name for p in typed.params} == {"filename", "text"}

    assert reg.validate_args(
        "local_file_note_write", {"filename": "a.txt"}
    ).startswith("missing_args")
    assert reg.validate_args(
        "local_file_note_write",
        {"filename": "a.txt", "text": "hi", "extra": 1},
    ).startswith("unexpected_args")
    assert reg.validate_args(
        "local_file_note_write", {"filename": "a.txt", "text": "hi"}
    ) is None
    assert validate_tool_args(
        "local_file_note_write", {"filename": "a.txt", "text": "hi"}
    ) is None
    assert validate_tool_args(
        "local_file_note_write", {"filename": "a.txt"}
    ).startswith("missing_args")

    handler = reg.handlers()["local_file_note_write"]
    result = handler(filename="a.txt", text="hi")
    assert result.startswith("stored local note")
    assert (tmp_path / "notes" / "a.txt").read_text() == "hi"

    skill_names = [s.name for s in default_skills(reg.names())]
    assert "local_notes" in skill_names


def test_orchestrator_maps_local_note_to_file_write_slice103(tmp_path):
    writer = LocalNoteWriter(str(tmp_path / "notes"))
    orch = Orchestrator(local_note_writer=writer)
    assert "local_file_note_write" in orch.registry.names()
    scope = orch._tool_scope(
        "local_file_note_write", {"filename": "a.txt", "text": "hi"}
    )
    assert scope is not None
    assert scope["resource"] == "file"
    assert scope["capability"] == "write"
    assert scope["resource_id"] == "a.txt"
    decision = orch._gateway_tool_decision(
        "local_file_note_write",
        {"filename": "a.txt", "text": "hi"},
        confirmed=False,
    )
    assert decision is not None
    assert decision.allowed is True
    assert decision.reason_code == "owner_local"
    # Without a writer the orchestrator registry stays the shipped set.
    plain = Orchestrator()
    assert plain.registry.get("local_file_note_write") is None


# -- Kotlin spec + hosts ------------------------------------------------------


def test_keystore_spec_biometric_bound_but_still_not_registered_slice103():
    kt = _kt("KeystoreCustody.kt").read_text()
    assert "setUserAuthenticationRequired(true)" in kt
    assert "setInvalidatedByBiometricEnrollment(true)" in kt
    # Slice 104 supersedes the Slice 103 "still NOT registered" state:
    # the BiometricPrompt flow now exists and both hosts register the
    # singleton bridge; unauthenticated use fails closed.
    assert "BiometricPrompt" in kt
    assert "custody_not_authenticated" in kt
    assert "CLOSED on 18 Dec 2026" in kt


def test_both_kotlin_hosts_pass_jumi_notes_slice103():
    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        assert "jumi-notes" in _kt(name).read_text(), name


def test_guards_unchanged_slice103():
    main_kt = _kt("MainActivity.kt").read_text()
    assert main_kt.count(".handle(") == 1
    assert main_kt.count("MotionFeel.") == 7
    notices = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(notices) == NOTICES_BYTES
    assert hashlib.sha256(notices).hexdigest() == NOTICES_SHA256
    workflow = (
        _root() / ".github/workflows/android-build.yml"
    ).read_text()
    assert "test_beast_slice103.py" in _discovered_test_names()


def test_slice103_docs_slice103():
    design = (_root() / "docs/SECURE_BOX_KEYSTORE_DESIGN.md").read_text()
    for needle in (
        "unlock_policy",
        "backup_recovery",
        "allowed_secret_types",
        "no_secure_custody",
        "keystore_backed",
        "plain_handoff",
        "encrypted=False",
        "e2e=0",
        "site-bound service login",
        "API key",
        "CLOSED 18 Dec 2026",
        "NOT registered",
    ):
        assert needle in design, needle
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    assert "## Slice 103" in audit
    for marker in (
        "local_file_note_write",
        "no_secure_custody",
        "session_time",
        "plain_handoff",
    ):
        assert marker in audit, marker
    report = (_root() / "docs/SLICE103_REVIEW_REPORT.md").read_text()
    for marker in (
        "local_file_note_write",
        "no_secure_custody",
        "session_time",
        "plain_handoff",
    ):
        assert marker in report, marker


# -- bridge wiring (LAST: reconfigures the bridge singleton) ------------------


def test_bridge_configure_storage_local_notes_dir_slice103(tmp_path):
    params = list(inspect.signature(android_bridge.configure_storage).parameters)
    assert params.index("local_notes_dir") == params.index(
        "shared_peer_e2e_key_path"
    ) + 1
    notes = tmp_path / "jumi-notes"
    try:
        ok = android_bridge.configure_storage(
            None, None, "local", 500, None, None, None, str(notes)
        )
        assert ok is True
        writer = android_bridge._LOCAL_NOTE_WRITER
        assert isinstance(writer, LocalNoteWriter)
        result = writer.write("bridge.txt", "via bridge writer")
        assert result.startswith("stored local note")
        assert (notes / "bridge.txt").read_text() == "via bridge writer"
    finally:
        android_bridge.close_storage()
    assert android_bridge._LOCAL_NOTE_WRITER is None
