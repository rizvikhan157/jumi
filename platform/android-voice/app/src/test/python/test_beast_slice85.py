"""Slice 85 tests: Slice 71 residual - Project/Shared import picker
plumbing + native ChatGPT/Claude conversations.json shapes.

On top of slice 84 (7fe2e4a53f92ff63c58e2756155a4a6063b0d831),
feat branch only; main untouched. Proves, with no device claim:

  * the shipped Python core + bridge already validated
    Project/Shared destinations end to end; slice 85 wires the
    picker params through both Kotlin hosts (project id +
    participants incl. owner, explicit shared grantees, 24h TTL
    for Temporary - which the old UI never sent) under the same
    separate "Save result to" label, Allow once/Deny at 48dp;
  * preview still stores nothing, selection precedes storing,
    credential-like items stay masked/ineligible, the sole
    gateway stays fail-closed, Shared happens only with explicit
    grantees + the Allow once tap, Personal never widens, audit
    and status stay metadata/counts-only;
  * native ChatGPT export shape: user messages on the live
    branch (parent chain to current_node) only - abandoned
    edit branches, assistant/system messages and visually
    hidden messages never become items;
  * native Claude export shape: human messages on the live
    branch (parent chain to current_leaf_message_uuid) only,
    text blocks preferred over the flattened text field,
    thinking/tool blocks excluded;
  * malformed/mixed native shapes refuse whole (no guessed
    shapes); the ZIP itself stays unsupported (users extract
    conversations.json first); no cloud login/API/network in
    the import path, never labelled Connect;
  * repo guards unchanged: notices hash, exactly one .handle(,
    locked token hexes, zero new MotionFeel.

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

OWNER = "jumi-a"
PEER = "jumi-b"
STRANGER = "jumi-stranger"
PROJECT = "proj-85"
SENTINEL = "slice85-sentinel-3k"
CRED = "hunter85sentinel"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"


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


def _node(parent, children, role=None, parts=None, content_type="text",
          hidden=False):
    message = None
    if role is not None:
        message = {
            "author": {"role": role},
            "content": {"content_type": content_type, "parts": parts or []},
            "metadata": {"is_visually_hidden_from_conversation": hidden},
        }
    return {"parent": parent, "children": children, "message": message}


def _chatgpt_data():
    mapping = {
        "root": _node(None, ["sys", "u-old"]),
        "sys": _node("root", ["u-live"], "system",
                     ["system prompt " + SENTINEL]),
        "u-old": _node("root", [], "user", ["abandoned prompt " + SENTINEL]),
        "u-live": _node(
            "sys", ["a-live"], "user",
            ["live branch prompt", {"content_type": "image_asset_pointer"},
             "second part"],
            content_type="multimodal_text"),
        "a-live": _node("u-live", ["u-hidden"], "assistant",
                        ["assistant answer " + SENTINEL]),
        "u-hidden": _node("a-live", ["a-end"], "user", ["hidden words"],
                          hidden=True),
        "a-end": _node("u-hidden", [], "assistant", ["final answer"]),
    }
    return [{"id": "conv-1", "title": "Live", "current_node": "a-end",
             "mapping": mapping}]


def _claude_data():
    return [{
        "uuid": "conv-1",
        "name": "Live chat",
        "current_leaf_message_uuid": "m3",
        "chat_messages": [
            {"uuid": "m-old", "parent_message_uuid": "root-zero",
             "sender": "human", "text": "abandoned claude " + SENTINEL,
             "content": [{"type": "text",
                          "text": "abandoned claude " + SENTINEL}]},
            {"uuid": "m1", "parent_message_uuid": "root-zero",
             "sender": "human", "text": "claude live line",
             "content": [{"type": "thinking", "text": "thinking " + SENTINEL},
                         {"type": "text", "text": "claude live line"}]},
            {"uuid": "m2", "parent_message_uuid": "m1",
             "sender": "assistant", "text": "assistant claude reply",
             "content": [{"type": "text", "text": "assistant claude reply"}]},
            {"uuid": "m3", "parent_message_uuid": "m2", "sender": "human",
             "text": "second live line",
             "content": [{"type": "tool_use", "name": "x"},
                         {"type": "text", "text": "second live line"}]},
        ],
    }]


# -- native shapes ------------------------------------------------------------


def test_native_chatgpt_live_branch_user_only():
    ok, reason, fmt, items = parse_manual_import(
        "file", json.dumps(_chatgpt_data()), "conversations.json")
    assert (ok, fmt) == (True, "chatgpt_json"), reason
    assert items == ["live branch prompt\n\nsecond part"]
    assert SENTINEL not in repr(items)

    store, _gw, service = _service()
    prev = service.preview("file", json.dumps(_chatgpt_data()),
                           "conversations.json")
    assert prev["ok"] is True and prev["count"] == 1 and prev["has_pending"]
    assert store.count(OWNER) == 0  # preview stored nothing
    result = service.approve_once(prev["preview_id"], "personal", [1],
                                  confirmed_by_owner=True)
    assert result["ok"] is True and result["stored_count"] == 1
    assert _texts(store, OWNER, "live branch") == [
        "live branch prompt\n\nsecond part"]
    assert _texts(store, OWNER, SENTINEL) == []
    assert _texts(store, PEER, "live branch") == []


def test_native_claude_live_branch_human_only():
    ok, reason, fmt, items = parse_manual_import(
        "file", json.dumps(_claude_data()), "conversations.json")
    assert (ok, fmt) == (True, "claude_json"), reason
    assert items == ["claude live line", "second live line"]
    assert SENTINEL not in repr(items)

    store, _gw, service = _service()
    prev = service.preview("file", json.dumps(_claude_data()),
                           "conversations.json")
    assert prev["ok"] is True and prev["count"] == 2
    assert store.count(OWNER) == 0
    result = service.approve_once(prev["preview_id"], "temporary", [2],
                                  ttl_seconds=86400, confirmed_by_owner=True)
    assert result["ok"] is True and result["stored_count"] == 1
    assert _texts(store, OWNER, "second live") == ["second live line"]
    assert _scopes(store, OWNER, "second live") == ["temporary"]
    assert _texts(store, PEER, "second live") == []


def test_native_credential_user_line_masked_never_stored():
    data = [{"current_node": "u1", "mapping": {
        "root": _node(None, ["u1"]),
        "u1": _node("root", [], "user",
                    ["password: " + CRED, "clean line"]),
    }}]
    store, _gw, service = _service()
    prev = service.preview("file", json.dumps(data), "conversations.json")
    assert prev["ok"] is True and prev["format"] == "chatgpt_json"
    assert prev["eligible_count"] == 0
    assert MASKED_ITEM in prev["items_text"]
    assert CRED not in prev["items_text"]
    refused = service.approve_once(prev["preview_id"], "personal", [1],
                                   confirmed_by_owner=True)
    assert refused["ok"] is False
    assert refused["reason"] == "ineligible_item_selected"
    assert store.count(OWNER) == 0
    assert CRED not in repr(service.audit_events())


def test_native_malformed_shapes_refused_whole():
    no_current = [{"mapping": {"u1": _node(None, [], "user", ["x"])}}]
    bad_current = _chatgpt_data()
    bad_current[0]["current_node"] = "missing-node"
    bad_claude = [{"chat_messages": {"not": "a list"}}]
    mixed = [_chatgpt_data()[0], _claude_data()[0]]
    bad_node = _chatgpt_data()
    bad_node[0]["mapping"]["a-live"] = "not-a-node"
    for data in (no_current, bad_current, bad_claude, mixed, bad_node):
        ok, reason, _fmt, items = parse_manual_import(
            "file", json.dumps(data), "conversations.json")
        assert (ok, reason, items) == (False, "malformed_json", []), reason
    # The service path stores nothing for a refused native shape.
    store, _gw, service = _service()
    prev = service.preview("file", json.dumps(mixed), "conversations.json")
    assert prev["ok"] is False and prev["has_pending"] is False
    assert store.count(OWNER) == 0


# -- picker params through the bridge ------------------------------------------


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


def _bridge_setup():
    _bridge_reset()
    store = ScopedMemoryStore()
    gateway = PermissionGateway("local")
    store.set_permission_gateway(gateway)
    android_bridge._SCOPED_MEMORY = store
    android_bridge._PERMISSION_GATEWAY = gateway
    android_bridge._OWNER = "local"
    return store


def test_bridge_project_picker_params_end_to_end():
    store = _bridge_setup()
    try:
        prev = android_bridge.manual_import_preview(
            "paste", "project picker line " + SENTINEL + "\n", "")
        assert prev["ok"] is True and prev["stored_count"] == 0
        assert store.count("local") == 0
        result = android_bridge.manual_import_approve_once(
            prev["preview_id"], "project", "1", PROJECT,
            "", "local," + PEER, "")
        assert result["ok"] is True, result
        assert result["destination"] == "project"
        assert result["stored_count"] == 1
        assert SENTINEL not in repr(result)
        assert SENTINEL not in repr(
            android_bridge._MANUAL_IMPORT_SERVICE.audit_events())
        store.set_permission_gateway(None)  # visibility rule, as slice 71
        assert _texts(store, PEER, "project picker") == [
            "project picker line " + SENTINEL]
        assert _texts(store, STRANGER, "project picker") == []
        assert _scopes(store, "local", "project picker") == ["project"]
    finally:
        _bridge_reset()


def test_bridge_project_without_owner_refused_then_correct_ok():
    store = _bridge_setup()
    try:
        prev = android_bridge.manual_import_preview(
            "paste", "project guard line\n", "")
        refused = android_bridge.manual_import_approve_once(
            prev["preview_id"], "project", "1", PROJECT, "", PEER, "")
        assert refused["ok"] is False
        assert refused["reason"] == "bad_project_destination"
        assert store.count("local") == 0
        # Preview intact after the refusal; correct params store.
        assert android_bridge.manual_import_status()["has_pending"] is True
        result = android_bridge.manual_import_approve_once(
            prev["preview_id"], "project", "1", PROJECT, "",
            "local," + PEER, "")
        assert result["ok"] is True and result["stored_count"] == 1
    finally:
        _bridge_reset()


def test_bridge_shared_picker_params_never_silent():
    store = _bridge_setup()
    try:
        prev = android_bridge.manual_import_preview(
            "paste", "shared picker line " + SENTINEL + "\n", "")
        # No grantees typed: refused, nothing stored, preview intact.
        refused = android_bridge.manual_import_approve_once(
            prev["preview_id"], "shared", "1", "", "", "", "")
        assert refused["ok"] is False
        assert refused["reason"] == "bad_shared_destination"
        assert store.count("local") == 0
        # Owner-only grantee list is filtered to empty: refused.
        refused = android_bridge.manual_import_approve_once(
            prev["preview_id"], "shared", "1", "", "local", "", "")
        assert refused["ok"] is False
        assert refused["reason"] == "bad_shared_destination"
        assert store.count("local") == 0
        result = android_bridge.manual_import_approve_once(
            prev["preview_id"], "shared", "1", "", PEER, "", "")
        assert result["ok"] is True and result["destination"] == "shared"
        assert SENTINEL not in repr(result)
        store.set_permission_gateway(None)
        assert _texts(store, PEER, "shared picker") == [
            "shared picker line " + SENTINEL]
        assert _texts(store, STRANGER, "shared picker") == []
    finally:
        _bridge_reset()


def test_bridge_temporary_ttl_path_stores():
    store = _bridge_setup()
    try:
        prev = android_bridge.manual_import_preview(
            "paste", "temporary picker line\n", "")
        # The old UI never sent a TTL: refused whole, nothing stored.
        refused = android_bridge.manual_import_approve_once(
            prev["preview_id"], "temporary", "1", "", "", "", "")
        assert refused["ok"] is False
        assert refused["reason"] == "bad_temporary_destination"
        assert store.count("local") == 0
        result = android_bridge.manual_import_approve_once(
            prev["preview_id"], "temporary", "1", "", "", "", "86400")
        assert result["ok"] is True and result["stored_count"] == 1
        assert _scopes(store, "local", "temporary picker") == ["temporary"]
        assert _texts(store, PEER, "temporary picker") == []
    finally:
        _bridge_reset()


def test_personal_never_widens_with_stray_params():
    store, _gw, service = _service()
    prev = service.preview("paste", "personal only line " + SENTINEL + "\n", "")
    result = service.approve_once(
        prev["preview_id"], "personal", [1], project_id=PROJECT,
        shared_with=[PEER], participants=[OWNER, PEER],
        confirmed_by_owner=True)
    assert result["ok"] is True and result["destination"] == "personal"
    store.set_permission_gateway(None)
    assert _texts(store, OWNER, "personal only") == [
        "personal only line " + SENTINEL]
    assert _texts(store, PEER, "personal only") == []
    assert _texts(store, STRANGER, "personal only") == []
    assert _scopes(store, OWNER, "personal only") == ["personal"]


def test_bridge_native_status_counts_only_and_handle_cannot_reach():
    store = _bridge_setup()
    try:
        prev = android_bridge.manual_import_preview(
            "file", json.dumps(_chatgpt_data()), "conversations.json")
        assert prev["ok"] is True and prev["format"] == "chatgpt_json"
        assert prev["count"] == 1 and prev["stored_count"] == 0
        status = android_bridge.manual_import_status()
        assert status["has_pending"] is True and status["count"] == 1
        assert status["items_text"] == ""
        assert SENTINEL not in repr(status)
        android_bridge.handle("import my chatgpt export please")
        assert store.count("local") == 0
        assert android_bridge.manual_import_status()["has_pending"] is True
        denied = android_bridge.manual_import_deny(prev["preview_id"])
        assert denied["ok"] is True and store.count("local") == 0
    finally:
        _bridge_reset()


# -- Kotlin surface + repo guards ----------------------------------------------


def _read(rel):
    return (_root() / rel).read_text()


def test_kotlin_project_shared_picker_surface():
    kt = "platform/android-voice/app/src/main/java/dev/jumi/voice"
    bridge_kt = _read(f"{kt}/JumiCoreBridge.kt")
    for needle in ("projectId: String", "sharedWithText: String",
                   "participantsText: String", "ttlSeconds: String"):
        assert needle in bridge_kt, needle
    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        text = _read(f"{kt}/{host}")
        assert "projectId, sharedWithText, participantsText" in text, host
        assert 'selectedIdsText, "", "", "", ""' not in text, host

    main = _read(f"{kt}/MainActivity.kt")
    # Destination label covers all four, never falls through to
    # Personal for Project/Shared.
    label_start = main.index("private fun manualImportDestinationLabel")
    label = main[label_start:main.index("private fun renderImportPreview",
                                        label_start)]
    assert '"project" ->' in label and '"shared" ->' in label
    # Handler sends only the chosen destination's params + TTLfix.
    h_start = main.index("private fun approveManualImportOnce")
    handler = main[h_start:main.index("private fun denyManualImport",
                                      h_start)]
    assert handler.count('destination == "project"') >= 2
    assert handler.count('destination == "shared"') >= 1
    assert '"86400"' in handler
    assert "sharedWithText, participantsText, ttlSeconds" in handler
    assert "addChatBubble" not in handler

    # Panel: Project/Shared buttons + their param inputs under the
    # same Save result to label, stacked before Allow/Deny.
    seg_start = main.index("val importMemoryButton")
    seg = main[seg_start:main.index("val learningIntroText", seg_start)]
    for needle in ("R.string.import_dest_project",
                   "R.string.import_dest_shared",
                   "R.string.import_project_hint",
                   "R.string.import_participants_hint",
                   "R.string.import_shared_with_hint",
                   'importDestination = "project"',
                   'importDestination = "shared"',
                   "importProjectIdInput", "importParticipantsInput",
                   "importSharedWithInput"):
        assert needle in seg, needle
    assert seg.count("dp(48)") >= 18
    assert seg.count("contentDescription") >= 10
    save_at = seg.index("val importSaveLabel")
    assert seg.index("val importProjectButton") > save_at
    assert seg.index("val importSharedButton") > save_at
    # No motion on the permission/secure/import surfaces.
    assert main.count("MotionFeel.") == 7

    asm = main.index("rows.addView(importPersonalButton)")
    order = [main.index(name, asm) for name in (
        "rows.addView(importTemporaryButton)",
        "rows.addView(importProjectButton)",
        "rows.addView(importSharedButton)",
        "rows.addView(importProjectIdInput)",
        "rows.addView(importParticipantsInput)",
        "rows.addView(importSharedWithInput)",
        "rows.addView(importAllowOnceButton)",
        "rows.addView(importDenyButton)",
    )]
    assert order == sorted(order)


def test_strings_tokens_guards_and_no_network_slice85():
    strings_xml = _read(
        "platform/android-voice/app/src/main/res/values/strings.xml")
    for name in ("import_dest_project", "import_dest_shared",
                 "import_project_hint", "import_participants_hint",
                 "import_shared_with_hint", "import_dest_personal",
                 "import_dest_temporary", "import_allow_once"):
        assert f'name="{name}"' in strings_xml, name
    # Locked tokens unchanged (hex presence in colors.xml).
    colors = _read(
        "platform/android-voice/app/src/main/res/values/colors.xml").lower()
    for hex_value in ("000000", "1c1c1e", "19191f", "2a2a34", "8b5cf6",
                      "22d3ee", "34d399", "fbbf24", "fb7185", "ffffff",
                      "a1a1aa", "8d8d9a"):  # Slice 87 owner A: was "737380"
        assert hex_value in colors, hex_value

    main = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt")
    assert main.count(".handle(") == 1

    notices = _root() / "THIRD_PARTY_NOTICES.md"
    raw = notices.read_bytes()
    assert len(raw) == 330095
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256

    workflow = _read(".github/workflows/android-build.yml")
    assert "test_beast_slice85.py" in _discovered_test_names()

    source = _read(
        "platform/android-voice/app/src/main/python/jumi_runtime/manual_import.py")
    for needle in ("import socket", "urllib", "http.client", "requests",
                   "httpx", "urlopen"):
        assert needle not in source, needle
