# Jumi — Engineering Roadmap (proposed)

**Snapshot:** 2026-11-22 — proposal only, no code written.

## Priority 1 — Voice speed and responsiveness

### Instrumentation first

Add a single `JumiLatency` trace object that records monotonic timestamps at
each boundary and emits one JSONL line per session:

| Marker | Boundary |
|---|---|
| `t_wake` | wake-word hit |
| `t_session` | voice session created |
| `t_mic_open` | AudioRecord started |
| `t_speech_end` | VAD/endpoint fired |
| `t_asr_start` / `t_asr_end` | ASR inference |
| `t_core_start` / `t_core_end` | Jumi Core round trip |
| `t_plan_validated` | AgentRuntime accepted plan |
| `t_tool_done` | tool execution finished |
| `t_tts_first_audio` | first TTS sample emitted |

Derived metrics: wake→session, speech-end→transcript, core latency, tool
latency, first-audio latency, total end-to-end.

### Likely bottlenecks (hypotheses, to be measured)

1. **ASR model load per session** — if `JumiAsr.load()` runs per session, the
   first transcript pays a multi-second cost. Fix: process-wide singleton,
   warm on service start.
2. **TTS cold start** — already addressed by the `JumiTts` singleton and
   `awaitReady()`; measure to confirm.
3. **Endpointing** — a fixed silence window trades latency against cutting
   the user off. Tune with real recordings, not by shortening blindly.
4. **Mic handoff** — `MicGate.awaitFree()` is bounded; measure the wait.

### Rules

- Do not reduce timeouts to gain speed.
- Do not sacrifice recognition accuracy.
- Every optimisation must show a before/after number from the trace.

## Priority 2 — Speech recognition quality

Test matrix, each run independently and recorded:

| Dimension | Cases |
|---|---|
| Language | Bangla, Banglish, English |
| Length | short command, long sentence |
| Delivery | natural pauses, fast speech |
| Environment | quiet, background noise |
| Device state | screen on, screen locked |

First establish **which models are actually bundled and loaded**. The lite
build has no English model; `JumiAsr.load("en")` must fail loudly rather than
silently fall back. Never advertise a language whose model is absent.

## Priority 3 — Jumi Core integration (blocked on D1)

Required flow, with the Android app never bypassing AgentRuntime:

```
speech → transcript → JumiCoreBridge.handle(transcript, locked)
      → jumi_core.voice_bridge.VoiceBridge
      → AgentRuntime: intent → typed plan → allowlist check
      → approval gate if sensitive
      → tool execution → postcondition verification
      → JSONL audit log
      → VoiceReply{spoken, status, pending_token}
      → TTS
```

The Kotlin side already models this correctly: `JumiCoreBridge.Result` has
`Ok`, `NeedsApproval`, `Refused`, `Unavailable`, and `JumiRuntime` returns
`null` when no embedded Python is present. The seam is right; the runtime is
missing.

Implementation steps once D1/D5 are decided:
1. Add Chaquopy (or chosen mechanism) to `app/build.gradle.kts`.
2. Copy `jumi_core` into `app/src/main/python/jumi_core/` — do not rewrite it.
3. Add `app/src/main/python/jumi_runtime/android_bridge.py` calling
   `jumi_core.voice_bridge.VoiceBridge` (never AgentRuntime directly).
4. Wire `JumiRuntime.install()` at app start.
5. Verify `Result.Unavailable` no longer occurs.

## Priority 4 — Intelligence and reasoning

Evaluate intent understanding, multi-step planning, clarification, context
retention, Bangla/Banglish reasoning, error recovery, tool selection, and
accurate result reporting. Never present model output as verified execution.

## Priority 5 — Real task execution

After Core integration: calculator, create/read/list/search notes, and any
other genuinely implemented and allowlisted tool. Verify every result against
its postcondition.

## Priority 6 — M4 acceptance gate

M4 closes only when all of the following pass on the physical Pixel 6:

- [ ] wake word reliable
- [ ] screen-locked voice interaction stable
- [ ] microphone recovery without manual toggling
- [ ] ASR quality tested across the matrix
- [ ] TTS reliable
- [ ] Jumi Core integrated
- [ ] real permitted tasks execute and verify
- [ ] security tests pass
- [ ] Pixel 6 acceptance run recorded
