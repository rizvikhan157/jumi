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
  * Auth (relay protocol v3): when a token is configured it is sent
    as "Authorization: Bearer <token>" on POST/GET/DELETE. The
    shipped worker refuses every mailbox op without the matching
    RELAY_TOKEN secret (401/503), so a token-less client against a
    v3 relay fails closed (relay_send_failed / relay_poll_failed /
    relay_ack_failed). The token is never logged, audited or echoed
    in status output (status reports only token_configured).

Jumi Network wording (Copilot reference, 18 Dec): collaboration
stays permission-scoped - pairing/pins/ledger gates in peer_e2e
decide who may encrypt/decrypt; this relay only moves the sealed
packet between already-paired Jumis. No marketplace, SDK or
continuous anything is implied.

Relay receive (poll/ack): the mailbox is keyed by the SENDER
public-key fingerprint. ``peer_pub_fp`` inside a packet is the
sender fingerprint (the receiver checks it against its pinned key
for that sender) and the packet carries no recipient field, so a
receiver polls ``GET ?fp=<sender_fp>`` for each pinned sender and
acks with ``DELETE ?fp=<sender_fp>&msg_id=<id>`` only after a
successful decrypt. Every polled packet is revalidated against
the opaque allowlist and must carry the polled fingerprint.
"""

from __future__ import annotations

import base64
import inspect
import json
import urllib.request
from typing import Any, Callable
from urllib.parse import quote, urlsplit

from .peer_e2e import E2E_ALGORITHM, PACKET_VERSION

#: Exact PeerE2E packet key allowlist (peer_e2e.py PACKET_KEYS).
ENVELOPE_KEYS = frozenset(
    {"jumi_e2e", "v", "alg", "msg_id", "nonce", "ct", "peer_pub_fp"}
)
_MAX_ENDPOINT_CHARS = 512
_MAX_CT_CHARS = 65536
_MAX_NONCE_CHARS = 64
#: Poll bounds: at most this many packets per sync, this many
#: response bytes read before the poll fails closed.
MAX_POLL_PACKETS = 128
_MAX_POLL_RESPONSE_BYTES = 4 * 1024 * 1024
_MAX_FP_CHARS = 128
_MAX_MSG_ID_CHARS = 128
_MAX_TOKEN_CHARS = 512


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


def _clean_relay_token(value: Any) -> str:
    """Return a clean bearer token or raise ValueError (fail-closed).

    Empty stays empty (no token configured). A present token must be
    one whitespace/control-free string within bounds; anything else
    refuses so a pasted secret with stray newlines never travels.
    """
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("relay_token_refused")
    text = value.strip()
    if not text:
        return ""
    if len(text) > _MAX_TOKEN_CHARS:
        raise ValueError("relay_token_refused")
    if any(ord(ch) <= 32 or ord(ch) == 127 for ch in text):
        raise ValueError("relay_token_refused")
    return text


def _call_with_token(fn: Callable[..., Any], args: tuple[Any, ...], token: str) -> Any:
    """Call an injected transport callable, passing token= if supported.

    Shipped defaults (urllib_*) accept token=; test fakes written
    against the older 2/3-arg shape keep working untouched.
    """
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return fn(*args)
    accepts = "token" in params or any(
        par.kind is inspect.Parameter.VAR_KEYWORD for par in params.values()
    )
    if accepts:
        return fn(*args, token=token)
    return fn(*args)


def validate_relay_config(endpoint: Any, token: Any = "") -> dict[str, Any]:
    """Dry-run validation of an owner relay endpoint (Slice 108).

    Reports shape validity only: it configures nothing, stores
    nothing and makes no network call, so a settings surface can
    preview an endpoint (and token shape) before the owner saves
    it. The token value itself is never echoed. The transport
    itself stays fail-closed until ``configure`` succeeds.
    """
    token_set = isinstance(token, str) and bool(token.strip())
    token_valid = True
    if token_set:
        try:
            _clean_relay_token(token)
        except ValueError:
            token_valid = False
    try:
        validate_relay_endpoint(endpoint)
    except ValueError:
        return {"ok": False, "valid": False, "configured": False,
                "reason": "relay_endpoint_refused",
                "token_set": token_set, "token_valid": token_valid}
    return {"ok": True, "valid": True, "configured": False, "reason": "ok",
            "token_set": token_set, "token_valid": token_valid}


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


def urllib_poster(endpoint: str, payload: dict[str, Any], token: str = "") -> int:
    """Default poster: stdlib POST, returns HTTP status. No retry."""
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": "JumiRelay/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(
        endpoint,
        data=body,
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
        return int(getattr(response, "status", 0) or 0)


def _clean_mailbox_fp(value: Any) -> str:
    """Return a clean mailbox fingerprint or raise ValueError."""
    if not isinstance(value, str):
        raise ValueError("bad_fp")
    text = value.strip()
    if not text or len(text) > _MAX_FP_CHARS:
        raise ValueError("bad_fp")
    if any(ch.isspace() or ord(ch) <= 32 or ord(ch) == 127 for ch in text):
        raise ValueError("bad_fp")
    return text


def _clean_msg_id(value: Any) -> str:
    """Return a clean mailbox message id or raise ValueError."""
    if not isinstance(value, str):
        raise ValueError("bad_msg_id")
    text = value.strip()
    if not text or len(text) > _MAX_MSG_ID_CHARS:
        raise ValueError("bad_msg_id")
    if any(ord(ch) <= 32 or ord(ch) == 127 for ch in text):
        raise ValueError("bad_msg_id")
    return text


def urllib_fetcher(endpoint: str, fp: str, token: str = "") -> dict[str, Any]:
    """Default poll: stdlib GET ?fp=<sender_fp>, bounded read.

    Returns the parsed JSON dict; any fault raises and the caller
    fails closed. The response size is capped before parsing.
    """
    url = endpoint.rstrip("/") + "/?fp=" + quote(fp, safe="")
    headers = {"User-Agent": "JumiRelay/1.0", "Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(
        url,
        headers=headers,
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
        body = response.read(_MAX_POLL_RESPONSE_BYTES + 1)
    if len(body) > _MAX_POLL_RESPONSE_BYTES:
        raise ValueError("relay_poll_too_large")
    payload = json.loads(body.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("relay_poll_failed")
    return payload


def urllib_deleter(endpoint: str, fp: str, msg_id: str, token: str = "") -> int:
    """Default ack: stdlib DELETE ?fp=<sender_fp>&msg_id=<id>."""
    url = (
        endpoint.rstrip("/")
        + "/?fp=" + quote(fp, safe="")
        + "&msg_id=" + quote(msg_id, safe="")
    )
    headers = {"User-Agent": "JumiRelay/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(
        url,
        headers=headers,
        method="DELETE",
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
        fetcher: Callable[[str, str], dict[str, Any]] | None = None,
        deleter: Callable[[str, str, str], int] | None = None,
        token: str = "",
    ) -> None:
        self._endpoint = ""
        self._poster = poster
        self._fetcher = fetcher
        self._deleter = deleter
        self._token = ""
        if token:
            try:
                self._token = _clean_relay_token(token)
            except ValueError:  # noqa: BLE001 - bad token = no token (worker refuses)
                self._token = ""
        if endpoint:
            try:
                self._endpoint = validate_relay_endpoint(endpoint)
            except ValueError:
                self._endpoint = ""

    def configure(self, endpoint: Any, token: Any = None) -> tuple[bool, str]:
        """Set endpoint; token=None keeps the current token, "" clears it.

        Both halves validate before either is applied, so a refused
        reconfigure keeps the working endpoint+token pair intact.
        """
        try:
            clean_endpoint = validate_relay_endpoint(endpoint)
        except ValueError:
            return False, "relay_endpoint_refused"
        clean_token = self._token
        if token is not None:
            try:
                clean_token = _clean_relay_token(token)
            except ValueError:
                return False, "relay_token_refused"
        self._endpoint = clean_endpoint
        self._token = clean_token
        return True, "ok"

    def status(self) -> dict[str, Any]:
        return {
            "configured": bool(self._endpoint),
            "endpoint_set": bool(self._endpoint),
            # Payload shape only; the endpoint value itself is the
            # owner's own config, echoed by the host panel if shown.
            "poster_configured": self._poster is not None,
            "envelope": "jumi_e2e_opaque_only",
            # Receive is protocol-supported whenever an endpoint is
            # set; storage durability is the Worker's own mode and
            # is never claimed from here.
            "receive_supported": True,
            "mailbox_key": "sender_fingerprint",
            "poll_configured": bool(self._endpoint),
            # Token presence only - the value never leaves the transport.
            "token_configured": bool(self._token),
            "auth": "bearer_token" if self._token else "none",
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
            status = _call_with_token(
                poster,
                (self._endpoint, {"kind": "jumi_e2e_envelope", "packet": clean}),
                self._token,
            )
        except Exception:  # noqa: BLE001 - network fault fails closed
            return False, "relay_send_failed"
        if status in (200, 202):
            return True, "ok"
        return False, "relay_send_failed"

    def poll_envelopes(self, fp: Any) -> tuple[list[dict[str, Any]], str]:
        """Fetch packets addressed under one SENDER fingerprint.

        Returns (packets, "ok") only when every returned packet
        passes the opaque allowlist AND carries the polled
        fingerprint; any other shape fails the whole poll closed
        with an empty list. Packet bodies are never logged here.
        """
        if not self._endpoint:
            return [], "relay_not_configured"
        try:
            clean_fp = _clean_mailbox_fp(fp)
        except ValueError:
            return [], "bad_fp"
        fetcher = self._fetcher or urllib_fetcher
        try:
            payload = _call_with_token(
                fetcher, (self._endpoint, clean_fp), self._token
            )
        except Exception:  # noqa: BLE001 - network/parse fault fails closed
            return [], "relay_poll_failed"
        if not isinstance(payload, dict):
            return [], "relay_poll_failed"
        if payload.get("ok") is not True:
            reason = payload.get("reason")
            if reason == "storage_not_configured":
                return [], "storage_not_configured"
            if reason == "relay_token_not_configured":
                return [], "relay_token_not_configured"
            if reason == "unauthorized":
                return [], "relay_unauthorized"
            return [], "relay_poll_failed"
        packets = payload.get("packets")
        if not isinstance(packets, list) or len(packets) > MAX_POLL_PACKETS:
            return [], "relay_poll_failed"
        clean: list[dict[str, Any]] = []
        for packet in packets:
            try:
                validated = validate_opaque_envelope(packet)
            except ValueError:
                return [], "envelope_not_opaque"
            if validated.get("peer_pub_fp") != clean_fp:
                return [], "envelope_not_opaque"
            clean.append(validated)
        return clean, "ok"

    def ack_envelope(self, fp: Any, msg_id: Any) -> tuple[bool, str]:
        """Delete one packet from a sender mailbox after decrypt.

        Hosts must call this only for packets that already passed
        the shipped PeerE2E decrypt path; this transport only
        removes the opaque mailbox entry and never logs bodies.
        """
        if not self._endpoint:
            return False, "relay_not_configured"
        try:
            clean_fp = _clean_mailbox_fp(fp)
            clean_msg = _clean_msg_id(msg_id)
        except ValueError:
            return False, "bad_ack_request"
        deleter = self._deleter or urllib_deleter
        try:
            status = _call_with_token(
                deleter, (self._endpoint, clean_fp, clean_msg), self._token
            )
        except Exception:  # noqa: BLE001 - network fault fails closed
            return False, "relay_ack_failed"
        if status == 200:
            return True, "ok"
        return False, "relay_ack_failed"


__all__ = [
    "ENVELOPE_KEYS",
    "MAX_POLL_PACKETS",
    "RelayTransport",
    "urllib_deleter",
    "urllib_fetcher",
    "urllib_poster",
    "validate_opaque_envelope",
    "validate_relay_config",
    "validate_relay_endpoint",
]
