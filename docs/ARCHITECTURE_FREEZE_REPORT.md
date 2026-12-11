# Jumi — Architecture Freeze Report

**Date:** 2026-12-11
**Branch:** `agent/jumi-architecture-15day`
**Head at audit:** `81a705d5b99cae1ab3ca4e56740c2854b632f616`
**Base:** S2 head `c29fc6aa06f42a3d446468bbaf1ae22266d57560`

---

## 1. Repository safety verification

### Ref verification (read-only API)

| Ref | Expected | Observed | Status |
|---|---|---|---|
| `main` | `861cbe2a` | **`5b5c83bf`** | ⚠️ **MOVED** |
| `spike/d-a-chaquopy-feasibility` | `1ba6677d` | `1ba6677d` | ✅ |
| `backup/pre-handover-2026-11-22` | `fd55d000` | `fd55d000` | ✅ |
| `recovery/m0-m3-2026-11-22` | `aaddfd1a` | `aaddfd1a` | ✅ |
| `p1/f3-security-policy-audit` | `abfde560` | `abfde560` | ✅ |
| `p2/real-brain-adapter-prep` | `a8643abf` | `a8643abf` | ✅ |
| `p6/windows-pairing-foundation` | `5532e526` | `5532e526` | ✅ |
| `remediation/m3-security-audit` | `86f75adc` | `86f75adc` | ✅ |
| `audit/m3-independent-security-audit` | `9d237904` | `9d237904` | ✅ |
| `remediation/m4-d4-f1-f2` | `5d459f7b` | `5d459f7b` | ✅ |
| `remediation/m4-f3-tool-policy` | `89d6c8f8` | `89d6c8f8` | ✅ |
| `remediation/m4-f3-policy-hardening` | `9ee536b3` | **`365b64dd`** | ⚠️ **MOVED** |

### ⚠️ Two refs moved — reported, not touched

**`main` moved `861cbe2a` → `5b5c83bf`** (25 commits ahead of the original).
**`remediation/m4-f3-policy-hardening` moved `9ee536b3` → `365b64dd`.**

I did **not** cause either move and did **not** touch either ref. Both are
recorded here because the mission brief listed them as expected-unchanged, and
a silent discrepancy is worse than a reported one. **The founder should confirm
whether these moves were intended.** No merge, reset, delete or force-push was
performed on any branch.

### Tag verification

`tags/baseline-861cbe2` → resolves to `861cbe2a938e25e0530bb4affd928d044a4dbd09`. ✅

### Branch ancestry — the decisive check

`GITHUB_COMPARE_TWO_COMMITS` with base `c29fc6aa` and head `81a705d5`:

```
status: ahead   ahead_by: 5   behind_by: 0
```

**`behind_by: 0` proves `agent/jumi-architecture-15day` is a true descendant of
the verified S2 head.** It was not based on empty `main`. The branch already
existed with 5 commits of prior work, so it was **continued, not recreated**.

### Backup

No local bundle covered `861cbe2a` or `c29fc6aa`. Created an independent ref:

```
refs/heads/backup/s2-c29fc6a → c29fc6aa06f42a3d446468bbaf1ae22266d57560
```

This is a new ref only. It changes no existing branch.

---

## 2. What was verified, not assumed

The prior commits claimed a working architecture. I did not take that on trust —
I downloaded all 14 runtime modules and both test files, then ran them:

```
$ PYTHONPATH=. python3 -m pytest tests -q
96 passed in 0.13s
```

**96 tests pass, verified in this run.** The full runtime imports cleanly
(`import jumi_runtime` → OK) across 2329 lines.

---

## 3. Security probes — 12/12 as designed

Run against the real `GatedExecutor`, `Allowlist`, `ApprovalLedger` and
`NoteStore`:

| # | Probe | Result | Correct? |
|---|---|---|---|
| 1 | Unknown tool `rm_rf` | `blocked` | ✅ fail-closed |
| 2 | Risky tool, no grant | `needs_confirmation` | ✅ |
| 3 | Risky tool, valid grant | `succeeded` | ✅ |
| 4 | **Replay the same grant** | `needs_confirmation` | ✅ single-use |
| 5 | **Grant for different args** | `needs_confirmation` | ✅ arg-bound |
| 6 | Safe tool | `succeeded` | ✅ |
| 7 | Extra argument | `failed` | ⚠️ see below |
| 8 | `forbidden_action` | `refused` | ✅ never success |
| 9 | Notes actually written | `1` | ✅ only the granted one |
| 10 | Redact API key | `[REDACTED_KEY]` | ✅ |
| 11 | Redact PEM header | `[REDACTED_PEM]` | ✅ |
| 12 | Default provider | `UnconfiguredProvider` | ✅ honest default |

### Finding from probe 7 — a real gap

An extra argument returns **`failed`**, not `blocked`. The typed registry has
`validate_args()` which would reject it cleanly, but **`GatedExecutor` does not
call it** — the bad argument reaches the handler and raises `TypeError`, which
is caught and mapped to `FAILED`.

**Impact:** low. The call does not execute (the handler raises before doing
work), so nothing unsafe happens. But the status is less precise than it should
be, and a caller cannot distinguish "bad arguments" from "tool error" without
parsing the reason string. **Recorded as an open item, not fixed** — this
milestone is architecture freeze, and changing the executor's status mapping
would alter behaviour the 96 tests currently pin.

---

## 4. Deliverables produced

| Deliverable | File | Status |
|---|---|---|
| Architecture diagram + layer map | `docs/ARCHITECTURE.md` | ✅ |
| Component & interface contracts | `docs/INTERFACE_CONTRACTS.md` | ✅ |
| Dependency & license inventory | `docs/DEPENDENCY_LICENSE_INVENTORY.md` | ✅ |
| Test report (actual results) | this document §2 | ✅ |
| Commit hashes & changed files | this document §5 | ✅ |
| Blockers & limitations | this document §6 | ✅ |
| Jumi-1 integration instructions | `docs/JUMI1_INTEGRATION.md` | ✅ |
| Android APK build evidence | — | ❌ **BLOCKED** |

---

## 5. Changed files in this milestone

Documentation only. **No runtime source file was modified.**

```
docs/ARCHITECTURE.md                    (new)
docs/INTERFACE_CONTRACTS.md             (new)
docs/DEPENDENCY_LICENSE_INVENTORY.md    (new)
docs/JUMI1_INTEGRATION.md               (new)
docs/ARCHITECTURE_FREEZE_REPORT.md      (new)
```

The 14 runtime modules and 2 test files are **unchanged** from `81a705d5`.

---

## 6. Blockers and limitations

### BLOCKED — Android APK build

**No Android SDK, no Gradle, no `adb` in this environment.** Verified:

```
$ which gradle adb sdkmanager   → (nothing)
$ find / -name sdkmanager       → (nothing)
$ java -version                 → openjdk 17.0.21  (JVM present, SDK absent)
```

**No APK was built. No Kotlin type-check was substituted for one.** The
`android-build.yml` CI workflow exists and is the correct path to a real APK,
but I did not trigger it in this run.

### BLOCKED — device verification

D-A remains blocked pending the founder's Pixel 6 test. Nothing here proves
Chaquopy startup, the Kotlin→Python hop, cold-start time or memory use.

### The brain is still not a brain

The shipped default is `UnconfiguredProvider`, which proposes nothing and
answers "no model configured". `ScriptedProvider` is a **test double** that
replays canned proposals. **No reasoning capability is claimed anywhere.**

### Other limitations

1. **`platform.py` is an interface + in-memory reference**, not a working
   Windows or robotics transport.
2. **No disk persistence** — memory and checkpoints are RAM-only, by design.
3. **`THIRD_PARTY_NOTICES` screen not implemented** — required before release.
4. **Probe 7 status imprecision** (§3).
5. **Framework licenses recorded from published files**, not re-verified at a
   pinned commit — acceptable only because no code was vendored.

---

## 7. Readiness for Jumi-1 fine-tuning

**The architecture is ready as a seam; it is not ready as a product.**

What is ready: `ModelProvider` is a one-method contract, `CallableProvider`
adapts any function, and the gate/verifier sit outside the model so a fine-tuned
model cannot bypass them. Dropping in Jumi-1 changes one constructor argument.

What is not ready: no APK, no device verification, no real provider, no
persistence. See `docs/JUMI1_INTEGRATION.md` for the exact integration steps.
