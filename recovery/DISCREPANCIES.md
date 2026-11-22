# Jumi M0–M3 — Discrepancies and Open Questions

Everything here was found during independent verification on 2026-11-22.
Nothing was "fixed" — the approved releases are immutable. Each item states what
is true, what it affects, and what the founder needs to decide.

---

## D-1 — M0 is an orphan history (not an ancestor of M1–M3)

**Severity:** informational / structural

M0's root commit is `7e7409959433a2234ca17309ad8ee7e788f485bb`.
M1's root commit is `5077eaea06e3693434589a7d602319d78b387f74`.

```
$ git cat-file -t 7e7409959433a2234ca17309ad8ee7e788f485bb   # inside the M3 clone
fatal: git cat-file: could not get object info
```

M0 is a **separate root**, not a parent of M1. The M1 commit message says
"Complete Jumi M1 local core integration" and M1's `evidence/m0_schema_compatibility.txt`
shows M0's schema was carried forward — so the *content* lineage is real, but the
*commit* lineage is not.

**Impact:** you cannot `git log` from M3 back to M0. Restoring "the whole history"
means restoring two roots, not one.

**Decision needed:** accept two roots (recommended — it is the historical truth), or
have a future maintainer graft them with a documented merge commit on a new branch.
Do **not** rewrite either root.

---

## D-2 — The pack README understates what the pack contains

**Severity:** documentation error (in the pack, not in the code)

`README_RECOVERY_STATUS.txt` says:

> "The manifest references a v2.0.1 Git bundle and wheel, but those two exact
> artifacts were not found in the Library inventory and are NOT included."

**This is false for the pack.** Both are inside
`jumi-m2-brain-integration-v2.0.1.zip → dist/`, and both hashes match the manifest:

```
6580b712e0cdef34a6134d72b3f93ac9b3c7cea781620806b0df60e6dad1907b  dist/jumi-m2-brain-integration-v2.0.1.bundle
47007039c04d8c8444f8e0cd0d5ce241dcb658d90a26f5c539e2eb1262188b51  dist/jumi_core-2.0.1-py3-none-any.whl
```

The statement is true only of the **Drive root listing**, where those two files are
absent. The pack ZIP is complete.

**Impact:** none on recovery — M2 v2.0.1 is fully recoverable. But anyone reading
only the README would wrongly conclude M2 history was lost.

---

## D-3 — M1 wheel is genuinely missing

**Severity:** low (source is intact; only the built artifact is absent)

`jumi-m1-release.sha256` lists:

```
9794bdf3234038265643e5a975c114ebda508a832910161d907becacc5f540dc  jumi_m1_local_core-1.0.0-py3-none-any.whl
```

`find /workspace/recovery -name "*.whl"` → **no results**. The wheel is not in the
pack, not in the Drive root, and not in any nested ZIP.

**Impact:** the M1 wheel cannot be installed from the pack. The M1 **source** is
complete and its 83 tests pass, so the wheel can be rebuilt deterministically from
`pyproject.toml` if ever needed. The hash is preserved so a rebuild can be compared.

---

## D-4 — `jsonschema` format checking is not pinned

**Severity:** low, but it makes M0 look broken on a modern environment

M0's `requirements-dev.txt` is:

```
jsonschema>=4.18,<5
```

On `jsonschema` 4.26 the `date-time` format checker is not registered unless the
`format` extra is installed, so `test_rejects_malformed_reminder_datetime` fails
with `AssertionError: [] is not true` — the schema accepts `"tomorrow"` as a
`date-time`.

**This is not a schema bug.** The schema correctly declares
`"format": "date-time"`. The test is correct. The dependency declaration is
incomplete.

**Proposed fix (NOT applied — needs approval):** change to
`jsonschema[format]>=4.18,<5` on a fix branch, add a regression test asserting
`FormatChecker().checkers` contains `date-time`, and record before/after.

**Why it matters beyond M0:** if any future CI installs `jsonschema` without the
extra, the reminder `due_at` field silently stops being validated. That is a
security-relevant validation gap, not just a red test.

---

## D-5 — M2 `evidence/compileall_output.txt` is empty

**Severity:** cosmetic

In the approved M3 tree, `evidence/compileall_output.txt` is a 0-byte blob
(`e69de29bb2d1d6434b8b29ae775ad8c2e48c5391`). The populated equivalent is
`evidence/m3_compileall_output.txt` (17 B) and `evidence/compileall.txt` (40 B).

**Impact:** none. Recorded so nobody later reads the empty file as "compile failed".

---

## D-6 — GitHub `main` has no M0–M3 history at all

**Severity:** high — this is the actual recovery gap

Before this recovery, `rizvikhan157/jumi` contained:

- branches: `main`, `backup/pre-handover-2026-11-22`
- tags: `m4-voice-fix-dev33`, `m4-voice-fix-apk`, `jumi-m4-dev33`
- **zero** M0/M1/M2/M3 tags, **zero** `jumi_core` source

`main` is 100% Android voice work (`platform/android-voice/`, Kotlin).

**Impact:** the entire Python core existed only in Drive archives. A Drive loss
would have destroyed M0–M3. This recovery closes that gap.

---

## D-7 — `jumi_core` is still not wired into the Android voice pipeline

**Severity:** high — this is the M4 blocker

`JumiRuntime.kt` on `main`:

```kotlin
fun install(context: Context): JumiCoreBridge.VoiceTransport? {
    if (!hasEmbeddedPython()) {
        Log.i(TAG, "no embedded python in this build; voice execution stays unavailable")
        return null
    }
    ...
}
```

`app/build.gradle.kts` has **no** Chaquopy / `androidx.python` plugin — only
`com.android.application` and `org.jetbrains.kotlin.android`. So
`Class.forName("com.chaquopy.python.Python")` always throws, `install()` always
returns `null`, and the session reports `Result.Unavailable`.

**Impact:** the device hears speech and produces a transcript, then reads it back.
That is stage 1–2 of the seven-stage chain. Stages 3–6 (reason, plan, validate,
execute, verify) do not run on device. This is exactly the "transcript echo" the
founder warned about.

**Decision needed:** how to embed the runtime — Chaquopy plugin, a local service,
or a sidecar process. See the M4 roadmap.
