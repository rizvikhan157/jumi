# D-A — Chaquopy Feasibility Spike

**Date:** 2026-11-22
**Branch:** `spike/d-a-chaquopy-feasibility` (created from `main` @ `861cbe2a938e25e0530bb4affd928d044a4dbd09`)
**Scope:** Is Chaquopy a viable way to run `jumi_core` inside the Jumi Android app?
**Verdict:** **VIABLE — proceed to a real Android-toolchain build.** No architecture pivot needed.

---

## 1. What was actually done

| Step | Result |
|---|---|
| Compatibility audit (Chaquopy ↔ AGP ↔ Python ↔ minSdk) | **PASS** — see §2 |
| Dependency audit of `jumi_core` v3.0.0 | **PASS** — zero third-party dependencies |
| M3 baseline test run (unmodified source) | **PASS** — 192 passed, 70 subtests |
| M3 source left untouched | **VERIFIED** — `git status --porcelain` empty |
| Kotlin → Python → structured reply PoC | **PASS** — 22 tests, 2 documented xfails |
| Security boundary preserved through the bridge | **PASS** — see §4 |
| Real Gradle/Chaquopy build | **NOT DONE** — no Android SDK in this sandbox (§6) |

---

## 2. Compatibility audit

The project's toolchain, read from `main`:

| Component | Project value | Chaquopy 17.2 requirement | Verdict |
|---|---|---|---|
| Android Gradle Plugin | `8.5.2` | 7.3 – 9.5 | ✅ |
| Kotlin | `1.9.24` | (independent) | ✅ |
| `minSdk` | `26` | ≥ 24 | ✅ |
| `compileSdk` / `targetSdk` | `34` | (independent) | ✅ |
| JDK | `17` | 17 | ✅ |
| Python | 3.10 – 3.15 supported | — | ✅ |
| `abiFilters` | `arm64-v8a` (+ `armeabi-v7a` non-lite) | both supported | ✅ |

**Chaquopy 17.2 is the correct pin** for this project: it is the first release
covering AGP 8.5.x, and it still supports `armeabi-v7a` (needed by the non-lite
build). Chaquopy 16.1 tops out at AGP 8.13 but only reaches Python 3.13; 17.2 is
the safer choice and is what the spike assumes.

### Dependency audit — the decisive finding

`jumi_core` v3.0.0 declares `dependencies = []` in `pyproject.toml`, and the
imports confirm it. Every module used is CPython standard library:

```
__future__ ast contextlib copy dataclasses datetime errno hashlib
importlib json math operator os pathlib re socket stat tempfile
threading types typing urllib uuid
```

There is **no numpy, no pydantic, no jsonschema, no sqlite3, no compiled
extension**. This is the single most important fact for the decision: Chaquopy's
usual pain — building wheels for native packages — does not apply here. The
Python payload is pure source, so the only size cost is the interpreter itself.

`urllib`/`socket` appear only in `openai_compatible_brain.py`, which the voice
path does not use (the spike brain is `MockBrainAdapter`). No network is opened
by the bridge.

---

## 3. What was built

Three files, all new, none modifying M3:

| File | Purpose |
|---|---|
| `python/jumi_core/voice_bridge.py` | The seam `JumiCoreBridge.kt` already declares but which **did not exist in M3 v3.0.0** |
| `python/jumi_runtime/android_bridge.py` | The module `JumiRuntime.kt` resolves (`jumi_runtime.android_bridge`) |
| `tests/test_voice_bridge.py` | 24 tests over the seam |

### The missing module

`JumiCoreBridge.kt` documents that the Android app must call
`jumi_core.voice_bridge.VoiceBridge`, and `JumiRuntime.kt` resolves
`jumi_runtime.android_bridge`. **Neither module existed.** The Kotlin side was
written against a Python contract that was never implemented — which is the
concrete reason `JumiRuntime.install()` returns `null` beyond the missing
Chaquopy plugin. Adding the plugin alone would not have made the voice path
work; it would have failed at `getModule("jumi_runtime.android_bridge")`.

### Design of the seam

`VoiceBridge` carries a transcript in and a rendered reply out. It never builds
a plan, never chooses a tool, never grants a permission, never performs a side
effect. All of that stays in `AgentRuntime`.

The one place it inspects a plan is a **gate**, not an authorization: it looks
at the candidate plan to decide whether to defer for confirmation or refuse on a
locked device. `confirm()` deliberately re-runs the whole instruction through
`AgentRuntime.run()`, which re-validates the plan, re-checks the permission and
re-binds the digest. A gate that could be bypassed by calling `confirm()`
directly would be worthless, so it re-does everything.

---

## 4. Security boundary — verified, not assumed

| Property | Test | Result |
|---|---|---|
| Full contract chain logged for note runs | `test_note_run_writes_full_audit_chain` | ✅ |
| User payload never reaches the audit log | `test_audit_log_never_contains_user_payload` | ✅ |
| Denied scope blocks execution | `test_denied_tool_is_blocked_even_though_plan_is_valid` | ✅ |
| Denied scope issues no confirmation token | `test_denied_tool_issues_no_confirmation_token` | ✅ |
| Locked device refuses single-step write | `test_locked_device_refuses_single_step_write` | ✅ |
| Locked device refuses multi-step write | `test_multi_step_write_is_refused_when_locked` | ✅ |
| Locked device still allows reads | `test_locked_device_allows_read` | ✅ |
| Confirmation token is single-use | `test_token_is_single_use` | ✅ |
| Confirmation refused on locked device | `test_confirm_on_locked_device_refuses` | ✅ |
| Decline executes nothing | `test_decline_discards_without_executing` | ✅ |
| Unsupported intent never claims success | `test_unsupported_instruction_never_claims_success` | ✅ |

**No unrestricted execution, no security bypass, no weakening for speed.**

### Bug found and fixed in the spike itself

`_m0_tools()` returned M0 plan-schema names (`note_create`) while `WRITE_TOOLS`
holds runtime names (`create_note`). The locked-device check therefore **never
matched a multi-step write**, and a locked phone would have executed it. Fixed
with an explicit `_M0_TO_RUNTIME` map mirroring `AgentRuntime.M0_TOOL_MAP`, and
covered by `test_multi_step_write_is_refused_when_locked`.

This is worth noting for the real integration: the two tool vocabularies are a
standing trap, and any new code that inspects plans must map between them.

---

## 5. Findings in M3 v3.0.0 (reported, not fixed)

These are **pre-existing gaps in the approved M3 release**, reproduced directly
against unmodified M3 source. They are recorded as `xfail(strict=True)` so they
cannot be silently forgotten. Fixing them is out of scope for a feasibility
spike and would mean editing an approved release.

### F1 — Calculator executions write no audit log

`AgentRuntime._run_calculator` calls `LocalAgentContract.execute` directly and
returns without touching `ActionLogger`. Reproduced:

```
rt.run('calculate 2+2')  -> status: succeeded, result: 4
audit file               -> DOES NOT EXIST
rt.run('list notes')     -> audit file now 1410 bytes
```

A successful calculation leaves **zero** audit entries. This violates the stated
architecture (instruction → plan → permission → execute → verify → JSONL audit)
for the calculator tool specifically. The note and skill paths are unaffected.

**Severity:** medium. No security bypass — the calculation is still validated and
independently verified — but the audit trail has a hole exactly where the
simplest tool is.

### F2 — Unsupported intent reports `failed`, not `blocked`

`MockBrainAdapter` returns tool `<unsupported-operation>`, which fails
`RuntimePlan.from_candidate` before any permission decision exists. `_failure`
then has no permission object and defaults to `failed`. The reply is still
honest ("Nothing was changed") and nothing executes, but the status vocabulary
conflates "refused by policy" with "broke". Matters for telemetry and for the
voice layer's choice of wording.

### F3 — The confirmation gate is unreachable as shipped

Every skill in `SkillRegistry.builtins()` sets `requires_confirmation=False`:

```
jumi.calculator      confirm=False
jumi.notes           confirm=False
jumi.reminders       confirm=False
jumi.workspace_files confirm=False
```

So no shipped tool can ever produce a `needs_confirmation` reply. The gate is
implemented and proven correct in the spike (via a synthetic definition), but
**as shipped it protects nothing**. The brief requires "sensitive actions
require explicit confirmation"; today no action is classified sensitive.

**Severity:** high for the M4 acceptance criteria, low for the spike. This is a
policy decision for the founder, not a bug to patch silently.

---

## 6. What this spike did NOT prove

Stated plainly, because the brief forbids unverified completion claims:

1. **No real Gradle/Chaquopy build was run.** This sandbox has no Android SDK
   (`sdkmanager` absent, no `ANDROID_HOME`). JDK 17 was installed and the Python
   side was fully exercised, but the Gradle plugin, the AAR, the interpreter
   packaging and the APK size delta are **unverified**. The compatibility matrix
   in §2 is documentation-based, not build-based.
2. **No device test.** No Pixel 6, no adb. Every device claim in the project
   remains user-reported.
3. **No intelligence.** The spike brain is `MockBrainAdapter` — deterministic
   pattern matching, no model inference. It proves transport, permission
   boundary and audit logging. It does **not** prove reasoning, and the rendered
   reply is a template, not generated language. Do not read this as "Jumi Core
   is integrated".
4. **APK size delta unknown.** Chaquopy adds "several MB per ABI" per its docs.
   The lite APK is already ~111 MB; the real number must be measured on a build.
5. **Startup cost unknown.** Interpreter initialisation on first call is the
   main latency risk for the voice path and cannot be measured without a device.

---

## 7. Recommendation

**Proceed with Chaquopy.** The dependency audit removes the usual blocker, the
toolchain is compatible, and the security boundary survives the seam intact.

**Next step — before P1 latency instrumentation:**

> Run a real Android-toolchain build of this branch in CI (the existing
> `android-build.yml` already has the SDK, Gradle 8.7 and JDK 17), with the
> Chaquopy plugin applied and these three files under `app/src/main/python/`.
> Measure: (a) does it build, (b) APK size delta, (c) cold-start interpreter
> time on the Pixel 6.

Rationale for ordering: P1 profiles the voice pipeline end-to-end. If the
runtime is embedded, interpreter cold-start is part of that pipeline and must be
in the baseline measurement — profiling first and embedding second would mean
profiling twice. The build is also the cheapest way to falsify the one
assumption this spike could not test.

**Do not** mark M4 complete on the strength of this spike. Stages 3–6 of the
seven-stage chain (reason → plan → execute → verify) are now *reachable* but not
*yet running on a device*.

---

## 8. Reproducing

```bash
# M3 baseline (unmodified)
cd <m3-checkout> && PYTHONPATH=src python3 -m pytest -q
# -> 192 passed, 70 subtests passed

# Spike
cd spike/chaquopy && PYTHONPATH=python python3 -m pytest tests/ -q
# -> 22 passed, 2 xfailed
```

The two xfails are F1 and F2 above. `strict=True` means they will fail loudly if
M3 is ever fixed, prompting removal of the marker.

---

## 9. Files and blast radius

| Path | Change |
|---|---|
| `spike/chaquopy/python/jumi_core/voice_bridge.py` | new |
| `spike/chaquopy/python/jumi_runtime/android_bridge.py` | new |
| `spike/chaquopy/tests/test_voice_bridge.py` | new |
| `spike/chaquopy/FEASIBILITY_REPORT.md` | new (this file) |

**`main` was not modified. The current working Android voice build was not
modified. No existing voice recognition code was touched. No M3 source file was
edited. No APK was replaced. No paid service, GPU or model download was used.**
