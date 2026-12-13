# Jumi — Third-Party Notices

Date of license verification: **2026-12-14** (slice 4, branch
`feat/jumi-beast-architecture`, base commit `f4440a0`). The in-app notices
screen described in limit 1 below was added in slice 5 (base commit
`50691f6`, 2026-12-14). Pip versions were pinned in slice 6 (base commit
`bda9e05`, 2026-12-14) to the exact versions downloaded in CI run
49145716980 and re-verified against PyPI on 2026-12-14; the license
identifiers below are the slice-4 verification, re-checked for the pinned
versions in slice 6.

This file lists the third-party components bundled into the Android APK and
the license identifier verified for each. It is maintained alongside
`docs/DEPENDENCY_LICENSE_INVENTORY.md`, which records *why* each component is
present and which open-source projects contributed patterns only (no code).

## Important limits — read this first

1. **The in-app screen now exists, but the full license texts are not bundled.**
   Since slice 5 (`ThirdPartyNoticesActivity`), the app shows a bundled copy
   of this file (`app/src/main/assets/third_party_notices.md`, kept
   byte-identical to this repo-root file by `test_beast_slice5.py`). That
   copy lists names and verified license identifiers only. The full license
   texts (plus any upstream `NOTICE` file, e.g. Apache-2.0) are **not bundled**
   in the APK yet and must ship inside a public APK before release — see
   `docs/DEPENDENCY_LICENSE_INVENTORY.md` §5. Nothing here claims otherwise:
   the screen being implemented does not mean the full texts are bundled.
2. **All 22 pip entries are version-pinned** in
   `platform/android-voice/app/build.gradle.kts` (slice 6, base commit
   `bda9e05`). The pinned versions are the exact versions Chaquopy
   downloaded in CI run 49145716980 (2026-12-13; APK jobs succeeded for
   arm64 and armeabi-v7a) and re-verified against PyPI on 2026-12-14:
   pure-Python entries ship `py3-none-any` wheels, and the native entries
   (`pillow`, `pyyaml`, `markupsafe`) downloaded Chaquopy's cp311 Android
   wheels in that run. Pinning makes the bundled set reproducible, but it
   does **not** by itself bundle the full license texts: collecting each
   pinned wheel's `LICENSE`/`NOTICE` into the APK is still open work
   before a public release.
3. **22 `install(...)` entries** exist in `build.gradle.kts` (7 roots +
   15 transitive, listed below). The build-file comment previously claimed
   "23 below", which did not match the 22 entries actually present; that
   count discrepancy was reconciled in slice 6 and the comment now states
   the true count (guarded by `test_beast_slice6.py`).
4. **No model weights are bundled by this slice.** The on-device LLM slot is
   empty until a real Jumi-1 runner and weights exist. ASR/KWS model assets
   fetched by `platform/android-voice/scripts/fetch_deps.sh` are not committed
   to this repo; their notices must be added before shipping an APK that
   contains them.

## Bundled Python packages (Chaquopy pip, `--no-deps` manual closure)

License identifiers were read from PyPI package metadata on 2026-12-14
(`license` / `license_expression` / License classifiers). Where PyPI metadata
carries no license field, the upstream `LICENSE` file at the pinned/tagged
source was checked instead and is noted.

| Package | Role in build file | License (verified 2026-12-14) |
|---|---|---|
| `smolagents` **1.23.0** (pinned) | Root. Used only via `jumi_runtime/smolagents_model.py` (`ToolCallingAgent` only, never `CodeAgent`) | **Apache-2.0** — PyPI metadata has no license field; verified in upstream `LICENSE` at tag `v1.23.0` |
| `pillow` **11.0.0** (pinned) | Root | MIT-CMU (PyPI `license_expression`) |
| `pyyaml` **6.0.3** (pinned) | Root, listed explicitly because smolagents 1.23.0 omits it from `Requires-Dist` while `agents.py` imports `yaml` | MIT |
| `rich` **15.0.0** (pinned) | Root | MIT |
| `jinja2` **3.1.6** (pinned) | Root | BSD-3-Clause — upstream `LICENSE.txt` is the 3-clause BSD text (PyPI classifier: BSD License) |
| `requests` **2.34.2** (pinned) | Root | Apache-2.0 |
| `huggingface_hub` **2.7.0** (pinned) | Root | Apache-2.0 |
| `certifi` **2026.11.20** (pinned) | Transitive (manual closure, `--no-deps`) | MPL-2.0 |
| `charset_normalizer` **3.5.3** (pinned) | Transitive | MIT |
| `colorama` **0.4.6** (pinned) | Transitive | BSD — PyPI classifier "BSD License"; upstream `LICENSE.txt` (master) governs |
| `filelock` **4.5.3** (pinned) | Transitive | MIT (PyPI `license_expression`) |
| `fsspec` **2026.9.0** (pinned) | Transitive | BSD-3-Clause (PyPI `license_expression`) |
| `idna` **3.22** (pinned) | Transitive | BSD-3-Clause (PyPI `license_expression`) |
| `markdown-it-py` **4.3.0** (pinned) | Transitive | MIT (PyPI classifier; ships `LICENSE` + `LICENSE.markdown-it`) |
| `markupsafe` **3.0.3** (pinned) | Transitive | BSD-3-Clause (PyPI `license_expression`) |
| `mdurl` **0.1.2** (pinned) | Transitive | MIT |
| `packaging` **26.4** (pinned) | Transitive | Apache-2.0 OR BSD-2-Clause (PyPI `license_expression`) |
| `pygments` **2.21.0** (pinned) | Transitive | BSD-2-Clause (PyPI `license_expression`) |
| `python-dotenv` **1.2.4** (pinned) | Transitive (also a base `Requires-Dist` of smolagents 1.23.0) | BSD-3-Clause |
| `tqdm` **4.70.1** (pinned) | Transitive | MPL-2.0 AND MIT |
| `typing-extensions` **4.16.0** (pinned) | Transitive | PSF-2.0 (PyPI `license_expression`) |
| `urllib3` **2.8.0** (pinned) | Transitive | MIT (PyPI `license_expression`) |

Deliberately **excluded** (not bundled, therefore no notice obligation):
`hf-xet` (native Rust wheel, lazy-imported only) and `numpy` (not imported by
smolagents). See the comments in `build.gradle.kts`.

## Platform components

| Component | License | Notes |
|---|---|---|
| CPython 3.11 (bundled by Chaquopy) | Python Software Foundation License 2.0 (PSF-2.0) | Full PSF text must ship in the APK notices |
| Chaquopy Gradle plugin 16.0.0 | MIT (verified in upstream `LICENSE.txt` / repo license, 2026-12-14) | CPython itself is PSF-2.0, above |
| AndroidX Core / AppCompat / Material / Lifecycle (versions in `build.gradle.kts`) | Apache-2.0 | Plus upstream NOTICE if present |
| Kotlin standard library + kotlinx-coroutines | Apache-2.0 |  |
| sherpa-onnx Android AAR 1.12.14 (pinned SHA-256 in `scripts/fetch_deps.sh`) | Apache-2.0 (verified in upstream `LICENSE`) | AAR is a build input fetched by `fetch_deps.sh`, not committed |
| Android SDK / platform APIs | Android SDK License | Accepted at build time; not redistributed |

## Pattern-only sources — no code imported, no notice obligation

Hermes Agent, OpenClaw, Goose, LangGraph, Agno, OpenHands, OpenManus and
Agent Zero informed design patterns only. No source file from any of them is
vendored, copied or linked in this repo (see inventory §4). If any of them is
vendored in future, its license must be re-audited at the exact pinned commit
before merge and this file must be updated in the same change.

## Jumi's own code

Original code in this repository is not listed here. Jumi's own Python runtime
(`jumi_runtime/`, 24 modules at `f4440a0`) imports only the Python standard
library, plus `smolagents` through the single guarded adapter named above.
