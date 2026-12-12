# Jumi — Dependency & License Inventory

**Scope:** `platform/android-voice/app/src/main/python/jumi_runtime/` at
`agent/jumi-architecture-15day` (head `81a705d5`).

---

## 1. Python runtime dependencies

**Third-party runtime dependencies: ZERO.**

Every module imports only the Python standard library:

```
__future__  dataclasses  enum  hashlib  json  re  time  typing  unicodedata
```

Verified by scanning every `import` / `from` statement across all 14 modules.
There is no `requirements.txt` for the runtime because there is nothing to
install. This is a deliberate constraint: an APK ships the interpreter, and
every added package is added attack surface plus added megabytes.

### Standard library modules used, and why

| Module | Used for | License |
|---|---|---|
| `hashlib` | Approval-ledger key derivation (SHA-256) | PSF-2.0 |
| `json` | Canonical argument serialisation for binding | PSF-2.0 |
| `time` | Monotonic clock for grant expiry | PSF-2.0 |
| `re` | Banglish token detection, redaction patterns | PSF-2.0 |
| `unicodedata` | Bangla script range detection | PSF-2.0 |
| `dataclasses` | Frozen records throughout | PSF-2.0 |
| `enum` | The 11-value status vocabulary | PSF-2.0 |
| `typing` | Protocol seams | PSF-2.0 |

Python itself is distributed under the **Python Software Foundation License
2.0**, which permits redistribution in binary form provided the license notice
is retained. Chaquopy bundles CPython into the APK; the PSF notice must appear
in the app's third-party notices screen.

---

## 2. Optional dependency — smolagents

| Field | Value |
|---|---|
| Package | `smolagents` |
| Used in | `jumi_runtime/smolagents_model.py` only |
| Import style | **Guarded** — `try/except ImportError`, sets `ToolCallingAgent = None` |
| Runtime requirement | **No.** `available()` returns `False` and the adapter raises a clear error |
| License | Apache-2.0 |
| Notice required | Yes — Apache-2.0 requires the NOTICE file and license text be preserved |

**Constraint enforced in code:** `ToolCallingAgent` only. `CodeAgent` is never
constructed. The module docstring states this as a permanent founder directive,
and the import line carries an inline comment to the same effect.

**Why it is optional:** the gate must be testable in isolation. If smolagents
were a hard dependency, every security test would need it installed, and a
build without it would fail rather than degrade honestly.

---

## 3. Android / Kotlin dependencies

Declared in `platform/android-voice/app/build.gradle.kts` and
`build.gradle.kts`. These are the platform's own dependencies, not the
architecture milestone's additions — **no new Gradle dependency was added by
this milestone.**

| Dependency | License | Notice |
|---|---|---|
| AndroidX Core / AppCompat / Lifecycle | Apache-2.0 | Yes |
| Kotlin standard library | Apache-2.0 | Yes |
| Chaquopy (Python-for-Android) | MIT (plugin) + PSF-2.0 (CPython) | Yes — both |
| Android SDK / platform APIs | Android SDK License | Yes |

---

## 4. Framework patterns — no code imported

The nine audited sources contributed **design patterns, not code**. No source
file from any of them is vendored, copied, or linked.

| Source | License (audited) | Code imported? | Notice needed? |
|---|---|---|---|
| smolagents | Apache-2.0 | Adapter only, optional | Yes (if shipped) |
| LangGraph | MIT | **No** — pattern reimplemented | No |
| Hermes Agent | MIT | **No** — pattern reimplemented | No |
| Agno | MPL-2.0 | **No** | No |
| Goose | Apache-2.0 | **No** | No |
| OpenClaw | MIT | **No** | No |
| OpenHands | MIT | **No** | No |
| OpenManus | MIT | **No** | No |
| Agent Zero | MIT | **No** | No |

**Caveat, stated plainly:** these license values are recorded from the projects'
published license files at audit time. They were **not** re-verified against a
pinned commit in this run, because no source was vendored — so no license
obligation attaches. If any of these is later vendored, its license must be
re-audited at the exact pinned commit before merge.

**Slice 3 reuse record (2026-12-12):** the one component actually reused
as a library is **smolagents 1.23.0 (Apache-2.0)**, pulled by Chaquopy pip
(`platform/android-voice/app/build.gradle.kts`) into the APK, and used only
through Jumi's own adapter (`jumi_runtime/smolagents_model.py`), which
constructs `ToolCallingAgent` and never `CodeAgent`. Its tools only RECORD
model proposals; Jumi's allowlist/policy gate, single-use approvals and
verifier still decide everything outside the model. Hermes Agent, OpenClaw
and Goose were **not** vendored or copied in slice 3 - only their patterns
informed modules written here - because their agent loops were not audited
at a pinned commit for compatibility with Jumi's model-only-proposes gate.
Their exact-commit license re-audit (per the caveat above) remains required
before any future vendoring. License text + upstream NOTICE for smolagents
must ship with any public APK (see section 5; the in-app third-party-notices
screen is still an open item).

---

## 5. Notice obligations for a shipped APK

1. **PSF-2.0** — CPython bundled by Chaquopy. Full license text required.
2. **Apache-2.0** — AndroidX, Kotlin, and smolagents if bundled. License text
   plus any upstream `NOTICE` file.
3. **MIT** — Chaquopy Gradle plugin. License text.
4. **Android SDK License** — accepted at build time, not redistributed.

A `THIRD_PARTY_NOTICES` screen is **not yet implemented**. It is required before
any public release. Recorded as an open item, not as done.

---

## 6. Supply-chain posture

- **No transitive Python tree.** Zero packages means zero transitive risk.
- **No network at runtime.** Nothing fetches a dependency at run time.
- **No dynamic import.** `skills.py` explicitly refuses code loading; a skill is
  a declarative record referencing tools that already exist in the allowlist.
- **No `eval`, no `exec`.** Verified by grep across all modules.
