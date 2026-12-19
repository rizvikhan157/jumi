"""Fail-closed voice entry policy respecting Android background microphone rules."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VoiceEntryRequest:
    app_in_foreground: bool
    wake_service_running: bool
    record_audio_granted: bool
    android_background_mic_allowed: bool


@dataclass(frozen=True)
class VoiceEntryResult:
    allowed: bool
    pipeline: str
    reason: str
    user_explanation: str


def evaluate_voice_entry(req: VoiceEntryRequest) -> VoiceEntryResult:
    """Allow voice entry only where Android permits it; fail closed otherwise."""
    if not req.record_audio_granted:
        return VoiceEntryResult(
            allowed=False,
            pipeline="none",
            reason="record_audio_permission_missing",
            user_explanation="Microphone permission is not granted. Enable it in Android Settings to use voice entry.",
        )
    if req.app_in_foreground:
        return VoiceEntryResult(
            allowed=True,
            pipeline="foreground_session",
            reason="foreground_allowed",
            user_explanation="Voice entry active in foreground session.",
        )
    if req.wake_service_running and req.android_background_mic_allowed:
        return VoiceEntryResult(
            allowed=True,
            pipeline="existing_wake_foreground_service",
            reason="wake_pipeline_allowed",
            user_explanation="Voice entry routed through the active foreground/wake service.",
        )
    return VoiceEntryResult(
        allowed=False,
        pipeline="none",
        reason="android_blocks_background_mic",
        user_explanation=(
            "Android blocks starting microphone capture silently from the background. "
            "Open Jumi or enable the foreground/wake service to start voice input."
        ),
    )
