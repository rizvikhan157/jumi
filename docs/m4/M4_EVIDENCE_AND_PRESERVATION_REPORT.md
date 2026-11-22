# M4 — Evidence & Preservation Report

**Date:** 2026-11-22
**Companion documents:** `P1_F3_SECURITY_POLICY_AUDIT.md`, `P2_REAL_BRAIN_ADAPTER_PREP.md`,
`P6_WINDOWS_PAIRING_FOUNDATION.md`

---

## 1. Preservation state (verified this session)

| Ref | SHA | Verified how | Status |
|---|---|---|---|
| `main` | `861cbe2a938e25e0530bb4affd928d044a4dbd09` | GitHub API `GET /git/refs/heads/main` | **UNCHANGED** |
| `spike/d-a-chaquopy-feasibility` | `1ba6677` | not re-pointed; no writes to it this session | **UNCHANGED** |
| `backup/pre-handover-2026-11-22` | `fd55d00` | not touched | **UNCHANGED** |
| `recovery/m0-m3-2026-11-22` | `aaddfd1` | not touched | **UNCHANGED** |

**No merge was performed. No branch was deleted or force-pushed. No history rewritten.**
The Dev37 working Android build and all voice code are untouched: this session added only
`docs/m4/*.md` files on new branches.

---

## 2. M3 baseline re-verification

The founder-approved baseline was re-run in this session from the recovered clone
(`recovery/verify/m3`, tag `m3-skills-foundation-v3.0.0-approved`):

```
$ cd recovery/verify/m3 && PYTHONPATH=src python3 -m pytest -q
192 passed, 70 subtests passed in 1.54s
```

This **matches** the founder-acceptance record (192 tests + 70 subtests). The M3
approved baseline is intact and reproducible.

### 2.1 A different suite — do not conflate

The **spike** tree carries its own suite:

```
$ cd spike/chaquopy && PYTHONPATH=python python3 -m pytest tests/ -q
22 passed, 2 xfailed in 0.07s
```

**22 passed / 2 xfailed is the D-A spike suite. It is NOT the M3 baseline and must
never be quoted as evidence that M3 passes.** They are different test sets in
different trees.

---

## 3. Findings — F1 / F2 / F3

All three were reproduced in **both** the spike tree and the founder-approved M3
v3.0.0 tree, which means **they are inherited from the approved baseline, not
introduced by the D-A spike.**

| ID | Finding | Spike tree | M3 approved | Severity |
|---|---|---|---|---|
| **F1** | `_run_calculator` never logs to `ActionLogger` | reproduced | reproduced | medium |
| **F2** | Unsupported intent returns `failed`, not `blocked` | reproduced | reproduced | low–medium |
| **F3** | All builtins `requires_confirmation=False` → gate unreachable | reproduced | reproduced | **high (policy)** |

### F1 evidence

```
F1: calculate 2+2  ->  status: succeeded | result: 4 | audit file exists: False
after `list notes` ->  audit file exists: True | bytes: 1410
```
A successful, user-reported action leaves no audit record.

### F2 evidence

```
"please book me a flight to Tokyo" -> status: failed
error: plan validation failed: PlanValidationError
```
Policy refusal is reported as a malfunction.

### F3 evidence

```
F3: confirmation matrix
  jumi.calculator        risk=low  read_only=True   confirm=False  scope=calculation.evaluate
  jumi.notes             risk=low  read_only=False  confirm=False  scope=notes.read_write
  jumi.reminders         risk=low  read_only=False  confirm=False  scope=reminders.create
  jumi.workspace_files   risk=low  read_only=True   confirm=False  scope=workspace.read
```
The `confirm` branch of `AgentRuntime._permission` is correct and tested but no shipped
tool can reach it.

---

## 4. Additional finding — TOCTOU double brain call (NEW)

The brain is invoked **twice per utterance**: once by `VoiceBridge._preflight` for the
gate, once by `AgentRuntime.run` for execution. The two answers need not agree.

```
=== locked device, brain flips read -> write between calls ===
  status: succeeded | calls: 2 | note files: ['/tmp/.../notes/n1.json']
```

**A write committed while the device was locked, and reported as successful.**

Not exploitable with the deterministic `MockBrainAdapter`; becomes live the moment a
non-deterministic LLM sits behind `BrainAdapter` — i.e. exactly what P2 proposes.
Full analysis in `P1_F3_SECURITY_POLICY_AUDIT.md` §5.

---

## 5. What is verified vs. what is assumed

### Verified by execution in this session
* M3 baseline: 192 + 70 passing.
* Spike suite: 22 passed, 2 xfailed.
* F1, F2, F3 reproduced in both trees.
* TOCTOU write-on-locked-device reproduced (both plan shapes).
* Confirmation gate works when the flag is set (legacy path).
* M0 multi-step path does not consult `requires_confirmation`.
* `main` SHA unchanged, read back from GitHub after all work.

### NOT verified — stated as limitation, not as success
* **D-A Chaquopy bridge on a real device: BLOCKED.** No Pixel 6, no adb, no Android
  SDK in this sandbox. CI green proves *compilation and packaging*, never the bridge.
  D-A remains unverified.
* No real model inference was run (no API calls, no downloads, no training).
* No ASR, TTS or latency measurement was performed.
* The Android voice pipeline was not executed at all.

---

## 6. Blockers

| # | Blocker | Owner |
|---|---|---|
| B1 | **D-A device verification** — needs the founder's Pixel 6 + the 8-step logcat procedure | Founder |
| B2 | F3 policy matrix approval (P1 §2) | Founder |
| B3 | Per-tool `requires_confirmation` schema change (P1 §2.1) | Founder |
| B4 | TOCTOU fix authorisation (P1 §5) — touches the security boundary | Founder |
| B5 | P2 real brain needs a model decision: local / user API key / hybrid | Founder |

**These tests do not satisfy the D-A acceptance gate.** D-A stays unverified until a
real Pixel 6 run confirms the bridge.

---

## 7. Non-negotiables honoured

| Rule | Status |
|---|---|
| No data loss | honoured — additive docs only |
| No overwriting existing work | honoured |
| No fabricated test results | honoured — every figure from a real run above |
| No unverified completion claims | honoured — D-A marked BLOCKED |
| No paid services / GPU / model downloads | honoured — none used |
| No destructive operations | honoured — no force push, no branch delete |
| Preserve all existing M4 voice progress | honoured — no voice file touched |
| Do not modify `requires_confirmation` | honoured — unchanged in both trees |
| No merge into `main` | honoured |
