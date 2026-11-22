# Jumi M4 — Gap Analysis and Continuation Roadmap

**Basis:** the actual source on `main` at `861cbe2a938e25e0530bb4affd928d044a4dbd09`,
read on 2026-11-22. Not from prior reports.

---

## 1. The seven-stage chain, honestly scored

| # | Stage | State | Evidence |
|---|---|---|---|
| 1 | Hear speech | **user-reported working** | founder report; not observed by this agent |
| 2 | Speech → transcript | **user-reported working** | founder report; `JumiAsr.kt` present |
| 3 | Reason about request | **NOT IMPLEMENTED on device** | `JumiRuntime.install()` returns `null` |
| 4 | Create typed plan | **NOT IMPLEMENTED on device** | no runtime → no plan |
| 5 | Execute permitted tools | **NOT IMPLEMENTED on device** | no runtime → no tools |
| 6 | Verify completion | **NOT IMPLEMENTED on device** | no runtime → no verification |
| 7 | Respond via TTS | **implemented** | `JumiTts.kt` (10379 B) |

**The honest summary: Jumi on the Pixel 6 currently hears, transcribes, and reads
the transcript back. It does not reason, plan, execute or verify.**

This is not a criticism of the voice work — the voice layer is genuinely good.
It is a statement about where the boundary currently sits.

---

## 2. Why stages 3–6 do not run

`JumiRuntime.kt`:

```kotlin
fun install(context: Context): JumiCoreBridge.VoiceTransport? {
    if (!hasEmbeddedPython()) {
        Log.i(TAG, "no embedded python in this build; voice execution stays unavailable")
        return null
    }
    ...
}

private fun hasEmbeddedPython(): Boolean = try {
    Class.forName("com.chaquopy.python.Python")
    true
} catch (t: Throwable) { false }
```

`app/build.gradle.kts` plugins block:

```kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
```

No Chaquopy. No `androidx.python`. Therefore `Class.forName` always throws,
`install()` always returns `null`, and the session reports
`JumiCoreBridge.Result.Unavailable`.

**The bridge is well designed.** It is deliberately reflective so the voice layer
compiles and ships without the runtime. The design is correct; the runtime is
simply absent. That is the single highest-value gap in the project.

---

## 3. What is already in place (do not rebuild)

- `JumiCoreBridge.kt` — the transport contract (`handle` / `confirm` / `decline`,
  `TransportReply(spoken, status, pendingToken)`). This is the seam.
- `JumiRuntime.kt` — reflective loader with a documented 3-step integration recipe
  in its own KDoc.
- `JumiAsr.kt`, `JumiEndpoint.kt`, `KwsEngine.kt`, `MicGate.kt`,
  `JumiMicForegroundService.kt` — the voice layer.
- `JumiTts.kt` — TTS.
- `BanglishNormalizer.kt` (10871 B) — Banglish handling.
- 5 Kotlin test files including `MicHandoffContractTest.kt` and
  `WakeWordContractTest.kt`.
- **M3 `jumi_core` v3.0.0** — 192 passing tests, `AgentRuntime`, skills registry,
  notes, reminders, workspace, plan schema, audit.

Everything needed for stages 3–6 already exists in Python. It is not connected.

---

## 4. Prioritized roadmap

### P0 — Embed the runtime (unblocks everything)

**Task:** add the Chaquopy plugin and bundle `jumi_core` v3.0.0.

**Dependencies:** none technical. Needs a decision (see §5).

**Acceptance criteria:**
- `JumiRuntime.install()` returns non-null on a Pixel 6.
- Logcat shows `embedded jumi_core runtime available`.
- A spoken "2 plus 2" produces a spoken "4" **from the calculator tool**, not an echo.
- The transcript log shows a plan with `status: ready` and one `calculator` step.

**Tests required:**
- Existing 5 Kotlin contract tests still pass.
- New instrumented test: `install()` non-null, `handle("2+2")` returns `status=ok`.
- M3's 192 Python tests still pass inside the embedded interpreter.

**Blocker:** APK size. Full APK is 481 MB; the lite build exists because of this.
Chaquopy + CPython adds ~15–25 MB per ABI. Must stay arm64-only for the lite build.

**Can be done without paid services:** yes.

---

### P1 — Voice latency profiling (measure before optimizing)

**Task:** instrument the pipeline with timestamps at each boundary.

**Dependencies:** P0 for the core stages; stages 1–2 can be profiled now.

**Acceptance criteria:** a single logcat line per turn:

```
JUMI_LATENCY wake=…ms speech_end=…ms asr_final=…ms core=…ms plan=…ms tool=…ms tts_first=…ms total=…ms
```

**Tests required:** none — this is instrumentation. Must not change behaviour.

**Blocker:** none. **This is the safest next task and can start immediately.**

---

### P2 — ASR quality matrix

**Task:** test Bangla / Banglish / English × short / long / noisy / screen-locked.

**Dependencies:** none.

**Acceptance criteria:** a table of word-error-rate per cell, and an explicit
statement of which models are actually bundled vs actually loaded.

**Blocker:** the Dev37b lite APK reportedly lacked English ASR assets. Must confirm
what ships before advertising a language.

---

### P3 — Bangla TTS

**Task:** verify Bangla output quality and latency.

**Dependencies:** none.

**Blocker:** Android TTS engine availability for `bn-BD` on the target device.

---

### P4 — Security regression suite on device

**Task:** prove the runtime rejects: unrestricted shell, arbitrary paths,
non-allowlisted tools, unconfirmed sensitive actions, malformed plans.

**Dependencies:** P0.

**Acceptance criteria:** each attack case is refused **on the device**, and the
refusal is written to the redacted JSONL audit log.

---

## 5. Decisions requiring founder approval

| # | Decision | Why it blocks |
|---|---|---|
| **D-A** | Chaquopy vs local service vs sidecar for embedding `jumi_core` | Determines the entire P0 shape |
| **D-B** | Accept M0 as a separate root, or graft later | Affects how history is presented |
| **D-C** | Approve the `jsonschema[format]` fix (D-4) | Security-relevant validation gap |
| **D-D** | Rebuild the missing M1 wheel, or leave it | Only affects artifact completeness |
| **D-E** | Whether the lite APK may grow by ~20 MB for the runtime | Device install constraint |

---

## 6. Recommended immediate next task

**P1 — voice latency instrumentation.**

It is safe, scoped, reversible, needs no paid service, does not touch working
voice behaviour, and produces the data needed to justify every later optimization.
It can be done on a separate branch without touching `main`.

P0 is higher value but is **blocked on decision D-A** and must not be started
until the embedding approach is chosen.
