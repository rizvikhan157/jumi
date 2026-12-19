"""Slice 105: owner-configured opaque relay forwarding for E2E packets.

Original Jumi code, stdlib only. Scope is deliberately narrow: this
module forwards ONE already-encrypted PeerE2E packet
(``peer_e2e.py``) to an owner-configured https endpoint. It adds
no cryptography, no plaintext path, and no server: no cloud relay
is provisioned here. The owner supplies the endpoint (see
MainActivity relay field); until then every send fails closed
``relay_not_configured``.

Trust rules, enforced before any network call:
  * Endpoint: https only, no credentials, bounded length, port any
    (the owner owns their server; unlike the browser tool, a
    non-443 port is their choice). Loopback/private names are NOT
    rejected here - an owner may relay on their own LAN - but the
    scheme/host shape is still validated.
  * Envelope: an exact allowlist of PeerE2E packet keys
    {jumi_e2e, v, alg, msg_id, nonce, ct, peer_pub_fp} with
    jumi_e2e == 1. Any extra key (e.g. a plaintext ``text`` field)
    rejects the whole packet: ``envelope_not_opaque``. The relay
    can therefore carry only opaque ciphertext packets, never
    readable content, by construction.
  * Send: POST JSON {"kind": "jumi_e2e_envelope", "packet": ...}
    via an injectable poster (tests inject a fake; the shipped
    default uses stdlib urllib). A non-200/202 answer or any fault
    fails closed. No packet body is ever logged or audited here.

Jumi Network wording (Copilot reference, 18 Dec): collaboration
stays permission-scoped - pairing/pins/ledger gates in peer_e2e
decide who may encrypt/decrypt; this relay only moves the sealed
packet between already-paired Jumis. No marketplace, SDK or
continuous anything is implied.
"""

from __future__ import annotations

import base64
import json
import urllib.request
from typing import Any, Callable
from urllib.parse import urlsplit

from .peer_e2e import E2E_ALGORITHM, PACKET_VERSION

#: Exact PeerE2E packet key allowlist (peer_e2e.py PACKET_KEYS).
ENVELOPE_KEYS = frozenset(
    {"jumi_e2e", "v", "alg", "msg_id", "nonce", "ct", "peer_pub_fp"}
)
_MAX_ENDPOINT_CHARS = 512
_MAX_CT_CHARS = 65536
_MAX_NONCE_CHARS = 64


def validate_relay_endpoint(endpoint: Any) -> str:
    """Return the stripped endpoint or raise ValueError(fail-closed)."""
    if not isinstance(endpoint, str):
        raise ValueError("relay_endpoint_refused")
    text = endpoint.strip()
    if not text or len(text) > _MAX_ENDPOINT_CHARS:
        raise ValueError("relay_endpoint_refused")
    if any(ord(ch) <= 32 or ord(ch) == 127 for ch in text):
        raise ValueError("relay_endpoint_refused")
    try:
        parts = urlsplit(text)
        _ = parts.port  # raises on malformed port
    except ValueError:
        raise ValueError("relay_endpoint_refused") from None
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError("relay_endpoint_refused")
    if parts.username or parts.password:
        raise ValueError("relay_endpoint_refused")
    return text


def validate_relay_config(endpoint: Any) -> dict[str, Any]:
    """Dry-run validation of an owner relay endpoint (Slice 108).

    Reports shape validity only: it configures nothing, stores
    nothing and makes no network call, so a settings surface can
    preview an endpoint before the owner saves it. The transport
    itself stays fail-closed until ``configure`` succeeds.
    """
    try:
        validate_relay_endpoint(endpoint)
    except ValueError:
        return {"ok": False, "valid": False, "configured": False,
                "reason": "relay_endpoint_refused"}
    return {"ok": True, "valid": True, "configured": False, "reason": "ok"}


def validate_opaque_envelope(packet: Any) -> dict[str, Any]:
    """Return a clean packet dict or raise ValueError.

    Allowlist-only: unknown keys, wrong version/algorithm marker,
    non-base64 ciphertext/nonce, or unbounded fields all refuse.
    """
    if not isinstance(packet, dict):
        raise ValueError("envelope_not_opaque")
    if set(packet.keys()) != ENVELOPE_KEYS:
        raise ValueError("envelope_not_opaque")
    if packet.get("jumi_e2e") != 1:
        raise ValueError("envelope_not_opaque")
    if packet.get("v") != PACKET_VERSION or packet.get("alg") != E2E_ALGORITHM:
        raise ValueError("envelope_not_opaque")
    msg_id = packet.get("msg_id")
    if not isinstance(msg_id, str) or not msg_id.strip() or len(msg_id) > 128:
        raise ValueError("envelope_not_opaque")
    for field, cap in (("nonce", _MAX_NONCE_CHARS), ("ct", _MAX_CT_CHARS)):
        value = packet.get(field)
        if not isinstance(value, str) or not value or len(value) > cap:
            raise ValueError("envelope_not_opaque")
        try:
            base64.b64decode(value, validate=True)
        except Exception:  # noqa: BLE001 - non-base64 is not opaque ct
            raise ValueError("envelope_not_opaque") from None
    fp = packet.get("peer_pub_fp")
    if not isinstance(fp, str) or not fp.strip() or len(fp) > 128:
        raise ValueError("envelope_not_opaque")
    return dict(packet)


def urllib_poster(endpoint: str, payload: dict[str, Any]) -> int:
    """Default poster: stdlib POST, returns HTTP status. No retry."""
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "JumiRelay/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
        return int(getattr(response, "status", 0) or 0)


class RelayTransport:
    """Fail-closed opaque forwarder over an owner endpoint.

    poster: callable(endpoint, payload) -> int status. None means
    "use urllib_poster at send time" only when an endpoint is set;
    tests always inject a fake and never touch the network.
    """

    def __init__(
        self,
        endpoint: str = "",
        poster: Callable[[str, dict[str, Any]], int] | None = None,
    ) -> None:
        self._endpoint = ""
        self._poster = poster
        if endpoint:
            try:
                self._endpoint = validate_relay_endpoint(endpoint)
            except ValueError:
                self._endpoint = ""

    def configure(self, endpoint: Any) -> tuple[bool, str]:
        try:
            self._endpoint = validate_relay_endpoint(endpoint)
        except ValueError:
            return False, "relay_endpoint_refused"
        return True, "ok"

    def status(self) -> dict[str, Any]:
        return {
            "configured": bool(self._endpoint),
            "endpoint_set": bool(self._endpoint),
            # Payload shape only; the endpoint value itself is the
            # owner's own config, echoed by the host panel if shown.
            "poster_configured": self._poster is not None,
            "envelope": "jumi_e2e_opaque_only",
        }

    def send_envelope(self, packet: Any) -> tuple[bool, str]:
        """Validate then forward one opaque packet. Never logs body."""
        if not self._endpoint:
            return False, "relay_not_configured"
        try:
            clean = validate_opaque_envelope(packet)
        except ValueError:
            return False, "envelope_not_opaque"
        poster = self._poster or urllib_poster
        try:
            status = poster(self._endpoint, {"kind": "jumi_e2e_envelope", "packet": clean})
        except Exception:  # noqa: BLE001 - network fault fails closed
            return False, "relay_send_failed"
        if status in (200, 202):
            return True, "ok"
        return False, "relay_send_failed"


__all__ = [
    "ENVELOPE_KEYS",
    "RelayTransport",
    "urllib_poster",
    "validate_opaque_envelope",
    "validate_relay_config",
    "validate_relay_endpoint",
]
