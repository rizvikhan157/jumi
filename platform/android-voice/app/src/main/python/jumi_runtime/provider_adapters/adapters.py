"""Pluggable, fail-closed adapters for Search, Vision, Voice, Wasmtime, and Cloudflare Relay.

No API keys are hardcoded, no fake live providers are claimed, and no unverified
Android binaries are bundled. Every adapter fails closed when unconfigured or blocked.
"""

from __future__ import annotations

import json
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
        return "ok", self._live_search_fn(q)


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
        if self._local_vision_fn is None:
            return {"status": "unconfigured:no_local_vision_provider", "on_device_only": True}
        return {"status": "ok", "on_device_only": True, "result": self._local_vision_fn(frame_bytes)}


class VoiceLocaleAdapter:
    """Bangla/Banglish/English voice locale router with fail-closed Android background mic check."""

    SUPPORTED_LOCALES = frozenset({"bn-BD", "en-US", "en-GB", "bn-IN"})

    def check_and_select_locale(self, *, requested_locale: str, entry: VoiceEntryRequest) -> tuple[VoiceEntryResult, str]:
        res = evaluate_voice_entry(entry)
        locale = requested_locale if requested_locale in self.SUPPORTED_LOCALES else "en-US"
        return res, locale


class WasmtimeRuntimeAdapter:
    """Pattern-only Wasmtime adapter descriptor (Apache-2.0 WITH LLVM-exception).

    No Android binary is bundled; fails closed unless a verified local binary path is provided.
    """

    LICENSE = "Apache-2.0 WITH LLVM-exception"
    STATUS = "pattern_only_no_android_binary_bundled"

    def __init__(self, verified_binary_path: Path | None = None) -> None:
        self.verified_binary_path = verified_binary_path

    def can_execute(self) -> tuple[bool, str]:
        if self.verified_binary_path is None or not self.verified_binary_path.is_file():
            return False, "binary_not_bundled_pattern_only"
        return True, "verified_binary_present"


class CloudflareRelayHttpAdapter:
    """HTTPS-only relay transport implementing `poll_fn` and `ack_delete_fn` without phone leaks."""

    def __init__(
        self,
        *,
        relay_base_url: str,
        timeout_seconds: float = 10.0,
        opener: Callable[..., object] | None = None,
    ) -> None:
        self.base_url = validate_https_target(relay_base_url).rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._opener = opener

    def _request_json(self, url: str, *, method: str = "GET", body: Mapping[str, Any] | None = None) -> Any:
        validate_https_target(url)
        if body is not None and contains_phone_number(body):
            raise ValueError("phone_number_rejected_in_relay_request")
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": "Jumi-Relay-Client/1.0"},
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
        return data

    def ack_delete(self, envelope_id: str) -> None:
        if contains_phone_number(envelope_id):
            raise ValueError("phone_number_rejected_in_envelope_id")
        self._request_json(f"{self.base_url}/ack/{envelope_id}", method="DELETE")
