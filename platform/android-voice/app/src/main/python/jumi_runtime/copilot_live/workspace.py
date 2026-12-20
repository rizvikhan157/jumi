"""Live View + Independent Workspace state manager for Jumi Copilot.

Three modes:
- BACKGROUND: local reasoning/files/repo analysis/supported execution/scheduling.
- INDEPENDENT_WORKSPACE: isolated project env, pause/resume/cancel, no personal memory by default.
- SHARED_SCREEN: explicit consent, visible preview token, user takeover, immediate stop,
  no simultaneous conflicting input.

Never exposes hidden reasoning/chain-of-thought in Live Action Timeline.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Mapping

from ..phone_control.audit import redact_payload


class CopilotMode(str, Enum):
    BACKGROUND = "background"
    INDEPENDENT_WORKSPACE = "independent_workspace"
    SHARED_SCREEN = "shared_screen"


class WorkspaceStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    USER_CONTROL = "user_control"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    STOPPED_REVOKED = "stopped_revoked"
    FAILED = "failed"


class ControlOwner(str, Enum):
    JUMI = "jumi"
    USER = "user"


_HIDDEN_REASONING_KEYS = frozenset({"hidden_reasoning", "thought", "thoughts", "cot", "chain_of_thought", "scratchpad"})

#: Workspace states where no control may resurrect or mutate the workspace.
#: FAILED is deliberately absent: a failed workspace may resume/retry.
TERMINAL_WORKSPACE_STATUSES = frozenset(
    {WorkspaceStatus.COMPLETED, WorkspaceStatus.CANCELLED, WorkspaceStatus.STOPPED_REVOKED}
)

#: Honest Live Workspace preview states (mirror the Kotlin contract).
PREVIEW_STATE_UNAVAILABLE = "unavailable"
PREVIEW_STATE_CONSENT_REQUIRED = "consent_required"
PREVIEW_STATE_VISIBLE_LIVE = "visible_live"
PREVIEW_STATE_STOPPED = "stopped"


def _sanitize_receipt(raw: Mapping[str, Any]) -> dict[str, Any]:
    cleaned = {k: v for k, v in raw.items() if str(k).lower() not in _HIDDEN_REASONING_KEYS}
    return dict(redact_payload(cleaned))


@dataclass
class LiveTimelineEvent:
    step_index: int
    timestamp_epoch: float
    label: str
    status: str
    permission_detail: str
    local_execution: bool
    activity_receipt: dict[str, Any]


@dataclass
class CopilotWorkspaceRecord:
    workspace_id: str
    title: str
    mode: CopilotMode
    status: WorkspaceStatus = WorkspaceStatus.IDLE
    control_owner: ControlOwner = ControlOwner.JUMI
    current_step: str = ""
    completed_steps: list[str] = field(default_factory=list)
    timeline: list[LiveTimelineEvent] = field(default_factory=list)
    allow_personal_memory: bool = False
    shared_screen_consent: bool = False
    shared_screen_preview_active: bool = False
    respect_battery_saver: bool = True
    max_memory_mb: int = 256
    created_at_epoch: float = field(default_factory=time.time)
    updated_at_epoch: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["mode"] = self.mode.value
        d["status"] = self.status.value
        d["control_owner"] = self.control_owner.value
        return d

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "CopilotWorkspaceRecord":
        events = [LiveTimelineEvent(**e) for e in data.get("timeline", [])]
        return cls(
            workspace_id=str(data["workspace_id"]),
            title=str(data["title"]),
            mode=CopilotMode(str(data["mode"])),
            status=WorkspaceStatus(str(data["status"])),
            control_owner=ControlOwner(str(data["control_owner"])),
            current_step=str(data.get("current_step", "")),
            completed_steps=list(data.get("completed_steps", [])),
            timeline=events,
            allow_personal_memory=bool(data.get("allow_personal_memory", False)),
            shared_screen_consent=bool(data.get("shared_screen_consent", False)),
            shared_screen_preview_active=bool(data.get("shared_screen_preview_active", False)),
            respect_battery_saver=bool(data.get("respect_battery_saver", True)),
            max_memory_mb=int(data.get("max_memory_mb", 256)),
            created_at_epoch=float(data.get("created_at_epoch", time.time())),
            updated_at_epoch=float(data.get("updated_at_epoch", time.time())),
        )


class CopilotLiveManager:
    """Manages active Copilot workspaces, timeline receipts, controls, and local persistence."""

    def __init__(self, state_path: Path, *, app_private_root: Path | None = None) -> None:
        self.state_path = state_path.resolve()
        if app_private_root is not None:
            root = app_private_root.resolve()
            if not self.state_path.is_relative_to(root):
                raise ValueError("Copilot state path must reside inside app-private storage.")
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self._workspaces: dict[str, CopilotWorkspaceRecord] = {}
        self.load_state()

    def create_workspace(
        self,
        *,
        title: str,
        mode: CopilotMode,
        shared_screen_consent: bool = False,
        allow_personal_memory: bool = False,
    ) -> CopilotWorkspaceRecord:
        if mode == CopilotMode.SHARED_SCREEN and not shared_screen_consent:
            raise PermissionError("SHARED_SCREEN mode requires explicit per-session consent.")
        # Independent workspace denies personal memory by default.
        effective_memory = allow_personal_memory if mode == CopilotMode.BACKGROUND else False

        ws = CopilotWorkspaceRecord(
            workspace_id=uuid.uuid4().hex[:12],
            title=title.strip() or "Untitled Workspace",
            mode=mode,
            status=WorkspaceStatus.RUNNING,
            control_owner=ControlOwner.JUMI,
            allow_personal_memory=effective_memory,
            shared_screen_consent=shared_screen_consent if mode == CopilotMode.SHARED_SCREEN else False,
            shared_screen_preview_active=(mode == CopilotMode.SHARED_SCREEN and shared_screen_consent),
        )
        self._workspaces[ws.workspace_id] = ws
        self.save_state()
        return ws

    def _require(self, workspace_id: str) -> CopilotWorkspaceRecord:
        ws = self._workspaces.get(workspace_id)
        if ws is None:
            raise KeyError(f"Unknown workspace: {workspace_id}")
        return ws

    def record_step(
        self,
        workspace_id: str,
        *,
        label: str,
        status: str,
        permission_detail: str,
        activity_receipt: Mapping[str, Any],
        local_execution: bool = True,
    ) -> LiveTimelineEvent:
        ws = self._require(workspace_id)
        if ws.status in {WorkspaceStatus.CANCELLED, WorkspaceStatus.STOPPED_REVOKED}:
            raise RuntimeError(f"Cannot record step on stopped workspace ({ws.status.value}).")

        event = LiveTimelineEvent(
            step_index=len(ws.timeline) + 1,
            timestamp_epoch=time.time(),
            label=label,
            status=status,
            permission_detail=permission_detail,
            local_execution=local_execution,
            activity_receipt=_sanitize_receipt(activity_receipt),
        )
        ws.timeline.append(event)
        if status == "completed":
            ws.completed_steps.append(label)
        ws.current_step = label if status == "active" else ws.current_step
        ws.updated_at_epoch = event.timestamp_epoch
        self.save_state()
        return event

    def pause(self, workspace_id: str) -> CopilotWorkspaceRecord:
        ws = self._require(workspace_id)
        if ws.status in TERMINAL_WORKSPACE_STATUSES:
            raise RuntimeError(f"Cannot pause a finished workspace ({ws.status.value}).")
        if ws.status == WorkspaceStatus.PAUSED:
            return ws
        ws.status = WorkspaceStatus.PAUSED
        ws.updated_at_epoch = time.time()
        self.save_state()
        return ws

    def resume(self, workspace_id: str) -> CopilotWorkspaceRecord:
        ws = self._require(workspace_id)
        if ws.status == WorkspaceStatus.STOPPED_REVOKED:
            raise PermissionError("Cannot resume a workspace stopped by permission revocation.")
        if ws.status in {WorkspaceStatus.CANCELLED, WorkspaceStatus.COMPLETED}:
            raise RuntimeError(f"Cannot resume a finished workspace ({ws.status.value}).")
        if ws.status == WorkspaceStatus.RUNNING:
            return ws
        if ws.mode == CopilotMode.SHARED_SCREEN and not ws.shared_screen_consent:
            raise PermissionError("SHARED_SCREEN consent is required to resume.")
        ws.control_owner = ControlOwner.JUMI
        ws.status = WorkspaceStatus.RUNNING
        ws.updated_at_epoch = time.time()
        self.save_state()
        return ws

    def stop(self, workspace_id: str) -> CopilotWorkspaceRecord:
        ws = self._require(workspace_id)
        # Idempotent: stopping an already-finished workspace is a no-op and
        # never rewrites STOPPED_REVOKED/COMPLETED into CANCELLED.
        if ws.status in TERMINAL_WORKSPACE_STATUSES:
            return ws
        ws.status = WorkspaceStatus.CANCELLED
        ws.shared_screen_consent = False
        ws.shared_screen_preview_active = False
        ws.control_owner = ControlOwner.USER
        ws.updated_at_epoch = time.time()
        self.save_state()
        return ws

    def take_control(self, workspace_id: str) -> CopilotWorkspaceRecord:
        """Give exclusive input control to the user (prevents conflicting input)."""
        ws = self._require(workspace_id)
        if ws.status in TERMINAL_WORKSPACE_STATUSES:
            raise RuntimeError(f"Cannot take control of a finished workspace ({ws.status.value}).")
        ws.control_owner = ControlOwner.USER
        ws.status = WorkspaceStatus.USER_CONTROL
        ws.updated_at_epoch = time.time()
        self.save_state()
        return ws

    def continue_in_background(self, workspace_id: str) -> CopilotWorkspaceRecord:
        """Transition workspace to BACKGROUND mode cleanly without screen recording."""
        ws = self._require(workspace_id)
        if ws.status == WorkspaceStatus.STOPPED_REVOKED:
            raise PermissionError("Cannot continue revoked workspace.")
        if ws.status in {WorkspaceStatus.CANCELLED, WorkspaceStatus.COMPLETED}:
            raise RuntimeError(f"Cannot continue a finished workspace ({ws.status.value}).")
        ws.mode = CopilotMode.BACKGROUND
        ws.shared_screen_consent = False
        ws.shared_screen_preview_active = False
        ws.control_owner = ControlOwner.JUMI
        ws.status = WorkspaceStatus.RUNNING
        ws.updated_at_epoch = time.time()
        self.save_state()
        return ws

    def request_input(self, workspace_id: str, *, actor: ControlOwner) -> tuple[bool, str]:
        """Prevent simultaneous conflicting input in SHARED_SCREEN and USER_CONTROL states."""
        ws = self._require(workspace_id)
        if ws.status in {WorkspaceStatus.PAUSED, WorkspaceStatus.CANCELLED, WorkspaceStatus.STOPPED_REVOKED}:
            return False, f"workspace_{ws.status.value}"
        if ws.control_owner != actor:
            return False, f"input_locked_by_{ws.control_owner.value}"
        return True, "input_allowed"

    def revoke_all_and_stop(self) -> int:
        """Immediately stop every active workspace on permission revoke."""
        count = 0
        for ws in self._workspaces.values():
            if ws.status not in {WorkspaceStatus.COMPLETED, WorkspaceStatus.CANCELLED, WorkspaceStatus.STOPPED_REVOKED}:
                ws.status = WorkspaceStatus.STOPPED_REVOKED
                ws.shared_screen_consent = False
                ws.shared_screen_preview_active = False
                ws.control_owner = ControlOwner.USER
                ws.updated_at_epoch = time.time()
                count += 1
        self.save_state()
        return count

    def list_workspaces(self) -> list[CopilotWorkspaceRecord]:
        return list(self._workspaces.values())

    def get_workspace(self, workspace_id: str) -> CopilotWorkspaceRecord:
        return self._require(workspace_id)

    def save_state(self) -> None:
        payload = {wid: ws.to_dict() for wid, ws in self._workspaces.items()}
        tmp_path = self.state_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(payload, sort_keys=True, indent=2), encoding="utf-8")
        tmp_path.replace(self.state_path)

    def load_state(self) -> None:
        if not self.state_path.exists():
            return
        raw = json.loads(self.state_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            self._workspaces = {str(k): CopilotWorkspaceRecord.from_dict(v) for k, v in raw.items()}
