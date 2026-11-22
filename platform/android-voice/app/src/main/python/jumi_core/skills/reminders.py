"""Atomic local reminder-record storage; no notification or background service."""
from __future__ import annotations

import json
import os
import re
import stat
import tempfile
import uuid
import threading
from contextlib import contextmanager
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

try:  # POSIX advisory lock; the thread lock remains available everywhere.
    import fcntl
except ImportError:  # pragma: no cover - exercised on non-POSIX platforms
    fcntl = None  # type: ignore[assignment]


class ReminderError(ValueError):
    pass


class InvalidReminderInput(ReminderError):
    pass


class ReminderNotFound(ReminderError):
    pass


class ReminderConflict(ReminderError):
    pass


class ReminderCommitError(ReminderError):
    def __init__(self, message: str, *, committed: bool):
        super().__init__(message)
        self.committed = committed


@dataclass(frozen=True, slots=True)
class ReminderCreateInput:
    reminder_id: str
    title: str
    due_at: str
    note: str = ""

    @classmethod
    def from_dict(cls, value: Any) -> "ReminderCreateInput":
        if type(value) is not dict or set(value) not in (
            {"reminder_id", "title", "due_at"},
            {"reminder_id", "title", "due_at", "note"},
        ):
            raise InvalidReminderInput("reminder_create requires reminder_id, title, due_at, and optional note")
        reminder_id, title, due_at = value.get("reminder_id"), value.get("title"), value.get("due_at")
        note = value.get("note", "")
        if type(reminder_id) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", reminder_id):
            raise InvalidReminderInput("reminder_id must be a simple identifier")
        if type(title) is not str or not title.strip() or len(title) > 200:
            raise InvalidReminderInput("reminder title must contain 1 to 200 characters")
        if type(due_at) is not str or len(due_at) > 64:
            raise InvalidReminderInput("reminder due_at must be a bounded RFC3339 date-time")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", due_at):
            raise InvalidReminderInput("reminder due_at must include an explicit timezone")
        try:
            parsed = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise InvalidReminderInput("reminder due_at is not a valid date-time") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise InvalidReminderInput("reminder due_at must include a valid timezone")
        if type(note) is not str or len(note) > 1000:
            raise InvalidReminderInput("reminder note must be a string of at most 1000 characters")
        try:
            for field in (title, due_at, note):
                field.encode("utf-8", "strict")
        except UnicodeEncodeError as exc:
            raise InvalidReminderInput("reminder contains invalid Unicode") from exc
        return cls(reminder_id, title.strip(), due_at, note)


@dataclass(frozen=True, slots=True)
class ReminderRecord:
    reminder_id: str
    title: str
    due_at: str
    note: str
    created_at: str
    notification_status: str


class ReminderStore:
    MAX_REMINDERS = 1000
    MAX_RECORD_BYTES = 16 * 1024
    MAX_RECOVERY_SCAN = 5_000
    _FIELDS = {"reminder_id", "title", "due_at", "note", "created_at", "notification_status"}
    _TEMP_NAME = re.compile(r"^\.[A-Za-z0-9_-]{1,100}\.[A-Za-z0-9_-]{8,32}\.tmp$")

    def __init__(self, reminders_dir: str | Path):
        raw_root = Path(reminders_dir).expanduser()
        if raw_root.is_symlink():
            raise ReminderError("reminders root must not be a symlink")
        raw_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not raw_root.is_dir():
            raise ReminderError("reminders root must be a directory")
        self.root = raw_root.resolve(strict=True)
        if os.name == "posix":
            os.chmod(self.root, 0o700)
        self._root_fd: int | None = None
        self._lock_fd: int | None = None
        self._thread_lock = threading.RLock()
        self._lock_state = threading.local()
        self._owner_pid = os.getpid()
        self._dirfd_write_supported = False
        self._closed = False
        directory_flag = getattr(os, "O_DIRECTORY", 0)
        nofollow_flag = getattr(os, "O_NOFOLLOW", 0)
        required = (os.open, os.link, os.unlink)
        if directory_flag and nofollow_flag and all(
            function in getattr(os, "supports_dir_fd", set()) for function in required
        ):
            try:
                self._root_fd = os.open(self.root, os.O_RDONLY | directory_flag | nofollow_flag)
                self._dirfd_write_supported = True
            except OSError:
                self._root_fd = None
                self._dirfd_write_supported = False
        try:
            self._root_device = (os.fstat(self._root_fd).st_dev if self._root_fd is not None
                                 else self.root.stat().st_dev)
            self._open_lock_file()
            # Recover atomic-write temporaries only when a process-shared POSIX
            # lock is available. Without that lock, another process may be in
            # the middle of a commit and its live temporary must not be removed.
            if self._lock_fd is not None and fcntl is not None:
                with self._exclusive():
                    self._recover_temporary_files()
        except (OSError, ReminderError) as exc:
            self.close()
            if isinstance(exc, ReminderError):
                raise
            raise ReminderError("reminders root or its lock file could not be safely opened") from exc

    def _open_lock_file(self) -> None:
        """Open a private, stable lock inode used to serialize record reads/writes."""
        if fcntl is None:
            return
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        if self._root_fd is not None and os.open in getattr(os, "supports_dir_fd", set()):
            fd = os.open(".jumi-reminders.lock", flags, 0o600, dir_fd=self._root_fd)
        else:
            fd = os.open(self.root / ".jumi-reminders.lock", flags, 0o600)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_dev != self._root_device:
            os.close(fd)
            raise ReminderError("reminder lock must be a private regular file")
        if os.name == "posix":
            os.fchmod(fd, 0o600)
        self._lock_fd = fd

    @contextmanager
    def _exclusive(self) -> Iterator[None]:
        """Serialize operations across threads and, on POSIX, store instances/processes."""
        self._ensure_open()
        with self._thread_lock:
            depth = getattr(self._lock_state, "depth", 0)
            outermost = depth == 0
            if outermost and self._lock_fd is not None and fcntl is not None:
                fcntl.flock(self._lock_fd, fcntl.LOCK_EX)
            self._lock_state.depth = depth + 1
            try:
                yield
            finally:
                self._lock_state.depth -= 1
                if outermost and self._lock_fd is not None and fcntl is not None:
                    fcntl.flock(self._lock_fd, fcntl.LOCK_UN)

    def _recover_temporary_files(self) -> None:
        """Remove only internal temp names left by interrupted atomic commits."""
        self._ensure_open()
        scanned = 0
        removed = 0
        try:
            if self._root_fd is not None and os.scandir in getattr(os, "supports_fd", set()):
                with os.scandir(self._root_fd) as iterator:
                    for entry in iterator:
                        scanned += 1
                        if scanned > self.MAX_RECOVERY_SCAN:
                            raise ReminderError("reminder recovery scan limit exceeded")
                        if not self._TEMP_NAME.fullmatch(entry.name):
                            continue
                        try:
                            info = os.stat(entry.name, dir_fd=self._root_fd, follow_symlinks=False)
                        except FileNotFoundError:
                            continue
                        if stat.S_ISREG(info.st_mode) and info.st_dev == self._root_device:
                            os.unlink(entry.name, dir_fd=self._root_fd)
                            removed += 1
                        elif stat.S_ISLNK(info.st_mode):
                            # Remove the dangling/hostile temp link itself, never its target.
                            os.unlink(entry.name, dir_fd=self._root_fd)
                            removed += 1
                        else:
                            raise ReminderError("unexpected special file occupies an internal temp name")
            else:
                with os.scandir(self.root) as iterator:
                    for entry in iterator:
                        scanned += 1
                        if scanned > self.MAX_RECOVERY_SCAN:
                            raise ReminderError("reminder recovery scan limit exceeded")
                        if not self._TEMP_NAME.fullmatch(entry.name):
                            continue
                        try:
                            info = entry.stat(follow_symlinks=False)
                        except FileNotFoundError:
                            continue
                        path = self.root / entry.name
                        if stat.S_ISREG(info.st_mode) and info.st_dev == self._root_device:
                            path.unlink()
                            removed += 1
                        elif stat.S_ISLNK(info.st_mode):
                            path.unlink()
                            removed += 1
                        else:
                            raise ReminderError("unexpected special file occupies an internal temp name")
            if removed:
                self._sync_directory()
        except ReminderError:
            raise
        except OSError as exc:
            raise ReminderError("interrupted reminder writes could not be recovered safely") from exc

    def _ensure_open(self) -> None:
        if self._closed:
            raise ReminderError("reminder store is closed")
        if os.getpid() != self._owner_pid:
            raise ReminderError("reminder store cannot be reused after fork; reopen it in the child process")

    def close(self) -> None:
        with self._thread_lock:
            lock_fd, self._lock_fd = self._lock_fd, None
            root_fd, self._root_fd = self._root_fd, None
            self._dirfd_write_supported = False
            self._closed = True
            for fd in (lock_fd, root_fd):
                if fd is not None:
                    try:
                        os.close(fd)
                    except OSError:
                        pass

    def __enter__(self) -> "ReminderStore":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    def _path(self, reminder_id: str) -> Path:
        if type(reminder_id) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", reminder_id):
            raise InvalidReminderInput("reminder_id is invalid")
        candidate = self.root / f"{reminder_id}.json"
        if candidate.is_symlink() or candidate.parent != self.root:
            raise ReminderError("reminder path is not a direct regular store child")
        return candidate

    def _count(self) -> int:
        self._ensure_open()
        try:
            if self._root_fd is not None:
                names = os.listdir(self._root_fd)
                return sum(1 for name in names if name.endswith(".json"))
            return sum(1 for path in self.root.glob("*.json") if not path.is_symlink())
        except OSError as exc:
            raise ReminderError("reminder store could not be inspected") from exc

    def read(self, reminder_id: str) -> dict[str, Any]:
        with self._exclusive():
            return self._read_unlocked(reminder_id)

    def _read_unlocked(self, reminder_id: str) -> dict[str, Any]:
        self._ensure_open()
        path = self._path(reminder_id)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        try:
            if self._root_fd is not None:
                fd = os.open(path.name, flags, dir_fd=self._root_fd)
            else:
                fd = os.open(path, flags)
            with os.fdopen(fd, "rb") as handle:
                info = os.fstat(handle.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                        or info.st_dev != self._root_device or info.st_size > self.MAX_RECORD_BYTES):
                    raise ReminderError("stored reminder is not a bounded private regular file")
                raw_bytes = handle.read(self.MAX_RECORD_BYTES + 1)
            if len(raw_bytes) > self.MAX_RECORD_BYTES:
                raise ReminderError("stored reminder exceeds the record size limit")
            raw = json.loads(raw_bytes.decode("utf-8", "strict"), object_pairs_hook=self._unique_object)
        except FileNotFoundError as exc:
            raise ReminderNotFound(f"reminder not found: {reminder_id}") from exc
        except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            if isinstance(exc, ReminderError):
                raise
            raise ReminderError("stored reminder is unreadable or malformed") from exc
        if type(raw) is not dict or set(raw) != self._FIELDS or raw.get("reminder_id") != reminder_id:
            raise ReminderError("stored reminder schema is invalid")
        if not all(type(raw.get(field)) is str for field in self._FIELDS):
            raise ReminderError("stored reminder fields must all be strings")
        if raw["notification_status"] != "not_scheduled":
            raise ReminderError("stored reminder has an unsupported notification status")
        request = ReminderCreateInput.from_dict({
            "reminder_id": raw["reminder_id"], "title": raw["title"],
            "due_at": raw["due_at"], "note": raw["note"],
        })
        try:
            created_at = datetime.fromisoformat(raw["created_at"].replace("Z", "+00:00"))
        except ValueError as exc:
            raise ReminderError("stored reminder creation timestamp is invalid") from exc
        if created_at.tzinfo is None or created_at.utcoffset() is None:
            raise ReminderError("stored reminder creation timestamp must include a timezone")
        return asdict(ReminderRecord(request.reminder_id, request.title, request.due_at,
                                     request.note, raw["created_at"], raw["notification_status"]))

    @staticmethod
    def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def _sync_directory(self) -> None:
        """Persist the directory entry where directory fsync is supported.

        On POSIX, a sync failure is surfaced as a committed-but-not-fully-durable
        error instead of silently reporting a fully durable reminder. Other
        platforms may not expose directory fsync; file data is still fsynced.
        """
        try:
            fd = os.dup(self._root_fd) if self._root_fd is not None else os.open(self.root, os.O_RDONLY)
        except OSError:
            if os.name == "posix":
                raise
            return
        try:
            try:
                os.fsync(fd)
            except OSError:
                if os.name == "posix":
                    raise
        finally:
            os.close(fd)

    def _cleanup(self, temp_path: Path | None) -> str | None:
        if temp_path is None:
            return None
        try:
            if self._dirfd_write_supported and self._root_fd is not None:
                os.unlink(temp_path.name, dir_fd=self._root_fd)
            else:
                temp_path.unlink()
            return None
        except FileNotFoundError:
            return None
        except OSError as exc:
            return f"temporary reminder cleanup failed: {exc.strerror or str(exc)}"

    def create(self, request_value: dict[str, Any]) -> dict[str, Any]:
        with self._exclusive():
            return self._create_unlocked(request_value)

    def _create_unlocked(self, request_value: dict[str, Any]) -> dict[str, Any]:
        self._ensure_open()
        request = ReminderCreateInput.from_dict(request_value)
        path = self._path(request.reminder_id)
        try:
            existing = self._read_unlocked(request.reminder_id)
        except ReminderNotFound:
            existing = None
        if existing is not None:
            if (existing["title"], existing["due_at"], existing["note"]) == (
                request.title, request.due_at, request.note
            ):
                existing["idempotent_replay"] = True
                return existing
            raise ReminderConflict("reminder identifier is already occupied by different content")
        if self._count() >= self.MAX_REMINDERS:
            raise ReminderError(f"reminder count limit of {self.MAX_REMINDERS} reached")
        now = datetime.now(timezone.utc).isoformat()
        record = ReminderRecord(request.reminder_id, request.title, request.due_at,
                                request.note, now, "not_scheduled")
        payload = (json.dumps(asdict(record), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8", "strict")
        if len(payload) > self.MAX_RECORD_BYTES:
            raise InvalidReminderInput("serialized reminder exceeds the storage limit")
        temp_path: Path | None = None
        committed = False
        try:
            if self._dirfd_write_supported and self._root_fd is not None:
                fd = None
                for _attempt in range(5):
                    temp_name = f".{request.reminder_id}.{uuid.uuid4().hex}.tmp"
                    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
                    try:
                        fd = os.open(temp_name, flags, 0o600, dir_fd=self._root_fd)
                        break
                    except FileExistsError:
                        continue
                if fd is None:
                    raise ReminderError("could not allocate a unique temporary reminder record")
                temp_path = self.root / temp_name
            else:
                fd, raw_temp = tempfile.mkstemp(prefix=f".{request.reminder_id}.", suffix=".tmp", dir=self.root)
                temp_path = Path(raw_temp)
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                if self._dirfd_write_supported and self._root_fd is not None:
                    os.link(temp_path.name, path.name, src_dir_fd=self._root_fd,
                            dst_dir_fd=self._root_fd, follow_symlinks=False)
                else:
                    os.link(temp_path, path, follow_symlinks=False)
                committed = True
            except FileExistsError as exc:
                cleanup_error = self._cleanup(temp_path)
                temp_path = None
                existing = self._read_unlocked(request.reminder_id)
                if (existing["title"], existing["due_at"], existing["note"]) == (
                    request.title, request.due_at, request.note
                ):
                    if cleanup_error:
                        raise ReminderCommitError(cleanup_error, committed=True) from exc
                    existing["idempotent_replay"] = True
                    return existing
                if cleanup_error:
                    raise ReminderError(f"reminder identifier conflict; {cleanup_error}") from exc
                raise ReminderConflict("reminder identifier is already occupied by different content") from exc
            cleanup_error = self._cleanup(temp_path)
            if cleanup_error:
                raise ReminderCommitError(cleanup_error, committed=True)
            temp_path = None
            self._sync_directory()
        except (ReminderConflict, ReminderCommitError):
            raise
        except OSError as exc:
            cleanup_error = self._cleanup(temp_path)
            if committed:
                detail = cleanup_error or "post-commit operation failed"
                raise ReminderCommitError(f"reminder committed but {detail}", committed=True) from exc
            detail = f"; {cleanup_error}" if cleanup_error else ""
            raise ReminderError(f"reminder could not be committed atomically: {exc.strerror or str(exc)}{detail}") from exc
        try:
            return self._read_unlocked(request.reminder_id)
        except ReminderError as exc:
            raise ReminderCommitError("reminder committed but read-after-write verification failed", committed=True) from exc
