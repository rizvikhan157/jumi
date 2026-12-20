"""Local Hardware Bridge (owner item #9).

Original Jumi code, stdlib only. Lets the user control a smart local
device (for example an Android TV) on the *same Wi-Fi* through the
same gate every other Jumi tool uses:

  typed plan (typed tool args) -> allowlisted permission
  (``hardware.*`` skill permissions + per-tool policy CONFIRM)
  -> confined local execution (paired-device registry only)
  -> postcondition verification (the device's own state is re-read
  and must match the expected effect) -> audit trail.

Hard rules, fail-closed everywhere:

  * A device can only be commanded after the owner explicitly pairs
    it (discovery first, or an owner-supplied LAN control URL, plus
    an explicit confirmation flag in the handler and the policy
    CONFIRM gate in front of the tool). No silent pairing, ever.
  * Addresses must be literal private-LAN IPs over plain http with
    no credentials. Public IPs, hostnames, loopback, redirects and
    https-to-LAN (unverifiable certificates) are refused.
  * Commands are a small allowlist (power/volume/mute/playback).
    Anything else is refused before the transport is touched.
  * A command is only reported done when the device acknowledges
    *and* a fresh state read proves the expected postcondition.
    An acknowledgement alone, or a state that did not change as
    expected, is a refusal - never a fabricated success.
  * No transport configured, device not paired, device revoked, or
    protocol unsupported all refuse. This module never claims a
    real TV was controlled; that needs the owner's real device.

Transport profile (the shipped ``HttpSsdpTransport``): SSDP
discovery (``urn:jumi:device:control:1``) plus a tiny JSON control
endpoint on the device: POST {"command": ..., "value": ...} to the
advertised control URL, GET "<control_url>/state" for state JSON
with any of power/volume/muted/playback/input. Tests inject fake
transports; no test touches the network.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from .security import PermissionDenied

_MAX_DEVICES = 16
_MAX_AUDIT = 500
_MAX_NAME = 80
_MAX_KEY = 128
_MAX_BODY = 16384
_HTTP_TIMEOUT = 5.0
_SSDP_ADDR = ("239.255.255.250", 1900)
_SSDP_ST = "urn:jumi:device:control:1"
_PROTOCOL = "http_json"

#: The only commands the bridge will ever send. Each maps to a
#: postcondition on the device's own re-read state (see
#: ``_postcondition``). Anything outside this set is refused before
#: the transport is touched.
ALLOWED_COMMANDS = frozenset({
    "power_on",
    "power_off",
    "volume_up",
    "volume_down",
    "volume_set",
    "mute_toggle",
    "play",
    "pause",
})

_VALUE_COMMANDS = frozenset({"volume_set"})


def _payload_digest(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _clean_name(value: Any, fallback: str = "") -> str:
    if not isinstance(value, str):
        return fallback
    clean = re.sub(r"\s+", " ", value).strip()
    if len(clean) > _MAX_NAME:
        clean = clean[:_MAX_NAME].strip()
    return clean or fallback


def _clean_key(value: Any) -> str:
    if not isinstance(value, str):
        raise PermissionDenied("device_key must be a string")
    clean = value.strip()
    if not clean or len(clean) > _MAX_KEY:
        raise PermissionDenied("device_key is invalid")
    return clean


def _is_lan_ip(host: Any) -> bool:
    """True only for a literal private-LAN IP the bridge may talk to."""
    if not isinstance(host, str) or not host.strip():
        return False
    try:
        ip = ipaddress.ip_address(host.strip())
    except ValueError:
        return False
    return bool(
        ip.is_private
        and not ip.is_loopback
        and not ip.is_multicast
        and not ip.is_unspecified
        and not ip.is_reserved
    )


def validate_control_url(url: Any) -> tuple[str, str, int]:
    """Validate one LAN control URL; return (normalized, host, port).

    Plain http to a literal private IP only: no credentials, no
    hostnames (nothing to resolve or rebind), no redirects are ever
    followed by the transport. Raises ``PermissionDenied`` otherwise.
    """
    if not isinstance(url, str) or not url.strip():
        raise PermissionDenied("control_url must be a string")
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme != "http":
        raise PermissionDenied("control_url must be plain http on the local network")
    if parsed.username or parsed.password:
        raise PermissionDenied("control_url must not carry credentials")
    host = parsed.hostname or ""
    if not _is_lan_ip(host):
        raise PermissionDenied("control_url host must be a private LAN IP address")
    try:
        port = parsed.port or 80
    except ValueError:
        raise PermissionDenied("control_url port is invalid") from None
    if not (1 <= port <= 65535):
        raise PermissionDenied("control_url port is invalid")
    path = parsed.path or "/"
    netloc = "[%s]:%d" % (host, port) if ":" in host else "%s:%d" % (host, port)
    normalized = urllib.parse.urlunparse(("http", netloc, path, "", parsed.query, ""))
    return normalized, host, port


def _clean_timeout(value: Any) -> float:
    if value is None or value == "":
        return 3.0
    if isinstance(value, bool):
        raise PermissionDenied("timeout_seconds must be a number")
    if isinstance(value, (int, float)):
        seconds = float(value)
    elif isinstance(value, str) and re.fullmatch(r"\d+(\.\d+)?", value.strip()):
        seconds = float(value.strip())
    else:
        raise PermissionDenied("timeout_seconds must be a number")
    if not (1.0 <= seconds <= 10.0):
        raise PermissionDenied("timeout_seconds must be between 1 and 10")
    return seconds


def _clean_value(command: str, value: Any) -> Any:
    """Validate/normalize the optional command value, fail-closed."""
    if command in _VALUE_COMMANDS:
        if isinstance(value, bool):
            raise PermissionDenied("volume_set needs a value 0-100")
        if isinstance(value, str) and value.strip().isdigit():
            value = int(value.strip())
        if not isinstance(value, int) or not (0 <= value <= 100):
            raise PermissionDenied("volume_set needs a value 0-100")
        return value
    if value is not None and value != "":
        raise PermissionDenied("command %s takes no value" % command)
    return None


def _state_power(state: dict[str, Any]) -> str | None:
    raw = state.get("power")
    if isinstance(raw, bool):
        return "on" if raw else "off"
    if isinstance(raw, str) and raw.strip().lower() in ("on", "off"):
        return raw.strip().lower()
    return None


def _state_int(state: dict[str, Any], field: str) -> int | None:
    raw = state.get(field)
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str) and raw.strip().lstrip("-").isdigit():
        return int(raw.strip())
    return None


def _state_bool(state: dict[str, Any], field: str) -> bool | None:
    raw = state.get(field)
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str) and raw.strip().lower() in ("true", "false"):
        return raw.strip().lower() == "true"
    return None


def _postcondition(
    command: str, value: Any, before: dict[str, Any], after: dict[str, Any]
) -> tuple[bool, str]:
    """Expected effect of ``command`` on the device's re-read state."""
    if command == "power_on":
        return (_state_power(after) == "on", "power=on")
    if command == "power_off":
        return (_state_power(after) == "off", "power=off")
    if command == "volume_set":
        observed = _state_int(after, "volume")
        if observed is None:
            return (False, "missing_volume_in_device_state")
        return (observed == value, "volume=%d" % value)
    if command == "volume_up":
        b, a = _state_int(before, "volume"), _state_int(after, "volume")
        if b is None or a is None:
            return (False, "missing_volume_in_device_state")
        return (a > b, "volume %d->%d" % (b, a))
    if command == "volume_down":
        b, a = _state_int(before, "volume"), _state_int(after, "volume")
        if b is None or a is None:
            return (False, "missing_volume_in_device_state")
        return (a < b, "volume %d->%d" % (b, a))
    if command == "mute_toggle":
        b, a = _state_bool(before, "muted"), _state_bool(after, "muted")
        if b is None or a is None:
            return (False, "missing_muted_in_device_state")
        return (a != b, "muted=%s" % a)
    if command == "play":
        observed = str(after.get("playback") or "").strip().lower()
        return (observed == "playing", "playback=playing")
    if command == "pause":
        observed = str(after.get("playback") or "").strip().lower()
        return (observed == "paused", "playback=paused")
    return (False, "unsupported_command")


def format_state(device_key: str, state: dict[str, Any]) -> str:
    power = _state_power(state) or "unknown"
    volume = _state_int(state, "volume")
    muted = _state_bool(state, "muted")
    playback = str(state.get("playback") or "").strip().lower() or "unknown"
    inp = str(state.get("input") or "").strip() or "unknown"
    return (
        "hardware state %s: power=%s volume=%s muted=%s playback=%s input=%s"
        % (
            device_key,
            power,
            "unknown" if volume is None else volume,
            "unknown" if muted is None else muted,
            playback,
            inp[:32],
        )
    )


# ---------------------------------------------------------------------------
# Transport: SSDP discovery + plain-http JSON control on the LAN.
# ---------------------------------------------------------------------------


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse every redirect: a LAN control endpoint that redirects
    is not the device the owner paired (same lesson as the #1/#4
    fetcher fix)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102
        return None


def _parse_ssdp_datagram(data: bytes) -> dict[str, str] | None:
    try:
        text = data.decode("utf-8", errors="strict")
    except (UnicodeDecodeError, ValueError):
        return None
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or "HTTP/" not in lines[0]:
        return None
    headers: dict[str, str] = {}
    for line in lines[1:]:
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        headers[key.strip().lower()] = value.strip()
    return headers


class HttpSsdpTransport:
    """Real LAN transport: SSDP discovery + validated http JSON.

    ``socket_factory`` / ``opener_factory`` are injectable only so
    tests can run without touching a network; production uses real
    UDP sockets and urllib with redirects disabled.
    """

    def __init__(
        self,
        *,
        socket_factory: Callable[..., Any] | None = None,
        opener_factory: Callable[[], Any] | None = None,
        timeout: float = _HTTP_TIMEOUT,
    ) -> None:
        self._socket_factory = socket_factory or (
            lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        )
        self._opener_factory = opener_factory or (
            lambda: urllib.request.build_opener(_NoRedirectHandler())
        )
        self._timeout = timeout

    # -- discovery ------------------------------------------------------
    def discover(self, timeout_seconds: float = 3.0) -> list[dict[str, Any]]:
        sock = self._socket_factory()
        found: dict[str, dict[str, Any]] = {}
        try:
            sock.settimeout(timeout_seconds)
            request = (
                "M-SEARCH * HTTP/1.1\r\n"
                "HOST: 239.255.255.250:1900\r\n"
                'MAN: "ssdp:discover"\r\n'
                "MX: 2\r\n"
                "ST: %s\r\n"
                "\r\n" % _SSDP_ST
            ).encode("utf-8")
            sock.sendto(request, _SSDP_ADDR)
            while len(found) < 32:
                try:
                    data, _addr = sock.recvfrom(65535)
                except (socket.timeout, TimeoutError):
                    break
                headers = _parse_ssdp_datagram(data)
                if not headers:
                    continue
                location = headers.get("location") or ""
                try:
                    normalized, host, port = validate_control_url(location)
                except PermissionDenied:
                    continue  # not a LAN http device: never a candidate
                key = _clean_name(headers.get("usn") or "", "%s:%d" % (host, port))[:_MAX_KEY]
                if not key:
                    key = "%s:%d" % (host, port)
                name = (
                    _clean_name(headers.get("x-jumi-name") or "")
                    or _clean_name(headers.get("server") or "")
                    or host
                )
                found[key] = {
                    "device_key": key,
                    "name": name,
                    "address": host,
                    "control_url": normalized,
                    "protocol": _PROTOCOL,
                }
        finally:
            try:
                sock.close()
            except Exception:  # noqa: BLE001 - close must never mask results
                pass
        return [found[k] for k in sorted(found)]

    # -- command / state --------------------------------------------------
    def _request_json(self, url: str, payload: dict[str, Any] | None) -> dict[str, Any]:
        normalized, _host, _port = validate_control_url(url)
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            normalized,
            data=body,
            method="POST" if body is not None else "GET",
            headers={
                "Content-Type": "application/json",
                "User-Agent": "JumiLocalHardware/1",
            },
        )
        opener = self._opener_factory()
        with opener.open(request, timeout=self._timeout) as response:
            raw = response.read(_MAX_BODY + 1)
        if len(raw) > _MAX_BODY:
            raise ValueError("device response too large")
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("device response is not an object")
        return parsed

    def send(self, device: dict[str, Any], command: str, value: Any) -> dict[str, Any]:
        return self._request_json(
            str(device["control_url"]), {"command": command, "value": value}
        )

    def query_state(self, device: dict[str, Any]) -> dict[str, Any]:
        base = str(device["control_url"]).rstrip("/")
        url = base if base.endswith("/state") else base + "/state"
        return self._request_json(url, None)


# ---------------------------------------------------------------------------
# The bridge: paired-device registry + gated execution + audit.
# ---------------------------------------------------------------------------


def _validate_device_record(record: Any) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise PermissionDenied("hardware device record must be an object")
    key = _clean_key(record.get("device_key"))
    _normalized, host, _port = validate_control_url(record.get("control_url"))
    name = _clean_name(record.get("name"), host)
    enabled = record.get("enabled", True)
    if not isinstance(enabled, bool):
        raise PermissionDenied("hardware device enabled must be true or false")
    paired_at = record.get("paired_at")
    if isinstance(paired_at, bool) or not isinstance(paired_at, (int, float)):
        paired_at = 0.0
    return {
        "device_key": key,
        "name": name,
        "address": host,
        "control_url": _normalized,
        "protocol": _PROTOCOL,
        "enabled": enabled,
        "paired_at": float(paired_at),
    }


class LocalHardwareBridge:
    """Paired LAN devices with fail-closed gated control.

    ``path=None`` keeps the registry in RAM only (honest: status
    reports ``persisted=False``). With a path, every mutation is
    written via tmp-file + os.replace and rolled back in RAM when
    the save fails, so RAM never claims a pairing disk does not
    hold. A corrupt file loads empty but is flagged (``load_error``).
    """

    def __init__(
        self,
        path: Any = None,
        *,
        transport: Any = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._path = Path(str(path)) if path else None
        self._transport = transport
        self._clock = clock or time.time
        self._devices: dict[str, dict[str, Any]] = {}
        self._discovered: dict[str, dict[str, Any]] = {}
        self._audit: list[dict[str, Any]] = []
        self._load_error = ""
        if self._path is not None:
            self._load()

    # -- persistence ------------------------------------------------------
    def _load(self) -> None:
        assert self._path is not None
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("version") != 1:
                raise ValueError("bad version")
            records = data.get("devices") or []
            if not isinstance(records, list) or len(records) > _MAX_DEVICES:
                raise ValueError("bad devices")
            for record in records:
                clean = _validate_device_record(record)
                self._devices[clean["device_key"]] = clean
        except Exception as exc:  # noqa: BLE001 - corrupt store never half-loads
            self._devices = {}
            self._load_error = type(exc).__name__

    def _save(self) -> None:
        if self._path is None:
            return
        payload = {
            "version": 1,
            "devices": [self._devices[k] for k in sorted(self._devices)],
        }
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(
            json.dumps(payload, ensure_ascii=True, sort_keys=True), encoding="utf-8"
        )
        os.replace(tmp, self._path)

    def reload_from_disk(self) -> None:
        """Fresh read (used by verifiers; never trusts stale RAM)."""
        if self._path is None:
            return
        self._devices = {}
        self._load()

    def status(self) -> dict[str, Any]:
        return {
            "persisted": self._path is not None,
            "load_error": self._load_error,
            "transport_configured": self._transport is not None,
            "paired_count": len(self._devices),
            "enabled_count": sum(1 for d in self._devices.values() if d["enabled"]),
            "commands_allowed": sorted(ALLOWED_COMMANDS),
            "envelope": "same_lan_paired_devices_only_fail_closed",
            "real_hardware_verified": False,
        }

    # -- audit --------------------------------------------------------------
    def _record(self, row: dict[str, Any]) -> None:
        row = dict(row)
        row["ts"] = float(self._clock())
        self._audit.append(row)
        if len(self._audit) > _MAX_AUDIT:
            del self._audit[: len(self._audit) - _MAX_AUDIT]

    def audit(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._audit]

    # -- registry reads -------------------------------------------------------
    def list_devices(self) -> list[dict[str, Any]]:
        return [dict(self._devices[k]) for k in sorted(self._devices)]

    def get_device(self, device_key: Any) -> dict[str, Any] | None:
        if not isinstance(device_key, str):
            return None
        record = self._devices.get(device_key.strip())
        return dict(record) if record else None

    def list_text(self) -> str:
        devices = self.list_devices()
        if not devices:
            return "hardware devices: 0 paired"
        parts = [
            "%s (%s) %s enabled=%s"
            % (d["name"], d["device_key"], d["address"], d["enabled"])
            for d in devices
        ]
        return "hardware devices: %d paired: %s" % (len(parts), " | ".join(parts))

    # -- discovery ------------------------------------------------------------
    def discover_text(self, timeout_seconds: Any = None) -> str:
        timeout = _clean_timeout(timeout_seconds)
        if self._transport is None:
            self._record({"action": "discover", "ok": False, "detail": "transport_not_configured"})
            raise PermissionDenied("hardware transport not configured")
        try:
            raw = self._transport.discover(timeout)
        except PermissionDenied:
            raise
        except Exception:  # noqa: BLE001 - any transport fault fails closed
            self._record({"action": "discover", "ok": False, "detail": "discovery_failed"})
            raise PermissionDenied("hardware discovery failed") from None
        candidates: list[dict[str, Any]] = []
        if isinstance(raw, list):
            for item in raw:
                try:
                    clean = _validate_device_record(
                        {
                            "device_key": (item or {}).get("device_key"),
                            "name": (item or {}).get("name"),
                            "control_url": (item or {}).get("control_url"),
                            "enabled": True,
                            "paired_at": 0.0,
                        }
                    )
                except PermissionDenied:
                    continue  # non-LAN or malformed candidate: never offered
                candidates.append(clean)
        self._discovered = {c["device_key"]: c for c in candidates}
        if not candidates:
            payload = "hardware discovery: 0 devices found on this network"
        else:
            parts = [
                "%s [%s] %s" % (c["name"], c["device_key"], c["address"])
                for c in candidates
            ]
            payload = "hardware discovery: %d device(s): %s" % (
                len(parts),
                " | ".join(parts),
            )
        self._record(
            {
                "action": "discover",
                "ok": True,
                "count": len(candidates),
                "payload_sha256": _payload_digest(payload),
            }
        )
        return payload

    # -- pairing ----------------------------------------------------------------
    def pair_text(
        self,
        device_key: Any = None,
        control_url: Any = None,
        name: Any = "",
        user_confirmed: Any = False,
    ) -> str:
        if user_confirmed is not True:
            self._record(
                {"action": "pair", "ok": False, "detail": "confirmation_required"}
            )
            raise PermissionDenied(
                "pairing a hardware device requires explicit user confirmation"
            )
        candidate: dict[str, Any] | None = None
        if device_key is not None and str(device_key).strip():
            key = _clean_key(device_key)
            candidate = self._discovered.get(key)
            if candidate is None:
                raise PermissionDenied(
                    "device not discovered; run hardware discovery first"
                )
            if control_url is not None and str(control_url).strip():
                normalized, _h, _p = validate_control_url(control_url)
                if normalized != candidate["control_url"]:
                    raise PermissionDenied(
                        "control_url does not match the discovered device"
                    )
        elif control_url is not None and str(control_url).strip():
            normalized, host, port = validate_control_url(control_url)
            candidate = {
                "device_key": "%s:%d" % (host, port),
                "name": _clean_name(name, host),
                "address": host,
                "control_url": normalized,
                "protocol": _PROTOCOL,
                "enabled": True,
                "paired_at": float(self._clock()),
            }
        else:
            raise PermissionDenied("pairing needs a discovered device_key or a LAN control_url")
        key = candidate["device_key"]
        existing = self._devices.get(key)
        if existing is not None and existing["enabled"]:
            raise PermissionDenied("hardware device already paired")
        if existing is None and len(self._devices) >= _MAX_DEVICES:
            raise PermissionDenied("paired hardware device cap reached")
        record = dict(candidate)
        record["name"] = _clean_name(name, record["name"])
        record["enabled"] = True
        record["paired_at"] = (
            float(candidate.get("paired_at") or 0.0) or float(self._clock())
        )
        self._devices[key] = record
        try:
            self._save()
        except Exception:  # noqa: BLE001 - RAM must keep matching disk
            if existing is None:
                del self._devices[key]
            else:
                self._devices[key] = existing
            raise PermissionDenied("hardware devices could not be saved") from None
        self._record(
            {"action": "pair", "ok": True, "device_key": key, "detail": "paired"}
        )
        return "hardware device paired: %s (%s)" % (record["name"], key)

    def unpair_text(self, device_key: Any) -> str:
        key = _clean_key(device_key)
        existing = self._devices.get(key)
        if existing is None:
            raise PermissionDenied("paired hardware device not found")
        del self._devices[key]
        try:
            self._save()
        except Exception:  # noqa: BLE001 - RAM must keep matching disk
            self._devices[key] = existing
            raise PermissionDenied("hardware devices could not be saved") from None
        self._discovered.pop(key, None)
        self._record(
            {"action": "unpair", "ok": True, "device_key": key, "detail": "unpaired"}
        )
        return "hardware device unpaired: %s" % key

    def revoke_all(self) -> int:
        """Disable every paired device (hub master revoke). Pairing
        again with explicit confirmation is the only way back."""
        previous = {k: dict(v) for k, v in self._devices.items()}
        count = 0
        for record in self._devices.values():
            if record["enabled"]:
                record["enabled"] = False
                count += 1
        try:
            self._save()
        except Exception:  # noqa: BLE001 - restore RAM to match disk
            self._devices = previous
            raise PermissionDenied("hardware devices could not be saved") from None
        self._record(
            {"action": "revoke_all", "ok": True, "count": count, "detail": "revoked"}
        )
        return count

    # -- gated execution ---------------------------------------------------------
    def _require_device(self, device_key: Any) -> dict[str, Any]:
        key = _clean_key(device_key)
        record = self._devices.get(key)
        if record is None:
            raise PermissionDenied("hardware device not paired")
        if not record["enabled"]:
            raise PermissionDenied("hardware device revoked; pair it again to re-enable")
        return dict(record)

    def _require_transport(
        self, action: str, device_key: str, command: str | None = None, value: Any = None
    ) -> Any:
        if self._transport is None:
            row: dict[str, Any] = {
                "action": action,
                "ok": False,
                "device_key": device_key,
                "detail": "transport_not_configured",
            }
            if command is not None:
                row["command"] = command
                row["value"] = value
            self._record(row)
            raise PermissionDenied("hardware transport not configured")
        return self._transport

    def _query_state(
        self, transport: Any, device: dict[str, Any], action: str
    ) -> dict[str, Any]:
        try:
            state = transport.query_state(device)
        except PermissionDenied:
            raise
        except Exception:  # noqa: BLE001 - unreachable device fails closed
            self._record(
                {
                    "action": action,
                    "ok": False,
                    "device_key": device["device_key"],
                    "detail": "device_state_unavailable",
                }
            )
            raise PermissionDenied("device state unavailable") from None
        if not isinstance(state, dict):
            self._record(
                {
                    "action": action,
                    "ok": False,
                    "device_key": device["device_key"],
                    "detail": "device_state_invalid",
                }
            )
            raise PermissionDenied("device state unavailable")
        return state

    def state_text(self, device_key: Any) -> str:
        device = self._require_device(device_key)
        transport = self._require_transport("state", device["device_key"])
        state = self._query_state(transport, device, "state")
        payload = format_state(device["device_key"], state)
        self._record(
            {
                "action": "state",
                "ok": True,
                "device_key": device["device_key"],
                "payload_sha256": _payload_digest(payload),
            }
        )
        return payload

    def command_text(
        self, device_key: Any, command: Any, value: Any = None
    ) -> str:
        device = self._require_device(device_key)
        key = device["device_key"]
        clean_command = str(command or "").strip().lower()
        if clean_command not in ALLOWED_COMMANDS:
            self._record(
                {
                    "action": "command",
                    "ok": False,
                    "device_key": key,
                    "command": clean_command[:64],
                    "detail": "command_not_allowlisted",
                }
            )
            raise PermissionDenied("hardware command not allowlisted")
        clean_value = _clean_value(clean_command, value)
        transport = self._require_transport(
            "command", key, clean_command, clean_value
        )
        before = self._query_state(transport, device, "command")
        try:
            ack = transport.send(device, clean_command, clean_value)
        except PermissionDenied:
            raise
        except Exception:  # noqa: BLE001 - send fault fails closed, no retry
            self._record(
                {
                    "action": "command",
                    "ok": False,
                    "device_key": key,
                    "command": clean_command,
                    "value": clean_value,
                    "detail": "send_failed",
                }
            )
            raise PermissionDenied("device did not accept the command") from None
        ack_ok = isinstance(ack, dict) and ack.get("ok") is True
        self._record(
            {
                "action": "command",
                "ok": ack_ok,
                "device_key": key,
                "command": clean_command,
                "value": clean_value,
                "detail": "ack" if ack_ok else "ack_not_ok",
            }
        )
        if not ack_ok:
            raise PermissionDenied("device did not accept the command")
        after = self._query_state(transport, device, "command")
        verified, detail = _postcondition(clean_command, clean_value, before, after)
        payload = ""
        if verified:
            payload = "hardware command verified: %s on %s (%s)" % (
                clean_command,
                key,
                detail,
            )
        self._record(
            {
                "action": "postcondition",
                "ok": verified,
                "device_key": key,
                "command": clean_command,
                "value": clean_value,
                "detail": detail,
                "payload_sha256": _payload_digest(payload) if verified else "",
            }
        )
        if not verified:
            raise PermissionDenied("hardware postcondition failed: %s" % detail)
        return payload


# ---------------------------------------------------------------------------
# Deterministic voice/text command parsing (Bangla/Banglish/English).
# ---------------------------------------------------------------------------

_VOLUME_SET_RE = re.compile(r"(?:volume|ভলিউম|আওয়াজ)\s*(\d{1,3})")
_TV_WORDS = ("tv", "television", "hardware", "টিভি", "টেলিভিশন")
_VOLUME_WORDS = ("volume", "ভলিউম", "আওয়াজ", "mute", "মিউট")
_PLAYPAUSE_PHRASES = ("play koro", "play karo", "pause koro", "pause karo", "থামাও")


def parse_hardware_command(text: Any, devices: Any = ()) -> dict[str, Any] | None:
    """Parse 'tv on koro' / 'volume barao' style text.

    Returns ``{"command": ..., "value": int|None, "device_key": ...,
    "ambiguous": bool}`` or None when the text is not a clear
    hardware command. Device resolution: an explicit paired-device
    name in the text wins; with exactly one paired device it is the
    target; with several and no name the result is ambiguous and
    the caller must refuse rather than guess. Never guesses a
    command the text did not say.
    """
    if not isinstance(text, str) or not text.strip():
        return None
    low = text.strip().lower()
    records = [d for d in (devices or []) if isinstance(d, dict) and d.get("device_key")]
    named = [
        d for d in records
        if d.get("name") and len(str(d["name"]).strip()) >= 2
        and str(d["name"]).strip().lower() in low
    ]
    has_tv_word = (
        any(word in low for word in _TV_WORDS + _VOLUME_WORDS)
        or any(phrase in low for phrase in _PLAYPAUSE_PHRASES)
        or low.strip() in ("play", "pause")
    )
    if not has_tv_word and not named:
        return None

    command: str | None = None
    value: Any = None
    volume_match = _VOLUME_SET_RE.search(low)
    if "mute" in low or "মিউট" in low:
        command = "mute_toggle"
    elif volume_match and int(volume_match.group(1)) <= 100:
        command, value = "volume_set", int(volume_match.group(1))
    elif any(p in low for p in ("volume up", "volume barao", "volume বাড়াও", "আওয়াজ বাড়াও", "sound barao")):
        command = "volume_up"
    elif any(p in low for p in ("volume down", "volume komao", "volume কমাও", "আওয়াজ কমাও", "sound komao")):
        command = "volume_down"
    elif any(p in low for p in ("pause koro", "pause karo", "থামাও", "pause")) and "play" not in low:
        command = "pause"
    elif "play koro" in low or "play karo" in low or low.strip() == "play":
        command = "play"
    elif any(p in low for p in ("off koro", "off karo", "bondho", "বন্ধ করো", "বন্ধ করে")):
        command = "power_off"
    elif any(p in low for p in ("on koro", "on karo", "chalao", "চালু", "চালাও")):
        command = "power_on"
    if command is None:
        return None

    if len(named) == 1:
        device_key: str | None = str(named[0]["device_key"])
        ambiguous = False
    elif len(named) > 1:
        device_key, ambiguous = None, True
    elif len(records) == 1:
        device_key, ambiguous = str(records[0]["device_key"]), False
    elif len(records) > 1:
        device_key, ambiguous = None, True
    else:
        device_key, ambiguous = None, False
    return {
        "command": command,
        "value": value,
        "device_key": device_key,
        "ambiguous": ambiguous,
    }
