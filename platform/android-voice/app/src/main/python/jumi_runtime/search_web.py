"""Slice 108: owner-configured web search, config-gated and fail-closed.

Original Jumi code, stdlib only. No search provider, URL template or
API key is invented here: the tool exists only when the owner (or the
host on the owner's behalf) configures a validated public https
template containing exactly one ``{query}`` placeholder. Until then
the provider is unconfigured, no tool is registered, the specialist
executor keeps ``search-web`` honestly unmapped
(``search_provider_not_selected``), and no network call can happen.

Trust rules, enforced before any network call:

  * Template: https only, exactly one ``{query}`` and no other
    braces, placeholder never in the authority, bounded length, no
    credentials, public host only (the rendered URL must pass the
    same ``validate_https_url`` discipline as the link opener:
    no loopback/private/reserved hosts, port 443 only when present).
  * Query: one non-empty string, bounded length, no control
    characters. It is URL-encoded into the template; it never enters
    the audit trail (only its SHA-256 prefix and the result count /
    provider host do).
  * Fetch: one GET via an injectable fetcher (tests inject a fake;
    the shipped default uses stdlib urllib with a timeout and a hard
    size cap). Any fault fails closed. There is no retry.
  * Parse: result titles/links only, extracted from anchors,
    bounded count/lengths, duplicates dropped, non-http(s) links
    dropped. A search result is text for the owner to read; opening
    a result still needs the separate confirmation-gated
    ``browser_open_url`` tool.

Nothing here is a live search claim: live behaviour exists only
after the owner supplies a real template, and even then only
through the existing permission/confirmation/verification gates.
"""

from __future__ import annotations

import hashlib
import html
import re
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from typing import Any, Callable
from urllib.parse import urlsplit

from .security import PermissionDenied
from .tools import validate_https_url

_MAX_TEMPLATE_CHARS = 512
_MAX_QUERY_CHARS = 200
_MAX_RESULTS = 5
_MAX_FETCH_CHARS = 512 * 1024
_MAX_TITLE_CHARS = 120
_MAX_RESULT_URL_CHARS = 512
_QUERY_PLACEHOLDER = "{query}"


def validate_search_template(template: Any) -> str:
    """Return the stripped template or raise ValueError(fail-closed)."""
    if not isinstance(template, str):
        raise ValueError("search_template_refused")
    text = template.strip()
    if not text or len(text) > _MAX_TEMPLATE_CHARS:
        raise ValueError("search_template_refused")
    if any(ord(ch) <= 32 or ord(ch) == 127 for ch in text):
        raise ValueError("search_template_refused")
    if text.count(_QUERY_PLACEHOLDER) != 1:
        raise ValueError("search_template_refused")
    stripped = text.replace(_QUERY_PLACEHOLDER, "")
    if "{" in stripped or "}" in stripped:
        raise ValueError("search_template_refused")
    parts = urlsplit(text)
    if parts.scheme != "https" or not parts.netloc:
        raise ValueError("search_template_refused")
    if _QUERY_PLACEHOLDER in parts.netloc:
        raise ValueError("search_template_refused")
    if parts.username or parts.password:
        raise ValueError("search_template_refused")
    # The rendered URL must pass the public-https discipline.
    try:
        validate_https_url(text.replace(_QUERY_PLACEHOLDER, "test"))
    except Exception:  # noqa: BLE001 - any refusal fails closed
        raise ValueError("search_template_refused") from None
    return text


def validate_search_query(query: Any) -> str:
    """Return the stripped query or raise PermissionDenied."""
    if not isinstance(query, str):
        raise PermissionDenied("search query must be a string")
    text = query.strip()
    if not text or len(text) > _MAX_QUERY_CHARS:
        raise PermissionDenied("search query is empty or too long")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise PermissionDenied("search query has control characters")
    return text


def query_digest(query: str) -> str:
    """Metadata-only audit key for a query; never the query itself."""
    return hashlib.sha256(query.encode("utf-8")).hexdigest()[:16]


def _clean_text(value: str) -> str:
    text = html.unescape(value)
    return re.sub(r"\s+", " ", text).strip()


class _LinkParser(HTMLParser):
    """Collect (href, link text) pairs from anchors, in page order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag.lower() != "a":
            return
        href = ""
        for key, value in attrs:
            if key.lower() == "href" and value:
                href = value.strip()
                break
        self._href = href or None
        self._chunks = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._chunks.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            self.links.append((self._href, "".join(self._chunks)))
            self._href = None
            self._chunks = []


def parse_search_links(html_text: str, limit: int = _MAX_RESULTS) -> list[dict[str, str]]:
    """Bounded result extraction: http(s) links only, deduped, capped."""
    parser = _LinkParser()
    try:
        parser.feed(html_text[:_MAX_FETCH_CHARS])
        parser.close()
    except Exception:  # noqa: BLE001 - malformed page yields no results
        return []
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for href, text in parser.links:
        url = href.strip()
        if not url or len(url) > _MAX_RESULT_URL_CHARS:
            continue
        lowered = url.lower()
        if not (lowered.startswith("https://") or lowered.startswith("http://")):
            continue
        if url in seen:
            continue
        seen.add(url)
        title = _clean_text(text)[:_MAX_TITLE_CHARS]
        if not title:
            try:
                title = (urlsplit(url).hostname or url)[:_MAX_TITLE_CHARS]
            except Exception:  # noqa: BLE001
                title = url[:_MAX_TITLE_CHARS]
        out.append({"title": title, "url": url})
        if len(out) >= limit:
            break
    return out


def urllib_fetcher(url: str) -> str:
    """Default fetcher: one stdlib GET, hard size cap, no retry."""
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Jumi/1.0 (owner-configured search)"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
        raw = response.read(_MAX_FETCH_CHARS + 1)
    return raw[:_MAX_FETCH_CHARS].decode("utf-8", errors="replace")


class SearchWebProvider:
    """Fail-closed search over an owner-configured https template.

    fetcher: callable(url) -> page text. None means ``urllib_fetcher``
    at search time, and only when a template is configured; tests
    always inject a fake and never touch the network.
    """

    def __init__(
        self,
        template: str = "",
        fetcher: Callable[[str], str] | None = None,
    ) -> None:
        self._template = ""
        self._fetcher = fetcher
        self._cache: dict[str, str] = {}
        self._audit: list[dict[str, Any]] = []
        if template:
            try:
                self._template = validate_search_template(template)
            except ValueError:
                self._template = ""

    @property
    def configured(self) -> bool:
        return bool(self._template)

    def configure(self, template: Any) -> tuple[bool, str]:
        """Set the template; a refused template keeps the old config."""
        try:
            clean = validate_search_template(template)
        except ValueError:
            return False, "search_template_refused"
        self._template = clean
        self._cache = {}
        return True, "ok"

    def reset(self) -> None:
        self._template = ""
        self._cache = {}
        self._audit = []

    def status(self) -> dict[str, Any]:
        return {
            "configured": self.configured,
            "template_set": self.configured,
            "fetcher_injected": self._fetcher is not None,
            "envelope": "owner_configured_https_template_only",
        }

    def host(self) -> str:
        """Provider hostname for gateway scope/audit; empty if unset."""
        if not self._template:
            return ""
        try:
            return validate_https_url(
                self._template.replace(_QUERY_PLACEHOLDER, "test")
            )
        except Exception:  # noqa: BLE001 - unconfigured shape fails closed
            return ""

    def build_url(self, query: str) -> str:
        clean_query = validate_search_query(query)
        if not self._template:
            raise PermissionDenied("search provider is not configured")
        url = self._template.replace(
            _QUERY_PLACEHOLDER, urllib.parse.quote_plus(clean_query)
        )
        # Re-validate the exact URL that would be fetched.
        validate_https_url(url)
        return url

    def audit(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._audit]

    def cached(self, query: Any) -> str | None:
        """Last formatted result for a query, without any new fetch."""
        try:
            clean = validate_search_query(query)
        except PermissionDenied:
            return None
        return self._cache.get(query_digest(clean))

    def search(self, query: Any) -> str:
        """Validate, fetch once, format bounded results. Never audits query text."""
        clean_query = validate_search_query(query)
        if not self._template:
            raise PermissionDenied("search provider is not configured")
        url = self.build_url(clean_query)
        host = self.host()
        fetcher = self._fetcher or urllib_fetcher
        try:
            page = fetcher(url)
        except PermissionDenied:
            raise
        except Exception:  # noqa: BLE001 - network fault fails closed
            raise PermissionDenied("search failed") from None
        if not isinstance(page, str):
            raise PermissionDenied("search failed")
        results = parse_search_links(page)
        if results:
            rendered = " | ".join(
                "%s <%s>" % (row["title"], row["url"]) for row in results
            )
            formatted = "%d web result(s) via %s: %s" % (
                len(results), host, rendered)
        else:
            formatted = "0 web results via %s" % host
        digest = query_digest(clean_query)
        self._cache[digest] = formatted
        self._audit.append(
            {"query_sha256": digest, "count": len(results), "host": host}
        )
        return formatted


__all__ = [
    "SearchWebProvider",
    "parse_search_links",
    "query_digest",
    "urllib_fetcher",
    "validate_search_query",
    "validate_search_template",
]
