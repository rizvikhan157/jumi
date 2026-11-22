# Jumi — Pixel 6 Device Test Results

**Snapshot:** 2026-11-22

This file records only what was actually reported or observed. It does not
upgrade a report into a verified fact.

## Verified by this agent

Nothing on hardware. This agent has no Pixel 6 and no `adb`. Every device
result below is either a user report or a previous agent's report.

## User-reported (founder, Pixel 6)

| Capability | Reported | Date |
|---|---|---|
| Jumi selectable as default assistant | yes | 2026-11-21 |
| Assistant invocation works | yes | 2026-11-21 |
| Always-Ready microphone developed | yes | 2026-11-21 |
| Screen-locked voice invocation | yes | 2026-11-21 |
| **Jumi hears and recognises speech** | **yes — microphone problem solved** | 2026-11-21/22 |

## Previous agent reports (not independently verified)

- dev33 APK structurally valid: ZIP integrity, `apksigner verify` v2,
  `zipalign -c -p 4`, arm64-v8a, minSdk 26 / targetSdk 34, testOnly absent.
- dev34: two pipeline defects (H: TTS not ready; I: TTS engine per session)
  fixed; lite APK 106.2 MB, signature verified.
- dev35: assistant picker fixed by adding `android:recognitionService`.
- dev36: five wake-word service defects fixed (self-join deadlock, main-thread
  model load, VOICE_RECOGNITION vs MIC, silent failure paths, battery state).
- dev37: MicGate handoff fix — service releases mic before session opens it.
- dev37b: versionCode 6 rebuild; DEX marker counts confirm all dev37 fixes
  survived; anonymous Drive download byte-identical.

## Explicitly NOT proven

- That dev37b installs on the Pixel 6.
- That "Hey Jumi" wakes Jumi with the screen off.
- That the dev37 handoff fix is what resolved "Heard: -".
- Real Jumi intelligence — `jumi_core` is not bundled.
- Bangla TTS without an offline `bn-BD` voice installed.
- English ASR in the lite build (it is removed).

## The seven-stage chain — actual state

| # | Stage | State |
|---|---|---|
| 1 | Hear speech | **user-reported working** |
| 2 | Convert to text (ASR) | **user-reported working** (Bangla; English absent in lite) |
| 3 | Reason about request | **NOT IMPLEMENTED on device** |
| 4 | Create typed plan | **NOT IMPLEMENTED on device** |
| 5 | Execute permitted tools | **NOT IMPLEMENTED on device** |
| 6 | Verify completion | **NOT IMPLEMENTED on device** |
| 7 | Speak response | implemented (TTS), quality unverified |

Stages 3–6 require `jumi_core`, which is not in this repository.

## Required next device test

The procedure is in `platform/android-voice/docs/DEVICE_VERIFICATION_M4.md`.
It must be run on the physical Pixel 6 and its logcat captured, because the
installer's own `INSTALL_FAILED_*` string is the only decisive evidence for
any install failure.
