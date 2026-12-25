"""Real HTTPS repository tarball fetcher for Jumi Pocket Runtime.

Implements the injectable `cloner(url, target_dir)` contract behind `PocketRuntimeService`:
- HTTPS allowlist only (rejects http://, file://, ssh://, javascript:, etc.).
- Rejects embedded credentials, shell metacharacters, localhost, and private/loopback IPs.
- Validates every redirect hop against the same policy.
- Enforces download byte size limit and request timeout.
- Safely extracts tar.gz/zip archives while rejecting path traversal (tar-slip/zip-slip)
  and escaping symlinks.
- Uses zero shell execution and zero bundled native `git` binary.
"""

from __future__ import annotations

import io
import ipaddress
import re
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

_ALLOWED_SCHEMES = frozenset({"https"})
_ALLOWED_HOSTS = frozenset({"github.com", "codeload.github.com"})
_FORBIDDEN_CHARS = re.compile(r"[\s;&|`$<>]")
_BLOCKED_HOSTS = frozenset({"localhost", "localhost.localdomain"})


def validate_https_target(url: str, *, allowed_hosts: frozenset[str] | None = None) -> str:
    """Validate a public HTTPS endpoint; callers can supply a strict host allowlist."""
    raw = url.strip()
    if not raw:
        raise ValueError("Repository URL must not be empty.")
    if _FORBIDDEN_CHARS.search(raw):
        raise ValueError("Repository URL contains forbidden characters.")

    parsed = urlparse(raw)
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise ValueError(f"Unsafe scheme '{parsed.scheme}'; only https:// is allowed.")
    if "@" in parsed.netloc or parsed.username or parsed.password:
        raise ValueError("Embedded credentials in repository URLs are not allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host or host in _BLOCKED_HOSTS:
        raise ValueError("Loopback or empty host is not allowed.")
    if allowed_hosts is not None and host not in allowed_hosts:
        raise ValueError("HTTPS host is not on the allowed-host list.")
    if parsed.port not in (None, 443):
        raise ValueError("Non-standard ports are not allowed.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError(f"Disallowed IP target: {host}")
    except ValueError as exc:
        # Hostname is not a literal IP (normal DNS name) — re-raise only our disallowed-IP error.
        if "Disallowed IP target" in str(exc):
            raise
    if not parsed.path or parsed.path == "/":
        raise ValueError("Repository URL must include a repository path.")
    return raw


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-validates every HTTP redirect target against the HTTPS policy."""

    def __init__(self, max_redirects: int = 3, allowed_hosts: frozenset[str] = _ALLOWED_HOSTS) -> None:
        self._max_redirects = max_redirects
        self._allowed_hosts = allowed_hosts
        self._seen = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        self._seen += 1
        if self._seen > self._max_redirects:
            raise urllib.error.HTTPError(newurl, code, "Too many redirects", headers, fp)
        validate_https_target(newurl, allowed_hosts=self._allowed_hosts)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _safe_extract_tar(data: bytes, target_dir: Path, *, max_extracted_bytes: int) -> None:
    root = target_dir.resolve()
    total = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tf:
        for member in tf.getmembers():
            if member.issym() or member.islnk() or member.isdev():
                raise ValueError(f"Unsafe archive entry rejected: {member.name}")
            dest = (root / member.name).resolve()
            if not dest.is_relative_to(root):
                raise ValueError(f"Archive path traversal rejected: {member.name}")
            total += max(0, member.size)
            if total > max_extracted_bytes:
                raise ValueError("Archive exceeds maximum allowed extracted size.")
        tf.extractall(path=root, members=[m for m in tf.getmembers() if m.isfile() or m.isdir()])


def _safe_extract_zip(data: bytes, target_dir: Path, *, max_extracted_bytes: int) -> None:
    root = target_dir.resolve()
    total = 0
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for info in zf.infolist():
            dest = (root / info.filename).resolve()
            if not dest.is_relative_to(root):
                raise ValueError(f"Zip path traversal rejected: {info.filename}")
            # Reject Unix symlink entries (0o120000).
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError(f"Unsafe zip symlink rejected: {info.filename}")
            total += max(0, info.file_size)
            if total > max_extracted_bytes:
                raise ValueError("Zip archive exceeds maximum allowed extracted size.")
        zf.extractall(path=root)


def github_repo_to_tarball_url(url: str) -> str:
    """Convert a https://github.com/<owner>/<repo> URL into a tarball URL when applicable."""
    validated = validate_https_target(url, allowed_hosts=_ALLOWED_HOSTS)
    parsed = urlparse(validated)
    if (parsed.hostname or "").lower() == "github.com":
        parts = [p for p in parsed.path.strip("/").split("/") if p]
        if len(parts) == 2 and not parts[1].endswith((".tar.gz", ".tgz", ".zip")):
            owner, repo = parts[0], parts[1].removesuffix(".git")
            return f"https://codeload.github.com/{owner}/{repo}/tar.gz/HEAD"
    return validated


class HttpsRepoTransport:
    """Real HTTPS tarball transport matching PocketRuntimeService's `cloner` interface."""

    def __init__(
        self,
        *,
        max_download_bytes: int = 10 * 1024 * 1024,
        max_extracted_bytes: int = 25 * 1024 * 1024,
        timeout_seconds: float = 15.0,
        max_redirects: int = 3,
        opener: Callable[..., object] | None = None,
    ) -> None:
        self.max_download_bytes = max_download_bytes
        self.max_extracted_bytes = max_extracted_bytes
        self.timeout_seconds = timeout_seconds
        self.max_redirects = max_redirects
        self._opener = opener

    def fetch_and_extract(self, repo_url: str, target_dir: Path) -> None:
        archive_url = github_repo_to_tarball_url(repo_url)
        validate_https_target(archive_url, allowed_hosts=_ALLOWED_HOSTS)
        target_dir.mkdir(parents=True, exist_ok=True)

        req = urllib.request.Request(
            archive_url,
            headers={"User-Agent": "Jumi-Pocket-Runtime/1.0"},
            method="GET",
        )
        if self._opener is not None:
            resp_ctx = self._opener(req, timeout=self.timeout_seconds)
        else:
            opener = urllib.request.build_opener(_SafeRedirectHandler(self.max_redirects, _ALLOWED_HOSTS))
            resp_ctx = opener.open(req, timeout=self.timeout_seconds)

        with resp_ctx as resp:  # type: ignore[union-attr]
            final_url = getattr(resp, "geturl", lambda: archive_url)()
            validate_https_target(final_url, allowed_hosts=_ALLOWED_HOSTS)
            content_length = resp.headers.get("Content-Length") if getattr(resp, "headers", None) else None
            if content_length is not None:
                try:
                    if int(content_length) > self.max_download_bytes:
                        raise ValueError("Remote archive exceeds maximum allowed download size.")
                except ValueError as exc:
                    if "exceeds maximum" in str(exc):
                        raise

            chunks: list[bytes] = []
            downloaded = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                downloaded += len(chunk)
                if downloaded > self.max_download_bytes:
                    raise ValueError("Remote archive stream exceeded maximum allowed download size.")
                chunks.append(chunk)
            data = b"".join(chunks)

        if data[:2] == b"\x1f\x8b" or archive_url.endswith((".tar.gz", ".tgz")):
            _safe_extract_tar(data, target_dir, max_extracted_bytes=self.max_extracted_bytes)
        elif data[:4] == b"PK\x03\x04" or archive_url.endswith(".zip"):
            _safe_extract_zip(data, target_dir, max_extracted_bytes=self.max_extracted_bytes)
        else:
            raise ValueError("Unsupported archive format; only .tar.gz/.tgz and .zip are accepted.")

        # GitHub codeload archives wrap the repository in one generated top-level directory.
        entries = list(target_dir.iterdir())
        if len(entries) == 1 and entries[0].is_dir() and not entries[0].is_symlink():
            wrapper = entries[0]
            for child in list(wrapper.iterdir()):
                child.replace(target_dir / child.name)
            wrapper.rmdir()
