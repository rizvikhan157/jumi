"""Live Workspace renderer: real Copilot events -> honest viewer model.

This module invents nothing. Every field is derived from the persisted
CopilotLiveManager records (the single Execution Event Store feed seated
earlier):

- Timeline entries mirror the recorded LiveTimelineEvents, re-sanitized so
  no hidden reasoning can leak even from a hand-built record.
- Preview blocks (terminal output / file changes / test results) are
  extracted ONLY from receipt keys a real producer actually emitted
  (``terminal_output``/``terminal``/``stdout``, ``file_changes``/
  ``files_changed``, ``test_result``/``tests``). When no producer emits
  those keys today, the block list is empty and the viewer shows the
  structured timeline only — never a simulated screen.
- Agent activity is attributed ONLY when a receipt carries an
  ``agent``/``agent_role``/``role`` key; otherwise it is empty.
- Preview state mirrors the Kotlin contract: a visible live preview
  exists only for SHARED_SCREEN with explicit consent and an active
  preview surface; everything else is honestly unavailable/stopped.
- Controls availability mirrors the CopilotLiveManager guards exactly,
  so the UI can disable a control instead of offering a dead button.
"""

from __future__ import annotations

import json
from typing import Any, Mapping

from .workspace import (
    PREVIEW_STATE_CONSENT_REQUIRED,
    PREVIEW_STATE_STOPPED,
    PREVIEW_STATE_UNAVAILABLE,
    PREVIEW_STATE_VISIBLE_LIVE,
    TERMINAL_WORKSPACE_STATUSES,
    CopilotMode,
    CopilotWorkspaceRecord,
    WorkspaceStatus,
    _sanitize_receipt,
)

_TERMINAL_VALUES = frozenset(s.value for s in TERMINAL_WORKSPACE_STATUSES)

_TERMINAL_KEYS = ("terminal_output", "terminal", "stdout")
_FILE_KEYS = ("file_changes", "files_changed")
_TEST_KEYS = ("test_result", "tests")
_AGENT_KEYS = ("agent", "agent_role", "role")

_PREVIEW_TEXT_MAX = 2000


def _status_value(record: CopilotWorkspaceRecord) -> str:
    return record.status.value if isinstance(record.status, WorkspaceStatus) else str(record.status)


def _mode_value(record: CopilotWorkspaceRecord) -> str:
    return record.mode.value if isinstance(record.mode, CopilotMode) else str(record.mode)


def preview_state(record: CopilotWorkspaceRecord) -> str:
    """Honest preview state; mirrors CopilotLiveController.resolvePreviewState."""
    status = _status_value(record)
    if status in {"cancelled", "stopped_revoked"}:
        return PREVIEW_STATE_STOPPED
    if _mode_value(record) != CopilotMode.SHARED_SCREEN.value:
        return PREVIEW_STATE_UNAVAILABLE
    if not record.shared_screen_consent:
        return PREVIEW_STATE_CONSENT_REQUIRED
    if record.shared_screen_preview_active:
        return PREVIEW_STATE_VISIBLE_LIVE
    return PREVIEW_STATE_UNAVAILABLE


def agent_of(receipt: Mapping[str, Any]) -> str | None:
    for key in _AGENT_KEYS:
        value = receipt.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _preview_text(value: Any) -> str:
    if isinstance(value, str):
        text = value
    elif isinstance(value, (list, tuple)):
        text = "\n".join(str(item) for item in value)
    elif isinstance(value, Mapping):
        text = json.dumps(value, sort_keys=True, default=str)
    else:
        text = str(value)
    return text[:_PREVIEW_TEXT_MAX]


def preview_blocks(receipt: Mapping[str, Any]) -> list[dict[str, str]]:
    """Extract preview blocks only from keys a real producer emitted."""
    blocks: list[dict[str, str]] = []
    for kind, keys in (
        ("terminal", _TERMINAL_KEYS),
        ("files", _FILE_KEYS),
        ("tests", _TEST_KEYS),
    ):
        for key in keys:
            if key in receipt and receipt[key] not in (None, "", [], {}):
                blocks.append({"kind": kind, "text": _preview_text(receipt[key])})
                break
    return blocks


def timeline_entry(event: Any) -> dict[str, Any]:
    receipt = _sanitize_receipt(dict(getattr(event, "activity_receipt", {}) or {}))
    return {
        "step_index": int(getattr(event, "step_index", 0)),
        "label": str(getattr(event, "label", "")),
        "status": str(getattr(event, "status", "")),
        "permission_detail": str(getattr(event, "permission_detail", "")),
        "local_execution": bool(getattr(event, "local_execution", True)),
        "agent": agent_of(receipt),
        "preview_blocks": preview_blocks(receipt),
        "receipt_summary": json.dumps(receipt, sort_keys=True, default=str)[:300],
        "activity_receipt": receipt,
    }


def agent_activity(record: CopilotWorkspaceRecord) -> list[dict[str, Any]]:
    """Per-agent last action, derived only from attributed real events."""
    by_agent: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for entry in (timeline_entry(ev) for ev in record.timeline):
        agent = entry["agent"]
        if not agent:
            continue
        if agent not in by_agent:
            by_agent[agent] = {
                "agent": agent,
                "step_count": 0,
                "last_step_index": entry["step_index"],
                "last_label": entry["label"],
                "last_status": entry["status"],
            }
            order.append(agent)
        row = by_agent[agent]
        row["step_count"] += 1
        row["last_step_index"] = entry["step_index"]
        row["last_label"] = entry["label"]
        row["last_status"] = entry["status"]
    return [by_agent[name] for name in order]


def controls_availability(record: CopilotWorkspaceRecord) -> dict[str, bool]:
    """Mirror CopilotLiveManager guards so disabled = honestly unavailable."""
    status = _status_value(record)
    mode = _mode_value(record)
    terminal = status in _TERMINAL_VALUES
    shared_blocked = mode == CopilotMode.SHARED_SCREEN.value and not record.shared_screen_consent
    return {
        "watch": True,
        "pause": not terminal and status != WorkspaceStatus.PAUSED.value,
        "resume": (
            status in {
                WorkspaceStatus.PAUSED.value,
                WorkspaceStatus.USER_CONTROL.value,
                WorkspaceStatus.FAILED.value,
            }
            and not shared_blocked
        ),
        "stop": not terminal,
        "take_control": not terminal and status != WorkspaceStatus.USER_CONTROL.value,
        "continue_in_background": not terminal
        and not (mode == CopilotMode.BACKGROUND.value and status == WorkspaceStatus.RUNNING.value),
    }


def build_live_workspace_view(record: CopilotWorkspaceRecord) -> dict[str, Any]:
    """One workspace rendered for the Live Workspace screen + bridge."""
    entries = [timeline_entry(ev) for ev in record.timeline]
    return {
        "workspace_id": record.workspace_id,
        "title": record.title,
        "mode": _mode_value(record),
        "status": _status_value(record),
        "control_owner": (
            record.control_owner.value
            if hasattr(record.control_owner, "value")
            else str(record.control_owner)
        ),
        "current_step": record.current_step,
        "completed_steps": list(record.completed_steps),
        "completed_count": len(record.completed_steps),
        "total_steps": len(entries),
        "allow_personal_memory": bool(record.allow_personal_memory),
        "shared_screen_consent": bool(record.shared_screen_consent),
        "preview_active": bool(record.shared_screen_preview_active),
        "preview_state": preview_state(record),
        "data_location": "on_device_app_private",
        "file_access_scope": (
            "project_only"
            if _mode_value(record) == CopilotMode.INDEPENDENT_WORKSPACE.value
            else "app_private"
        ),
        "network_access": "not_used_by_workspace_state",
        "max_memory_mb": int(getattr(record, "max_memory_mb", 256)),
        "controls": controls_availability(record),
        "agent_activity": agent_activity(record),
        "timeline": entries,
    }


def build_live_workspace_views(
    records: list[CopilotWorkspaceRecord],
) -> list[dict[str, Any]]:
    return [build_live_workspace_view(record) for record in records]
