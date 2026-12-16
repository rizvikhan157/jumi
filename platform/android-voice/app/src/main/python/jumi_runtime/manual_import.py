"""Slice 71: bounded manual Import memory.

User-chosen local file (``.txt``/``.md``/``.json``) or paste, parsed
entirely on-device with the standard library, previewed for
selection, and stored only after an explicit owner
``allow once`` into an existing isolated ``ScopedMemoryStore``
category (Personal / Project / Shared / Temporary).

Honest limits, by design:

* Manual only. No cloud login, no other-AI API, no account
  scraping, no auto/silent sync, no network on this path at all.
  The label is "Import memory" - never "Connect ChatGPT/Gemini".
* Native ChatGPT/Claude shapes: only the exported
  ``conversations.json`` shapes (extracted from the service ZIP
  first; the ZIP itself stays unsupported) with a live-branch
  pointer (``current_node`` / ``current_leaf_message_uuid``).
  Only the user/human messages on that live branch become
  items; assistant/system/tool/thinking/abandoned-branch text
  never does. Anything else stays refused whole - no guessed
  shapes. The field shapes follow what several public export
  parsers agree on; this implementation is original Jumi code
  and copies no upstream code.
* One RAM-only pending preview (like ``SecureInputBox``): preview
  stores nothing, deny/cancel/expire drops it, and it is never
  exported into any snapshot.
* Destination is explicit, never defaulted, and never Shared by
  default. Project/Shared keep their existing store rules plus a
  gateway ``check_memory`` write with ``confirmed=True`` when a
  gateway is installed - the same exact approval the store
  already demands for peer writes.
* Credential-looking items (private keys, password/token/API-key
  assignments, bearer tokens, known key prefixes, JWTs, SSN or
  16-digit card patterns) are flagged ineligible and masked in
  the preview; they can never be stored from an import. This
  slice does not claim broad secret detection beyond these
  tested patterns.
* Audit is metadata only: source type, counts, destination,
  outcome, time - never imported content or snippets.
* Dedup/delete reuse the store's existing ``forget`` only; no
  dedup mechanism is invented here.
"""
from __future__ import annotations

import json
import re
import secrets
import time
from typing import Any, Callable

try:
    from .memory import MAX_ENTRY_CHARS, ScopedMemoryStore
    from .security import redact  # noqa: F401  (parity with store)
except Exception:  # noqa: BLE001 - test loader fallback
    from memory import MAX_ENTRY_CHARS, ScopedMemoryStore  # type: ignore
    from security import redact  # type: ignore

MAX_INPUT_CHARS = 100000
MAX_ITEMS = 100
PREVIEW_TTL_SECONDS = 600
MASKED_ITEM = "[credential-like item not imported]"

_SUPPORTED_EXTENSIONS = {"txt", "md", "json"}
_UNSUPPORTED_EXTENSIONS = {
    "pdf", "png", "jpg", "jpeg", "gif", "webp", "bmp", "mp4", "mov",
    "mp3", "wav", "docx", "doc", "xlsx", "xls", "pptx", "zip", "bin",
    "csv", "exe", "apk",
}
_DESTINATIONS = {"personal", "project", "shared", "temporary"}
_ITEM_KEYS = ("text", "content", "message", "value")

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD_RE = re.compile(r"\b(?:\d[ -]?){15}\d\b")
_CREDENTIAL_RES = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----", re.I),
    re.compile(r"\b(?:password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]", re.I),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{8,}", re.I),
    re.compile(r"\b(?:sk-ant-|sk-proj-|sk-|ghp_|gho_|AKIA|AIza|xox[baprs]-)"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\."),
    re.compile(r"\b(?:ssn|itin|social security)\b", re.I),
)


def _credential_like(text: str) -> bool:
    if _SSN_RE.search(text):
        return True
    if any(p.search(text) for p in _CREDENTIAL_RES):
        return True
    digits = re.sub(r"\D", "", text)
    return bool(_CARD_RE.search(text)) and len(digits) >= 15 and len(digits) == 16


def _extension(filename: Any) -> str:
    name = str(filename or "")
    if "." not in name:
        return ""
    return name.rsplit(".", 1)[-1].strip().lower()


def _json_items(data: Any) -> list[str] | None:
    """Simple JSON shapes only; anything else is malformed here."""
    def one(value: Any) -> str | None:
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            for key in _ITEM_KEYS:
                item = value.get(key)
                if isinstance(item, str):
                    return item
        return None

    if isinstance(data, list):
        out: list[str] = []
        for value in data:
            item = one(value)
            if item is None:
                return None
            out.append(item)
        return out
    if isinstance(data, dict):
        for key in ("items", "memories", "messages"):
            if key in data:
                return _json_items(data[key])
        item = one(data)
        return [item] if item is not None else None
    return None


def _chatgpt_export_items(data: list) -> list[str] | None:
    """Live-branch user texts from a ChatGPT conversations.json.

    The mapping is a tree; ``current_node`` names the end of the
    branch the user saw last, so the items are the user messages
    on the parent chain from there. Abandoned edit/regenerate
    branches, assistant/system/tool messages and visually hidden
    messages never become items. A conversation without a valid
    live branch refuses the whole file (None).
    """
    items: list[str] = []
    for conv in data:
        mapping = conv.get("mapping")
        current = conv.get("current_node")
        if not isinstance(mapping, dict) or not mapping:
            return None
        if not isinstance(current, str) or current not in mapping:
            return None
        chain: list[Any] = []
        seen: set[str] = set()
        node_id: Any = current
        while isinstance(node_id, str) and node_id in mapping \
                and node_id not in seen:
            seen.add(node_id)
            node = mapping[node_id]
            if not isinstance(node, dict):
                return None
            chain.append(node)
            node_id = node.get("parent")
        chain.reverse()
        for node in chain:
            message = node.get("message")
            if not isinstance(message, dict):
                continue
            metadata = message.get("metadata")
            if isinstance(metadata, dict) and \
                    metadata.get("is_visually_hidden_from_conversation") is True:
                continue
            author = message.get("author")
            if not isinstance(author, dict) or author.get("role") != "user":
                continue
            content = message.get("content")
            if not isinstance(content, dict):
                continue
            if content.get("content_type", "text") not in (
                    "text", "multimodal_text", ""):
                continue
            parts = content.get("parts")
            if parts is None:
                continue
            if not isinstance(parts, list):
                return None
            texts = [p.strip() for p in parts
                     if isinstance(p, str) and p.strip()]
            if texts:
                items.append("\n\n".join(texts))
    return items


def _claude_export_items(data: list) -> list[str] | None:
    """Live-branch human texts from a Claude conversations.json.

    ``current_leaf_message_uuid`` names the shown branch end; the
    items are the human messages on its parent chain. Text comes
    from ``type == "text"`` content blocks when present, else the
    flattened ``text`` field. Thinking/tool blocks and assistant
    messages never become items. A malformed ``chat_messages``
    refuses the whole file (None).
    """
    items: list[str] = []
    for conv in data:
        messages = conv.get("chat_messages")
        if not isinstance(messages, list):
            return None
        if any(not isinstance(m, dict) for m in messages):
            return None
        branch: list[Any] = list(messages)
        leaf = conv.get("current_leaf_message_uuid")
        by_id = {m.get("uuid"): i for i, m in enumerate(messages)
                 if isinstance(m.get("uuid"), str)}
        if isinstance(leaf, str) and leaf in by_id:
            path: list[Any] = []
            seen: set[str] = set()
            at: Any = leaf
            while isinstance(at, str) and at in by_id and at not in seen:
                seen.add(at)
                message = messages[by_id[at]]
                path.append(message)
                at = message.get("parent_message_uuid")
            path.reverse()
            branch = path
        for message in branch:
            if message.get("sender") != "human":
                continue
            texts: list[str] = []
            content = message.get("content")
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and \
                            block.get("type") == "text":
                        t = block.get("text")
                        if isinstance(t, str) and t.strip():
                            texts.append(t.strip())
            if not texts:
                t = message.get("text")
                if isinstance(t, str) and t.strip():
                    texts.append(t.strip())
            if texts:
                items.append("\n\n".join(texts))
    return items


def _native_export_items(data: Any) -> tuple[str, list[str]] | None:
    """Recognized native export shapes only; None otherwise.

    A top-level list whose every entry is a ChatGPT conversation
    (``mapping``) or every entry a Claude conversation
    (``chat_messages``). Mixed or unknown shapes fall through to
    the simple shapes and then to refusal - never guessed.
    """
    if not isinstance(data, list) or not data:
        return None
    if not all(isinstance(c, dict) for c in data):
        return None
    if all("mapping" in c for c in data):
        items = _chatgpt_export_items(data)
        return ("chatgpt_json", items) if items is not None else None
    if all("chat_messages" in c for c in data):
        items = _claude_export_items(data)
        return ("claude_json", items) if items is not None else None
    return None


def parse_manual_import(
    source_type: Any, text: Any, filename: Any = ""
) -> tuple[bool, str, str, list[str]]:
    """Parse user input on-device. Returns (ok, reason, format, items).

    Stores nothing and touches no network. Supported: paste lines;
    ``.txt``/``.md`` lines (blank lines skipped); simple ``.json``
    shapes and the native ChatGPT/Claude ``conversations.json``
    live-branch shapes. Everything else is refused whole.
    """
    kind = str(source_type or "").strip().lower()
    if kind not in ("file", "paste"):
        return False, "bad_source_type", "", []
    if not isinstance(text, str) or not text.strip():
        return False, "empty_input", "", []
    if len(text) > MAX_INPUT_CHARS:
        return False, "input_too_large", "", []
    if kind == "file":
        ext = _extension(filename)
        if ext in _UNSUPPORTED_EXTENSIONS or ext not in _SUPPORTED_EXTENSIONS:
            return False, "unsupported_format", "", []
        fmt = ext
    else:
        fmt = "paste"
    if fmt == "json":
        try:
            data = json.loads(text)
        except Exception:  # noqa: BLE001
            return False, "malformed_json", fmt, []
        native = _native_export_items(data)
        if native is not None:
            fmt, items = native
        else:
            items = _json_items(data)
            if items is None:
                return False, "malformed_json", fmt, []
    else:
        items = [line.strip() for line in text.splitlines() if line.strip()]
    items = [item for item in items if item.strip()]
    if not items:
        return False, "empty_input", fmt, []
    if len(items) > MAX_ITEMS:
        return False, "too_many_items", fmt, []
    return True, "ok", fmt, items


def _valid_destination(
    destination: Any,
    project_id: Any,
    shared_with: Any,
    participants: Any,
    ttl_seconds: Any,
    owner: str,
) -> tuple[bool, str, dict[str, Any]]:
    dest = str(destination or "").strip().lower()
    if dest not in _DESTINATIONS:
        return False, "bad_destination", {}
    params: dict[str, Any] = {}
    if dest == "project":
        pid = str(project_id or "").strip()
        people = [str(p).strip() for p in (participants or []) if str(p).strip()]
        if not pid or owner not in people:
            return False, "bad_project_destination", {}
        params = {"project_id": pid, "participants": people}
    elif dest == "shared":
        people = [str(p).strip() for p in (shared_with or []) if str(p).strip()]
        people = [p for p in people if p != owner]
        if not people:
            return False, "bad_shared_destination", {}
        params = {"shared_with": people}
    elif dest == "temporary":
        try:
            ttl = int(ttl_seconds)
        except Exception:  # noqa: BLE001
            return False, "bad_temporary_destination", {}
        if ttl <= 0:
            return False, "bad_temporary_destination", {}
        params = {"ttl_seconds": ttl}
    return True, "ok", {"destination": dest, **params}


class ManualImportService:
    """One pending preview; stores only on explicit owner allow-once."""

    def __init__(
        self,
        store_getter: Callable[[], Any],
        gateway_getter: Callable[[], Any] | None = None,
        owner_getter: Callable[[], str] | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._store_getter = store_getter
        self._gateway_getter = gateway_getter or (lambda: None)
        self._owner_getter = owner_getter or (lambda: "local")
        self._clock = clock or time.time
        self._pending: dict[str, Any] | None = None
        self._audit: list[dict[str, Any]] = []

    # -- metadata-only audit -------------------------------------------------
    def _record(self, source_type: str, fmt: str, count: int,
                destination: str, outcome: str, reason: str) -> None:
        self._audit.append({
            "kind": "manual_import",
            "source_type": source_type,
            "format": fmt,
            "count": int(count),
            "destination": destination,
            "outcome": outcome,
            "reason": reason,
            "at": float(self._clock()),
        })
        if len(self._audit) > 1000:
            del self._audit[: len(self._audit) - 1000]

    def audit_events(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._audit]

    def _expire(self) -> None:
        if self._pending is not None and float(self._clock()) > float(
            self._pending["expires_at"]
        ):
            old = self._pending
            self._pending = None
            self._record(old["source_type"], old["format"],
                         len(old["items"]), "", "expired", "preview_expired")

    def reset(self) -> None:
        self._pending = None

    # -- preview --------------------------------------------------------------
    def preview(self, source_type: Any, text: Any, filename: Any = "") -> dict[str, Any]:
        kind = str(source_type or "").strip().lower()
        ok, reason, fmt, items = parse_manual_import(kind, text, filename)
        if not ok:
            self._record(kind or "unknown", fmt, 0, "", "refused", reason)
            return {"ok": False, "reason": reason, "preview_id": "",
                    "source_type": kind, "format": fmt, "count": 0,
                    "eligible_count": 0, "has_pending": False, "items_text": ""}
        rows = []
        for item in items:
            bad = _credential_like(item)
            rows.append({
                "text": MASKED_ITEM if bad else item,
                "eligible": not bad,
                "reason": "credential_like" if bad else "ok",
            })
        self._pending = {
            "preview_id": secrets.token_urlsafe(18),
            "source_type": kind,
            "format": fmt,
            "items": rows,
            "expires_at": float(self._clock()) + PREVIEW_TTL_SECONDS,
        }
        eligible = sum(1 for r in rows if r["eligible"])
        lines = [
            f"{i}. {r['text']}" + ("" if r["eligible"] else " (not imported)")
            for i, r in enumerate(rows, start=1)
        ]
        return {"ok": True, "reason": "preview_ready",
                "preview_id": self._pending["preview_id"],
                "source_type": kind, "format": fmt, "count": len(rows),
                "eligible_count": eligible, "has_pending": True,
                "items_text": "\n".join(lines)}

    def status_dict(self) -> dict[str, Any]:
        self._expire()
        pending = self._pending
        if pending is None:
            return {"has_pending": False, "preview_id": "", "source_type": "",
                    "format": "", "count": 0, "eligible_count": 0}
        return {"has_pending": True,
                "preview_id": pending["preview_id"],
                "source_type": pending["source_type"],
                "format": pending["format"],
                "count": len(pending["items"]),
                "eligible_count": sum(
                    1 for r in pending["items"] if r["eligible"])}

    def deny(self, preview_id: Any) -> tuple[bool, str, str]:
        self._expire()
        pending = self._pending
        if pending is None or str(preview_id or "") != pending["preview_id"]:
            return False, "no_pending_preview", ""
        self._pending = None
        self._record(pending["source_type"], pending["format"],
                     len(pending["items"]), "", "denied", "owner_denied")
        return True, "denied", pending["preview_id"]

    # -- store (only on explicit owner allow-once) ----------------------------
    def approve_once(
        self,
        preview_id: Any,
        destination: Any = "",
        selected_ids: Any = (),
        *,
        project_id: Any = "",
        shared_with: Any = (),
        participants: Any = (),
        ttl_seconds: Any = None,
        confirmed_by_owner: Any = False,
    ) -> dict[str, Any]:
        owner = str(self._owner_getter() or "local")
        store = self._store_getter()
        self._expire()
        pending = self._pending
        base = {"ok": False, "preview_id": str(preview_id or ""),
                "source_type": pending["source_type"] if pending else "",
                "format": pending["format"] if pending else "",
                "stored_count": 0, "destination": ""}
        if pending is None or str(preview_id or "") != pending["preview_id"]:
            return {**base, "reason": "no_pending_preview"}
        if confirmed_by_owner is not True:
            self._record(pending["source_type"], pending["format"], 0, "",
                         "refused", "owner_confirmation_required")
            return {**base, "reason": "owner_confirmation_required"}
        ok_dest, dest_reason, dest = _valid_destination(
            destination, project_id, shared_with, participants,
            ttl_seconds, owner)
        if not ok_dest:
            self._record(pending["source_type"], pending["format"], 0, "",
                         "refused", dest_reason)
            return {**base, "reason": dest_reason}
        dest_name = dest["destination"]
        try:
            ids = [int(v) for v in (selected_ids or [])]
        except Exception:  # noqa: BLE001
            ids = []
        if not ids or len(set(ids)) != len(ids):
            self._record(pending["source_type"], pending["format"], 0,
                         dest_name, "refused", "bad_selection")
            return {**base, "reason": "bad_selection", "destination": dest_name}
        rows = pending["items"]
        if any(i < 1 or i > len(rows) for i in ids):
            self._record(pending["source_type"], pending["format"], 0,
                         dest_name, "refused", "bad_selection")
            return {**base, "reason": "bad_selection", "destination": dest_name}
        chosen = [rows[i - 1] for i in ids]
        if any(not r["eligible"] for r in chosen):
            self._record(pending["source_type"], pending["format"], 0,
                         dest_name, "refused", "ineligible_item_selected")
            return {**base, "reason": "ineligible_item_selected",
                    "destination": dest_name}
        texts = [str(r["text"]).strip() for r in chosen]
        if any(not t or len(redact(t)) > MAX_ENTRY_CHARS for t in texts):
            self._record(pending["source_type"], pending["format"], 0,
                         dest_name, "refused", "item_too_long")
            return {**base, "reason": "item_too_long",
                    "destination": dest_name}
        if store is None:
            self._record(pending["source_type"], pending["format"], 0,
                         dest_name, "refused", "store_unavailable")
            return {**base, "reason": "store_unavailable",
                    "destination": dest_name}
        gateway = self._gateway_getter()
        if gateway is not None:
            try:
                decision = gateway.check_memory(
                    owner, dest_name, "write",
                    project_id=str(dest.get("project_id", "")),
                    confirmed=True, now=float(self._clock()),
                )
                allowed = bool(getattr(decision, "allowed", False))
            except Exception:  # noqa: BLE001
                allowed = False
            if not allowed:
                self._record(pending["source_type"], pending["format"], 0,
                             dest_name, "refused", "gateway_denied")
                return {**base, "reason": "gateway_denied",
                        "destination": dest_name}
        source = ("import:file" if pending["source_type"] == "file"
                  else "import:paste")
        created: list[int] = []
        for text in texts:
            kwargs: dict[str, Any] = {"source": source,
                                      "now": float(self._clock())}
            if dest_name == "project":
                kwargs["project_id"] = dest["project_id"]
                kwargs["participants"] = dest["participants"]
            elif dest_name == "shared":
                kwargs["shared_with"] = dest["shared_with"]
            elif dest_name == "temporary":
                kwargs["ttl_seconds"] = dest["ttl_seconds"]
            entry_id = store.remember(owner, text, dest_name, **kwargs)
            if not isinstance(entry_id, int) or entry_id < 0:
                for done_id in created:
                    try:
                        store.forget(owner, done_id, confirmed=True,
                                     _gateway_checked=True)
                    except Exception:  # noqa: BLE001
                        pass
                self._record(pending["source_type"], pending["format"], 0,
                             dest_name, "refused", "store_refused")
                return {**base, "reason": "store_refused",
                        "destination": dest_name}
            created.append(entry_id)
        self._pending = None
        self._record(pending["source_type"], pending["format"], len(created),
                     dest_name, "stored", "ok")
        return {"ok": True, "reason": "ok", "preview_id": base["preview_id"],
                "source_type": pending["source_type"],
                "format": pending["format"], "stored_count": len(created),
                "destination": dest_name, "has_pending": False}
