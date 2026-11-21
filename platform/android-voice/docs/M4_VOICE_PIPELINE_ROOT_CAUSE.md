# M4 Voice Pipeline — Root-Cause Investigation & Fix

**Device under test:** Google Pixel 6 (real hardware)
**Build:** `4.0.0-dev33` (versionCode 3), targetSdk 34
**Date:** 2026-11-21
**Scope:** Microphone → ASR → Brain → Response → TTS, plus Always-Ready Voice and the
Android Assistant integration, investigated separately as required.

---

## 0. Method and honesty statement

This investigation was performed by reading the complete source of
`rizvikhan157/jumi` at commit `f83f6af` (15 Kotlin files, manifest, gradle, CI
workflow) and by compiling the changed code against the **real Android 14 API
(`android-all-14-robolectric-10818077.jar`)** and running the unit tests with
`kotlinc 1.9.24`.

**What was NOT available in this environment:** a physical Pixel 6 and `adb`.
Therefore:

* Every defect below is established from source, with `file:line` evidence.
* Every fix is **compiled** (0 errors) and **unit-tested** (77/77 pass).
* The on-device confirmation is specified as an exact logcat procedure in
  `docs/DEVICE_VERIFICATION_M4.md`. **It has not been run yet.** No claim of
  "works on the Pixel 6" is made until that procedure is executed and its log
  output is attached.

This distinction is deliberate: the task forbids claiming success without
evidence.

---

## 1. The reported symptom, decomposed

> "Jumi partially hears spoken input and starts processing. Processing finishes,
> but Jumi produces no response. There is no visible transcript area."

That is not one bug. It is **four independent defects** that happen to produce
one observable outcome. Each is proven below.

---

## 2. Defect A — TTS is killed before it can speak (BLOCKING)

**This is the direct cause of "no response".**

The old `JumiVoiceInteractionSession` did this:

```kotlin
// respond(): fire-and-forget, returns immediately
tts.speak(result.spoken)

// captureCommand(): called right after respond()
finish()                       // tears the session down

// onHide(): runs during teardown
tts.stop()                     // flushes the utterance
```

`TextToSpeech.speak()` is asynchronous. It enqueues the utterance and returns
`SUCCESS` immediately; audio is produced later by the engine. Because `finish()`
ran in the same call stack, the session was destroyed within milliseconds and
`onHide()` called `tts.stop()`, which discards the queue.

**Result:** the engine was told to speak, then told to stop, before it had
emitted a single sample. The user hears nothing. Processing genuinely did
finish — the reply was computed and handed to TTS — which is exactly the
reported symptom.

**Evidence:** `JumiVoiceInteractionSession.kt` (old) `respond()` + `onHide()`;
`JumiTts.kt` (old) `speak()` had no completion callback at all.

**Fix:**
* `JumiTts.speakBlocking(text, locale, timeout)` now registers a
  `UtteranceProgressListener`, waits on a `CountDownLatch` for `onDone`/`onError`,
  and returns a boolean. It records `lastError` on every failure path.
* The session calls `speakBlocking` and only calls `finish()` **after** it
  returns.
* `onHide()` no longer calls `tts.stop()`.
* A TTS failure is now logged and surfaced in the UI, never swallowed.

---

## 3. Defect B — the capture window is a blind timer (causes "partially hears")

The old session recorded for a fixed 6 seconds and transcribed whatever was in
the buffer:

```kotlin
val totalSamples = SR * 6
while (collected.size < totalSamples) { ... }
```

There was no end-of-speech detection. Two failure modes follow:

1. The user finishes speaking at 2 s; the remaining 4 s are silence, which the
   ASR may decode as noise or truncate oddly.
2. The user is still speaking at 6 s; the command is cut mid-sentence.

Both present as "Jumi partially hears me".

**Fix:** new `JumiEndpoint` — a deterministic, energy-based end-of-speech
detector fed 20 ms frames. It ends the utterance on 700 ms of trailing silence
after at least 200 ms of speech, caps at 8 s, and reports `NO_SPEECH` if nothing
was said. It is pure Kotlin and covered by 29 unit tests.

---

## 4. Defect C — `AudioRecord` was never validated (silent failure)

The old code constructed `AudioRecord` and called `startRecording()` without
checking `state == STATE_INITIALIZED` or `recordingState`. If the microphone was
busy (e.g. held by the wake-word service) or the buffer size was invalid, the
read loop simply produced nothing and the session ended with an empty
transcript — silently.

**Fix:** both `state` and `recordingState` are checked; each failure path calls
`fail(...)`, which records to `JumiTranscriptLog` **and speaks** the failure.

---

## 5. Defect D — the wake-word handoff was a no-op (Always-Ready "enabled but not working")

`JumiMicForegroundService.onWakeDetected()` did:

```kotlin
startService(Intent(this, JumiVoiceInteractionSessionService::class.java))
```

and `JumiVoiceInteractionSessionService.onStartCommand()` contained an empty
`if` — it did nothing with the intent. So a detected "Hey Jumi" stopped the
microphone and then **nothing happened**. This is precisely "Always Ready Voice
is enabled but not working".

**Fix:** the supported path is `VoiceInteractionService.showSession(...)`.
`JumiVoiceInteractionService` now exposes `requestSession()`, guarded by an
`onReady` flag (calling `showSession` before `onReady` throws). The foreground
service calls it on a wake event, and if Jumi is not the active assistant it
falls back to opening the app with an explicit error — never silence.

---

## 6. Defect E — Android 14 foreground-service ordering (crash risk)

`JumiMicForegroundService.startCapture()` called `kws.load()` (a ~3 MB ONNX
model from assets) **before** `startForeground()`. Android 14 kills a service
that does not call `startForeground()` within a few seconds of
`startForegroundService()`, raising `ForegroundServiceDidNotStartInTimeException`.
On a cold start the model load can exceed that window.

Additionally the `ACTION_PAUSE` path returned **without ever calling
`startForeground()`**, which is fatal for a service started via
`startForegroundService()`.

**Fix:** `promoteToForeground()` is now the first statement of
`onStartCommand`, on every path, using `ServiceCompat.startForeground` with
`FOREGROUND_SERVICE_TYPE_MICROPHONE` (API 30+).

---

## 7. Defect F — manifest declared a `RecognitionService` that does not exist

`res/xml/voice_interaction_service.xml` had:

```xml
android:recognitionService="dev.jumi.voice.JumiVoiceInteractionService"
```

`JumiVoiceInteractionService` extends `VoiceInteractionService`, **not**
`RecognitionService`. The platform would fail to bind it as a recognition
service. Since Jumi does its own offline ASR, the correct fix is to remove the
attribute rather than point it at a class that cannot serve that role.

Also: `JumiVoiceInteractionSessionService` was `exported="false"`. The system
binds it from a different UID. It is now `exported="true"` — **not** a security
weakening, because the service is protected by
`android.permission.BIND_VOICE_INTERACTION`, which is `signature|privileged` and
held only by the platform.

---

## 8. Defect G — no transcript surface (the reported UI gap)

The session computed a transcript but stored it on the session object, which the
Activity never sees, and cleared it in `onHide()`. The user had no way to tell
whether Jumi heard them, whether the brain answered, or whether TTS failed.

**Fix:** new `JumiTranscriptLog` — a bounded, in-memory, observable ring of
pipeline events. `MainActivity` renders: **Heard**, **Said**, **Last error**, and
a scrolling event list. The session also shows a small on-screen transcript
during the session. Nothing is persisted to disk, so the privacy contract is
unchanged.

---

## 9. Defect classification

| ID | Defect | Class | User-visible effect |
|----|--------|-------|---------------------|
| A | TTS killed by `finish()`/`onHide()` | **Blocking** | No response at all |
| B | Blind 6 s capture window | **Blocking** | "Partially hears" |
| C | `AudioRecord` never validated | Blocking (silent) | Empty transcript, no error |
| D | Wake handoff was a no-op | Always-Ready | "Enabled but not working" |
| E | FGS started after model load | Crash risk | Service killed on Android 14 |
| F | Bogus `recognitionService` | Assistant integration | Recognition binding fails |
| G | No transcript surface | Observability | Cannot diagnose anything |

---

## 10. What was deliberately NOT changed

* **The security contract.** `JumiCoreBridge` still never builds a plan, picks a
  tool, or executes anything. The raw transcript is what the bridge sees; the
  Banglish-normalised view remains a separate derived field.
* **The wake phrase is still not authentication.** `approvePending()` is only
  reachable from a UI tap.
* **No new permissions.** `RECORD_AUDIO`, `FOREGROUND_SERVICE`,
  `FOREGROUND_SERVICE_MICROPHONE`, `POST_NOTIFICATIONS` were already declared.
* **No network access added.** ASR, KWS and TTS remain offline.
* **Existing tests.** All 48 `BanglishNormalizerTest` cases still pass unchanged.

---

## 11. Remaining blockers (honest)

1. **On-device verification has not been run.** The Pixel 6 procedure in
   `docs/DEVICE_VERIFICATION_M4.md` must be executed and its logcat attached.
2. **The brain is not bundled in this build.** `JumiRuntime.install()` returns
   `null` because no embedded CPython is present, so `JumiCoreBridge` returns
   `Unavailable`. The session now **reads the transcript back** ("I heard: …")
   so the Mic → ASR → Response → TTS chain is verifiable end to end, but actual
   task execution still requires the `jumi_core` runtime to be embedded
   (Chaquopy + NDK), which is a build-environment change.
3. **Bangla TTS voice availability is device-dependent.** If no offline `bn-BD`
   voice is installed, the session retries once in `en-US` and records
   `fallback_locale_en` in the transcript log rather than staying silent.
4. **`showSession` from a wake event** is the supported API but its behaviour
   when the screen is off is OEM-dependent; this must be confirmed on the Pixel 6
   (step 6 of the verification procedure).
