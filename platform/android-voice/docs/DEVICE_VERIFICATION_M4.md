# M4 — Pixel 6 On-Device Verification Procedure

Run this on the real Google Pixel 6 with the new APK installed. Attach the
captured logcat to the report. **Do not mark M4 complete until every step
passes.**

---

## 0. Prepare

```bash
adb devices                       # confirm the Pixel 6 is listed
adb install -r jumi-voice-debug.apk
adb logcat -c                     # clear the buffer
```

Start a filtered capture in a second terminal and leave it running:

```bash
adb logcat -v time \
  JumiVIS:V JumiVISession:V JumiVISessionSvc:V JumiMicService:V \
  JumiTts:V JumiAsr:V JumiKws:V JumiCoreBridge:V JumiRuntime:V \
  AndroidRuntime:E ActivityManager:W *:S | tee m4_pixel6.log
```

---

## 1. App opens quickly (regression check)

Launch Jumi. Expect within ~1 s:

```
JumiVIS: VoiceInteractionService created
JumiVIS: VoiceInteractionService ready
```

**Pass:** no `AndroidRuntime: FATAL EXCEPTION`, no ANR.

---

## 2. Assistant role is held

In the app, tap **Set Jumi as the system assistant** if not already held.
Then:

```bash
adb shell settings get secure assistant
```

**Pass:** the value contains `dev.jumi.voice`.

---

## 3. Always-Ready arms without crashing (Defect E)

Enable **Always-Ready Voice** and grant the microphone permission.

Expect:

```
JumiMicService: (no error)
JumiKws: KWS model loaded
```

and a persistent notification "Jumi is listening".

**Pass:** the service survives >30 s. **Fail signature to watch for:**
`ForegroundServiceDidNotStartInTimeException` — that was Defect E and must not
reappear.

---

## 4. The full pipeline, via the in-app test button (Defects A, B, C, G)

Tap **Test voice now**, then say clearly: *"Hey Jumi, what is the time?"*

Expect this exact sequence:

```
JumiVISession: onShow flags=...
JumiVISession: capture ended reason=SILENCE speech=true speechMs=<600..4000> elapsedMs=<...>
JumiVISession: Transcript length=<n> banglishChanged=<bool> coverage=<m>/<t>
JumiTts: TTS init status=0 ready=true
JumiTts: TTS start jumi-...
JumiTts: TTS done jumi-...
JumiTts: speakBlocking done=true err=null
```

**Pass criteria — all four must hold:**

1. `capture ended reason=SILENCE` (not `NO_SPEECH`, not `MAX_DURATION`).
   → proves Defect B is fixed: the utterance ended because *you* stopped talking.
2. `speechMs` is a plausible length for what you said.
   → proves the microphone actually captured speech (Defect C).
3. `TTS done` **and** `speakBlocking done=true`.
   → proves Defect A is fixed: the engine reported completion.
4. **You actually hear the reply.**
   → the only criterion that matters.

Then check the app's **Voice pipeline** panel:

* **Heard:** shows your transcript.
* **Said:** shows the reply text.
* **Last error:** `none`.

**Fail signatures and what they mean:**

| Log line | Meaning |
|---|---|
| `capture ended reason=NO_SPEECH` | Mic captured only silence — check mic permission / another app holding the mic |
| `speakBlocking done=false err=tts_timeout` | Engine never called back — TTS engine problem on device |
| `speakBlocking done=false err=tts_lang_unsupported_bn` | No offline Bangla voice; expect the `fallback_locale_en` retry |
| `JumiCoreBridge: voice transport attached=false` | Expected on this build (no embedded runtime) — you should hear "I heard: …" |
| `JumiVISession: session failure: Microphone could not be started.` | Defect C path — mic busy |

---

## 5. Always-Ready wake word (Defect D)

With the app in the background and the screen on, say **"Hey Jumi"**.

Expect:

```
JumiKws: Wake phrase detected: HEY_JUMI
JumiMicService: voice session requested via assistant service
JumiVIS: showSession requested
JumiVISessionSvc: New voice session
JumiVISession: onShow flags=...
```

**Pass:** a session actually opens and listens.

**Fail signature:** `JumiMicService: assistant service unavailable; falling back
to app launch` — means Jumi is not the active assistant, or `onReady` had not
fired. Re-check step 2.

---

## 6. Screen-off wake (OEM behaviour — must be measured, not assumed)

Lock the phone, then say **"Hey Jumi"**.

Record what happens. This is the one step whose outcome is genuinely
device/OEM-dependent and cannot be predicted from source. Note in the report:

* Did a session open?
* Did the screen wake?
* Any `ForegroundServiceStartNotAllowedException`?

---

## 7. Pause / resume (Defect E, second path)

Tap **Pause microphone** in the notification.

Expect: state `Paused`, no crash, notification updates.

**Pass:** no `ForegroundServiceDidNotStartInTimeException`, no crash.

---

## 8. Regression: existing behaviour preserved

```bash
adb shell am start -n dev.jumi.voice/.MainActivity
```

**Pass:** the app opens, the state label is correct, and the transcript panel
renders without crashing.

---

## 9. Attach evidence

```bash
adb logcat -d > m4_pixel6_full.log
```

Attach `m4_pixel6.log` and `m4_pixel6_full.log` to the M4 report, together with
the APK SHA-256 from the CI run.

---

## Sign-off table

| # | Check | Result | Evidence |
|---|-------|--------|----------|
| 1 | App opens, no crash | ☐ | |
| 2 | Assistant role held | ☐ | |
| 3 | Always-Ready arms, survives 30 s | ☐ | |
| 4 | Full pipeline: heard + spoken | ☐ | |
| 5 | Wake word opens a session | ☐ | |
| 6 | Screen-off wake behaviour recorded | ☐ | |
| 7 | Pause/resume, no crash | ☐ | |
| 8 | No regression in existing UI | ☐ | |
