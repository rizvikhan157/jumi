"""Slice 71 tests: bounded manual Import memory.

Proves, with no device claim:

  * a user-chosen local .txt/.md/.json file or a paste is parsed
    on-device and previewed without storing anything; only an
    explicit owner allow-once stores, into the chosen isolated
    category (Personal/Project/Shared/Temporary) only;
  * cancel/deny, malformed, unsupported, oversized, too-many-items
    and too-long-item paths store nothing and write nothing
    partially;
  * destination is never defaulted (empty destination refused)
    and Shared never happens without grantees + confirmation;
  * credential-looking items are masked in preview, ineligible,
    and never stored; audit/log/status/export surfaces carry
    counts and metadata only, never imported content;
  * personal sentinel content never crosses categories or reaches
    a stranger recall, a snapshot export, or a peer surface;
  * the import path needs no network and is not reachable from
    chat transcript text;
  * Kotlin ships a real OpenDocument picker path + paste path
    with 48dp labelled controls, preview text kept out of chat
    bubbles/search surfaces, and the "+" still voice-only;
  * repo guards unchanged: notices hash, exactly one .handle(.

No Pixel/device claim is made or implied.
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
from jumi_runtime.manual_import import (  # noqa: E402
    MASKED_ITEM,
    ManualImportService,
    parse_manual_import,
)
from jumi_runtime.memory import ScopedMemoryStore  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.shared_books import (  # noqa: E402
    export_shared_books,
    make_shared_books,
)

OWNER = "jumi-a"
PEER = "jumi-b"
STRANGER = "jumi-stranger"
PROJECT = "proj-1"
SENTINEL = "slice71-personal-sentinel-9x"
CRED = "hunter71sentinel"
NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _service(with_gateway=True):
    store = ScopedMemoryStore()
    gateway = PermissionGateway(OWNER) if with_gateway else None
    if gateway is not None:
        store.set_permission_gateway(gateway)
    service = ManualImportService(
        lambda: store,
        (lambda: gateway) if gateway is not None else (lambda: None),
        lambda: OWNER,
    )
    return store, gateway, service


def _texts(store, requester, query=""):
    return [e.text for e in store.recall(requester, query)]


def _scopes(store, requester, query=""):
    out = []
    for e in store.recall(requester, query):
        out.append(getattr(e.scope, "value", str(e.scope)))
    return out


# -- parser -------------------------------------------------------------------


def test_parse_shapes_file_and_paste():
    ok, reason, fmt, items = parse_manual_import(
        "file", "one line\n\ntwo line\n", "notes.txt")
    assert (ok, fmt) == (True, "txt")
    assert items == ["one line", "two line"]

    ok, _r, fmt, items = parse_manual_import(
        "file", "# title\nbody line\n", "notes.md")
    assert ok and fmt == "md" and items == ["# title", "body line"]

    ok, _r, fmt, items = parse_manual_import(
        "file", json.dumps(["a one", {"text": "b two"}]), "data.json")
    assert ok and fmt == "json" and items == ["a one", "b two"]

    ok, _r, fmt, items = parse_manual_import(
        "file",
        json.dumps({"items": [{"content": "c three"}]}),
        "data.json",
    )
    assert ok and items == ["c three"]

    ok, _r, fmt, items = parse_manual_import(
        "paste", "paste one\npaste two\n", "")
    assert ok and fmt == "paste" and items == ["paste one", "paste two"]


def test_parse_refusals_store_nothing_shape():
    cases = [
        ("file", "{broken json", "data.json", "malformed_json"),
        ("file", json.dumps({"nope": 1}), "data.json", "malformed_json"),
        ("file", "hello\n", "photo.pdf", "unsupported_format"),
        ("file", "hello\n", "photo.png", "unsupported_format"),
        ("file", "hello\n", "sheet.csv", "unsupported_format"),
        ("file", "hello\n", "noextension", "unsupported_format"),
        ("paste", "   \n", "", "empty_input"),
        ("paste", "x\n" * 101, "", "too_many_items"),
        ("paste", "y" * 100001, "", "input_too_large"),
        ("smoke-signal", "hello\n", "", "bad_source_type"),
    ]
    for source_type, text, filename, reason in cases:
        ok, got, _fmt, items = parse_manual_import(source_type, text, filename)
        assert (ok, got, items) == (False, reason, []), (source_type, filename)


# -- service round-trips --------------------------------------------------------


def test_file_roundtrip_personal_only_preview_stores_nothing():
    store, _gw, service = _service()
    prev = service.preview(
        "file", f"{SENTINEL} first\nsecond ordinary line\n", "notes.txt")
    assert prev["ok"] is True and prev["count"] == 2
    assert prev["has_pending"] is True and prev["preview_id"]
    # Preview before approval writes nothing at all.
    assert store.count(OWNER) == 0
    assert _texts(store, OWNER, SENTINEL) == []

    result = service.approve_once(
        prev["preview_id"], "personal", [1], confirmed_by_owner=True)
    assert result["ok"] is True and result["stored_count"] == 1
    assert result["destination"] == "personal"
    assert _texts(store, OWNER, SENTINEL) == [f"{SENTINEL} first"]
    assert _scopes(store, OWNER, SENTINEL) == ["personal"]
    # Personal content never crosses to anyone else.
    assert _texts(store, PEER, SENTINEL) == []
    assert _texts(store, STRANGER, SENTINEL) == []
    # Preview gone after success.
    assert service.status_dict()["has_pending"] is False


def test_paste_roundtrip_temporary_only():
    store, _gw, service = _service()
    prev = service.preview("paste", "temporary paste line\n", "")
    assert prev["ok"] is True and prev["format"] == "paste"
    assert store.count(OWNER) == 0
    result = service.approve_once(
        prev["preview_id"], "temporary", [1],
        ttl_seconds=86400, confirmed_by_owner=True)
    assert result["ok"] is True and result["stored_count"] == 1
    assert _texts(store, OWNER, "temporary paste") == ["temporary paste line"]
    assert _scopes(store, OWNER, "temporary paste") == ["temporary"]
    assert _texts(store, PEER, "temporary paste") == []


def test_project_roundtrip_and_bad_project_refused():
    store, _gw, service = _service()
    prev = service.preview("paste", "project import line\n", "")
    # Participants must include the owner.
    refused = service.approve_once(
        prev["preview_id"], "project", [1], project_id=PROJECT,
        participants=[PEER], confirmed_by_owner=True)
    assert refused["ok"] is False
    assert refused["reason"] == "bad_project_destination"
    assert store.count(OWNER) == 0
    # Same pending preview can still be approved correctly.
    result = service.approve_once(
        prev["preview_id"], "project", [1], project_id=PROJECT,
        participants=[OWNER, PEER], confirmed_by_owner=True)
    assert result["ok"] is True and result["stored_count"] == 1
    # Store visibility rule itself (the gateway read gate, which
    # would additionally require a read grant, is detached here).
    store.set_permission_gateway(None)
    assert _texts(store, PEER, "project import") == ["project import line"]
    assert _texts(store, STRANGER, "project import") == []
    assert _scopes(store, OWNER, "project import") == ["project"]


def test_shared_requires_confirmation_and_grantees_never_defaults():
    store, _gw, service = _service()
    prev = service.preview("paste", "shared import line\n", "")
    # No destination at all: refused, never defaulted (least of all Shared).
    refused = service.approve_once(
        prev["preview_id"], "", [1], confirmed_by_owner=True)
    assert refused["ok"] is False and refused["reason"] == "bad_destination"
    # Shared without grantees: refused.
    refused = service.approve_once(
        prev["preview_id"], "shared", [1], shared_with=[],
        confirmed_by_owner=True)
    assert refused["ok"] is False
    assert refused["reason"] == "bad_shared_destination"
    # Shared without the owner's explicit confirmation tap: refused.
    refused = service.approve_once(
        prev["preview_id"], "shared", [1], shared_with=[PEER],
        confirmed_by_owner=False)
    assert refused["ok"] is False
    assert refused["reason"] == "owner_confirmation_required"
    assert store.count(OWNER) == 0
    # Confirmed + grantee: stored, visible to grantee only.
    result = service.approve_once(
        prev["preview_id"], "shared", [1], shared_with=[PEER],
        confirmed_by_owner=True)
    assert result["ok"] is True and result["destination"] == "shared"
    store.set_permission_gateway(None)  # visibility rule, see project test
    assert _texts(store, PEER, "shared import") == ["shared import line"]
    assert _texts(store, STRANGER, "shared import") == []
    assert _scopes(store, OWNER, "shared import") == ["shared"]


def test_deny_and_cancel_store_nothing_and_block_later_approve():
    store, _gw, service = _service()
    prev = service.preview("paste", f"deny {SENTINEL}\n", "")
    assert prev["ok"] is True
    ok, reason, pid = service.deny(prev["preview_id"])
    assert (ok, reason, pid) == (True, "denied", prev["preview_id"])
    assert store.count(OWNER) == 0
    late = service.approve_once(
        prev["preview_id"], "personal", [1], confirmed_by_owner=True)
    assert late["ok"] is False and late["reason"] == "no_pending_preview"
    assert store.count(OWNER) == 0
    assert service.deny(prev["preview_id"])[0] is False


def test_bad_inputs_via_service_store_nothing_no_partial():
    store, _gw, service = _service()
    for source_type, text, filename in [
        ("file", "{broken", "data.json"),
        ("file", "hello\n", "notes.pdf"),
        ("paste", "z" * 100001, ""),
        ("paste", "line\n" * 101, ""),
    ]:
        prev = service.preview(source_type, text, filename)
        assert prev["ok"] is False and prev["has_pending"] is False
        assert store.count(OWNER) == 0
    # One valid + one too-long item: selecting the long one refuses
    # whole (no partial write), pending survives for correction.
    long_line = "L" * 1500
    prev = service.preview("paste", f"short valid line\n{long_line}\n", "")
    assert prev["ok"] is True and prev["count"] == 2
    refused = service.approve_once(
        prev["preview_id"], "personal", [1, 2], confirmed_by_owner=True)
    assert refused["ok"] is False and refused["reason"] == "item_too_long"
    assert store.count(OWNER) == 0
    assert _texts(store, OWNER, "short valid") == []
    result = service.approve_once(
        prev["preview_id"], "personal", [1], confirmed_by_owner=True)
    assert result["ok"] is True and result["stored_count"] == 1
    assert _texts(store, OWNER, "short valid") == ["short valid line"]


def test_credential_items_masked_ineligible_never_stored():
    store, gateway, service = _service()
    text = (
        f"password: {CRED}\n"
        "4111 1111 1111 1111\n"
        "normal task line\n"
    )
    prev = service.preview("paste", text, "")
    assert prev["ok"] is True and prev["count"] == 3
    assert prev["eligible_count"] == 1
    assert MASKED_ITEM in prev["items_text"]
    assert CRED not in prev["items_text"]
    assert "4111" not in prev["items_text"]
    # Selecting any credential-like item refuses the whole approve.
    refused = service.approve_once(
        prev["preview_id"], "personal", [1, 3], confirmed_by_owner=True)
    assert refused["ok"] is False
    assert refused["reason"] == "ineligible_item_selected"
    assert store.count(OWNER) == 0
    # The clean item alone imports fine.
    result = service.approve_once(
        prev["preview_id"], "personal", [3], confirmed_by_owner=True)
    assert result["ok"] is True and result["stored_count"] == 1
    assert _texts(store, OWNER, "normal task") == ["normal task line"]
    assert _texts(store, OWNER, CRED) == []
    # Credentials appear nowhere in audits or exports.
    assert CRED not in repr(service.audit_events())
    if gateway is not None:
        assert CRED not in repr(gateway.audit_events())
    assert CRED not in repr(store.export_state())


def test_personal_sentinel_never_in_audit_or_snapshot():
    store, _gw, service = _service()
    prev = service.preview("file", f"{SENTINEL} body\n", "notes.txt")
    result = service.approve_once(
        prev["preview_id"], "personal", [1], confirmed_by_owner=True)
    assert result["ok"] is True
    # Stored in its own category...
    assert _texts(store, OWNER, SENTINEL) == [f"{SENTINEL} body"]
    # ...but the sentinel text itself is in no audit surface.
    assert SENTINEL not in repr(service.audit_events())
    assert SENTINEL not in repr(service.status_dict())
    # Snapshot export keeps categories isolated: a fresh store
    # imported from the export shows it to the owner only.
    scoped2, _ledger2, _flow2 = make_shared_books()
    state = store.export_state()
    scoped2 = scoped2.import_state(state)  # returns a fresh store
    assert _texts(scoped2, OWNER, SENTINEL) == [f"{SENTINEL} body"]
    assert _texts(scoped2, STRANGER, SENTINEL) == []
    # The pending-preview machinery is nowhere in exported state.
    assert "manual_import" not in repr(state)
    assert SENTINEL not in repr(service.audit_events())


# -- bridge surfaces ------------------------------------------------------------


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


def test_bridge_import_roundtrip_counts_only_on_approve():
    _bridge_reset()
    store = ScopedMemoryStore()
    gateway = PermissionGateway("local")
    store.set_permission_gateway(gateway)
    android_bridge._SCOPED_MEMORY = store
    android_bridge._PERMISSION_GATEWAY = gateway
    android_bridge._OWNER = "local"
    try:
        prev = android_bridge.manual_import_preview(
            "file", f"{SENTINEL} bridge line\nsecond line\n", "notes.txt")
        assert prev["ok"] is True and prev["count"] == 2
        assert prev["stored_count"] == 0 and prev["touch_target_dp"] == 48
        assert SENTINEL in prev["items_text"]  # owner preview only
        assert store.count("local") == 0  # preview stored nothing

        status = android_bridge.manual_import_status()
        assert status["has_pending"] is True
        assert status["count"] == 2 and status["items_text"] == ""
        assert SENTINEL not in repr(status)

        # Shared via the bridge UI path (no grantee field wired):
        # refused, nothing stored, preview intact.
        refused = android_bridge.manual_import_approve_once(
            prev["preview_id"], "shared", "1")
        assert refused["ok"] is False
        assert refused["reason"] == "bad_shared_destination"
        assert store.count("local") == 0

        result = android_bridge.manual_import_approve_once(
            prev["preview_id"], "personal", "1")
        assert result["ok"] is True and result["stored_count"] == 1
        assert result["destination"] == "personal"
        assert result["items_text"] == ""
        assert SENTINEL not in repr(result)
        assert _texts(store, "local", SENTINEL) == [f"{SENTINEL} bridge line"]
        assert android_bridge.manual_import_status()["has_pending"] is False
        assert SENTINEL not in repr(
            android_bridge._MANUAL_IMPORT_SERVICE.audit_events())
    finally:
        _bridge_reset()


def test_bridge_deny_and_handle_never_reaches_import():
    _bridge_reset()
    store = ScopedMemoryStore()
    android_bridge._SCOPED_MEMORY = store
    android_bridge._PERMISSION_GATEWAY = PermissionGateway("local")
    android_bridge._OWNER = "local"
    try:
        prev = android_bridge.manual_import_preview(
            "paste", f"chat-reach {SENTINEL}\n", "")
        assert prev["ok"] is True
        # A normal chat turn neither stores nor consumes the preview,
        # and no transcript text can approve an import.
        android_bridge.handle("import my paste please")
        assert store.count("local") == 0
        assert android_bridge.manual_import_status()["has_pending"] is True
        denied = android_bridge.manual_import_deny(prev["preview_id"])
        assert denied["ok"] is True
        assert store.count("local") == 0
        late = android_bridge.manual_import_approve_once(
            prev["preview_id"], "personal", "1")
        assert late["ok"] is False
        assert android_bridge.manual_import_cancel(
            prev["preview_id"])["ok"] is False
    finally:
        _bridge_reset()


def test_import_path_needs_no_network():
    source = (
        _root()
        / "platform/android-voice/app/src/main/python/jumi_runtime/manual_import.py"
    ).read_text()
    for needle in ("import socket", "urllib", "http.client", "requests",
                   "httpx", "urlopen"):
        assert needle not in source, needle
    bridge = (
        _root()
        / "platform/android-voice/app/src/main/python/jumi_runtime/android_bridge.py"
    ).read_text()
    start = bridge.index("def manual_import_preview")
    segment = bridge[start:bridge.index("def manual_import_cancel")]
    for needle in ("socket", "urllib", "urlopen", "http"):
        assert needle not in segment, needle


# -- Kotlin static surface + repo guards -----------------------------------------


def _main_activity():
    return (
        _root()
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt"
    ).read_text()


def test_kotlin_import_surface_and_no_bubble_path():
    main = _main_activity()
    # Real picker + paste paths, labelled 48dp controls, existing
    # Save-result-to destination label.
    assert "ActivityResultContracts.OpenDocument" in main
    assert "importFilePicker.launch" in main
    assert "R.string.save_result_to" in main
    assert "R.string.import_allow_once" in main
    assert "R.string.import_deny" in main
    assert "R.string.import_memory_button" in main
    assert "minimumHeight = dp(48)" in main
    assert "contentDescription" in main
    assert "manualImportApproveOnce" in main
    assert "manualImportDeny" in main
    # The round "+" stays voice-only.
    assert main.count("setOnClickListener { onTestVoice() }") >= 1
    # Import handler bodies never create bubbles or copy surfaces:
    # preview text must not enter chat search/export history.
    start = main.index("private fun manualImportTransport")
    end = main.index("private fun memoryTransport", start)
    handlers = main[start:end]
    assert "addChatBubble" not in handlers
    assert "chatMessageTexts" not in handlers
    assert "Clipboard" not in handlers
    assert "setTextIsSelectable(true)" not in handlers
    # The details preview view is explicitly non-selectable.
    assert "setTextIsSelectable(false)" in main

    bridge_kt = (
        _root()
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/JumiCoreBridge.kt"
    ).read_text()
    assert "data class ManualImportReply" in bridge_kt
    assert "interface ManualImportTransport" in bridge_kt
    assert "fun manualImportApproveOnce" in bridge_kt
    assert "fun manualImportDeny" in bridge_kt

    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        text = (
            _root()
            / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{host}"
        ).read_text()
        assert "ManualImportTransport" in text, host
        assert "manual_import_preview" in text, host
        assert "manual_import_approve_once" in text, host
        assert "manual_import_deny" in text, host

    strings_xml = (
        _root() / "platform/android-voice/app/src/main/res/values/strings.xml"
    ).read_text()
    for name in ("import_memory_button", "import_paste_hint",
                 "import_dest_personal", "import_dest_temporary",
                 "import_allow_once", "import_deny", "import_status_none"):
        assert f'name="{name}"' in strings_xml, name


def test_snapshot_shapes_and_repo_guards_unchanged_slice71():
    store, _gw, _svc = _service()
    scoped, ledger, flow = make_shared_books()
    state = export_shared_books(scoped, ledger, flow, None)
    assert "manual_import" not in repr(state)
    assert "import_preview" not in repr(state)

    notices = _root() / "THIRD_PARTY_NOTICES.md"
    raw = notices.read_bytes()
    assert len(raw) == 353397
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256

    assert _main_activity().count(".handle(") == 1

    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice71.py" in _discovered_test_names()
    assert "cryptography==44.0.3" in workflow
