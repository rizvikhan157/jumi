"""Slice 142: default-deny fast-action host dispatch and honest outcomes."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / "platform/android-voice/app/src/main/python"))

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.fast_actions import SimpleCommandKillSwitch  # noqa: E402


def _install_local_gate(monkeypatch):
    monkeypatch.setattr(android_bridge, "_OWNER", "local")
    monkeypatch.setattr(android_bridge, "_GATEWAY_OPT_OUT", False)
    monkeypatch.setattr(
        android_bridge, "_PERMISSION_GATEWAY", PermissionGateway(owner_id="local")
    )
    monkeypatch.setattr(
        android_bridge, "_FAST_KILL_SWITCH", SimpleCommandKillSwitch()
    )
    monkeypatch.setattr(android_bridge, "_FAST_ACTION_AUDIT", [])


def test_no_gateway_blocks_fast_action_and_logs_only_reason(monkeypatch):
    monkeypatch.setattr(android_bridge, "_GATEWAY_OPT_OUT", False)
    monkeypatch.setattr(android_bridge, "_PERMISSION_GATEWAY", None)
    monkeypatch.setattr(android_bridge, "_NETWORK_LEDGER", None)
    monkeypatch.setattr(android_bridge, "_OWNER", "local")
    monkeypatch.setattr(
        android_bridge, "_FAST_KILL_SWITCH", SimpleCommandKillSwitch()
    )
    monkeypatch.setattr(android_bridge, "_FAST_ACTION_AUDIT", [])
    calls = []
    monkeypatch.setattr(android_bridge, "_FAST_ACTION_DISPATCHER", lambda *args: calls.append(args))

    reply = android_bridge._fast_action_reply("set alarm for 07:30")

    assert reply["status"] == "blocked"
    assert calls == []
    assert android_bridge.fast_action_audit() == [{
        "action": "alarm", "status": "blocked",
        "reason": "permission_gateway_unavailable",
    }]


def test_system_confirmation_handoff_is_not_reported_as_completed(monkeypatch):
    _install_local_gate(monkeypatch)
    seen = []

    class Host:
        def dispatch(self, action, params_json):
            seen.append((action, json.loads(params_json)))
            return json.dumps({"ok": True, "reason": "confirmation_ui_opened"})

    assert android_bridge.configure_fast_action_dispatcher(Host())["configured"]
    reply = android_bridge._fast_action_reply("set alarm for 07:30")

    assert seen == [(
        "alarm", {
            "intent_action": "SET_ALARM",
            "android_intent": "android.intent.action.SET_ALARM",
            "hour": 7,
            "minute": 30,
            "skip_ui": False,
        },
    )]
    assert reply["status"] == "succeeded"
    assert "not complete yet" in reply["spoken"]
    assert android_bridge.fast_action_audit() == [{
        "action": "alarm", "status": "succeeded",
        "reason": "confirmation_ui_opened",
    }]


def test_note_and_link_adapters_keep_content_out_of_audit(monkeypatch):
    _install_local_gate(monkeypatch)

    class Writer:
        def write(self, filename, text):
            assert filename.startswith("quick_note_")
            assert text == "private note words"
            return "stored note"

    monkeypatch.setattr(android_bridge, "_LOCAL_NOTE_WRITER", Writer())
    note_reply = android_bridge._fast_action_reply("take a note: private note words")
    assert note_reply["status"] == "succeeded"

    opened = []
    monkeypatch.setattr(android_bridge, "_BROWSER_OPENER", lambda url: opened.append(url) or True)
    link_reply = android_bridge._fast_action_reply("open https://example.com/path")
    assert link_reply["status"] == "succeeded"
    assert opened == ["https://example.com/path"]

    audit = android_bridge.fast_action_audit()
    assert [item["action"] for item in audit] == ["notes", "link"]
    serialized = json.dumps(audit)
    assert "private note words" not in serialized
    assert "example.com" not in serialized


def test_kotlin_host_has_only_allowlisted_system_intents():
    source = (
        ROOT
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/FastActionDispatcher.kt"
    ).read_text(encoding="utf-8")
    transport = (
        ROOT
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/ChaquopyVoiceTransport.kt"
    ).read_text(encoding="utf-8")
    assert '"alarm" -> alarmIntent(params)' in source
    assert '"timer" -> timerIntent(params)' in source
    assert '"calendar" -> calendarIntent(params)' in source
    assert '"settings" -> settingsIntent(params)' in source
    assert "AlarmClock.EXTRA_SKIP_UI, false" in source
    assert "confirmation_ui_opened" in source
    assert '"configure_fast_action_dispatcher"' in transport
    assert "startActivity(intent)" in source
