"""Slice 95: QR/link pairing payload for the pinned/local pairing model.

Owner order (Slice 95): "Complete QR/link pairing only within the
pinned/local model if phone-fit. Do NOT build a cloud relay."

This module is the *link* half of the existing manual handoff. The
pairing book (``pairing.py``) already produces signed envelopes as
canonical JSON text; this module wraps that text in a single
``jumi://pair?e=<base64url>`` link so a QR code or a pasted link can
carry it. It adds NO transport, NO socket, NO relay, NO account and
NO server: the link is handed over by the person (QR display, copy,
file), exactly like the raw envelope text.

Bounds enforced here:

  * The link carries ONLY the envelope text. It never carries a
    secret, a nonce, a key or a pairing id outside the envelope.
  * Decoding is strict: scheme must be ``jumi://pair``, exactly one
    query parameter ``e``, base64url without padding, and the decoded
    bytes must be valid UTF-8 JSON that ``PairingBook.parse_envelope``
    accepts. Anything else fails closed with a fixed token.
  * A link is never labelled encrypted. ``link_kind`` is always
    ``"plain_handoff"`` - the envelope is signed (HMAC) but the link
    itself is not encrypted, and the label says so. Peer E2E remains
    the separate configured+pinned path (``peer_e2e.py``); plain sync
    stays ``e2e:0`` (Slice 90).
  * Size cap: the encoded link is bounded (``MAX_LINK_CHARS``) so a
    hostile paste cannot exhaust memory.

No device/Pixel/two-phone claim is made or implied.
"""

from __future__ import annotations

import base64
from typing import Any

from .pairing import PairingBook

SCHEME = "jumi://pair"
PARAM = "e"
MAX_LINK_CHARS = 8192
LINK_KIND = "plain_handoff"


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(text: str) -> bytes | None:
    if not isinstance(text, str) or not text:
        return None
    if any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for c in text):
        return None
    pad = "=" * (-len(text) % 4)
    try:
        return base64.urlsafe_b64decode(text + pad)
    except Exception:  # noqa: BLE001 - malformed fails closed
        return None


def encode_pairing_link(envelope_text: Any) -> tuple[str | None, str]:
    """Wrap one envelope text in a ``jumi://pair?e=...`` link.

    Returns ``(link, "ok")`` or ``(None, reason)``. The envelope text
    must be a non-empty string; it is not parsed here (the pairing
    book owns envelope validation).
    """
    if not isinstance(envelope_text, str) or not envelope_text.strip():
        return None, "empty_envelope"
    raw = envelope_text.encode("utf-8")
    link = f"{SCHEME}?{PARAM}={_b64url_encode(raw)}"
    if len(link) > MAX_LINK_CHARS:
        return None, "link_too_long"
    return link, "ok"


def decode_pairing_link(link: Any) -> tuple[str | None, str]:
    """Extract the envelope text from a pairing link, strictly.

    Returns ``(envelope_text, "ok")`` or ``(None, reason)``. Never
    returns a secret: the link only ever carried the envelope text.
    """
    if not isinstance(link, str):
        return None, "bad_link"
    text = link.strip()
    if not text or len(text) > MAX_LINK_CHARS:
        return None, "bad_link"
    if not text.startswith(SCHEME + "?"):
        return None, "bad_scheme"
    query = text[len(SCHEME) + 1:]
    if "&" in query or "?" in query or "#" in query:
        return None, "bad_link"
    key, sep, value = query.partition("=")
    if not sep or key != PARAM or not value:
        return None, "bad_link"
    raw = _b64url_decode(value)
    if raw is None:
        return None, "bad_encoding"
    try:
        envelope_text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, "bad_encoding"
    # Fix vs the external proposal: a plain JSON object is not a
    # pairing envelope. Only text that PairingBook.parse_envelope
    # accepts (exact envelope fields, version, kind, typed ids/seq/
    # epochs, dict body) may pass; anything else is bad_envelope.
    _parsed, parse_reason = PairingBook.parse_envelope(envelope_text)
    if parse_reason != "ok" or _parsed is None:
        return None, "bad_envelope"
    return envelope_text, "ok"


def validate_pairing_link(
    link: Any, book: Any = None
) -> tuple[str | None, str]:
    """Decode AND validate the envelope behind a pairing link (Slice 96).

    Builds on the adapted Slice 95 decoder, which already requires
    ``PairingBook.parse_envelope``. This validator re-checks the full
    pairing-envelope shape (``bad_envelope``) and, when a book is
    supplied, the envelope HMAC signature against that book
    (``bad_signature``; a fault in the check fails closed).

    Honest caveat: without a book only the envelope *shape* is
    checked - signature-verified must never be claimed in that case.
    The full transport check remains ``PairingBook.verify_envelope``
    downstream (known pairing, peer/recipient, expiry, signature,
    replay, sequence). The link stays plain_handoff, encrypted=False,
    e2e=0: a signed envelope in a link is never labelled encrypted.
    No network, no relay, no key material here.
    """
    text, reason = decode_pairing_link(link)
    if text is None:
        return None, reason
    envelope, _parse_reason = PairingBook.parse_envelope(text)
    if envelope is None:
        return None, "bad_envelope"
    if book is not None:
        try:
            signed = bool(book.verify_signed_signature(envelope))
        except Exception:  # noqa: BLE001 - fault fails closed
            signed = False
        if not signed:
            return None, "bad_signature"
    return text, "ok"


def link_descriptor(link: Any) -> dict[str, Any]:
    """Content-free descriptor for the host (never echoes the link)."""
    ok = isinstance(link, str) and link.startswith(SCHEME + "?")
    return {
        "ok": bool(ok),
        "kind": LINK_KIND,
        "encrypted": False,
        "e2e": 0,
        "scheme": SCHEME,
        "max_chars": MAX_LINK_CHARS,
    }


__all__ = [
    "LINK_KIND",
    "MAX_LINK_CHARS",
    "SCHEME",
    "decode_pairing_link",
    "encode_pairing_link",
    "link_descriptor",
    "validate_pairing_link",
]
