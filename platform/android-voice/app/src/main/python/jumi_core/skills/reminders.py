"""Reminder skill: local, non-scheduling reminder records.

A reminder is a persisted local record. It is explicitly NOT an OS
notification: nothing here schedules, wakes, or alerts. The stored record
carries ``notification_status: "not_scheduled"`` so no caller can mistake a
saved reminder for a delivered alert.
"""
from __future__ import annotations

import errno
import json
import os
import re
import stat
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

REMINDER_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
_RFC3339 = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")
_LOCK_NAME = ".jumi-reminders.lock"


class ReminderError(Exception):
    """Base class for reminder storage failures."""


class InvalidReminderInput(ReminderError):
    """The caller supplied a reminder that does not match the schema."""


class ReminderConflict(ReminderError):
    """A different reminder already occupies the requested identifier."""


class ReminderNotFound(ReminderError):
    """No reminder exists for the requested identifier."""


class ReminderCommitError(ReminderError):
    """A commit failed; ``committed`` states whether the record is on disk."""

    def __init__(self, message: str, *, committed: bool):
        super().__init__(message)
        self.committed = committed


@dataclass(frozen=True)
class ReminderCreateInput:
    reminder_id: str
    title: str
    due_at: str
    note: str = ""

    @classmethod
    def from_dict(cls, value: Any) -> "ReminderCreateInput":
        if type(value) is not dict:
            raise InvalidReminderInput("reminder arguments must be a plain object")
        allowed = {"reminder_id", "title", "due_at", "note"}
        if set(value) - allowed:
            raise InvalidReminderInput("reminder arguments contain unknown fields")
        reminder_id = value.get("reminder_id")
        title = value.get("title")
        due_at = value.get("due_at")
        note = value.get("note", "")
        if type(reminder_id) is not str or not REMINDER_ID.fullmatch(reminder_id):
            raise InvalidReminderInput("reminder_id must match ^[A-Za-z0-9_-]{1,80}$")
        if type(title) is not str or not title.strip() or len(title) > 200:
            raise InvalidReminderInput("title must contain 1 to 200 characters")
        if type(due_at) is not str or not _RFC3339.fullmatch(due_at):
            raise InvalidReminderInput("due_at must be an RFC3339 date-time with a timezone")
        try:
            parsed = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise InvalidReminderInput("due_at must be a valid calendar date-time") from exc
        if parsed.tzinfo is None:
            raise InvalidReminderInput("due_at must include a timezone offset")
        if type(note) is not str or len(note) > 1000:
            raise InvalidReminderInput("note must be a string of at most 1000 characters")
        for field, text in (("title", title), ("note", note)):
            try:
                text.encode("utf-8")
            except UnicodeEncodeError as exc:
                raise InvalidReminderInput(f"{field} contains invalid Unicode") from exc
        return cls(reminder_id, title.strip(), due_at, note)


class ReminderStore:
    """Atomic, symlink-safe, process-safe local reminder storage."""

    MAX_REMINDERS = 500
    MAX_RECORD_BYTES = 8_192

    def __init__(self, root: str | os.PathLike[str]):
        self.root = Path(root)
        self._pid = os.getpid()
        self._lock_fd: int | None = None
        self._root_fd: int | None = None
        self._dirfd_write_supported = bool(
            {os.link, os.unlink, os.rename} <= set(os.supports_dir_fd)
        )
        self._prepare_root()

    # -- root handling -----------------------------------------------------

    def _prepare_root(self) -> None:
        if self.root.is_symlink():
            raise ReminderError("reminder root must not be a symlink")
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.root.is_symlink():
            raise ReminderError("reminder root must not be a symlink")
        try:
            os.chmod(self.root, 0o700)
        except OSError:
            pass
        if os.name == "posix":
            flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
            self._root_fd = os.open(self.root, flags)
        self._acquire_lock()
        self._recover_orphaned_temp_links()

    def _acquire_lock(self) -> None:
        lock_path = self.root / _LOCK_NAME
        if lock_path.is_symlink():
            raise ReminderError("reminder lock file must not be a symlink")
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        self._lock_fd = os.open(lock_path, flags, 0o600)
        if os.name == "posix":
            import fcntl
            fcntl.flock(self._lock_fd, fcntl.LOCK_EX)

    def _recover_orphaned_temp_links(self) -> None:
        """Remove temp links left by a commit interrupted between link and unlink.

        A crash after ``os.link`` but before the temp unlink leaves the final
        record with a link count of 2 and a ``.*.tmp`` sibling. The final record
        is already durable, so the orphan is safe to remove.
        """
        for orphan in self.root.glob(".*.tmp"):
            try:
                if orphan.is_symlink():
                    continue
                if orphan.stat().st_nlink >= 2:
                    orphan.unlink()
            except OSError:
                continue

    # -- lifecycle ---------------------------------------------------------

    def _check_pid(self) -> None:
        if os.getpid() != self._pid:
            raise ReminderError("reminder store was inherited across a fork; reopen it in the child process")

    def close(self) -> None:
        if self._lock_fd is not None:
            try:
                if os.name == "posix":
                    import fcntl
                    fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
            except OSError:
                pass
            try:
                os.close(self._lock_fd)
            except OSError:
                pass
            self._lock_fd = None
        if self._root_fd is not None:
            try:
                os.close(self._root_fd)
            except OSError:
                pass
            self._root_fd = None

    def _require_open(self) -> None:
        self._check_pid()
        if self._lock_fd is None:
            raise ReminderError("reminder store is closed")

    # -- storage -----------------------------------------------------------

    def _path(self, reminder_id: str) -> Path:
        if not REMINDER_ID.fullmatch(reminder_id):
            raise InvalidReminderInput("reminder_id must match ^[A-Za-z0-9_-]{1,80}$")
        return self.root / f"{reminder_id}.json"

    def _count(self) -> int:
        return sum(1 for _ in self.root.glob("*.json"))

    def _read_bytes(self, reminder_id: str) -> bytes:
        name = f"{reminder_id}.json"
        if self._root_fd is not None:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            try:
                fd = os.open(name, flags, dir_fd=self._root_fd)
            except FileNotFoundError as exc:
                raise ReminderNotFound(f"reminder {reminder_id} was not found") from exc
            except OSError as exc:
                if exc.errno in (errno.ELOOP, errno.EMLINK):
                    raise ReminderError("reminder record must not be a symlink") from exc
                raise
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode):
                    raise ReminderError("reminder record must be a regular file")
                if info.st_size > self.MAX_RECORD_BYTES:
                    raise ReminderError("reminder record exceeds the storage limit")
                with os.fdopen(fd, "rb") as handle:
                    return handle.read(self.MAX_RECORD_BYTES + 1)
            except Exception:
                try:
                    os.close(fd)
                except OSError:
                    pass
                raise
        path = self._path(reminder_id)
        if path.is_symlink():
            raise ReminderError("reminder record must not be a symlink")
        if not path.exists():
            raise ReminderNotFound(f"reminder {reminder_id} was not found")
        if not stat.S_ISREG(path.stat().st_mode):
            raise ReminderError("reminder record must be a regular file")
        if path.stat().st_size > self.MAX_RECORD_BYTES:
            raise ReminderError("reminder record exceeds the storage limit")
        return path.read_bytes()

    def read(self, reminder_id: str) -> dict[str, Any]:
        self._require_open()
        raw = self._read_bytes(reminder_id)
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ReminderError("reminder record is malformed") from exc
        if type(value) is not dict:
            raise ReminderError("reminder record is malformed")
        return value

    def _serialize(self, value: dict[str, Any]) -> bytes:
        try:
            raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        except (TypeError, ValueError, UnicodeEncodeError) as exc:
            raise InvalidReminderInput("reminder record contains invalid Unicode") from exc
        if len(raw) > self.MAX_RECORD_BYTES:
            raise InvalidReminderInput("reminder record exceeds the storage limit")
        return raw

    def create(self, value: Any) -> dict[str, Any]:
        self._require_open()
        request = ReminderCreateInput.from_dict(value)
        existing: dict[str, Any] | None = None
        try:
            existing = self.read(request.reminder_id)
        except ReminderNotFound:
            existing = None
        if existing is not None:
            if (existing.get("title") == request.title
                    and existing.get("due_at") == request.due_at
                    and existing.get("note", "") == request.note):
                replay = dict(existing)
                replay["idempotent_replay"] = True
                return replay
            raise ReminderConflict(
                f"reminder {request.reminder_id} already exists with different content"
            )
        if self._count() >= self.MAX_REMINDERS:
            raise ReminderError("reminder count limit reached")
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        record = {
            "reminder_id": request.reminder_id,
            "title": request.title,
            "due_at": request.due_at,
            "note": request.note,
            "created_at": now,
            "updated_at": now,
            "notification_status": "not_scheduled",
        }
        payload = self._serialize(record)
        self._commit(request.reminder_id, payload)
        return record

    def _commit(self, reminder_id: str, payload: bytes) -> None:
        name = f"{reminder_id}.json"
        temp_name = f".{reminder_id}.{os.getpid()}.tmp"
        committed = False
        try:
            if self._root_fd is not None and self._dirfd_write_supported:
                fd = os.open(temp_name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=self._root_fd)
                try:
                    os.write(fd, payload)
                    os.fsync(fd)
                finally:
                    os.close(fd)
                os.link(temp_name, name, src_dir_fd=self._root_fd, dst_dir_fd=self._root_fd)
                committed = True
                os.unlink(temp_name, dir_fd=self._root_fd)
                os.fsync(self._root_fd)
            else:
                temp_path = self.root / temp_name
                fd = os.open(temp_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                try:
                    os.write(fd, payload)
                    os.fsync(fd)
                finally:
                    os.close(fd)
                os.link(temp_path, self.root / name)
                committed = True
                os.unlink(temp_path)
                directory_fd = os.open(self.root, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
        except OSError as exc:
            if committed:
                raise ReminderCommitError(
                    f"reminder was committed but not fully durable: {type(exc).__name__}",
                    committed=True,
                ) from exc
            raise ReminderCommitError(
                f"reminder could not be committed atomically: {type(exc).__name__}",
                committed=False,
            ) from exc


__all__ = [
    "InvalidReminderInput",
    "ReminderCommitError",
    "ReminderConflict",
    "ReminderCreateInput",
    "ReminderError",
    "ReminderNotFound",
    "ReminderStore",
]
