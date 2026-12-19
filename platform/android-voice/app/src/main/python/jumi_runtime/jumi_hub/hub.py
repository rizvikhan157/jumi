"""JumiHub: unified end-to-end Bangla/Banglish/English command router & master revoke controller.

Wires together:
- PhoneControlBridge (typed-plan -> permission -> local exec -> verify -> hash-chain audit)
- PocketRuntimeService + HttpsRepoTransport (repo-link -> inspect -> approve -> isolated run)
- CopilotLiveManager (3 modes, Live Action Timeline receipts, zero hidden reasoning)
- GroupMembershipStore (durable pinned members, separate per-project grants, QR-only privacy)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..copilot_live import CopilotLiveManager, CopilotMode
from ..network_groups import GroupMembershipStore
from ..phone_control import PermissionState, VoiceEntryRequest
from ..phone_control.bridge import PhoneControlBridge
from ..pocket_runtime.service import PocketRuntimeService
from ..pocket_runtime.transport import HttpsRepoTransport

_URL_RE = re.compile(r"https://[^\s;&|`$<>]+")
_LIMIT_MINUTES_RE = re.compile(r"(\d{1,3})\s*(?:min|mins|minute|minutes|মিনিট)", re.IGNORECASE)

_APP_PACKAGE_ALIASES: dict[str, str] = {
    "instagram": "com.instagram.android",
    "insta": "com.instagram.android",
    "youtube": "com.google.android.youtube",
    "facebook": "com.facebook.katana",
    "tiktok": "com.zhiliaoapp.musically",
    "whatsapp": "com.whatsapp",
    "ইনস্টাগ্রাম": "com.instagram.android",
    "ইউটিউব": "com.google.android.youtube",
    "ফেসবুক": "com.facebook.katana",
}


@dataclass(frozen=True)
class ParsedIntent:
    intent: str
    params: dict[str, Any] = field(default_factory=dict)
    raw_text: str = ""


@dataclass(frozen=True)
class CommandResult:
    intent: str
    status: str
    workspace_id: str | None
    detail: dict[str, Any]
    audit_chain_ok: bool


def parse_jumi_command(text: str) -> ParsedIntent:
    """Deterministic Bangla / Banglish / English intent parser (zero hallucination)."""
    raw = text.strip()
    low = raw.lower()

    if not raw:
        return ParsedIntent(intent="empty", raw_text=raw)

    if any(k in low for k in ("revoke all", "shob bondho", "stop everything", "সব বন্ধ")):
        return ParsedIntent(intent="revoke_all", raw_text=raw)

    if any(k in low for k in ("take control", "ami control", "control nao", "নিজে কন্ট্রোল")):
        return ParsedIntent(intent="copilot_take_control", raw_text=raw)

    if any(k in low for k in ("continue in background", "background e cholo", "ব্যাকগ্রাউন্ডে চলো")):
        return ParsedIntent(intent="copilot_continue_bg", raw_text=raw)

    if low in {"pause", "থামাও", "tham"} or "pause kor" in low:
        return ParsedIntent(intent="copilot_pause", raw_text=raw)

    if low in {"resume", "abar cholo", "আবার চলো"} or "resume kor" in low:
        return ParsedIntent(intent="copilot_resume", raw_text=raw)

    if any(k in low for k in ("accessibility settings", "usage access", "overlay settings", "settings toggle")):
        target = "accessibility"
        if "usage" in low:
            target = "usage_access"
        elif "overlay" in low:
            target = "overlay"
        return ParsedIntent(intent="open_settings_toggle", params={"target": target}, raw_text=raw)

    url_match = _URL_RE.search(raw)
    if url_match and any(k in low for k in ("repo", "github", "clone", "inspect", "check", "রিপো")):
        return ParsedIntent(intent="pocket_inspect_repo", params={"url": url_match.group(0)}, raw_text=raw)

    min_match = _LIMIT_MINUTES_RE.search(raw)
    if min_match and any(k in low for k in ("limit", "block", "লিমিট", "ব্লক")):
        pkg = ""
        for alias, package_name in _APP_PACKAGE_ALIASES.items():
            if alias in low:
                pkg = package_name
                break
        if pkg:
            return ParsedIntent(
                intent="set_distraction_rule",
                params={"package_name": pkg, "daily_limit_minutes": int(min_match.group(1))},
                raw_text=raw,
            )

    if any(k in low for k in ("voice", "mic", "মাইক", "ভয়েস")):
        return ParsedIntent(intent="check_voice_entry", raw_text=raw)

    return ParsedIntent(intent="unknown", raw_text=raw)


class JumiHub:
    """Single integrated entry point connecting all four Jumi subsystems."""

    def __init__(
        self,
        app_private_root: Path,
        *,
        owner_peer_id: str = "owner_local",
        repo_transport: HttpsRepoTransport | None = None,
        initial_permissions: PermissionState | None = None,
    ) -> None:
        self.root = app_private_root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.phone = PhoneControlBridge(
            audit_log_path=self.root / "audit.jsonl",
            app_private_root=self.root,
            permissions=initial_permissions,
        )
        self.copilot = CopilotLiveManager(
            self.root / "copilot_state.json",
            app_private_root=self.root,
        )
        self.groups = GroupMembershipStore(
            self.root / "group_members.json",
            app_private_root=self.root,
            owner_peer_id=owner_peer_id,
        )
        self.transport = repo_transport or HttpsRepoTransport()
        self.pocket = PocketRuntimeService(
            self.root / "pocket_workspaces",
            cloner=self.transport.fetch_and_extract,
        )

    def master_revoke_all(self) -> dict[str, Any]:
        """Atomically revoke phone control, stop all Copilot workspaces, and trip Pocket kill switch."""
        phone_res = self.phone.revoke_all()
        stopped_workspaces = self.copilot.revoke_all_and_stop()
        self.pocket.kill_workspace()
        ok, chain_status = self.phone.verify_audit_integrity()
        return {
            "revoked": phone_res["revoked"],
            "stopped_copilot_workspaces": stopped_workspaces,
            "pocket_kill_switch_tripped": True,
            "audit_chain_ok": ok,
            "audit_chain_status": chain_status,
        }

    def execute_command(
        self,
        text: str,
        *,
        active_workspace_id: str | None = None,
        voice_request: VoiceEntryRequest | None = None,
    ) -> CommandResult:
        parsed = parse_jumi_command(text)

        if parsed.intent == "revoke_all":
            detail = self.master_revoke_all()
            return CommandResult(
                intent=parsed.intent,
                status="revoked_all",
                workspace_id=active_workspace_id,
                detail=detail,
                audit_chain_ok=detail["audit_chain_ok"],
            )

        if parsed.intent == "open_settings_toggle":
            target = parsed.params["target"]
            intent_action = {
                "accessibility": "android.settings.ACCESSIBILITY_SETTINGS",
                "usage_access": "android.settings.USAGE_ACCESS_SETTINGS",
                "overlay": "android.settings.action.MANAGE_OVERLAY_PERMISSION",
            }[target]
            return CommandResult(
                intent=parsed.intent,
                status="settings_deep_link",
                workspace_id=active_workspace_id,
                detail={"target": target, "android_intent": intent_action, "silent_enable": False},
                audit_chain_ok=self.phone.verify_audit_integrity()[0],
            )

        if parsed.intent == "set_distraction_rule":
            ws = self.copilot.create_workspace(
                title=f"Limit {parsed.params['package_name']}",
                mode=CopilotMode.BACKGROUND,
            )
            res = self.phone.configure_distraction_rule(
                package_name=parsed.params["package_name"],
                daily_limit_minutes=parsed.params["daily_limit_minutes"],
                hard_block=True,
                enabled=True,
            )
            status = "configured" if res.get("configured") else f"blocked:{res.get('reason')}"
            self.copilot.record_step(
                ws.workspace_id,
                label="Apply distraction limit rule",
                status="completed" if res.get("configured") else "blocked",
                permission_detail="local_distraction_policy",
                activity_receipt=res,
            )
            return CommandResult(
                intent=parsed.intent,
                status=status,
                workspace_id=ws.workspace_id,
                detail=res,
                audit_chain_ok=self.phone.verify_audit_integrity()[0],
            )

        if parsed.intent == "pocket_inspect_repo":
            ws = self.copilot.create_workspace(
                title="Inspect GitHub Repo",
                mode=CopilotMode.INDEPENDENT_WORKSPACE,
                allow_personal_memory=False,
            )
            self.copilot.record_step(
                ws.workspace_id,
                label="Fetch and inspect repo",
                status="active",
                permission_detail="isolated_workspace_no_personal_memory",
                activity_receipt={"url": parsed.params["url"]},
            )
            try:
                card = self.pocket.submit_repo_link(parsed.params["url"])
            except Exception as exc:
                self.copilot.record_step(
                    ws.workspace_id,
                    label="Inspection blocked",
                    status="blocked",
                    permission_detail="fail_closed_transport",
                    activity_receipt={"error": str(exc)},
                )
                return CommandResult(
                    intent=parsed.intent,
                    status="blocked",
                    workspace_id=ws.workspace_id,
                    detail={"error": str(exc)},
                    audit_chain_ok=self.phone.verify_audit_integrity()[0],
                )
            self.copilot.record_step(
                ws.workspace_id,
                label="Compatibility & security report ready",
                status="completed",
                permission_detail="approval_required_before_run",
                activity_receipt={
                    "category": card.category,
                    "support_level": card.support_level,
                    "risk": card.security_overall_severity,
                },
            )
            return CommandResult(
                intent=parsed.intent,
                status="awaiting_user_approval",
                workspace_id=ws.workspace_id,
                detail={
                    "pocket_workspace_id": card.workspace_id,
                    "category": card.category,
                    "support_level": card.support_level,
                    "security_overall_severity": card.security_overall_severity,
                    "can_run": card.can_run,
                },
                audit_chain_ok=self.phone.verify_audit_integrity()[0],
            )

        if parsed.intent in {"copilot_pause", "copilot_resume", "copilot_take_control", "copilot_continue_bg"}:
            if not active_workspace_id:
                return CommandResult(
                    intent=parsed.intent,
                    status="missing_workspace_id",
                    workspace_id=None,
                    detail={"error": "No active workspace selected."},
                    audit_chain_ok=self.phone.verify_audit_integrity()[0],
                )
            if parsed.intent == "copilot_pause":
                ws = self.copilot.pause(active_workspace_id)
            elif parsed.intent == "copilot_resume":
                ws = self.copilot.resume(active_workspace_id)
            elif parsed.intent == "copilot_take_control":
                ws = self.copilot.take_control(active_workspace_id)
            else:
                ws = self.copilot.continue_in_background(active_workspace_id)
            return CommandResult(
                intent=parsed.intent,
                status=ws.status.value,
                workspace_id=ws.workspace_id,
                detail={"mode": ws.mode.value, "control_owner": ws.control_owner.value},
                audit_chain_ok=self.phone.verify_audit_integrity()[0],
            )

        if parsed.intent == "check_voice_entry":
            req = voice_request or VoiceEntryRequest(
                app_in_foreground=False,
                wake_service_running=False,
                record_audio_granted=False,
                android_background_mic_allowed=False,
            )
            res = self.phone.handle_voice_entry(req)
            return CommandResult(
                intent=parsed.intent,
                status="allowed" if res["allowed"] else "blocked",
                workspace_id=active_workspace_id,
                detail=res,
                audit_chain_ok=self.phone.verify_audit_integrity()[0],
            )

        return CommandResult(
            intent="unknown",
            status="unrecognized_command",
            workspace_id=active_workspace_id,
            detail={"raw_text": parsed.raw_text},
            audit_chain_ok=self.phone.verify_audit_integrity()[0],
        )
