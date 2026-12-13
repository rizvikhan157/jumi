# Jumi — Dependency & License Inventory

**Scope:** `platform/android-voice/app/src/main/python/jumi_runtime/` on
branch `feat/jumi-beast-architecture` at commit `bda9e05` (slice 5), updated
in slice 6 on 2026-12-14. License identifiers were verified at `f4440a0`
(slice 4); slice 5 added the in-app notices screen on top of `50691f6`;
slice 6 pinned all 22 pip versions on top of `bda9e05` (see the slice-6
record in §4 and §6).
Companion file: root `THIRD_PARTY_NOTICES.md` (created in slice 4).

---

## 1. Jumi's own Python code — standard library only (plus one guarded adapter)

Jumi's own runtime package (24 modules at `f4440a0`) imports only the Python
standard library:

```
__future__  collections  dataclasses  enum  hashlib  json  os  re  sqlite3
threading  time  types  typing  unicodedata
```

Verified by AST-scanning every `import` / `from` statement across all 24
modules in slice 4 (2026-12-14). The single exception is the guarded
`smolagents` import in `jumi_runtime/smolagents_model.py` (§2).

This used to be stated as "**Third-party runtime dependencies: ZERO**" for the
whole shipped APK. That claim is **no longer true of the APK**: since slice 3
the APK bundles a Chaquopy pip closure (§2, §4 slice-3 record,
`THIRD_PARTY_NOTICES.md`). The zero-dependency statement now applies only to
Jumi's own code as listed above — and the correction is recorded here rather
than quietly edited away.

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
| `sqlite3` | Durable memory/vault backends (slice 2) | PSF-2.0 |
| `os` / `threading` / `collections` / `types` | Host plumbing, safe primitives | PSF-2.0 |

Python itself is distributed under the **Python Software Foundation License
2.0**, which permits redistribution in binary form provided the license notice
is retained. Chaquopy bundles CPython into the APK; the PSF license identifier
now appears on the app's in-app third-party notices screen (slice 5, §5),
and the full PSF text must still ship in the APK before a public release.

---

## 2. Bundled dependency — smolagents and its pip closure

| Field | Value |
|---|---|
| Package | `smolagents` **1.23.0** (pinned since slice 3; all 22 pip entries pinned since slice 6) |
| Used in | `jumi_runtime/smolagents_model.py` only |
| Import style | **Guarded** — `try/except`, sets `ToolCallingAgent = None` / `available() == False` |
| Runtime requirement | **No, in a desktop/test interpreter** — the adapter degrades honestly. **Yes, in the APK** — Chaquopy pip-installs it into the phone build |
| License | Apache-2.0 (verified in upstream `LICENSE` at tag `v1.23.0` on 2026-12-14; PyPI metadata for 1.23.0 carries no license field) |
| Notice required | Yes — Apache-2.0 requires the license text and any NOTICE be preserved |

**Constraint enforced in code:** `ToolCallingAgent` only. `CodeAgent` is never
constructed. The module docstring states this as a permanent founder directive,
and the import line carries an inline comment to the same effect.

**Why the import stays guarded:** the gate must be testable in isolation. If
smolagents were a hard import, every security test would need it installed,
and a build without it would fail rather than degrade honestly.

**The full pip closure ships with it.** Because Chaquopy uses `--no-deps` (the
only way to keep the `hf-xet` native wheel out), `build.gradle.kts` lists the
closure by hand: 7 roots (`smolagents==1.23.0`, `pillow`, `pyyaml`, `rich`,
`jinja2`, `requests`, `huggingface_hub`) + 15 transitive packages = **22
`install(...)` entries** at `f4440a0`, each with its verified license in
`THIRD_PARTY_NOTICES.md`. All 22 entries are now pinned to exact versions
(slice 6; see the slice-6 record in §4 and §6).

---

## 3. Android / Kotlin dependencies

Declared in `platform/android-voice/app/build.gradle.kts` and
`build.gradle.kts`. These are the platform's own dependencies, not the
architecture milestone's additions.

| Dependency | License | Notice |
|---|---|---|
| AndroidX Core / AppCompat / Material / Lifecycle | Apache-2.0 | Yes |
| Kotlin standard library + kotlinx-coroutines | Apache-2.0 | Yes |
| Chaquopy plugin 16.0.0 (Python-for-Android) | MIT (plugin, verified 2026-12-14) + PSF-2.0 (CPython) | Yes — both |
| sherpa-onnx AAR 1.12.14 (pinned SHA-256, fetched by `scripts/fetch_deps.sh`) | Apache-2.0 (verified in upstream `LICENSE`, 2026-12-14) | Yes |
| Android SDK / platform APIs | Android SDK License | Yes |

Note: sherpa-onnx was missing from earlier revisions of this table; it is a
real shipped dependency (wake-word/ASR) and is recorded here from slice 4.

---

## 4. Framework patterns — no code imported

The nine audited sources contributed **design patterns, not code**. No source
file from any of them is vendored, copied, or linked.

| Source | License (audited) | Code imported? | Notice needed? |
|---|---|---|---|
| smolagents | Apache-2.0 | Adapter only (see §2) | Yes (if shipped) |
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
must ship with any public APK (see section 5; the in-app notices screen
was added in slice 5, but the full license texts are still not bundled).

**Slice 4 record (2026-12-14):** root `THIRD_PARTY_NOTICES.md` created with
PyPI-verified license identifiers for all 22 pip `install(...)` entries in
`build.gradle.kts` (2026-12-14), plus CPython/Chaquopy/AndroidX/Kotlin/
sherpa-onnx. This inventory's stale scope header, zero-dependencies claim and
§5/§6 statements were corrected to match slice-3 reality. At slice 4 the
in-app notices screen was still open (§5); pip versions were and remain
mostly unpinned (§6).

**Slice 5 record (2026-12-14):** in-app `ThirdPartyNoticesActivity` added,
reachable from MainActivity, showing the bundled copy of
`THIRD_PARTY_NOTICES.md` at `app/src/main/assets/third_party_notices.md`
(byte-identical to the repo-root file; guarded by
`test_beast_slice5.py`). The screen shows license identifiers only: the full
per-package license texts and upstream NOTICE files are still not bundled,
because 21 of the 22 pip entries are unpinned and their exact bundled
wheels' license files were not verifiably collected. That remains open
work before a public release (§5).

**Slice 6 record (2026-12-14):** all 22 pip `install(...)` entries pinned
to exact versions: `smolagents==1.23.0`, `pillow==11.0.0`, `pyyaml==6.0.3`,
`rich==15.0.0`, `jinja2==3.1.6`, `requests==2.34.2`,
`huggingface_hub==2.7.0`, `certifi==2026.11.20`,
`charset_normalizer==3.5.3`, `colorama==0.4.6`, `filelock==4.5.3`,
`fsspec==2026.9.0`, `idna==3.22`, `markdown-it-py==4.3.0`,
`markupsafe==3.0.3`, `mdurl==0.1.2`, `packaging==26.4`, `pygments==2.21.0`,
`python-dotenv==1.2.4`, `tqdm==4.70.1`, `typing-extensions==4.16.0`,
`urllib3==2.8.0`. These are the exact versions Chaquopy downloaded in CI
run 49145716980 (2026-12-13, both APK jobs succeeded; native entries via
Chaquopy cp311 Android wheels, the rest as `py3-none-any` wheels), and each
version's PyPI license metadata was re-verified on 2026-12-14 and matches
the slice-4 identifiers in `THIRD_PARTY_NOTICES.md` — no license changed,
no version was invented, and no entry needed an unpinned exception.
Pinning does not itself bundle the full license texts (§5).

---

## 5. Notice obligations for a shipped APK

1. **PSF-2.0** — CPython bundled by Chaquopy. Full license text required.
2. **Apache-2.0** — AndroidX, Kotlin, sherpa-onnx, smolagents/requests/
   huggingface_hub/packaging if bundled. License text plus any upstream
   `NOTICE` file.
3. **MIT / BSD / MPL-2.0** — Chaquopy plugin and the pip closure in
   `THIRD_PARTY_NOTICES.md`. License text per package.
4. **Android SDK License** — accepted at build time, not redistributed.

Since slice 4, the repo root carries `THIRD_PARTY_NOTICES.md` naming every
bundled component and its verified license identifier. Since slice 5, the
in-app notices screen (`ThirdPartyNoticesActivity`, opened from
MainActivity) shows a bundled copy of that file from
`app/src/main/assets/third_party_notices.md`, kept byte-identical to the
repo-root file by test. That closes the screen itself, but **not** this
section: the full license texts are still **not bundled** in the APK (the
screen shows license identifiers only) and must ship inside any public APK
before release. Slice 6 pinned all 22 pip versions (see the §4 slice-6
record), which makes collecting each pinned wheel's license files
verifiable, but pinning alone does not bundle them. Tests guard both
halves: `test_beast_slice4.py` checks every pip `install(...)` entry in
`build.gradle.kts` is named in `THIRD_PARTY_NOTICES.md`,
`test_beast_slice5.py` checks the bundled copy is identical, the
activity/manifest/MainActivity wiring exists, and neither document claims
the full texts are bundled, and `test_beast_slice6.py` checks every entry
is pinned to the recorded version and the build comment count is true.

---

## 6. Supply-chain posture

- **There IS a transitive Python tree now.** 22 hand-listed `install(...)`
  entries (7 roots + 15 transitive) are pip-installed by Chaquopy with
  `--no-deps`. Earlier revisions of this section claimed "zero packages /
  zero transitive risk"; that was true before slice 3 and is false of the
  current APK. Recorded, not hidden.
- **Count discrepancy (found 2026-12-14, reconciled in slice 6):** the
  comment in `build.gradle.kts` previously claimed "24 packages in the
  closure, minus hf-xet = 23 below", but only 22 `install(...)` entries
  were actually present. Slice 6 corrected the comment to the true count
  (22 entries: 7 roots + 15 transitive), and `test_beast_slice6.py` guards
  that the stated count matches the actual entries, so it cannot drift
  again silently.
- **All pip versions pinned (slice 6).** All 22 entries are pinned to exact
  versions (see the pin list in the §4 slice-6 record): the versions
  Chaquopy downloaded in the successful CI run 49145716980, re-verified
  against PyPI (license metadata unchanged from slice 4; pure-Python
  `py3-none-any` wheels, and cp311 Android wheels from Chaquopy for the
  native entries). Before slice 6 only `smolagents==1.23.0` was pinned and
  the other 21 resolved at APK-build time. The next step is collecting
  each pinned wheel's full license text/`NOTICE` into the APK — pinning
  alone does not bundle those texts (§5).
- **Deliberate exclusions:** `hf-xet` (11.5 MB native Rust wheel, lazy-imported
  only) and `numpy` (not imported by smolagents) are kept out by `--no-deps`
  plus the hand-listed closure.
- **No network in Jumi's own code.** `providers.py` ships no HTTP client and
  reads no API key; nothing in Jumi's runtime fetches a dependency at run
  time. (Bundled libraries such as `requests` are present in the APK only as
  part of smolagents' import closure; Jumi's code does not call them.)
- **No `eval`, no `exec`** in Jumi's own modules, and `CodeAgent` is never
  constructed (§2). `skills.py` explicitly refuses code loading; a skill is
  a declarative record referencing tools that already exist in the allowlist.
