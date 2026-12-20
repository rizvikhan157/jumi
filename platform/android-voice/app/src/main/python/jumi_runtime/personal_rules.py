"""Personal Algorithm / Rules Builder (owner item #7).

Original Jumi code, stdlib only. Instead of accepting a social-media
algorithm, the user builds their own rules inside Jumi:

  * app_limit      - per-app daily limit (package, minutes, hard/soft)
  * focus_window   - a focus block (time window + days + blocked apps)
  * daily_automation - a daily action that becomes due at a set time
    (``daily_summary`` only: the one action the existing evaluation
    path can actually honour; unknown actions fail closed)

Rules are validated (types, bounds, time windows, package shape),
conflict-checked (a second enabled limit for the same package is a
hard conflict, never a silent overwrite), persisted atomically to one
host-chosen JSON file, and evaluated against an explicit context
(package, minutes used today, current time, weekday). App limits sync
into the existing ``DistractionBlockEngine`` so the phone-control gate
enforces exactly what the user built. Removal/revoke is one call and
immediate. Nothing here controls a third-party company's feed
algorithm; it controls Jumi's own warnings, blocks and summaries.

Builder text parse (``parse_rule_command``) covers Bangla/Banglish/
English phrasing for the common cases ("instagram 20 min limit dao",
"20 minute limit for youtube", "limit dao instagram 30 min").
"""

from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Any

from .security import PermissionDenied

_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_DAY_LOOKUP = {d.lower(): d for d in _DAYS}
_DAY_LOOKUP.update({"monday": "Mon", "tuesday": "Tue", "wednesday": "Wed",
                    "thursday": "Thu", "friday": "Fri", "saturday": "Sat",
                    "sunday": "Sun"})
_PACKAGE_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")
_PACKAGE_SINGLE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_MAX_RULES = 128
_MAX_LABEL = 80

#: Display-name aliases understood by the text builder. Package names
#: themselves always win when given in dotted form.
APP_ALIASES: dict[str, str] = {
    "instagram": "com.instagram.android",
    "insta": "com.instagram.android",
    "youtube": "com.google.android.youtube",
    "facebook": "com.facebook.katana",
    "tiktok": "com.zhiliaoapp.musically",
    "whatsapp": "com.whatsapp",
    "telegram": "org.telegram.messenger",
    "ইনস্টাগ্রাম": "com.instagram.android",
    "ইউটিউব": "com.google.android.youtube",
    "ফেসবুক": "com.facebook.katana",
    "টিকটক": "com.zhiliaoapp.musically",
    "হোয়াটসঅ্যাপ": "com.whatsapp",
}

_AUTOMATION_ACTIONS = frozenset({"daily_summary"})


def _clean_package(value: Any) -> str:
    if not isinstance(value, str):
        raise PermissionDenied("package_name must be a string")
    clean = value.strip().lower()
    if clean in APP_ALIASES:
        return APP_ALIASES[clean]
    if _PACKAGE_RE.match(clean) or _PACKAGE_SINGLE_RE.match(clean):
        if len(clean) > 128:
            raise PermissionDenied("package_name too long")
        return clean
    raise PermissionDenied("package_name is not a valid app package")



def _time_to_minutes(value: Any) -> int:
    if not isinstance(value, str):
        raise PermissionDenied("time must be HH:MM text")
    match = _TIME_RE.match(value.strip())
    if not match:
        raise PermissionDenied("time must be HH:MM (24h)")
    return int(match.group(1)) * 60 + int(match.group(2))


def _clean_days(value: Any) -> tuple[str, ...]:
    if value is None:
        return _DAYS
    if isinstance(value, str):
        value = re.split(r"[, ]+", value.strip())
    if not isinstance(value, (list, tuple)):
        raise PermissionDenied("days must be a list of weekday names")
    out: list[str] = []
    for item in value:
        key = str(item).strip().lower()
        if key not in _DAY_LOOKUP:
            raise PermissionDenied("unknown weekday: %s" % item)
        day = _DAY_LOOKUP[key]
        if day not in out:
            out.append(day)
    if not out:
        raise PermissionDenied("days must not be empty")
    return tuple(out)


def _clean_label(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise PermissionDenied("label must be a string")
    clean = re.sub(r"\s+", " ", value).strip()
    if len(clean) > _MAX_LABEL:
        raise PermissionDenied("label too long")
    return clean


def _rule_id(kind: str, key: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")
    return "%s:%s" % (kind, slug[:64])


def validate_rule(spec: Any) -> dict[str, Any]:
    """Validate one rule spec dict; return the stored record or raise."""
    if not isinstance(spec, dict):
        raise PermissionDenied("rule must be an object")
    kind = str(spec.get("kind") or "").strip().lower()
    enabled = spec.get("enabled", True)
    if not isinstance(enabled, bool):
        raise PermissionDenied("enabled must be true or false")
    label = _clean_label(spec.get("label", ""))

    if kind == "app_limit":
        package = _clean_package(spec.get("package_name"))
        minutes = spec.get("daily_limit_minutes")
        if isinstance(minutes, str) and minutes.strip().isdigit():
            minutes = int(minutes.strip())
        if isinstance(minutes, bool) or not isinstance(minutes, int):
            raise PermissionDenied("daily_limit_minutes must be an integer")
        if not (1 <= minutes <= 1440):
            raise PermissionDenied("daily_limit_minutes must be between 1 and 1440")
        hard_block = spec.get("hard_block", True)
        if not isinstance(hard_block, bool):
            raise PermissionDenied("hard_block must be true or false")
        return {
            "id": _rule_id("app-limit", package),
            "kind": kind,
            "package_name": package,
            "daily_limit_minutes": minutes,
            "hard_block": hard_block,
            "enabled": enabled,
            "label": label,
        }

    if kind == "focus_window":
        name = _clean_label(spec.get("name", ""))
        if not name:
            raise PermissionDenied("focus_window needs a name")
        start = int(_time_to_minutes(spec.get("start")) )
        end = int(_time_to_minutes(spec.get("end")))
        if end <= start:
            raise PermissionDenied("focus window end must be after start")
        days = _clean_days(spec.get("days"))
        blocked_raw = spec.get("blocked_packages") or []
        if not isinstance(blocked_raw, (list, tuple)):
            raise PermissionDenied("blocked_packages must be a list")
        blocked = tuple(sorted({_clean_package(x) for x in blocked_raw}))
        return {
            "id": _rule_id("focus", name),
            "kind": kind,
            "name": name,
            "start": spec.get("start"),
            "end": spec.get("end"),
            "days": list(days),
            "blocked_packages": list(blocked),
            "enabled": enabled,
            "label": label,
        }

    if kind == "daily_automation":
        name = _clean_label(spec.get("name", ""))
        if not name:
            raise PermissionDenied("daily_automation needs a name")
        action = str(spec.get("action") or "").strip().lower()
        if action not in _AUTOMATION_ACTIONS:
            raise PermissionDenied("unsupported automation action: %s" % (action or "empty"))
        at = spec.get("at")
        _time_to_minutes(at)
        return {
            "id": _rule_id("daily", name),
            "kind": kind,
            "name": name,
            "at": at,
            "action": action,
            "enabled": enabled,
            "label": label,
        }

    raise PermissionDenied("unknown rule kind: %s" % (kind or "empty"))


class PersonalRulesStore:
    """Validated user rules with atomic JSON persistence.

    ``path=None`` keeps the store in RAM only (honest: status reports
    ``persisted=False``). With a path, every mutation is written via
    tmp-file + os.replace; a corrupt file loads empty but is flagged
    (``load_error``) instead of silently pretending rules were kept.
    """

    def __init__(self, path: Any = None) -> None:
        self._path = Path(str(path)) if path else None
        self._rules: dict[str, dict[str, Any]] = {}
        self._fired: dict[str, str] = {}
        self._load_error = ""
        if self._path is not None:
            self._load()

    # -- persistence -------------------------------------------------------
    def _load(self) -> None:
        assert self._path is not None
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("version") != 1:
                raise ValueError("bad version")
            for record in data.get("rules") or []:
                clean = validate_rule(record)
                if clean["id"] != record.get("id"):
                    raise ValueError("rule id mismatch")
                self._rules[clean["id"]] = clean
            fired = data.get("fired") or {}
            if isinstance(fired, dict):
                self._fired = {str(k): str(v) for k, v in fired.items()}
        except Exception as exc:  # noqa: BLE001 - corrupt store never half-loads
            self._rules = {}
            self._fired = {}
            self._load_error = type(exc).__name__

    def _save(self) -> None:
        if self._path is None:
            return
        payload = {
            "version": 1,
            "rules": [self._rules[k] for k in sorted(self._rules)],
            "fired": self._fired,
        }
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(payload, ensure_ascii=True, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self._path)

    def status(self) -> dict[str, Any]:
        return {
            "persisted": self._path is not None,
            "load_error": self._load_error,
            "rule_count": len(self._rules),
            "enabled_count": sum(1 for r in self._rules.values() if r["enabled"]),
            "kinds": sorted({r["kind"] for r in self._rules.values()}),
        }

    def reload_from_disk(self) -> None:
        """Fresh read (used by verifiers; never trusts stale RAM)."""
        if self._path is None:
            return
        self._rules = {}
        self._fired = {}
        self._load()

    # -- mutation ------------------------------------------------------------
    def add_rule(self, spec: Any) -> dict[str, Any]:
        record = validate_rule(spec)
        existing = self._rules.get(record["id"])
        if existing is not None and existing.get("enabled", True) and record["enabled"]:
            if record["kind"] == "app_limit":
                raise PermissionDenied(
                    "conflicting app limit for %s; remove the old rule first"
                    % record["package_name"]
                )
            raise PermissionDenied("rule already exists: %s" % record["id"])
        if len(self._rules) >= _MAX_RULES and existing is None:
            raise PermissionDenied("personal rule cap reached")
        self._rules[record["id"]] = record
        try:
            self._save()
        except Exception:
            if existing is None:
                del self._rules[record["id"]]
            else:
                # Replacing a disabled rule must not lose it when the
                # save fails: RAM has to keep matching the disk copy.
                self._rules[record["id"]] = existing
            raise PermissionDenied("personal rules could not be saved") from None
        return dict(record)

    def add_app_limit(self, package_name: Any, daily_limit_minutes: Any,
                      hard_block: bool = True, label: str = "") -> dict[str, Any]:
        return self.add_rule({
            "kind": "app_limit",
            "package_name": package_name,
            "daily_limit_minutes": daily_limit_minutes,
            "hard_block": bool(hard_block),
            "label": label,
        })

    def remove_rule(self, rule_id: Any) -> bool:
        if not isinstance(rule_id, str) or rule_id not in self._rules:
            return False
        removed = self._rules.pop(rule_id)
        try:
            self._save()
        except Exception:
            self._rules[rule_id] = removed
            raise PermissionDenied("personal rules could not be saved") from None
        return True

    def set_enabled(self, rule_id: Any, enabled: bool) -> bool:
        if not isinstance(rule_id, str) or rule_id not in self._rules:
            return False
        if not isinstance(enabled, bool):
            raise PermissionDenied("enabled must be true or false")
        old = self._rules[rule_id]["enabled"]
        self._rules[rule_id]["enabled"] = enabled
        try:
            self._save()
        except Exception:
            self._rules[rule_id]["enabled"] = old
            raise PermissionDenied("personal rules could not be saved") from None
        return True

    def list_rules(self) -> list[dict[str, Any]]:
        return [dict(self._rules[k]) for k in sorted(self._rules)]

    def app_limits(self) -> list[dict[str, Any]]:
        return [r for r in self.list_rules() if r["kind"] == "app_limit" and r["enabled"]]

    # -- sync into the phone-control distraction engine ----------------------
    def apply_app_limits_to(self, engine: Any) -> int:
        """Mirror enabled app limits into DistractionBlockEngine."""
        from .phone_control.distraction import DistractionRule

        count = 0
        for record in self.app_limits():
            engine.set_rule(DistractionRule(
                package_name=record["package_name"],
                daily_limit_minutes=record["daily_limit_minutes"],
                hard_block=record["hard_block"],
                enabled=True,
                label=record.get("label", ""),
            ))
            count += 1
        return count

    # -- evaluation ------------------------------------------------------------
    def evaluate(self, *, package_name: Any = "", used_minutes_today: Any = 0,
                 current_time: Any = "", weekday: Any = "",
                 today: Any = None) -> list[dict[str, Any]]:
        """Decide from explicit context. Pure except daily_automation
        firing records (persisted), which fire once per day per rule."""
        package = ""
        if package_name:
            try:
                package = _clean_package(package_name)
            except PermissionDenied:
                package = str(package_name).strip().lower()
        used = used_minutes_today if isinstance(used_minutes_today, int) and not isinstance(used_minutes_today, bool) else 0
        decisions: list[dict[str, Any]] = []

        for record in self.list_rules():
            if not record["enabled"]:
                continue
            if record["kind"] == "app_limit" and record["package_name"] == package:
                remaining = max(0, record["daily_limit_minutes"] - used)
                if used < record["daily_limit_minutes"]:
                    decisions.append({
                        "rule_id": record["id"], "kind": "app_limit",
                        "decision": "allow", "reason": "within_daily_limit",
                        "remaining_minutes": remaining,
                    })
                else:
                    decisions.append({
                        "rule_id": record["id"], "kind": "app_limit",
                        "decision": "block" if record["hard_block"] else "warn",
                        "reason": "daily_limit_exceeded",
                        "remaining_minutes": 0,
                    })
            elif record["kind"] == "focus_window" and package in record["blocked_packages"]:
                if current_time and weekday:
                    try:
                        now_min = _time_to_minutes(current_time)
                        if (_time_to_minutes(record["start"]) <= now_min < _time_to_minutes(record["end"])
                                and weekday in record["days"]):
                            decisions.append({
                                "rule_id": record["id"], "kind": "focus_window",
                                "decision": "block", "reason": "focus_window_active",
                                "remaining_minutes": -1,
                            })
                    except PermissionDenied:
                        pass
            elif record["kind"] == "daily_automation":
                if current_time:
                    try:
                        due = _time_to_minutes(current_time) >= _time_to_minutes(record["at"])
                    except PermissionDenied:
                        due = False
                    day_key = str(today or date.today().isoformat())
                    if due and self._fired.get(record["id"]) != day_key:
                        self._fired[record["id"]] = day_key
                        try:
                            self._save()
                        except Exception:  # noqa: BLE001 - firing record is best-effort
                            pass
                        decisions.append({
                            "rule_id": record["id"], "kind": "daily_automation",
                            "decision": "due", "reason": "daily_automation_due",
                            "action": record["action"], "remaining_minutes": -1,
                        })
        if package and not any(d["kind"] == "app_limit" for d in decisions):
            decisions.append({
                "rule_id": "", "kind": "app_limit", "decision": "allow",
                "reason": "no_active_rule", "remaining_minutes": -1,
            })
        return decisions

    # -- tool-shaped handlers ----------------------------------------------------
    def set_app_limit(self, package_name: Any, daily_limit_minutes: Any,
                      hard_block: Any = True) -> str:
        if not isinstance(hard_block, bool):
            raise PermissionDenied("hard_block must be true or false")
        record = self.add_app_limit(package_name, daily_limit_minutes, hard_block)
        return "personal app limit set: %s %d min/day (rule %s)" % (
            record["package_name"], record["daily_limit_minutes"], record["id"])

    def remove(self, rule_id: Any) -> str:
        if not isinstance(rule_id, str) or not rule_id.strip():
            raise PermissionDenied("rule_id is required")
        if not self.remove_rule(rule_id.strip()):
            raise PermissionDenied("personal rule not found")
        return "personal rule removed: %s" % rule_id.strip()

    def list_text(self) -> str:
        rules = self.list_rules()
        if not rules:
            return "0 personal rules"
        parts = []
        for r in rules:
            if r["kind"] == "app_limit":
                parts.append("%s app-limit %s %d min/day hard=%s enabled=%s" % (
                    r["id"], r["package_name"], r["daily_limit_minutes"],
                    r["hard_block"], r["enabled"]))
            elif r["kind"] == "focus_window":
                parts.append("%s focus %s %s-%s days=%s blocked=%s enabled=%s" % (
                    r["id"], r["name"], r["start"], r["end"],
                    ",".join(r["days"]), ",".join(r["blocked_packages"]) or "-",
                    r["enabled"]))
            else:
                parts.append("%s daily %s at %s action=%s enabled=%s" % (
                    r["id"], r["name"], r["at"], r["action"], r["enabled"]))
        return "%d personal rule(s): %s" % (len(parts), " | ".join(parts))

    def evaluate_text(self, package_name: Any, used_minutes_today: Any,
                      current_time: Any = "", weekday: Any = "") -> str:
        pkg = _clean_package(package_name)
        used = used_minutes_today
        if isinstance(used, str) and used.strip().isdigit():
            used = int(used.strip())
        if isinstance(used, bool) or not isinstance(used, int) or used < 0:
            raise PermissionDenied("used_minutes_today must be a non-negative integer")
        decisions = self.evaluate(
            package_name=pkg, used_minutes_today=used,
            current_time=str(current_time or ""), weekday=str(weekday or ""))
        relevant = [d for d in decisions if d["kind"] in ("app_limit", "focus_window")]
        if not relevant:
            return "personal rules: no active rule for %s" % pkg
        rendered = "; ".join(
            "%s (%s, %d min left)" % (d["decision"], d["reason"], d["remaining_minutes"])
            for d in relevant
        )
        return "personal rules for %s: %s" % (pkg, rendered)


_LIMIT_RE = re.compile(r"(\d{1,4})\s*(?:min|mins|minute|minutes|মিনিট)", re.IGNORECASE)
_LIMIT_WORDS = ("limit", "লিমিট", "block", "ব্লক", "dao", "দাও")


def parse_rule_command(text: Any) -> dict[str, Any] | None:
    """Parse 'instagram 20 min limit dao' style text into a rule spec.

    Returns an app_limit spec, or None when the text is not a clear
    limit command. Never guesses a package or a number.
    """
    if not isinstance(text, str) or not text.strip():
        return None
    low = text.strip().lower()
    if not any(word in low for word in _LIMIT_WORDS):
        return None
    match = _LIMIT_RE.search(low)
    if not match:
        return None
    minutes = int(match.group(1))
    package = ""
    for alias, pkg in sorted(APP_ALIASES.items(), key=lambda kv: -len(kv[0])):
        if alias in low:
            package = pkg
            break
    if not package:
        dotted = re.search(r"[a-z][a-z0-9_]*(\.[a-z0-9_]+)+", low)
        if dotted:
            package = dotted.group(0)
    if not package:
        return None
    return {
        "kind": "app_limit",
        "package_name": package,
        "daily_limit_minutes": minutes,
        "hard_block": True,
    }
