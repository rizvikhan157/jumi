"""AI SEO / AEO / GEO audit skill (owner item #1).

Original Jumi code, stdlib only. Audits one public https page the user
names (or HTML the host supplies) and produces an evidence-based report
plus a prioritised fix list: title/meta/headings, canonical + robots,
OpenGraph, JSON-LD structured data, FAQ/AEO signals, local/geo signals,
link and image-alt hygiene, keyword presence where the user supplied
keywords.

Honest bounds, enforced in code:

  * Observed vs unverifiable stay separate. Ranking position on Google,
    citation by ChatGPT/Gemini or any AI search, traffic, backlinks and
    index status are NEVER claimed: they are listed under
    ``unverifiable_without_provider`` and the audit fails closed to
    "not checked" for them. The numeric ``page_quality_score`` measures
    only the observed page signals; it is not a ranking prediction.
  * Fetch is https-only through the same public-URL discipline as the
    browser opener (``tools.validate_https_url``), one GET, a hard size
    cap and timeout, no retry, no credentials. Any fault raises
    PermissionDenied; nothing is invented.
  * Every audit appends a metadata-only record (host, URL digest, byte
    count, score, finding counts) - never page content beyond the
    short observed values the report itself contains.
"""

from __future__ import annotations

import hashlib
import html as _html
import json
import re
from html.parser import HTMLParser
from typing import Any, Callable
from urllib.parse import urlsplit

from .security import PermissionDenied
from .tools import open_validated_https, validate_https_url

_MAX_FETCH_BYTES = 512 * 1024
_MAX_HTML_CHARS = 512 * 1024
_MAX_KEYWORDS = 8
_MAX_FINDINGS = 40

#: Claims this audit deliberately never makes without a live provider.
UNVERIFIABLE = (
    "google_ranking_position",
    "ai_search_citation_chatgpt_gemini",
    "organic_traffic_volume",
    "backlink_profile",
    "search_index_status",
)

_SEVERITY_DEDUCT = {"critical": 15, "major": 8, "minor": 3, "info": 0}


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(value or "")).strip()


def url_digest(url: str) -> str:
    """Metadata-only audit key for a URL; never the URL query/fragment."""
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]


def _validate_keywords(keywords: Any) -> tuple[str, ...]:
    if keywords is None:
        return ()
    if isinstance(keywords, str):
        raw = re.split(r"[,;]", keywords)
    elif isinstance(keywords, (list, tuple)):
        raw = list(keywords)
    else:
        raise PermissionDenied("keywords must be text or a list")
    out: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            raise PermissionDenied("keywords must be strings")
        clean = item.strip().lower()
        if clean and clean not in out:
            out.append(clean)
    if len(out) > _MAX_KEYWORDS:
        raise PermissionDenied("too many keywords")
    return tuple(out)


class _PageParser(HTMLParser):
    """One-pass observed-signal extraction. Never executes page code."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self._in_title = False
        self.metas: dict[str, str] = {}
        self.headings: list[tuple[int, str]] = []
        self._heading_level: int | None = None
        self._heading_parts: list[str] = []
        self.canonical = ""
        self.lang = ""
        self.charset = ""
        self.viewport = False
        self.links: list[dict[str, str]] = []
        self._link_href: str | None = None
        self._link_parts: list[str] = []
        self.images_missing_alt = 0
        self.images_total = 0
        self.jsonld_blocks: list[str] = []
        self._in_jsonld = False
        self._jsonld_parts: list[str] = []
        self._skip_depth = 0
        self.text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        ad = {k.lower(): (v or "") for k, v in attrs}
        tag = tag.lower()
        if tag == "html":
            self.lang = (ad.get("lang") or "").strip()
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = (ad.get("name") or ad.get("property") or "").strip().lower()
            content = ad.get("content") or ""
            if name and name not in self.metas:
                self.metas[name] = content.strip()
            if (ad.get("charset") or "").strip():
                self.charset = ad["charset"].strip()
            if name == "viewport" and content.strip():
                self.viewport = True
        elif tag == "link":
            if "canonical" in (ad.get("rel") or "").lower().split():
                self.canonical = (ad.get("href") or "").strip()
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading_level = int(tag[1])
            self._heading_parts = []
        elif tag == "a":
            self._link_href = (ad.get("href") or "").strip()
            self._link_parts = []
        elif tag == "img":
            self.images_total += 1
            if not (ad.get("alt") or "").strip():
                self.images_missing_alt += 1
        elif tag == "script":
            if (ad.get("type") or "").strip().lower() == "application/ld+json":
                self._in_jsonld = True
                self._jsonld_parts = []
            else:
                self._skip_depth += 1
        elif tag == "style":
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._heading_level:
            self.headings.append((self._heading_level, _clean("".join(self._heading_parts))))
            self._heading_level = None
            self._heading_parts = []
        elif tag == "a" and self._link_href is not None:
            self.links.append({"href": self._link_href, "text": _clean("".join(self._link_parts))})
            self._link_href = None
            self._link_parts = []
        elif tag == "script":
            if self._in_jsonld:
                self.jsonld_blocks.append("".join(self._jsonld_parts))
                self._in_jsonld = False
                self._jsonld_parts = []
            elif self._skip_depth:
                self._skip_depth -= 1
        elif tag == "style" and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        if self._heading_level is not None:
            self._heading_parts.append(data)
        if self._link_href is not None:
            self._link_parts.append(data)
        if self._in_jsonld:
            self._jsonld_parts.append(data)
        elif not self._skip_depth and not self._in_title:
            self.text_parts.append(data)


def _jsonld_types(blocks: list[str]) -> tuple[list[str], int]:
    """(@type values, invalid block count). Validation only."""
    types: list[str] = []
    invalid = 0

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            t = node.get("@type")
            if isinstance(t, str) and t.strip():
                types.append(t.strip())
            elif isinstance(t, list):
                types.extend(x.strip() for x in t if isinstance(x, str) and x.strip())
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for item in node:
                visit(item)

    for block in blocks:
        try:
            visit(json.loads(block))
        except Exception:  # noqa: BLE001 - malformed JSON-LD is a finding
            invalid += 1
    return types, invalid


def audit_html_text(
    html_text: Any,
    *,
    url: str = "",
    keywords: Any = None,
) -> dict[str, Any]:
    """Audit supplied HTML. Pure local analysis; no network."""
    if not isinstance(html_text, str) or not html_text.strip():
        raise PermissionDenied("page HTML is empty")
    if len(html_text) > _MAX_HTML_CHARS:
        raise PermissionDenied("page HTML too large to audit")
    clean_keywords = _validate_keywords(keywords)
    host = ""
    if url:
        try:
            host = validate_https_url(url)
        except PermissionDenied:
            raise
        except Exception:  # noqa: BLE001
            raise PermissionDenied("url is not an allowed https link") from None

    parser = _PageParser()
    try:
        parser.feed(html_text[:_MAX_HTML_CHARS])
        parser.close()
    except Exception as exc:  # noqa: BLE001 - unparseable page fails closed
        raise PermissionDenied("page could not be parsed") from exc

    title = _clean("".join(parser.title_parts))
    meta_desc = parser.metas.get("description", "")
    robots = parser.metas.get("robots", "").lower()
    h1s = [text for level, text in parser.headings if level == 1]
    questions = sum(1 for _, text in parser.headings if text.endswith("?"))
    body_text = _clean(" ".join(parser.text_parts))
    words = [w for w in re.split(r"\s+", body_text) if w]
    ld_types, ld_invalid = _jsonld_types(parser.jsonld_blocks)
    internal_links = 0
    external_links = 0
    tel_links = 0
    empty_anchor = 0
    for link in parser.links:
        href = link["href"]
        if href.startswith("tel:"):
            tel_links += 1
        elif href.startswith(("http://", "https://")):
            try:
                link_host = urlsplit(href).hostname or ""
            except Exception:  # noqa: BLE001
                link_host = ""
            if host and link_host == host:
                internal_links += 1
            elif link_host:
                external_links += 1
        elif href.startswith("/"):
            internal_links += 1
        if not link["text"]:
            empty_anchor += 1

    findings: list[dict[str, str]] = []

    def add(severity: str, code: str, fix: str) -> None:
        if len(findings) < _MAX_FINDINGS:
            findings.append({"severity": severity, "code": code, "fix": fix})

    if not title:
        add("critical", "missing_title", "Add one clear <title> (roughly 10-70 characters) naming the page topic.")
    elif not (10 <= len(title) <= 70):
        add("minor", "title_length", "Keep the title between about 10 and 70 characters so it is not cut off in results.")

    if not meta_desc:
        add("major", "missing_meta_description", "Add a meta description (roughly 50-160 characters) summarising the page answer.")
    elif not (50 <= len(meta_desc) <= 160):
        add("minor", "meta_description_length", "Rewrite the meta description to roughly 50-160 characters.")

    if len(h1s) == 0:
        add("major", "missing_h1", "Add exactly one <h1> that states the page's main topic.")
    elif len(h1s) > 1:
        add("minor", "multiple_h1", "Keep one <h1> per page; demote the rest to h2-h3.")

    if not parser.lang:
        add("minor", "missing_lang", "Set lang on <html> (for example bn or en) so Bangla/English text is read correctly.")
    if not parser.charset:
        add("info", "missing_charset", "Declare <meta charset=\"utf-8\"> so Bangla text never renders broken.")
    if not parser.viewport:
        add("major", "missing_viewport", "Add a viewport meta tag so the page is usable on phones.")
    if not parser.canonical:
        add("minor", "missing_canonical", "Add a canonical link to the preferred URL to avoid duplicate-page confusion.")
    if "noindex" in robots:
        add("critical", "robots_noindex", "Remove noindex from meta robots if this page should appear in search results.")

    og = {k: parser.metas.get(k, "") for k in ("og:title", "og:description", "og:image")}
    if not any(og.values()):
        add("minor", "missing_open_graph", "Add OpenGraph title/description/image tags for clean sharing and AI previews.")
    elif not all(og.values()):
        add("info", "partial_open_graph", "Complete the missing OpenGraph fields (title, description, image).")

    if not parser.jsonld_blocks:
        add("major", "missing_structured_data", "Add valid JSON-LD structured data (Article, WebPage, FAQPage or LocalBusiness as fits).")
    else:
        if ld_invalid:
            add("major", "invalid_jsonld", "Fix the JSON-LD block that does not parse as JSON; search/AI systems ignore invalid structured data.")
        if ld_types:
            pass  # recorded below as observed types
    if any(t.lower() == "faqpage" for t in ld_types):
        pass
    elif questions == 0:
        add("minor", "no_faq_or_questions", "For AI search (AEO), add a short FAQ section with real questions as headings and direct answers; FAQPage schema can follow.")
    local_types = [t for t in ld_types if "localbusiness" in t.lower() or t.lower() in ("store", "restaurant", "organization")]
    if not local_types and tel_links == 0:
        add("info", "no_local_geo_signals", "For local/geo search, add LocalBusiness schema, a tel: link, or a visible address when the business is local.")

    if parser.images_total and parser.images_missing_alt:
        add("minor", "images_missing_alt", "Add descriptive alt text to images (%d missing alt)." % parser.images_missing_alt)
    if empty_anchor:
        add("minor", "empty_anchor_text", "Give every link visible anchor text (%d links have none)." % empty_anchor)
    if internal_links == 0 and external_links == 0:
        add("info", "no_outbound_or_internal_links", "Add useful internal links so visitors and crawlers can reach related pages.")
    if len(words) < 120:
        add("minor", "thin_visible_content", "Expand the visible content (about %d words seen); thin pages rarely answer a query fully." % len(words))

    keyword_hits: dict[str, dict[str, bool]] = {}
    hay_title = title.lower()
    hay_h1 = " ".join(h1s).lower()
    hay_meta = meta_desc.lower()
    hay_body = body_text.lower()
    for kw in clean_keywords:
        hits = {
            "title": kw in hay_title,
            "h1": kw in hay_h1,
            "meta_description": kw in hay_meta,
            "body": kw in hay_body,
        }
        keyword_hits[kw] = hits
        if not hits["title"]:
            add("major", "keyword_missing_title:%s" % kw, "Put the focus keyword \"%s\" in the title." % kw)
        if not hits["h1"]:
            add("minor", "keyword_missing_h1:%s" % kw, "Use the focus keyword \"%s\" naturally in the h1 or a nearby heading." % kw)
        if not hits["body"]:
            add("minor", "keyword_missing_body:%s" % kw, "Answer with the focus keyword \"%s\" in the visible body text." % kw)

    score = 100
    for finding in findings:
        score -= _SEVERITY_DEDUCT.get(finding["severity"], 0)
    score = max(0, score)

    order = {"critical": 0, "major": 1, "minor": 2, "info": 3}
    findings_sorted = sorted(findings, key=lambda f: order.get(f["severity"], 4))

    return {
        "url_host": host,
        "title": title[:120],
        "meta_description_present": bool(meta_desc),
        "canonical_present": bool(parser.canonical),
        "lang": parser.lang,
        "h1_count": len(h1s),
        "heading_count": len(parser.headings),
        "question_headings": questions,
        "visible_word_count": len(words),
        "internal_links": internal_links,
        "external_links": external_links,
        "tel_links": tel_links,
        "images_total": parser.images_total,
        "images_missing_alt": parser.images_missing_alt,
        "jsonld_types": sorted(set(ld_types)),
        "jsonld_invalid_blocks": ld_invalid,
        "keyword_hits": keyword_hits,
        "page_quality_score": score,
        "score_meaning": "observed page signals only; not a ranking prediction",
        "findings": findings_sorted,
        "fix_list": [f["fix"] for f in findings_sorted if f["severity"] in ("critical", "major", "minor")],
        "unverifiable_without_provider": list(UNVERIFIABLE),
        "html_bytes": len(html_text.encode("utf-8", errors="ignore")),
    }


def format_report(report: dict[str, Any]) -> str:
    """Bounded spoken/text rendering of one audit report."""
    host = report.get("url_host") or "supplied page"
    lines = [
        "SEO audit for %s: page quality score %d/100 (observed signals only, not a ranking claim)."
        % (host, report.get("page_quality_score", 0))
    ]
    title = report.get("title") or ""
    lines.append("Title: %s" % (title if title else "(missing)"))
    lines.append(
        "Signals: h1=%d, words=%d, internal links=%d, external=%d, images missing alt=%d, JSON-LD=%s."
        % (
            report.get("h1_count", 0),
            report.get("visible_word_count", 0),
            report.get("internal_links", 0),
            report.get("external_links", 0),
            report.get("images_missing_alt", 0),
            ",".join(report.get("jsonld_types") or []) or "none",
        )
    )
    fixes = report.get("fix_list") or []
    if fixes:
        lines.append("Fix first:")
        for fix in fixes[:8]:
            lines.append("- %s" % fix)
    else:
        lines.append("No page-signal fixes found.")
    lines.append(
        "Not checked (needs a live provider): Google ranking position, AI-search citation, traffic, backlinks, index status."
    )
    return "\n".join(lines)[:4000]


def _urllib_fetch(url: str) -> str:
    """Default fetcher: one https GET, hard cap, no retry.

    Goes through ``open_validated_https`` so redirect hops and the
    final URL are re-validated (no http downgrade, private targets,
    embedded credentials or non-standard ports after a bounce).
    """
    with open_validated_https(
        url, headers={"User-Agent": "Jumi-SEO-Audit/1.0"}, timeout=10
    ) as response:
        raw = response.read(_MAX_FETCH_BYTES + 1)
    return raw[:_MAX_FETCH_BYTES].decode("utf-8", errors="replace")


class SeoAuditor:
    """Fail-closed https page auditor over an injectable fetcher.

    fetcher: callable(url) -> page text. None means the stdlib fetcher
    at audit time; tests always inject a fake and never touch network.
    """

    def __init__(self, fetcher: Callable[[str], str] | None = None) -> None:
        self._fetcher = fetcher
        self._cache: dict[str, str] = {}
        self._reports: dict[str, dict[str, Any]] = {}
        self._audit: list[dict[str, Any]] = []

    def status(self) -> dict[str, Any]:
        return {
            "fetcher_injected": self._fetcher is not None,
            "audits_run": len(self._audit),
            "envelope": "public_https_only_fail_closed",
            "ranking_claims": False,
            "unverifiable_without_provider": list(UNVERIFIABLE),
        }

    def audit(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._audit]

    def cached(self, url: Any) -> str | None:
        if not isinstance(url, str):
            return None
        try:
            validate_https_url(url.strip())
        except Exception:  # noqa: BLE001
            return None
        return self._cache.get(url_digest(url.strip()))

    def audit_url_report(self, url: Any, keywords: Any = None) -> dict[str, Any]:
        if not isinstance(url, str):
            raise PermissionDenied("url must be a string")
        clean_url = url.strip()
        host = validate_https_url(clean_url)
        fetcher = self._fetcher or _urllib_fetch
        try:
            page = fetcher(clean_url)
        except PermissionDenied:
            raise
        except Exception:  # noqa: BLE001 - any fetch fault fails closed
            raise PermissionDenied("page fetch failed") from None
        if not isinstance(page, str):
            raise PermissionDenied("page fetch failed")
        report = audit_html_text(page, url=clean_url, keywords=keywords)
        self._record(clean_url, host, report)
        return report

    def audit_url(self, url: Any, keywords: Any = "") -> str:
        """Tool handler shape: validate, fetch once, format, cache."""
        report = self.audit_url_report(url, keywords or None)
        formatted = format_report(report)
        self._cache[url_digest(str(url).strip())] = formatted
        return formatted

    def audit_html(self, html_text: Any, url: Any = "", keywords: Any = "") -> str:
        """Local variant for host-supplied HTML (no fetch)."""
        report = audit_html_text(html_text, url=str(url or ""), keywords=keywords or None)
        host = report.get("url_host") or ""
        self._record(str(url or ""), host, report)
        return format_report(report)

    def _record(self, url: str, host: str, report: dict[str, Any]) -> None:
        digest = url_digest(url) if url else ""
        if url:
            self._cache[digest] = format_report(report)
            self._reports[digest] = report
        critical = sum(1 for f in report["findings"] if f["severity"] == "critical")
        major = sum(1 for f in report["findings"] if f["severity"] == "major")
        self._audit.append(
            {
                "host": host,
                "url_sha256": digest,
                "html_bytes": report["html_bytes"],
                "score": report["page_quality_score"],
                "critical": critical,
                "major": major,
                "findings": len(report["findings"]),
            }
        )


__all__ = [
    "SeoAuditor",
    "UNVERIFIABLE",
    "audit_html_text",
    "format_report",
    "url_digest",
]
