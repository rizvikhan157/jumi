"""Android entry point for the embedded jumi_core runtime.

``JumiRuntime.kt`` resolves the module ``jumi_runtime.android_bridge`` and calls
``handle(command, locked)`` / ``confirm(token, locked)`` / ``decline(token)``,
each returning a dict with ``spoken``, ``status`` and ``pending_token``.

This module owns process-level state (the open JumiApplication and the pending
confirmation queue) and nothing else. All planning, permission and execution
stay in ``jumi_core``.
"""

from __future__ import annotations

import os
import threading
from typing import Any

from jumi_core.application import JumiApplication
from jumi_core.voice_bridge import VoiceBridge

_LOCK = threading.Lock()
_BRIDGE: VoiceBridge | None = None


def _data_root() -> str:
    """Writable app-private directory supplied by the Kotlin side."""
    root = os.environ.get("JUMI_DATA_DIR")
    if not root:
        # Chaquopy sets ANDROID_PRIVATE; fall back to cwd so the module is
        # importable in a plain CPython test run.
        root = os.environ.get("ANDROID_PRIVATE") or os.path.join(os.getcwd(), "jumi_data")
    os.makedirs(root, exist_ok=True)
    return root


def _bridge() -> VoiceBridge:
    global _BRIDGE
    with _LOCK:
        if _BRIDGE is None:
            root = _data_root()
            app = JumiApplication(
                notes_dir=os.path.join(root, "notes"),
                log_path=os.path.join(root, "audit", "actions.jsonl"),
                workspace_dir=os.path.join(root, "workspace"),
                reminders_dir=os.path.join(root, "reminders"),
            )
            _BRIDGE = VoiceBridge(app)
        return _BRIDGE


def _reply(value: dict[str, Any]) -> dict[str, Any]:
    return {
        "spoken": str(value.get("spoken", "")),
        "status": str(value.get("status", "failed")),
        "pending_token": value.get("pending_token"),
    }


def handle(command: Any, locked: Any = False) -> dict[str, Any]:
    return _reply(_bridge().handle(command, bool(locked)))


def confirm(token: Any, locked: Any = False) -> dict[str, Any]:
    return _reply(_bridge().confirm(token, bool(locked)))


def decline(token: Any) -> dict[str, Any]:
    return _reply(_bridge().decline(token))


def is_ready() -> bool:
    """Cheap readiness probe used by the Kotlin transport before first use."""
    try:
        _bridge()
        return True
    except Exception:
        return False
