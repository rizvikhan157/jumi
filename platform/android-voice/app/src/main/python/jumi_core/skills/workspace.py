"""Read-only, bounded file access under a single configured workspace root."""
from __future__ import annotations

import errno
import os
import re
import stat
from pathlib import Path
from typing import Any


class WorkspaceError(ValueError):
    pass


class InvalidWorkspacePath(WorkspaceError):
    pass


class WorkspaceItemNotFound(WorkspaceError):
    pass


class UnsupportedWorkspaceItem(WorkspaceError):
    pass


class WorkspaceFileTooLarge(WorkspaceError):
    pass


class WorkspaceFileStore:
    MAX_PATH_LENGTH = 240
    MAX_LIST_ENTRIES = 200
    MAX_SCAN_ENTRIES = 5_000
    MAX_READ_BYTES = 64 * 1024
    _PATH = re.compile(r"^[A-Za-z0-9._/-]+$")
    _SENSITIVE_COMPONENTS = frozenset({
        ".git", ".ssh", ".aws", ".azure", ".gnupg", ".config", ".kube",
        "secrets", "secret", "credentials", "credential", "private", "certificates",
    })
    _SENSITIVE_NAMES = frozenset({
        ".env", ".npmrc", ".pypirc", ".netrc", "id_rsa", "id_ed25519",
        "authorized_keys", "known_hosts", "credentials.json", "token.json",
        "service-account.json", "service_account.json", "secrets", "secret",
        "credentials", "credential", "private_key", "private-key",
    })
    _WINDOWS_RESERVED = frozenset({"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))})
    _SENSITIVE_PREFIXES = (
        ".env.", "secret.", "secret-", "secret_", "secrets.", "secrets_",
        "credential-", "credential_", "credentials.", "credentials_",
        "client_secret", "access_token", "refresh_token", "private_key",
        "private-key", "id_rsa", "id_ed25519", "api_key", "apikey",
    )
    _SENSITIVE_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".keystore", ".kdbx")

    def __init__(self, workspace_dir: str | Path):
        if not isinstance(workspace_dir, (str, Path)):
            raise TypeError("workspace_dir must be a path")
        raw_root = Path(workspace_dir).expanduser()
        if raw_root.is_symlink():
            raise WorkspaceError("workspace root must not be a symlink")
        raw_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not raw_root.is_dir():
            raise WorkspaceError("workspace root must be a directory")
        self.root = raw_root.resolve(strict=True)
        self._root_fd: int | None = None
        self._descriptor_mode = False
        self._closed = False
        directory_flag = getattr(os, "O_DIRECTORY", 0)
        nofollow_flag = getattr(os, "O_NOFOLLOW", 0)
        if directory_flag and nofollow_flag and os.open in getattr(os, "supports_dir_fd", set()) \
                and os.stat in getattr(os, "supports_dir_fd", set()) \
                and os.listdir in getattr(os, "supports_fd", set()):
            try:
                self._root_fd = os.open(self.root, os.O_RDONLY | directory_flag | nofollow_flag)
                self._descriptor_mode = True
            except OSError:
                self._root_fd = None
                self._descriptor_mode = False
        try:
            self._root_device = (os.fstat(self._root_fd).st_dev if self._root_fd is not None
                                 else self.root.stat().st_dev)
        except OSError as exc:
            self.close()
            raise WorkspaceError("workspace root could not be inspected") from exc

    @staticmethod
    def _parts(value: Any, *, allow_empty: bool) -> tuple[str, ...]:
        if value is None and allow_empty:
            return ()
        if type(value) is not str or len(value) > WorkspaceFileStore.MAX_PATH_LENGTH:
            raise InvalidWorkspacePath("workspace path must be a bounded relative string")
        if value == "" and allow_empty:
            return ()
        if not value or value.startswith("/") or "\\" in value or not WorkspaceFileStore._PATH.fullmatch(value):
            raise InvalidWorkspacePath("workspace path must use safe relative path characters")
        components = value.split("/")
        if any(component in {"", ".", ".."} for component in components):
            raise InvalidWorkspacePath("workspace path contains an invalid component")
        if any(component.upper().split(".", 1)[0] in WorkspaceFileStore._WINDOWS_RESERVED for component in components):
            raise InvalidWorkspacePath("reserved filesystem path components are blocked")
        if WorkspaceFileStore._is_sensitive(components):
            raise InvalidWorkspacePath("hidden or credential-related workspace paths are blocked")
        return tuple(components)

    @classmethod
    def _is_sensitive(cls, components: list[str] | tuple[str, ...]) -> bool:
        for component in components:
            lowered = component.casefold()
            if component.startswith(".") or lowered in cls._SENSITIVE_COMPONENTS or lowered in cls._SENSITIVE_NAMES:
                return True
            if lowered.endswith(cls._SENSITIVE_SUFFIXES) or lowered.startswith(cls._SENSITIVE_PREFIXES):
                return True
        return False

    def _ensure_open(self) -> None:
        if self._closed:
            raise WorkspaceError("workspace file store is closed")

    def close(self) -> None:
        fd, self._root_fd = self._root_fd, None
        self._descriptor_mode = False
        self._closed = True
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass

    def __enter__(self) -> "WorkspaceFileStore":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    def _open_directory_fd(self, components: tuple[str, ...]) -> int:
        self._ensure_open()
        if self._root_fd is None:
            raise WorkspaceError("descriptor-relative workspace access is unavailable")
        current_fd = os.dup(self._root_fd)
        try:
            for component in components:
                flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
                next_fd: int | None = None
                try:
                    next_fd = os.open(component, flags, dir_fd=current_fd)
                    info = os.fstat(next_fd)
                    if not stat.S_ISDIR(info.st_mode):
                        raise UnsupportedWorkspaceItem("workspace path component is not a directory")
                    if info.st_dev != self._root_device:
                        raise UnsupportedWorkspaceItem("cross-filesystem workspace traversal is blocked")
                except Exception:
                    if next_fd is not None:
                        os.close(next_fd)
                    raise
                os.close(current_fd)
                current_fd = next_fd
            return current_fd
        except Exception:
            os.close(current_fd)
            raise

    def _fallback_path(self, components: tuple[str, ...], *, directory: bool) -> Path:
        current = self.root
        for component in components:
            current = current / component
            try:
                info = current.lstat()
            except FileNotFoundError as exc:
                raise WorkspaceItemNotFound("workspace item was not found") from exc
            if stat.S_ISLNK(info.st_mode):
                raise UnsupportedWorkspaceItem("workspace symlinks are not followed")
            if info.st_dev != self._root_device:
                raise UnsupportedWorkspaceItem("cross-filesystem workspace traversal is blocked")
            resolved = current.resolve(strict=True)
            try:
                resolved.relative_to(self.root)
            except ValueError as exc:
                raise InvalidWorkspacePath("workspace path escapes the configured root") from exc
        if directory and not current.is_dir():
            raise UnsupportedWorkspaceItem("workspace item is not a directory")
        return current

    def list_files(self, relative_directory: str | None = None) -> dict[str, Any]:
        self._ensure_open()
        components = self._parts(relative_directory, allow_empty=True)
        entries: list[dict[str, Any]] = []
        truncated = False
        scanned = 0
        if self._descriptor_mode:
            directory_fd = self._open_directory_fd(components)
            try:
                try:
                    with os.scandir(directory_fd) as iterator:
                        for entry in iterator:
                            scanned += 1
                            if scanned > self.MAX_SCAN_ENTRIES:
                                truncated = True
                                break
                            name = entry.name
                            if (not isinstance(name, str) or not self._PATH.fullmatch(name)
                                    or name in {".", ".."} or self._is_sensitive((name,))):
                                continue
                            try:
                                name.encode("utf-8", "strict")
                                info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
                            except (OSError, UnicodeError):
                                continue
                            if stat.S_ISDIR(info.st_mode) and info.st_dev == self._root_device:
                                item = {"name": name, "kind": "directory", "size_bytes": None}
                            elif stat.S_ISREG(info.st_mode) and info.st_dev == self._root_device and info.st_nlink == 1:
                                item = {"name": name, "kind": "file", "size_bytes": info.st_size}
                            else:
                                continue
                            if len(entries) >= self.MAX_LIST_ENTRIES:
                                truncated = True
                                break
                            entries.append(item)
                except OSError as exc:
                    raise WorkspaceError("workspace directory could not be listed") from exc
                entries.sort(key=lambda item: item["name"])
            finally:
                os.close(directory_fd)
        else:
            path = self._fallback_path(components, directory=True)
            try:
                with os.scandir(path) as iterator:
                    for entry in iterator:
                        scanned += 1
                        if scanned > self.MAX_SCAN_ENTRIES:
                            truncated = True
                            break
                        if (not isinstance(entry.name, str) or not self._PATH.fullmatch(entry.name)
                                or entry.name in {".", ".."} or self._is_sensitive((entry.name,))):
                            continue
                        try:
                            info = entry.stat(follow_symlinks=False)
                        except OSError:
                            continue
                        if stat.S_ISDIR(info.st_mode) and info.st_dev == self._root_device:
                            item = {"name": entry.name, "kind": "directory", "size_bytes": None}
                        elif stat.S_ISREG(info.st_mode) and info.st_dev == self._root_device and info.st_nlink == 1:
                            item = {"name": entry.name, "kind": "file", "size_bytes": info.st_size}
                        else:
                            continue
                        if len(entries) >= self.MAX_LIST_ENTRIES:
                            truncated = True
                            break
                        entries.append(item)
                entries.sort(key=lambda item: item["name"])
            except OSError as exc:
                raise WorkspaceError("workspace directory could not be listed") from exc
        return {
            "relative_directory": "/".join(components),
            "entries": entries,
            "count": len(entries),
            "truncated": truncated,
        }

    def read_file(self, relative_path: str) -> dict[str, Any]:
        self._ensure_open()
        components = self._parts(relative_path, allow_empty=False)
        if len(components) < 1:
            raise InvalidWorkspacePath("a file path is required")
        filename = components[-1]
        if self._descriptor_mode:
            parent_fd = self._open_directory_fd(components[:-1])
            fd: int | None = None
            try:
                flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
                try:
                    fd = os.open(filename, flags, dir_fd=parent_fd)
                except FileNotFoundError as exc:
                    raise WorkspaceItemNotFound("workspace file was not found") from exc
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode):
                    raise UnsupportedWorkspaceItem("only regular text files can be read")
                if info.st_dev != self._root_device or info.st_nlink != 1:
                    raise UnsupportedWorkspaceItem("cross-device or hard-linked workspace files are blocked")
                if info.st_size > self.MAX_READ_BYTES:
                    raise WorkspaceFileTooLarge(f"workspace file exceeds the {self.MAX_READ_BYTES}-byte read limit")
                chunks = bytearray()
                while len(chunks) <= self.MAX_READ_BYTES:
                    block = os.read(fd, min(8192, self.MAX_READ_BYTES + 1 - len(chunks)))
                    if not block:
                        break
                    chunks.extend(block)
                if len(chunks) > self.MAX_READ_BYTES:
                    raise WorkspaceFileTooLarge(f"workspace file exceeds the {self.MAX_READ_BYTES}-byte read limit")
                if b"\x00" in chunks:
                    raise UnsupportedWorkspaceItem("NUL bytes are not accepted as text content")
                try:
                    content = bytes(chunks).decode("utf-8", "strict")
                except UnicodeDecodeError as exc:
                    raise UnsupportedWorkspaceItem("only valid UTF-8 text files can be read") from exc
                return {"relative_path": "/".join(components), "content": content,
                        "size_bytes": len(chunks), "encoding": "utf-8"}
            except OSError as exc:
                if isinstance(exc, FileNotFoundError):
                    raise WorkspaceItemNotFound("workspace file was not found") from exc
                if exc.errno == errno.ELOOP:
                    raise UnsupportedWorkspaceItem("workspace symlinks are not followed") from exc
                raise WorkspaceError("workspace file could not be read safely") from exc
            finally:
                if fd is not None:
                    os.close(fd)
                os.close(parent_fd)
        path = self._fallback_path(components, directory=False)
        if not path.is_file():
            raise UnsupportedWorkspaceItem("only regular text files can be read")
        try:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            fd = os.open(path, flags)
            with os.fdopen(fd, "rb") as handle:
                info = os.fstat(handle.fileno())
                if not stat.S_ISREG(info.st_mode):
                    raise UnsupportedWorkspaceItem("only regular text files can be read")
                if info.st_dev != self._root_device or info.st_nlink != 1:
                    raise UnsupportedWorkspaceItem("cross-device or hard-linked workspace files are blocked")
                if info.st_size > self.MAX_READ_BYTES:
                    raise WorkspaceFileTooLarge(f"workspace file exceeds the {self.MAX_READ_BYTES}-byte read limit")
                content_bytes = handle.read(self.MAX_READ_BYTES + 1)
            if len(content_bytes) > self.MAX_READ_BYTES:
                raise WorkspaceFileTooLarge(f"workspace file exceeds the {self.MAX_READ_BYTES}-byte read limit")
            if b"\x00" in content_bytes:
                raise UnsupportedWorkspaceItem("NUL bytes are not accepted as text content")
            content = content_bytes.decode("utf-8", "strict")
        except UnicodeDecodeError as exc:
            raise UnsupportedWorkspaceItem("only valid UTF-8 text files can be read") from exc
        except OSError as exc:
            raise WorkspaceError("workspace file could not be read safely") from exc
        return {"relative_path": "/".join(components), "content": content,
                "size_bytes": len(content_bytes), "encoding": "utf-8"}
