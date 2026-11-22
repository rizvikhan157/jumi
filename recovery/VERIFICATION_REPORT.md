# Jumi M0–M3 — Verification Report

**Verified:** 2026-11-22, in a clean workspace, from the byte-exact Drive archives.
**Verifier:** AI Engineer agent (independent of the agents that produced the milestones).
**Method:** every claim below is backed by a command that was actually run in this
session. Nothing is copied from a prior report.

---

## 0. Pack integrity

`Jumi_M0-M3_Recovery_Pack_2026-11-22.zip`

```
sha256  3faa77266b683c0f0b24135332ba461b6726756011e4319159573ec70d1c799a
size    945668 bytes
unzip -t  No errors detected in compressed data
entries  13 files
```

`sha256sum -c SHA256SUMS_RECOVERY_PACK.txt` → **11/11 OK**

```
jumi-m0-clean-foundation-v0.2.0.zip: OK
jumi-m0-local-baseline.bundle: OK
jumi-m0-release.sha256: OK
jumi-m1-local-core-v1.0.0.zip: OK
jumi-m1-local-baseline.bundle: OK
jumi-m1-release.sha256: OK
jumi-m2-brain-integration-v2.0.1.zip: OK
jumi-m2-v2.0.1.sha256: OK
jumi-m3-skills-foundation-v3.0.0-approved.zip: OK
jumi-m3-skills-foundation-v3.0.0-approved.bundle: OK
jumi-m3-v3.0.0-approved.sha256: OK
```

---

## 1. M0 — Clean Foundation v0.2.0 — **PASS**

| Check | Result |
|---|---|
| ZIP integrity (`unzip -t`) | PASS |
| SHA-256 vs manifest | PASS |
| `git bundle verify` | PASS — "records a complete history" |
| Fresh clone | PASS |
| ZIP tree == bundle tree | **IDENTICAL** (`diff -r` clean) |
| Tests | **22 passed** |
| `scripts/check_foundation.py` | PASS ×3 |

```
7e7409959433a2234ca17309ad8ee7e788f485bb  refs/heads/main (HEAD)
1324b2d80e5494df822412f88bf4b99b6e83bc48  refs/tags/m0-contract-v0.2.0
commits: 1
```

`check_foundation.py` output:

```
PASS: required M0 files present
PASS: Draft 2020-12 schema is valid
PASS: valid baseline and all negative contract probes behave as expected
NOTE: schema checks do not prove runtime permissions, safe filesystem handling, or security effectiveness.
```

### One test initially failed — root cause was environmental, not a source defect

First run: `1 failed, 21 passed` — `test_rejects_malformed_reminder_datetime`.

Diagnosis:

```
jsonschema 4.26.0
date-time in checkers: False
tomorrow ACCEPTED (bad)
```

`jsonschema` 4.26 no longer registers the `date-time` format checker unless the
`format` extra is installed. The schema is correct; the environment was not.

After `pip install "jsonschema[format]"`:

```
date-time registered: True
22 passed in 0.17s
```

**No source change was made.** This is a dependency-declaration gap, recorded as
D-4 in `DISCREPANCIES.md`.

---

## 2. M1 — Local Core v1.0.0 — **PASS**

| Check | Result |
|---|---|
| ZIP integrity | PASS |
| SHA-256 vs manifest | PASS |
| `git bundle verify` | PASS |
| Fresh clone | PASS |
| ZIP tree == bundle tree | **IDENTICAL** |
| Tests | **83 passed, 7 subtests passed** |

```
5077eaea06e3693434589a7d602319d78b387f74  refs/heads/main (HEAD)
64b9e075e20d07949dae656ee4e7e6f7c03ed2d6  refs/tags/m1-core-v1.0.0
commits: 1
```

Implementation present and substantive:

```
src/jumi_core/agent_runtime.py        34409 B
src/jumi_core/application.py          17719 B
src/jumi_core/execution_contract.py   21798 B
src/jumi_core/notes.py                16349 B
src/jumi_core/brain_adapter.py         1649 B
```

Test files: `test_agent_runtime`, `test_consolidated_security`,
`test_execution_contract`, `test_m0_plan_integration`, `test_notes`.

---

## 3. M2 — Brain Integration v2.0.1 — **PASS (history recovered)**

| Check | Result |
|---|---|
| ZIP integrity | PASS |
| SHA-256 vs manifest | PASS |
| v2.0.1 bundle present in ZIP `dist/` | **YES** |
| v2.0.1 bundle SHA-256 | **MATCHES** `6580b712…` |
| v2.0.1 wheel SHA-256 | **MATCHES** `47007039…` |
| `git bundle verify` | PASS |
| Tests at tag `m2-brain-v2.0.1` | **120 passed, 47 subtests passed** |

```
50e1f3d50b689630f4f478c24a2dc223f5bcecfc  refs/tags/m2-brain-v2.0.1  ← approved M2 baseline
c887230e0e1eead49d1470ff3e5ce36badc660f8  refs/tags/m2-brain-v2.0.0
```

```
50e1f3d50b689630f4f478c24a2dc223f5bcecfc
Jumi Audit Bot <audit@jumi.local>
Sun Nov 15 18:39:20 2026 +0000
chore(release): bump M2 package version to 2.0.1
```

`pyproject.toml` at that tag: `name = "jumi-core"`, `version = "2.0.1"`.

**The pack README says the v2.0.1 bundle was not included. That is wrong for the
pack** — it is inside `jumi-m2-brain-integration-v2.0.1.zip → dist/`, and its hash
matches the manifest exactly. See D-2.

---

## 4. M3 — Skills Foundation v3.0.0 approved — **PASS**

| Check | Result |
|---|---|
| ZIP integrity | PASS |
| SHA-256 vs manifest | PASS |
| Nested `SHA256SUMS.txt` (3 entries) | **3/3 OK** |
| Nested source ZIP SHA-256 | **MATCHES** `e9b742f9…` |
| Nested wheel SHA-256 | **MATCHES** `596396eb…` |
| `git bundle verify` | PASS — 9 refs, complete history |
| Fresh clone | PASS |
| Tests | **192 passed, 70 subtests passed** |

```
f7ea28d6602f00d317cc9c576d4ad1b467e95241  refs/heads/m3-skills-foundation (HEAD)
 e807e212b4be930687ed0737872764d6badfe1f1  refs/tags/m3-skills-foundation-v3.0.0-approved → f7ea28d
bd87eb868f394b29d0cb96f6aa855d2974fd659d  refs/tags/m3-skills-foundation-v3.0.0 → 7419bdf
commits: 8
```

**This exactly reproduces the founder-acceptance record**, which states
"Full suite: 192 passed, 70 subtests passed". Independent confirmation.

`v3.0.0 → v3.0.0-approved` differs by exactly one document:

```
 docs/M3_FOUNDER_ACCEPTANCE.md | 34 ++++++++++++++++++++++++++++++++++
 1 file changed, 34 insertions(+)
```

M3 adds over M2 v2.0.1: **31 files, +5241 / −163**, including
`src/jumi_core/skills/{registry,reminders,workspace}.py` and `tests/test_skills.py`.

---

## 5. History consistency

```
f7ea28d  (m3-…-approved)  docs: record founder acceptance and close M3 v3.0.0
7419bdf  (m3-…-v3.0.0)    docs(m3): record final release audit evidence
b13ac78                   complete(m3): harden local skills foundation v3.0.0
01c3371                   feat(m3): add bounded local skills foundation
50e1f3d  (m2-brain-v2.0.1) chore(release): bump M2 package version to 2.0.1
9b25cf7                   fix(security): validate localhost opt-in before endpoint parsing
c887230  (m2-brain-v2.0.0) Complete M2 brain integration foundation
5077eae  (m1-core-v1.0.0)  Complete Jumi M1 local core integration and verification
```

Linear, no merges, no rewritten parents. M1 → M2 → M3 is a clean chain.

**M0 is not in this chain.** `git cat-file -t 7e74099` inside the M3 clone returns
"could not get object info". M0 is an independent root commit. See D-1.

---

## 6. What was NOT verified

- No Android build was run. The M4 APK was not rebuilt or installed.
- No Pixel 6 device test was performed — no device is attached to this workspace.
- The M1 wheel (`jumi_m1_local_core-1.0.0-py3-none-any.whl`) is referenced by the
  M1 manifest but is **not present anywhere in the pack**. Its hash is recorded but
  the artifact itself is missing. See D-3.
- M2's `evidence/compileall_output.txt` is a 0-byte file in the approved tree.
  Recorded as an observation, not a failure — the M3 tree carries a populated
  `m3_compileall_output.txt`.
