# Jumi — Project Status (handover snapshot)

**Snapshot date:** 2026-11-22
**Authoritative repository:** `rizvikhan157/jumi` (private)
**Branch:** `main`
**HEAD at snapshot:** `861cbe2a938e25e0530bb4affd928d044a4dbd09`
**Preservation branch:** `backup/pre-handover-2026-11-22`

This document separates what was **verified from source/API** from what is a
**historical agent report** or a **user-reported device result**.

---

## 1. What the repository actually contains

The repository contains **one** platform: `platform/android-voice/`.

```
.github/workflows/android-build.yml
README.md
docs/DEV37B_REPORT.md
docs/INSTALL_AND_VERIFY_M4.md
docs/M4_ASSISTANT_PICKER_FIX_REPORT.md
platform/android-voice/
  app/build.gradle.kts
  app/src/main/AndroidManifest.xml
  app/src/main/java/dev/jumi/voice/*.kt   (17 Kotlin files)
  app/src/main/res/...
  app/src/test/java/dev/jumi/voice/*.kt   (5 test files)
  assets-src/kws/keywords.txt
  ASSET_SHA256SUMS.txt
  scripts/fetch_deps.sh
  docs/DEVICE_VERIFICATION_M4.md
  docs/M4_INSTALL_FAILURE_ANALYSIS.md
  docs/M4_REPORT_dev34.md
  docs/M4_VOICE_PIPELINE_ROOT_CAUSE.md
```

**There is no `jumi_core` Python source in this repository.** There is no
`src/jumi_core`, no `AgentRuntime`, no tool registry, no plan schema, no
JSONL audit log implementation.

---

## 2. Milestone status

| Milestone | Status | Basis |
|---|---|---|
| M1 — Secure Local Execution Foundation | **NOT IN THIS REPOSITORY** | No Python source present |
| M2 — Brain Integration Foundation | **NOT IN THIS REPOSITORY** | No Python source present |
| M3 — Skills Foundation | **NOT IN THIS REPOSITORY** | No Python source present |
| M4 — Always-Ready Voice Agent | **IN PROGRESS** | Android source present, device results partial |

The historical "88/88 tests passing" figure refers to the Python core, which
is not in this repository. It cannot be re-verified here.

---

## 3. M4 — what is verified

Verified from source and CI API on 2026-11-22:

- Package `dev.jumi.voice`, `versionCode 6`, `versionName 4.0.0-dev37`
  (`-lite` suffix applied by the lite build).
- minSdk 26, targetSdk 34, compileSdk 34.
- Four services declared: `JumiVoiceInteractionService`,
  `JumiVoiceInteractionSessionService`, `JumiRecognitionService`,
  `JumiMicForegroundService`.
- `res/xml/voice_interaction_service.xml` declares `android:recognitionService`
  (the dev35 assistant-picker fix) — confirmed present in the tree.
- `MicGate.kt` exists (process-wide microphone ownership arbitration).
- `JumiMicForegroundService.kt` (20,683 bytes) contains the dev37 handoff fix:
  capture loop breaks, `finally` releases AudioRecord + MicGate before
  `onWakeDetected()`, plus `rearm()`.
- `JumiVoiceInteractionSession.kt` (19,062 bytes) claims MicGate before opening
  AudioRecord and re-arms in `onHide()`.
- CI run `44925477268` (commit `a21041d`) — **SUCCESS**.
- CI run `44918982292` (commit `f208fc5`) — **SUCCESS**.
- Test files present: `BanglishNormalizerTest`, `JumiPipelineTest`,
  `AssistantContractTest`, `MicHandoffContractTest`, `WakeWordContractTest`.

## 4. M4 — what is NOT verified / NOT present

- **`jumi_core` is not bundled.** `JumiRuntime.install()` returns `null`
  because `com.chaquopy.python.Python` is not on the classpath. The session
  therefore reports `Result.Unavailable` and reads the transcript back.
  This is confirmed by reading `JumiRuntime.kt` at HEAD.
- **No real reasoning, planning, tool execution or verification** happens on
  device. The seven-stage chain (hear → transcribe → reason → plan → execute →
  verify → speak) is only implemented through stage 2 plus TTS.
- **English ASR is absent from the lite build** by design (375 MB removed).
  Bangla ASR and the KWS wake-word model are present.
- **Pixel 6 install of dev37b** — not verified by this agent (no device/adb).
- **Screen-off wake word** — not verified by this agent.
- **Bangla TTS** — depends on an offline `bn-BD` voice on the device.

## 5. User-reported device results (not independently verified)

Reported by the founder for the Pixel 6:

- Jumi can be selected as the Android default assistant.
- Assistant invocation works.
- Always-Ready microphone functionality developed.
- Screen-locked voice invocation achieved.
- **Jumi can now hear and recognise speech** — the microphone problem is
  reported solved.

These are user reports. They are consistent with the dev37 MicGate handoff fix
in source, but this agent has not observed them on hardware.

## 6. Security posture (verified from source)

- `JumiCoreBridge` never plans, never picks a tool, never checks a permission
  and never performs a side effect — confirmed by reading the file.
- On any runtime failure it returns `Result.Refused` with
  "Nothing was changed." — it never fabricates success.
- No network permission is declared in the manifest.
- Audio is held in memory; no transcript is persisted by the bridge.
- The wake phrase is explicitly documented as **not** authentication.

## 7. Known source-hygiene issues

- `platform/android-voice/PROBE.txt` — a 0-byte leftover from a transport test.
- Commits `be0e895` and `45b25b7` wrote literal `PLACEHOLDER_*` strings into
  four files; later commits restored them. The current tree is correct, but the
  history contains a broken intermediate state. Do not bisect blindly across
  those commits.
- CI signs every build with a **fresh debug key**, so every new APK requires an
  uninstall first. This is the root cause of repeated "App not installed".
