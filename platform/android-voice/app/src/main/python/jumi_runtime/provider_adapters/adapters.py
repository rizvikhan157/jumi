"""Pluggable, fail-closed adapters for Search, Vision, Voice, Wasmtime, and Cloudflare Relay.

No API keys are hardcoded, no fake live providers are claimed, and no unverified
Android binaries are bundled. Every adapter fails closed when unconfigured or blocked.
"""

from __future__ import annotations

import hashlib
import json
import struct
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

from ..network_groups.membership import contains_phone_number
from ..phone_control.voice_entry import VoiceEntryRequest, VoiceEntryResult, evaluate_voice_entry
from ..pocket_runtime.transport import validate_https_target


@dataclass(frozen=True)
class SearchResultItem:
    title: str
    url: str
    snippet: str


class SearchProviderAdapter:
    """Offline-safe search adapter: returns cached results or fails closed when no live provider is wired."""

    def __init__(self, live_search_fn: Callable[[str], list[SearchResultItem]] | None = None) -> None:
        self._live_search_fn = live_search_fn

    def search(self, query: str) -> tuple[str, list[SearchResultItem]]:
        q = query.strip()
        if not q:
            return "denied:empty_query", []
        if self._live_search_fn is None:
            return "unconfigured:no_live_search_provider", []
        try:
            items = self._live_search_fn(q)
        except Exception:  # noqa: BLE001 - provider errors never leak fake results
            return "failed:live_search_provider_error", []
        if not isinstance(items, list) or not all(
            isinstance(item, SearchResultItem) for item in items
        ):
            return "failed:live_search_result_invalid", []
        for item in items:
            url = item.url.strip() if isinstance(item.url, str) else ""
            if not url.lower().startswith("https://"):
                return "failed:live_search_result_invalid", []
        return "ok", items


class VisionFrameGuardAdapter:
    """On-device-only frame guard enforcing password-screen drop and per-session consent."""

    def __init__(self, local_vision_fn: Callable[[bytes], dict[str, Any]] | None = None) -> None:
        self._local_vision_fn = local_vision_fn

    def analyze_frame(
        self,
        *,
        frame_bytes: bytes,
        is_password_screen: bool,
        session_consent_granted: bool,
        allow_cloud_upload: bool = False,
    ) -> dict[str, Any]:
        if allow_cloud_upload:
            raise PermissionError("Screen frame upload is prohibited; vision analysis stays on-device.")
        if is_password_screen:
            return {"status": "blocked:password_screen", "on_device_only": True}
        if not session_consent_granted:
            return {"status": "blocked:requires_per_session_consent", "on_device_only": True}
        if not isinstance(frame_bytes, (bytes, bytearray)) or len(frame_bytes) == 0:
            return {"status": "blocked:empty_frame", "on_device_only": True}
        if self._local_vision_fn is None:
            return {"status": "unconfigured:no_local_vision_provider", "on_device_only": True}
        try:
            result = self._local_vision_fn(bytes(frame_bytes))
        except Exception:  # noqa: BLE001 - local provider errors fail closed
            return {"status": "failed:local_vision_error", "on_device_only": True}
        if not isinstance(result, dict):
            return {"status": "failed:local_vision_error", "on_device_only": True}
        return {"status": "ok", "on_device_only": True, "result": result}


class VoiceLocaleAdapter:
    """Bangla/Banglish/English voice locale router with fail-closed Android background mic check."""

    SUPPORTED_LOCALES = frozenset({"bn-BD", "en-US", "en-GB", "bn-IN"})

    def check_and_select_locale(self, *, requested_locale: str, entry: VoiceEntryRequest) -> tuple[VoiceEntryResult, str]:
        res = evaluate_voice_entry(entry)
        # Unsupported input fails closed to "" (no silent en-US claim);
        # a supported locale is still reported even when entry is blocked.
        locale = requested_locale if requested_locale in self.SUPPORTED_LOCALES else ""
        return res, locale


class WasmtimeRuntimeAdapter:
    """Pattern-only Wasmtime adapter descriptor (Apache-2.0 WITH LLVM-exception).

    No Android binary is bundled; fails closed unless a verified local binary path is provided.
    """

    LICENSE = "Apache-2.0 WITH LLVM-exception"
    STATUS = "pattern_only_no_android_binary_bundled"

    def __init__(
        self,
        verified_binary_path: Path | None = None,
        *,
        expected_sha256: str | None = None,
        expected_size_bytes: int | None = None,
    ) -> None:
        self.verified_binary_path = verified_binary_path
        self.expected_sha256 = str(expected_sha256).lower() if expected_sha256 else None
        self.expected_size_bytes = int(expected_size_bytes) if expected_size_bytes is not None else None

    def _verify_binary(self) -> bool:
        """Fail-closed check: aarch64 ELF + expected size + expected SHA-256.

        Merely present files, non-ELF files, other architectures, or
        files without matching expected size/sha256 stay unverified.
        This never bundles anything into the app.
        """
        path = self.verified_binary_path
        if path is None or not path.is_file():
            return False
        if self.expected_sha256 is None or self.expected_size_bytes is None:
            return False
        try:
            if path.stat().st_size != self.expected_size_bytes:
                return False
            with open(path, "rb") as fh:
                header = fh.read(64)
            if len(header) < 20 or header[:4] != b"\x7fELF" or header[4] != 2:
                return False
            # e_machine (offset 18, little-endian): 183 == AArch64.
            if struct.unpack("<H", header[18:20])[0] != 183:
                return False
            digest = hashlib.sha256()
            with open(path, "rb") as fh:
                for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                    digest.update(chunk)
            return digest.hexdigest() == self.expected_sha256
        except Exception:  # noqa: BLE001
            return False

    def can_execute(self) -> tuple[bool, str]:
        if self.verified_binary_path is None or not self.verified_binary_path.is_file():
            return False, "binary_not_bundled_pattern_only"
        if self._verify_binary():
            return True, "verified_binary_present"
        return False, "binary_present_unverified_pattern_only"

    def status(self) -> dict[str, Any]:
        ok, reason = self.can_execute()
        return {
            "license": self.LICENSE,
            "status": self.STATUS,
            "bundled": False,
            "can_execute": ok,
            "reason": reason,
            "binary_path_set": self.verified_binary_path is not None,
        }


class CloudflareRelayHttpAdapter:
    """HTTPS-only relay transport implementing `poll_fn` and `ack_delete_fn` without phone leaks."""

    def __init__(
        self,
        *,
        relay_base_url: str,
        timeout_seconds: float = 10.0,
        opener: Callable[..., object] | None = None,
        token: str = "",
    ) -> None:
        self.base_url = validate_https_target(relay_base_url).rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._opener = opener
        # Relay protocol v3 bearer token (optional here: this adapter
        # speaks its own /poll shape, but a token-bearing deployment
        # uses the same Authorization header). Never logged.
        cleaned = token.strip() if isinstance(token, str) else ""
        if cleaned and (
            len(cleaned) > 512
            or any(ord(ch) <= 32 or ord(ch) == 127 for ch in cleaned)
        ):
            raise ValueError("relay_token_refused")
        self._token = cleaned

    def _request_json(self, url: str, *, method: str = "GET", body: Mapping[str, Any] | None = None) -> Any:
        validate_https_target(url)
        if body is not None and contains_phone_number(body):
            raise ValueError("phone_number_rejected_in_relay_request")
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json", "User-Agent": "Jumi-Relay-Client/1.0"}
        if self._token:
            headers["Authorization"] = "Bearer " + self._token
        req = urllib.request.Request(
            url,
            data=data,
            headers=headers,
            method=method,
        )
        if self._opener is not None:
            ctx = self._opener(req, timeout=self.timeout_seconds)
        else:
            ctx = urllib.request.urlopen(req, timeout=self.timeout_seconds)
        with ctx as resp:  # type: ignore[union-attr]
            raw = resp.read()
            return json.loads(raw.decode("utf-8")) if raw else {}

    def poll(self) -> list[Mapping[str, Any]]:
        data = self._request_json(f"{self.base_url}/poll", method="GET")
        if not isinstance(data, list):
            raise ValueError("relay_poll_response_must_be_list")
        if not all(isinstance(item, Mapping) for item in data):
            raise ValueError("relay_poll_response_invalid_item")
        return data

    def ack_delete(self, envelope_id: str) -> None:
        if not isinstance(envelope_id, str) or not envelope_id.strip():
            raise ValueError("envelope_id_required")
        if contains_phone_number(envelope_id):
            raise ValueError("phone_number_rejected_in_envelope_id")
        self._request_json(f"{self.base_url}/ack/{envelope_id}", method="DELETE")
