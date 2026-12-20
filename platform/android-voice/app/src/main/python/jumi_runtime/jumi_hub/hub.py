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
from ..hardware_bridge import HttpSsdpTransport, LocalHardwareBridge
from ..hardware_bridge import parse_hardware_command
from ..personal_rules import PersonalRulesStore
from ..security import PermissionDenied
from ..seo_audit import SeoAuditor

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
    if url_match and any(k in low for k in ("seo", "audit", "ranking", "rank kor", "rank check", "এসইও", "অডিট")):
        return ParsedIntent(intent="seo_audit", params={"url": url_match.group(0)}, raw_text=raw)

    if url_match and any(k in low for k in ("repo", "github", "clone", "inspect", "check", "রিপো")):
        return ParsedIntent(intent="pocket_inspect_repo", params={"url": url_match.group(0)}, raw_text=raw)

    # Contextual navigation only (Product Recovery P5): a repo word
    # plus an opening action, WITHOUT a URL, opens the existing
    # Pocket Runtime repo-import screen. The URL branch above keeps
    # precedence; this branch never fetches, clones or runs anything.
    _repo_words = ("repo", "github", "রিপো", "রিপোজিটরি")
    _open_words = (
        "run", "open", "import", "clone",
        "khol", "khul", "chala", "dekha", "dekh",
        "খোল", "খুল", "চালা", "চালাও", "দেখা",
    )
    if not url_match and any(k in low for k in _repo_words) and any(k in low for k in _open_words):
        return ParsedIntent(
            intent="open_pocket_runtime",
            params={"destination": "pocket_runtime", "target": "repo_import"},
            raw_text=raw,
        )

    # Contextual navigation only: a connect phrase naming Jumi/the
    # network opens the existing Network connect/create screen.
    # Wi-Fi connection asks are not Jumi Network asks, and a bare
    # "connect koro" without a Jumi/network word stays unknown.
    _connect_words = ("connect", "কানেক্ট", "যুক্ত কর", "যোগ কর")
    _network_words = ("jumi", "network", "নেটওয়ার্ক", "sathe", "সাথে", "সঙ্গে", "জুমি")
    if (
        any(k in low for k in _connect_words)
        and any(k in low for k in _network_words)
        and "wifi" not in low
        and "wi-fi" not in low
    ):
        _stop = {
            "jumi", "network", "sathe", "connect", "koro", "koren", "kor",
            "please", "amar", "amr", "the", "with", "r", "er",
            "জুমি", "নেটওয়ার্ক", "সাথে", "সঙ্গে", "কানেক্ট", "করো", "কর", "আমার",
        }
        _toks = re.findall(r"[^\s\-',.]+", low)
        _person = ""
        for _i, _tok in enumerate(_toks):
            if _tok in _stop:
                continue
            if _i + 1 < len(_toks) and _toks[_i + 1] == "r":
                _person = _tok
                break
        return ParsedIntent(
            intent="open_network_connect",
            params={
                "destination": "jumi_network",
                "target": "connect",
                "person": _person,
            },
            raw_text=raw,
        )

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

    # Owner item #9: hardware commands need a TV/hardware word (or
    # a paired-device name, resolved at execute time). Device-list
    # phrasing without a command verb lists the paired registry.
    _hw_spec = parse_hardware_command(raw, devices=())
    if _hw_spec is not None:
        return ParsedIntent(
            intent="hardware_command",
            params={"command": _hw_spec["command"], "value": _hw_spec["value"]},
            raw_text=raw,
        )
    if any(k in low for k in ("hardware device", "hardware list", "paired device", "tv list", "ডিভাইস দেখাও")):
        return ParsedIntent(intent="hardware_list", raw_text=raw)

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
        seo_auditor: SeoAuditor | None = None,
        personal_rules_store: PersonalRulesStore | None = None,
        hardware_bridge: LocalHardwareBridge | None = None,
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
        # Owner items #1/#7: the SEO auditor (https-only, fail-closed)
        # and the persisted Personal Algorithm rules store, both under
        # the same app-private root as the rest of the hub state.
        self.seo = seo_auditor or SeoAuditor()
        self.personal_rules = personal_rules_store or PersonalRulesStore(
            self.root / "personal_rules.json"
        )
        # Owner item #9: paired LAN devices only, same app-private
        # root. Commands still need per-call confirmation at the
        # tool gate; the hub never pairs anything by itself.
        self.hardware = hardware_bridge or LocalHardwareBridge(
            self.root / "hardware_devices.json",
            transport=HttpSsdpTransport(),
        )
        self.pocket = PocketRuntimeService(
            self.root / "pocket_workspaces",
            cloner=self.transport.fetch_and_extract,
        )

    def master_revoke_all(self) -> dict[str, Any]:
        """Atomically revoke phone control, stop all Copilot workspaces, and trip Pocket kill switch."""
        phone_res = self.phone.revoke_all()
        stopped_workspaces = self.copilot.revoke_all_and_stop()
        self.pocket.kill_workspace()
        try:
            hardware_revoked = self.hardware.revoke_all()
        except Exception:  # noqa: BLE001 - master revoke must not die here
            hardware_revoked = 0
        ok, chain_status = self.phone.verify_audit_integrity()
        return {
            "revoked": phone_res["revoked"],
            "stopped_copilot_workspaces": stopped_workspaces,
            "pocket_kill_switch_tripped": True,
            "hardware_devices_revoked": hardware_revoked,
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

        if parsed.intent in {"open_pocket_runtime", "open_network_connect"}:
            # Navigation only: no workspace is created, nothing is
            # fetched, cloned, connected or run. The opened Android
            # screen keeps its own permission/approval gates.
            _activity = {
                "pocket_runtime": "PocketRuntimeActivity",
                "jumi_network": "SharedProjectsActivity",
            }.get(str(parsed.params.get("destination") or ""), "")
            return CommandResult(
                intent=parsed.intent,
                status="navigation_opened",
                workspace_id=active_workspace_id,
                detail={
                    "destination": parsed.params.get("destination", ""),
                    "target": parsed.params.get("target", ""),
                    "android_activity": _activity,
                    "person": parsed.params.get("person", ""),
                    "permission_gate_intact": True,
                    "navigation_only": True,
                    "note": "Navigation only: nothing was fetched, cloned, connected or run. The opened screen keeps its own permission/approval gates.",
                },
                audit_chain_ok=self.phone.verify_audit_integrity()[0],
            )

        if parsed.intent == "set_distraction_rule":
            ws = self.copilot.create_workspace(
                title=f"Limit {parsed.params['package_name']}",
                mode=CopilotMode.BACKGROUND,
            )
            # Owner item #7: the personal rules store is the persisted
            # authority. This hub utterance is an explicit "set limit"
            # command, so it replaces any prior enabled limit for the
            # same package (the pre-existing hub update semantics);
            # the store's own add still refuses silent conflicts.
            # A phone-side refusal rolls the rules write back.
            rule_record: dict[str, Any] | None = None
            replaced_record: dict[str, Any] | None = None
            if self.personal_rules is not None:
                for _existing in self.personal_rules.app_limits():
                    if _existing.get("package_name") == parsed.params["package_name"]:
                        replaced_record = _existing
                        break
                try:
                    if replaced_record is not None:
                        self.personal_rules.remove_rule(replaced_record["id"])
                    rule_record = self.personal_rules.add_app_limit(
                        parsed.params["package_name"],
                        parsed.params["daily_limit_minutes"],
                        hard_block=True,
                    )
                except PermissionDenied:
                    if replaced_record is not None and rule_record is None:
                        try:
                            self.personal_rules.add_rule(replaced_record)
                        except Exception:  # noqa: BLE001 - restore is best-effort
                            pass
                    res = {"configured": False, "reason": "personal_rule_conflict"}
                    self.copilot.record_step(
                        ws.workspace_id,
                        label="Apply distraction limit rule",
                        status="blocked",
                        permission_detail="local_distraction_policy",
                        activity_receipt=res,
                    )
                    return CommandResult(
                        intent=parsed.intent,
                        status="blocked:personal_rule_conflict",
                        workspace_id=ws.workspace_id,
                        detail=res,
                        audit_chain_ok=self.phone.verify_audit_integrity()[0],
                    )
            res = self.phone.configure_distraction_rule(
                package_name=parsed.params["package_name"],
                daily_limit_minutes=parsed.params["daily_limit_minutes"],
                hard_block=True,
                enabled=True,
            )
            if res.get("configured"):
                if self.personal_rules is not None:
                    try:
                        self.personal_rules.apply_app_limits_to(self.phone.distraction)
                    except Exception:  # noqa: BLE001 - phone configure already set the same rule
                        pass
            elif rule_record is not None and self.personal_rules is not None:
                try:
                    self.personal_rules.remove_rule(rule_record["id"])
                except Exception:  # noqa: BLE001 - rollback is best-effort
                    pass
                if replaced_record is not None:
                    try:
                        self.personal_rules.add_rule(replaced_record)
                    except Exception:  # noqa: BLE001 - rollback is best-effort
                        pass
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

        if parsed.intent == "seo_audit":
            ws = self.copilot.create_workspace(
                title="SEO audit",
                mode=CopilotMode.BACKGROUND,
                allow_personal_memory=False,
            )
            url = str(parsed.params.get("url") or "")
            self.copilot.record_step(
                ws.workspace_id,
                label="Fetch and audit page",
                status="active",
                permission_detail="public_https_only_no_personal_memory",
                activity_receipt={"url": url},
            )
            try:
                report = self.seo.audit_url_report(url)
            except PermissionDenied as exc:
                self.copilot.record_step(
                    ws.workspace_id,
                    label="SEO audit blocked",
                    status="blocked",
                    permission_detail="public_https_only_fail_closed",
                    activity_receipt={"error": str(exc)},
                )
                return CommandResult(
                    intent=parsed.intent,
                    status="blocked",
                    workspace_id=ws.workspace_id,
                    detail={"error": str(exc)},
                    audit_chain_ok=self.phone.verify_audit_integrity()[0],
                )
            except Exception as exc:  # noqa: BLE001 - any auditor fault fails closed
                self.copilot.record_step(
                    ws.workspace_id,
                    label="SEO audit blocked",
                    status="blocked",
                    permission_detail="public_https_only_fail_closed",
                    activity_receipt={"error": type(exc).__name__},
                )
                return CommandResult(
                    intent=parsed.intent,
                    status="blocked",
                    workspace_id=ws.workspace_id,
                    detail={"error": type(exc).__name__},
                    audit_chain_ok=self.phone.verify_audit_integrity()[0],
                )
            counts = {"critical": 0, "major": 0, "minor": 0, "info": 0}
            for finding in report.get("findings") or []:
                sev = str(finding.get("severity") or "")
                if sev in counts:
                    counts[sev] += 1
            detail = {
                "score": report.get("page_quality_score"),
                "host": report.get("url_host", ""),
                "title": report.get("title", ""),
                "critical": counts["critical"],
                "major": counts["major"],
                "minor": counts["minor"],
                "info": counts["info"],
                "fix_list": list(report.get("fix_list") or [])[:10],
                "unverifiable_without_provider": list(
                    report.get("unverifiable_without_provider") or []
                ),
                "html_bytes": report.get("html_bytes"),
            }
            self.copilot.record_step(
                ws.workspace_id,
                label="SEO audit report ready",
                status="completed",
                permission_detail="observed_signals_only_not_a_ranking_claim",
                activity_receipt={
                    "score": detail["score"],
                    "critical": detail["critical"],
                    "major": detail["major"],
                },
            )
            return CommandResult(
                intent=parsed.intent,
                status="audited",
                workspace_id=ws.workspace_id,
                detail=detail,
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

        if parsed.intent == "hardware_list":
            return CommandResult(
                intent=parsed.intent,
                status="listed",
                workspace_id=active_workspace_id,
                detail={
                    "devices": self.hardware.list_devices(),
                    "text": self.hardware.list_text(),
                },
                audit_chain_ok=self.phone.verify_audit_integrity()[0],
            )

        if parsed.intent == "hardware_command":
            ws = self.copilot.create_workspace(
                title="Local hardware",
                mode=CopilotMode.BACKGROUND,
                allow_personal_memory=False,
            )
            devices = self.hardware.list_devices()
            spec = parse_hardware_command(parsed.raw_text, devices=devices)
            if spec is None:
                spec = {
                    "command": parsed.params.get("command"),
                    "value": parsed.params.get("value"),
                    "device_key": devices[0]["device_key"] if len(devices) == 1 else None,
                    "ambiguous": len(devices) > 1,
                }
            if spec.get("ambiguous") or not spec.get("device_key"):
                res = {
                    "error": "ambiguous_hardware_device",
                    "paired_count": len(devices),
                }
                self.copilot.record_step(
                    ws.workspace_id,
                    label="Hardware command blocked",
                    status="blocked",
                    permission_detail="paired_device_name_required",
                    activity_receipt=res,
                )
                return CommandResult(
                    intent=parsed.intent,
                    status="blocked:ambiguous_hardware_device",
                    workspace_id=ws.workspace_id,
                    detail=res,
                    audit_chain_ok=self.phone.verify_audit_integrity()[0],
                )
            device_key = str(spec["device_key"])
            command = str(spec["command"])
            self.copilot.record_step(
                ws.workspace_id,
                label="Send hardware command",
                status="active",
                permission_detail="paired_lan_device_only",
                activity_receipt={"device_key": device_key, "command": command},
            )
            try:
                payload = self.hardware.command_text(
                    device_key, command, spec.get("value")
                )
            except PermissionDenied as exc:
                res = {"error": str(exc), "device_key": device_key, "command": command}
                self.copilot.record_step(
                    ws.workspace_id,
                    label="Hardware command blocked",
                    status="blocked",
                    permission_detail="fail_closed_hardware_bridge",
                    activity_receipt=res,
                )
                return CommandResult(
                    intent=parsed.intent,
                    status="blocked",
                    workspace_id=ws.workspace_id,
                    detail=res,
                    audit_chain_ok=self.phone.verify_audit_integrity()[0],
                )
            except Exception as exc:  # noqa: BLE001 - any bridge fault fails closed
                res = {
                    "error": type(exc).__name__,
                    "device_key": device_key,
                    "command": command,
                }
                self.copilot.record_step(
                    ws.workspace_id,
                    label="Hardware command blocked",
                    status="blocked",
                    permission_detail="fail_closed_hardware_bridge",
                    activity_receipt=res,
                )
                return CommandResult(
                    intent=parsed.intent,
                    status="blocked",
                    workspace_id=ws.workspace_id,
                    detail=res,
                    audit_chain_ok=self.phone.verify_audit_integrity()[0],
                )
            self.copilot.record_step(
                ws.workspace_id,
                label="Hardware command verified",
                status="completed",
                permission_detail="postcondition_verified_on_device",
                activity_receipt={"device_key": device_key, "command": command},
            )
            return CommandResult(
                intent=parsed.intent,
                status="command_verified",
                workspace_id=ws.workspace_id,
                detail={
                    "device_key": device_key,
                    "command": command,
                    "result": payload,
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
