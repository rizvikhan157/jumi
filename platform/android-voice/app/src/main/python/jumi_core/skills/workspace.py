"""Workspace file skill: read-only, symlink-safe access to a local folder.

This store is deliberately read-only. It exposes no write, delete, move or
create operation, so a workspace skill can never mutate the user's files.
"""
from __future__ import annotations

import errno
import os
import stat
from pathlib import Path
from typing import Any

_BLOCKED_NAMES = frozenset({
    ".env", ".git", ".ssh", ".aws", ".gnupg", ".netrc", ".npmrc",
    "id_rsa", "id_ed25519", "private.key", "credentials", "credentials.txt",
    "secret", "secret.txt", "secrets",
})
_BLOCKED_SUFFIXES = (".key", ".pem", ".p12", ".pfx", ".keystore", ".jks")


class WorkspaceError(Exception):
    """Base class for workspace access failures."""


class InvalidWorkspacePath(WorkspaceError):
    """The requested path is malformed, hidden, or outside the workspace."""


class UnsupportedWorkspaceItem(WorkspaceError):
    """The requested item is not a plain readable text file."""


class WorkspaceFileTooLarge(WorkspaceError):
    """The requested file exceeds the read limit."""


class WorkspaceFileStore:
    """Read-only, symlink-safe, bounded access to a workspace directory."""

    MAX_READ_BYTES = 64 * 1024
    MAX_LIST_ENTRIES = 200
    MAX_SCAN_ENTRIES = 2_000

    def __init__(self, root: str | os.PathLike[str]):
        self.root = Path(root)
        self._pid = os.getpid()
        self._root_fd: int | None = None
        self._descriptor_mode = False
        self._prepare_root()

    def _prepare_root(self) -> None:
        if self.root.is_symlink():
            raise InvalidWorkspacePath("workspace root must not be a symlink")
        if not self.root.exists():
            raise InvalidWorkspacePath("workspace root does not exist")
        if not self.root.is_dir():
            raise InvalidWorkspacePath("workspace root must be a directory")
        if os.name == "posix":
            flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
            try:
                self._root_fd = os.open(self.root, flags)
                self._descriptor_mode = True
            except OSError:
                self._root_fd = None
                self._descriptor_mode = False

    def close(self) -> None:
        if self._root_fd is not None:
            try:
                os.close(self._root_fd)
            except OSError:
                pass
            self._root_fd = None

    def _require_open(self) -> None:
        if os.getpid() != self._pid:
            raise WorkspaceError("workspace store was inherited across a fork; reopen it in the child process")
        if self._root_fd is None and not self.root.is_dir():
            raise WorkspaceError("workspace store is closed")

    @staticmethod
    def _is_blocked(name: str) -> bool:
        lowered = name.casefold()
        if lowered.startswith("."):
            return True
        if lowered in _BLOCKED_NAMES:
            return True
        return lowered.endswith(_BLOCKED_SUFFIXES)

    def _parts(self, relative: str, *, allow_empty: bool) -> list[str]:
        if type(relative) is not str:
            raise InvalidWorkspacePath("path must be a string")
        if relative == "":
            if allow_empty:
                return []
            raise InvalidWorkspacePath("path must not be empty")
        if relative.startswith("/") or "\\" in relative:
            raise InvalidWorkspacePath("path must be relative and use forward slashes")
        if "//" in relative or relative.endswith("/"):
            raise InvalidWorkspacePath("path must not contain empty segments")
        parts = relative.split("/")
        for part in parts:
            if part in ("", ".", ".."):
                raise InvalidWorkspacePath("path must not contain traversal segments")
            if self._is_blocked(part):
                raise InvalidWorkspacePath("path refers to a hidden or credential file")
        return parts

    def _open_directory(self, parts: list[str]) -> int:
        if self._root_fd is None:
            raise WorkspaceError("descriptor access is unavailable")
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        fd = os.dup(self._root_fd)
        try:
            for part in parts:
                next_fd = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = next_fd
            return fd
        except OSError as exc:
            os.close(fd)
            if exc.errno in (errno.ELOOP, errno.ENOTDIR):
                raise UnsupportedWorkspaceItem("path traverses a symlink or non-directory") from exc
            if exc.errno == errno.ENOENT:
                raise InvalidWorkspacePath("path does not exist") from exc
            raise

    def list_files(self, relative_directory: str = "") -> dict[str, Any]:
        self._require_open()
        parts = self._parts(relative_directory, allow_empty=True)
        entries: list[dict[str, Any]] = []
        truncated = False
        scanned = 0
        if self._descriptor_mode:
            fd = self._open_directory(parts)
            try:
                with os.scandir(fd) as iterator:
                    for entry in iterator:
                        scanned += 1
                        if scanned > self.MAX_SCAN_ENTRIES:
                            truncated = True
                            break
                        if self._is_blocked(entry.name):
                            continue
                        try:
                            if entry.is_symlink():
                                continue
                            if entry.is_dir(follow_symlinks=False):
                                kind = "directory"
                            elif entry.is_file(follow_symlinks=False):
                                kind = "file"
                            else:
                                continue
                        except OSError:
                            continue
                        if len(entries) >= self.MAX_LIST_ENTRIES:
                            truncated = True
                            break
                        entries.append({"name": entry.name, "type": kind})
            finally:
                os.close(fd)
        else:
            base = self.root.joinpath(*parts)
            if base.is_symlink():
                raise UnsupportedWorkspaceItem("path traverses a symlink")
            if not base.is_dir():
                raise InvalidWorkspacePath("path does not exist")
            for child in sorted(base.iterdir(), key=lambda item: item.name):
                scanned += 1
                if scanned > self.MAX_SCAN_ENTRIES:
                    truncated = True
                    break
                if self._is_blocked(child.name) or child.is_symlink():
                    continue
                if child.is_dir():
                    kind = "directory"
                elif child.is_file():
                    kind = "file"
                else:
                    continue
                if len(entries) >= self.MAX_LIST_ENTRIES:
                    truncated = True
                    break
                entries.append({"name": child.name, "type": kind})
        entries.sort(key=lambda item: item["name"])
        return {"entries": entries, "count": len(entries), "truncated": truncated}

    def read_file(self, relative_path: str) -> dict[str, Any]:
        self._require_open()
        parts = self._parts(relative_path, allow_empty=False)
        name = parts[-1]
        if self._descriptor_mode:
            fd = self._open_directory(parts[:-1])
            try:
                flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                try:
                    file_fd = os.open(name, flags, dir_fd=fd)
                except OSError as exc:
                    if exc.errno in (errno.ELOOP, errno.EMLINK):
                        raise UnsupportedWorkspaceItem("file must not be a symlink") from exc
                    if exc.errno == errno.ENOENT:
                        raise InvalidWorkspacePath("file does not exist") from exc
                    raise
                try:
                    info = os.fstat(file_fd)
                    if not stat.S_ISREG(info.st_mode):
                        raise UnsupportedWorkspaceItem("only regular files can be read")
                    if info.st_size > self.MAX_READ_BYTES:
                        raise WorkspaceFileTooLarge("file exceeds the read limit")
                    with os.fdopen(file_fd, "rb") as handle:
                        raw = handle.read(self.MAX_READ_BYTES + 1)
                except Exception:
                    try:
                        os.close(file_fd)
                    except OSError:
                        pass
                    raise
            finally:
                os.close(fd)
        else:
            path = self.root.joinpath(*parts)
            if path.is_symlink():
                raise UnsupportedWorkspaceItem("file must not be a symlink")
            if not path.exists():
                raise InvalidWorkspacePath("file does not exist")
            if not stat.S_ISREG(path.stat().st_mode):
                raise UnsupportedWorkspaceItem("only regular files can be read")
            if path.stat().st_size > self.MAX_READ_BYTES:
                raise WorkspaceFileTooLarge("file exceeds the read limit")
            raw = path.read_bytes()
        if len(raw) > self.MAX_READ_BYTES:
            raise WorkspaceFileTooLarge("file exceeds the read limit")
        if b"\x00" in raw:
            raise UnsupportedWorkspaceItem("file is not plain UTF-8 text")
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UnsupportedWorkspaceItem("file is not plain UTF-8 text") from exc
        return {
            "relative_path": "/".join(parts),
            "content": content,
            "encoding": "utf-8",
            "size_bytes": len(raw),
        }


__all__ = [
    "InvalidWorkspacePath",
    "UnsupportedWorkspaceItem",
    "WorkspaceError",
    "WorkspaceFileStore",
    "WorkspaceFileTooLarge",
]
