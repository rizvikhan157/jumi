# Jumi M4 — Assistant Picker Root Cause & Fix (dev35)

Date: 2026-11-21
Device under test: Google Pixel 6 (Android 14)
APK: `jumi-m4-assistant-fix-dev35.apk` (106.2 MB, versionCode 4, versionName 4.0.0-dev34-lite)
SHA-256: `7c169b8c72e60fc6a7f1a10d637907f35a82cf99f48dd17e153b7014019fb0db`

---

## 1. Root cause — proven from AOSP source, not guessed

Jumi was absent from **Settings → Apps → Default apps → Digital assistant app**.

The cause is a **missing `android:recognitionService` attribute** in
`res/xml/voice_interaction_service.xml`.

### Evidence chain

**Step 1 — the metadata XML in the shipped APK had no `recognitionService`.**
Dumped from the real `jumi-m4-voice-fix-dev34-lite.apk` with androguard:

```
<voice-interaction-service
    android:sessionService="dev.jumi.voice.JumiVoiceInteractionSessionService"
    android:supportsAssist="true"
    android:supportsLaunchVoiceAssistFromKeyguard="true" />
```

No `recognitionService`. (464-byte resource.)

**Step 2 — AOSP treats that as a hard parse failure.**
`frameworks/base/core/java/android/service/voice/VoiceInteractionServiceInfo.java`
(android14-release):

```java
if (mRecognitionService == null) {
    mParseError = "No recognitionService specified";
    return;
}
```

**Step 3 — the system then refuses to install the component as the assistant.**
`frameworks/base/services/voiceinteraction/java/com/android/server/voiceinteraction/VoiceInteractionManagerServiceImpl.java`
(android14-release, ~line 2245):

```java
if (voiceInteractionServiceInfo.getRecognitionService() == null) {
    Slog.e(TAG, "The RecognitionService must be set ...");
    serviceComponentName = "";
}
```

`serviceComponentName = ""` means `Settings.Secure.ASSISTANT` is never set, so the
picker never lists Jumi and the role can never be granted.

### What was ruled out (all verified correct in the built APK)

| Suspect | Result |
|---|---|
| Service declaration | correct |
| Intent filter `android.service.voice.VoiceInteractionService` | correct |
| `BIND_VOICE_INTERACTION` permission | correct |
| `exported="true"` | correct |
| `android.voice_interaction` meta-data | correct |
| **`android:recognitionService`** | **MISSING — the cause** |

### Correction of an earlier mistake

An earlier fix (defect F) *removed* this attribute because it pointed at a
`VoiceInteractionService` instead of a `RecognitionService`. Removing it was the
wrong correction: the attribute is mandatory and must point at a real
`RecognitionService`. It now points at `JumiRecognitionService`.

---

## 2. The fix

| # | Change | File |
|---|---|---|
| 1 | Added `android:recognitionService="dev.jumi.voice.JumiRecognitionService"` | `res/xml/voice_interaction_service.xml` |
| 2 | New real `RecognitionService` implementation (16 kHz capture, `JumiEndpoint` end-of-speech, offline `JumiAsr` transcription) | `JumiRecognitionService.kt` |
| 3 | Declared the service with `BIND_SPEECH_RECOGNITION` protection | `AndroidManifest.xml` |
| 4 | On-device assistant-role status line (no adb needed) | `MainActivity.kt`, `strings.xml` |
| 5 | CI contract test so the attribute cannot silently disappear again | `AssistantContractTest.kt`, workflow |

`JumiRecognitionService` is a genuine implementation, not a placeholder. It
reports an error rather than pretending when no ASR model is present.

**Security unchanged:** the service is protected by the signature-level
`BIND_SPEECH_RECOGNITION`; audio is held only in a short-lived in-memory buffer,
never written to disk, and released in `stopRecord()`. No new permissions, no
network access.

---

## 3. Verification performed

### 3.1 Contract test (local + CI)

`AssistantContractTest` reads the real XML and manifest and asserts the contract.

- **16/16 PASS** against the fixed files.
- **Correctly FAILS** against the original XML (2 failures) — proving the test
  catches the real bug rather than passing vacuously.

### 3.2 CI build

Run **44889333893** — **SUCCESS**. Both APKs produced.

### 3.3 Manifest verified from the BUILT APK (not source)

Dumped with androguard from `app-debug.apk`:

```
PACKAGE: dev.jumi.voice
VERSION: 4.0.0-dev34-lite 4
minSdk: 26  targetSdk: 34
PERMISSIONS: FOREGROUND_SERVICE, FOREGROUND_SERVICE_MICROPHONE,
             MANAGE_VOICE_KEYPHRASES, POST_NOTIFICATIONS, RECORD_AUDIO

SERVICES:
 - dev.jumi.voice.JumiVoiceInteractionService
 - dev.jumi.voice.JumiMicForegroundService
 - dev.jumi.voice.JumiVoiceInteractionSessionService
 - dev.jumi.voice.JumiRecognitionService
```

### 3.4 Metadata XML verified from the BUILT APK — the decisive check

```
<voice-interaction-service
    android:settingsActivity="dev.jumi.voice.MainActivity"
    android:sessionService="dev.jumi.voice.JumiVoiceInteractionSessionService"
    android:recognitionService="dev.jumi.voice.JumiRecognitionService"
    android:supportsAssist="true"
    android:supportsLaunchVoiceAssistFromKeyguard="true" />
```

`android:recognitionService` is **present in the compiled binary**.

### 3.5 APK integrity

| Check | Result |
|---|---|
| ZIP integrity (`unzip -t`) | OK, no errors |
| Signature | v2 signed (v1/v3 absent) |
| Signer | `CN=Android Debug, O=Android, C=US`, cert `c6802be7…` |
| ABI | `lib/arm64-v8a` only |
| Size | 111,402,513 bytes |

### 3.6 Drive copy verified by round-trip

Downloaded the Drive file back and hashed it:

```
111402513 bytes
7c169b8c72e60fc6a7f1a10d637907f35a82cf99f48dd17e153b7014019fb0db
```

Byte-identical to the local build.

---

## 4. Build failures found and fixed along the way

The first four CI runs failed. Each cause was found from captured logs, not guessed.

| Run | Failure | Fix |
|---|---|---|
| 44886933586 | test job failed, **zero artifacts** — no evidence | pinned Kotlin compiler, added log upload |
| 44887732626 | still zero artifacts | `if: always()` + `$RUNNER_TEMP` (not `/opt`) |
| 44888061536 | test job **passed**; build job failed | captured Gradle output |
| 44888456060 | fetch.log/gradle.log **empty** → failed before fetch | captured SDK + wrapper output |
| 44888871156 | **`Unresolved reference: getRoleHolders`** | replaced with `isRoleHeld` |
| 44889333893 | — | **SUCCESS** |

`getRoleHolders()` does not exist on `RoleManager`; the real method is
`getRoleHoldersAsUser()`, which is `@SystemApi` and not callable from an app.
`isRoleHeld()` is the correct public API. This was my own bug, found from the
Gradle log.

---

## 5. What is PROVEN vs NOT PROVEN

### Proven

- Root cause, from AOSP source (not inference).
- The shipped dev34 APK lacked `recognitionService`.
- The new APK contains `recognitionService` in its compiled metadata.
- The APK builds, is v2-signed, arm64-v8a, zip-intact.
- The Drive copy is byte-identical to the build.
- The contract test passes on the fix and fails on the old XML.

### NOT proven

- **That Jumi now appears in the Pixel 6 assistant picker.** No device and no
  `adb` in this environment. This is the user's step 5.
- **Screen-off / locked-screen voice.** Completely unverified; OEM-dependent.
- **Real Jumi intelligence.** `jumi_core` is not bundled; the session reads the
  transcript back. This is NOT real intelligence and must not be presented as such.
- **The exact cause of the earlier install failure.** The 481 MB APK was verified
  intact (zip, signature, ABI, minSdk all fine), so corruption is ruled out. The
  most likely remaining cause is storage headroom (~1.1 GB needed to install a
  481 MB APK), which the 106 MB build avoids. This remains a hypothesis.

---

## 6. Remaining blockers

1. Pixel 6 install + picker verification (user).
2. Screen-off voice must be measured.
3. `jumi_core` embed (Chaquopy + NDK) for real answers.
4. English ASR absent from the lite build.
5. Bangla TTS needs an offline `bn-BD` voice.
6. **Stable release keystore** — without it every build needs an uninstall.

---

## 7. Commits

| Commit | Purpose |
|---|---|
| `e79505e` | assistant picker fix (recognitionService + service + test) |
| `f8d0ae3` | pin Kotlin compiler, upload test logs |
| `c4a871d` | `$RUNNER_TEMP`, always upload logs |
| `8bf311f` | capture Gradle output |
| `d69e2de` | `isRoleHeld` (real build failure fix) |

CI run: **44889333893** (SUCCESS)
