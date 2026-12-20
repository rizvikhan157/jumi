"""Jumi Skills / Plugins system (owner item #4) + skill acquisition.

Original Jumi code, stdlib only. A plugin is a *declarative* manifest:
a named bundle of steps over tools that already exist in Jumi's typed
registry, with an exact permission union. There is no code loading, no
dynamic import, no eval and no shell anywhere in this module: a
manifest that tries to carry code (``code``/``entrypoint``/``command``/
``shell``/``script`` fields, unknown top-level keys, nested step args)
is refused at validation. Installing a plugin therefore cannot widen
the tool surface; every step still runs through the skill-manifest
gate, the permission gateway, the typed validator and postcondition
verification on the orchestrator path
(``Orchestrator.execute_verified``), and a step that needs confirmation
stops the run with a minted token instead of executing.

Acquisition (owner requirement: a missing capability should be
obtainable from open source, preview-gated, then reused from the
on-device library): candidates are checked for license, phone-fit
size, pin and manifest validity *before* anything is installed; the
preview shows exactly what would be added (tools, permissions,
network/data access, license, source, pin, manifest hash); install
needs explicit confirmation; installed skills are found by name/tag/
description before any fetch ("reuse installed first"); update,
disable, remove and a content-free audit record (source, version,
hash, license) complete the lifecycle. Remote code is never
downloaded or run: only a declarative Jumi manifest can be installed,
and an incompatible candidate is rejected or left as a pattern to
rebuild Jumi-style - never claimed as copied code.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.parse
from pathlib import Path
from typing import Any

from .policy import ToolPolicyTable
from .skill_manifest import required_permission_for
from .skills import Skill, SkillError, SkillRegistry
from .tools import open_validated_https, validate_https_url

_MAX_PLUGINS = 64
_MAX_STEPS = 8
_MAX_STEP_ARGS = 6
_MAX_ARG_CHARS = 500
_MAX_MANIFEST_BYTES = 64 * 1024
_MAX_CANDIDATE_BYTES = 5 * 1024 * 1024
_MAX_FETCH_BYTES = 256 * 1024

_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+(\.[0-9]+)?([-.+][A-Za-z0-9.-]{1,20})?$")
_ARG_KEY_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_PLACEHOLDER_RE = re.compile(r"\{([a-z][a-z0-9_]*)\}")
_TAG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
_PIN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{6,63}$")

_ALLOWED_TOP_KEYS = frozenset({
    "name", "version", "description", "tools", "permissions",
    "steps", "tags", "enabled",
})
_FORBIDDEN_KEYS = frozenset({
    "code", "entrypoint", "entry_point", "command", "shell", "script",
    "exec", "eval", "import", "run", "main", "path", "binary", "url_code",
})
_NETWORK_TOOLS = frozenset({"browser_open_url", "browser_search_web", "seo_audit_url"})

ALLOWED_LICENSES = frozenset({
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC",
    "Unlicense", "CC0-1.0",
})
_LICENSE_ALIASES = {
    "apache 2.0": "Apache-2.0",
    "apache2": "Apache-2.0",
    "bsd 2-clause": "BSD-2-Clause",
    "bsd-2": "BSD-2-Clause",
    "bsd 3-clause": "BSD-3-Clause",
    "bsd-3": "BSD-3-Clause",
    "cc0": "CC0-1.0",
    "cc0-1.0": "CC0-1.0",
}


def normalize_license(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    clean = re.sub(r"\s+", " ", value).strip()
    if not clean:
        return ""
    alias = _LICENSE_ALIASES.get(clean.lower())
    if alias:
        return alias
    for allowed in ALLOWED_LICENSES:
        if clean.lower() == allowed.lower():
            return allowed
    return clean


def _find_forbidden(node: Any, found: list[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if isinstance(key, str) and key.lower() in _FORBIDDEN_KEYS:
                found.append(key.lower())
            _find_forbidden(value, found)
    elif isinstance(node, (list, tuple)):
        for item in node:
            _find_forbidden(item, found)


def validate_plugin_manifest(
    spec: Any,
    allowed_tools: Any,
    policy_table: ToolPolicyTable | None = None,
) -> tuple[list[str], dict[str, Any] | None]:
    """Validate one declarative plugin manifest. Pure; fail-closed.

    Returns (errors, normalized manifest or None). The normalized
    manifest carries permissions in exact required-union order, so a
    manifest that is missing or over-privileged is refused here and
    again by the skill-manifest gate at run time.
    """
    errors: list[str] = []
    table = policy_table or ToolPolicyTable.builtin()
    allowed = set(allowed_tools or [])
    if not isinstance(spec, dict):
        return ["manifest_not_an_object"], None

    forbidden: list[str] = []
    _find_forbidden(spec, forbidden)
    if forbidden:
        errors.append("forbidden_field:%s" % sorted(set(forbidden))[0])
    unknown_keys = [k for k in spec if k not in _ALLOWED_TOP_KEYS]
    if unknown_keys:
        errors.append("unknown_field:%s" % sorted(str(k) for k in unknown_keys)[0])

    name = spec.get("name")
    if not isinstance(name, str) or not _NAME_RE.match(name.strip()):
        errors.append("bad_name")
        name = ""
    else:
        name = name.strip()

    version = spec.get("version")
    if not isinstance(version, str) or not _VERSION_RE.match(version.strip()):
        errors.append("bad_version")
        version = ""
    else:
        version = version.strip()

    description = spec.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append("bad_description")
        description = ""
    else:
        description = re.sub(r"\s+", " ", description).strip()
        if len(description) > 300 or any(ord(c) < 32 for c in description):
            errors.append("bad_description")
    tools_raw = spec.get("tools")
    tools: list[str] = []
    if not isinstance(tools_raw, (list, tuple)) or not tools_raw:
        errors.append("bad_tools")
    else:
        for tool in tools_raw:
            if not isinstance(tool, str) or not tool.strip():
                errors.append("bad_tool_name")
                continue
            clean = tool.strip()
            if clean not in allowed:
                errors.append("tool_not_available:%s" % clean)
            if clean in tools:
                errors.append("duplicate_tool:%s" % clean)
            tools.append(clean)
        if len(tools) > 16:
            errors.append("too_many_tools")

    required_union: list[str] = []
    unmapped = False
    for tool in tools:
        mapped, perm = required_permission_for(tool, table)
        if not mapped:
            unmapped = True
            errors.append("unmapped_tool:%s" % tool)
        elif perm is not None and perm not in required_union:
            required_union.append(perm)
    if unmapped:
        required_union = []

    permissions_raw = spec.get("permissions")
    declared: list[str] = []
    if permissions_raw is None:
        declared = list(required_union)
    elif isinstance(permissions_raw, (list, tuple)):
        declared = [str(x).strip() for x in permissions_raw if isinstance(x, str)]
        if len(declared) != len(permissions_raw):
            errors.append("bad_permissions")
    else:
        errors.append("bad_permissions")
    if not unmapped and tools and set(declared) != set(required_union):
        errors.append("permission_union_mismatch")
    permissions = list(required_union)

    steps_raw = spec.get("steps")
    steps: list[dict[str, Any]] = []
    if not isinstance(steps_raw, (list, tuple)) or not steps_raw:
        errors.append("bad_steps")
    elif len(steps_raw) > _MAX_STEPS:
        errors.append("too_many_steps")
    else:
        for step in steps_raw:
            if not isinstance(step, dict) or set(step.keys()) != {"tool", "args"}:
                errors.append("bad_step_shape")
                continue
            tool = step.get("tool")
            args = step.get("args")
            if not isinstance(tool, str) or tool.strip() not in tools:
                errors.append("step_tool_not_in_manifest")
                continue
            if not isinstance(args, dict) or len(args) > _MAX_STEP_ARGS:
                errors.append("bad_step_args")
                continue
            clean_args: dict[str, Any] = {}
            step_ok = True
            for key, value in args.items():
                if not isinstance(key, str) or not _ARG_KEY_RE.match(key):
                    errors.append("bad_step_arg_key")
                    step_ok = False
                    continue
                if isinstance(value, bool) or isinstance(value, (int, float)):
                    clean_args[key] = value
                elif isinstance(value, str):
                    if len(value) > _MAX_ARG_CHARS or any(ord(c) < 32 for c in value):
                        errors.append("bad_step_arg_value")
                        step_ok = False
                        continue
                    residue = _PLACEHOLDER_RE.sub("", value)
                    if "{" in residue or "}" in residue:
                        errors.append("bad_step_placeholder")
                        step_ok = False
                        continue
                    clean_args[key] = value
                else:
                    errors.append("bad_step_arg_type")
                    step_ok = False
            if step_ok:
                steps.append({"tool": tool.strip(), "args": clean_args})

    tags_raw = spec.get("tags") or []
    tags: list[str] = []
    if not isinstance(tags_raw, (list, tuple)) or len(tags_raw) > 8:
        errors.append("bad_tags")
    else:
        for tag in tags_raw:
            if not isinstance(tag, str) or not _TAG_RE.match(tag.strip().lower()):
                errors.append("bad_tag")
                continue
            clean = tag.strip().lower()
            if clean not in tags:
                tags.append(clean)

    enabled = spec.get("enabled", False)
    if not isinstance(enabled, bool):
        errors.append("bad_enabled")
        enabled = False

    if errors:
        return errors, None
    return [], {
        "name": name,
        "version": version,
        "description": description,
        "tools": tools,
        "permissions": permissions,
        "steps": steps,
        "tags": tags,
        "enabled": enabled,
    }


def manifest_sha256(manifest: Any) -> str:
    """Content pin for one manifest (canonical JSON, sorted keys)."""
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _substitute(value: Any, inputs: dict[str, Any]) -> tuple[bool, Any]:
    if isinstance(value, str):
        def repl(match: re.Match) -> str:
            key = match.group(1)
            if key not in inputs:
                raise KeyError(key)
            raw = inputs[key]
            if isinstance(raw, bool):
                return "true" if raw else "false"
            return str(raw)
        try:
            out = _PLACEHOLDER_RE.sub(repl, value)
        except KeyError:
            return False, None
        if len(out) > 1000:
            return False, None
        return True, out
    return True, value


class PluginManager:
    """Installed-plugin library: install, enable/disable, run, update,
    remove, reuse-first lookup and content-free audit.

    The manager owns plugin *records* and registers one Skill per
    plugin in the shared SkillRegistry, so the existing manifest gate
    judges every step. Execution goes only through the runner
    (Orchestrator.execute_verified); this module never calls a tool
    handler directly. State persists to one host-chosen JSON file
    (atomic tmp+replace) when a path is supplied; RAM-only otherwise
    (status reports ``persisted=False`` honestly).
    """

    def __init__(
        self,
        registry: SkillRegistry,
        allowed_tools: Any,
        *,
        store_path: Any = None,
        runner: Any = None,
        policy_table: ToolPolicyTable | None = None,
    ) -> None:
        self._registry = registry
        self._allowed = list(allowed_tools or [])
        self._table = policy_table or ToolPolicyTable.builtin()
        self._path = Path(str(store_path)) if store_path else None
        self._runner = runner
        self._records: dict[str, dict[str, Any]] = {}
        self._audit: list[dict[str, Any]] = []
        self._pending: dict[str, Any] | None = None
        self._load_error = ""
        self._load_skipped = 0
        if self._path is not None:
            self._load()

    # -- persistence ---------------------------------------------------------
    def _load(self) -> None:
        assert self._path is not None
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("version") != 1:
                raise ValueError("bad version")
            for record in data.get("plugins") or []:
                if not isinstance(record, dict):
                    self._load_skipped += 1
                    continue
                errors, manifest = validate_plugin_manifest(
                    record.get("manifest"), self._allowed, self._table)
                if errors or manifest is None:
                    self._load_skipped += 1
                    continue
                source = record.get("source") if isinstance(record.get("source"), dict) else {}
                full = {"manifest": manifest, "source": dict(source),
                        "sha256": manifest_sha256(manifest)}
                self._records[manifest["name"]] = full
                self._register(manifest)
        except Exception as exc:  # noqa: BLE001 - corrupt library fails closed
            self._records = {}
            self._load_error = type(exc).__name__

    def _save(self) -> None:
        if self._path is None:
            return
        payload = {
            "version": 1,
            "plugins": [
                {"manifest": r["manifest"], "source": r["source"]}
                for r in (self._records[k] for k in sorted(self._records))
            ],
        }
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(payload, ensure_ascii=True, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self._path)

    def _register(self, manifest: dict[str, Any]) -> None:
        skill = Skill(
            name=manifest["name"],
            version=manifest["version"],
            description=manifest["description"],
            tools=tuple(manifest["tools"]),
            bangla_first=True,
            enabled=bool(manifest.get("enabled")),
            permissions=tuple(manifest["permissions"]),
            tags=tuple(manifest.get("tags") or ()),
        )
        existing = self._registry.get(manifest["name"])
        if existing is not None:
            unregister = getattr(self._registry, "unregister", None)
            if callable(unregister):
                unregister(manifest["name"])
        self._registry.register(skill)

    def _log(self, kind: str, **fields: Any) -> None:
        event: dict[str, Any] = {"seq": len(self._audit) + 1, "kind": kind}
        event.update(fields)
        self._audit.append(event)

    def audit(self) -> list[dict[str, Any]]:
        return [dict(e) for e in self._audit]

    def status(self) -> dict[str, Any]:
        return {
            "persisted": self._path is not None,
            "load_error": self._load_error,
            "load_skipped": self._load_skipped,
            "installed": len(self._records),
            "enabled": sum(1 for r in self._records.values() if r["manifest"].get("enabled")),
            "pending_confirmation": self._pending is not None,
            "code_loading": False,
            "envelope": "declarative_manifest_only",
        }

    # -- records ---------------------------------------------------------------
    def _public(self, record: dict[str, Any]) -> dict[str, Any]:
        manifest = record["manifest"]
        return {
            "name": manifest["name"],
            "version": manifest["version"],
            "description": manifest["description"],
            "tools": list(manifest["tools"]),
            "permissions": list(manifest["permissions"]),
            "steps": len(manifest["steps"]),
            "tags": list(manifest.get("tags") or []),
            "enabled": bool(manifest.get("enabled")),
            "network": any(t in _NETWORK_TOOLS for t in manifest["tools"]),
            "source": dict(record.get("source") or {}),
            "sha256": record.get("sha256", ""),
        }

    def get(self, name: Any) -> dict[str, Any] | None:
        record = self._records.get(name) if isinstance(name, str) else None
        return self._public(record) if record else None

    def list_plugins(self) -> list[dict[str, Any]]:
        return [self._public(self._records[k]) for k in sorted(self._records)]

    def find_installed(self, query: Any) -> list[dict[str, Any]]:
        """Reuse-first lookup by name/tag/description token. Pure local."""
        if not isinstance(query, str) or not query.strip():
            return []
        tokens = [t for t in re.split(r"[^a-z0-9]+", query.lower()) if len(t) >= 3]
        if not tokens:
            return []
        hits: list[dict[str, Any]] = []
        for name in sorted(self._records):
            record = self._records[name]
            manifest = record["manifest"]
            hay = " ".join(
                [manifest["name"].replace("_", " "), manifest["description"]]
                + list(manifest.get("tags") or [])
            ).lower()
            if name.lower() == query.strip().lower() or any(t in hay for t in tokens):
                hits.append(self._public(record))
        return hits

    # -- lifecycle ---------------------------------------------------------------
    def install(self, spec: Any, source: Any = None) -> dict[str, Any]:
        if self._load_error:
            return {"ok": False, "reason": "plugin_store_corrupt", "plugin": None}
        errors, manifest = validate_plugin_manifest(spec, self._allowed, self._table)
        if errors or manifest is None:
            return {"ok": False, "reason": errors[0] if errors else "invalid_manifest", "plugin": None}
        name = manifest["name"]
        if name in self._records:
            return {"ok": False, "reason": "already_installed", "plugin": self._public(self._records[name])}
        if len(self._records) >= _MAX_PLUGINS:
            return {"ok": False, "reason": "plugin_cap_reached", "plugin": None}
        record = {"manifest": manifest, "source": dict(source or {}),
                  "sha256": manifest_sha256(manifest)}
        try:
            self._register(manifest)
        except (SkillError, ValueError) as exc:
            return {"ok": False, "reason": "skill_registration_failed:%s" % type(exc).__name__, "plugin": None}
        self._records[name] = record
        try:
            self._save()
        except Exception:  # noqa: BLE001 - persist failure rolls back install
            del self._records[name]
            unregister = getattr(self._registry, "unregister", None)
            if callable(unregister):
                unregister(name)
            return {"ok": False, "reason": "plugin_store_save_failed", "plugin": None}
        src = record["source"]
        self._log("plugin_installed", plugin=name, version=manifest["version"],
                  sha256=record["sha256"], source_url=str(src.get("url") or ""),
                  license=str(src.get("license") or ""), pin=str(src.get("pin") or ""))
        return {"ok": True, "reason": "ok", "plugin": self._public(record)}

    def update(self, spec: Any, source: Any = None) -> dict[str, Any]:
        errors, manifest = validate_plugin_manifest(spec, self._allowed, self._table)
        if errors or manifest is None:
            return {"ok": False, "reason": errors[0] if errors else "invalid_manifest", "plugin": None}
        name = manifest["name"]
        old = self._records.get(name)
        if old is None:
            return {"ok": False, "reason": "not_installed", "plugin": None}
        new_source = dict(source or {})
        version_changed = manifest["version"] != old["manifest"]["version"]
        pin_changed = str(new_source.get("pin") or "") != str((old.get("source") or {}).get("pin") or "")
        if not version_changed and not pin_changed:
            return {"ok": False, "reason": "same_version_and_pin", "plugin": self._public(old)}
        # An update lands disabled until the user re-enables it: changed
        # steps never inherit the old grant of trust silently.
        manifest = dict(manifest)
        manifest["enabled"] = False
        record = {"manifest": manifest, "source": new_source,
                  "sha256": manifest_sha256(manifest)}
        old_record = self._records[name]
        self._records[name] = record
        try:
            self._register(manifest)
            self._save()
        except Exception:  # noqa: BLE001
            self._records[name] = old_record
            try:
                self._register(old_record["manifest"])
            except Exception:  # noqa: BLE001
                pass
            return {"ok": False, "reason": "plugin_update_failed", "plugin": None}
        self._log("plugin_updated", plugin=name, version=manifest["version"],
                  sha256=record["sha256"], source_url=str(new_source.get("url") or ""),
                  license=str(new_source.get("license") or ""), pin=str(new_source.get("pin") or ""))
        return {"ok": True, "reason": "ok", "plugin": self._public(record)}

    def remove(self, name: Any) -> dict[str, Any]:
        if not isinstance(name, str) or name not in self._records:
            return {"ok": False, "reason": "not_installed", "plugin": None}
        if self._pending is not None and self._pending.get("plugin") == name:
            self._pending = None
        record = self._records.pop(name)
        unregister = getattr(self._registry, "unregister", None)
        if callable(unregister):
            unregister(name)
        try:
            self._save()
        except Exception:  # noqa: BLE001
            self._records[name] = record
            try:
                self._register(record["manifest"])
            except Exception:  # noqa: BLE001
                pass
            return {"ok": False, "reason": "plugin_store_save_failed", "plugin": None}
        self._log("plugin_removed", plugin=name)
        return {"ok": True, "reason": "ok", "plugin": self._public(record)}

    def set_enabled(self, name: Any, enabled: bool) -> dict[str, Any]:
        record = self._records.get(name) if isinstance(name, str) else None
        if record is None:
            return {"ok": False, "reason": "not_installed", "plugin": None}
        if not isinstance(enabled, bool):
            return {"ok": False, "reason": "bad_enabled_flag", "plugin": None}
        old = record["manifest"].get("enabled")
        record["manifest"]["enabled"] = enabled
        try:
            if enabled:
                self._registry.enable(name)
            else:
                self._registry.disable(name)
            self._save()
        except Exception:  # noqa: BLE001
            record["manifest"]["enabled"] = old
            return {"ok": False, "reason": "plugin_update_failed", "plugin": None}
        self._log("plugin_enabled" if enabled else "plugin_disabled", plugin=name)
        return {"ok": True, "reason": "ok", "plugin": self._public(record)}

    # -- execution -----------------------------------------------------------------
    def _prepare_steps(self, record: dict[str, Any], inputs: Any) -> tuple[str, list[dict[str, Any]]]:
        if inputs is None:
            inputs = {}
        if not isinstance(inputs, dict):
            return "bad_inputs", []
        for value in inputs.values():
            if not isinstance(value, (str, int, float, bool)):
                return "bad_input_type", []
        prepared: list[dict[str, Any]] = []
        for step in record["manifest"]["steps"]:
            args: dict[str, Any] = {}
            for key, value in step["args"].items():
                ok, substituted = _substitute(value, inputs)
                if not ok:
                    return "missing_input", []
                args[key] = substituted
            prepared.append({"tool": step["tool"], "args": args})
        return "ok", prepared

    def _execute_from(self, name: str, prepared: list[dict[str, Any]], start: int,
                      inputs: dict[str, Any]) -> dict[str, Any]:
        runner = self._runner
        if runner is None or not callable(getattr(runner, "execute_verified", None)):
            return {"status": "blocked", "reason": "no_executor", "plugin": name, "steps": []}
        completed: list[dict[str, Any]] = []
        for index in range(start, len(prepared)):
            step = prepared[index]
            outcome = runner.execute_verified(step["tool"], dict(step["args"]))
            status_value = getattr(getattr(outcome, "status", None), "value", str(getattr(outcome, "status", "")))
            reason = str(getattr(outcome, "reason", "") or "")
            self._log("plugin_step", plugin=name, step=index, tool=step["tool"],
                      outcome=status_value, reason=reason[:80])
            if getattr(outcome, "is_success", False):
                completed.append({"index": index, "tool": step["tool"], "status": "succeeded"})
                continue
            if status_value == "needs_confirmation":
                defer = getattr(runner, "defer_call", None)
                if not callable(defer):
                    return {"status": "blocked", "reason": "no_defer_path", "plugin": name, "steps": completed}
                token = defer(step["tool"], dict(step["args"]))
                self._pending = {
                    "plugin": name, "next_index": index + 1,
                    "inputs": dict(inputs), "token": token,
                    "tool": step["tool"], "args": dict(step["args"]),
                }
                return {"status": "needs_confirmation", "reason": "approval_required",
                        "plugin": name, "token": token, "steps": completed}
            self._pending = None
            return {"status": "blocked", "reason": reason or status_value,
                    "plugin": name, "steps": completed}
        self._pending = None
        return {"status": "completed", "reason": "ok", "plugin": name, "steps": completed}

    def run(self, name: Any, inputs: Any = None) -> dict[str, Any]:
        record = self._records.get(name) if isinstance(name, str) else None
        if record is None:
            return {"status": "blocked", "reason": "unknown_plugin", "plugin": str(name or ""), "steps": []}
        if not record["manifest"].get("enabled"):
            return {"status": "blocked", "reason": "plugin_disabled", "plugin": name, "steps": []}
        if self._pending is not None:
            return {"status": "blocked", "reason": "confirmation_pending", "plugin": name, "steps": []}
        reason, prepared = self._prepare_steps(record, inputs or {})
        if reason != "ok":
            return {"status": "blocked", "reason": reason, "plugin": name, "steps": []}
        self._log("plugin_run", plugin=name, steps=len(prepared))
        return self._execute_from(name, prepared, 0, dict(inputs or {}))

    def resume(self) -> dict[str, Any]:
        """Continue after the caller resolved the pending confirmation
        through Orchestrator.confirm(token). The confirmed step must
        appear as the last executed verified call, else fail closed."""
        pending = self._pending
        if pending is None:
            return {"status": "blocked", "reason": "no_pending_confirmation", "plugin": "", "steps": []}
        name = pending["plugin"]
        record = self._records.get(name)
        if record is None or not record["manifest"].get("enabled"):
            self._pending = None
            return {"status": "blocked", "reason": "plugin_unavailable", "plugin": name, "steps": []}
        executed = getattr(self._runner, "executed", None) or []
        confirmed_ok = False
        if executed:
            last = executed[-1]
            try:
                last_tool, last_args, last_outcome = last[0], dict(last[1]), last[2]
                confirmed_ok = (
                    last_tool == pending["tool"]
                    and last_args == pending["args"]
                    and bool(getattr(last_outcome, "is_success", False))
                )
            except Exception:  # noqa: BLE001 - malformed record fails closed
                confirmed_ok = False
        if not confirmed_ok:
            self._pending = None
            return {"status": "blocked", "reason": "confirmation_not_executed", "plugin": name, "steps": []}
        reason, prepared = self._prepare_steps(record, pending.get("inputs") or {})
        if reason != "ok":
            self._pending = None
            return {"status": "blocked", "reason": reason, "plugin": name, "steps": []}
        done = [{"index": pending["next_index"] - 1, "tool": pending["tool"], "status": "succeeded"}]
        result = self._execute_from(name, prepared, int(pending["next_index"]), dict(pending.get("inputs") or {}))
        result["steps"] = done + list(result.get("steps") or [])
        return result

    def pending_status(self) -> dict[str, Any]:
        if self._pending is None:
            return {"pending": False}
        return {
            "pending": True,
            "plugin": self._pending.get("plugin", ""),
            "next_step": self._pending.get("next_index"),
            "tool": self._pending.get("tool", ""),
        }


# ---------------------------------------------------------------------------
# Open-source acquisition: preview-gated, reuse-first, never remote code.
# ---------------------------------------------------------------------------


def evaluate_candidate(
    candidate: Any,
    allowed_tools: Any,
    policy_table: ToolPolicyTable | None = None,
) -> dict[str, Any]:
    """License/phone-fit/pin/manifest evaluation for one candidate.

    Returns a preview record the permission gate shows the user. ``ok``
    means installable as a declarative Jumi plugin; anything else is
    rejected with named reasons (a license rejection also sets
    ``pattern_rebuild_available`` when the manifest shape itself is
    valid - the pattern may be rebuilt Jumi-style, never copied).
    """
    table = policy_table or ToolPolicyTable.builtin()
    if not isinstance(candidate, dict):
        return {"ok": False, "reasons": ["candidate_not_an_object"], "preview": {}}
    errors: list[str] = []
    license_clean = normalize_license(candidate.get("license"))
    license_ok = license_clean in ALLOWED_LICENSES
    if not license_ok:
        errors.append("license_not_allowed:%s" % (license_clean or "missing"))

    source_url = candidate.get("source_url") or candidate.get("url") or ""
    host = ""
    if not isinstance(source_url, str) or not source_url.strip():
        errors.append("missing_source_url")
        source_url = ""
    else:
        try:
            host = validate_https_url(source_url.strip())
        except Exception:  # noqa: BLE001
            errors.append("source_url_not_public_https")

    pin = candidate.get("pin")
    if not isinstance(pin, str) or not _PIN_RE.match(pin.strip()):
        errors.append("missing_or_bad_pin")
        pin = ""
    else:
        pin = pin.strip()

    size = candidate.get("size_bytes")
    if isinstance(size, (int, float)) and not isinstance(size, bool):
        if size > _MAX_CANDIDATE_BYTES:
            errors.append("candidate_too_large_for_phone")

    manifest = candidate.get("manifest")
    manifest_errors: list[str] = []
    normalized: dict[str, Any] | None = None
    digest = ""
    if manifest is None:
        errors.append("missing_manifest")
    else:
        try:
            encoded = json.dumps(manifest, sort_keys=True, ensure_ascii=True).encode("utf-8")
        except Exception:  # noqa: BLE001
            encoded = b""
            errors.append("manifest_not_serializable")
        if len(encoded) > _MAX_MANIFEST_BYTES:
            errors.append("manifest_too_large_for_phone")
        manifest_errors, normalized = validate_plugin_manifest(manifest, allowed_tools, table)
        errors.extend(manifest_errors)
        if normalized is not None:
            digest = manifest_sha256(normalized)

    preview: dict[str, Any] = {
        "name": candidate.get("name") or (normalized or {}).get("name", ""),
        "version": (normalized or {}).get("version") or candidate.get("version") or "",
        "license": license_clean,
        "source_url": source_url.strip() if isinstance(source_url, str) else "",
        "source_host": host,
        "pin": pin,
        "manifest_sha256": digest,
        "tools": list((normalized or {}).get("tools") or []),
        "permissions": list((normalized or {}).get("permissions") or []),
        "network": any(t in _NETWORK_TOOLS for t in (normalized or {}).get("tools") or []),
        "description": candidate.get("description") or (normalized or {}).get("description", ""),
        "remote_code_executed": False,
        "install_format": "declarative_jumi_manifest_only",
    }
    return {
        "ok": not errors,
        "reasons": errors,
        "pattern_rebuild_available": bool(
            not license_ok and normalized is not None and not manifest_errors
        ),
        "preview": preview,
        "manifest": normalized,
    }


def _urllib_transport(url: str) -> bytes:
    """Default transport: one https GET through the validated opener
    (every redirect hop and the final URL re-checked), hard cap."""
    with open_validated_https(
        url, headers={"User-Agent": "Jumi-Skill-Acquire/1.0"}, timeout=10
    ) as response:
        return response.read(_MAX_FETCH_BYTES + 1)


class GitHubCandidateSource:
    """Real GitHub candidate source over an injectable byte transport.

    Search uses the public repository API; fetch resolves the pinned
    HEAD commit and downloads ``jumi.plugin.json`` from that exact pin.
    No credentials are needed or accepted; every failure raises, and
    the caller fails closed. Tests inject a fake transport - no test
    touches the network.
    """

    def __init__(self, transport: Any = None) -> None:
        self._transport = transport if callable(transport) else _urllib_transport

    def _get_json(self, url: str) -> Any:
        validate_https_url(url)
        raw = self._transport(url)
        if not isinstance(raw, (bytes, bytearray)) or len(raw) > _MAX_FETCH_BYTES:
            raise ValueError("transport_refused")
        return json.loads(bytes(raw).decode("utf-8"))

    def search(self, query: Any) -> list[dict[str, Any]]:
        if not isinstance(query, str) or not query.strip():
            return []
        import urllib.parse

        url = "https://api.github.com/search/repositories?q=%s&per_page=5" % (
            urllib.parse.quote_plus(query.strip())
        )
        data = self._get_json(url)
        items = data.get("items") if isinstance(data, dict) else None
        out: list[dict[str, Any]] = []
        if not isinstance(items, list):
            return out
        for item in items[:5]:
            if not isinstance(item, dict):
                continue
            lic = item.get("license") or {}
            out.append({
                "name": item.get("full_name") or item.get("name") or "",
                "source_url": item.get("html_url") or "",
                "license": lic.get("spdx_id") or "" if isinstance(lic, dict) else "",
                "size_bytes": int(item.get("size") or 0) * 1024,
                "pin": "",
                "manifest": None,
                "description": item.get("description") or "",
            })
        return out

    def fetch(self, candidate: dict[str, Any]) -> dict[str, Any]:
        """Resolve pin + manifest for one search candidate (fail-closed)."""
        enriched = dict(candidate)
        enriched.setdefault("fetch_error", "")
        source_url = str(candidate.get("source_url") or "")
        parts = [p for p in urlsplit_parts(source_url) if p]
        if len(parts) != 2:
            # Exactly owner/repo: extra segments (tree/branch/path,
            # releases, ...) would make the preview claim one URL
            # while the pin below proves the repo root - refuse
            # rather than silently taking the first two parts.
            enriched["fetch_error"] = "bad_source_url"
            return enriched
        try:
            source_host = validate_https_url(source_url.strip())
        except Exception:  # noqa: BLE001 - bad URL stays an explicit fetch error
            enriched["fetch_error"] = "bad_source_url"
            return enriched
        if source_host != "github.com":
            # The pin/manifest below are fetched from api.github.com for
            # the path's owner/repo; a non-GitHub source_url would make
            # the preview claim one repo while the pin proves another.
            enriched["fetch_error"] = "bad_source_host"
            return enriched
        owner, repo = parts[0], parts[1].removesuffix(".git")
        try:
            head = self._get_json(
                "https://api.github.com/repos/%s/%s/commits/HEAD"
                % (urllib.parse.quote(owner, safe=""), urllib.parse.quote(repo, safe=""))
            )
            sha = str((head or {}).get("sha") or "")
            if not _PIN_RE.match(sha):
                enriched["fetch_error"] = "pin_unresolved"
                return enriched
            enriched["pin"] = sha
            raw_url = "https://raw.githubusercontent.com/%s/%s/%s/jumi.plugin.json" % (
                urllib.parse.quote(owner, safe=""),
                urllib.parse.quote(repo, safe=""),
                urllib.parse.quote(sha, safe=""))
            manifest = self._get_json(raw_url)
            if isinstance(manifest, dict):
                enriched["manifest"] = manifest
            else:
                enriched["fetch_error"] = "manifest_not_an_object"
        except Exception as exc:  # noqa: BLE001 - fetch faults stay explicit
            enriched["fetch_error"] = type(exc).__name__
        return enriched


def urlsplit_parts(url: str) -> list[str]:
    from urllib.parse import urlsplit

    try:
        return [p for p in urlsplit(url).path.split("/") if p]
    except Exception:  # noqa: BLE001
        return []


def acquire_skill(
    manager: PluginManager,
    query: Any,
    source: Any = None,
    *,
    confirmed: bool = False,
    candidate_name: Any = "",
) -> dict[str, Any]:
    """Reuse-first, preview-gated acquisition into the plugin library.

    Order is the contract: installed skill first (no fetch), then
    candidate evaluation, then - only with ``confirmed=True`` - install.
    Without confirmation nothing is installed and the previews are the
    exact answer shown to the user.
    """
    installed = manager.find_installed(query)
    if installed:
        return {
            "status": "already_installed",
            "fetched": False,
            "plugin": installed[0],
            "candidates": [],
        }
    if source is None:
        return {"status": "unavailable", "reason": "no_candidate_source",
                "fetched": False, "candidates": []}
    try:
        raw_candidates = source.search(query)
    except Exception as exc:  # noqa: BLE001 - source faults fail closed
        return {"status": "failed", "reason": "source_search_failed:%s" % type(exc).__name__,
                "fetched": True, "candidates": []}
    if not isinstance(raw_candidates, list) or not raw_candidates:
        return {"status": "no_candidates", "reason": "no_open_source_candidate",
                "fetched": True, "candidates": []}

    fetch = getattr(source, "fetch", None)
    evaluated: list[dict[str, Any]] = []
    for candidate in raw_candidates:
        current = candidate
        if isinstance(candidate, dict) and candidate.get("manifest") is None and callable(fetch):
            try:
                fetched = fetch(candidate)
                if isinstance(fetched, dict):
                    current = fetched
            except Exception:  # noqa: BLE001 - per-candidate fetch fault recorded
                current = dict(candidate)
                current["fetch_error"] = "fetch_failed"
        result = evaluate_candidate(current, manager._allowed, manager._table)
        result["fetch_error"] = str(current.get("fetch_error") or "") if isinstance(current, dict) else ""
        evaluated.append(result)

    previews = [
        {"ok": e["ok"], "reasons": e["reasons"], **e["preview"]}
        for e in evaluated
    ]
    if not confirmed:
        return {"status": "preview", "fetched": True, "candidates": previews}

    target: dict[str, Any] | None = None
    wanted = str(candidate_name or "").strip()
    for entry in evaluated:
        if not entry["ok"]:
            continue
        if wanted and entry["preview"].get("name") != wanted and (entry.get("manifest") or {}).get("name") != wanted:
            continue
        target = entry
        break
    if target is None or target.get("manifest") is None:
        return {
            "status": "rejected",
            "reason": "no_installable_candidate",
            "fetched": True,
            "pattern_rebuild_available": any(e["pattern_rebuild_available"] for e in evaluated),
            "candidates": previews,
        }

    manifest = target["manifest"]
    preview = target["preview"]
    source_record = {
        "kind": "github",
        "url": preview.get("source_url", ""),
        "license": preview.get("license", ""),
        "pin": preview.get("pin", ""),
        "sha256": preview.get("manifest_sha256", ""),
        "version": preview.get("version", ""),
    }
    existing = manager.get(manifest["name"])
    if existing is not None:
        result = manager.update(manifest, source=source_record)
    else:
        result = manager.install(manifest, source=source_record)
    return {
        "status": "installed" if result.get("ok") else "install_failed",
        "reason": result.get("reason", ""),
        "fetched": True,
        "plugin": result.get("plugin"),
        "preview": preview,
        "candidates": previews,
    }
