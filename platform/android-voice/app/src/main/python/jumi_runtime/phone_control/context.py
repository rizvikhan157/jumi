"""On-device-only foreground-app and screen context store (no upload allowed)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from .audit import redact_payload


@dataclass(frozen=True)
class ScreenContextRecord:
    package_name: str
    window_title: str
    is_password_screen: bool
    redacted_text_preview: str
    captured_at_epoch: float = field(default_factory=time.time)
    on_device_only: bool = True


class ScreenContextStore:
    """Ephemeral, app-private foreground-app context store.

    Guarantees:
    - Never stores text from password screens.
    - Redacts sensitive values before storage.
    - Never uploads screen context off-device.
    - Fully wipeable/revocable at any time.
    """

    def __init__(self, *, ttl_seconds: float = 300.0) -> None:
        self._ttl_seconds = ttl_seconds
        self._latest: ScreenContextRecord | None = None

    def record_snapshot(
        self,
        *,
        package_name: str,
        window_title: str = "",
        raw_text: str = "",
        is_password_screen: bool = False,
        now_epoch: float | None = None,
    ) -> ScreenContextRecord:
        now = time.time() if now_epoch is None else now_epoch
        if is_password_screen:
            safe_preview = ""
        else:
            redacted = redact_payload(raw_text, key_name="screen_text")
            safe_preview = str(redacted)[:240]
        rec = ScreenContextRecord(
            package_name=package_name,
            window_title=str(redact_payload(window_title, key_name="window_title"))[:120],
            is_password_screen=is_password_screen,
            redacted_text_preview=safe_preview,
            captured_at_epoch=now,
            on_device_only=True,
        )
        self._latest = rec
        return rec

    def get_latest(self, *, now_epoch: float | None = None) -> ScreenContextRecord | None:
        if self._latest is None:
            return None
        now = time.time() if now_epoch is None else now_epoch
        if now - self._latest.captured_at_epoch > self._ttl_seconds:
            self._latest = None
            return None
        return self._latest

    def export_for_upload(self) -> dict[str, Any]:
        """Always denied: screen data must never leave the device."""
        raise PermissionError("Screen and foreground-app context is on-device only; upload is prohibited.")

    def clear(self) -> None:
        self._latest = None
