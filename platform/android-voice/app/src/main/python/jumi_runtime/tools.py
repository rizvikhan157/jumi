"""Allowlisted tools for the Jumi S2 runtime.

Every tool is deliberately narrow. No shell, no filesystem, no network.
`word_count` is safe. `send_note` is risky (simulated side effect) and requires
a human approval. `forbidden_action` always refuses, proving REFUSED survives.

These are the SAME tool semantics the S1 proof exercised, restated without any
dependency on smolagents so the gate can be tested in isolation.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Callable

from .security import PermissionDenied, ToolSpec


def word_count(text: str) -> int:
    """SAFE. Counts whitespace-separated words. Unicode-aware (Bangla + Latin)."""
    if not isinstance(text, str):
        raise PermissionDenied("text must be a string")
    return len([w for w in re.split(r"\s+", text.strip()) if w])


class NoteStore:
    """RISKY. Simulated outward-facing side effect, held in memory only.

    Never touches disk. Cleared with the session (no persistence, by founder
    decision). Exists so an approval-gated tool can be exercised end to end.
    """

    def __init__(self) -> None:
        self._sent: list[str] = []

    def send(self, text: str) -> str:
        if not isinstance(text, str) or not text.strip():
            raise PermissionDenied("note body must be non-empty")
        if len(text) > 500:
            raise PermissionDenied("note body exceeds 500 characters")
        self._sent.append(text)
        return f"stored note ({len(text)} chars)"

    def all(self) -> list[str]:
        return list(self._sent)


#: A local note filename is a bare ``.txt`` name only: no directories,
#: no traversal, no absolute paths, no backslashes, no NUL, no leading
#: dot. The writer below enforces this before any disk touch.
_LOCAL_NOTE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.txt$")
_LOCAL_NOTE_MAX_NAME = 64
_LOCAL_NOTE_MAX_TEXT = 2000


class LocalNoteWriter:
    """RISKY. Writes one small text note into a host-supplied notes dir.

    Original Jumi code (built 18 Dec 2026 after reading the first-tool
    proposal): the host alone chooses the directory (the app-private
    ``jumi-notes`` folder on device); a tool call may only pick a bare
    ``.txt`` filename and up to 2000 characters of text. Nothing is
    overwritten, symlinks are refused, and every write is verified by
    re-reading the file and comparing size and SHA-256 before success
    is reported. The audit trail keeps metadata only (filename, byte
    count, SHA-256 prefix) - never note content. The returned string
    likewise never contains the note text. Registration is the
    caller's choice: a registry built without a writer has no such
    tool at all.
    """

    def __init__(self, root: Any) -> None:
        text = str(root) if root is not None else ""
        if not text or "\x00" in text:
            raise PermissionDenied("local notes directory is required")
        self._root = Path(text)
        self._audit: list[dict[str, Any]] = []

    @property
    def root(self) -> Path:
        return self._root

    def audit(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._audit]

    def write(self, filename: str, text: str) -> str:
        if not isinstance(filename, str) or not isinstance(text, str):
            raise PermissionDenied("filename and text must be strings")
        if (
            not filename
            or len(filename) > _LOCAL_NOTE_MAX_NAME
            or "/" in filename
            or "\\" in filename
            or "\x00" in filename
            or ".." in filename
            or not _LOCAL_NOTE_NAME_RE.match(filename)
        ):
            raise PermissionDenied("note filename must be a bare .txt name")
        if not text.strip():
            raise PermissionDenied("note text must be non-empty")
        if "\x00" in text or len(text) > _LOCAL_NOTE_MAX_TEXT:
            raise PermissionDenied("note text exceeds the local-note limit")
        root = self._root.resolve()
        target = root / filename
        if target.is_symlink() or target.exists():
            raise PermissionDenied("local note already exists")
        root.mkdir(parents=True, exist_ok=True)
        root = self._root.resolve()
        target = root / filename
        if target.is_symlink() or target.exists():
            raise PermissionDenied("local note already exists")
        if target.parent != root:
            raise PermissionDenied("note must stay inside the notes directory")
        data = text.encode("utf-8")
        digest = hashlib.sha256(data).hexdigest()
        try:
            with open(target, "xb") as fh:
                fh.write(data)
        except FileExistsError:
            raise PermissionDenied("local note already exists") from None
        try:
            back = target.read_bytes()
        except OSError:
            back = b""
        if len(back) != len(data) or hashlib.sha256(back).hexdigest() != digest:
            try:
                target.unlink()
            except OSError:
                pass
            raise PermissionDenied("local note verification failed")
        self._audit.append(
            {"filename": filename, "bytes": len(data), "sha256": digest[:12]}
        )
        return f"stored local note ({len(data)} bytes)"


def forbidden_action(text: str = "") -> str:
    """Always refuses. Proves a policy denial is never reported as success."""
    raise PermissionDenied("action is permanently disabled by policy")


def build_registry(
    notes: NoteStore | None = None,
    local_note_writer: LocalNoteWriter | None = None,
) -> tuple[list[ToolSpec], dict[str, Callable[..., Any]]]:
    """Return (specs, handlers) wired consistently.

    M5.2: this is now a thin view over the ONE typed registry, so the two
    runtime paths cannot drift into registering different tools. The tuple
    shape is kept because ``AgentRuntime`` and its tests consume it.
    """
    from .tool_registry import build_typed_registry

    reg = build_typed_registry(notes, local_note_writer=local_note_writer)
    return reg.specs(), reg.handlers()


def describe_tools(specs: list[ToolSpec]) -> list[dict[str, Any]]:
    """Serialisable tool descriptions for the model prompt / Kotlin side."""
    return [
        {"name": s.name, "risky": s.risky, "description": s.description} for s in specs
    ]


#: Declared parameters for the S2 tool set. This is the untyped registry's
#: equivalent of ``ToolRegistryImpl.validate_args``: the same shape contract,
#: expressed for the tools that live here. Kept beside the registry so the two
#: cannot drift without a test noticing.
_DECLARED_PARAMS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    # name -> (all declared, required)
    "word_count": (frozenset({"text"}), frozenset({"text"})),
    "send_note": (frozenset({"text"}), frozenset({"text"})),
    "forbidden_action": (frozenset({"text"}), frozenset()),
    "local_file_note_write": (
        frozenset({"filename", "text"}),
        frozenset({"filename", "text"}),
    ),
}


def validate_tool_args(tool: str, args: Any) -> str | None:
    """Return an error string, or None when the args are acceptable.

    Mirrors ``ToolRegistryImpl.validate_args`` so both runtime paths reject the
    same malformed calls with the same vocabulary. An unknown tool is reported
    as ``tool_not_allowlisted``; a bad shape as ``unexpected_args`` /
    ``missing_args`` / ``args_not_a_dict``.
    """
    declared = _DECLARED_PARAMS.get(tool)
    if declared is None:
        return "tool_not_allowlisted"
    if not isinstance(args, dict):
        return "args_not_a_dict"
    allowed, required = declared
    extra = set(args) - allowed
    if extra:
        return f"unexpected_args:{sorted(extra)}"
    missing = required - set(args)
    if missing:
        return f"missing_args:{sorted(missing)}"
    return None
