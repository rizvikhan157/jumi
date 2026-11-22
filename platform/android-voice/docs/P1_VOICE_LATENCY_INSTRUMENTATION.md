# P1 - Voice Latency Instrumentation

**Branch:** `p1/voice-latency-instrumentation`
**Base:** `main` @ `861cbe2a938e25e0530bb4affd928d044a4dbd09`
**Scope:** instrumentation only. No behaviour, permission, execution-policy or
runtime-architecture change. No Chaquopy dependency. No model/API integration.

---

## 1. What was built

A per-turn latency trace that times each voice-pipeline stage separately.

| File | Status | Purpose |
|---|---|---|
| `app/src/main/java/dev/jumi/voice/JumiLatencyTrace.kt` | **new** | The trace, the stage enum, the unavailability reasons, and the bounded ring |
| `app/src/main/java/dev/jumi/voice/JumiVoiceInteractionSession.kt` | **modified** | Six additive instrumentation points |
| `app/src/test/java/dev/jumi/voice/JumiLatencyTraceTest.kt` | **new** | 38 focused tests, off-device |
| `.github/workflows/android-build.yml` | **modified** | One new test step so the tests actually run |

## 2. Stages measured

Every stage of a turn is reported, in pipeline order, as either a real duration
or an explicit reason there is none.

| Stage | Where it is timed | This build |
|---|---|---|
| `AUDIO_CAPTURE` | `captureCommand()` - after `MicGate.acquire`, to the end-of-speech decision | **measured** |
| `SPEECH_TO_TEXT` | `captureCommand()` - around `transcribe(samples)`, so it includes model load | **measured** |
| `RUNTIME_STARTUP` | `onCreate()` - around `JumiRuntime.install(appContext)` | **measured**, or `NO_RUNTIME` |
| `BRAIN_RESPONSE` | inside `coreBridge.handle()` | **unavailable** - `OPAQUE_RUNTIME_CALL` |
| `PLANNING` | inside `coreBridge.handle()` | **unavailable** - `OPAQUE_RUNTIME_CALL` |
| `TOOL_EXECUTION` | inside `coreBridge.handle()` | **unavailable** - `OPAQUE_RUNTIME_CALL` |
| `TEXT_TO_SPEECH` | `finishWithSpeech()` - around `tts.speakBlocking`, including the English fallback retry | **measured** |

### Why three stages are unavailable, not estimated

`JumiCoreBridge.handle()` is a single call into the Python runtime. Brain
response, planning and tool execution all happen inside it. The Kotlin side
cannot subdivide it, so those three are marked `OPAQUE_RUNTIME_CALL` rather than
guessed at. The **combined** call is timed separately by
`beginRuntimeCall()`/`endRuntimeCall()` and is reported as combined - it is never
attributed to any one stage.

This is the honest answer for the current architecture. Separating them needs a
runtime-side change, which is out of P1 scope.

## 3. Clock and durations

- Timestamps come from `System.nanoTime()` - **monotonic**, so an NTP step, a
  timezone change or a user clock edit cannot produce a negative or inflated
  duration.
- The clock is **injectable**, so the tests use a hand-advanced fake clock and
  every duration assertion is exact and deterministic - no sleeps, no flakiness,
  no dependence on machine speed.
- A negative elapsed value is discarded, never recorded.
- `end()` without a matching `begin()` is ignored. A zero is never recorded,
  because a zero would be a fabricated measurement.

## 4. Privacy - enforced structurally

`JumiLatencyTrace` and `JumiLatencyLog` accept **no `String` parameter
anywhere**, and hold no text field. A transcript, a spoken reply, a tool
argument or a secret is therefore *unable* to reach the trace - this is a
property of the type signature, not a convention that could be forgotten.

`JumiLatencyTraceTest.privacyTests()` asserts this by reflection: no public
method takes or returns a text carrier, no field holds one, and no method takes
a `File`, `OutputStream`, `URL` or `Socket`.

The trace is also local-only: nothing is written to disk, a log file or the
network. `JumiLatencyLog` is a bounded in-memory ring of 20 turns, dropped when
the process dies.

## 5. Behaviour is unchanged

The diff is **purely additive**. Verified by inspection of the full diff:
- no existing line was deleted;
- no branch condition, permission check, execution path or state transition was
  modified;
- every instrumentation call is exception-safe and returns normally, so it
  cannot break the pipeline;
- no pipeline decision reads a trace value.

## 6. Test results (actual, this run)

Toolchain: **Kotlin 1.9.24** (the version pinned in `.github/workflows/android-build.yml`),
**JDK 17** (temurin equivalent).

```
JumiLatencyTraceTest: 38 passed, 0 failed        exit=0
JumiPipelineTest:     29 passed, 0 failed        exit=0   (pre-existing suite, regression check)
```

Full-module type-check (all 13 main sources compiled against `android.jar`,
API 34): **0 errors**.

The new CI step was executed exactly as written, from
`working-directory: platform/android-voice`, and passed.

## 7. What is NOT proven

Stated plainly, per the founder rules:

- **No on-device numbers.** No Android device or emulator is attached to this
  environment. There are **no Pixel 6 latency figures** in this change, and none
  are claimed. The instrumentation is what *produces* those numbers; it does not
  supply them.
- **The Android build was not run.** Gradle + AGP + the sherpa-onnx AAR are not
  available here, so `assembleDebug` was not executed and no APK was produced.
- **`RUNTIME_STARTUP` will report `NO_RUNTIME` on this build**, because `main`
  does not bundle an embedded CPython runtime. That is the correct, honest
  reading - not a measurement of zero.
- **Six source files could not be fetched** in this environment
  (`JumiMicForegroundService.kt`, `KwsEngine.kt`, `MainActivity.kt`,
  `JumiRecognitionService.kt`, `JumiVoiceInteractionService.kt`,
  `JumiVoiceInteractionSessionService.kt`). For the type-check they were
  replaced by local stubs outside the repository. This affects the *type-check
  environment only* - none of those files is modified by this branch, and the
  committed tree is unchanged for them.

## 8. Reproducing

```bash
cd platform/android-voice
kotlinc \
  app/src/main/java/dev/jumi/voice/JumiLatencyTrace.kt \
  app/src/test/java/dev/jumi/voice/JumiLatencyTraceTest.kt \
  -include-runtime -d /tmp/latency_test.jar
java -jar /tmp/latency_test.jar
```

## 9. Recommended next step

The three opaque stages are the largest unmeasured block of a turn. Measuring
them needs the runtime to report its own phase boundaries - a change to
`jumi_core`, and therefore a separate, founder-approved task. Until then this
instrumentation gives real capture, ASR, runtime-startup and TTS numbers, which
is enough to find the dominant cost on a real device.
