"""Typed tool registry and execution adapters.

A tool is a `ToolSpec` (name, risk, description, typed parameters) plus a
handler. The registry is the single source of truth for what exists.

Hard rules enforced here, not in the model:
  * No shell tool. Filesystem access exists only as the host-confined
    local-notes tools (registered only when the host supplies a writer
    confined to its own notes folder) and the confined-photo
    metadata tools (registered only when the host supplies a reader
    confined to its own photos folder; metadata only, never image
    bytes). Network access exists only as
    the validated https link opener (registered only when the host
    supplies an opener), never as a general network tool.
  * Every tool declares its parameters; a call with an unexpected argument is
    rejected by the gate rather than passed through to Python's **kwargs.
  * `risk=True` means the permission layer will demand a human approval.

`PlatformToolAdapter` is how a Windows companion or a robot exposes a
capability: it wraps a `PlatformBridge` capability as a normal risky tool, so
it goes through the same gate and the same verifier as everything else.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Callable

from .security import Outcome, PermissionDenied, Status, ToolSpec
from .tools import (
    ConfinedPhotoReader,
    LocalNoteWriter,
    NoteStore,
    forbidden_action,
    make_browser_open,
    validate_https_url,
    word_count,
)


@dataclass(frozen=True)
class Param:
    name: str
    type: str = "string"
    description: str = ""
    required: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type,
            "description": self.description,
            "required": self.required,
        }


@dataclass(frozen=True)
class TypedTool:
    spec: ToolSpec
    params: tuple[Param, ...]
    handler: Callable[..., Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.spec.name,
            "risky": self.spec.risky,
            "description": self.spec.description,
            "params": [p.as_dict() for p in self.params],
        }


_JSON_TYPE_MAP = {
    "string": "string",
    "text": "string",
    "int": "integer",
    "integer": "integer",
    "number": "number",
    "float": "number",
    "bool": "boolean",
    "boolean": "boolean",
    "object": "object",
    "array": "array",
}


def _json_type(param_type):
    key = str(param_type or "").strip().lower()
    if key not in _JSON_TYPE_MAP:
        raise ValueError("unknown_param_type:" + str(param_type))
    return _JSON_TYPE_MAP[key]


def mcp_tools_export(registry):
    """MCP-shaped tool export from the existing registry (Item 2).

    Shape only: {"tools": [{name, description, inputSchema}]}.
    Honestly labelled: no MCP server, no transport. Fails closed
    (ValueError) on an unknown param type instead of guessing.
    """
    tools = []
    for spec in registry.specs():
        typed = registry.typed(spec.name)
        props = {}
        required = []
        for prm in (typed.params if typed else ()):
            props[prm.name] = {"type": _json_type(prm.type), "description": prm.description}
            if prm.required:
                required.append(prm.name)
        tools.append({
            "name": spec.name,
            "description": spec.description,
            "inputSchema": {"type": "object", "properties": props, "required": required},
        })
    tools.sort(key=lambda x: x["name"])
    return {"tools": tools}


def mcp_export_status():
    return {"mcp_server": False, "transport": "none", "shape_only": True,
            "honesty": "MCP-shaped export only; no MCP server or transport in Jumi"}


def signed_tool_registry_status(signing_key: Any = None) -> dict[str, Any]:
    """Fail-closed signing status; no signing service or key is shipped."""
    return {"signed": False, "verified": False,
            "reason": "signing_key_and_signature_proof_unavailable",
            "registry_backend": False, "transport": "none"}


def sign_tool_registry(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
    """Signing is deliberately unavailable until a real key path is approved."""
    return signed_tool_registry_status()


def validate_mcp_export(export, registry):
    """Return list of mismatch strings; empty means export matches registry."""
    errors = []
    if not isinstance(export, dict) or set(export.keys()) != {"tools"}:
        return ["export_shape_invalid"]
    tools = export.get("tools")
    if not isinstance(tools, list):
        return ["tools_not_list"]
    try:
        expected = mcp_tools_export(registry)
    except ValueError as exc:
        return [str(exc)]
    exp_by_name = {x["name"]: x for x in expected["tools"]}
    got_by_name = {}
    for item in tools:
        if not isinstance(item, dict) or set(item.keys()) != {"name", "description", "inputSchema"}:
            errors.append("tool_shape_invalid")
            continue
        got_by_name[item["name"]] = item
    if set(got_by_name) != set(exp_by_name):
        errors.append("tool_name_set_mismatch")
    for name, exp in exp_by_name.items():
        got = got_by_name.get(name)
        if got is None:
            continue
        if got.get("description") != exp["description"]:
            errors.append("description_mismatch:" + name)
        if got.get("inputSchema") != exp["inputSchema"]:
            errors.append("input_schema_mismatch:" + name)
    return errors


class ToolRegistryImpl:
    """Typed registry. Absence is denial."""

    def __init__(self) -> None:
        self._tools: dict[str, TypedTool] = {}

    def add(self, tool: TypedTool) -> None:
        if tool.spec.name in self._tools:
            raise ValueError(f"tool already registered: {tool.spec.name}")
        self._tools[tool.spec.name] = tool

    def get(self, name: str) -> ToolSpec | None:
        tool = self._tools.get(name)
        return tool.spec if tool else None

    def typed(self, name: str) -> TypedTool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)

    def specs(self) -> list[ToolSpec]:
        return [t.spec for t in self._tools.values()]

    def handlers(self) -> dict[str, Callable[..., Any]]:
        return {name: t.handler for name, t in self._tools.items()}

    def describe(self) -> list[dict[str, Any]]:
        return [t.as_dict() for t in self._tools.values()]

    def mcp_export(self) -> dict[str, Any]:
        return mcp_tools_export(self)

    def validate_mcp_export(self, export: Any) -> list[str]:
        return validate_mcp_export(export, self)

    def validate_args(self, name: str, args: dict[str, Any]) -> str | None:
        """Return an error string, or None when the args are acceptable."""
        tool = self._tools.get(name)
        if tool is None:
            return "tool_not_allowlisted"
        if not isinstance(args, dict):
            return "args_not_a_dict"
        declared = {p.name for p in tool.params}
        extra = set(args) - declared
        if extra:
            return f"unexpected_args:{sorted(extra)}"
        missing = {p.name for p in tool.params if p.required} - set(args)
        if missing:
            return f"missing_args:{sorted(missing)}"
        return None

    def verifiers(self) -> dict[str, Callable[[dict[str, Any], Outcome], Outcome]]:
        """Evidence-backed checkers for the host-backed shipped tools.

        Same runtime-registration contract as
        ``PlatformToolAdapter.verifier_for``: a checker never blesses a
        payload on its own say-so. Confined-note checkers re-derive the
        result from the writer's audit trail and a fresh confined read or
        listing; the browser checker requires the opener handler's audit
        tail to name the independently validated host. Without the host
        objects no checker is produced, so the tool stays unverifiable
        (UNKNOWN) exactly as before.
        """
        handlers = self.handlers()
        checks: dict[str, Callable[[dict[str, Any], Outcome], Outcome]] = {}

        writer = None
        for tool_name in (
            "local_file_note_write",
            "local_file_note_read",
            "local_file_note_list",
        ):
            candidate = getattr(handlers.get(tool_name), "__self__", None)
            if candidate is not None:
                writer = candidate
                break
        if (
            writer is not None
            and hasattr(writer, "audit")
            and hasattr(writer, "read")
            and hasattr(writer, "list_notes")
        ):
            def check_write(args: dict[str, Any], outcome: Outcome) -> Outcome:
                filename = args.get("filename")
                text = args.get("text")
                if not isinstance(filename, str) or not isinstance(text, str):
                    return Outcome(Status.FAILED, "verification_mismatch")
                data = text.encode("utf-8")
                if outcome.payload != f"stored local note ({len(data)} bytes)":
                    return Outcome(Status.FAILED, "verification_mismatch")
                digest = hashlib.sha256(data).hexdigest()[:12]
                try:
                    rows = writer.audit()
                except Exception:  # noqa: BLE001 - no observable record, no blessing
                    return Outcome(Status.UNKNOWN, "unverified_tool")
                if not any(
                    row.get("filename") == filename
                    and row.get("bytes") == len(data)
                    and row.get("sha256") == digest
                    for row in rows
                ):
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_read(args: dict[str, Any], outcome: Outcome) -> Outcome:
                filename = args.get("filename")
                if not isinstance(filename, str) or not isinstance(outcome.payload, str):
                    return Outcome(Status.FAILED, "verification_mismatch")
                try:
                    # Fresh confined re-read: the same writer re-derives the
                    # current file content; a fabricated or stale payload
                    # cannot match it.
                    expected = writer.read(filename)
                except Exception:  # noqa: BLE001 - re-read failure fails closed
                    return Outcome(Status.FAILED, "verification_mismatch")
                if expected != outcome.payload:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_list(args: dict[str, Any], outcome: Outcome) -> Outcome:
                try:
                    expected = writer.list_notes()
                except Exception:  # noqa: BLE001 - re-list failure fails closed
                    return Outcome(Status.FAILED, "verification_mismatch")
                if outcome.payload != expected:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_note_search(args, outcome):
                query = args.get("query")
                if not isinstance(query, str) or not isinstance(outcome.payload, str):
                    return Outcome(Status.FAILED, "verification_mismatch")
                try:
                    expected = writer.search_notes(query)
                except Exception:
                    return Outcome(Status.FAILED, "verification_mismatch")
                if expected != outcome.payload:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            checks["local_file_note_write"] = check_write
            checks["local_file_note_search"] = check_note_search
            checks["local_file_note_read"] = check_read
            checks["local_file_note_list"] = check_list

        browser_handler = handlers.get("browser_open_url")
        browser_audit = getattr(browser_handler, "audit", None)
        if isinstance(browser_audit, list):
            def check_open(args: dict[str, Any], outcome: Outcome) -> Outcome:
                try:
                    host = validate_https_url(args.get("url"))
                except Exception:  # noqa: BLE001 - invalid URL cannot verify
                    return Outcome(Status.FAILED, "verification_mismatch")
                if outcome.payload != f"opened https link ({host})":
                    return Outcome(Status.FAILED, "verification_mismatch")
                if not browser_audit or browser_audit[-1].get("host") != host:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            checks["browser_open_url"] = check_open

        search_handler = handlers.get("browser_search_web")
        search_provider_obj = getattr(search_handler, "__self__", None)
        if (
            search_provider_obj is not None
            and hasattr(search_provider_obj, "search")
            and hasattr(search_provider_obj, "cached")
            and hasattr(search_provider_obj, "audit")
        ):
            def check_search(args: dict[str, Any], outcome: Outcome) -> Outcome:
                # Evidence never re-fetches: the provider's in-memory
                # cache must hold exactly this payload for this query,
                # and its audit tail must carry that query's digest.
                # No cache entry means no observable search happened.
                from .search_web import query_digest, validate_search_query

                try:
                    clean_query = validate_search_query(args.get("query"))
                    expected = search_provider_obj.cached(clean_query)
                except Exception:  # noqa: BLE001 - bad query cannot verify
                    return Outcome(Status.FAILED, "verification_mismatch")
                if expected is None or outcome.payload != expected:
                    return Outcome(Status.FAILED, "verification_mismatch")
                try:
                    rows = search_provider_obj.audit()
                except Exception:  # noqa: BLE001 - no record, no blessing
                    return Outcome(Status.UNKNOWN, "unverified_tool")
                if not rows or rows[-1].get("query_sha256") != query_digest(clean_query):
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            checks["browser_search_web"] = check_search

        photo_reader = None
        for tool_name in ("local_photo_list", "local_photo_info"):
            candidate = getattr(handlers.get(tool_name), "__self__", None)
            if candidate is not None:
                photo_reader = candidate
                break
        if (
            photo_reader is not None
            and hasattr(photo_reader, "audit")
            and hasattr(photo_reader, "list_photos")
            and hasattr(photo_reader, "photo_info")
        ):
            def check_photo_list(args: dict[str, Any], outcome: Outcome) -> Outcome:
                try:
                    expected = photo_reader.list_photos()
                except Exception:  # noqa: BLE001 - re-list failure fails closed
                    return Outcome(Status.FAILED, "verification_mismatch")
                if outcome.payload != expected:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_photo_info(args: dict[str, Any], outcome: Outcome) -> Outcome:
                filename = args.get("filename")
                if not isinstance(filename, str) or not isinstance(outcome.payload, str):
                    return Outcome(Status.FAILED, "verification_mismatch")
                try:
                    # Fresh confined re-derivation: the same reader
                    # re-computes the metadata from disk; a fabricated
                    # or stale payload cannot match it.
                    expected = photo_reader.photo_info(filename)
                except Exception:  # noqa: BLE001 - re-derivation failure fails closed
                    return Outcome(Status.FAILED, "verification_mismatch")
                if expected != outcome.payload:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_photo_search(args, outcome):
                if not isinstance(outcome.payload, str):
                    return Outcome(Status.FAILED, "verification_mismatch")
                try:
                    expected = photo_reader.search_photos(
                        args.get("name_contains", "") or "",
                        args.get("format", "") or "",
                    )
                except Exception:
                    return Outcome(Status.FAILED, "verification_mismatch")
                if expected != outcome.payload:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            checks["local_photo_list"] = check_photo_list
            checks["local_photo_search"] = check_photo_search
            checks["local_photo_info"] = check_photo_info

        # Owner item #1: SEO audit checker - never re-fetches. The
        # auditor's cache must hold exactly this payload for this URL
        # and its audit tail must carry this URL's digest + host.
        seo_handler = handlers.get("seo_audit_url")
        seo_obj = getattr(seo_handler, "__self__", None)
        if (
            seo_obj is not None
            and hasattr(seo_obj, "cached")
            and hasattr(seo_obj, "audit")
        ):
            def check_seo(args: dict[str, Any], outcome: Outcome) -> Outcome:
                from .seo_audit import url_digest

                url = args.get("url") if isinstance(args.get("url"), str) else ""
                try:
                    host = validate_https_url(url)
                    expected = seo_obj.cached(url.strip())
                except Exception:  # noqa: BLE001 - bad URL cannot verify
                    return Outcome(Status.FAILED, "verification_mismatch")
                if expected is None or outcome.payload != expected:
                    return Outcome(Status.FAILED, "verification_mismatch")
                try:
                    rows = seo_obj.audit()
                except Exception:  # noqa: BLE001
                    return Outcome(Status.UNKNOWN, "unverified_tool")
                if (
                    not rows
                    or rows[-1].get("url_sha256") != url_digest(url.strip())
                    or rows[-1].get("host") != host
                ):
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            checks["seo_audit_url"] = check_seo

        # Owner item #7: rules checkers reload the store from disk and
        # re-derive the exact expected state/payload. A payload the
        # persisted store cannot reproduce is never blessed.
        rules_store = None
        for _tool_name in (
            "personal_rule_set_app_limit",
            "personal_rule_list",
            "personal_rule_evaluate",
        ):
            _candidate = getattr(handlers.get(_tool_name), "__self__", None)
            if _candidate is not None and hasattr(_candidate, "list_rules"):
                rules_store = _candidate
                break
        if rules_store is not None:
            def _reload_rules() -> bool:
                try:
                    rules_store.reload_from_disk()
                    return True
                except Exception:  # noqa: BLE001
                    return False

            def check_rule_set(args: dict[str, Any], outcome: Outcome) -> Outcome:
                if not _reload_rules():
                    return Outcome(Status.FAILED, "verification_mismatch")
                pkg = args.get("package_name")
                if isinstance(pkg, str):
                    # The store may have resolved a display-name alias.
                    from .personal_rules import APP_ALIASES

                    pkg = APP_ALIASES.get(pkg.strip().lower(), pkg.strip().lower())
                match = [
                    r for r in rules_store.list_rules()
                    if r.get("kind") == "app_limit" and r.get("package_name") == pkg
                ]
                if len(match) != 1:
                    return Outcome(Status.FAILED, "verification_mismatch")
                record = match[0]
                expected = (
                    "personal app limit set: %s %d min/day (rule %s)"
                    % (record["package_name"], record["daily_limit_minutes"], record["id"])
                )
                if outcome.payload != expected:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_rule_remove(args: dict[str, Any], outcome: Outcome) -> Outcome:
                if not _reload_rules():
                    return Outcome(Status.FAILED, "verification_mismatch")
                rid = args.get("rule_id")
                if not isinstance(rid, str) or outcome.payload != "personal rule removed: %s" % rid.strip():
                    return Outcome(Status.FAILED, "verification_mismatch")
                if any(r.get("id") == rid.strip() for r in rules_store.list_rules()):
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_rule_list(args: dict[str, Any], outcome: Outcome) -> Outcome:
                if not _reload_rules():
                    return Outcome(Status.FAILED, "verification_mismatch")
                try:
                    expected = rules_store.list_text()
                except Exception:  # noqa: BLE001
                    return Outcome(Status.FAILED, "verification_mismatch")
                if outcome.payload != expected:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_rule_evaluate(args: dict[str, Any], outcome: Outcome) -> Outcome:
                if not _reload_rules():
                    return Outcome(Status.FAILED, "verification_mismatch")
                try:
                    expected = rules_store.evaluate_text(
                        args.get("package_name"),
                        args.get("used_minutes_today"),
                        args.get("current_time") or "",
                        args.get("weekday") or "",
                    )
                except Exception:  # noqa: BLE001
                    return Outcome(Status.FAILED, "verification_mismatch")
                if outcome.payload != expected:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            checks["personal_rule_set_app_limit"] = check_rule_set
            checks["personal_rule_remove"] = check_rule_remove
            checks["personal_rule_list"] = check_rule_list
            checks["personal_rule_evaluate"] = check_rule_evaluate

        # Owner item #9: Local Hardware Bridge checkers. Evidence is
        # the bridge's own audit trail plus a fresh registry reload:
        # a command counts only when its postcondition row (device
        # state re-read, expected effect seen) carries this exact
        # payload's digest. An ack alone can never bless. Pair /
        # unpair / list re-derive from the reloaded persisted
        # registry. State/discover match their payload digest in the
        # audit trail. Without the bridge object no checker exists,
        # so the tools stay unverifiable (UNKNOWN) exactly as before.
        hardware_bridge_obj = None
        for _hw_name in (
            "hardware_device_command",
            "hardware_device_state",
            "hardware_device_discover",
            "hardware_device_pair",
            "hardware_device_unpair",
            "hardware_device_list",
        ):
            _hw_candidate = getattr(handlers.get(_hw_name), "__self__", None)
            if (
                _hw_candidate is not None
                and hasattr(_hw_candidate, "audit")
                and hasattr(_hw_candidate, "list_devices")
            ):
                hardware_bridge_obj = _hw_candidate
                break
        if hardware_bridge_obj is not None:
            def _hw_audit_rows():
                try:
                    return hardware_bridge_obj.audit()
                except Exception:  # noqa: BLE001
                    return None

            def _hw_digest(payload: Any) -> str:
                if not isinstance(payload, str):
                    return ""
                return hashlib.sha256(payload.encode("utf-8")).hexdigest()

            def _hw_clean_value(args: dict[str, Any]) -> Any:
                if args.get("command") == "volume_set":
                    raw = args.get("value")
                    if isinstance(raw, str) and raw.strip().isdigit():
                        return int(raw.strip())
                    return raw
                return None

            def check_hw_command(args: dict[str, Any], outcome: Outcome) -> Outcome:
                rows = _hw_audit_rows()
                if rows is None:
                    return Outcome(Status.UNKNOWN, "unverified_tool")
                device_key = args.get("device_key")
                command = args.get("command")
                value = _hw_clean_value(args)
                digest = _hw_digest(outcome.payload)
                if not digest:
                    return Outcome(Status.FAILED, "verification_mismatch")
                ack_ok = any(
                    r.get("action") == "command"
                    and r.get("ok") is True
                    and r.get("device_key") == device_key
                    and r.get("command") == command
                    and r.get("value") == value
                    for r in rows
                )
                if not ack_ok:
                    return Outcome(Status.FAILED, "verification_mismatch")
                verified = any(
                    r.get("action") == "postcondition"
                    and r.get("ok") is True
                    and r.get("device_key") == device_key
                    and r.get("command") == command
                    and r.get("value") == value
                    and r.get("payload_sha256") == digest
                    for r in rows
                )
                if not verified:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_hw_payload_digest(action: str, device_key: Any = None):
                def _check(args: dict[str, Any], outcome: Outcome) -> Outcome:
                    rows = _hw_audit_rows()
                    if rows is None:
                        return Outcome(Status.UNKNOWN, "unverified_tool")
                    digest = _hw_digest(outcome.payload)
                    if not digest:
                        return Outcome(Status.FAILED, "verification_mismatch")
                    key = device_key if device_key is not None else args.get("device_key")
                    matched = any(
                        r.get("action") == action
                        and r.get("ok") is True
                        and (key is None or r.get("device_key") == key)
                        and r.get("payload_sha256") == digest
                        for r in rows
                    )
                    if not matched:
                        return Outcome(Status.FAILED, "verification_mismatch")
                    return outcome

                return _check

            def _hw_reload() -> bool:
                try:
                    hardware_bridge_obj.reload_from_disk()
                    return True
                except Exception:  # noqa: BLE001
                    return False

            def check_hw_pair(args: dict[str, Any], outcome: Outcome) -> Outcome:
                if not _hw_reload():
                    return Outcome(Status.FAILED, "verification_mismatch")
                key = args.get("device_key")
                record = hardware_bridge_obj.get_device(key) if isinstance(key, str) else None
                if record is None or not record.get("enabled"):
                    return Outcome(Status.FAILED, "verification_mismatch")
                expected = "hardware device paired: %s (%s)" % (record["name"], record["device_key"])
                if outcome.payload != expected:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_hw_unpair(args: dict[str, Any], outcome: Outcome) -> Outcome:
                if not _hw_reload():
                    return Outcome(Status.FAILED, "verification_mismatch")
                key = args.get("device_key")
                if not isinstance(key, str) or outcome.payload != (
                    "hardware device unpaired: %s" % key.strip()
                ):
                    return Outcome(Status.FAILED, "verification_mismatch")
                if hardware_bridge_obj.get_device(key) is not None:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            def check_hw_list(args: dict[str, Any], outcome: Outcome) -> Outcome:
                if not _hw_reload():
                    return Outcome(Status.FAILED, "verification_mismatch")
                try:
                    expected = hardware_bridge_obj.list_text()
                except Exception:  # noqa: BLE001
                    return Outcome(Status.FAILED, "verification_mismatch")
                if outcome.payload != expected:
                    return Outcome(Status.FAILED, "verification_mismatch")
                return outcome

            checks["hardware_device_command"] = check_hw_command
            checks["hardware_device_state"] = check_hw_payload_digest("state")
            checks["hardware_device_discover"] = check_hw_payload_digest("discover")
            checks["hardware_device_pair"] = check_hw_pair
            checks["hardware_device_unpair"] = check_hw_unpair
            checks["hardware_device_list"] = check_hw_list
        return checks


# ---------------------------------------------------------------------------
# The shipped tool set. Deliberately tiny and side-effect-free except notes.
# ---------------------------------------------------------------------------


def _word_count(text: str) -> int:
    """Deprecated shim. The canonical implementation lives in ``tools.py``.

    M5.2: kept only so an out-of-tree caller does not break. New code should
    import ``jumi_runtime.tools.word_count``.
    """
    return word_count(text)


class _LegacyNoteStore:
    """Deprecated alias. ``tools.NoteStore`` is the one implementation."""

    def __new__(cls, *a, **k):  # pragma: no cover - compatibility only
        return NoteStore(*a, **k)


def _forbidden(text: str = "") -> str:
    """Deprecated shim. The canonical implementation lives in ``tools.py``."""
    return forbidden_action(text)


def build_typed_registry(
    notes: NoteStore | None = None,
    local_note_writer: LocalNoteWriter | None = None,
    browser_opener: Any = None,
    local_photo_reader: ConfinedPhotoReader | None = None,
    search_provider: Any = None,
    seo_auditor: Any = None,
    personal_rule_store: Any = None,
    hardware_bridge: Any = None,
) -> ToolRegistryImpl:
    store = notes or NoteStore()
    reg = ToolRegistryImpl()

    reg.add(
        TypedTool(
            spec=ToolSpec("word_count", False, "Count the number of words in a piece of text."),
            params=(Param("text", "string", "The text to count."),),
            handler=_word_count,
        )
    )
    reg.add(
        TypedTool(
            spec=ToolSpec(
                "send_note",
                True,
                "Send a short note to the user's notes list. Outward-facing; "
                "requires the user's confirmation.",
            ),
            params=(Param("text", "string", "The note body, max 500 chars."),),
            handler=store.send,
        )
    )
    if local_note_writer is not None:
        # Gated first file tool (18 Dec 2026): registered ONLY when the
        # host supplies a writer confined to its own notes directory.
        # Without a writer the shipped registry is unchanged and this
        # tool does not exist. Risky, so the permission gate demands
        # confirmation before any write.
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "local_file_note_write",
                    True,
                    "Write one small text note into the app's own notes "
                    "folder under a bare .txt filename. Requires the "
                    "user's confirmation.",
                ),
                params=(
                    Param("filename", "string", "Bare .txt filename only."),
                    Param("text", "string", "The note body, max 2000 chars."),
                ),
                handler=local_note_writer.write,
            )
        )
    if local_note_writer is not None:
        # Gated confined reads (Slice 105): same writer, same confined
        # folder. Read/list are routine policy reads, still through
        # the gateway + skill gates. Without a writer they do not exist.
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "local_file_note_read",
                    False,
                    "Read one small text note from the app's own notes "
                    "folder under a bare .txt filename.",
                ),
                params=(Param("filename", "string", "Bare .txt filename only."),),
                handler=local_note_writer.read,
            )
        )
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "local_file_note_list",
                    False,
                    "List the filenames in the app's own notes folder "
                    "(names only, never content).",
                ),
                params=(),
                handler=local_note_writer.list_notes,
            )
        )
    if local_note_writer is not None and hasattr(local_note_writer, "search_notes"):
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "local_file_note_search",
                    False,
                    "Search the app's own confined notes folder by content; "
                    "returns matching filenames only, never content.",
                ),
                params=(Param("query", "string", "Non-empty search text, max 200 chars."),),
                handler=local_note_writer.search_notes,
            )
        )
    if browser_opener is not None:
        # Gated link opener (Slice 105): registered only when the host
        # supplies an opener. Python validates the https URL first;
        # the host only opens validated links. Risky/external, so the
        # gate demands confirmation.
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "browser_open_url",
                    True,
                    "Open one validated public https link in the "
                    "device browser. Requires the user's confirmation.",
                ),
                params=(Param("url", "string", "One public https URL."),),
                handler=make_browser_open(browser_opener),
            )
        )
    if search_provider is not None and getattr(
        search_provider, "configured", True
    ):
        # Gated owner-configured web search (Slice 108): registered
        # ONLY when the host supplies a configured provider. An
        # unconfigured provider object (the bridge always holds one)
        # registers nothing, exactly like no provider at all. Without
        # one the tool does not exist and search-web stays honestly
        # unmapped - no provider, template or key is invented here.
        # Risky/external, so the gate demands confirmation.
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "browser_search_web",
                    True,
                    "Search the web with the owner-configured search "
                    "provider and return bounded result titles/links. "
                    "Requires the user's confirmation.",
                ),
                params=(Param("query", "string", "The search query, max 200 chars."),),
                handler=search_provider.search,
            )
        )
    if local_photo_reader is not None:
        # Gated confined photo metadata (Slice 106): registered ONLY
        # when the host supplies a reader confined to its own photos
        # folder. Metadata only (name/format/bytes/sha prefix) - never
        # image bytes, no MediaStore access, no library scan, no photo
        # permission. Routine policy reads, still through the gateway
        # + skill gates. Without a reader they do not exist.
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "local_photo_list",
                    False,
                    "List the image filenames in the app's own confined "
                    "photos folder (names only, never image bytes).",
                ),
                params=(),
                handler=local_photo_reader.list_photos,
            )
        )
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "local_photo_info",
                    False,
                    "Read metadata (format, size, sha256 prefix) for one "
                    "photo in the app's own confined photos folder. "
                    "Never returns image bytes.",
                ),
                params=(Param("filename", "string", "Bare image filename only."),),
                handler=local_photo_reader.photo_info,
            )
        )
    if local_photo_reader is not None and hasattr(local_photo_reader, "search_photos"):
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "local_photo_search",
                    False,
                    "Filter filenames in the app's own confined photos folder "
                    "by name substring and/or format; names only, never bytes.",
                ),
                params=(
                    Param("name_contains", "string", "Optional filename substring.", required=False),
                    Param("format", "string", "Optional sniffed format: jpeg, png, webp or gif.", required=False),
                ),
                handler=local_photo_reader.search_photos,
            )
        )
    if seo_auditor is not None:
        # Owner item #1: SEO/AEO/GEO audit. Registered only when the
        # host wires an auditor; without one the tool does not exist
        # and no fetch can happen. Risky/external: the gate demands
        # confirmation before the one validated https fetch.
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "seo_audit_url",
                    True,
                    "Audit one public https page for SEO, AEO and local/geo signals; returns a report and fix list. Ranking claims are never made. Requires the user's confirmation.",
                ),
                params=(
                    Param("url", "string", "One public https URL."),
                    Param("keywords", "string", "Optional comma-separated focus keywords.", required=False),
                ),
                handler=seo_auditor.audit_url,
            )
        )
    if personal_rule_store is not None:
        # Owner item #7: the user's own rules store. Registered only
        # when the host supplies the store (persisted under the
        # app-private root in the shipped bridge). Writes are risky
        # and confirm-gated; list/evaluate are own-store reads.
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "personal_rule_set_app_limit",
                    True,
                    "Set one per-app daily limit in the user's own Personal Algorithm rules. Requires the user's confirmation.",
                ),
                params=(
                    Param("package_name", "string", "Android package or known app name."),
                    Param("daily_limit_minutes", "integer", "Daily limit in minutes, 1-1440."),
                    Param("hard_block", "boolean", "Block (true) or only warn (false) at the limit.", required=False),
                ),
                handler=personal_rule_store.set_app_limit,
            )
        )
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "personal_rule_remove",
                    True,
                    "Remove one personal rule by id. Requires the user's confirmation.",
                ),
                params=(Param("rule_id", "string", "The rule id from personal_rule_list."),),
                handler=personal_rule_store.remove,
            )
        )
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "personal_rule_list",
                    False,
                    "List the user's own Personal Algorithm rules.",
                ),
                params=(),
                handler=personal_rule_store.list_text,
            )
        )
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "personal_rule_evaluate",
                    False,
                    "Evaluate the user's own rules for one app and minutes used today.",
                ),
                params=(
                    Param("package_name", "string", "Android package or known app name."),
                    Param("used_minutes_today", "integer", "Minutes used today."),
                    Param("current_time", "string", "Optional HH:MM for focus windows.", required=False),
                    Param("weekday", "string", "Optional weekday (Mon..Sun) for focus windows.", required=False),
                ),
                handler=personal_rule_store.evaluate_text,
            )
        )
    if hardware_bridge is not None:
        # Owner item #9: Local Hardware Bridge. Registered only when
        # the host supplies the bridge (persisted under the
        # app-private root in the shipped bridge). Discovery, state
        # and commands touch a paired LAN device externally and
        # pairing writes the registry - all confirmation-gated in
        # policy; list is a read of the owner's own registry. The
        # bridge itself refuses anything unpaired, revoked,
        # unconfigured or postcondition-unverified.
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "hardware_device_discover",
                    True,
                    "Discover smart devices on this Wi-Fi via SSDP. Never pairs anything. Requires the user's confirmation.",
                ),
                params=(
                    Param("timeout_seconds", "number", "Discovery wait in seconds, 1-10.", required=False),
                ),
                handler=hardware_bridge.discover_text,
            )
        )
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "hardware_device_pair",
                    True,
                    "Pair one discovered LAN device (or one owner-supplied LAN control URL) for control. Requires explicit user confirmation.",
                ),
                params=(
                    Param("device_key", "string", "Key from hardware_device_discover.", required=False),
                    Param("control_url", "string", "Or one http://private-LAN-IP control URL.", required=False),
                    Param("name", "string", "Optional display name.", required=False),
                    Param("user_confirmed", "boolean", "Must be true: the owner explicitly confirmed pairing."),
                ),
                handler=hardware_bridge.pair_text,
            )
        )
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "hardware_device_unpair",
                    True,
                    "Remove one paired hardware device. Requires the user's confirmation.",
                ),
                params=(
                    Param("device_key", "string", "The paired device key."),
                ),
                handler=hardware_bridge.unpair_text,
            )
        )
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "hardware_device_list",
                    False,
                    "List the user's paired hardware devices.",
                ),
                params=(),
                handler=hardware_bridge.list_text,
            )
        )
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "hardware_device_state",
                    True,
                    "Read state (power/volume/muted/playback) from one paired LAN device. Requires the user's confirmation.",
                ),
                params=(
                    Param("device_key", "string", "The paired device key."),
                ),
                handler=hardware_bridge.state_text,
            )
        )
        reg.add(
            TypedTool(
                spec=ToolSpec(
                    "hardware_device_command",
                    True,
                    "Send one allowlisted command (power_on, power_off, volume_up, volume_down, volume_set, mute_toggle, play, pause) to a paired LAN device; only reported done when the re-read state proves it. Requires the user's confirmation.",
                ),
                params=(
                    Param("device_key", "string", "The paired device key."),
                    Param("command", "string", "One allowlisted command."),
                    Param("value", "string", "Volume 0-100 for volume_set only.", required=False),
                ),
                handler=hardware_bridge.command_text,
            )
        )
    reg.add(
        TypedTool(
            spec=ToolSpec("forbidden_action", False, "An action the policy always refuses."),
            params=(Param("text", "string", "Ignored.", required=False),),
            handler=_forbidden,
        )
    )
    return reg


# ---------------------------------------------------------------------------
# Platform adapter: Windows companion / robotics
# ---------------------------------------------------------------------------


@dataclass
class PlatformToolAdapter:
    """Exposes a PlatformBridge capability as a normal risky tool.

    A robot arm or a Windows file action is exactly as gated as `send_note`:
    same allowlist, same approval ledger, same verifier. There is no
    privileged path for a non-Android platform.
    """

    bridge: Any
    capability: str
    description: str
    params: tuple[Param, ...] = field(default_factory=tuple)

    def to_tool(self) -> TypedTool:
        bridge = self.bridge
        capability = self.capability

        def handler(**kwargs: Any) -> Any:
            return bridge.invoke(capability, kwargs)

        return TypedTool(
            spec=ToolSpec(
                name=f"{bridge.name()}.{capability}",
                risky=True,
                description=self.description,
            ),
            params=self.params,
            handler=handler,
        )

    def tool_name(self) -> str:
        return f"{self.bridge.name()}.{self.capability}"

    def verifier_for(self) -> tuple[str, Any]:
        """Return (tool_name, checker) so the runtime can register it.

        The checker does NOT trust the payload it is asked to bless. It
        re-reads the bridge's own call log - state the bridge wrote when it
        actually performed the work - and requires a matching entry. A tool
        that claims success without the bridge having recorded the call is
        reported FAILED.
        """
        bridge = self.bridge
        capability = self.capability

        def check(args: dict[str, Any], outcome: Any) -> Any:
            from .security import Outcome, Status

            calls = getattr(bridge, "calls", None)
            if calls is None:
                # A bridge with no observable record cannot be verified.
                return Outcome(Status.UNKNOWN, "unverified_tool")
            matched = [c for c in calls if c[0] == capability and dict(c[1]) == dict(args)]
            if not matched:
                return Outcome(Status.FAILED, "verification_mismatch")
            return outcome

        return self.tool_name(), check
