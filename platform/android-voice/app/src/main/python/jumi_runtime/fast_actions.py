"""Fast local tool-first routing for common phone requests (Jumi-original).

Pattern-only provenance (zero third-party code copied; stdlib only):

- Eta (Mangi-11/Eta, GPL-3.0): pattern only -- system-tool-first direct
  local actions behind the permission gate instead of a model round-trip.
- Pinky (DIYgod/pinky @ aa500f94071a7c4ee6dbfaaa5890ab64fcbf3bfc, Apache-2.0):
  pattern only -- approval classification, stop-before-pay, and an
  on-demand AccessibilityLease instead of a permanently held lease.
- DroidPilot (youichi-uda/droidpilot @ 73e5b3f69bd4ed2077b358c5121941430c199925,
  MIT): pattern only -- compact low-token UI tree with secret redaction.
- Freedive (LarryWg/freedive @ cb670de257fc8ce84e62dd7118159d6c2af85426, MIT):
  pattern only -- next-action preview plus postcondition verification.
- OpenDive (BOT-HARI-01/opendive @ 83a6d0b8f60ea847ab7febfd25c73bd1b34aee1d,
  MIT): pattern only -- deterministic stop/kill-switch command.

Safety invariants: default-deny behind the permission check, no shell, no
network, no dynamic code loading; password/secret nodes are masked as
"[REDACTED]"; audit metadata from callers must hold action names, statuses
and reason codes only -- never private note text, query text or secrets.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from urllib.parse import urlparse

__all__ = [
    "ALLOWLISTED_FAST_ACTIONS",
    "AccessibilityLease",
    "ActionPreview",
    "ActionRisk",
    "ActionRoute",
    "PostconditionResult",
    "SimpleCommandKillSwitch",
    "build_action_preview",
    "classify_action_risk",
    "compact_ui_tree",
    "route_fast_action",
    "verify_postcondition",
]

_FORBIDDEN_URL_CHARS = re.compile(r"[\s;&|`$<>`]")
_TIME_HM_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
_MINUTES_RE = re.compile(r"(\d+)\s*(?:minutes?|mins?|মিনিট)", re.IGNORECASE)
_URL_RE = re.compile(r"https?://\S+")

# (keywords, target, android intent) -- checked in this order; wireless first
# because "wireless debugging" must not fall through to a generic entry.
_SETTINGS_TARGETS = (
    (
        ("wireless debugging", "wireless debug", "developer options",
         "developer option", "adb"),
        "wireless_debugging",
        "android.settings.APPLICATION_DEVELOPMENT_SETTINGS",
    ),
    (
        ("accessibility", "অ্যাক্সেসিবিলিটি"),
        "accessibility",
        "android.settings.ACCESSIBILITY_SETTINGS",
    ),
    (
        ("usage access", "usage stats", "ইউজেস"),
        "usage_access",
        "android.settings.USAGE_ACCESS_SETTINGS",
    ),
    (
        ("overlay", "display over", "ওভারলে"),
        "overlay",
        "android.settings.action.MANAGE_OVERLAY_PERMISSION",
    ),
)

_STOP_PHRASES = frozenset({
    "stop", "cancel", "abort", "kill", "revoke all", "shob bondho",
    "stop everything", "থামাও", "বন্ধ করো", "সব বন্ধ",
})
_EXACT_STOP = frozenset({"stop", "cancel", "abort", "kill", "থামাও"})

_PAYMENT_LABELS = frozenset({
    "pay", "payment", "purchase", "buy now", "checkout", "place order",
    "confirm order", "transfer", "send money", "subscribe",
    "পেমেন্ট", "কিনুন", "অর্ডার", "টাকা পাঠান",
})
_HIGH_RISK_LABELS = frozenset({
    "delete", "remove", "uninstall", "erase", "reset", "send", "post",
    "publish", "call", "install", "ডিলিট", "মুছুন", "পাঠান",
})
_PASSWORD_MARKERS = ("password", "passcode", "otp", "pin_code", "pin code")
_EDITING_ACTIONS = frozenset({
    "type_text", "tap_ref", "shell_tap", "shell_key", "delete_note",
})

ALLOWLISTED_FAST_ACTIONS = frozenset({
    "alarm", "timer", "calendar", "notes", "link", "settings", "phone_status",
})

_ETA_SOURCE = "jumi_original_eta_pattern_only"
_DROIDPILOT_SOURCE = "jumi_original_droidpilot_pattern_only"
_OPENDIVE_SOURCE = "jumi_original_opendive_pattern_only"


@dataclass(frozen=True)
class ActionRoute:
    route: str
    action: str
    params: dict = field(default_factory=dict)
    requires_permission: bool = True
    requires_screen: bool = False
    reason: str = "ok"
    pattern_source: str = _ETA_SOURCE


@dataclass(frozen=True)
class ActionRisk:
    risk_class: str
    requires_approval: bool
    stop_before_pay: bool
    edits_data: bool
    reason: str


@dataclass(frozen=True)
class ActionPreview:
    action: str
    target: str
    summary: str
    risk: ActionRisk
    executed: bool = False


@dataclass(frozen=True)
class PostconditionResult:
    status: str
    ok_claimed: bool
    reason: str
    changed_nodes: int = 0


class SimpleCommandKillSwitch:
    """Deterministic instant-stop switch (OpenDive pattern, Jumi-original)."""

    def __init__(self) -> None:
        self._active = False
        self._triggered_at = 0.0
        self._reason = ""

    @property
    def is_active(self) -> bool:
        return self._active

    def is_stop_command(self, text: str) -> bool:
        normalized = (text or "").strip().lower()
        if not normalized:
            return False
        if normalized in _EXACT_STOP or normalized == "থামাও":
            return True
        if normalized in _STOP_PHRASES:
            return True
        for phrase in _STOP_PHRASES:
            if len(phrase) > 4:
                if phrase.isascii():
                    if re.search(r"\b" + re.escape(phrase) + r"\b", normalized):
                        return True
                elif phrase in normalized:
                    return True
        tokens = set(re.findall(r"[a-z0-9_]+", normalized))
        tokens.update(normalized.split())
        return bool(tokens & _STOP_PHRASES)

    def trigger(self, reason: str = "instant_stop") -> None:
        self._active = True
        self._triggered_at = time.monotonic()
        self._reason = (reason or "instant_stop")[:64]

    def reset(self) -> None:
        self._active = False
        self._triggered_at = 0.0
        self._reason = ""

    def status(self) -> dict:
        return {
            "active": self._active,
            "reason": self._reason,
            "triggered_at": self._triggered_at,
        }


class AccessibilityLease:
    """On-demand single-holder accessibility lease (Pinky pattern)."""

    def __init__(self) -> None:
        self._holder = None
        self._expires_at = 0.0
        self._reason = ""

    def _held(self, now: float) -> bool:
        return self._holder is not None and now < self._expires_at

    def acquire(self, agent_id: str, reason: str, ttl_s: float = 120.0):
        if not agent_id or not reason:
            return False, "missing_agent_or_reason"
        now = time.monotonic()
        if self._held(now) and self._holder != agent_id:
            return False, "accessibility_lease_held_by_other_agent"
        self._holder = agent_id
        self._expires_at = now + max(0.0, float(ttl_s))
        self._reason = reason[:64]
        return True, "lease_acquired"

    def release(self, agent_id: str = None) -> bool:
        if agent_id is not None and self._holder is not None and self._holder != agent_id:
            return False
        self._holder = None
        self._expires_at = 0.0
        self._reason = ""
        return True

    def status(self) -> dict:
        now = time.monotonic()
        held = self._held(now)
        return {
            "held": held,
            "agent_id": self._holder if held else None,
            "reason": self._reason if held else "",
            "expires_at": self._expires_at if held else 0.0,
            "ttl_remaining_s": max(0.0, self._expires_at - now) if held else 0.0,
        }


def _label_matches(text_lower: str, labels) -> bool:
    tokens = set(re.findall(r"[a-z0-9]+", text_lower))
    for label in labels:
        if label.isascii():
            if " " in label:
                if re.search(r"\b" + re.escape(label) + r"\b", text_lower):
                    return True
            elif label in tokens:
                return True
        elif label in text_lower:
            return True
    return False


def classify_action_risk(label: str = None, action: str = None) -> ActionRisk:
    text = (label or "").lower()
    act = (action or "").lower()
    haystack = text or act
    if any(marker in haystack for marker in _PASSWORD_MARKERS):
        return ActionRisk(
            risk_class="blocked",
            requires_approval=True,
            stop_before_pay=False,
            edits_data=True,
            reason="password_or_secret_field_blocked",
        )
    if _label_matches(text, _PAYMENT_LABELS) or act in {
        "pay", "payment", "purchase", "checkout", "place_order",
    }:
        return ActionRisk(
            risk_class="stop_before_pay",
            requires_approval=True,
            stop_before_pay=True,
            edits_data=True,
            reason="payment_action_needs_user_takeover",
        )
    if _label_matches(text, _HIGH_RISK_LABELS) or act in _EDITING_ACTIONS:
        return ActionRisk(
            risk_class="confirm_required",
            requires_approval=True,
            stop_before_pay=False,
            edits_data=True,
            reason="mutating_action_requires_approval",
        )
    return ActionRisk(
        risk_class="safe",
        requires_approval=False,
        stop_before_pay=False,
        edits_data=False,
        reason="read_only_or_safe_local_action",
    )


def build_action_preview(action: str, target: str = "", label: str = None) -> ActionPreview:
    risk = classify_action_risk(label if label is not None else target, action=action)
    shown = (target or "")[:80]
    if risk.risk_class == "blocked":
        prefix = "BLOCKED"
    elif risk.stop_before_pay:
        prefix = "STOP BEFORE PAY"
    elif risk.requires_approval:
        prefix = "APPROVAL NEEDED"
    else:
        prefix = "SAFE LOCAL"
    summary = f"{prefix}: {action} -> {shown} ({risk.reason})"
    return ActionPreview(action=action, target=shown, summary=summary, risk=risk, executed=False)


def _validate_https_url(url: str):
    """Return (ok, reason). Only clean https:// URLs without credentials pass."""
    if not url or _FORBIDDEN_URL_CHARS.search(url):
        return False, "invalid_url"
    try:
        parsed = urlparse(url)
    except ValueError:
        return False, "invalid_url"
    if parsed.scheme != "https":
        return False, "https_only"
    if parsed.username or parsed.password:
        return False, "embedded_credentials_forbidden"
    if not parsed.netloc:
        return False, "invalid_url"
    return True, "ok"


def _settings_match(text_lower: str):
    for keywords, target, intent in _SETTINGS_TARGETS:
        if any(keyword in text_lower for keyword in keywords):
            return target, intent
    return None


def route_fast_action(text: str, kill_switch: SimpleCommandKillSwitch = None) -> ActionRoute:
    raw = (text or "").strip()
    switch = kill_switch if kill_switch is not None else SimpleCommandKillSwitch()
    if not raw:
        return ActionRoute(
            route="screen_or_model", action="empty", reason="empty_input",
            requires_screen=True,
        )
    lowered = raw.lower()
    if switch.is_stop_command(raw):
        switch.trigger("instant_stop_triggered")
        return ActionRoute(
            route="stop", action="stop_all",
            params={"kill_switch_active": True},
            requires_permission=False,
            reason="instant_stop_triggered",
            pattern_source=_OPENDIVE_SOURCE,
        )
    if switch.is_active:
        return ActionRoute(
            route="blocked", action="blocked_by_kill_switch",
            requires_permission=False,
            reason="kill_switch_active",
            pattern_source=_OPENDIVE_SOURCE,
        )
    settings_hint = (
        "settings" in lowered or "setting" in lowered or "সেটিংস" in lowered
        or "open " in lowered
    )
    if settings_hint:
        matched = _settings_match(lowered)
        if matched is not None:
            target, intent = matched
            return ActionRoute(
                route="local_tool", action="settings",
                params={
                    "target": target,
                    "android_intent": intent,
                    "silent_enable": False,
                },
                reason="settings_deep_link",
            )
    if "alarm" in lowered or "এলার্ম" in raw or "অ্যালার্ম" in raw:
        time_match = _TIME_HM_RE.search(raw)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2))
            return ActionRoute(
                route="local_tool", action="alarm",
                params={
                    "intent_action": "SET_ALARM",
                    "android_intent": "android.intent.action.SET_ALARM",
                    "hour": hour,
                    "minute": minute,
                    "skip_ui": False,
                },
                reason="direct_alarm_intent",
            )
    if "timer" in lowered or "টাইমার" in raw:
        minutes_match = _MINUTES_RE.search(raw)
        if minutes_match:
            minutes = int(minutes_match.group(1))
            if 1 <= minutes <= 1440:
                return ActionRoute(
                    route="local_tool", action="timer",
                    params={
                        "intent_action": "SET_TIMER",
                        "android_intent": "android.intent.action.SET_TIMER",
                        "length_seconds": minutes * 60,
                        "skip_ui": False,
                    },
                    reason="direct_timer_intent",
                )
    if any(word in lowered for word in ("calendar", "event", "meeting")) or \
            "ক্যালেন্ডার" in raw or "মিটিং" in raw:
        title_raw = raw
        for word in ("calendar", "event", "meeting", "ক্যালেন্ডার", "মিটিং"):
            title_raw = re.sub(re.escape(word), " ", title_raw, flags=re.IGNORECASE)
        return ActionRoute(
            route="local_tool", action="calendar",
            params={
                "intent_action": "INSERT",
                "android_intent": "android.intent.action.INSERT",
                "mime": "vnd.android.cursor.item/event",
                "mime_type": "vnd.android.cursor.item/event",
                "has_title": bool(title_raw.strip()),
            },
            reason="direct_calendar_intent",
        )
    note_content = None
    lowered_stripped = lowered
    if lowered_stripped.startswith("note:"):
        note_content = raw[len("note:"):].strip()
    elif "take a note" in lowered:
        note_content = raw[lowered.index("take a note") + len("take a note"):].strip(" :")
    elif "add note" in lowered:
        note_content = raw[lowered.index("add note") + len("add note"):].strip(" :")
    elif "নোট" in raw:
        note_content = raw.split("নোট", 1)[-1].strip(" :")
    if note_content is not None:
        return ActionRoute(
            route="local_tool", action="notes",
            params={
                "storage": "local_only",
                "content_logged": False,
                "text": note_content,
            },
            reason="direct_local_note",
        )
    url_match = _URL_RE.search(raw)
    if url_match:
        url = url_match.group(0)
        ok, reason = _validate_https_url(url)
        if not ok:
            return ActionRoute(
                route="blocked", action="link",
                params={"url": url},
                reason=reason,
            )
        return ActionRoute(
            route="local_tool", action="link",
            params={
                "intent_action": "VIEW",
                "android_intent": "android.intent.action.VIEW",
                "url": url,
                "https_only": True,
            },
            reason="direct_https_link",
        )
    if any(phrase in lowered for phrase in (
        "battery status", "phone status", "device status", "permission status",
    )) or "ফোনের স্ট্যাটাস" in raw or "ব্যাটারি কত" in raw:
        return ActionRoute(
            route="local_tool", action="phone_status",
            params={"read_only": True, "measured_on_device": False},
            reason="read_only_phone_status",
        )
    return ActionRoute(
        route="screen_or_model", action="fallback",
        reason="not_in_fast_local_allowlist",
        requires_screen=True,
    )


def _node_secret(node: dict) -> bool:
    return bool(node.get("secret") or node.get("is_password") or node.get("password"))


def compact_ui_tree(tree, max_nodes: int = 80, max_text_len: int = 80) -> dict:
    if not tree:
        return {
            "ok": False,
            "reason": "empty_tree",
            "node_count": 0,
            "nodes": [],
            "pattern_source": _DROIDPILOT_SOURCE,
        }
    try:
        node_cap = int(max_nodes)
    except (TypeError, ValueError):
        node_cap = 80
    try:
        text_cap = int(max_text_len)
    except (TypeError, ValueError):
        text_cap = 80
    node_cap = min(200, max(1, node_cap))
    text_cap = min(200, max(8, text_cap))
    nodes = []

    def flags_for(node: dict) -> str:
        flags = ""
        if node.get("clickable"):
            flags += "c"
        if node.get("editable"):
            flags += "e"
        if node.get("scrollable"):
            flags += "s"
        if node.get("checkable"):
            flags += "k"
        if node.get("focused"):
            flags += "f"
        if _node_secret(node):
            flags += "x"
        return flags

    def walk(item) -> None:
        if len(nodes) >= node_cap:
            return
        if isinstance(item, list):
            for child in item:
                walk(child)
                if len(nodes) >= node_cap:
                    return
            return
        if not isinstance(item, dict):
            return
        secret = _node_secret(item)
        if secret:
            raw_text = "[REDACTED]"
        else:
            raw_text = ""
            for key in ("text", "description", "hintText"):
                value = item.get(key)
                if value:
                    raw_text = str(value)
                    break
        raw_text = raw_text.strip()
        interactive = any(item.get(key) for key in (
            "clickable", "editable", "scrollable", "checkable",
            "long_clickable", "focused", "selected", "interactive",
        ))
        if interactive or raw_text:
            bounds = item.get("bounds")
            nodes.append({
                "ref": item.get("ref"),
                "role": item.get("role") or item.get("type") or "node",
                "text": raw_text[:text_cap],
                "flags": flags_for(item),
                "bounds": bounds if isinstance(bounds, list) else [],
            })
        children = item.get("children")
        if isinstance(children, list):
            for child in children:
                walk(child)
                if len(nodes) >= node_cap:
                    return

    walk(tree)
    return {
        "ok": True,
        "reason": "ok",
        "node_count": len(nodes),
        "nodes": nodes,
        "pattern_source": _DROIDPILOT_SOURCE,
    }


def _signatures(compact: dict):
    sigs = set()
    for node in compact.get("nodes", []) if isinstance(compact, dict) else []:
        if isinstance(node, dict):
            sigs.add((node.get("ref"), node.get("text"), node.get("flags")))
    return sigs


def verify_postcondition(before_compact, after_compact, expected_text=None,
                         expected_package=None, actual_package=None) -> PostconditionResult:
    if expected_package is not None and actual_package is None:
        return PostconditionResult(
            status="unknown", ok_claimed=False, reason="actual_package_missing",
        )
    if expected_package is not None and actual_package == expected_package:
        return PostconditionResult(
            status="verified", ok_claimed=True, reason="package_matched",
        )
    if expected_package is not None and actual_package != expected_package:
        return PostconditionResult(
            status="mismatch", ok_claimed=False, reason="package_mismatch",
        )
    if not isinstance(after_compact, dict) or not after_compact.get("ok"):
        return PostconditionResult(
            status="unknown", ok_claimed=False, reason="after_snapshot_missing",
        )
    if expected_text is not None:
        texts = [
            str(node.get("text") or "")
            for node in after_compact.get("nodes", [])
            if isinstance(node, dict)
        ]
        if any(expected_text in text for text in texts):
            return PostconditionResult(
                status="verified", ok_claimed=True, reason="expected_text_present",
            )
        return PostconditionResult(
            status="mismatch", ok_claimed=False, reason="expected_text_missing",
        )
    if not isinstance(before_compact, dict) or not before_compact.get("ok"):
        return PostconditionResult(
            status="unknown", ok_claimed=False, reason="before_snapshot_missing",
        )
    diff = len(_signatures(before_compact) ^ _signatures(after_compact))
    if diff > 0:
        return PostconditionResult(
            status="changed", ok_claimed=True, reason="ui_tree_changed",
            changed_nodes=diff,
        )
    return PostconditionResult(
        status="unchanged", ok_claimed=False, reason="no_observable_change",
        changed_nodes=0,
    )
