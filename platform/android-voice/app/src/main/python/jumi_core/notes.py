"""Local note tool with typed schemas and a fixed storage root.

The store uses a resolved root and, on platforms exposing O_NOFOLLOW and
O_DIRECTORY, opens notes relative to a pinned directory descriptor. On
platforms without those flags, it falls back to resolved-path checks; that
fallback cannot eliminate every parent-directory replacement race and is
reported as a platform limitation in the repository documentation.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

class NoteError(ValueError):
    """Base class for honest, user-visible note failures."""

class InvalidNoteInput(NoteError):
    pass

class UnauthorizedNotePath(NoteError):
    pass

class NoteNotFound(NoteError):
    pass

class DuplicateNote(NoteError):
    pass

class NoteCommitError(NoteError):
    """The final note was committed, but a post-commit step failed."""

    def __init__(self, message: str, *, committed: bool):
        super().__init__(message)
        self.committed = committed

@dataclass(frozen=True)
class CreateNoteInput:
    note_id: str
    title: str
    content: str

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "CreateNoteInput":
        if not isinstance(value, dict):
            raise InvalidNoteInput("create_note arguments must be an object")
        required = {"note_id", "title", "content"}
        if set(value) != required:
            raise InvalidNoteInput("create_note requires exactly note_id, title, and content")
        note_id, title, content = value["note_id"], value["title"], value["content"]
        if not all(isinstance(x, str) for x in (note_id, title, content)):
            raise InvalidNoteInput("note_id, title, and content must be strings")
        if not title.strip():
            raise InvalidNoteInput("title must not be empty")
        if len(title) > 200 or len(content) > 100_000:
            raise InvalidNoteInput("title or content exceeds the size limit")
        try:
            title.encode("utf-8", "strict")
            content.encode("utf-8", "strict")
        except UnicodeEncodeError as exc:
            raise InvalidNoteInput("title or content contains invalid Unicode") from exc
        return cls(note_id=note_id, title=title.strip(), content=content)

@dataclass(frozen=True)
class ReadNoteInput:
    note_id: str

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ReadNoteInput":
        if not isinstance(value, dict) or set(value) != {"note_id"} or not isinstance(value.get("note_id"), str):
            raise InvalidNoteInput("read_note requires exactly a string note_id")
        return cls(value["note_id"])

@dataclass(frozen=True)
class ListNotesInput:
    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ListNotesInput":
        if value not in ({}, None):
            raise InvalidNoteInput("list_notes accepts no arguments")
        return cls()

@dataclass(frozen=True)
class SearchNotesInput:
    query: str

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "SearchNotesInput":
        if not isinstance(value, dict) or set(value) != {"query"} or not isinstance(value.get("query"), str):
            raise InvalidNoteInput("search_notes requires exactly a string query")
        query = value["query"].strip()
        if not query:
            raise InvalidNoteInput("search query must not be empty")
        try:
            query.encode("utf-8", "strict")
        except UnicodeEncodeError as exc:
            raise InvalidNoteInput("search query contains invalid Unicode") from exc
        if len(query) > NoteStore.MAX_SEARCH_QUERY_LENGTH:
            raise InvalidNoteInput(f"search query exceeds {NoteStore.MAX_SEARCH_QUERY_LENGTH} characters")
        return cls(query)

@dataclass(frozen=True)
class Note:
    note_id: str
    title: str
    content: str
    created_at: str
    updated_at: str

@dataclass(frozen=True)
class NoteList:
    notes: tuple[Note, ...]

    def as_dict(self) -> dict[str, Any]:
        return {"notes": [asdict(note) for note in self.notes], "count": len(self.notes)}

class NoteStore:
    """JSON-file note store confined to one resolved directory."""
    NOTE_ID = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
    MAX_NOTE_COUNT = 1000
    # Matches the canonical M0 plan schema's 500-character note_search bound.
    MAX_SEARCH_QUERY_LENGTH = 500
    MAX_NOTE_FILE_BYTES = 200_000
    _REQUIRED_FIELDS = {"note_id", "title", "content", "created_at", "updated_at"}

    def __init__(self, notes_dir: str | Path):
        self.root = Path(notes_dir).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name == "posix":
            # The directory contains private note filenames and is not a
            # shared export surface. Tighten an existing directory as well.
            os.chmod(self.root, 0o700)
        self._root_fd: int | None = None
        self._nofollow_supported = hasattr(os, "O_NOFOLLOW")
        directory_flag = getattr(os, "O_DIRECTORY", 0)
        if directory_flag:
            try:
                self._root_fd = os.open(self.root, os.O_RDONLY | directory_flag)
            except OSError:
                self._root_fd = None
        self._dirfd_write_supported = (
            self._root_fd is not None
            and os.open in getattr(os, "supports_dir_fd", set())
            and os.link in getattr(os, "supports_dir_fd", set())
            and os.unlink in getattr(os, "supports_dir_fd", set())
        )

    def close(self) -> None:
        """Release the pinned notes-directory descriptor, if one is open."""
        fd, self._root_fd = self._root_fd, None
        self._dirfd_write_supported = False
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass

    def __enter__(self) -> "NoteStore":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    def _validate_note_id(self, note_id: str) -> None:
        if not isinstance(note_id, str) or not self.NOTE_ID.fullmatch(note_id):
            raise UnauthorizedNotePath("note_id must be a simple identifier; path separators and traversal are not allowed")
        if note_id in {".", ".."} or "/" in note_id or "\\" in note_id:
            raise UnauthorizedNotePath("path traversal or separators are not allowed")

    def _path_for(self, note_id: str) -> Path:
        self._validate_note_id(note_id)
        candidate = self.root / f"{note_id}.json"
        resolved = candidate.resolve(strict=False)
        try:
            resolved.relative_to(self.root)
        except ValueError as exc:
            raise UnauthorizedNotePath("resolved note path escapes the designated notes directory") from exc
        if resolved.parent != self.root or candidate.is_symlink():
            raise UnauthorizedNotePath("note path must be a direct non-symlink child of the notes directory")
        return candidate

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def _open_note_text(self, path: Path):
        """Open one note without following a swapped final symlink where supported."""
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        if self._root_fd is not None and path.parent == self.root:
            fd = os.open(path.name, flags, dir_fd=self._root_fd)
        else:
            # Fallback remains confined by the resolved-path check, but lacks
            # the same race resistance on platforms without O_NOFOLLOW/dir_fd.
            fd = os.open(path, flags)
        return os.fdopen(fd, "r", encoding="utf-8")

    def _decode(self, path: Path) -> Note:
        try:
            if path.parent != self.root or path.suffix != ".json":
                raise NoteError("note path is outside the designated schema")
            expected_id = path.stem
            self._validate_note_id(expected_id)
            with self._open_note_text(path) as handle:
                file_size = os.fstat(handle.fileno()).st_size
                if file_size > self.MAX_NOTE_FILE_BYTES:
                    raise NoteError(f"note file exceeds the {self.MAX_NOTE_FILE_BYTES}-byte limit")
                bounded_text = handle.read(self.MAX_NOTE_FILE_BYTES + 1)
                if len(bounded_text.encode("utf-8")) > self.MAX_NOTE_FILE_BYTES:
                    raise NoteError(f"note file exceeds the {self.MAX_NOTE_FILE_BYTES}-byte limit")
                raw = json.loads(bounded_text)
            if not isinstance(raw, dict) or set(raw) != self._REQUIRED_FIELDS:
                raise NoteError("note JSON has an invalid field set")
            if not all(isinstance(raw[field], str) for field in self._REQUIRED_FIELDS):
                raise NoteError("note JSON fields must all be strings")
            try:
                for field in self._REQUIRED_FIELDS:
                    raw[field].encode("utf-8", "strict")
            except UnicodeEncodeError as exc:
                raise NoteError("note JSON contains invalid Unicode") from exc
            self._validate_note_id(raw["note_id"])
            if raw["note_id"] != expected_id:
                raise NoteError("stored note_id does not match its filename")
            if not raw["title"].strip():
                raise NoteError("stored note title must not be empty")
            if len(raw["title"]) > 200 or len(raw["content"]) > 100_000:
                raise NoteError("stored note exceeds the schema size limit")
            if not raw["created_at"] or not raw["updated_at"]:
                raise NoteError("stored note timestamps must not be empty")
            return Note(**raw)
        except NoteError as exc:
            raise NoteError(f"note file schema invalid: {path.name}: {exc}") from exc
        except (OSError, UnicodeError, json.JSONDecodeError, TypeError, KeyError) as exc:
            raise NoteError(f"note file is unreadable or malformed: {path.name}") from exc

    def _sync_directory(self, path: Path) -> None:
        """Best-effort directory durability using the pinned root where possible."""
        try:
            fd = os.dup(self._root_fd) if self._root_fd is not None and path == self.root else os.open(path, os.O_RDONLY)
        except OSError:
            return
        try:
            try:
                os.fsync(fd)
            except OSError:
                pass
        finally:
            os.close(fd)

    def _note_paths(self) -> list[Path]:
        paths = sorted((path for path in self.root.glob("*.json") if not path.is_symlink()), key=lambda path: path.name)
        if len(paths) > self.MAX_NOTE_COUNT:
            raise NoteError(f"note count exceeds the limit of {self.MAX_NOTE_COUNT}")
        return paths

    def _cleanup_temp(self, path: Path | None) -> str | None:
        if path is None:
            return None
        try:
            if self._dirfd_write_supported and path.parent == self.root:
                os.unlink(path.name, dir_fd=self._root_fd)
            else:
                path.unlink()
            return None
        except FileNotFoundError:
            return None
        except OSError as exc:
            return f"temporary-file cleanup failed: {exc.strerror or str(exc)}"

    def create(self, request: CreateNoteInput) -> Note:
        if not isinstance(request, CreateNoteInput):
            raise InvalidNoteInput("create requires a validated CreateNoteInput")
        request = CreateNoteInput.from_dict(asdict(request))
        path = self._path_for(request.note_id)
        if path.exists():
            raise DuplicateNote(f"note already exists: {request.note_id}")
        if len(self._note_paths()) >= self.MAX_NOTE_COUNT:
            raise NoteError(f"note count limit of {self.MAX_NOTE_COUNT} reached")
        now = self._now()
        note = Note(request.note_id, request.title, request.content, now, now)
        try:
            payload = (json.dumps(asdict(note), ensure_ascii=False, indent=2) + "\n").encode("utf-8", "strict")
        except UnicodeEncodeError as exc:
            raise InvalidNoteInput("note contains invalid Unicode") from exc
        if len(payload) > self.MAX_NOTE_FILE_BYTES:
            raise InvalidNoteInput(f"serialized note exceeds the {self.MAX_NOTE_FILE_BYTES}-byte storage limit")
        temp_path: Path | None = None
        committed = False
        try:
            if self._dirfd_write_supported:
                fd = None
                for _attempt in range(5):
                    temp_name = f".{request.note_id}.{uuid.uuid4().hex}.tmp"
                    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
                    try:
                        fd = os.open(temp_name, flags, 0o600, dir_fd=self._root_fd)
                        break
                    except FileExistsError:
                        continue
                if fd is None:
                    raise NoteError("could not allocate a unique temporary note file")
                temp_path = self.root / temp_name
            else:
                fd, raw_temp_path = tempfile.mkstemp(prefix=f".{request.note_id}.", suffix=".tmp", dir=self.root)
                temp_path = Path(raw_temp_path)

            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                if self._dirfd_write_supported:
                    os.link(temp_path.name, path.name, src_dir_fd=self._root_fd,
                            dst_dir_fd=self._root_fd, follow_symlinks=False)
                else:
                    os.link(temp_path, path, follow_symlinks=False)
                committed = True
            except FileExistsError as exc:
                cleanup_error = self._cleanup_temp(temp_path)
                temp_path = None
                if cleanup_error:
                    raise NoteError(f"note already exists: {request.note_id}; {cleanup_error}") from exc
                raise DuplicateNote(f"note already exists: {request.note_id}") from exc
            cleanup_error = self._cleanup_temp(temp_path)
            if cleanup_error:
                raise NoteCommitError(
                    f"note committed but {cleanup_error}", committed=True
                )
            temp_path = None
            self._sync_directory(self.root)
        except (DuplicateNote, NoteCommitError):
            raise
        except OSError as exc:
            cleanup_error = self._cleanup_temp(temp_path)
            temp_path = None
            if committed:
                detail = cleanup_error or "post-commit operation failed"
                raise NoteCommitError(f"note committed but {detail}", committed=True) from exc
            detail = f"; {cleanup_error}" if cleanup_error else ""
            raise NoteError(f"note could not be created atomically: {exc.strerror or str(exc)}{detail}") from exc
        try:
            return self.read(ReadNoteInput(request.note_id))
        except NoteError as exc:
            # The namespace commit already happened. A read-back failure must
            # not hide the fact that the note may be present on disk.
            raise NoteCommitError("note committed but read-after-write verification failed", committed=True) from exc

    def read(self, request: ReadNoteInput) -> Note:
        path = self._path_for(request.note_id)
        if not path.is_file():
            raise NoteNotFound(f"note not found: {request.note_id}")
        return self._decode(path)

    def list(self, request: ListNotesInput) -> NoteList:
        notes = [self._decode(path) for path in self._note_paths()]
        return NoteList(tuple(notes))

    def search(self, request: SearchNotesInput) -> NoteList:
        needle = request.query.casefold()
        matches = [note for note in self.list(ListNotesInput()).notes
                   if needle in note.title.casefold() or needle in note.content.casefold()]
        return NoteList(tuple(matches))

    def as_dict(self, value: Note | NoteList) -> dict[str, Any]:
        if isinstance(value, Note):
            return asdict(value)
        return value.as_dict()
