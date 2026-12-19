"""QR E2E invite link: scan-to-pin bootstrap for peer E2E (slice 135).

Owner order: "jumi network e2e kore kora jbe qr link diye kaj korte
parbe" - a QR link should be able to set up the encrypted peer
channel, instead of typing a peer id + public key by hand.

What this module does (and only this):
  * ``make_invite_link(book)`` wraps one PeerE2EBook's *public*
    identity (jumi id + X25519 public key + fingerprint) in a single
    ``jumi://pair-e2e?i=<base64url>`` link, small enough for the
    phone QR encoder (payload is ~200 chars, QR cap is 1800).
  * ``decode_invite_link(link)`` strictly validates that payload:
    exact scheme, exactly one ``i`` parameter, base64url without
    padding, UTF-8 JSON with exactly the four invite fields, a
    32-byte public key whose sha256 fingerprint prefix matches the
    payload fingerprint. Anything else fails closed.
  * ``accept_invite_link(book, link)`` pins the invite's public key
    through the existing ``PeerE2EBook.register_peer`` rules
    (first pin wins; a changed key for an already-pinned peer is
    rejected as ``peer_key_changed`` until revoked) and returns the
    acceptor's own invite link as the reply, so the first phone can
    scan/copy it back and pin the second phone the same way.

Honesty bounds, preserved from slices 69/90/95:
  * The link carries ONLY public material (jumi id, public key,
    fingerprint). It never carries a private key, a session key, a
    pairing secret or sync content, and it is never labelled
    encrypted: ``link_encrypted`` is False. E2E confidentiality
    applies to the peer packets that flow AFTER both sides pin.
  * Accepting a QR invite pins a key and nothing else. It creates
    no ledger grant, no pairing and no sync permission by itself;
    encrypt/decrypt still require the existing ``can_collaborate``
    grants (slice 69), and the signed pairing/shared-project gates
    (slices 48/49/58) still run downstream.
  * Trust-on-first-use is the visual QR channel itself: the person
    scans the other phone's screen, so a substituted key needs
    control of that screen. A QR pasted from an untrusted source
    pins whatever key it carries (TOFU) - the fingerprint in the
    reply/status is what the owner compares out of band.
  * No transport, socket, relay or account is added here. The link
    travels by QR display/scan, copy or file, exactly like the
    plain pairing link; LAN/relay transport stays as shipped.

No device/Pixel/two-phone claim is made or implied.
"""

from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

SCHEME = "jumi://pair-e2e"
PARAM = "i"
MAX_LINK_CHARS = 8192
LINK_KIND = "e2e_invite_handoff"
INVITE_VERSION = 1
_MAX_JUMI_CHARS = 128

_PAYLOAD_FIELDS = frozenset({"v", "jumi", "pub", "fp"})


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


def _clean_jumi(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    text = value.strip()
    if not text or len(text) > _MAX_JUMI_CHARS:
        return ""
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in text):
        return ""
    return text


def _fingerprint(public_raw: bytes) -> str:
    return hashlib.sha256(public_raw).hexdigest()[:16]


def _public_raw(public_key_b64: Any) -> bytes:
    if not isinstance(public_key_b64, str):
        return b""
    try:
        raw = base64.b64decode(public_key_b64.strip(), validate=True)
    except Exception:  # noqa: BLE001 - malformed fails closed
        return b""
    return raw if len(raw) == 32 else b""


def make_invite_link(book: Any) -> tuple[str | None, str]:
    """Wrap a book's PUBLIC identity in a ``jumi://pair-e2e`` link.

    Returns ``(link, "ok")`` or ``(None, reason)``. Fails closed when
    the book is missing/unavailable or carries no usable public key.
    Never exposes private material: only ``public_key_b64()`` (the
    shareable public key) is read.
    """
    if book is None:
        return None, "no_peer_e2e_book"
    try:
        available = bool(book.available())
        jumi = _clean_jumi(getattr(book, "local_jumi", ""))
        public_b64 = str(book.public_key_b64() or "")
        fingerprint = str(book.local_fingerprint() or "")
    except Exception:  # noqa: BLE001 - a faulty book fails closed
        return None, "e2e_unavailable"
    if not available:
        return None, "e2e_unavailable"
    if not jumi:
        return None, "bad_local_jumi"
    raw = _public_raw(public_b64)
    if not raw:
        return None, "bad_peer_key"
    if not fingerprint or fingerprint != _fingerprint(raw):
        return None, "bad_fingerprint"
    payload = {"v": INVITE_VERSION, "jumi": jumi, "pub": public_b64, "fp": fingerprint}
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    link = f"{SCHEME}?{PARAM}={_b64url_encode(body)}"
    if len(link) > MAX_LINK_CHARS:
        return None, "link_too_long"
    return link, "ok"


def decode_invite_link(link: Any) -> tuple[dict[str, Any] | None, str]:
    """Strictly decode one E2E invite link. Never returns secrets.

    The payload carries only public material by construction, and
    anything outside the exact shape (extra/missing fields, wrong
    version, non-32-byte key, fingerprint mismatch, whitespace in
    the jumi id) fails closed with a fixed token.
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
        payload = json.loads(raw.decode("utf-8"))
    except Exception:  # noqa: BLE001 - malformed fails closed
        return None, "bad_encoding"
    if not isinstance(payload, dict) or set(payload.keys()) != _PAYLOAD_FIELDS:
        return None, "bad_invite"
    if payload.get("v") != INVITE_VERSION:
        return None, "bad_invite"
    jumi = _clean_jumi(payload.get("jumi"))
    if not jumi or payload.get("jumi") != jumi:
        return None, "bad_invite"
    public_raw = _public_raw(payload.get("pub"))
    if not public_raw:
        return None, "bad_peer_key"
    fingerprint = payload.get("fp")
    if not isinstance(fingerprint, str) or fingerprint != _fingerprint(public_raw):
        return None, "bad_fingerprint"
    return {"v": INVITE_VERSION, "jumi": jumi, "pub": payload["pub"], "fp": fingerprint}, "ok"


def accept_invite_link(book: Any, link: Any) -> tuple[str | None, str, str, str]:
    """Pin the invite sender's PUBLIC key on ``book``; return reply link.

    Returns ``(reply_link, reason, peer_jumi, peer_fingerprint)``.
    On success ``reply_link`` is the acceptor's own invite link (the
    first phone scans/copies it back to pin the acceptor). Pinning
    itself is delegated to ``PeerE2EBook.register_peer`` so the
    first-pin-wins / ``peer_key_changed`` rules are the shipped ones.
    This creates no grant and enables no sync by itself.
    """
    if book is None:
        return None, "no_peer_e2e_book", "", ""
    payload, reason = decode_invite_link(link)
    if payload is None:
        return None, reason, "", ""
    try:
        ok, pin_reason = book.register_peer(payload["jumi"], payload["pub"])
    except Exception:  # noqa: BLE001 - a faulty book fails closed
        return None, "failed", "", ""
    if not ok:
        return None, str(pin_reason or "failed"), "", ""
    reply_link, make_reason = make_invite_link(book)
    if reply_link is None:
        # The pin landed but we cannot hand back a reply invite.
        # Report the pin honestly instead of pretending otherwise.
        return None, f"pinned_reply_failed:{make_reason}", payload["jumi"], payload["fp"]
    return reply_link, "ok", payload["jumi"], payload["fp"]


def invite_descriptor(link: Any) -> dict[str, Any]:
    """Content-free descriptor for the host (never echoes the link)."""
    ok = isinstance(link, str) and link.startswith(SCHEME + "?")
    return {
        "ok": bool(ok),
        "kind": LINK_KIND,
        "link_encrypted": False,
        "e2e_invite": 1 if ok else 0,
        "scheme": SCHEME,
        "max_chars": MAX_LINK_CHARS,
    }


__all__ = [
    "INVITE_VERSION",
    "LINK_KIND",
    "MAX_LINK_CHARS",
    "SCHEME",
    "accept_invite_link",
    "decode_invite_link",
    "invite_descriptor",
    "make_invite_link",
]
