"""Allowlisted tools for the Jumi S2 runtime.

Every tool is deliberately narrow. No shell. Filesystem access exists
only as the host-confined local-notes tools below (bare ``.txt`` names
inside one host-chosen directory); network access exists only as the
validated https link opener below, and only when the host supplies an
opener, plus the Slice 108 owner-configured web search (validated
https template only, registered only when a provider is configured). Photo access exists only as the confined-photo metadata
tools below (bare image names inside one separate host-chosen
directory; metadata only, never image bytes, no media-library
scan). `word_count` is safe. `send_note` is risky (simulated side
effect) and requires a human approval. `forbidden_action` always
refuses, proving REFUSED survives.

These are the SAME tool semantics the S1 proof exercised, restated without any
dependency on smolagents so the gate can be tested in isolation.
"""

from __future__ import annotations

import hashlib
import ipaddress
import re
import socket
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit
import urllib.request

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

    @staticmethod
    def _validate_name(filename: Any) -> str:
        if not isinstance(filename, str):
            raise PermissionDenied("filename must be a string")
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
        return filename

    def _resolved_target(self, filename: str) -> Path:
        root = self._root.resolve()
        target = root / filename
        if target.parent != root:
            raise PermissionDenied("note must stay inside the notes directory")
        return target

    def read(self, filename: str) -> str:
        """RISKY-surface read, gated like the write: confined, verified.

        Returns the note text (owner-requested read of the owner's own
        confined notes folder) but audits metadata only. Symlinks,
        traversal-shaped names, missing files and oversize files all
        refuse. Registration is the caller's choice like write().
        """
        name = self._validate_name(filename)
        target = self._resolved_target(name)
        if target.is_symlink() or not target.is_file():
            raise PermissionDenied("local note not found")
        # Re-resolve after the existence checks so a swapped-in link
        # can never widen the read outside the notes root.
        if target.resolve().parent != self._root.resolve():
            raise PermissionDenied("note must stay inside the notes directory")
        try:
            data = target.read_bytes()
        except OSError:
            raise PermissionDenied("local note not found") from None
        if len(data) > _LOCAL_NOTE_MAX_TEXT * 4:
            raise PermissionDenied("local note exceeds the read limit")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise PermissionDenied("local note is not plain text") from None
        if len(text) > _LOCAL_NOTE_MAX_TEXT or "\x00" in text:
            raise PermissionDenied("local note exceeds the read limit")
        digest = hashlib.sha256(data).hexdigest()
        self._audit.append(
            {"filename": name, "bytes": len(data), "sha256": digest[:12]}
        )
        return text

    def list_notes(self) -> str:
        """List confined note filenames only (never content).

        Sorted bare ``.txt`` names, symlinks skipped, capped. A
        missing notes directory is an honest empty list, not an error.
        """
        root = self._root.resolve()
        try:
            entries = sorted(root.iterdir()) if root.is_dir() else []
        except OSError:
            entries = []
        names: list[str] = []
        for entry in entries:
            if entry.is_symlink() or not entry.is_file():
                continue
            if not _LOCAL_NOTE_NAME_RE.match(entry.name):
                continue
            if entry.resolve().parent != root:
                continue
            names.append(entry.name)
            if len(names) >= 50:
                break
        self._audit.append({"count": len(names)})
        if not names:
            return "0 local notes"
        return "%d local note(s): %s" % (len(names), ", ".join(names))

    def search_notes(self, query: str) -> str:
        """Names-only content search inside the confined folder (cloud-8 Item 8).

        Reads confined .txt files internally but returns filenames
        only - never content, never snippets. Audit keeps count and
        query length only. Invalid/empty query refuses. Symlinks and
        non-.txt and oversize files are skipped, cap 50.
        """
        if not isinstance(query, str) or not query.strip() or len(query) > 200 or "\x00" in query:
            raise PermissionDenied("search query must be non-empty text")
        needle = query.strip().lower()
        root = self._root.resolve()
        try:
            entries = sorted(root.iterdir()) if root.is_dir() else []
        except OSError:
            entries = []
        names: list[str] = []
        for entry in entries:
            if entry.is_symlink() or not entry.is_file():
                continue
            if not _LOCAL_NOTE_NAME_RE.match(entry.name):
                continue
            if entry.resolve().parent != root:
                continue
            try:
                data = entry.read_bytes()
            except OSError:
                continue
            if len(data) > _LOCAL_NOTE_MAX_TEXT * 4:
                continue
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            if needle in text.lower():
                names.append(entry.name)
                if len(names) >= 50:
                    break
        self._audit.append({"search_count": len(names), "query_chars": len(query.strip())})
        if not names:
            return "0 matching local notes"
        return "%d matching local note(s): %s" % (len(names), ", ".join(names))

    def write(self, filename: str, text: str) -> str:
        if not isinstance(text, str):
            raise PermissionDenied("filename and text must be strings")
        filename = self._validate_name(filename)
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



#: Confined photo filename: a bare image name only (no directories,
#: no traversal, no absolute paths, no backslashes, no NUL, no leading
#: dot). The reader below enforces this before any disk touch.
_LOCAL_PHOTO_NAME_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]*\.(jpg|jpeg|png|webp|gif)$", re.IGNORECASE
)
_LOCAL_PHOTO_MAX_NAME = 80
_LOCAL_PHOTO_MAX_BYTES = 32 * 1024 * 1024
_LOCAL_PHOTO_EXT_FORMAT = {
    ".jpg": "jpeg",
    ".jpeg": "jpeg",
    ".png": "png",
    ".webp": "webp",
    ".gif": "gif",
}


def _sniff_photo_format(head: bytes) -> str | None:
    if head[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


class ConfinedPhotoReader:
    """Metadata-only reads inside one host-supplied photos directory.

    Original Jumi code (Slice 106, 18 Dec 2026), mirroring the
    ``LocalNoteWriter`` discipline for the photo role's find task:
    the host alone chooses the directory (the app-private
    ``jumi-photos`` folder on device, separate from ``jumi-notes``);
    a tool call may only name a bare image filename. There is NO
    MediaStore access, NO broad media-library scan and NO Android
    photo permission: files enter this folder only by a host/owner
    act, and this reader never returns image bytes or any image
    content - only metadata (filename, sniffed format, byte count,
    SHA-256 prefix) in both the returned string and the audit row.
    The extension must agree with the file's magic bytes, symlinks
    and traversals refuse, and oversize files refuse metadata.
    Registration is the caller's choice: a registry built without a
    reader has no photo tools at all. Describing what a photo shows
    is NOT done here - no vision tool exists yet (the executor keeps
    ``describe-photo`` honestly unmapped).
    """

    def __init__(self, root: Any) -> None:
        text = str(root) if root is not None else ""
        if not text or "\x00" in text:
            raise PermissionDenied("local photos directory is required")
        self._root = Path(text)
        self._audit: list[dict[str, Any]] = []

    @property
    def root(self) -> Path:
        return self._root

    def audit(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._audit]

    @staticmethod
    def _validate_name(filename: Any) -> str:
        if not isinstance(filename, str):
            raise PermissionDenied("filename must be a string")
        if (
            not filename
            or len(filename) > _LOCAL_PHOTO_MAX_NAME
            or "/" in filename
            or "\\" in filename
            or "\x00" in filename
            or ".." in filename
            or not _LOCAL_PHOTO_NAME_RE.match(filename)
        ):
            raise PermissionDenied("photo filename must be a bare image name")
        return filename

    def _resolved_target(self, filename: str) -> Path:
        root = self._root.resolve()
        target = root / filename
        if target.parent != root:
            raise PermissionDenied("photo must stay inside the photos directory")
        return target

    @staticmethod
    def _header(target: Path) -> bytes:
        try:
            with open(target, "rb") as fh:
                return fh.read(12)
        except OSError:
            raise PermissionDenied("local photo not found") from None

    def photo_info(self, filename: str) -> str:
        """Metadata for one confined photo; never image bytes/content."""
        name = self._validate_name(filename)
        target = self._resolved_target(name)
        if target.is_symlink() or not target.is_file():
            raise PermissionDenied("local photo not found")
        # Re-resolve after the existence checks so a swapped-in link
        # can never widen the read outside the photos root.
        if target.resolve().parent != self._root.resolve():
            raise PermissionDenied("photo must stay inside the photos directory")
        try:
            size = target.stat().st_size
        except OSError:
            raise PermissionDenied("local photo not found") from None
        if size > _LOCAL_PHOTO_MAX_BYTES:
            raise PermissionDenied("local photo exceeds the metadata limit")
        fmt = _sniff_photo_format(self._header(target))
        ext = "." + name.rsplit(".", 1)[-1].lower()
        if fmt is None or _LOCAL_PHOTO_EXT_FORMAT.get(ext) != fmt:
            raise PermissionDenied("local photo is not a supported image")
        try:
            data = target.read_bytes()
        except OSError:
            raise PermissionDenied("local photo not found") from None
        if len(data) > _LOCAL_PHOTO_MAX_BYTES:
            raise PermissionDenied("local photo exceeds the metadata limit")
        digest = hashlib.sha256(data).hexdigest()
        self._audit.append(
            {"filename": name, "format": fmt, "bytes": len(data),
             "sha256": digest[:12]}
        )
        return "%s (%s, %d bytes, sha256:%s)" % (
            name, fmt, len(data), digest[:12])

    def search_photos(self, name_contains: str = "", format: str = "") -> str:
        """Names-only filtered listing inside the confined folder (cloud-8 Item 8).

        Optional case-insensitive name substring and/or sniffed-format
        filter (jpeg/png/webp/gif). Returns filenames only, never
        bytes/content. Audit keeps count only. Cap 50, symlinks skipped.
        """
        if name_contains is None:
            name_contains = ""
        if format is None:
            format = ""
        if not isinstance(name_contains, str) or not isinstance(format, str):
            raise PermissionDenied("search filters must be strings")
        if len(name_contains) > 80 or len(format) > 16 or "\x00" in name_contains or "\x00" in format:
            raise PermissionDenied("search filter too long")
        fmt = format.strip().lower()
        if fmt and fmt not in ("jpeg", "png", "webp", "gif"):
            raise PermissionDenied("unsupported photo format filter")
        needle = name_contains.strip().lower()
        root = self._root.resolve()
        try:
            entries = sorted(root.iterdir()) if root.is_dir() else []
        except OSError:
            entries = []
        names: list[str] = []
        for entry in entries:
            if entry.is_symlink() or not entry.is_file():
                continue
            if ".." in entry.name or not _LOCAL_PHOTO_NAME_RE.match(entry.name):
                continue
            if entry.resolve().parent != root:
                continue
            if needle and needle not in entry.name.lower():
                continue
            if fmt:
                try:
                    sniffed = _sniff_photo_format(self._header(entry))
                except PermissionDenied:
                    continue
                ext = "." + entry.name.rsplit(".", 1)[-1].lower()
                if sniffed != fmt or _LOCAL_PHOTO_EXT_FORMAT.get(ext) != fmt:
                    continue
            else:
                try:
                    sniffed = _sniff_photo_format(self._header(entry))
                except PermissionDenied:
                    continue
                ext = "." + entry.name.rsplit(".", 1)[-1].lower()
                if sniffed is None or _LOCAL_PHOTO_EXT_FORMAT.get(ext) != sniffed:
                    continue
            names.append(entry.name)
            if len(names) >= 50:
                break
        self._audit.append({"search_count": len(names)})
        if not names:
            return "0 matching local photos"
        return "%d matching local photo(s): %s" % (len(names), ", ".join(names))

    def list_photos(self) -> str:
        """List confined photo filenames only (never content/bytes).

        Sorted bare image names whose magic bytes are a supported
        image matching the extension; symlinks and non-images are
        skipped, capped. A missing photos directory is an honest
        empty list, not an error. Only 12 header bytes per candidate
        are read - never whole images.
        """
        root = self._root.resolve()
        try:
            entries = sorted(root.iterdir()) if root.is_dir() else []
        except OSError:
            entries = []
        names: list[str] = []
        for entry in entries:
            if entry.is_symlink() or not entry.is_file():
                continue
            if ".." in entry.name or not _LOCAL_PHOTO_NAME_RE.match(entry.name):
                continue
            if entry.resolve().parent != root:
                continue
            try:
                fmt = _sniff_photo_format(self._header(entry))
            except PermissionDenied:
                continue
            ext = "." + entry.name.rsplit(".", 1)[-1].lower()
            if fmt is None or _LOCAL_PHOTO_EXT_FORMAT.get(ext) != fmt:
                continue
            names.append(entry.name)
            if len(names) >= 50:
                break
        self._audit.append({"count": len(names)})
        if not names:
            return "0 local photos"
        return "%d local photo(s): %s" % (len(names), ", ".join(names))


#: Hostname labels for the https opener: plain DNS labels only.
_HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_MAX_URL_CHARS = 2048


def _is_nonpublic_ip(ip: Any) -> bool:
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _resolve_host_ips(host: str) -> list[str]:
    """Resolve one hostname to IP strings (seam for tests).

    Production uses ``socket.getaddrinfo``. Tests replace this seam
    (see ``app/src/test/python/conftest.py``) so fake hosts such as
    ``search.example.com`` resolve without touching the network;
    the shipped app never reads test code.
    """
    infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr and sockaddr[0] not in ips:
            ips.append(str(sockaddr[0]))
    return ips


def validate_https_url(url: Any) -> str:
    """Validate one public https URL; return its hostname or raise.

    The browser tool may open only validated public https links:
    no credentials in the URL, no loopback/private/reserved IP
    literals, no localhost/.local style names, no non-https scheme,
    no control characters, bounded length. Hostnames must also
    resolve (fail-closed) to public addresses only; see the DNS
    TOCTOU note below. The returned host is the only part of the
    URL that may enter audit/receipt surfaces.
    """
    if not isinstance(url, str):
        raise PermissionDenied("url must be a string")
    text = url.strip()
    if not text or len(text) > _MAX_URL_CHARS:
        raise PermissionDenied("url is not an allowed https link")
    if any(ord(ch) <= 32 or ord(ch) == 127 for ch in text):
        raise PermissionDenied("url is not an allowed https link")
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        raise PermissionDenied("url is not an allowed https link") from None
    if parts.scheme != "https" or not parts.hostname:
        raise PermissionDenied("url is not an allowed https link")
    # Any '@' in the netloc means userinfo is present, even empty
    # (``https://@example.com`` gives username == '' which is falsy):
    # credentials in URLs are never allowed here, present or not.
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        raise PermissionDenied("url is not an allowed https link")
    if port is not None and port != 443:
        raise PermissionDenied("url is not an allowed https link")
    host = parts.hostname.lower()
    if host in ("localhost",) or host.endswith(
        (".local", ".internal", ".home", ".lan", ".localhost")
    ):
        raise PermissionDenied("url is not an allowed https link")
    if host.endswith("."):
        raise PermissionDenied("url is not an allowed https link")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None:
        if _is_nonpublic_ip(ip):
            raise PermissionDenied("url is not an allowed https link")
    else:
        labels = host.split(".")
        if len(labels) < 2 or any(
            not _HOST_LABEL_RE.match(label) for label in labels
        ):
            raise PermissionDenied("url is not an allowed https link")
        # DNS check: a public-looking hostname that resolves to a
        # private/loopback/link-local/reserved address is refused,
        # and a hostname that does not resolve at all fails closed
        # (the fetch could not be made safely anyway). Honest limit:
        # this is check-then-connect - urllib/the host browser
        # resolves again when connecting (DNS TOCTOU / rebinding
        # remains possible), so this narrows but does not pin the
        # peer address. Redirect hops re-run this validation.
        try:
            resolved_ips = _resolve_host_ips(host)
        except Exception:  # noqa: BLE001 - unresolvable host fails closed
            raise PermissionDenied("url is not an allowed https link") from None
        if not resolved_ips:
            raise PermissionDenied("url is not an allowed https link")
        for ip_text in resolved_ips:
            try:
                resolved_ip = ipaddress.ip_address(ip_text)
            except ValueError:
                raise PermissionDenied(
                    "url is not an allowed https link"
                ) from None
            if _is_nonpublic_ip(resolved_ip):
                raise PermissionDenied("url is not an allowed https link")
    return host


class _ValidatedRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-validates every redirect hop against the https policy.

    urllib follows redirects by default, so validating only the first
    URL would let a public page bounce the fetch to http, a private
    IP, embedded credentials or a non-443 port. Every hop must pass
    ``validate_https_url`` again, and the chain is capped.
    """

    def __init__(self, max_redirects: int = 3) -> None:
        super().__init__()
        self._max_redirects = max_redirects
        self._seen = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        self._seen += 1
        if self._seen > self._max_redirects:
            raise PermissionDenied("too many redirects")
        validate_https_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_validated_https(
    url: Any,
    headers: dict[str, str] | None = None,
    timeout: float = 10,
):
    """Open one validated public https URL; return the live response.

    The initial URL and every redirect hop / the final URL must pass
    ``validate_https_url``. The caller owns closing the response.
    Any refusal raises PermissionDenied and nothing is returned.
    """
    validate_https_url(url)
    request = urllib.request.Request(
        str(url).strip(), headers=dict(headers or {}), method="GET"
    )
    opener = urllib.request.build_opener(_ValidatedRedirectHandler())
    response = opener.open(request, timeout=timeout)
    try:
        validate_https_url(response.geturl())
    except Exception:  # noqa: BLE001 - final hop failed policy: fail closed
        try:
            response.close()
        except Exception:  # noqa: BLE001
            pass
        raise PermissionDenied("url is not an allowed https link") from None
    return response


def make_browser_open(opener: Any, audit: list | None = None):
    """Build the browser_open_url handler over a host opener.

    The opener is a host object with ``open(url) -> bool`` (or a plain
    callable). Python validates the URL first; the host only ever
    receives the validated https string. Audit keeps the hostname
    only - never the full URL, query or fragment.
    """
    audit_list: list[dict[str, Any]] = audit if audit is not None else []

    def _open(url: str) -> str:
        host = validate_https_url(url)
        opener_fn = getattr(opener, "open", None)
        if not callable(opener_fn):
            opener_fn = opener if callable(opener) else None
        if opener_fn is None:
            raise PermissionDenied("browser opener is not configured")
        try:
            result = opener_fn(url.strip())
        except Exception:  # noqa: BLE001 - host fault fails closed
            raise PermissionDenied("browser open failed") from None
        if result is not True:
            raise PermissionDenied("browser open failed")
        audit_list.append({"host": host})
        return f"opened https link ({host})"

    _open.audit = audit_list  # type: ignore[attr-defined]
    return _open


def forbidden_action(text: str = "") -> str:
    """Always refuses. Proves a policy denial is never reported as success."""
    raise PermissionDenied("action is permanently disabled by policy")


def build_registry(
    notes: NoteStore | None = None,
    local_note_writer: LocalNoteWriter | None = None,
    browser_opener: Any = None,
    local_photo_reader: ConfinedPhotoReader | None = None,
    search_provider: Any = None,
    seo_auditor: Any = None,
    personal_rule_store: Any = None,
) -> tuple[list[ToolSpec], dict[str, Callable[..., Any]]]:
    """Return (specs, handlers) wired consistently.

    M5.2: this is now a thin view over the ONE typed registry, so the two
    runtime paths cannot drift into registering different tools. The tuple
    shape is kept because ``AgentRuntime`` and its tests consume it.
    """
    from .tool_registry import build_typed_registry

    reg = build_typed_registry(
        notes, local_note_writer=local_note_writer,
        browser_opener=browser_opener, local_photo_reader=local_photo_reader,
        search_provider=search_provider,
        seo_auditor=seo_auditor, personal_rule_store=personal_rule_store,
    )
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
    "local_file_note_read": (
        frozenset({"filename"}),
        frozenset({"filename"}),
    ),
    "local_file_note_list": (frozenset(), frozenset()),
    "local_file_note_search": (frozenset({"query"}), frozenset({"query"})),
    "local_photo_search": (frozenset({"name_contains", "format"}), frozenset()),
    "browser_open_url": (frozenset({"url"}), frozenset({"url"})),
    "browser_search_web": (frozenset({"query"}), frozenset({"query"})),
    "local_photo_list": (frozenset(), frozenset()),
    "local_photo_info": (
        frozenset({"filename"}),
        frozenset({"filename"}),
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
