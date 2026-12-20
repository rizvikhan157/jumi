# Jumi — Dependency & License Inventory

**Scope:** `platform/android-voice/app/src/main/python/jumi_runtime/` on
branch `feat/jumi-beast-architecture` at commit `29dbbb8` (slice 60), updated
in slice 61 on 2026-12-15. License identifiers were verified at `f4440a0`
(slice 4); slice 5 added the in-app notices screen on top of `50691f6`;
slice 6 pinned all 22 pip versions on top of `bda9e05`; slice 7 bundled
the full license texts of the 22 pinned pip packages on top of `043d0c3`;
slice 8 bundled the full license texts of the four platform components on
top of `ef586ee`; slice 9 added the ASR/KWS model-asset license record
(Appendix 3 to the notices) on top of `9f2211b` (see the slice-9 record
in section 4 and section 5); slice 10 added the Hermes/OpenClaw/Goose
exact-commit reuse audit on top of `ebdac0d` (see the slice-10 record in
section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 11 excluded the
unverified English whisper-small.en asset from all CI APK builds on top
of `958fb61` (see the slice-11 record in section 4); slice 12 added the
Hermes `approval/` module file-level audit on top of `01668f6` (see the
slice-12 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 13 added the
Hermes `skills/` content-format comparison against `jumi_runtime/skills.py`
on top of `c061132` (see the slice-13 record in section 4); slice 14 added the
declarative `instructions`/`tags`/`examples` adaptation in `jumi_runtime/skills.py`,
patterned on the Hermes skills format, on top of `37012a0` (see the slice-14 record
in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 15 added the
English ASR licensed-conversion feasibility audit (audit only, no
download/conversion) on top of `2df8eb9` (see the slice-15 record in
section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 16 added the
on-device Jumi-1 runner feasibility audit (audit only, no
runner/weights) on top of `b6651db` (see the slice-16 record in
section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 17 closed the
loaded/file-presence gap in `jumi_runtime/on_device_llm.py` only (no
runner/weights, no manifest expansion) on top of `ff06c73` (see the
slice-17 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 18 added the
MediaPipe LlmInference pin-level audit (audit only, no
runner/integration) on top of `15ff92d` (see the slice-18 record in
section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 19 added the
LiteRT-LM pin-level audit (audit only, no runner/integration) on top of `afb113e`
(see the slice-19 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 20 added the
ONNX Runtime GenAI pin-level audit (audit only, no runner/integration) on top of `4226f51`
(see the slice-20 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 21 added the
llama.cpp Android-route file-level audit (audit only, no runner/integration) on top of `f77629e`
(see the slice-21 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 22 added the
llama.cpp native-boundary + shipped-subtree audit (audit only, no
runner/integration) on top of `c6a13bc` (see the slice-22 record in
section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 23 added the
KleidiAI license/provenance + llama-common download/http trim-surface
audit (audit only, no runner/integration) on top of `317b255`
(see the slice-23 record in section 4 and
`docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 24 added the ggml
abort-callback implementation + file-lock direction audit (audit
only, no runner/integration) on top of `2f1c191` (see the
slice-24 record in section 4 and
`docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 25 added the
sherpa-onnx + llama.cpp coexistence audit (audit only, no
runner/integration) on top of `6bc5738` (see the slice-25 record in
section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 26 added the
Chaquopy packaged-.so evidence + sherpa-side OpenMP evidence +
armeabi-v7a decision-preparation audit (audit only, no
runner/integration, no flavor change) on top of `6b4d09c` (see the
slice-26 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`);
slice 27 added the llama.cpp pin-vs-fresh-HEAD delta assessment
(audit only, pin NOT moved, KEEP-PIN verdict) on top of `6e3921e`
(see the slice-27 record in section 4 and
`docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 28 added the onnxruntime
prebuilt provenance/source-level OpenMP evidence audit (audit only,
no binary fetched, chain ends at the missing Android recipe) on top
of `03cf950` (see the slice-28 record in section 4 and
`docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 29 added the prebuilt ONNX
Runtime MIT attribution to the bundled notices (license attribution
only, no new component integrated) on top of `5c6661b` (see the
slice-29 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 30 added the
LiteRT-LM pin-vs-fresh-HEAD delta assessment (audit only, pin NOT moved, KEEP-PIN
verdict) on top of `5d60e1c` (see the slice-30 record in section 4 and
`docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 31 added the
ONNX Runtime GenAI pin-vs-fresh-HEAD delta assessment
(audit only, pin NOT moved, KEEP-PIN verdict) on top of `8045afd`
(see the slice-31 record in section 4 and
`docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 32 added the
sherpa-onnx pin-vs-fresh-HEAD delta assessment
(audit only, pin NOT moved, NEW-PIN-CANDIDATE-NEEDS-REAUDIT verdict) on top of `e29e4b6`
(see the slice-32 record in section 4 and
`docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 33 added the sherpa-onnx candidate
v2.0.4 re-audit (audit only, pin NOT moved) on top of `a89545e` (see the
slice-33 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 34
added the sherpa-onnx upgrade preflight (audit only, pin NOT moved,
PREFLIGHT-READY verdict) on top of `82ada56` (see the slice-34 record in
section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 35 executed the
sherpa-onnx upgrade to v2.0.4 (pin moved with recomputed SHA-256,
sherpa AAR already-shipped runtime version-upgraded, not newly
integrated) on top of `e94adef` (see the slice-35 record in section 4
and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 36 added the English ASR
licensed-conversion re-check vs shipped sherpa 2.0.4 (audit only, no
download/conversion) on top of `fc688ac` (see the slice-36 record in
section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 37 added the
merged lite-APK binary/manifest inspection (audit only) on top of
`3b9aa69` (see the slice-37 record in section 4 and
`docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 38 added the
pip-dependency-supply + 16KB-shim fix-feasibility audit (audit only,
no Gradle/runtime change) on top of `ceabd6d` (see the slice-38 record
in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 39 added the
pip-companion exact-pin/license preflight + Chaquopy 16.1.0 16KB-shim
option-(1) check (audit only, no Gradle/pin change, option (1) GO) on top of
`edbc971` (see the slice-39 record in section 4 and
`docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 40 EXECUTED the
pip companion supply fix preflight-ready in slice 39 (exactly 3
`install()` lines for `chaquopy-libjpeg==1.5.3`,
`chaquopy-freetype==2.9.1`, `chaquopy-libyaml==0.2.5` under the
preserved `--no-deps`, notices 22 -> 25 pip entries with the three
full license texts, Chaquopy plugin still 16.0.0 — no plugin bump
in this slice) on top of `0b08941` (see the slice-40 record in
section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 41 EXECUTED the
Chaquopy plugin bump 16.0.0 -> 16.1.0 (commit
`0500374981298fb3a8e5879b56afd64f4b9bc9e0`, plugin-coordinate-only,
notices repointed with license texts byte-identical, pip block
unchanged) on top of `6e72d31` (see the slice-41 record in
section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 42 EXECUTED the
freetype build-1 exact-URL pin (arm64 `libfreetype.so` LOAD 0x10000
scoped to the lite APK; FTL text unchanged; libz system-supply
verdict, no packaged provider) on top of `5624173` (see the
slice-42 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); slice 43 added the llama.cpp rank-1 text-only runner integration execution-ready plan (audit only, no integration, pin NOT moved) on top of `b34e20c` (see the slice-43 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 44 EXECUTED the llama.cpp rank-1 Route A text-only runner integration (vendored source-only subtree at exact pin `261cd49c...`, Jumi-owned JNI bridge `jumi_llama_jni.cpp`, KleidiAI OFF, arm64-v8a only, armeabi-v7a without llama) on top of `94a798d` (see the slice-44 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 45 added the weights/runtime-proof execution-ready plan (audit only, no GGUF/weights/training/decode advancement, conditions (a)-runtime and (b) transferred from slice 44, libomp Appendix-2 residual decided for the later slice) on top of `328dce9` (see the slice-45 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 46 EXECUTED the weights/runtime-proof host execution (conditions (a)-runtime and (b) proven on host over the pinned test GGUF, libomp Appendix-2 entry added, slot loaded=False unchanged) on top of `b722cd2` (see the slice-46 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 47 added the merged-lite notices proof (merged-APK asset proof for the slice-46 libomp Appendix-2 entry) and the slice-46 artifact-variance evidence record (evidence only, no runtime/code/notices-content change) on top of `cbff13b` (see the slice-47 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 48 added the lock-layer audit plus the scoped-memory and Jumi Network permission-book foundation (stdlib only, RAM only, no transport, no persistence wiring) on top of `c867936` (see the slice-48 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 49 added the Router tier labels plus the shared-project LangGraph-style flow over the slice-48 permission book and scoped store (labels only, no new weights, no transport) on top of `b3f6e9c` (see the slice-49 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 50 added the skill manifest/permission gate over the existing skills registry and policy table (visible declared permissions, sensitive access denied by default, content-free auditable decisions, stdlib only, checker only - shipped turn path not rewired) on top of `0db70db` (see the slice-50 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 51 added the shipped-turn-path wiring of the router, the skill manifest gate, the scoped memory store and the shared-project flow into the orchestrator/Android bridge turn path (router label every turn with permission_gate_required preserved, manifest gate before claimed-tool execution most-restrictive-wins, scoped project/shared/temporary memory beside the legacy pool, check-only shared-project engagement through the slice-48 ledger, stdlib only, no transport) on top of `9ae2608` (see the slice-51 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 52 added durable shared books across bridge invocations (host-supplied shared scoped-memory/network-ledger/shared-flow books or a host-chosen stdlib SQLite snapshot via `configure_storage(..., shared_books_path)`/`configure_shared_books`, default stays per-invocation RAM with nothing written, stdlib only, no transport) on top of `b008fd2` (see the slice-52 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 53 added bridge host lifecycle API for shared projects (host-invoked `start_shared_project`/`check_shared_project`/`approve_shared_project`/`create_shared_space`/`grant_shared_project`/`sync_shared_project`/`revoke_shared_project`/`shared_project_status` over the installed durable books, fail-closed `no_shared_books` with no host supply, never from transcript text, content-free returns, persisted after every mutation, stdlib only, no transport) on top of `f57c664` (see the slice-53 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 54 added Kotlin host parity wrappers for the slice-53 lifecycle API (typed `callAttr` passthroughs `startSharedProject`/`checkSharedProject`/`approveSharedProject`/`createSharedSpace`/`grantSharedProject`/`syncSharedProject`/`revokeSharedProject`/`sharedProjectStatus` in both Kotlin hosts returning the content-free `SharedProjectReply`, host-invoked only, never from transcript text, no new UI/transport, no Python behaviour change) on top of `f8571db` (see the slice-54 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 55 added bridge single-grant revoke surface (host-invoked `revoke_shared_grant` by grant id over the installed durable books, grantor-only through the existing ledger revoke, fail-closed unknown_grant/foreign_grant/grant_id_required, content-free and persisted after a successful revoke, stdlib only, no transport) on top of `ccc5f9a` (see the slice-55 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 56 added bridge owner-forget surface (host-invoked `forget_shared_project_entry` for one registered peer PROJECT sync entry over the installed durable books, configured-owner only through the existing author-keyed store forget, fail-closed unknown_entry/foreign_entry/entry_id_required/forget_denied, content-free and persisted after a successful forget, stdlib only, no transport) on top of `8300d46` (see the slice-56 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 57 added pairing/transport MVP design (audit/design only, no network code, manual QR/code handoff of signed envelopes recommended, READY implementation plan recorded) on top of `b8e0562` (see the slice-57 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 58 added signed-envelope pairing/transport implementation (SIGNED-ENVELOPE-PAIRING, manual QR/code handoff only, no sockets/relay/permission, snapshot v2 reading v1) on top of `54697d0` (see the slice-58 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 59 added the minimal UI caller surface (`SharedProjectsActivity` over the existing `SharedProjectTransport` wrappers in both Kotlin hosts, manual envelope handoff as copied text only, no new channel/permission/dependency) on top of `97ab4d0` (see the slice-59 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 60 added peer-side forget symmetry (signed-envelope forget propagation with author-side id translation, receiver mirror-only addressing, cleanup still propagating after revoke, same manual QR/code handoff, no new channel/permission/dependency) on top of `8e76c01` (see the slice-60 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`). slice 61 added the Midnight Ownership UI/UX + colour slice (single-source theme tokens, outcome-first home over the host-only `ui_home_status` surface, restyled existing screens, J+node vector icon; memory view-only, Zozo honestly deferred, no fabricated counts) on top of `29dbbb8` (see the slice-61 record in section 4 and `docs/OPEN_SOURCE_REUSE_AUDIT.md`).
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
and since slice 8 the full PSF-2.0 text bundled by Chaquopy 16.0.0
(CPython 3.11.10, from python/cpython tag v3.11.10) ships in that
screen's Appendix 2.

---

## 2. Bundled dependency — smolagents and its pip closure

| Field | Value |
|---|---|
| Package | `smolagents` **1.23.0** (pinned since slice 3; all 25 pip entries pinned — the original 22 since slice 6 plus the 3 Chaquopy companions added in slice 40) |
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
| sherpa-onnx AAR 2.0.4 (pinned SHA-256, fetched by `scripts/fetch_deps.sh`; upgraded from 1.12.14 in slice 35) | Apache-2.0 (verified in upstream `LICENSE`, 2026-12-14) | Yes |
| Prebuilt ONNX Runtime 1.28.2 `libonnxruntime.so` (consumed by the sherpa-onnx v2.0.4 pin via csukuangfj/onnxruntime-libs v1.28.2 release, commit `5cc3d2e84d9eade2562cf29a93fa3a520a75ca57`; upstream microsoft/onnxruntime v1.28.2 commit `33ca9628233dc8f002435e868d4c2e9f82766ca1`, LICENSE MIT blob `48bc6bb4996ac924359e8e28b9ae88970e5ed3fc`, 1073 bytes byte-identical to v1.17.1) | MIT (upstream; ort-libs tag itself has no LICENSE — slices 28/33) | Yes — full text in Appendix 2 to `THIRD_PARTY_NOTICES.md` and in the APK asset copy (slice 29 text, repointed to 1.28.2 in slice 35); binary-internal provenance beyond arm64 still unproven (arm64 readelf/nm slice 35) |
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
published license files at audit time. For Hermes Agent, OpenClaw and Goose
they have now been re-verified at exact pinned commits in slice 10 (see the
slice-10 record below and `docs/OPEN_SOURCE_REUSE_AUDIT.md`); for the other
pattern sources they were **not** re-verified against a pinned commit,
because no source was vendored — so no license obligation attaches. If any
of these is later vendored, its license must be re-audited at the exact
pinned commit before merge.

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
was added in slice 5, and smolagents' full Apache-2.0 text was bundled
from its pinned wheel in slice 7).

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

**Slice 7 record (2026-12-14):** the full license text(s) of each of the
22 pinned pip packages were collected from the exact pinned wheel on PyPI
(2026-12-14; each wheel's SHA-256 verified against its PyPI digest; one
package at a time, wheels deleted after extraction, no wheel committed)
and bundled verbatim in the appendix to `THIRD_PARTY_NOTICES.md` and in
the APK asset copy, so `ThirdPartyNoticesActivity` now displays them.
Per package (wheel -> dist-info license file(s) reproduced):
- `smolagents==1.23.0` - bundled from PyPI wheel `smolagents-1.23.0-py3-none-any.whl` (`licenses/LICENSE`).
- `pillow==11.0.0` - bundled from PyPI wheel `pillow-11.0.0-cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64.whl` (`LICENSE`).
- `pyyaml==6.0.3` - bundled from PyPI wheel `pyyaml-6.0.3-cp311-cp311-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` (`licenses/LICENSE`).
- `rich==15.0.0` - bundled from PyPI wheel `rich-15.0.0-py3-none-any.whl` (`licenses/LICENSE`).
- `jinja2==3.1.6` - bundled from PyPI wheel `jinja2-3.1.6-py3-none-any.whl` (`licenses/LICENSE.txt`).
- `requests==2.34.2` - bundled from PyPI wheel `requests-2.34.2-py3-none-any.whl` (`licenses/LICENSE`, `licenses/NOTICE`).
- `huggingface_hub==2.7.0` - bundled from PyPI wheel `huggingface_hub-2.7.0-py3-none-any.whl` (`licenses/LICENSE`).
- `certifi==2026.11.20` - bundled from PyPI wheel `certifi-2026.11.20-py3-none-any.whl` (`licenses/LICENSE`).
- `charset_normalizer==3.5.3` - bundled from PyPI wheel `charset_normalizer-3.5.3-cp311-cp311-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl` (`licenses/LICENSE`).
- `colorama==0.4.6` - bundled from PyPI wheel `colorama-0.4.6-py2.py3-none-any.whl` (`licenses/LICENSE.txt`).
- `filelock==4.5.3` - bundled from PyPI wheel `filelock-4.5.3-py3-none-any.whl` (`licenses/LICENSE`).
- `fsspec==2026.9.0` - bundled from PyPI wheel `fsspec-2026.9.0-py3-none-any.whl` (`licenses/LICENSE`).
- `idna==3.22` - bundled from PyPI wheel `idna-3.22-py3-none-any.whl` (`licenses/LICENSE.md`).
- `markdown-it-py==4.3.0` - bundled from PyPI wheel `markdown_it_py-4.3.0-py3-none-any.whl` (`licenses/LICENSE`, `licenses/LICENSE.markdown-it`).
- `markupsafe==3.0.3` - bundled from PyPI wheel `markupsafe-3.0.3-cp311-cp311-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` (`licenses/LICENSE.txt`).
- `mdurl==0.1.2` - bundled from PyPI wheel `mdurl-0.1.2-py3-none-any.whl` (`LICENSE`).
- `packaging==26.4` - bundled from PyPI wheel `packaging-26.4-py3-none-any.whl` (`licenses/LICENSE`, `licenses/LICENSE.APACHE`, `licenses/LICENSE.BSD`).
- `pygments==2.21.0` - bundled from PyPI wheel `pygments-2.21.0-py3-none-any.whl` (`licenses/LICENSE`).
- `python-dotenv==1.2.4` - bundled from PyPI wheel `python_dotenv-1.2.4-py3-none-any.whl` (`licenses/LICENSE`).
- `tqdm==4.70.1` - bundled from PyPI wheel `tqdm-4.70.1-py3-none-any.whl` (`licenses/LICENCE`).
- `typing-extensions==4.16.0` - bundled from PyPI wheel `typing_extensions-4.16.0-py3-none-any.whl` (`licenses/LICENSE`).
- `urllib3==2.8.0` - bundled from PyPI wheel `urllib3-2.8.0-py3-none-any.whl` (`licenses/LICENSE.txt`).
No package needed an exception: every pinned wheel ships at least one
license file under `.dist-info`. `requests` also ships a `NOTICE` file,
bundled in its section; no other pinned wheel lists a NOTICE license
file in its dist-info metadata. Platform components (CPython PSF-2.0,
Chaquopy plugin, AndroidX/Kotlin, sherpa-onnx) remain identifier-only
and their full texts still must ship before a public release (section 5).
Guarded by `test_beast_slice7.py`.

**Slice 8 record (2026-12-14):** the full license texts of the four
platform components slice 7 left identifier-only were collected
2026-12-14 from the exact release sources below and bundled verbatim in
Appendix 2 to `THIRD_PARTY_NOTICES.md` and in the APK asset copy. No
component needed an exception.
- CPython 3.11.10 (PSF-2.0) - bundled from python/cpython `LICENSE` at
  release tag v3.11.10. Chaquopy 16.0.0's release notes (2024-10-15)
  state its runtime Python versions were updated to 3.11.10 for the
  3.11 line; this build requests `version = "3.11"`, so 3.11.10 is the
  exact bundled patch release. This is not the typing-extensions
  PSF-2.0 text from slice 7 (a different package).
- Chaquopy plugin 16.0.0 (MIT) - bundled from chaquo/chaquopy
  `LICENSE.txt` at tag 16.0.0. No NOTICE file exists at that tag
  (HTTP 404 probe, 2026-12-14).
- AndroidX/Kotlin group (Apache-2.0), scoped to the direct components
  already listed in section 3 and the platform table: core-ktx 1.13.1,
  appcompat 1.7.0, material 1.12.0, lifecycle-service 2.8.4, Kotlin
  standard library 1.9.24, kotlinx-coroutines-android 1.8.1. Each exact
  artifact's shipped POM declares Apache-2.0 (Google Maven / Maven
  Central, checked 2026-12-14). The group hides many transitive
  artifacts (AndroidX sub-artifacts, Kotlin stdlib sub-artifacts) that
  are not individually enumerated - stated plainly, not hidden.
  Bundled verbatim in the group section: AndroidX `LICENSE.txt`
  (androidx/androidx mirror of AOSP frameworks/support; that mirror
  carries no release tags - `git ls-remote` checked 2026-12-14 - so the
  exact-release tie for core/appcompat/lifecycle is each artifact's
  POM declaration), material-components-android `LICENSE` at tag
  1.12.0 and JetBrains/kotlin `license/LICENSE.txt` at tag v1.9.24
  (byte-identical canonical Apache-2.0 text, reproduced once),
  Kotlin/kotlinx.coroutines `LICENSE.txt` at tag 1.8.1, and Kotlin
  `license/NOTICE.txt` at tag v1.9.24. No LICENSE/NOTICE file ships
  inside the checked .aar/.jar artifacts themselves (artifact listings
  checked 2026-12-14: core-ktx-1.13.1.aar, appcompat-1.7.0.aar,
  material-1.12.0.aar, lifecycle-service-2.8.4.aar,
  kotlin-stdlib-1.9.24.jar, kotlinx-coroutines-android-1.8.1.jar); no
  other NOTICE exists at the source tags above (HTTP 404 probes).
- sherpa-onnx 1.12.14 (Apache-2.0) - bundled from k2-fsa/sherpa-onnx
  `LICENSE` at tag v1.12.14. No NOTICE file exists at that tag (HTTP
  404 probe, 2026-12-14). The AAR itself is unchanged (fetched and
  SHA-256 pinned by `scripts/fetch_deps.sh`); only its license text is
  bundled in this slice, and the AAR was not downloaded for it.
Guarded by `test_beast_slice8.py`.


**Slice 9 record (2026-12-14):** ASR/KWS model-asset license record for
the model groups fetched by `platform/android-voice/scripts/fetch_deps.sh`
sections 2-4 (Appendix 3 to `THIRD_PARTY_NOTICES.md`). Verified APK
inclusion status: both CI APK jobs (debug and lite) run
`fetch_deps.sh`, so the full debug APK contains Bangla + English + KWS
assets under `app/src/main/assets/`; the lite job deletes `asr/en`
after fetching, so the lite APK contains Bangla + KWS only. No model
file is tracked in git and none was downloaded or committed in this
slice; fetched content is pinned by `ASSET_SHA256SUMS.txt`.

- **Bangla ASR** (`SayedShaun/bangla-zipformer-onnx`, base
  `https://huggingface.co/SayedShaun/bangla-zipformer-onnx/resolve/main`,
  files `int8/encoder.onnx` / `int8/decoder.onnx` / `int8/joiner.onnx` /
  `tokens.txt` -> `assets/asr/bn/`; script revision unpinned `main`,
  revision at verification `d3698b7410692c27d99592235fca2bfa824d0940`):
  **CC-BY-SA-4.0** - full `LICENSE` text from that repo at `main`
  bundled in Appendix 3 (20138 bytes, SHA-256
  `28a9529c7d0bb4dc51f4bf5c116a3d16ef247a052f7591466768ddf563fd1cf5`).
- **English ASR** (`csukuangfj/sherpa-onnx-whisper-small.en`, base
  `https://huggingface.co/csukuangfj/sherpa-onnx-whisper-small.en/resolve/main`,
  files `small.en-encoder.int8.onnx` / `small.en-decoder.int8.onnx` /
  `small.en-tokens.txt` -> `assets/asr/en/`; script revision unpinned
  `main`, revision at verification
  `d9533f69affd85061aee349af7fea5cb2996dbbe`): **unverified - explicit
  exception.** At that exact source (checked 2026-12-14) the repo has
  no model card (`README.md` 404), no `LICENSE` sibling, null
  `cardData` and no license tag, and the sherpa-onnx export docs that
  list the repo as its Whisper small.en conversion state no license
  for the model files. No license text is bundled for this asset and
  no license is assumed from the sherpa-onnx code or the original
  Whisper project. It must not ship in a public APK until its license
  is resolved at its exact source.
- **KWS wake-word** (`sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20`,
  tarball
  `https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20.tar.bz2`,
  tarball SHA-256
  `68447f4fbc67e70eee3a93961f36e81e98f47aef73ce7e7ca00885c6cd3616a6`
  per sherpa-onnx issue #3802 matching GitHub's digest; files
  `decoder-epoch-13-avg-2-chunk-16-left-64.onnx` /
  `encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx` /
  `joiner-epoch-13-avg-2-chunk-16-left-64.int8.onnx` / `tokens.txt`
  -> `assets/kws/`): **Apache-2.0** - upstream ModelScope repo
  `pkufool/icefall-kws-zipformer-zh-en-3M-2025-12-20` license field is
  "Apache License 2.0" (API checked 2026-12-14), author pkufool
  confirmed the update in issue #3802 (2026-10-08), and maintainer
  csukuangfj confirmed Apache-2.0 for both KWS models (2026-10-26) and
  that it covers the whole model directory including `tokens.txt`
  (2026-12-13). Full canonical Apache-2.0 text bundled in Appendix 3
  (identical file to the Appendix 2 sherpa-onnx text, SHA-256
  `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`).


**Slice 10 record (2026-12-14):** Hermes/OpenClaw/Goose exact-commit reuse
audit, on top of `ebdac0d` (full: `docs/OPEN_SOURCE_REUSE_AUDIT.md`). No
code was vendored, copied or imported in this slice, and no runtime
behaviour changed; the only library actually reused so far remains
smolagents 1.23.0 (§2). Pinned snapshots (`main` HEAD at audit time,
licenses read at that exact SHA):

- **Hermes Agent** — https://github.com/NousResearch/hermes-agent at
  `b12615d9a6c6962bc055b3de92dc1a5b65e8155d` (2026-12-13T18:53:12Z):
  **MIT (license-file text; GitHub SPDX NOASSERTION)** — the `LICENSE`
  file at that SHA is the MIT text (Copyright (c) 2025 Nous Research)
  plus an appended Third-Party Credentials and Fork Notice, which is why
  GitHub detection reports NOASSERTION/Other. Verdict: **pattern-only**
  (its declarative procedural-skill record is already reimplemented in
  `jumi_runtime/skills.py`; its terminal-backends/gateway/browser/cron
  loop would break Jumi's gates if imported). No component is proposed
  for vendoring yet; a later slice would need a file-level audit first.
- **OpenClaw** — https://github.com/openclaw/openclaw at
  `1d87327f74b72c7d976b35a80071b09a7f3e9e18` (2026-12-13T18:54:51Z):
  **MIT** (Copyright (c) 2026 OpenClaw Foundation). Verdict:
  **incompatible** as a Jumi component — TypeScript/Node gateway/daemon
  core with external channels and plugin execution, opposite to Jumi's
  phone-local, no-silent-network design. Only the session/event/plugin
  vocabulary already recorded in `docs/ARCHITECTURE.md` §5 was taken.
- **Goose** — https://github.com/aaif-goose/goose at
  `b87aff279222ebf269f228651120043023c749bf` (2026-12-11T22:58:45Z;
  `block/goose` now resolves to this repo): **Apache-2.0**. Verdict:
  **incompatible** as a Jumi component — Rust desktop/terminal agent
  workspace whose MCP/tool execution belongs to its own loop, not to
  Jumi's allowlist → approval → verifier chain, and not runnable in the
  Chaquopy Python phone runtime. Only the extensible-tool/MCP shape
  already recorded in `docs/ARCHITECTURE.md` §5 was taken.

Guarded by `test_beast_slice10.py`. The English whisper-small.en license
gate from slice 9 is unchanged by this slice (separate item; still
unverified, in full debug APK via `fetch_deps.sh`, excluded from lite,
must not ship in a public APK until resolved).


**Slice 11 record (2026-12-14):** the English whisper-small.en license
gate is now enforced in the build itself, on top of `958fb61`. The
exact HF source was re-checked once at slice-11 audit time
(2026-12-14): `csukuangfj/sherpa-onnx-whisper-small.en` is still at
revision `d9533f69affd85061aee349af7fea5cb2996dbbe`, `cardData` is
still null, no license tag is set, the siblings are still
`.gitattributes`, `small.en-decoder.int8.onnx`,
`small.en-decoder.onnx`, `small.en-encoder.int8.onnx`,
`small.en-encoder.onnx`, `small.en-tokens.txt` and `test_wavs/*`
only, and both `README.md` and `LICENSE` still return HTTP 404. So
the license remains unverifiable at that exact source and no license
text was bundled for it (nothing was assumed from the sherpa-onnx
code license or from the original Whisper project). Mechanism:
`platform/android-voice/scripts/fetch_deps.sh` no longer fetches the
English asset (the `EN_BASE` assignment, its download block and the
`asr/en` mkdir were removed, replaced by a dated slice-11 gate
comment; Bangla and KWS fetches and SHA verification are unchanged),
and `platform/android-voice/ASSET_SHA256SUMS.txt` dropped its three
`asr/en/` entries (12 -> 9 entries: 4 Bangla + 5 KWS). No CI-produced
APK (full debug or lite) contains the English assets any more; the
lite job's `rm -rf asr/en` step is now a harmless no-op. Code
tolerance was verified before excluding: `JumiAsr.load` returns false
with an "ASR assets missing" log when `assetsPresent` fails, and
`JumiVoiceInteractionSession` falls back to the Bangla model - the
same state the lite build already shipped. That is build/code
evidence only, not a device claim. Consequence: English ASR is
absent from all CI builds until a verifiable license for those exact
files exists at that source or Jumi ships its own licensed
conversion of the upstream weights (a later explicit slice; none was
made here, and no model asset was downloaded or committed).
`THIRD_PARTY_NOTICES.md` Appendix 3 was rewritten to this reality
(Bangla CC-BY-SA-4.0 and KWS Apache-2.0 sections unchanged; the
former English manifest hashes are retained there as a historical
record only), together with its byte-identical in-app asset.
Guarded by `test_beast_slice11.py`; `test_beast_slice9.py` was
minimally updated where slice-11 reality changed its assertions
(script enumeration, manifest destinations, inclusion wording),
preserving its Bangla/KWS/no-tracked-models guards.


**Slice 12 record (2026-12-14):** a file-level audit of exactly one
Hermes module, `approval/`, on top of `01668f6`, at fresh main HEAD
`8638d83597e89a1f14c18b5059e7dafa42a9cc1b` (2026-12-13T19:10:44Z,
https://github.com/NousResearch/hermes-agent/commit/8638d83597e89a1f14c18b5059e7dafa42a9cc1b),
which differs from the slice-10 pin
`b12615d9a6c6962bc055b3de92dc1a5b65e8155d`. The LICENSE was
re-verified at that exact SHA via the GitHub API at `?ref=8638d83597e89a1f14c18b5059e7dafa42a9cc1b`:
still 1540 bytes, MIT text plus the appended Third-Party Credentials
and Fork Notice, GitHub SPDX still `NOASSERTION` (the caveat
persists). Method: no clone; API tree/contents + raw reads of
`approval/` only, one file at a time into own temp, deleted
immediately; all 42 files scanned programmatically, heads
close-read for `gate.py`, `prompt.py`, `floors.py`,
`detection/patterns.py`, and all of `provenance.py` (`gate.py` 1634
lines and `patterns.py` 1897 lines not read line-by-line in full —
stated honestly in the audit doc). `skills/` is explicitly deferred:
at the pin it is a bundled content library (category directories +
`index-cache` + `AGENTS.md`), not code comparable to
`jumi_runtime/skills.py`. Verdict: **no adaptation justified** —
23 files inseparable from the Hermes `agent`/`gateway`/`tools`/
terminal-backends runtime, 17 `detection/` files are shell-text
classifiers for a surface Jumi excludes by design (no shell; typed
allowlisted tools), and the 2 pure files (`provenance.py`,
`threat_patterns.py`) duplicate Jumi's existing `Outcome`/`Status`,
`ToolPolicyTable` DENY, and `redact()` in `policy.py`/`security.py`.
Slice-13 recommendation: honestly none from `approval/` (see
`docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-12 section). Nothing vendored;
smolagents 1.23.0 remains the only library actually reused;
`THIRD_PARTY_NOTICES.md` untouched (nothing new bundled); slice-11
English-whisper build exclusion intact; OpenClaw/Goose verdicts
unchanged. Guarded by `test_beast_slice12.py`.

**Slice 13 record (2026-12-14):** a Hermes `skills/` content-format
comparison against Jumi's `skills.py` on top of `c061132`, at fresh main
HEAD `8638d83597e89a1f14c18b5059e7dafa42a9cc1b` (2026-12-13T19:10:44Z,
https://github.com/NousResearch/hermes-agent/commit/8638d83597e89a1f14c18b5059e7dafa42a9cc1b),
**unchanged from the slice-12 pin** and differing from the slice-10 pin
`b12615d9a6c6962bc055b3de92dc1a5b65e8155d`. The LICENSE was re-verified
at that exact SHA via the GitHub API at `?ref=8638d83597e89a1f14c18b5059e7dafa42a9cc1b`:
still 1540 bytes, MIT text plus the appended Third-Party Credentials
and Fork Notice, GitHub SPDX still `NOASSERTION` (the caveat persists;
**no Hermes sample skill content may be copied into Jumi** under it in
this slice — format comparison only). Method: no clone; GitHub API
recursive tree (`truncated=False`) + raw reads piped, nothing saved;
`skills/` = 388 tree entries / 300 blobs / 43 `SKILL.md` skills in
43 directories across 12 categories + `AGENTS.md` + `index-cache/`
(3 external-hub cache json files, not an index of the bundled 43;
bundled discovery is filesystem `rglob` in the one loader read,
`agent/skill_utils.py`, grep-scanned not read line-by-line in full).
Schema sampled honestly: frontmatter+heads of 12 of 43 `SKILL.md`
files covering all 12 categories were read; the other 31 bodies, all
sample bodies beyond heads, and all `scripts/`/`references/`/
`templates/`/`tests/` contents were **not** read. Format found:
YAML frontmatter (`name`, `description` ≤60 chars, `version`,
`author`, `license`, `platforms` OS gate, `metadata.hermes.tags`,
optional `category`/`related_skills`/`homepage`/`upstream_skill`/
`requires_toolsets`/`supersedes`/`config`, `prerequisites.commands`,
`environments`), body guidance sections loaded whole into model
context, semantic activation (no trigger field), no permission
allowlist in frontmatter (prose tool references + terminal-run
scripts), per-skill `version` string, filesystem discovery.
Comparison vs Jumi `skills.py` (`Skill` frozen dataclass:
name/version/description/tools/bangla_first/enabled/examples;
`SkillRegistry` MAX_SKILLS=64, register refuses non-allowlisted tools,
manual enable/disable; `as_dict()` drops the set-but-unused
`examples`; no file loader/`skill.json` parser in this branch):
core trio + tool binding + lifecycle **already covered** (tool
binding stricter); `tags`/discovery parity and a declarative
`instructions` body field are the two **pattern-worth-adapting**
elements; author/license/category/platforms/related_skills/hub
index-cache are **content-only, not applicable**; `prerequisites.
commands`, `scripts/` execution, `requires_apps`/curator auto-
lifecycle are **conflict with Jumi gates** (no shell/scripts, no
silent network, model only proposes). Verdict: no vendoring/copying
justified; nothing vendored; smolagents 1.23.0 remains the only
library actually reused; `THIRD_PARTY_NOTICES.md` untouched (nothing
new bundled); slice-11 English-whisper build exclusion intact;
slice-12 `approval/` verdicts and OpenClaw/Goose verdicts unchanged.
Slice-14 recommendation (see `docs/OPEN_SOURCE_REUSE_AUDIT.md`
slice-13 section): one declarative-only adaptation in
`jumi_runtime/skills.py` (`instructions` field + `tags` field + emit
`examples` in `as_dict()`), or honestly none if runtime stays frozen
until Pixel proof. Guarded by `test_beast_slice13.py`.

**Slice 14 record (2026-12-14):** the ONE declarative-only adaptation
recommended in slice 13, implemented on top of `37012a0` in
`jumi_runtime/skills.py` at Hermes pin
`8638d83597e89a1f14c18b5059e7dafa42a9cc1b` (2026-12-13T19:10:44Z,
https://github.com/NousResearch/hermes-agent/commit/8638d83597e89a1f14c18b5059e7dafa42a9cc1b;
unchanged from the slice-12/13 pin, differing from the slice-10 pin
`b12615d9a6c6962bc055b3de92dc1a5b65e8155d`). License caveat recorded
again here: the slice-13-verified LICENSE at
`?ref=8638d83597e89a1f14c18b5059e7dafa42a9cc1b` is 1540 bytes of MIT
text plus the appended Third-Party Credentials and Fork Notice, with
GitHub SPDX still `NOASSERTION` — so this slice is an own
implementation of the *pattern* only, with no Hermes content/code
vendored. Added, as trailing defaulted fields so every existing
`Skill(...)` call site works unchanged: `instructions` (guidance
text, redacted by `as_dict()` through the existing `security.redact`
helper exactly like `description`, proposal-hint only, never
execution) and `tags` (discovery metadata, normalized
deterministically in `__post_init__` — strip, drop empties, dedupe
preserving order, non-string raises `SkillError`). `as_dict()` now
also emits the pre-existing `examples` (redacted per entry) instead
of dropping it. `enable()`/`disable()` carry the new fields through
their reconstructions. Register validation is unchanged (simple
identifier name, non-empty allowlisted tools only, `MAX_SKILLS = 64`
cap, manual lifecycle), so model only proposes -> typed plan ->
allowlisted permission -> local execution -> postcondition
verification -> JSONL log still gates every call, and metadata
naming a forbidden tool cannot widen a skill's tools (test-guarded).
`contracts.py` is unchanged: its `SkillRegistry` Protocol mirrors
the registry lifecycle only, not the `Skill` record/`as_dict()`. The
shipped defaults keep their tools/`bangla_first`/enabled/examples;
the new fields default empty on them. Explicit non-goals: no
SKILL.md/skill.json loader, no `scripts/`, no `prerequisites`
commands, no `platforms` gates, no hub/`index-cache`, no curator.
Precise provenance wording: the Hermes declarative pattern was
adapted in `skills.py`; still only smolagents 1.23.0 is actually
reused as a library in Jumi; no Hermes content/code vendored;
`THIRD_PARTY_NOTICES.md` untouched (nothing new bundled); slice-11
English-whisper build exclusion intact; slice-12 `approval/` and
slice-13 format verdicts unchanged. Honest test-maintenance note:
`test_beast_slice13.py`'s scope-header assertion was minimally
bumped (`c061132` slice 12 -> `37012a0` slice 13) for this header
move, guards preserved. Guarded by `test_beast_slice14.py`.


**Slice 15 record (2026-12-14):** audit only, on top of `2df8eb9` —
feasibility of a later Jumi-owned licensed conversion for English
ASR. No asset was downloaded, no conversion was run, and English
whisper-small.en remains excluded from all CI APK builds under the
unchanged slice-11 gate (`fetch_deps.sh` still carries no EN fetch,
`ASSET_SHA256SUMS.txt` still has 9 entries, BN+KWS only).
Evidence read at pins (GitHub API/raw, HF/Azure metadata only — a
HEAD content-length and API sibling sizes, no model files):
upstream OpenAI Whisper at `86098128c0b4f24f0e2aa2994de830614b474227`
(2026-08-31) — its 1063-byte LICENSE is MIT (SPDX `MIT`) and its
README at that pin states "Whisper's code and model weights are
released under the MIT License", expressly covering the `small.en`
checkpoint (Azure URL segment
`f953ad0fd29cacd07d5a9eda5624af0f6bcf2258be67c92b79389873d91e0872`,
content-length 483615683). Conversion tooling: sherpa-onnx at the
tag Jumi pins, `v1.12.14` commit
`26aa2fa93210376a89de3a65a1a4dd320c37f5e9` — repository LICENSE
Apache-2.0 (11358 bytes); `scripts/whisper/export-onnx.py` (21259
bytes, sha256
`7597ca162a14b5348677f7afc340e621d1806d9470fa11040a5315739d6452e9`,
header crediting Xiaomi/Fangjun Kuang and modified from the
MIT-licensed TadaoYamaoka script) loads the checkpoint via
`whisper.load_model`, writes tokens, exports encoder/decoder ONNX
(opset 13) and int8 variants via `quantize_dynamic`; sherpa's
`export-whisper-to-onnx.yaml` workflow (matrix includes `small.en`,
torch==1.13.0 pinned, the rest unpinned) runs it and publishes
outputs to the csukuangfj HF repos — provenance documented there,
license still unstated at that HF source. Verdict in
`docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-15 section:
**GO-WITH-CONDITIONS** for a later explicit Jumi-owned conversion
slice (pin env + record input/output SHA-256s, bundle the MIT text
in Appendix 3 only in that slice, ship int8 pair + tokens renamed
to `asr/en/*` with fresh hashes, accept the evidenced APK growth —
full debug 330606641 bytes with the trio at slice 10 vs 108008697
without at slice 11 — use licensed test audio, no device claim),
and **NO-GO for copying csukuangfj files** without new license
evidence at their exact source (rev `d9533f69affd85061aee349af7fea5cb2996dbbe`);
the slice-9 unverified exception for those files stands. Precise wording: this slice is an audit
only; EN still excluded from builds; still only smolagents 1.23.0
is actually reused as a library in Jumi; `THIRD_PARTY_NOTICES.md`
untouched; slice-12/13/14 verdicts unchanged. Honest
test-maintenance note: `test_beast_slice13.py` and
`test_beast_slice14.py` scope-header assertions were minimally
bumped (`37012a0` slice 13 -> `2df8eb9` slice 14) for this header
move, guards preserved. Not a device claim. Guarded by
`test_beast_slice15.py`.

**Slice 16 record (2026-12-14):** audit only, on top of `b6651db` —
feasibility of a later on-device Jumi-1 runner for the empty model
slot. No runner was integrated, no weights were downloaded, no
training was run, and no runtime integration was attempted; the
slot is still honestly empty (loaded=False) at
filesDir/models/jumi-1.gguf with no runner, and the frozen
`spoken`/`status`/`pending_token` wire is unchanged. Local slot
evidence read first: `ModelManifest` carries only
model_id/path/quant/backend, `propose()` ignores the tools list
and can only return an answer, and — honest gap recorded, not
fixed here — `loaded` does not check file presence (`file_present()`
exists but is never called by loaded/status/propose), plus backend
labels are labels only and no tokenizer/chat-template/context/
threads/checksum fields exist yet. Candidate evidence at fresh
pins (GitHub API/raw only, no clone, no model files): llama.cpp
at `261cd49cda06bcecb74380acc9c6565a22fd0a79` (2026-12-13) —
LICENSE MIT (blob `e7dca554bcb802f98408383a864404e3aa4eacca`,
1078 bytes), latest release `v1.1.1` (2026-12-04) at audit time,
Android JNI example `examples/llama.android` (CMake ai_chat
library, arm64-v8a KleidiAI/OpenMP, Kotlin AiChat/InferenceEngine
loadModel/setSystemPrompt/sendUserPrompt, GgufMetadataReader)
and NDK CMake arm64-v8a route in `docs/android.md`; sherpa-onnx
at Jumi's pin `26aa2fa93210376a89de3a65a1a4dd320c37f5e9`
(v1.12.14) — zero llm/qwen/gemma tree paths at the pin and zero
offline-llm paths at master `bac966d783e45b7661235bae406a0a38232cb3c4`
(qwen paths there are Qwen3-ASR speech only); ONNX Runtime GenAI
at `13c2f68d48ef6df293a54e16dee0622545dbfdd5` (MIT) — Android
AAR/NDK route evidenced, telemetry-off condition required, ONNX
model+tokenizer format instead of GGUF; MediaPipe at
`d94719827cf7103eea9af86968f8112acfba0251` (Apache-2.0) —
LlmInference Java API paths by code search only, bodies/packaging
not read. Verdict in `docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-16
section: **GO-WITH-CONDITIONS** for a later explicit llama.cpp
runner-integration slice only (Pixel proof first, real Jumi-1
GGUF artifact with recorded SHA-256/tokenizer/chat template/
license, exact upstream pin, arm64-v8a NDK/CMake build in CI with
measured APK-size delta, loaded/file-presence gap closed,
text-only runner bridge, notices updated in that slice), rank 2
ONNX Runtime GenAI only for an ONNX artifact, MediaPipe unranked
on this evidence, and **NO-GO for sherpa-onnx as the Jumi-1 runner
at the pinned v1.12.14**. Precise wording: this slice is an audit
only; slot still honestly empty (loaded=False); no runner/weights
added; still only smolagents 1.23.0 is actually reused as a library
in Jumi; no candidate is vendored; `THIRD_PARTY_NOTICES.md`
untouched; slice-11 EN exclusion, slice-14 skills behavior and
slice-15 verdict unchanged. Honest test-maintenance note:
`test_beast_slice13.py`, `test_beast_slice14.py` and
`test_beast_slice15.py` scope-header assertions were minimally
bumped (`2df8eb9` slice 14 -> `b6651db` slice 15) for this header
move, guards preserved. Not a device claim. Guarded by
`test_beast_slice16.py`.

**Slice 17 record (2026-12-14):** implementation, on top of `ff06c73` —
closed the honest loaded/file-presence gap recorded in slice 16, in
`jumi_runtime/on_device_llm.py` only (plus tests/docs). Before this fix
`OnDeviceLLM.loaded` was true whenever a runner callable was handed in
and the manifest validated: `file_present()` existed in the same module
but `loaded`/`status()`/`propose()` never called it, so a fake runner
plus a nonexistent model path reported loaded (exactly what the old
slice-1 fake-runner test did with a bare `model.gguf` name). Now loaded
is True only when a runner is present AND the manifest is valid AND
the model file is present, using the existing `file_present()`
semantics (non-empty path that is a regular file), unchanged. `status()`
and `propose()` agree with `loaded` through the existing code paths: a
missing file, with or without a runner, follows the same honest
not-loaded path as the no-runner case (`reason` = `not_loaded`, empty
answer proposal, runner never called). `propose()` stays answer-only
with the tools list ignored. Deliberately NOT changed: the manifest
schema (still exactly model_id/path/quant/backend), validation rules
(unknown_model/bad_quant/bad_backend), `MODEL_FAMILY`/`BACKENDS`, and
the frozen `spoken`/`status`/`pending_token` wire. No tokenizer or
chat-template fields were added (those belong to the later
runner-integration slice when a real artifact exists), no runner was
integrated, no weights were downloaded or trained, and no
`THIRD_PARTY_NOTICES.md`/fetch/Gradle/Chaquopy change was made. Precise
wording: slot still honestly empty (loaded=False) in the shipped app —
Kotlin still installs `jumi-1` at filesDir/models/jumi-1.gguf with no
runner and no weights — still only smolagents 1.23.0 is actually reused
as a library in Jumi, no candidate is vendored, llama.cpp at
`261cd49cda06bcecb74380acc9c6565a22fd0a79` remains rank-1
GO-WITH-CONDITIONS for a later explicit integration slice only (now
with the loaded/file-presence condition already satisfied locally),
`THIRD_PARTY_NOTICES.md` untouched, and the slice-11 EN exclusion,
slice-14 skills behavior and slice-15 verdict are unchanged. Honest
test-maintenance note: the slice-16 pinned-gap assertion in
`test_beast_slice16.py` was updated to the new expected behavior (fake
runner + missing file => not loaded, empty answer); `test_beast.py`
(`test_on_device_loaded_runner`) and `test_beast_slice3.py`
(`test_on_device_slot_fake_runner_answers_through_bridge`), which
relied on loaded-without-file, now use real temporary files;
`test_beast_slice13.py`, `test_beast_slice14.py`,
`test_beast_slice15.py` and `test_beast_slice16.py` scope-header
assertions were minimally bumped (`b6651db` slice 15 -> `ff06c73`
slice 16) for this header move, guards preserved. Not a device claim.
Guarded by `test_beast_slice17.py`.

**Slice 18 record (2026-12-14):** audit only, on top of `15ff92d` —
closed slice 16's unranked MediaPipe loose end with a pin-level audit
of the LlmInference Java API in google-ai-edge/mediapipe. Fresh HEAD
at audit time is still `d94719827cf7103eea9af86968f8112acfba0251`
(2026-12-12T01:32:04Z), no delta from slice 16; LICENSE re-verified at
that pin (blob `0e03e3911e0ac02c72ed527b34efe250f0fb9bef`, 12331
bytes, SPDX Apache-2.0). Actual bodies read via GitHub API/raw, one
file at a time into own temp, deleted after summarizing, no clone
and no model download: LlmInference.java (307 lines) and
PromptTemplates.java read in full, LlmInferenceSession.java core
bodies plus signature grep, LlmTaskRunner.java by signature/native-
declaration grep, the genai AndroidManifest.xml and BUILD in full,
and the smaller option/listener files directly; the native C++
engine, any model bundle and the LiteRT-LM successor repo were NOT
read. Findings: the whole Java API is @Deprecated ("Migrate to
LiteRT LM instead"); generation is text-in/text-out
(generateResponse / generateResponseAsync with partial-result
listener, sessions, sampler options, caller-supplied PromptTemplates
prefix/suffix strings) with a real cancellation surface
(cancelGenerateResponseAsync) and a one-generation-at-a-time lock;
vision/audio surfaces exist but default off; the library manifest
declares no uses-permission (no INTERNET) and the Java layer shows
no telemetry/network tokens, with native-library behavior explicitly
not proven. Decisive mismatches vs the Jumi slot: modelPath is a
tflite model file with a native-owned SentencePiece tokenizer (no
tokenizer/chat-template file surface in the Java options), so
adopting it replaces the GGUF-shaped manifest contract and needs a
Jumi-1 TFLite artifact that does not exist; packaging at the pin is
a Bazel-built AAR plus JNI library with no Gradle/Maven route
evidenced in the repo. Verdict in `docs/OPEN_SOURCE_REUSE_AUDIT.md`
slice-18 section: **NO-GO for MediaPipe LlmInference as the Jumi-1
runner** — ranked below llama.cpp (still rank-1 GO-WITH-CONDITIONS
for a later explicit slice only) and ONNX Runtime GenAI (still
rank 2, ONNX artifact only); LiteRT-LM itself is unaudited and would
need its own slice. Precise wording: this slice is an audit only;
slot still honestly empty (loaded=False), loaded now requires the
model file to be present (slice 17); no runner/weights added; still
only smolagents 1.23.0 is actually reused as a library in Jumi; no
candidate is vendored; `THIRD_PARTY_NOTICES.md` untouched; slice-11
EN exclusion, slice-14 skills behavior, slice-15 verdict and
slice-17 loaded semantics unchanged. Honest test-maintenance note:
the scope-header assertions in `test_beast_slice13.py`,
`test_beast_slice14.py`, `test_beast_slice15.py`,
`test_beast_slice16.py` and `test_beast_slice17.py` were minimally
bumped (`ff06c73` slice 16 -> `15ff92d` slice 17) for this header
move, guards preserved. Not a device claim. Guarded by
`test_beast_slice18.py`.

**Slice 19 record (2026-12-14):** audit only, on top of `afb113e` —
pin-level audit of LiteRT-LM in google-ai-edge/LiteRT-LM (canonical
repo resolved from the slice-18 MediaPipe @Deprecated evidence plus
GitHub API verification, not assumed). Fresh HEAD at audit time is
`61c2248d536c4f7519490df43dae367baf0c38ef` (2026-12-13T13:14:36Z);
LICENSE re-verified at that pin (blob
`261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64`, 11357 bytes, SPDX
Apache-2.0). Bodies read via GitHub API/raw, one file at a time
into own temp, deleted after summarizing; no clone and no
SDK/model/AAR download: Engine.kt, ResponseFormat.kt,
NativeLibraryLoader.kt, example/Main.kt, the Kotlin/jni/prebuilt
BUILD files and the Maven-integration doc read in full;
Conversation.kt, Session.kt, Config.kt, Message.kt and Tool.kt
core bodies plus signature greps; LiteRtLmJni.kt by external-fun
signature grep; getting_started.md Gradle/model/tool sections;
native C++, models metadata bodies, the builder and the published
Maven artifact itself were NOT read. Findings: real Kotlin
Engine/Conversation/Session API (sendMessage/stream,
cancelProcess, maxOutputToken-style bounds, no timeout API in the
Kotlin layer read); modelPath is a single .litertlm file with the
tokenizer inside (fixture-evidenced) and a chatTemplate string
override — adopting it replaces the GGUF-shaped slot contract and
needs a Jumi-owned .litertlm conversion that does not exist;
documented Maven AAR coordinate
com.google.ai.edge.litertlm:litertlm-android (exact pin required,
never latest.release) plus in-repo Bazel, JNI lib litertlm_jni via
System.loadLibrary/JAR extraction; no AndroidManifest.xml anywhere
in the tree; Kotlin layer shows no network/telemetry tokens
(native behavior explicitly not proven). Gate-critical:
automaticToolCalling defaults true and auto-executes model tool
calls via ToolManager.execute inside the library — incompatible
with Jumi gates unless forced false with an empty tools list (the
documented manual mode). Verdict in
`docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-19 section:
**GO-WITH-CONDITIONS, ranked 2 (.litertlm-artifact only)** —
below llama.cpp (still rank 1, GO-WITH-CONDITIONS for a later
explicit slice only, pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`);
ONNX Runtime GenAI remains the rank-2 alternative for an ONNX
artifact only; MediaPipe remains NO-GO (slice 18). Precise
wording: this slice is an audit only; slot still honestly empty
(loaded=False), loaded now requires the model file to be present
(slice 17); no runner/weights added; still only smolagents 1.23.0
is actually reused as a library in Jumi; no candidate is vendored;
`THIRD_PARTY_NOTICES.md` untouched; slice-11 EN exclusion, slice-14
skills behavior, slice-15 verdict and slice-17 loaded semantics
unchanged. Honest test-maintenance note: the scope-header
assertions in `test_beast_slice13.py`, `test_beast_slice14.py`,
`test_beast_slice15.py`, `test_beast_slice16.py`,
`test_beast_slice17.py` and `test_beast_slice18.py` were minimally
bumped (`15ff92d` slice 17 -> `afb113e` slice 18) for this header
move, guards preserved. Not a device claim. Guarded by
`test_beast_slice19.py`.

**Slice 20 record (2026-12-14):** audit only, on top of `4226f51` —
pin-level audit of ONNX Runtime GenAI in microsoft/onnxruntime-genai
(canonical repo verified via the GitHub API, not assumed). Fresh
HEAD at audit time is `13c2f68d48ef6df293a54e16dee0622545dbfdd5`
(2026-12-13T06:08:22Z) — exactly the slice-16 pin, delta none;
LICENSE re-verified at that pin (blob
`9e841e7a26e4eb057b24511e7b92d42b257a80e5`, 1141 bytes, SPDX MIT);
VERSION_INFO at the pin is `0.20.0-dev`. Bodies read via raw URLs,
one file at a time into own temp, deleted after summarizing; no
clone and no SDK/model/AAR download: Model.java, Config.java,
GeneratorParams.java, SimpleGenAI.java, TelemetryInitializer.java,
both AndroidManifest.xml files, AndroidBuild.md,
build-android.gradle, the test-android build.gradle,
src/java/README.md and the telemetry bridge read in full;
Generator.java, Tokenizer.java and GenAI.java by public-API/
signature grep plus the init/telemetry sections; GenerationTest
and GeneratorParamsTest read; build_aar_package.py telemetry/ABI
sections; two genai_config.json test configs read; the native
C++/JNI runtime bodies, model files, the onnxruntime-android AAR
and any published GenAI AAR binary were NOT read. Findings: real
Android Java API over a caller-owned token loop
(new Model(folderPath) / new Config(directory),
SimpleGenAI.generate returning a String, Tokenizer encode/decode/
applyChatTemplate); GeneratorParams.setSearchOption is
stringly-typed with test-evidenced max_length/batch_size/
early_stopping bounds, and no cancel/abort/timeout API exists in
the Java layer read (zero grep hits); no grammar or tool-execution
API in the Java bodies read (getBotTokenId/getEotTokenId expose
tool-call token ids as data only). The model unit is an ONNX
directory (genai_config.json naming the decoder .onnx graph, plus
tokenizer.json/tokenizer_config.json in-directory), not a single
GGUF file — adopting it replaces the slot contract and needs a
Jumi-owned ONNX conversion that does not exist. Packaging is a
self-built AAR (build_aar_package.py, arm64-v8a default) with the
pinned com.microsoft.onnxruntime:onnxruntime-android AAR as
--ort_home and three native libraries loaded via
System.loadLibrary (onnxruntime, onnxruntime-genai,
onnxruntime-genai-jni); no published Maven coordinate evidenced
in-repo, and the upstream test app's latest.release is floating.
Telemetry condition now code-evidenced: the telemetry build-off
switch is --no_telemetry in build_aar_package.py /
telemetryJavaSrcDir unset in build-android.gradle (no
TelemetryInitializer provider, no INTERNET/ACCESS_NETWORK_STATE
in the merged manifest), plus runtime GenAI.setTelemetry(false);
native default state NOT proven (native not read). Verdict in
`docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-20 section:
**GO-WITH-CONDITIONS confirmed for the ONNX-artifact-only track,
demoted to overall rank 3** — below llama.cpp (still rank 1,
GO-WITH-CONDITIONS for a later explicit slice only, pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79`) and LiteRT-LM (rank 2,
.litertlm-only, slice-19 pin
`61c2248d536c4f7519490df43dae367baf0c38ef`); MediaPipe remains
NO-GO (slice 18), sherpa-onnx remains NO-GO as runner. Precise
wording: this slice is an audit only; slot still honestly empty
(loaded=False), loaded now requires the model file to be present
(slice 17); no runner/weights added; still only smolagents 1.23.0
is actually reused as a library in Jumi; no candidate is vendored;
`THIRD_PARTY_NOTICES.md` untouched; slice-11 EN exclusion, slice-14
skills behavior, slice-15 verdict and slice-17 loaded semantics
unchanged. Honest test-maintenance note: the scope-header
assertions in `test_beast_slice13.py`, `test_beast_slice14.py`,
`test_beast_slice15.py`, `test_beast_slice16.py`,
`test_beast_slice17.py`, `test_beast_slice18.py` and
`test_beast_slice19.py` were minimally bumped (`afb113e` slice 18
-> `4226f51` slice 19) for this header move, guards preserved.
Not a device claim. Guarded by `test_beast_slice20.py`.

**Slice 21 record (2026-12-14):** audit only, on top of `f77629e` —
file-level audit of the llama.cpp Android route in
ggml-org/llama.cpp (canonical repo verified via the GitHub API,
not assumed), closing the route-level-only evidence left by
slice 16. Fresh HEAD at audit time is
`261cd49cda06bcecb74380acc9c6565a22fd0a79`
(2026-12-13T19:20:51Z) — exactly the slice-16 pin, delta none;
LICENSE re-verified at that pin (blob
`e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes, MIT);
the slice-16 release candidate tag `v1.1.1`
(`731c011799cf4944c5655e333ff055c5b6a29902`) was re-checked and
still exists, latest release naming at audit time is
build-number tags (`b13171` seen). Bodies read via raw URLs,
one file at a time into own temp, deleted after summarizing;
no clone and no SDK/model/binary download: LICENSE,
docs/android.md, the example CMakeLists.txt,
lib/app/root build.gradle.kts, libs.versions.toml,
gradle.properties, settings.gradle.kts and both manifests
read in full; AiChat.kt, InferenceEngine.kt,
InferenceEngineImpl.kt (324 lines), GgufMetadata.kt and
MainActivity.kt (275 lines) read in full; ai_chat.cpp (565
lines) read for init/load/prepare/context/sampler/prompt/
generation/unload paths with benchModel at
signature/structure level; GgufMetadataReader.kt in full and
GgufMetadataReaderImpl.kt (590 lines) by structure/key
sections; in-repo license candidate files at their heads. The
ggml/llama native core bodies, root/ggml/common CMakeLists,
model files and other examples/platforms were NOT read.
Findings: real Android Studio JNI route (AGP 8.13.2, Kotlin
2.3.0, compileSdk/targetSdk 36, minSdk 33, NDK
29.0.13113456, CMake 3.31.6); arm64-v8a sets KleidiAI ON and
OpenMP ON in the example CMakeLists (x86_64 OFF, other ABIs
FATAL_ERROR), LLAMA_OPENSSL=OFF, GGML_LLAMAFILE=OFF,
GGML_NATIVE=OFF, GGML_BACKEND_DL=ON and
GGML_CPU_ALL_VARIANTS=ON with backends loaded from
nativeLibDir at runtime; a GGUF is loaded by file path
(llama_model_load_from_file after exists/isFile/canRead
checks, example copies into filesDir/models/ — the Jumi slot
location shape); generation parameters exposed are only
context 8192/batch 512/threads 2-4/temperature 0.3
(predictLength default 1024 bounds output; no top_k/top_p/
seed in the bridge read; the bridge's trained-context
"enforcing" log does not actually clamp); streaming is a
Kotlin Flow of per-token JNI calls stopping on EOG/stop
position, cancel is a between-token Kotlin flag with no
native timeout; tokenizer/chat-template are GGUF-internal at
bridge level (common_chat_templates_init(g_model, ""), jinja
off, metadata reader skips tokenizer.chat_template by
default); no grammar or tool-execution surface exists in the
bridge read, and no network/telemetry tokens were found in
the Kotlin/C++/Gradle files read (empty library manifest,
native core NOT proven). Verdict in
`docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-21 section:
**rank 1 confirmed, GO-WITH-CONDITIONS stands, now file-level
evidenced** — above LiteRT-LM (rank 2, .litertlm-only,
slice-19 pin `61c2248d536c4f7519490df43dae367baf0c38ef`) and
ONNX Runtime GenAI (rank 3, ONNX-only, slice-20 pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`); MediaPipe remains
NO-GO (slice 18), sherpa-onnx remains NO-GO as runner.
Precise wording: this slice is an audit only; slot still
honestly empty (loaded=False), loaded now requires the model
file to be present (slice 17); no runner/weights added; still
only smolagents 1.23.0 is actually reused as a library in
Jumi; no candidate is vendored; `THIRD_PARTY_NOTICES.md`
untouched; slice-11 EN exclusion, slice-14 skills behavior,
slice-15 verdict and slice-17 loaded semantics unchanged.
Honest test-maintenance note: the scope-header assertions in
`test_beast_slice13.py`, `test_beast_slice14.py`,
`test_beast_slice15.py`, `test_beast_slice16.py`,
`test_beast_slice17.py`, `test_beast_slice18.py`,
`test_beast_slice19.py` and `test_beast_slice20.py` were
minimally bumped (`4226f51` slice 19 -> `f77629e` slice 20)
for this header move, guards preserved. Not a device claim.
Guarded by `test_beast_slice21.py`.

**Slice 22 record (2026-12-14):** audit only, on top of `c6a13bc` —
native-boundary + shipped-subtree audit of llama.cpp in
ggml-org/llama.cpp at pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (fresh HEAD re-verified,
exactly the slice-16/slice-21 pin, delta none; LICENSE blob
`e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes, MIT),
closing the depth gap left after slice 21 (bridge/example layer).
Bodies read via raw URLs, one file at a time into own temp,
deleted after summarizing; no clone, no candidate build and no
SDK/model/binary download: include/llama.h relevant sections
(model/context params, llama_process, sampler and chat-template
declarations), common/common.h, common/chat.h, common/sampling.h,
common/chat.cpp (common_chat_templates_init body plus legacy
apply path), common/sampling.cpp (common_sampler_init body),
ai_chat.cpp sampler/template/process lines, root/example/common/
src/ggml CMake lists (llama-common source list, ggml-base
sources, BACKEND_DL MODULE rule, 7 Android armv CPU variants —
e.g. android_armv8.0_1 through android_armv9.2_2), the ggml-cpu
KleidiAI FetchContent v1.32.0 block (MD5
`05f1953428ffe8e8c7f585dc6d508887`; KleidiAI license NOT read),
vendor CMake for nlohmann/sheredom/cpp-httplib/hash/wuffs,
tools/CMakeLists.txt + tools/server/CMakeLists.txt +
tools/mtmd link lines, and header heads for nlohmann (3.12.0
MIT), sheredom (public domain) and miniaudio (public domain or
MIT-0). NOT read: ggml/llama native core .cpp bodies beyond the
headers/chat/sampling/CMake above, backend sources beyond
CMake, KleidiAI sources/license, full miniaudio body, sha1
license, model files, other examples/platforms. Findings:
llama.h DOES declare an abort surface slice 21's bridge lacked
(`ggml_abort_callback abort_callback` in llama_context_params,
"currently works only with CPU execution", plus
llama_set_abort_callback) — header-level only, single-decode
bounding on Android CPU unproven, so timeout/abort must be
proven in the later slice else no-go; llama_decode is
deprecated for llama_process with LLAMA_PROCESS_TYPE_DECODE
(bridge already uses it); grammar samplers exist in
llama.h/common and must stay unwired. Sampler correction to
slice 21: ai_chat.cpp assigns only `sparams.temp = temp`, but
common_params_sampling defaults (top_k = 40, top_p = 0.95,
min_p = 0.05, temp = 0.80, default chain) are silently
inherited via common_sampler_init — a later slice must set and
record the full sampling parameters explicitly. Chat template
is now implementation-evidenced GGUF-internal:
common_chat_templates_init(g_model, "") leads to
llama_model_chat_template(model, nullptr) then "tool_use" in
the GGUF with CHATML_TEMPLATE_SRC fallback, and use_jinja=false
takes the legacy apply path; a real Jumi-1 GGUF template is
still unproven (no artifact). CMake graph: the example
sub-build has STANDALONE=OFF so TOOLS/EXAMPLES/SERVER/APP
default OFF (server-context excluded by option), ai_chat links
llama + llama-common only, but llama-common unconditionally
compiles download.cpp, hf-cache.cpp, http.h, arg.cpp, subproc.cpp,
jinja/* and 24 specialized parsers and links vendor::nlohmann +
vendor::sheredom PUBLIC and cpp-httplib PRIVATE — compiled
download/http surfaces a Jumi text-only bridge must trim or
prove unreachable (shared-library build, so no assumed dead-code
dropping). Vendor narrowing: hash/wuffs/miniaudio are linked
only by tools/mtmd (vendor::hash, vendor::wuffs,
vendor::miniaudio) under tools OFF, so they are not evidenced
in the ai_chat route; KleidiAI arrives via FetchContent at
build time with its license unread; the actually-shipped set
must still come from the real later build. Zero telemetry
tokens were found in the files read; network-capable code is
compiled into llama-common (reachability unproven). The
slice-21 ctx-clamp bridge bug (logs enforcing trained ctx,
assigns unclamped n_ctx) is carried forward: Jumi imposes its
own clamped recorded bounds. Verdict in
`docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-22 section: **rank 1
confirmed, GO-WITH-CONDITIONS stands, native boundary now
evidenced** — above LiteRT-LM (rank 2, .litertlm-only,
slice-19 pin `61c2248d536c4f7519490df43dae367baf0c38ef`) and
ONNX Runtime GenAI (rank 3, ONNX-only, slice-20 pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`); MediaPipe remains
NO-GO (slice 18), sherpa-onnx remains NO-GO as runner. Precise
wording: this slice is an audit only; slot still honestly
empty (loaded=False), loaded now requires the model file to be
present (slice 17); no runner/weights added; still only
smolagents 1.23.0 is actually reused as a library in Jumi; no
candidate is vendored; `THIRD_PARTY_NOTICES.md` untouched;
slice-11 EN exclusion, slice-14 skills behavior, slice-15
verdict and slice-17 loaded semantics unchanged. Honest
test-maintenance note: the scope-header assertions in
`test_beast_slice13.py`, `test_beast_slice14.py`,
`test_beast_slice15.py`, `test_beast_slice16.py`,
`test_beast_slice17.py`, `test_beast_slice18.py`,
`test_beast_slice19.py`, `test_beast_slice20.py` and
`test_beast_slice21.py` were minimally bumped (`f77629e` slice
20 -> `c6a13bc` slice 21) for this header move, guards
preserved. Not a device claim. Guarded by
`test_beast_slice22.py`.

**Slice 23 record (2026-12-14):** audit only, on top of `317b255` —
KleidiAI license/provenance + llama-common download/http
trim-surface audit of llama.cpp in ggml-org/llama.cpp at pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (fresh HEAD
re-verified, exactly the slice-16/slice-21/slice-22 pin,
delta none; LICENSE blob
`e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes, MIT),
closing slice-22 condition (c) at upstream-tag level (the
shipped subset still comes from the real later build) and
the trim-or-prove-unreachable condition for download/http.
Bodies read via raw URLs, one file at a time into own temp,
deleted after summarizing; no clone, no candidate build and
no SDK/model/binary download; the KleidiAI release tarball
itself was NOT downloaded. FetchContent block
(ggml/src/ggml-cpu/CMakeLists.txt lines 630-715): triggers
only with GGML_CPU_KLEIDIAI ON, AArch64 gate including
arm64-v8a, exact v1.32.0, exact URL
https://github.com/ARM-software/kleidiai/releases/download/v1.32.0/kleidiai-v1.32.0-src.tar.gz,
MD5 `05f1953428ffe8e8c7f585dc6d508887` as the URL_HASH
FetchContent gate, tests/benchmark forced OFF, wrapper
kleidiai-wrapper EXCLUDE_FROM_ALL linked PRIVATE with
GGML_USE_CPU_KLEIDIAI into every GGML_CPU_NAME variant.
Canonical ARM-software/kleidiai resolved from that CMake
URL: a read-only mirror of gitlab.arm.com/kleidi/kleidiai;
tag refs/tags/v1.32.0 object
`7b7359975b54e5beb1d8f388bb5dd178f87a6a8e`;
LICENSES/Apache-2.0.txt 10280B blob
`137069b823873b8bcf42979bcf8e9371052d26a2` sha256
`074e6e32c86a4c0ef8b3ed25b721ca23aca83df277cd88106ef7177c354615ff`
(full Apache-2.0 text); LICENSES/BSD-3-Clause.txt 1460B blob
`ea890afbc70c94011b765722a95e2c8c7d4f1233` sha256
`5a93d5831e1297ab10fe643e1a631e83be392896da14ee2951285a79012df69d`
is an un-filled template ("Copyright (c) <year> <owner>.");
sampled SPDX Apache-2.0 heads (kai/kai_common.h; the KleidiAI
CMakeLists header also carries Fujitsu Limited and Meta
Platforms copyright lines). Which shipped files are BSD vs
Apache-2.0 is undetermined (heads only, tarball not
downloaded); the later slice bundles both texts plus
per-file SPDX from the real build. GGML_CPU_KLEIDIAI OFF is
the ggml default (line 153), skips fetch+link entirely,
perf cost unproven. Part B: common/CMakeLists.txt compiles
download.cpp, hf-cache.cpp, http.h, arg.cpp, preset.cpp,
subproc.cpp, jinja/* and 24 parsers unconditionally, links
vendor::nlohmann + vendor::sheredom PUBLIC and cpp-httplib
PRIVATE under BUILD_SHARED_LIBS=ON. download.h/.cpp
implement common_download_file_single,
common_remote_get_content, common_download_run_tasks,
common_download_get_hf_plan, common_download_resolve_path
and common_docker_resolve_model (auth.docker.io token fetch)
with etag/lock/sidecar handling; hf-cache get_repo_files
hits the HF API and manages the host cache layout; http.h
common_http_client is an httplib client (https throws
without CPPHTTPLIB_OPENSSL_SUPPORT) honoring HTTP_PROXY/
NO_PROXY. Callers bounded to files read/searched: ai_chat,
common.cpp, chat.cpp and sampling.cpp carry zero download
tokens; arg.cpp models-handler
(common_models_handler_apply -> common_download_run_tasks),
preset.cpp cached listing and the OFF-by-default server
tools are the only callers found — reachability NOT proven
beyond files read/searched, and compiled-in is not
reachable. Trim list for the later slice: exclude/stub
download.cpp/hf-cache.cpp/http.h, check file-lock.cpp (NOT
verified whether only download uses it), arg.cpp/preset.cpp
download sections, then prove no download/http/hf symbols,
zero INTERNET and cpp-httplib unlinked in the real build.
Carried: ggml_abort_callback + llama_set_abort_callback
header-level CPU-only, not bridge-exposed;
llama_model_chat_template with CHATML fallback;
sampler defaults top_k = 40 / top_p = 0.95 / min_p = 0.05 /
temp = 0.80 silently inherited;
the slice-21 unclamped ctx bug to avoid. Verdict in
`docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-23 section: **rank 1
remains, GO-WITH-CONDITIONS stands** — above LiteRT-LM
(rank 2, .litertlm-only, slice-19 pin
`61c2248d536c4f7519490df43dae367baf0c38ef`) and ONNX Runtime
GenAI (rank 3, ONNX-only, slice-20 pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`); MediaPipe
remains NO-GO (slice 18), sherpa-onnx remains NO-GO as
runner. Precise wording: this slice is an audit only;
slot still honestly empty (loaded=False), loaded requires
the model file present (slice 17); no runner/weights added;
still only smolagents 1.23.0 is actually reused as a library in Jumi;
no candidate is vendored;
`THIRD_PARTY_NOTICES.md` untouched; slice-11 EN exclusion,
slice-17 loaded semantics and the frozen wire unchanged.
Honest test-maintenance note: the scope-header assertions
in `test_beast_slice13.py`, `test_beast_slice14.py`,
`test_beast_slice15.py`, `test_beast_slice16.py`,
`test_beast_slice17.py`, `test_beast_slice18.py`,
`test_beast_slice19.py`, `test_beast_slice20.py`,
`test_beast_slice21.py` and `test_beast_slice22.py` were
minimally bumped (`c6a13bc` slice 21 -> `317b255` slice 22)
for this header move, guards preserved. Not a device claim.
Guarded by `test_beast_slice23.py`.

**Slice 24 record (2026-12-14):** audit only, on top of `2f1c191` —
ggml abort-callback implementation + file-lock direction audit
of llama.cpp in ggml-org/llama.cpp at pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (fresh HEAD
re-verified, exactly the slice-16/slice-21/slice-22/slice-23
pin, delta none; LICENSE blob
`e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes, MIT),
tracing the slice-22 header-only abort surface into its
implementation and resolving the slice-23 unverified
file-lock.cpp direction. Bodies read via raw URLs, one file
at a time into own temp, deleted after summarizing; no clone,
no candidate build and no SDK/model/binary download. Part A:
two mechanisms separated — ggml_abort_callback
`bool (*)(void *)` (ggml.h line 560, the timeout-relevant
one) vs the fatal ggml_abort_callback_t/ggml_abort crash
path (ggml.c lines 246-275). Trace: llama_context_params
abort fields (llama.h lines 413-416, "currently works only
with CPU execution") -> constructor llama_set_abort_callback
(src/llama-context.cpp line 547) ->
llama_context::set_abort_callback plain stores + per-backend
ggml_backend_set_abort_callback proc lookup (lines
1444-1456) -> ggml_backend_cpu_set_abort_callback plain
stores (ggml-cpu.cpp lines 272-278) -> snapshot into
ggml_cplan at compute start (lines 186-187) ->
ggml_graph_compute_thread polls per computed graph node on
ith==0 only (ggml-cpu.c lines 3258-3331: NOP/non-COMPUTE
nodes skipped unchecked, fused groups count once, atomic
tp->abort + GGML_STATUS_ABORTED on true, all threads exit
at the next node boundary/barrier; OpenMP and non-OpenMP
routes both funnel here, n_threads==1 runs on the calling
thread). ggml-backend.cpp scheduler carries no abort check
(ZERO abort_callback tokens) and propagates the first
non-success status, skipping remaining splits. Return: 2
(aborted) from the decode loop after removing the aborted
ubatch's memory positions (seq_rm), llama_decode DEPRECATED
for llama_process re-confirmed (llama.h lines 1015-1018),
ai_chat treats every non-zero as failure and exposes ZERO
abort/timeout tokens. Thread-safety caveat evidenced:
setters are plain stores, no lock/atomic, and the cplan is
a snapshot — install before decode with Jumi-owned atomic
deadline data; flipping the atomic stops one in-flight CPU
graph (prompt processing included) at the next node
boundary, never mid-op. Design bound: max tokens primary,
callback deadline backstop, return 2 = abandon generation.
Condition (a) exact: timeout/abort must be proven in the
later integration slice else no-go — this audit informs
that proof, it does not satisfy it. Part B: common_file_lock
(file-lock.h 36 lines, file-lock.cpp 179 lines, read in
full) is a cross-process exclusive lock (POSIX flock /
Windows LockFileEx, lazy open, 100 ms keep_waiting poll,
lock file never deleted). Callers bounded by code search
at the pin + bodies read: common/download.cpp:301
(common_download_file_single_online, cache race guard),
common/hf-cache.cpp:465 (finalize_file, lock shared with
huggingface_hub), tools/server/server-service.cpp:53,170
(probe + process-lifetime mutex, server OFF surface);
ZERO file-lock tokens in common.cpp/chat.cpp/sampling.cpp
and ai_chat.cpp (local llama_model_load_from_file, no
lock). Trim instruction: file-lock.cpp GOES WITH the
download trim (exclude with download.cpp/hf-cache.cpp/
http.h, no stub needed; stays if any caller retained),
still to be symbol-proven in the real later build.
Carried: slice-21 unclamped ctx bug to avoid; sampler
defaults top_k = 40 / top_p = 0.95 / min_p = 0.05 /
temp = 0.80 silently inherited; llama_model_chat_template
GGUF-internal with CHATML fallback, real Jumi-1 GGUF
unproven (condition b); grammar samplers unwired;
KleidiAI v1.32.0 Apache-2.0 + BSD-3-Clause texts,
shipped split undetermined, GGML_CPU_KLEIDIAI OFF
fallback (condition c, from the real later build);
7 Android CPU variants; zero telemetry tokens in files
read so far (native not proven). Verdict in
`docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-24 section: **rank 1
remains, GO-WITH-CONDITIONS stands** — above LiteRT-LM
(rank 2, .litertlm-only, slice-19 pin
`61c2248d536c4f7519490df43dae367baf0c38ef`) and ONNX Runtime
GenAI (rank 3, ONNX-only, slice-20 pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`); MediaPipe
remains NO-GO (slice 18), sherpa-onnx remains NO-GO as
runner. Precise wording: this slice is an audit only;
slot still honestly empty (loaded=False), loaded requires
the model file present (slice 17); no runner/weights added;
still only smolagents 1.23.0 is actually reused as a library in Jumi;
no candidate is vendored;
`THIRD_PARTY_NOTICES.md` untouched; slice-11 EN exclusion,
slice-17 loaded semantics and the frozen wire unchanged.
Honest test-maintenance note: the scope-header assertions
in `test_beast_slice13.py`, `test_beast_slice14.py`,
`test_beast_slice15.py`, `test_beast_slice16.py`,
`test_beast_slice17.py`, `test_beast_slice18.py`,
`test_beast_slice19.py`, `test_beast_slice20.py`,
`test_beast_slice21.py`, `test_beast_slice22.py` and
`test_beast_slice23.py` were minimally bumped (`317b255`
slice 22 -> `2f1c191` slice 23) for this header move,
guards preserved. Not a device claim.
Guarded by `test_beast_slice24.py`.

**Slice 25 record (2026-12-14):** audit only, on top of `6bc5738` —
sherpa-onnx + llama.cpp coexistence in one Android APK audit,
preparing slice-21 condition (8) (sherpa ASR/KWS coexistence proven
by build+tests+Pixel in the later integration slice) without
satisfying it. Fresh pins: sherpa-onnx tag v1.12.14 still commit
`26aa2fa93210376a89de3a65a1a4dd320c37f5e9`, delta none, LICENSE
Apache-2.0 blob `d645695673349e3947e8e5ae42332d0ac3164cd7`, 11358
bytes; llama.cpp pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`
unchanged as audit target, LICENSE MIT blob
`e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes, with the
delta noted that fresh upstream HEAD moved to
`5e2a182d83913362371493031fe8f3a0c3aa1d82` — the later slice
re-checks its exact pin then, never floats HEAD. Local evidence
read in repo: `fetch_deps.sh` (`SHERPA_VERSION="1.12.14"`, pinned
AAR SHA-256 into `app/libs/`, Bangla+KWS asset copies, EN
intentionally not fetched, 9-entry `ASSET_SHA256SUMS.txt`),
`app/build.gradle.kts` (Chaquopy 16.0.0/Python 3.11, abiFilters
lite arm64-v8a-only else arm64-v8a+armeabi-v7a from one source of
truth Chaquopy reads, `implementation(files("libs/sherpa-onnx.aar"))`,
no tracked .so/.aar/.gguf), `JumiAsr.kt` (OfflineRecognizer,
numThreads 2, assets asr/bn) and `KwsEngine.kt` (KeywordSpotter,
numThreads 1, assets kws). Bodies read via GitHub API/raw at the
pins, one file at a time into own temp, deleted after summarizing;
no clone, no candidate build, no SDK/model/binary download, the
sherpa AAR itself not downloaded. Sherpa side: `libsherpa-onnx-jni.so`
(SHARED JNI over STATIC sherpa-onnx-core) + `libonnxruntime.so`
when BUILD_SHARED_LIBS=ON (script default; onnxruntime 1.17.1),
workflow ABI set arm64-v8a/armeabi-v7a/x86/x86_64, NO OpenMP link
evidenced in root/JNI/Android-build files read (libonnxruntime
internals NOT read), caller numThreads passed through JNI,
`-Wl,-z,max-page-size=16384` evidenced in the root CMake Android
block. Llama side (coexistence facts only): example JNI
`libai-chat.so` via `System.loadLibrary("ai-chat")` linking llama +
llama-common; BUILD_SHARED_LIBS=ON set `libllama.so`,
`libllama-common.so`, `libggml.so`, `libggml-base.so` + 7 backend-DL
`libggml-cpu-` variant MODULEs; GGML_OPENMP ON arm64-v8a with ggml-base
and CPU variants linking OpenMP targets; threads clamp(nproc-2,2..4)
per slice 21. Coexistence answers evidenced-only with explicit
unproven list: no overlap among the evidenced sherpa-copied and
llama/ggml .so names, but Chaquopy packaged .so names appear nowhere
in the repo tree and exact packaged filenames/versioned sonames are
unlisted — later APK lib/ listing owed; duplicate OpenMP runtime
recorded as a later-build DT_NEEDED/readelf symbol check (llama
OpenMP evidenced, sherpa-side OpenMP neither evidenced in files read
nor excluded inside libonnxruntime.so); ABI matrix stated (lite
arm64-v8a clean intersection, full armeabi-v7a vs llama example
FATAL_ERROR vs sherpa armeabi-v7a shipped vs Chaquopy follows
abiFilters — decision owed in the integration slice); thread
contention proof owed (sequential wake-word -> ASR -> answer, no
simultaneous ASR+generate, pool thread counts recorded); llama .so
delta unmeasured against the lite baseline 93337858 bytes; symbol
proof owed (readelf/nm duplicates, DT_NEEDED, slices 22–24 trim
with zero download/http/hf/file-lock symbols, zero-INTERNET merged
manifest, 16 KB alignment for every .so). Carried unchanged:
slice-24 abort design (callback+data BEFORE decode, flip the Jumi
atomic deadline, per-node poll, return 2 = abandonment, never fatal
ggml_abort; condition (a) must be proven in the integration slice
else no-go, not satisfied here); slice-21 unclamped-ctx bug to
avoid; sampler defaults top_k = 40 / top_p = 0.95 / min_p = 0.05 /
temp = 0.80 silently inherited (later slice sets full sampling
explicit); KleidiAI Apache-2.0 + BSD-3-Clause with shipped split
undetermined + GGML_CPU_KLEIDIAI OFF fallback (condition c from the
real build); GGUF-internal chat template, real Jumi-1 GGUF unproven
(condition b); slice-21 condition (8) sherpa coexistence now
carries the obligations above. Verdict in
`docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-25 section: **rank 1
remains, GO-WITH-CONDITIONS stands** — above LiteRT-LM
(rank 2, .litertlm-only, slice-19 pin
`61c2248d536c4f7519490df43dae367baf0c38ef`) and ONNX Runtime
GenAI (rank 3, ONNX-only, slice-20 pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`); MediaPipe
remains NO-GO (slice 18), sherpa-onnx remains NO-GO as
runner (it remains Jumi's ASR/KWS runtime via fetch_deps, not newly
integrated this slice). Precise wording: this slice is an audit only;
slot still honestly empty (loaded=False), loaded requires
the model file present (slice 17); no runner/weights added;
still only smolagents 1.23.0 is actually reused as a library in Jumi;
no candidate is vendored;
`THIRD_PARTY_NOTICES.md` untouched; slice-11 EN exclusion,
slice-17 loaded semantics and the frozen wire unchanged.
Honest test-maintenance note: the scope-header assertions
in `test_beast_slice13.py`, `test_beast_slice14.py`,
`test_beast_slice15.py`, `test_beast_slice16.py`,
`test_beast_slice17.py`, `test_beast_slice18.py`,
`test_beast_slice19.py`, `test_beast_slice20.py`,
`test_beast_slice21.py`, `test_beast_slice22.py`,
`test_beast_slice23.py` and `test_beast_slice24.py` were minimally
bumped (`2f1c191` slice 23 -> `6bc5738` slice 24) for this header
move, guards preserved. Not a device claim.
Guarded by `test_beast_slice25.py`.




**Slice 26 record (2026-12-14):** audit only, on top of `6b4d09c` —
Chaquopy packaged-.so evidence + sherpa-side OpenMP evidence +
armeabi-v7a decision preparation, closing what pinned public sources
can evidence from the three slice-25 coexistence gaps without
satisfying coexistence proof. Fresh pins: sherpa-onnx tag v1.12.14
still commit `26aa2fa93210376a89de3a65a1a4dd320c37f5e9`, delta none,
LICENSE Apache-2.0 blob `d645695673349e3947e8e5ae42332d0ac3164cd7`,
11358 bytes; llama.cpp pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`
unchanged as audit target, LICENSE MIT blob
`e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes, fresh-HEAD
delta `5e2a182d83913362371493031fe8f3a0c3aa1d82` noted, never float
HEAD; Chaquopy newly resolved: canonical `chaquo/chaquopy`, tag
16.0.0 = commit `8f02c3d6e1a68c8b960e31908e6a5e65e971180d`
(2024-10-13), LICENSE.txt MIT blob
`d1d406923181acdce84d3d98939ad30d5e3865fa`, 1076 bytes (recorded
only, bundled nothing; fresh 17.x tags are not the target because
Jumi pins 16.0.0). Local evidence read in repo, unchanged:
`app/build.gradle.kts` (Chaquopy plugin 16.0.0, Python 3.11, no
extractPackages, abiFilters lite arm64-v8a-only else
arm64-v8a+armeabi-v7a read by Chaquopy, sherpa via
`implementation(files("libs/sherpa-onnx.aar"))`, no tracked
.so/.aar/.gguf, no jniLibs dir), `fetch_deps.sh` unchanged. Bodies
read via GitHub API/raw at the pins, one file at a time into own
temp, deleted after summarizing; no clone, no candidate build, no
SDK/plugin/model/binary download, no APK built. Part A (Chaquopy
16.0.0 plugin source): `Common.supportedAbis` for Python 3.11 =
arm64-v8a, armeabi-v7a, x86, x86_64; `PythonPlugin.getAbis` requires
and validates abiFilters; `createJniLibsTasks` copies the target zip
jniLibs/** plus `libchaquopy_java.so` into the app jniLibFolders;
per-ABI jniLibs names evidenced as `libpython3.11.so`,
`libchaquopy_java.so`, `libcrypto_chaquopy.so`,
`libcrypto_python.so`, `libssl_chaquopy.so`, `libssl_python.so`,
`libsqlite3_chaquopy.so`, `libsqlite3_python.so` — no evidenced
overlap with sherpa (`libsherpa-onnx-jni.so`, `libonnxruntime.so`) or
llama/ggml names, exact merged APK filenames still owed from the
later build listing; `chaquopy.so` and the stdlib lib-dynload modules
land in assets (`bootstrap-native/<abi>/`, `stdlib-<abi>` zip), NOT
jniLibs; pip packages install per-ABI and zip into
`requirements-<abi>`/`requirements-common` assets (no
extractPackages in Jumi), so pip .so names are wheel-determined and
unclaimed; 16 KB evidenced for Chaquopy's own libs
(max-page-size=16384 in target/android-env.sh,
ANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON for the runtime CMake), pip
.so alignment still owed per-file by readelf. Part B (sherpa OpenMP):
root CMake, JNI CMake, build-android-arm64-v8a/armv7 scripts,
cmake/onnxruntime.cmake and android.yaml grepped — zero OpenMP hits;
`libonnxruntime.so` is an external prebuilt (onnxruntime 1.17.1 from
csukuangfj/onnxruntime-libs, `jni/<abi>/libonnxruntime.so`, copied
through install/lib into the AAR Jumi downloads), NOT built by
sherpa; its internal OpenMP linkage is NOT determinable from source
texts (the ort-libs HEAD android workflow also greps zero but does
not exist at v1.17.1, so it proves nothing about the shipped
binary) — later-build readelf DT_NEEDED/nm check on the actual AAR
libonnxruntime.so owed, claimed neither way; sherpa root CMake
max-page-size=16384 covers sherpa targets only, not the prebuilt.
Part C (armeabi-v7a, NO decision implemented, NO flavor change):
matrix lite arm64-v8a clean intersection vs full arm64+armeabi (sherpa
ships armeabi-v7a, Chaquopy 3.11 supports it, llama example
FATAL_ERRORs elsewhere and all 7 ggml variants are armv8+); options
prepared only — keep full armeabi-v7a without llama / drop
armeabi-v7a from the full / llama arm64-only both flavors via splits
/ port ggml armeabi — with an audit recommendation (labeled
recommendation only) to choose between the first two in the
integration slice; Pixel 6 is arm64, lite path unaffected, stated
plainly; product decision stays with Rizvi/later slice. Carried
unchanged: slice-24 abort design (callback+data BEFORE decode, flip
the Jumi atomic deadline, per-node poll, return 2 = abandonment,
never fatal ggml_abort; condition (a) else no-go, not satisfied
here); slice-21 unclamped-ctx bug to avoid; sampler defaults top_k =
40 / top_p = 0.95 / min_p = 0.05 / temp = 0.80 silently inherited
(later slice sets full sampling explicit); KleidiAI Apache-2.0 +
BSD-3-Clause with shipped split undetermined + GGML_CPU_KLEIDIAI OFF
fallback (condition c from the real build); GGUF-internal chat
template, real Jumi-1 GGUF unproven (condition b); slice-25
obligations narrowed but standing (APK .so listing all three stacks,
readelf/nm duplicates, DT_NEEDED incl libonnxruntime OpenMP check,
16 KB every .so, zero-INTERNET merged manifest, sequential thread
proof, APK delta vs lite baseline 93337893 bytes at slice-25 CI
49169514046). Verdict in `docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-26
section: **rank 1 remains, GO-WITH-CONDITIONS stands** — above
LiteRT-LM (rank 2, .litertlm-only, slice-19 pin
`61c2248d536c4f7519490df43dae367baf0c38ef`) and ONNX Runtime GenAI
(rank 3, ONNX-only, slice-20 pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`); MediaPipe remains NO-GO
(slice 18), sherpa-onnx remains NO-GO as runner (it remains Jumi's
ASR/KWS runtime via fetch_deps, not newly integrated this slice).
Precise wording: this slice is an audit only; slot still honestly
empty (loaded=False), loaded requires the model file present
(slice 17); no runner/weights added; still only smolagents 1.23.0 is
actually reused as a library in Jumi; no candidate is vendored;
coexistence still NOT proven; `THIRD_PARTY_NOTICES.md` untouched;
slice-11 EN exclusion, slice-17 loaded semantics and the frozen wire
unchanged. Honest test-maintenance note: the scope-header assertions
in `test_beast_slice13.py`, `test_beast_slice14.py`,
`test_beast_slice15.py`, `test_beast_slice16.py`,
`test_beast_slice17.py`, `test_beast_slice18.py`,
`test_beast_slice19.py`, `test_beast_slice20.py`,
`test_beast_slice21.py`, `test_beast_slice22.py`,
`test_beast_slice23.py`, `test_beast_slice24.py` and
`test_beast_slice25.py` were minimally bumped (`6bc5738` slice 24 ->
`6b4d09c` slice 25) for this header move, guards preserved. Not a
device claim. Guarded by `test_beast_slice26.py`.

**Slice 27 record (2026-12-14):** audit only, on top of `6e3921e` —
llama.cpp pin-vs-fresh-HEAD delta assessment, closing the fresh-HEAD
delta noted since slice 25 without moving the pin, adopting HEAD, or
re-running the full audits. Fresh re-verification via GitHub API
only (no clone, no candidate build, no SDK/plugin/model/binary
download, own temp deleted): pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` still exists unchanged
(2026-12-13T19:20:51Z), LICENSE MIT blob
`e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes, at both pin
and fresh HEAD; fresh HEAD at audit time re-verified as
`5e2a182d83913362371493031fe8f3a0c3aa1d82` (2026-12-13T21:49:22Z),
recorded as a delta only, NEVER float HEAD, never the audit target.
Compare API pin...HEAD: ahead_by 3, behind_by 0, total_commits 3,
files 5 — commits `539e713d69f5551e4babf0959c5745b798f59366`
(opencl fused-norm width check), `9e3fbd30fd3a8d5e4d09049115a1a2289b29d168`
(opencl A7 DP4A GEMM) and `5e2a182d83913362371493031fe8f3a0c3aa1d82`
(opencl q4_K gate/up GLU fuse); changed files all OpenCL backend:
`ggml/src/ggml-opencl/ggml-opencl.cpp`,
`ggml/src/ggml-opencl/kernels/gemv_noshuffle_q4_k_f32.cl`,
`ggml/src/ggml-opencl/kernels/quant_a_q8_1.cl`,
`ggml/src/ggml-opencl/ops.h`,
`ggml/src/ggml-opencl/ops/mul_mat_adreno.cpp`. No truncation cap
reached (3 commits / 5 files), corroborated by recursive-tree blob
diff: 5675 entries both sides, truncated false both, exactly those
5 blob files changed plus 5 parent tree objects. Jumi-relevant
surfaces blob-identical pin vs HEAD, key blobs: `include/llama.h`
`b4a6ee628e7ced63793a28911ad9ea01cb47c234`,
`ggml/src/ggml-cpu/ggml-cpu.c`
`2dcb345ae7ac9bb1ba68a41dd44c5b6b9d7afdb0`,
`ggml/src/ggml-cpu/ggml-cpu.cpp`
`4c6499dfea3236cf8d8823d75e05b08890267163`,
`ggml/include/ggml-cpu.h`
`dc6453c6eaa16667f720f987659ad42d03a403a2`,
`ggml/include/ggml-backend.h`
`d5f7a9d83fa260bf43d0b8c40f090d0b0ad2eacb`,
`ggml/src/ggml-backend.cpp`
`560dc94d66a9943b86c9db309c692f2f5d054b58`,
`common/sampling.cpp`
`078bfd984f424573199841633a7fb419ea5d5591`,
`common/chat.cpp`
`6420652ef3b2eca3d99fa830eaf3b1215c553a2d`,
`examples/llama.android/lib/src/main/cpp/ai_chat.cpp`
`33151203577657cf09a1aa2272260873670ec10d`,
`examples/llama.android/lib/src/main/cpp/CMakeLists.txt`
`20c9e3b2c1fdf5bcac0c5a1d5615e60352d00a98`,
`ggml/src/ggml-cpu/CMakeLists.txt`
`172789bd70fa474948fadb67edf7af365a093d9f`,
`common/file-lock.cpp`
`553a06687f9e19b86af741f7caeda0fd7bec1674`; all 98 files under
`examples/llama.android/` blob-unchanged, likewise common
download/hf-cache/http/file-lock/sampling/chat files, root and
common CMakeLists, and ggml-cpu kleidiai files. Answers per
surface: abort/timeout unchanged (llama.h + ggml-cpu poll +
backend blobs identical, no new timeout/cancel API in the delta,
slice-24 design carries, condition (a) still owed); sampling
unchanged (top_k = 40 / top_p = 0.95 / min_p = 0.05 / temp = 0.80
still silently inherited); chat template unchanged (condition b);
Android example unchanged (armeabi FATAL_ERROR still present,
GGML_OPENMP ON unchanged, thread clamp unchanged, slice-21
unclamped ctx bug still present in the example bridge, not fixed
by this delta); shipped surface unchanged (download/http/file-lock
trim list, 7 backend-DL CPU variants, KleidiAI FetchContent block,
root/common CMake all blob-identical); licenses unchanged (root
LICENSE plus licenses/LICENSE-jsonhpp and vendor license
candidates cpp-httplib/sha256/xxhash/rotate-bits/wuffs
blob-unchanged); no slice 21-26 condition invalidated — the delta
touches only the OpenCL backend, which is not on Jumi's Android
CPU route (a future OpenCL/Adreno surface would need its own
re-audit). Explicit not-read list: no file bodies at fresh HEAD
were read (changed OpenCL bodies NOT read; unchanged files NOT
re-read, blob identity is the evidence; KleidiAI tarball NOT
downloaded; no clone/build beyond API texts). Carried unchanged:
rankings (llama.cpp rank 1 GO-WITH-CONDITIONS at the pin,
LiteRT-LM rank 2 .litertlm-only pin
`61c2248d536c4f7519490df43dae367baf0c38ef`, ORT GenAI rank 3
ONNX-only pin `13c2f68d48ef6df293a54e16dee0622545dbfdd5`,
MediaPipe/sherpa-as-runner NO-GO); slice-24 abort BEFORE decode;
slice-21 ctx bug to avoid; sampler explicit later; KleidiAI
condition c; file-lock with download trim; slice-25/26 coexistence
obligations narrowed but standing, coexistence still NOT proven,
APK delta vs lite baseline 93337922 bytes (slice-26 CI run
49171177160); sherpa-onnx not newly integrated this slice
(already ASR/KWS runtime via fetch_deps at v1.12.14). Verdict in
`docs/OPEN_SOURCE_REUSE_AUDIT.md` slice-27 section: **KEEP-PIN** —
pin NOT moved regardless of verdict, fresh HEAD delta only.
Precise wording: this slice is an audit only; slot still honestly
empty (loaded=False), loaded requires the model file present
(slice 17); no runner/weights added; still only smolagents 1.23.0
is actually reused as a library in Jumi; no candidate is vendored;
`THIRD_PARTY_NOTICES.md` untouched; slice-11 EN exclusion,
slice-17 loaded semantics and the frozen wire unchanged. Honest
test-maintenance note: the scope-header assertions in
`test_beast_slice13.py`, `test_beast_slice14.py`,
`test_beast_slice15.py`, `test_beast_slice16.py`,
`test_beast_slice17.py`, `test_beast_slice18.py`,
`test_beast_slice19.py`, `test_beast_slice20.py`,
`test_beast_slice21.py`, `test_beast_slice22.py`,
`test_beast_slice23.py`, `test_beast_slice24.py`,
`test_beast_slice25.py` and `test_beast_slice26.py` were minimally
bumped (`6b4d09c` slice 25 -> `6e3921e` slice 26) for this header
move, guards preserved. Not a device claim. Guarded by
`test_beast_slice27.py`.

**Slice 28 record (2026-12-14):** audit only, on top of `03cf950` —
onnxruntime prebuilt provenance/source-level OpenMP evidence,
closing the one source-auditable hop slice 26 left (the prebuilt
`libonnxruntime.so` 1.17.1 internal linkage) as far as texts allow,
without downloading any binary/tarball, cloning, building or
integrating anything. Step 0 (sherpa pin evidence, not assumed):
at sherpa pin `26aa2fa93210376a89de3a65a1a4dd320c37f5e9` (tag
v1.12.14 re-verified, LICENSE Apache-2.0 blob
`d645695673349e3947e8e5ae42332d0ac3164cd7`, 11358 bytes), both
`build-android-arm64-v8a.sh` (8180 bytes, blob
`7de2e6815206da9f5b68d0386fcc75f1675f5e5d`) and
`build-android-armv7-eabi.sh` (6549 bytes, blob
`e08b8855207e5d4cb3f2a05523e898d2be77ac95`) set
`onnxruntime_version=1.17.1` and download
`https://github.com/csukuangfj/onnxruntime-libs/releases/download/v${onnxruntime_version}/onnxruntime-android-${onnxruntime_version}.zip`
when `BUILD_SHARED_LIBS=ON` (script default), exporting
`jni/<abi>/` as `SHERPA_ONNXRUNTIME_LIB_DIR`;
`cmake/onnxruntime.cmake` (8620 bytes, blob
`801133f36246cb5de9a1b10f4884c4c0e98ae5ac`) consumes it as an
IMPORTED shared library. Part A (csukuangfj/onnxruntime-libs at
that exact ref, GitHub API/raw metadata + small texts only): tag
`v1.17.1` = commit `067e50a187992178764cf66faa38b79bdb92c71b`
(2024-02-16T13:28:26Z, "disable auto build"); recursive tree
8 entries, truncated false — `README.md` 225 bytes (blob
`972a8749a7d531bc28f8a1ff3f9a6eb4c26ceafb`) + exactly five
workflows (arm-linux-gnueabihf 7524, ios 25227, macos-static 7647,
windows-x64 7052, windows-x86 7072 bytes); NO LICENSE file at the
ref (license endpoint 404, repo license null; carried
`libonnxruntime.so` binaries are release assets, not committed —
`onnxruntime-android-1.17.1.zip` 25166852 bytes metadata only, NOT
downloaded, plus static zips and text `deps.txt` 6846 bytes read).
OpenMP-token grep across all 5 workflow files at the tag: zero hits
every file; `android` mentions: zero in all 5 — there is no Android
build recipe in the v1.17.1 tree (later-HEAD `android-shared.yaml`
is not the 1.17.1 recipe). The non-Android workflows evidence the
upstream hop pattern (checkout `microsoft/onnxruntime` at
`v${ONNXRUNTIME_VERSION}`, then `tools/ci_build/build.py`, no
OpenMP flag). Part B (one upstream hop, microsoft/onnxruntime
`v1.17.1` = `8f5c79cb63f09ef1302e85081093a3fe4da1bc7d`, LICENSE MIT
blob `48bc6bb4996ac924359e8e28b9ae88970e5ed3fc`, 1073 bytes, SPDX
MIT): `tools/ci_build/build.py` (125965 bytes, blob
`31f242cce1a2397256fe0b38844f823b158c1731`) has 0 openmp hits and no
`--use_openmp` argument (Android = `--android`/`--android_abi`
default arm64-v8a/`--android_api` default 27 + NDK toolchain only);
`cmake/CMakeLists.txt` (81968 bytes, blob
`94d650f6852357786e0e669c6d1140fc18948e50`) has 4 openmp-word hits
only (`DNNL_OPENMP` under default-OFF DNNL, TVM-only `USE_OPENMP gnu`
string, openmpi paths) and no `onnxruntime_USE_OPENMP` option;
`cmake/onnxruntime.cmake` + `adjust_global_compile_flags.cmake`
zero openmp hits each; threadpool option
`onnxruntime_USE_LOCK_FREE_QUEUE` default OFF; MLAS threading.cpp
normal build dispatches via ORT threadpool. Docs at the pin mention
`--use_openmp` while pinned build.py has no such argument —
recorded, unresolved. Answer at source level: no OpenMP enable
switch/default evidenced in upstream files read, BUT the shipped
Android zip's build command is not determinable — the evidence
chain ends at the missing Android build recipe hop in
csukuangfj/onnxruntime-libs v1.17.1. Not binary-proven: readelf
DT_NEEDED/nm on the actual AAR `libonnxruntime.so` still owed.
Part C (sherpa runtime settings, 6 csrc files read at pin):
`session.cc` `GetSessionOptionsImpl` sets BOTH
`SetIntraOpNumThreads(num_threads)` and
`SetInterOpNumThreads(num_threads)` to the one caller value; Jumi
callers pass ASR numThreads=2 (THREADS=2, `JumiAsr.kt`) and KWS
numThreads=1 (`KwsEngine.kt`) — code-evidenced only, no runtime
claim. Part D (attribution check, read-only, nothing edited):
`THIRD_PARTY_NOTICES.md` has zero hits for `libonnxruntime` /
`onnxruntime-libs` / `1.17.1` (sherpa Apache-2.0 full text only);
this inventory records the prebuilt provenance in prose but no MIT
attribution — the prebuilt's license attribution is missing in both
files and becomes a later-integration-slice obligation (bundle
upstream ORT MIT blob above + table row when the shipped `.so`
listing is confirmed). Carried unchanged: rankings (llama.cpp
rank 1 GO-WITH-CONDITIONS at pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79`, KEEP-PIN stands, fresh
HEAD delta only NEVER float HEAD, pin NOT moved; LiteRT-LM rank 2
pin `61c2248d536c4f7519490df43dae367baf0c38ef`; ORT GenAI rank 3
pin `13c2f68d48ef6df293a54e16dee0622545dbfdd5`; MediaPipe/
sherpa-as-runner NO-GO); slice-24 abort BEFORE decode, condition
(a) still owed; slice-21 ctx bug to avoid; sampler top_k = 40
silently inherited, later explicit; KleidiAI condition (c);
file-lock with download trim; chat-template condition (b);
slice-26 armeabi options, no decision implemented; slice-25/26
coexistence obligations narrowed but standing, coexistence still
NOT proven, readelf/nm incl. libonnxruntime.so owed, APK delta vs
lite baseline 93337881 bytes (slice-27 CI run 49172428939);
sherpa-onnx not newly integrated this slice (already ASR/KWS
runtime via fetch_deps at v1.12.14). Precise wording: this slice is
an audit only; slot still honestly empty (loaded=False), loaded
requires the model file present (slice 17); no runner/weights
added; still only smolagents 1.23.0 is actually reused as a library
in Jumi; no candidate is vendored; `THIRD_PARTY_NOTICES.md`
untouched; slice-11 EN exclusion, slice-17 loaded semantics and the
frozen wire unchanged. Honest test-maintenance note: the
scope-header assertions in `test_beast_slice13.py` through
`test_beast_slice27.py` were minimally bumped (`6e3921e` slice 26 ->
`03cf950` slice 27) for this header move, guards preserved. Not a
device claim. Guarded by `test_beast_slice28.py`.

**Slice 29 record (2026-12-14):** implementation (license
attribution only) on top of `5c6661b` — prebuilt ONNX Runtime MIT
attribution in the bundled notices, closing the slice-28 Part D gap.
Fetched ONLY the microsoft/onnxruntime v1.17.1 LICENSE (commit `8f5c79cb63f09ef1302e85081093a3fe4da1bc7d`,
blob `48bc6bb4996ac924359e8e28b9ae88970e5ed3fc`, 1073 bytes, SHA-256 `2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c`, blob SHA-1 verified);
no zip/.so/model/tarball downloaded. Root `THIRD_PARTY_NOTICES.md` gained a
Platform components table row for prebuilt ONNX Runtime 1.17.1
`libonnxruntime.so` as consumed by the sherpa-onnx pin (`26aa2fa93210376a89de3a65a1a4dd320c37f5e9`)
via the csukuangfj/onnxruntime-libs v1.17.1 release (tag commit
`067e50a187992178764cf66faa38b79bdb92c71b`), plus an Appendix 2 section after the sherpa-onnx
Apache-2.0 record with the verbatim upstream MIT text; the entry states
the ort-libs tag itself has no LICENSE/Android recipe (slice 28), does
NOT claim that repo is MIT-licensed as a repo, and binary-internal
provenance is still unproven (readelf/nm still owed). Bundled asset copy
byte-identical (root==asset, cmp clean); new notices 271097 bytes
SHA-256 `ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`. Section 3 table row above carries the MIT
attribution + upstream pin/blob/text location for the prebuilt. No new
component integrated; no runtime/Kotlin/Gradle/fetch_deps change;
sherpa-onnx Apache-2.0 record intact and distinct; rankings + llama
KEEP-PIN (pin `261cd49cda06bcecb74380acc9c6565a22fd0a79` NOT moved, NEVER float HEAD) unchanged;
coexistence still NOT proven; slice-11 EN exclusion + 9-entry manifest,
slice-17 loaded semantics (loaded=False shipped slot) and the frozen
wire unchanged; slice-24 abort BEFORE decode condition (a) still owed,
sampler top_k = 40 silently inherited later explicit, chat-template
condition (b), KleidiAI condition (c) and the slice-21 ctx unclamped
bug to avoid unchanged. Honest test-maintenance note: prior
notices-hash guards in `test_beast_slice15.py` through
`test_beast_slice28.py` were minimally updated to the new recorded
size/hash with a slice-29-supersedes comment (that guard only, no other
guard weakened), and scope-header assertions in
`test_beast_slice13.py` through `test_beast_slice28.py` were minimally
bumped (`03cf950` slice 27 -> `5c6661b` slice 28) for this header move,
guards preserved. Still only smolagents 1.23.0 is actually reused as a
library; sherpa-onnx not newly integrated this slice. Not a device
claim. Guarded by `test_beast_slice29.py`.



**Slice 30 record (2026-12-14):** audit only, on top of `5d60e1c` —
LiteRT-LM pin-vs-fresh-HEAD delta assessment, pin NOT moved regardless
of verdict (KEEP-PIN verdict; NEVER float HEAD, fresh HEAD never the
audit target). Exact pin `61c2248d536c4f7519490df43dae367baf0c38ef`
re-verified unchanged (2026-12-13T13:14:36Z); LICENSE Apache-2.0 blob
`261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64` 11357 bytes identical at pin
and HEAD. Fresh HEAD `4491d04ab93a83543d997944540b3a8f503eb712`
(2026-12-13T22:20:47Z) recorded as delta only; compare API ahead_by 3 /
behind_by 0 / total_commits 3 / files 50; commits
`644308d784aed7e670f1705fbc8f407ed85938f0`,
`73da6b250a1dbcf467a02ae22e055231b3110fea` and
`4491d04ab93a83543d997944540b3a8f503eb712` (FST/GemmaModelConstraintProvider
purge + --experimental_gpu_kernel_batch_size CLI flag). Recursive-tree
blob diff: pin 2445 entries, HEAD 2424 entries, truncated false both;
17 removed blobs + 33 modified blobs = 50 blob paths (matching compare
files 50), including removed
`cmake/patches/stubs/gemma_model_constraint_provider.cc`,
`prebuilt/android_arm64/libGemmaModelConstraintProvider.so`,
`prebuilt/android_x86_64/libGemmaModelConstraintProvider.so` and
`runtime/components/constrained_decoding/gemma_model_constraint_provider.h`
and modified `runtime/engine/engine_settings.cc`,
`runtime/conversation/model_data_processor/gemma4_data_processor.cc`,
`runtime/conversation/model_data_processor/function_gemma_data_processor.cc`,
`runtime/components/constrained_decoding/BUILD` and
`runtime/components/constrained_decoding/constraint_provider_config.h`.
Zero Jumi-relevant Kotlin/LICENSE/doc changes: all 22 `.kt` files
blob-identical (Engine.kt blob
`ed56d517d44cc50f5b19913c0e76eadd28771c37`, Conversation.kt blob
`aa4a9d38b06014f15c185fdb28ab6323ccf381c1`, Session.kt blob
`a6aebfdb76a22c19d6e47e998b50af524d40f6d1`, Config.kt blob
`3f9953b5c893da36c591349263c254409927cb07`, Message.kt blob
`e59fab0e6942876d34bfed611026428f1139e242`, Tool.kt blob
`13c1bbe319579f2d8d631ffaa7ff71c2191ecc1a`, ResponseFormat.kt blob
`61c859faaa227706c5e146f5dcf0b3e61487055c`, NativeLibraryLoader.kt blob
`3516b25c55ec6a2c30c79a0d8280750db662f759`), getting_started.md blob
`fb1722e1422c801eba12ad3a55af11c3be5f7390` and Kotlin BUILD blob
`bfe625b2377258b3a72793042879bb0a5f5c2004` identical, so
automaticToolCalling still defaults true (force false + empty tools
condition stands), cancelProcess still exists with still no Kotlin
timeout API evidenced (wrapper timeout condition stands), Maven
coordinate com.google.ai.edge.litertlm:litertlm-android unchanged
(pin exact version, never latest.release), .litertlm single-file +
chatTemplate override unchanged, SamplerConfig bounds unchanged, and
Kotlin network/telemetry greps from slice 19 carry over by blob
identity (native bodies NOT read, still not proven). No file bodies
at fresh HEAD were read; changed native bodies NOT read. Rankings
intact (llama.cpp rank 1 GO-WITH-CONDITIONS at
`261cd49cda06bcecb74380acc9c6565a22fd0a79`, LiteRT-LM rank 2
.litertlm-only, ORT GenAI rank 3 at
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`, MediaPipe/sherpa-as-runner
NO-GO); coexistence still NOT proven; APK delta vs lite baseline
93339862 bytes owed; sampler top_k = 40 silently inherited later
explicit, chat-template condition (b), KleidiAI condition (c) and the
slice-21 ctx unclamped bug to avoid unchanged; slice-24 abort BEFORE
decode condition (a) still owed. No candidate vendored/integrated,
nothing cloned or downloaded beyond small API texts; slot still
honestly empty (loaded=False); still only smolagents 1.23.0 is actually
reused as a library; sherpa-onnx not newly integrated this slice.
`THIRD_PARTY_NOTICES.md` untouched (271097 bytes, SHA-256
`ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`,
root==asset). Honest test-maintenance note: scope-header assertions in
`test_beast_slice13.py` through `test_beast_slice29.py` were minimally
bumped (`5c6661b` slice 28 -> `5d60e1c` slice 29) for this header move,
guards preserved. Not a device claim. Guarded by
`test_beast_slice30.py`.

**Slice 31 record (2026-12-14):** audit only, on top of `8045afd` —
ONNX Runtime GenAI pin-vs-fresh-HEAD delta assessment, pin NOT moved
regardless of verdict (KEEP-PIN verdict; NEVER float HEAD, fresh HEAD
is exactly the pin). Exact pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` re-verified unchanged
(2026-12-13T06:08:22Z, "Add OgaLoadImagesFromPixels for decoded image
input (#3022)"); LICENSE MIT blob
`9e841e7a26e4eb057b24511e7b92d42b257a80e5` 1141 bytes identical at pin
and HEAD; VERSION_INFO blob `10b5067180b8adb297628032ffb17d11a7b6bd4a`
10 bytes body `0.20.0-dev`; latest release context `v0.20.0`
(2026-11-14) recorded only, not targeted. Fresh HEAD of
microsoft/onnxruntime-genai main at audit time is the identical
commit `13c2f68d48ef6df293a54e16dee0622545dbfdd5`; compare API status
identical, ahead_by 0 / behind_by 0 / total_commits 0 / files 0.
Recursive-tree blob diff: pin 1968 entries, HEAD 1968 entries,
truncated false both; 0 only-pin blobs, 0 only-HEAD blobs, 0 changed
blobs. Zero Jumi-relevant changes because there is no delta: LICENSE,
Model.java blob `558bb2593e486a320d740f2d009735dbdb7b6b2d`, Config.java
blob `1b9aa83141e88ea411270c7544488010b57ecf51`, GeneratorParams.java
blob `9e9f820ec1a43504104c16d6edb46e20077d8f1b`, Generator.java blob
`946ed15d9f89b16dee69c7ad3eb4c6e0d364dde4`, Tokenizer.java blob
`03f20f963b8ba8f930f902ff721ad475e9259ead`, GenAI.java blob
`09f102ee5f97f7cd6daf0a2cd5896c5cdb9d4e18`, SimpleGenAI.java blob
`8939dbea3d7c3159a0e6fb3314f857e089d3e4fd`, TelemetryInitializer.java
blob `fc045295807ed9cd6f562d6893c23a30b10e1172`, both manifests,
AndroidBuild.md, build-android.gradle, build_aar_package.py blob
`682c86206e556a4e94819c6dbbc488789d6515ab` and the GenerationTest /
GeneratorParamsTest blobs are all blob-identical (same commit), so
still no cancel/abort/timeout API in the Java layer (zero hits in
slice 20), still no grammar/tool-execution API beyond
getBotTokenId/getEotTokenId token-id getters, telemetry-off route
unchanged (--no_telemetry build flag plus GenAI.setTelemetry(false)
plus no INTERNET/ACCESS_NETWORK_STATE in the empty library manifest,
native default NOT proven), packaging still self-built AAR only
evidenced with no published GenAI AAR Maven coordinate evidenced,
model-directory + genai_config.json (56 paths each side) +
Tokenizer.applyChatTemplate and max_length search-option behaviour
(unknown option throws GenAIException) unchanged. No changed-path
bodies exist to read and no unchanged relevant body was re-read at
HEAD except the 10-byte VERSION_INFO check; native C++/JNI bodies,
model files and AAR binaries NOT read/downloaded. Rankings intact
(llama.cpp rank 1 GO-WITH-CONDITIONS at
`261cd49cda06bcecb74380acc9c6565a22fd0a79`, LiteRT-LM rank 2
.litertlm-only at `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN from slice 30, ORT GenAI rank 3 ONNX-only at
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`, MediaPipe/sherpa-as-runner
NO-GO); coexistence still NOT proven; APK delta vs lite baseline
93339965 bytes owed; sampler top_k = 40 silently inherited later
explicit, chat-template condition (b), KleidiAI condition (c) and the
slice-21 ctx unclamped bug to avoid unchanged; slice-24 abort BEFORE
decode condition (a) still owed. No candidate vendored/integrated,
nothing cloned or downloaded beyond small API texts; slot still
honestly empty (loaded=False); still only smolagents 1.23.0 is actually
reused as a library; sherpa-onnx not newly integrated this slice.
`THIRD_PARTY_NOTICES.md` untouched (271097 bytes, SHA-256
`ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`,
root==asset). Honest test-maintenance note: scope-header assertions in
`test_beast_slice13.py` through `test_beast_slice30.py` were minimally
bumped (`5d60e1c` slice 29 -> `8045afd` slice 30) for this header move,
guards preserved. Not a device claim. Guarded by
`test_beast_slice31.py`.

**Slice 32 record (2026-12-14):** audit only, on top of `e29e4b6` —
sherpa-onnx pin-vs-fresh-HEAD delta assessment, pin NOT moved
regardless of verdict (NEW-PIN-CANDIDATE-NEEDS-REAUDIT verdict; NEVER
float HEAD). Exact pin tag `v1.12.14` =
`26aa2fa93210376a89de3a65a1a4dd320c37f5e9` (2025-09-18T07:09:10Z)
re-verified unchanged; LICENSE Apache-2.0 blob
`d645695673349e3947e8e5ae42332d0ac3164cd7` 11358 bytes identical at pin
and HEAD; latest version-tag context `v2.0.4` (2026-12-09) and
releases/latest `js-vad` (2026-12-12) recorded only, not targeted.
Fresh HEAD of k2-fsa/sherpa-onnx master (canonical repo per
fetch_deps.sh SHERPA_URL; default branch master) at audit time is
`bac966d783e45b7661235bae406a0a38232cb3c4` (2026-12-12T04:22:11Z);
compare API status ahead, ahead_by 995 / behind_by 0 /
total_commits 995 (files/commits lists returned capped at 300/250, so
completeness taken from recursive trees: pin 5562 entries, HEAD 9674
entries, truncated false both; blobs pin 4204 / HEAD 7477, 226
only-pin blobs, 3499 only-HEAD blobs, 1560 changed blobs).
Per-surface vs slices 25/26/28: (a) Android build scripts' consumed
onnxruntime version CHANGED at HEAD — pin hard-codes 1.17.1
(arm64 blob `7de2e681...`, armv7 blob `e08b8855...`), HEAD defaults
to env-overridable 1.28.2 (`${SHERPA_ONNX_ONNXRUNTIME_VERSION:-1.28.2}`,
arm64 blob `4d477a39...`, armv7 blob `ee3b327e...`), same
csukuangfj/onnxruntime-libs zip host; cmake/onnxruntime.cmake also
changed (`801133f3...` -> `392056c0...`), so adopting a newer sherpa
changes the shipped prebuilt version and the slice-28/29 provenance +
MIT notices attribution for 1.17.1 would need redoing — the shipped
pin still consumes 1.17.1. (b) Bindings CHANGED as files:
kotlin-api FeatureConfig.kt UNCHANGED (`2d2eba45...`), OfflineRecognizer.kt
CHANGED (`43e09196...` 25719 -> `6ecc289f...` 57275 bytes),
KeywordSpotter.kt CHANGED (`5b3cdbb7...` -> `0468a580...`), OnlineStream.kt
CHANGED (`cb15a9a4...` -> `10497eb0...`); java-api FeatureConfig.java +
KeywordSpotterConfig.java UNCHANGED, OfflineRecognizer/OfflineRecognizerConfig/
OfflineModelConfig/OfflineTransducerModelConfig/OfflineWhisperModelConfig/
KeywordSpotter/OnlineModelConfig/OnlineTransducerModelConfig/OnlineStream/
OfflineStream CHANGED; native jni offline-recognizer.cc, keyword-spotter.cc,
online-recognizer.cc, offline-stream.cc, online-stream.cc CHANGED and
jni/CMakeLists.txt CHANGED (`cff5ea6e...` -> `380f6696...`, added sources +
`-Wl,--version-script=sherpa-onnx-symbols.lds` on Android/UNIX); AAR Kotlin
files are path stubs into kotlin-api and unchanged. Every field Jumi's
Kotlin sets is evidenced still present at HEAD by grep (featConfig,
decodingMethod, maxActivePaths, modelConfig, transducer/whisper,
encoder/decoder/joiner, tokens, numThreads, modelType, language, task,
keywordsFile/Score/Threshold, numTrailingBlanks, createStream), but full
signature compatibility is NOT proven (no field-by-field diff, no build).
(c) session.cc CHANGED (`a33594f0...` 10341 -> `902d5f27...` 33547 bytes):
GetSessionOptionsImpl still sets intra=inter=num_threads (HEAD lines
443/445) with NEW CapNumThreads capping to the CPU limit, plus a new
GetProbeSessionOptions 1/1 path; slice-28 statement carries over for the
main impl with the capping nuance. (d) 16KB flag unchanged: root
CMakeLists.txt sets `-Wl,-z,max-page-size=16384` at pin line 149 and
HEAD line 233 (zero hits in jni/csrc CMakeLists either side). (e)
LICENSE identical blob; zero NOTICE-named blobs in either tree.
(f) zero telemetry/analytics/socket hits in the HEAD files read
(session.cc, the three JNI recognizer/spotter sources, the java-api and
kotlin-api files grepped, jni/CMakeLists.txt, both Android build
scripts, cmake/onnxruntime.cmake; https hits are doc comments only);
build scripts wget the ort-libs zip at build time on both pin and HEAD
(pre-existing build-time fetch, not runtime telemetry). Zero llm/llama
paths in either tree, so sherpa-as-runner NO-GO (slice 16) unchanged.
Native ASR/KWS core bodies beyond session/JNI signatures, model files,
prebuilt binaries, non-Android platforms and other examples NOT
read/downloaded; ort-libs not re-audited. Rankings intact (llama.cpp
rank 1 GO-WITH-CONDITIONS at `261cd49cda06bcecb74380acc9c6565a22fd0a79`
KEEP-PIN slice 27, LiteRT-LM rank 2 .litertlm-only at
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN slice 30, ORT GenAI
rank 3 ONNX-only at `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN
slice 31, MediaPipe/sherpa-as-runner NO-GO); coexistence still NOT
proven; APK delta vs lite baseline 93339920 bytes owed; sampler
top_k = 40 silently inherited later explicit, chat-template condition
(b), KleidiAI condition (c) and the slice-21 ctx unclamped bug to avoid
unchanged; slice-24 abort BEFORE decode condition (a) still owed. No
candidate vendored/integrated, nothing cloned or downloaded beyond small
API texts; slot still honestly empty (loaded=False); still only
smolagents 1.23.0 is actually reused as a library; sherpa-onnx not newly
integrated this slice. `THIRD_PARTY_NOTICES.md` untouched (271097 bytes,
SHA-256 `ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`,
root==asset). Honest test-maintenance note: scope-header assertions in
`test_beast_slice13.py` through `test_beast_slice31.py` were minimally
bumped (`8045afd` slice 30 -> `e29e4b6` slice 31) for this header move,
guards preserved. Not a device claim. Guarded by
`test_beast_slice32.py`.

**Slice 33 record (2026-12-14):** audit only, on top of `a89545e` —
sherpa-onnx candidate v2.0.4 re-audit, pin NOT moved
regardless of verdict (CANDIDATE-ACCEPTABLE-FOR-LATER-EXPLICIT-UPGRADE-SLICE
verdict with enumerated conditions; NEVER float HEAD).
Candidate tag `v2.0.4` is a lightweight tag =
`4d40f91e0ddedf4bc7937aee5a2ca5862785a745`
(2026-12-09T09:28:34Z, tree
`bdafd437add866022176cb56fee538529248d08c`); pin tag
`v1.12.14` = `26aa2fa93210376a89de3a65a1a4dd320c37f5e9`
re-verified unchanged; LICENSE Apache-2.0 blob
`d645695673349e3947e8e5ae42332d0ac3164cd7` 11358 bytes
identical at pin, candidate, and HEAD-context
(`bac966d783e45b7661235bae406a0a38232cb3c4`, slice-32
context only, never targeted). Compare API status ahead,
ahead_by 977 / behind_by 0 / total_commits 977
(files/commits lists capped at 300/250; completeness from
recursive trees: pin 5562 entries, candidate 9646
entries, truncated false both; blobs pin 4204 /
candidate 7452, 226 only-pin blobs, 3474 only-candidate
blobs, 1547 changed blobs). Zero llm/llama paths and
zero NOTICE-named blobs in either tree. Path correction
recorded: Android scripts live at repo ROOT
(`build-android-arm64-v8a.sh`, `build-android-armv7-eabi.sh`),
not under `scripts/`. At the exact candidate tag both
scripts consume onnxruntime 1.28.2 via
`${SHERPA_ONNX_ONNXRUNTIME_VERSION:-1.28.2}` (arm64 line
93, armv7 line 94) plus a `SHERPA_ONNX_ONNXRUNTIME_ROOT`
local-root override, same ort-libs zip host as pin (pin
hard-codes 1.17.1; shipped pin still consumes 1.17.1).
Ort provenance for 1.28.2 (metadata/workflow text only,
nothing downloaded): csukuangfj/onnxruntime-libs tag
v1.28.2 = `5cc3d2e84d9eade2562cf29a93fa3a520a75ca57`,
tree 59 entries truncated false including
`.github/workflows/android-shared.yaml` recipe (builds
microsoft/onnxruntime at that version, packages
jni/<abi>/libonnxruntime.so), still NO LICENSE and NO
committed .so at the tag; release zip
`onnxruntime-android-1.28.2.zip` 33765715 bytes metadata
only. Upstream microsoft/onnxruntime v1.28.2 =
`33ca9628233dc8f002435e868d4c2e9f82766ca1`, LICENSE blob
`48bc6bb4996ac924359e8e28b9ae88970e5ed3fc` 1073 bytes
IDENTICAL to v1.17.1 — so the slice-29 bundled MIT text
bytes already match, but a later adoption must re-point
the notices attribution 1.17.1 -> 1.28.2 and must not
claim the ort-libs repo is MIT-licensed; readelf/nm on
the actual libonnxruntime.so still owed. Signature
compatibility scoped to the Jumi-used kotlin-api/AAR
surface read at pin AND candidate (local inventory:
JumiAsr.kt Offline* + KwsEngine.kt KeywordSpotter/
OnlineModelConfig; Jumi calls no OnlineRecognizer
class): FeatureConfig.kt UNCHANGED identical blob;
OfflineStream/OnlineStream/KeywordSpotter/
OfflineRecognizer/OnlineModelConfig groups all
changed-compatibly for every Jumi-used symbol —
used fields/defaults present (incl. inserted defaulted
OfflineModelConfig fields and OnlineModelConfig
`kaldi` insertion before tokens, compatible for Jumi's
named-argument calls; trailing qnnConfig additions),
candidate `require(ptr != 0L)` tightening recorded
(KwsEngine ptr==0 branch becomes unreachable-throw,
handled by catch Throwable), JNI-internal external
getResult return changes recorded; java-api bodies NOT
signature-read (unverified-not-read, not the shipped
route) — no whole-API claim, and no broken Jumi-used
kotlin-api signature found. Session: CapNumThreads
capping at candidate with GetSessionOptionsImpl still
SetIntraOpNumThreads(num_threads) +
SetInterOpNumThreads(num_threads) (intra=inter=
num_threads, ASR 2 / KWS 1 callers unchanged, runtime
capping nuance unproven); root CMakeLists 16KB
`-Wl,-z,max-page-size=16384` at candidate line 233.
Network grep over candidate files read: zero
telemetry/analytics hits; https hits are build-time
wget/doc comments only; root CMakeLists
SHERPA_ONNX_ENABLE_WEBSOCKET default ON (Android
scripts zero websocket hits) — upgrade slice must prove
OFF/unwired in its actual configure; native core beyond
files read not proven. fetch_deps facts recorded only:
candidate version string 2.0.4 needs SHERPA_SHA256
recomputed together (not computed here); BN_BASE
SayedShaun/bangla-zipformer-onnx and KWS 2025-12-20
tarball unchanged in evidence read; model repos not
re-audited beyond slice-9/11. Rankings intact
(llama.cpp rank 1 GO-WITH-CONDITIONS at
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN
slice 27, LiteRT-LM rank 2 .litertlm-only at
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN
slice 30, ORT GenAI rank 3 ONNX-only at
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN
slice 31, MediaPipe/sherpa-as-runner NO-GO);
coexistence still NOT proven; APK delta vs lite
baseline 93339953 bytes owed (slice-32 run
49179038703); sampler top_k = 40 silently inherited
later explicit, chat-template condition (b),
KleidiAI condition (c) and the slice-21 ctx unclamped
bug to avoid unchanged; slice-24 abort BEFORE decode
condition (a) still owed, this audit does not satisfy
it. No candidate vendored/integrated, nothing cloned
or downloaded beyond small API texts; slot still
honestly empty (loaded=False,
filesDir/models/jumi-1.gguf); still only smolagents
1.23.0 is actually reused as a library; sherpa-onnx
not newly integrated this slice. `THIRD_PARTY_NOTICES.md`
untouched (271097 bytes, SHA-256
`ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`,
root==asset). Honest test-maintenance note:
scope-header assertions in `test_beast_slice13.py`
through `test_beast_slice32.py` were minimally bumped
(`e29e4b6` slice 31 -> `a89545e` slice 32) for this
header move, guards preserved. Not a device claim.
Guarded by `test_beast_slice33.py`.

**Slice 34 record (2026-12-14):** audit only, on top of `82ada56` —
sherpa-onnx upgrade preflight, pin NOT moved regardless of verdict
(PREFLIGHT-READY-FOR-LATER-EXPLICIT-UPGRADE-SLICE verdict with
enumerated checklist; NEVER float HEAD; candidate not targeted until
the upgrade slice). Candidate tag `v2.0.4` re-verified afresh as
lightweight tag = `4d40f91e0ddedf4bc7937aee5a2ca5862785a745`
(2026-12-09T09:28:34Z) still exists unchanged and is still the latest
version tag (recent-tags metadata: `xcframework`, `vocoder-models`,
then `v2.0.4` newest version tag); pin `v1.12.14` =
`26aa2fa93210376a89de3a65a1a4dd320c37f5e9` unchanged; LICENSE
Apache-2.0 blob `d645695673349e3947e8e5ae42332d0ac3164cd7` 11358 bytes
identical at pin, candidate, HEAD-context. Candidate-vs-fresh-HEAD:
HEAD `bac966d783e45b7661235bae406a0a38232cb3c4` (2026-12-12T04:22:11Z,
delta-only context, never targeted), compare status ahead, ahead_by
18 / behind_by 0 / total_commits 18 / files 122 not truncated;
recursive trees candidate 9646 entries / HEAD 9674 entries truncated
false both. Only relevant changed path is
`sherpa-onnx/csrc/CMakeLists.txt` (FireRedVAD/vad-stream-state
sources + `-lm` guard + test sources, patch read); zero slice-33
surfaces touched (Android scripts, ort default, kotlin/java-api,
session.cc, root CMake websocket/16KB, LICENSE, NOTICE, llm) — no
slice-33 condition affected. NO HEAD bodies read beyond compare
list/patch, LICENSE blob metadata, tree metadata. java-api at
candidate: 122 entries, Maven pom, same package
`com.k2fsa.sherpa.onnx`, key heads read (OfflineRecognizer.java,
KeywordSpotter.java, FeatureConfig.java); Jumi calls Kotlin only —
verdict not-used-by-Jumi, and packaging-overlap-risk unresolved at
text level (upgrade slice must list candidate AAR classes.jar:
kotlin-api present, no duplicate-class conflict); rest
unverified-not-read, no whole-API claim. Websocket at candidate:
root CMakeLists line 62 option
`SHERPA_ONNX_ENABLE_WEBSOCKET` default ON, lines 594-597 include
websocketpp/asio; csrc executables only under
`SHERPA_ONNX_ENABLE_WEBSOCKET AND SHERPA_ONNX_ENABLE_BINARY`
(line 774); Android scripts (259/216 lines read) zero websocket
hits and default `SHERPA_ONNX_ENABLE_BINARY=OFF`, never set the
websocket flag — so no websocket executable compiles/links on the
Android route, but OFF is NOT proven at configure; upgrade slice
must pass/record `-DSHERPA_ONNX_ENABLE_WEBSOCKET=OFF` + no-fetch log
+ symbol/manifest check. Local fetch_deps.sh facts (read actual
file): `SHERPA_VERSION="1.12.14"`, URL pattern
`.../download/v${SHERPA_VERSION}/sherpa-onnx-${SHERPA_VERSION}.aar`
to cache then `libs/sherpa-onnx.aar`, `SHERPA_SHA256` =
`5a629a899888cb2760e245d9d5340858b15591aee7fa13644cf57199ff2829b9`
verified every run (abort on mismatch); BN via
SayedShaun/bangla-zipformer-onnx int8 + tokens.txt, KWS via
kws-models 2025-12-20 tarball, both verified by 9-entry
ASSET_SHA256SUMS.txt; EN block absent by slice-11 design. Candidate
AAR metadata without downloading: 58117176 bytes; release
checksum.txt 36677 bytes lists SHA-1
`1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc`
(not SHA-256) — upgrade slice must change version + recompute
SHA256 together from the archive streamed in CI (low local disk),
never this slice. BN/KWS URLs re-checked HEAD-only: both HTTP 302
live. Interplay: slice-15 EN conversion re-checks the pinned sherpa
export script if sherpa upgrades first; no conversion executed.
Notices repoint plan recorded only (no notices edited): texts
mentioning 1.17.1 are THIRD_PARTY_NOTICES.md Platform row (line 142),
Appendix 2 entry (lines 4293-4296), this inventory section-3 row;
upgrade replaces attribution/version to 1.28.2 (upstream commit
`33ca9628233dc8f002435e868d4c2e9f82766ca1`, LICENSE blob
`48bc6bb4996ac924359e8e28b9ae88970e5ed3fc` 1073 bytes, SHA-256
`2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c`,
bytes identical) and sherpa version wording, never claiming
ort-libs MIT-licensed. Kotlin/Gradle compile checklist recorded
only: `JumiAsr.kt` named args vs inserted defaulted fields,
`KwsEngine.kt` require(ptr != 0L) inside catch-Throwable, Gradle
compile as proof, no file edited here. CapNumThreads at candidate:
session.cc line 391 caps at process CPU limit (log once per pair),
GetSessionOptionsImpl lines 440/443/445 then intra=inter=num_threads;
upgrade/Pixel proof must observe ASR=2/KWS=1 uncapped, no cap log.
Checklist verdict steps: (1) pin+SHA together, (2) Kotlin compile +
AAR class listing, (3) notices repoint, (4) websocket OFF proof,
(5) binary proofs readelf/nm/DT_NEEDED/16KB incl pip,
zero-INTERNET merged manifest, (6) CapNumThreads observation,
(7) BN/KWS URLs, (8) APK delta vs lite baseline 93339950 bytes
(slice-33 run 49180977293), (9) Pixel proof. Rankings intact
(llama.cpp rank 1 GO-WITH-CONDITIONS at
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN slice 27,
LiteRT-LM rank 2 .litertlm-only at
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN slice 30,
ORT GenAI rank 3 ONNX-only at
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN slice 31,
MediaPipe/sherpa-as-runner NO-GO); slice-32
NEW-PIN-CANDIDATE-NEEDS-REAUDIT and slice-33
CANDIDATE-ACCEPTABLE-FOR-LATER-EXPLICIT-UPGRADE-SLICE verdicts
carried; coexistence still NOT proven; sampler top_k = 40 silently
inherited later explicit, condition (b) chat template, condition
(c) KleidiAI, slice-21 ctx unclamped bug to avoid unchanged;
slice-24 abort BEFORE decode condition (a) still owed, this audit
does not satisfy it. Nothing cloned/integrated/downloaded beyond
small API texts/metadata/HEAD checks; slot still honestly empty
(loaded=False, filesDir/models/jumi-1.gguf); still only smolagents
1.23.0 is actually reused as a library; sherpa-onnx not newly
integrated this slice. `THIRD_PARTY_NOTICES.md` untouched (271097
bytes, SHA-256
`ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`,
root==asset). Honest test-maintenance note: scope-header assertions
in `test_beast_slice13.py` through `test_beast_slice33.py` were
minimally bumped (`a89545e` slice 32 -> `82ada56` slice 33) for this
header move, guards preserved. Not a device claim. Guarded by
`test_beast_slice34.py`.

**Slice 35 record (2026-12-14):** sherpa-onnx upgrade EXECUTED, on top of
`e94adef` — still only smolagents 1.23.0 is actually reused as a library;
sherpa-onnx is the already-shipped ASR/KWS runtime version-upgraded here,
not newly integrated. Candidate tag v2.0.4 =
`4d40f91e0ddedf4bc7937aee5a2ca5862785a745` re-verified unchanged afresh
(lightweight tag object is that commit); pin v1.12.14 =
`26aa2fa93210376a89de3a65a1a4dd320c37f5e9` held until the execution step.
Candidate AAR downloaded ONLY into own temp (`/tmp/sherpa35`, deleted after
inspection, never committed/tracked): size exact 58117176 bytes; release
`checksum.txt` (36677 bytes) line for the AAR is a 64-hex value, i.e.
SHA-256 — the slice-34 wording calling it "SHA-1" was a label error,
corrected here: computed SHA-256
`1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc` matches checksum.txt exactly (computed SHA-1
`c58b5884bb430cc937dd056eeae10c71e204cd23` recorded for completeness).
AAR listing (26 entries): `classes.jar` plus
`jni/{arm64-v8a,armeabi-v7a,x86,x86_64}/{libonnxruntime,
libsherpa-onnx-c-api,libsherpa-onnx-cxx-api,libsherpa-onnx-jni}.so`, no
websocket executable or entry; AAR `AndroidManifest.xml` minSdk 21 with no
uses-permission. `classes.jar` (140 entries, 134 classes, 0 duplicate
entries): Kotlin API present (`*Kt` facades +
`sherpa_onnx_release.kotlin_module` metadata) and the Jumi-used
OfflineRecognizer/KeywordSpotter/FeatureConfig/OfflineStream/OnlineStream
classes present, closing the slice-34 AAR class-listing risk at text level
(Kotlin compile itself is CI proof). Arm64 binaries by readelf/nm (tools
available): `libonnxruntime.so` DT_NEEDED only
libdl/liblog/libm/libc — no OpenMP DT_NEEDED and no omp/GOMP dynamic
symbols in any arm64 sherpa/ort library; sherpa jni/c-api/cxx-api
DT_NEEDED includes `libonnxruntime.so`; every arm64 LOAD align 0x4000
(16KB); zero defined-dynamic-symbol overlap among the four arm64 libs.
`fetch_deps.sh` `SHERPA_VERSION` 1.12.14 -> 2.0.4 AND `SHERPA_SHA256` ->
`1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc` changed together (URL pattern
`.../download/v${SHERPA_VERSION}/sherpa-onnx-${SHERPA_VERSION}.aar`).
Notices repointed root+asset byte-identical (272038 bytes,
SHA-256 `4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`): prebuilt ONNX Runtime attribution
1.17.1 -> 1.28.2 (upstream `33ca9628233dc8f002435e868d4c2e9f82766ca1`,
LICENSE blob `48bc6bb4996ac924359e8e28b9ae88970e5ed3fc` 1073 bytes
byte-identical, bundled text unchanged; consumed via candidate
sherpa/ort-libs v1.28.2 `5cc3d2e84d9eade2562cf29a93fa3a520a75ca57`; never
claims ort-libs repo MIT-licensed) and sherpa Appendix 2 version
1.12.14 -> 2.0.4 (LICENSE blob `d645695673349e3947e8e5ae42332d0ac3164cd7`
identical). Websocket adapted proof: library-only AAR contents, no
websocket executable/classes, Jumi does not wire websocket APIs; an
explicit CMake `SHERPA_ONNX_ENABLE_WEBSOCKET=OFF` configure proof is NOT
claimable for prebuilt-AAR consumption (upstream Android route
`SHERPA_ONNX_ENABLE_BINARY=OFF`/no executables, slice 34). BN
(`int8/encoder.onnx`) and KWS tarball HEAD re-checked: both HTTP 302
live; `ASSET_SHA256SUMS.txt` still 9 entries; EN still excluded, no
conversion executed. Rankings unchanged (llama.cpp rank 1
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN slice 27,
LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN
slice 30, ORT GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5`
KEEP-PIN slice 31, MediaPipe/sherpa-as-runner NO-GO; slice-24 abort
BEFORE decode condition (a) still owed and not satisfied here, top_k = 40
silent default to be made explicit in a later runner slice, slice-21 ctx
unclamped bug to avoid); coexistence still NOT proven (a sherpa version
upgrade does not prove llama coexistence); CapNumThreads observation for
ASR=2/KWS=1, merged-APK binary/manifest/16KB-incl-pip proofs and the
Pixel proof still owed; APK delta vs lite baseline 93339925 bytes
(slice-34 run 49182020354) is in the slice-35 CI report, artifacts not
downloaded locally. Shipped slot still honestly empty (loaded=False,
`filesDir/models/jumi-1.gguf`); frozen spoken/status/pending_token wire
unchanged; no EN conversion, no runner/weights/training. Honest
test-maintenance note: scope-header assertions in
`test_beast_slice13.py` through `test_beast_slice34.py` were minimally
bumped (`82ada56` slice 33 -> `e94adef` slice 34) for this header move,
notices hash/size and sherpa pin guards in earlier slice tests were
minimally superseded to the slice-35 recorded state, guards preserved.
Not a device claim. Guarded by `test_beast_slice35.py`.

**Slice 36 record (2026-12-14):** audit only, on top of `fc688ac` —
English ASR licensed-conversion re-check against shipped
sherpa-onnx 2.0.4. Candidate/shipped pin
`4d40f91e0ddedf4bc7937aee5a2ca5862785a745`
`scripts/whisper/export-onnx.py`: 22092 bytes, 669 lines, blob
`739000adf8d56630f8010cdd4b497ade97efed06`, sha256
`5e0ddabfac8330ee9aecaba4c1b4286d1cd9f88df4cd30e54706b011bf976e45`;
diff vs slice-15 v1.12.14 script (`26aa2fa93210376a89de3a65a1a4dd320c37f5e9`,
21259 bytes, sha256 `7597ca162a14b5348677f7afc340e621d1806d9470fa11040a5315739d6452e9`)
confined to thread-setter move, `load_model()` extraction, and
`disable_sdpa()` wrap — plus `opset_version` 13 -> 17. Output set
for small.en unchanged (encoder/decoder/tokens + int8 pair via
unchanged MatMul QInt8 `quantize_dynamic`; tokens still
`gpt2.tiktoken`). Candidate workflow at same pin: python 3.12 (was
3.8), torch==1.13.0 still pinned (incoherent with cp312 — later
slice must pin a compatible logged environment incl.
disable_sdpa-capable openai-whisper), test_wavs still from
csukuangfj (not usable; Jumi-owned audio only). Upstream OpenAI
pin `86098128c0b4f24f0e2aa2994de830614b474227` re-verified
unchanged: LICENSE blob `d25552598bb9c5400612159ed4bab92ce12a5ce5`
1063 bytes sha256 `b5d65a59060e68c4ff940e1eddfa6f4b2d68fdf58ed7f4dd57721c997e35e9d`,
README MIT code+weights line, small.en segment
`f953ad0fd29cacd07d5a9eda5624af0f6bcf2258be67c92b79389873d91e0872`,
HEAD content-length 483615683 (not downloaded). Local surfaces
read directly: fetch_deps SHERPA_VERSION 2.0.4 / SHERPA_SHA256
`1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc`
with slice-11 EN gate intact, ASSET_SHA256SUMS still 9 entries,
JumiAsr `dir = "asr/en"` whisper spec + session Bangla fallback
(code only), notices Appendix 3 EN-excluded wording intact.
Refreshed estimate (not measured): historical compressed delta
222597944 bytes + slice-35 debug 116679401 ≈ 339277345 bytes
(~339 MB) full debug with EN; lite ~97885369 bytes unchanged
(workflow deletes asr/en). Execution plan: CI conversion job only
(local ~334 MB free cannot hold checkpoint+env), pinned coherent
env, checkpoint SHA-256 recorded before convert, int8-only
hashes then. Verdict GO-WITH-CONDITIONS (updated): slice-15
conditions 1/3/5/6 carry, 2 changes (v2.0.4 script, opset 17
runtime acceptance to prove), 4 carries with refreshed numbers
(Rizvi APK-size acceptance still required), 7 new (environment
coherence); copying csukuangfj files remains NO-GO. Rankings
unchanged (llama.cpp rank 1 `261cd49cda06bcecb74380acc9c6565a22fd0a79`
KEEP-PIN slice 27, LiteRT-LM rank 2
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN slice 30, ORT
GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN
slice 31; coexistence still NOT proven; abort BEFORE decode
condition (a) still owed, top_k = 40 silent default, unclamped
ctx bug remain later-runner obligations). Notices unchanged by
this slice (272038 bytes, sha256
`4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`
root==asset). Shipped slot still honestly empty (loaded=False,
`filesDir/models/jumi-1.gguf`); frozen wire unchanged; no EN
download/conversion/re-inclusion, no runner/weights/training.
Independent reimplementation note: no conversion code vendored;
only smolagents 1.23.0 actually reused as a library. Honest
test-maintenance note: scope-header assertions in
`test_beast_slice13.py` through `test_beast_slice35.py` were
minimally bumped (`e94adef` slice 34 -> `fc688ac` slice 35) for
this header move, guards preserved. Not a device claim. Guarded
by `test_beast_slice36.py`.


**Slice 37 record (2026-12-14):** audit only, on top of `3b9aa69` —
merged lite-APK binary/manifest inspection. Source: CI run
`49185113520` artifact `jumi-voice-debug-apk-lite` (API zip size
97885278 bytes, headSha `3b9aa69b731a57f215d62495cb5ca5ce2d21e564`),
downloaded via `gh` into own temp (`/dev/shm/apk37`, deleted after
inspection, free space verified back; debug artifact NOT
downloaded, nothing `.apk`/`.so` tracked). Extracted APK
`app-debug.apk` 147096357 bytes, sha256
`53b7e7fcb9f446876816b88b5bec85f519607d531cf9047094e0f9165f0c08a9`;
928 zip entries. Packaged `.so`: 24 direct (12
`lib/arm64-v8a/` + 12 bootstrap-native) plus nested-in-`.imy`
(7 pip in `requirements-common.imy`, 48 CPython dynload in
`stdlib-arm64-v8a.imy`, empty 22-byte `requirements-arm64-v8a.imy`)
= 79 counting nested, all ELF64 AArch64; no runner `.so` present.
`readelf`/`nm` (present and used; `aapt2` from
`android-sdk/build-tools/34.0.0`): LOAD alignment >= 0x4000 for
76 of 79, with 3 honest exceptions — `libcrypto_chaquopy.so`,
`libssl_chaquopy.so`, `libsqlite3_chaquopy.so` (3688 bytes
each) at 0x1000; `libonnxruntime.so` DT_NEEDED only
`libdl.so`/`liblog.so`/`libm.so`/`libc.so`, no
`libomp.so`/`libgomp.so` DT_NEEDED in any of the 79; pip
`PIL/_imaging.so`->`libjpeg_chaquopy.so`,
`PIL/_imagingft.so`->`libfreetype.so`, `yaml/_yaml.so`->
`libyaml-0.so` have no packaged `.so` entry of those names
(runtime supply/import unproven, neither claimed working nor
broken); defined-dynsym overlaps 0 across sherpa-vs-Chaquopy,
within-sherpa and within-Chaquopy-direct pairs (counts incl.
`libonnxruntime.so` 7, `libsherpa-onnx-cxx-api.so` 2219,
`libpython3.11.so` 1655, `libcrypto_python.so` 5377).
Merged manifest (`aapt2 dump permissions`, exit 0):
RECORD_AUDIO, FOREGROUND_SERVICE,
FOREGROUND_SERVICE_MICROPHONE, POST_NOTIFICATIONS,
MANAGE_VOICE_KEYPHRASES, custom
`dev.jumi.voice.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION` —
there is no `android.permission.INTERNET` and no
`android.permission.ACCESS_NETWORK_STATE` (claim scoped to
merged permission declarations). Assets by listing:
`assets/asr/en` 0 entries; BN 4 files (encoder 72828389) +
KWS 5 files (encoder int8 4599656) = 9 paths matching
`ASSET_SHA256SUMS.txt` by path; notices asset
`assets/third_party_notices.md` 272038 bytes central-directory
size, matching source. Rankings unchanged (llama.cpp rank 1
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN slice 27,
LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef`
KEEP-PIN slice 30, ORT GenAI rank 3
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN slice 31;
coexistence still NOT proven; CapNumThreads ASR=2/KWS=1
observation remains device/log-owed and is not claimed).
Notices unchanged by this slice (272038 bytes, sha256
`4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`
root==asset). Shipped slot still honestly empty (loaded=False,
`filesDir/models/jumi-1.gguf`); frozen wire unchanged; no code
change, no EN download/conversion, no runner/weights.
Independent reimplementation note: binary inspection only; only
smolagents 1.23.0 actually reused as a library. Honest
test-maintenance note: scope-header assertions in
`test_beast_slice13.py` through `test_beast_slice36.py` were
minimally bumped (`fc688ac` slice 35 -> `3b9aa69` slice 36) for
this header move, guards preserved. Not a device claim. Guarded
by `test_beast_slice37.py`.

**Slice 38 record (2026-12-14):** audit only, on top of `ceabd6d` (`ceabd6dd852f3162eb8ceb5917502311a906ef50`) —
pip-dependency-supply + 16KB-shim fix-feasibility. Chaquopy evidence
at exact pin `8f02c3d6e1a68c8b960e31908e6a5e65e971180d` (tag 16.0.0,
tree 3429 entries truncated false; small pin files via API/raw to
own temp, deleted after inspection, no clone): `android-env.sh`
exports `LDFLAGS` with `-Wl,-z,max-page-size=16384` but `CC` is a
plain NDK clang driver that does not read `LDFLAGS`;
`target/package-target.sh` generates the three `_chaquopy` shims
with a link command that does not pass `$LDFLAGS` and does not
pass `-Wl,-z,max-page-size=16384` explicitly — consistent with
slice-37 align 0x1000 (mechanism evidenced, exact reason strongly
evidenced inference); `AndroidPlatform.loadNativeLibs()` pre-loads
both `chaquopy`/`python` suffixes via `System.loadLibrary`, so
excluding the shims is rejected; `importer.py` supplies pip
companion libs via `chaquopy/lib/<soname>` extraction
(`extract_lib`/`load_needed`); `build-wheel.py` treats host
companions as build-time only and records them as `Requires-Dist`;
pin changelog tops at 15.0.1 with zero 16KB entries. Jumi local
facts: Chaquopy 16.0.0, `targetSdk 34`, packaging block with no
`extractPackages`/`jniLibs` options, `--no-deps` pip hand-list (22
pins) deliberately excluding `hf-xet` and containing NO
`chaquopy-libjpeg`/`chaquopy-freetype`/`chaquopy-libyaml` installs;
zero direct `PIL`/`yaml`/`markupsafe` imports in `jumi_runtime/`;
guarded smolagents import (`_SMOLAGENTS_AVAILABLE`). smolagents
1.23.0 pinned wheel (own temp, deleted after): `__init__` ->
`agent_types.py:23` unguarded `import PIL.Image` ->
`PIL/_imaging.so`; `agents.py:33` unguarded `import yaml`.
Merged-APK re-inspection of CI run `49186713724` lite (APK
147096357 bytes, sha256
`d8aac09d955cc94d21fd4876683c114252d4cd325a6d8157d208a63a283500f`,
928 entries, own temp deleted after inspection, debug artifact
not downloaded): DT_SONAME sweep of all 79 `.so` — no packaged
`.so` has SONAME `libjpeg_chaquopy.so`, `libfreetype.so` or
`libyaml-0.so` under any filename, and no `chaquopy/lib/` entries
exist; METADATA declares `chaquopy-libjpeg (>=1.5.3)`,
`chaquopy-freetype (>=2.9.1)`, `chaquopy-libyaml (>=0.2.5)`;
`build.json` `"extract_packages": []`; shipped `yaml/__init__.py`
pure-python fallback code-evidenced; markupsafe `_speedups.so`
DT_NEEDED clean. Verdicts: PIL companion supply
BROKEN-BY-EVIDENCE at static packaging level (expected path:
smolagents import falls back unavailable), on-device import
outcome UNPROVEN until a Pixel log; yaml companion absent but
fallback expected to survive; shim fix options recorded for a
later explicit build slice (newer pin check, else CI relink with
explicit flag, else documented acceptance at targetSdk 34;
exclusion rejected), pip fix recorded (exact-pinned companions
under preserved `--no-deps`, license texts then; NOT currently
in notices). Rankings unchanged (llama.cpp rank 1
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN slice 27,
LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef`
KEEP-PIN slice 30, ORT GenAI rank 3
`13c2f68d48ef6df243a54e16dee0622545dbfdd5` KEEP-PIN slice 31;
coexistence still NOT proven; CapNumThreads ASR=2/KWS=1
observation remains device/log-owed and is not claimed).
Notices unchanged by this slice (272038 bytes, sha256
`4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`
root==asset). Shipped slot still honestly empty (loaded=False,
`filesDir/models/jumi-1.gguf`); frozen wire unchanged; no code
change, no EN download/conversion, no runner/weights.
Independent reimplementation note: pin/APK/wheel inspection only;
only smolagents 1.23.0 actually reused as a library. Honest
test-maintenance note: scope-header assertions in
`test_beast_slice13.py` through `test_beast_slice37.py` were
minimally bumped (`3b9aa69` slice 36 -> `ceabd6d` slice 37) for
this header move, guards preserved. Not a device claim. Guarded
by `test_beast_slice38.py`.

**Slice 39 record (2026-12-14):** audit only, on top of `edbc971` (`edbc9715d88c6412061103b750a3d9e09c1712ff`) —
pip-companion exact-pin/license preflight + Chaquopy 16.1.0 16KB-shim option-(1) check. No Gradle, runtime, fetch, Kotlin or
notices change; no pip fix and no pin move applied; small wheels/texts to own temp (`/dev/shm/s39pip`, `s39pip2`,
`s39chaq`, `s39chaq2`, `s39chg`), deleted after inspection; nothing downloaded beyond small texts/wheels, no clone, no binary tracked.
Index `https://chaquo.com/pypi-13.1/` (native repo for Chaquopy 13.1+). Exact candidates, each `py3-none-android_*_arm64_v8a`:
`chaquopy-libjpeg==1.5.3` -> `chaquopy_libjpeg-1.5.3-1-py3-none-android_21_arm64_v8a.whl` (176242 bytes, sha256
`5555be57a2633fb5a3c0c810e89c8b705c471e3dabd95aa596fc7fdd48322728`, only build 1 in index);
`chaquopy-freetype==2.9.1` -> build 2 `chaquopy_freetype-2.9.1-2-py3-none-android_21_arm64_v8a.whl` (533849 bytes, sha256
`7a8262dc69d1bbf7209b3b7576744743670bd5a8cba48c7d8f08c151943ccbc7`; build 1 also exists, `==2.9.1` picks highest build —
build-tag float risk recorded: the later slice must re-verify the resolved filename/hash in the CI log);
`chaquopy-libyaml==0.2.5` -> `chaquopy_libyaml-0.2.5-0-py3-none-android_24_arm64_v8a.whl` (58012 bytes, sha256
`77f594d82adf2a1baf5f8340324ef06b7f54b1b0725b7d9b4ce8367e270ad5a2`). Consumer constraints re-verified from the Chaquopy-index wheels:
`pillow-11.0.0-0-cp311-cp311-android_24_arm64_v8a.whl` METADATA declares `chaquopy-freetype (>=2.9.1)` and
`chaquopy-libjpeg (>=1.5.3)`; `pyyaml-6.0.3` wheel declares `chaquopy-libyaml (>=0.2.5)`; smolagents 1.23.0 wheel declares
`pillow>=10.0.1`. Each companion METADATA (Metadata-Version 1.2, Name/Version only) has no License field and no Requires-Dist —
zero further pip transitives declared; license identity comes from the bundled dist-info files:
libjpeg-turbo `LICENSE.md` (5343 bytes, sha256 `5c08657eda60b7946a913ee22ac73603335a468a6aa95204506a1586a8d677ee`; IJG +
Modified BSD + zlib), FreeType `FTL.TXT` (6743 bytes, sha256
`08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1`), libyaml `License` (1101 bytes, sha256
`c40112449f254b9753045925248313e9270efa36d226b22d82d4cc6c43c57f29`; MIT-style) — all three texts owed to the notices in the later
pip-fix slice, root==asset then. Packaged libs: `chaquopy/lib/libjpeg_chaquopy.so` (483520 bytes, sha256
`d2f3b50ac7f4a7019de5b0a7394e2f7f1fe7335f56c285f9550e64333597b193`, SONAME `libjpeg_chaquopy.so`, NEEDED libm/libdl/libc, LOAD
align 0x10000); `chaquopy/lib/libfreetype.so` (834864 bytes, sha256
`8301778e995a698b9273cd0a95d4e884fd30be6802b55a246cbf60ae09216172`, SONAME `libfreetype.so`, NEEDED libm/libz/libdl/libc, LOAD
align 0x1000 — a NEW 16KB exception the pip fix introduces, to be recorded explicitly, never described as 16KB-clean; libz supply
to be evidenced in CI); `chaquopy/lib/libyaml-0.so` (193040 bytes, sha256
`408d052e0bbf658ab3f9c45d70c371767e42045e09d379cb02555e07e5860871`, SONAME `libyaml-0.so`, NEEDED libm/libdl/libc, LOAD align
0x4000). Later pip-fix execution plan recorded in the audit doc: add the three exact installs under preserved `--no-deps`
(22 -> 25 installs), bundle the three license texts, CI merged-APK listing + readelf SONAME/NEEDED/align + import evidence as
far as CI allows (Pixel log remains the device proof), rollback = remove the three lines on the feature branch. Verdict:
PREFLIGHT-READY-FOR-LATER-EXPLICIT-PIP-FIX-SLICE with the recorded conditions; slice-38 scoped wording carried (static
BROKEN-BY-EVIDENCE, device UNPROVEN until a Pixel import log). Part B: upstream releases newer than pin
`8f02c3d6e1a68c8b960e31908e6a5e65e971180d` (16.0.0) are 16.1.0 (commit `0500374981298fb3a8e5879b56afd64f4b9bc9e0`), 17.0.0,
17.1.0, 17.2.0 (no 16.0.1). `package-target.sh` at 16.0.0 (5169 bytes, sha256
`dbbc8236ea282811f4f024bbce5717482b775845784b793066c42642221551b4`) links `"$CC" -shared` with NO `$LDFLAGS`; at 16.1.0/17.0.0
(identical 5085 bytes, sha256 `99b8a249f632fe17bec638af52ed2ef7e05224c55516c8b7d01d0df686bbb5b8`) and 17.1.0/17.2.0 (identical
5102 bytes, sha256 `56ff97828b65f24bc81a585d9726fbd9e73f0d869d462b0e61343254c8399dad`) it is `"$CC" $LDFLAGS -shared`, and
`android-env.sh` (all versions) exports `-Wl,-z,max-page-size=16384` in LDFLAGS — so from 16.1.0 the flag reaches the stub link.
Changelog 16.1.0: "The `_chaquopy` stub libraries for OpenSSL and SQLite are now linked in 16 KB mode (#1324)", AGP 8.9
supported, no minSdk raise, no runtime-Python change; 17.0.0 adds pip `--only-binary`, same-minor `buildPython`, AGP 9.0–9.4,
"Devices with 16 KB pages are now supported by Chaquopy itself" with a many-wheels-may-fail caveat. Vs Jumi (AGP 8.5.2, Kotlin
1.9.24, compile/targetSdk 34, minSdk 26, Python 3.11): 16.1.0 is the same 16.x DSL line with no compile/target raise or
Python change in the sections read; later-slice CI is the proof step. Verdict on slice-38 option (1): GO via Chaquopy 16.1.0
(script-level evidence; merged-APK align re-proof owed in the later build slice), else option (2) relink, else (4) documented
acceptance; option (3) exclusion remains rejected (`AndroidPlatform.loadNativeLibs()` pre-load stands). Rankings unchanged
(llama.cpp rank 1 `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN slice 27, LiteRT-LM rank 2
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN slice 30, ORT GenAI rank 3
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN slice 31; coexistence still NOT proven; CapNumThreads ASR=2/KWS=1
observation remains device/log-owed and is not claimed). Notices unchanged by this slice (272038 bytes, sha256
`4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703` root==asset). Shipped slot still honestly empty (loaded=False,
`filesDir/models/jumi-1.gguf`); frozen wire unchanged; no code change, no EN download/conversion, no runner/weights, no pin move.
Independent reimplementation note: index/wheel/script inspection only; only smolagents 1.23.0 actually reused as a library.
Honest test-maintenance note: scope-header assertions in `test_beast_slice13.py` through `test_beast_slice38.py` were
minimally bumped (`ceabd6d` slice 37 -> `edbc971` slice 38) for this header move, guards preserved. Not a device claim. Guarded
by `test_beast_slice39.py`.

**Slice 40 record (2026-12-14):** EXECUTION of the slice-39 pip companion supply fix, on top of `0b08941` (`0b089413950019206500aaae6e7c5389b0d2f15b`) —
Step 0 re-verified unchanged at index `https://chaquo.com/pypi-13.1/` (else stop; nothing floated): `chaquopy-libjpeg==1.5.3` build 1 wheel sha256 `5555be57a2633fb5a3c0c810e89c8b705c471e3dabd95aa596fc7fdd48322728` SONAME `libjpeg_chaquopy.so` LOAD align 0x10000; `chaquopy-freetype==2.9.1` resolved build 2 (build 1 also exists — `==` highest-build float risk recorded) wheel sha256 `7a8262dc69d1bbf7209b3b7576744743670bd5a8cba48c7d8f08c151943ccbc7` SONAME `libfreetype.so` LOAD align 0x1000 (NEW 16KB exception; merged APK remains NOT every-.so-16KB; `libz` supply checked at CI merged inspection); `chaquopy-libyaml==0.2.5` build 0 wheel sha256 `77f594d82adf2a1baf5f8340324ef06b7f54b1b0725b7d9b4ce8367e270ad5a2` SONAME `libyaml-0.so` LOAD align 0x4000. Bundled license files re-verified from the fetched wheels: `LICENSE.md` sha256 `5c08657eda60b7946a913ee22ac73603335a468a6aa95204506a1586a8d677ee`, `FTL.TXT` sha256 `08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1`, `License` sha256 `c40112449f254b9753045925248313e9270efa36d226b22d82d4cc6c43c57f29`; wheel temps in own temp deleted after extraction, no binary tracked. Implementation: exactly 3 `install("chaquopy-libjpeg==1.5.3")` / `install("chaquopy-freetype==2.9.1")` / `install("chaquopy-libyaml==0.2.5")` lines added in `build.gradle.kts` under the preserved `options("--no-deps")`, existing 22 pinned entries unchanged, live count 22 -> 25, plugin still `id("com.chaquo.python") version "16.0.0"` (NO Chaquopy bump this slice); notices root+asset byte-identical gained the 3 table rows, live-count updates and the three FULL license texts at the end of the slice-7 appendix, NEW notices 288564 bytes sha256 `ef9388d0b2bcee17d6ea4f785b8e81270f645afbea03f01c54e6306d2fdea9f7` superseding 272038 bytes / `4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703` (historical records unchanged). Verdict (evidence update): pip companion supply fix APPLIED in Gradle + notices and STATIC SUPPLY FIXED IN THE MERGED APK — CI run `49192638690` (commit `4aa9745c2e5d3e1b5e957e1f319d793d5c670b36`, 4/4 attempt 1, lite 98401419 bytes / debug 117615755 bytes artifact-store sizes) lite APK inspected from own temp deleted after: `assets/chaquopy/requirements-common.imy` carries `chaquopy/lib/libjpeg_chaquopy.so` (483520B, SONAME `libjpeg_chaquopy.so`, LOAD align 0x10000), `chaquopy/lib/libfreetype.so` (834864B, SONAME `libfreetype.so`, LOAD align 0x1000), `chaquopy/lib/libyaml-0.so` (193040B, SONAME `libyaml-0.so`, LOAD align 0x4000); PIL `_imaging`/`_imagingft` and yaml `_yaml` DT_NEEDED now satisfiable by packaged SONAME; `libfreetype` DT_NEEDED includes `libz.so` but no packaged `libz.so` provider by filename/SONAME in any checked layer (`_imaging` also DT_NEEDS `libz.so` pre-existing — system-library dependency only); 78/82 `.so` LOAD align >= 0x4000, the 4 below are the 3 shims + libfreetype at 0x1000 (merged APK remains NOT every-.so-16KB); notices asset in APK 288564B, asr/en 0, no INTERNET string in binary manifest; on-device import remains UNPROVEN until a Pixel log. Rankings unchanged (llama.cpp rank 1 `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN slice 27, LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN slice 30, ORT GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN slice 31; coexistence still NOT proven; CapNumThreads ASR=2/KWS=1 observation remains device/log-owed and is not claimed). Shipped slot still honestly empty (loaded=False, `filesDir/models/jumi-1.gguf`); frozen wire unchanged; EN excluded (9-entry ASSET_SHA256SUMS, gate intact); sherpa 2.0.4 fetch pin/hash unchanged; 16KB shim fix still owed as the next separate slice (Chaquopy 16.1.0 option-1 GO, plugin bump + CI re-proof). Independent note: only smolagents 1.23.0 actually reused as a library. Honest test-maintenance note: scope-header assertions in `test_beast_slice13.py` through `test_beast_slice39.py` minimally bumped (`edbc971` slice 38 -> `0b08941` slice 39) for this header move; notices size/hash guards in slice15-39 tests superseded to the slice-40 state with slice-40 comments (historical record asserts in slice35-39 tests keep the old hash as a literal); pip count guards in slice6/7 updated 22 -> 25 with slice-40 comments; slice38/39 gradle-absence asserts superseded to the scoped applied state; all other guards preserved. Not a device claim. Guarded by `test_beast_slice40.py`.

**Slice 41 record (2026-12-14):** EXECUTION of the Chaquopy 16.1.0 plugin bump (slice-38 option 1 / slice-39 GO), on top of `6e72d31` (`6e72d311a0bd1828ff5b370b04ca7b9be02aed15`) —
Step 0 re-verified unchanged (else stop, never float to 17.x): chaquo/chaquopy tag 16.1.0 = commit `0500374981298fb3a8e5879b56afd64f4b9bc9e0`; `package-target.sh` at 16.1.0 passes `"$CC" $LDFLAGS -shared` (16.0.0 omitted `$LDFLAGS`), `android-env.sh` exports `-Wl,-z,max-page-size=16384`, changelog 16.1.0 states the `_chaquopy` stub libraries are now linked in 16 KB mode (#1324) (AGP 8.9 support noted there NOT adopted); `LICENSE.txt` at 16.1.0 is 1076 bytes sha256 `338d9a4f0a43079c18d24e374443cc6f1065234668f488b4c559650eb7b60f17` blob `d1d406923181acdce84d3d98939ad30d5e3865fa`, byte-identical to the bundled 16.0.0 text by direct byte comparison (NOTICE raw URL HTTP 404 at tag and commit, re-probed); CPython micro unchanged (`Common.java` `PYTHON_VERSIONS.put("3.11.10", "1")` at 16.1.0 vs `"0"` at 16.0.0, all micros identical). Implementation: plugin coordinate only `id("com.chaquo.python") version "16.0.0"` -> `version "16.1.0"`; pip block unchanged (25 pinned installs under preserved `--no-deps`, slice-40 companions intact); notices root+asset byte-identical repointed to 16.1.0 with license texts unchanged, NEW notices 289859 bytes sha256 `2f1ba1c7edfbd0a318a88126559e50a220b762c1c00eb5983a079595958921d0` superseding 288564 bytes / `ef9388d0b2bcee17d6ea4f785b8e81270f645afbea03f01c54e6306d2fdea9f7` (historical records unchanged). CI merged lite-APK shim re-proof (audit slice-41 evidence update): CI run `49194928684` (commit `4151809bfba40dbdbc0095907944cf6f516fddc3`, 4/4 attempt 1, lite 98402179 bytes / debug 117617136 bytes artifact-store sizes), extracted APK 147617945 bytes sha256 `21ef23ee332dc0c406d1ea0e1a0ebdb4f9251d478604361d5ae2c140399c325d` inspected from own temp deleted after (debug not downloaded): all 3 shims (`libcrypto_chaquopy.so` 3784B, `libssl_chaquopy.so` 3768B, `libsqlite3_chaquopy.so` 3784B in `lib/arm64-v8a/`) LOAD align 0x4000 with SONAME + DT_NEEDED unchanged; 81/82 `.so` LOAD align >= 0x4000, sole exception `libfreetype.so` @0x1000 (slice-40 wheel-inherent, merged APK remains NOT every-.so-16KB on that wheel alone); notices asset in APK 289859B, asr/en 0, no INTERNET string in binary manifest. Verdict: option (1) PROVEN by build; fallback (2) relink else (4) acceptance NOT needed for shims, not implemented; option (3) exclusion REJECTED stands. Rankings unchanged (llama.cpp rank 1 `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN slice 27, LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN slice 30, ORT GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN slice 31; coexistence still NOT proven; CapNumThreads ASR=2/KWS=1 observation remains device/log-owed and is not claimed; slice-40 `libz` packaged-provider gap unchanged, system-library only; on-device import UNPROVEN until a Pixel log). Shipped slot still honestly empty (loaded=False, `filesDir/models/jumi-1.gguf`); frozen wire unchanged; EN excluded (9-entry ASSET_SHA256SUMS, gate intact); sherpa 2.0.4 fetch pin/hash unchanged. Independent note: only smolagents 1.23.0 actually reused as a library (Chaquopy is pre-existing build/runtime infrastructure). Honest test-maintenance note: scope-header assertions in `test_beast_slice13.py` through `test_beast_slice40.py` minimally bumped (`0b08941` slice 39 -> `6e72d31` slice 40) for this header move; notices size/hash guards in slice15-40 tests superseded to the slice-41 state with slice-41 comments (historical record asserts keep prior hashes as literals); Chaquopy plugin-coordinate guards in slice16-40 tests superseded to `version "16.1.0"` (slice-8 platform tuple repointed; historical record asserts keep 16.0.0); all other guards preserved. Not a device claim. Guarded by `test_beast_slice41.py`.

**Slice 42 record (2026-12-14):** EXECUTION of the freetype build-1 exact-URL pin + libz system-supply verdict, on top of `5624173` (`56241738a47916422fc4547c90daf67722dfa600`) —
Step 0 re-verified unchanged (else stop; nothing floated): Chaquopy index `https://chaquo.com/pypi-13.1/` carries `chaquopy-freetype` only as 2.9.1 builds 1 and 2 (per ABI) and `pillow` only as 11.0.0 (no newer pin exists); build 1 arm64 wheel 668735 bytes sha256 `c2261797b0162e4015f1f26d6a667df890c07e86ea0ddfc93c852cc0d54dda2f` with `libfreetype.so` 1122992 bytes sha256 `3103254a90125d454eb8820a4dd677529523405a9b849907f5902a5790306a58` LOAD align 0x10000, SONAME `libfreetype.so`, DT_NEEDED libm/libz/libdl/libc, versus build 2 wheel 533849 bytes sha256 `7a8262dc69d1bbf7209b3b7576744743670bd5a8cba48c7d8f08c151943ccbc7` with `libfreetype.so` 834864 bytes LOAD 0x1000; METADATA identical, FTL.TXT identical (6743 bytes sha256 `08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1`), exported FUNC sets identical (199 each), all 27 PIL `_imagingft` FT symbols present in both; host-pip resolver tests show `==2.9.1` -> build 2, `==2.9.1-1`/`==2.9.1+1` no match, direct URL -> build 1 exactly; Chaquopy 16.1.0 (commit `0500374981298fb3a8e5879b56afd64f4b9bc9e0`) bundled pip 20.1 handles direct URLs, arm64 is first ABI by TreeSet order, later ABIs reconstruct `name==version` (v7a builds both 0x1000, so the claim is scoped to the lite arm64 APK). Pillow wheel sha256 `c40b2d55a04720f60792769717c54442924dfb776d73a4312e9c2e7ae6aee3dc` declares only freetype/libjpeg companions (no libz). libz verdict: NDK stable system library since API 3, no Chaquopy/PyPI zlib companion exists, Chaquopy's own libs already DT_NEEDED libz — system-supply by design, no packaged provider and no zlib text added (no zlib code packaged). Implementation: only the freetype spec changed to `install("chaquopy-freetype @ https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl")` (25 installs, `--no-deps` preserved, plugin still 16.1.0); notices root+asset byte-identical repointed to build 1 with FTL unchanged, NEW notices 291104 bytes sha256 `8af00233b40c39a36994618da82e415adcafd33b37c6a2f036b4720bec82e1b2` superseding 289859 bytes / `2f1ba1c7edfbd0a318a88126559e50a220b762c1c00eb5983a079595958921d0` (historical records unchanged). CI merged-APK re-proof is recorded in the audit slice-42 evidence update; if the pip-20.1 URL mechanism fails in CI the verdict is NOT proven and the pin reverts. Rankings unchanged (llama.cpp rank 1 `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN slice 27, LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN slice 30, ORT GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN slice 31; coexistence still NOT proven; CapNumThreads observation remains device/log-owed and is not claimed; on-device import UNPROVEN until a Pixel log). Shipped slot still honestly empty (loaded=False, `filesDir/models/jumi-1.gguf`); frozen wire unchanged; EN excluded (9-entry ASSET_SHA256SUMS, gate intact); sherpa 2.0.4 fetch pin/hash unchanged. Independent note: only smolagents 1.23.0 actually reused as a library (Chaquopy is pre-existing build/runtime infrastructure). Honest test-maintenance note: scope-header assertions in `test_beast_slice13.py` through `test_beast_slice41.py` minimally bumped (`6e72d31` slice 40 -> `5624173` slice 41) for this header move; notices size/hash guards in slice15-41 tests superseded to the slice-42 state with slice-42 comments (historical record asserts keep prior hashes as literals); freetype `==2.9.1` Gradle guards in slice38-41 superseded to the URL pin (historical audit/inventory record asserts keep `==2.9.1`); "All 25 pip entries are version-pinned" guards in slice6/40/41 superseded to the 24+1 wording; all other guards preserved. Not a device claim. Guarded by `test_beast_slice42.py`. Evidence update: CI run `49197860446` (commit `385a0710352c1ab4c4f081655a418e9dd7fd5c51`, 4/4 attempt 1, lite 98539851 bytes / debug 117756846 bytes artifact-store sizes), extracted APK 147754789 bytes sha256 `a05a7bb35f5935a61f35a30ebdbbb402e1796f936f877a8a3b990acbec15b85d` inspected from own temp deleted after (debug not downloaded): `chaquopy/lib/libfreetype.so` in `requirements-common.imy` is 1122992 bytes byte-identical to build 1 (sha256 `3103254a90125d454eb8820a4dd677529523405a9b849907f5902a5790306a58`), LOAD align 0x10000, SONAME/DT_NEEDED unchanged; 82/82 `.so` LOAD align >= 0x4000 in the lite APK; notices asset in APK 291104B, asr/en 0, no INTERNET string in binary manifest. Verdict: URL pin PROVEN by the CI build; v7a full-APK exception remains wheel-level only.

**Slice 43 record (2026-12-14):** AUDIT-ONLY execution-ready plan for the later llama.cpp rank-1 text-only runner integration slice, on top of `b34e20c` (`b34e20c5a2b32a817a2a18e75f7940f9566dc4d7`) — plan settled from slices 16-42 repo evidence only (no upstream body re-reads, no clone/downloads/builds, own `/dev/shm/s42` slice-42 temps deleted at start, baseline 468 re-confirmed pre-edit, slice-42 final CI run `49198337697` success attempt 1 live-verified metadata-only lite 98539886 bytes / debug 117756745 bytes): pin ggml-org/llama.cpp `261cd49cda06bcecb74380acc9c6565a22fd0a79` LICENSE MIT blob `e7dca554bcb802f98408383a864404e3aa4eacca` 1078B KEEP-PIN (slice 27), pin NOT moved, HEAD never floated; vendoring surface for the later slice = tracked source subtree at new `platform/android-voice/app/src/main/cpp/third_party/llama.cpp` (no `cpp/` tree today, verified this slice), minimal buildable set (LICENSE, include/llama.h + ggml headers, src/ llama core, ggml/, needed CMake lists) NOT the full 5675-entry tree, no tracked binaries, exact file list owed from the real build; bridge decision named = Jumi-owned thin JNI bridge `jumi_llama_jni.cpp` (proposed path/name recorded in the integration slice), Route A recommended llama+ggml only with NO llama-common (template via `llama_model_chat_template` / `llama_chat_apply_template` legacy `use_jinja=false`, explicit `llama_sampler_*` chain, grammar samplers unwired, `llama_process` DECODE), Route B fallback trimmed llama-common (exclude `download.cpp`/`hf-cache.cpp`/`http.h`/`file-lock.cpp`+`.h` — file-lock GOES WITH the download trim, slice 24 — arg/preset download sections removed, cpp-httplib unlinked, zero-symbol proof owed); 7 Android CPU backend-DL variants (`android_armv8.0_1` .. `android_armv9.2_2`) counted in the real build; KleidiAI v1.32.0 FetchContent MD5 `05f1953428ffe8e8c7f585dc6d508887` handling decided explicitly in the integration slice (ON + MD5-verified CI fetch vs `GGML_CPU_KLEIDIAI OFF` fallback, plan recommends OFF default; both LICENSES texts Apache-2.0 + BSD-3-Clause captured under condition (c)); ABI matrix lite arm64-v8a first (`-PjumiLite=true`), armeabi-v7a explicit open decision (slice-26 matrix; example CMake FATAL_ERROR as-is, slice 21), Jumi minSdk 26 / compile+target 34 vs example `android-28`/minSdk 33 alignment owed; contract runner -> answer-only Proposal -> typed plan -> allowlisted permission -> local execution -> postcondition verification -> JSONL log, slot `filesDir/models/jumi-1.gguf` with slice-17 `loaded=False` semantics and frozen manifest fields `model_id`/`path`/`quant`/`backend`, CPU-backend mapping owed; bounds explicit (ctx clamped to trained size, never the example unclamped assignment; FULL sampling set explicitly, never silently inherited top_k=40/top_p=0.95/min_p=0.05/temp=0.80 defaults; threads + predictLength recorded); condition (a) abort callback + Jumi atomic deadline installed BEFORE decode, return 2 = abandonment, Android-CPU proof owed in the integration build else no-go; condition (b) chat template + tokenizer evidenced inside the real Jumi-1 GGUF owed (no weights/artifact yet, slot may stay empty); condition (c) Appendix 2 from the real build root==asset (llama MIT + KleidiAI texts + shipped-only vendor licenses); coexistence checks owed (merged `.so` listing for sherpa 2.0.4 actual names / Chaquopy pairs / llama set, duplicate symbols, DT_NEEDED/OpenMP one-sided evidence, every `.so` 16KB vs the slice-42 82/82 baseline, sequential thread counts, libz system-supply carried from slice 42); CI proof + feat-only rollback plan (main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched, APK delta vs slice-42 final lite 98539886B metadata-only); verdict READY-FOR-LATER-EXPLICIT-INTEGRATION-SLICE (plan only — execution remains a later explicit slice, nothing integrated here). Rankings unchanged (llama.cpp rank 1 `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN slice 27, LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN slice 30, ORT GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN slice 31; coexistence still NOT proven; CapNumThreads observation remains device/log-owed and is not claimed; on-device operation UNPROVEN until a Pixel log). Shipped slot still honestly empty (loaded=False, `filesDir/models/jumi-1.gguf`); frozen wire unchanged; EN excluded (9-entry ASSET_SHA256SUMS, gate intact); sherpa 2.0.4 fetch pin/hash unchanged; Chaquopy 16.1.0 pip block unchanged (25 entries: 24 version-pinned + 1 exact-URL pinned); notices UNCHANGED at slice-42 state 291104 bytes sha256 `8af00233b40c39a36994618da82e415adcafd33b37c6a2f036b4720bec82e1b2` root==asset. Independent note: only smolagents 1.23.0 actually reused as a library (sherpa-onnx is the ASR/KWS runtime via fetch_deps, Chaquopy is pre-existing build/runtime infrastructure). Honest test-maintenance note: scope-header assertions in `test_beast_slice13.py` through `test_beast_slice42.py` minimally bumped (`5624173` slice 41 -> `b34e20c` slice 42) for this header move; all other guards preserved. Not a device claim. Guarded by `test_beast_slice43.py`.

**Slice 44 record (2026-12-14):** EXECUTION of the slice-43 llama.cpp rank-1 text-only runner integration plan (Route A), on top of `94a798d` (`94a798d75acc423597b1901c907d7b5a06fc945a`) — Step 0 re-verified unchanged (else stop): pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`, LICENSE MIT blob `e7dca554bcb802f98408383a864404e3aa4eacca` 1078B sha256 `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d`, pin NOT moved; codeload tarball (40M, sha256 `b76421cf231e294a63bb1b9eb30ad93bc59f826fd97acfa99fa2a2d3c1d472bf`; 5676 entries) fetched to own `/dev/shm` temp only, minimal surface copied, tarball deleted immediately, extracted temp deleted before close; baseline 476 re-confirmed pre-edit. Vendored tracked SOURCE-ONLY subtree at `app/src/main/cpp/third_party/llama.cpp` = 403 files ~12M (root LICENSE + CMakeLists, `cmake/`, `include/`, `src/` llama core incl models, `ggml/` include/src incl ggml-cpu; NOT tools/server/tests/examples/common, NO tracked `.so`/`.gguf`/binaries); `vendor/CMakeLists.txt` is a Jumi-recorded trim (cpp-httplib subdir only under `LLAMA_BUILD_COMMON`; hash/miniaudio/nlohmann/sheredom/wuffs NOT vendored, grep-verified no `vendor::` refs with common OFF). Bridge Route A: `app/src/main/cpp/jumi_llama_jni.cpp` (338 lines, shipped `libjumi_llama_jni.so`), llama+ggml ONLY, NO llama-common (download/http/hf/file-lock surface not shipped), no grammar wired, `llama_process` DECODE; explicit sampler top_k=40/top_p=0.95 min_keep=1/min_p=0.05 min_keep=1/temp=0.80/dist(seed=42), ctx requested 2048 clamped DOWN to `llama_model_n_ctx_train`, threads Kotlin 2..4 + native 1..8 clamp, template via `llama_model_chat_template`/`llama_chat_apply_template` legacy use_jinja=false with Jumi CHATML fallback, add_special=true/parse_special=false, `n_gpu_layers=0`. KleidiAI OFF (`GGML_CPU_KLEIDIAI=OFF` CMake+Gradle; v1.32.0 MD5 `05f1953428ffe8e8c7f585dc6d508887` never fetched, no texts ship). ABI slice-26 option (1): arm64-v8a only llama target, armeabi-v7a kept in full flavor without llama (CMake else STATUS + Kotlin `supportedAbi()` guard, slot loaded=False there, flavor filters unchanged); x86_64 emulator-only. Build: `BUILD_SHARED_LIBS=ON`, `GGML_BACKEND_DL=ON`, `GGML_CPU_ALL_VARIANTS=ON`, `GGML_OPENMP=ON`, `GGML_NATIVE=OFF`, `GGML_LLAMAFILE=OFF`, `LLAMA_OPENSSL=OFF`, `LLAMA_LLGUIDANCE=OFF`, `-Wl,-z,max-page-size=16384`; toolchain NDK 27.0.12077973 + CMake 3.22.1 pinned in Gradle + workflow (`cmake;3.22.1`, `ndk;27.0.12077973`). SDK alignment recorded: example android-28/minSdk-33/NDK29/CMake3.31.6 NOT copied; Jumi compile/target 34 minSdk 26 => `ANDROID_PLATFORM=android-26`. Wiring: Kotlin `JumiLlamaNative` + `ChaquopyVoiceTransport` hands runner only on init+load success; Python `make_native_runner` (exceptions -> "") + `install_on_device_slot(platform=...)`; backend decision `android-cpu` -> `CPU` label with `BACKENDS` UNCHANGED (`android`=`NNAPI`); slot frozen `filesDir/models/jumi-1.gguf`, loaded=True only runner+valid manifest+file present. Condition (a) TIMEOUT/ABORT: abort_callback+atomic data installed BEFORE decode (ctx params), watchdog flips only the atomic, lock-free callback, return 2 = abandonment never ggml_abort — wiring proven in source+build, runtime prompt-processing proof owed with a real GGUF, failure there is NO-GO. Condition (b) CHAT TEMPLATE: NOT proven, no GGUF exists, wiring lands loaded=False, proof transfers to weights slice. Condition (c) APPENDIX 2: notices root+asset byte-identical gained llama.cpp MIT text + platform row, NEW 293735 bytes sha256 `3721072bf418b64471101164a05b7514fb0dd2defb850f1737f7849714d41a43` superseding 291104B/`8af00233b40c39a36994618da82e415adcafd33b37c6a2f036b4720bec82e1b2`; KleidiAI/common-vendor texts NOT listed (not shipped, Route A). Rankings unchanged (llama.cpp rank 1 `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN, LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN, ORT GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN; coexistence NOT proven until merged-lite evidence update; CapNumThreads not claimed; on-device operation UNPROVEN until a Pixel log). Shipped slot still loaded=False until real weights (no artifact), frozen wire unchanged; EN excluded (9-entry ASSET_SHA256SUMS, gate intact); sherpa 2.0.4 fetch pin/hash unchanged; Chaquopy 16.1.0 pip block unchanged (25 entries). llama.cpp becomes the first native runner integrated (smolagents 1.23.0 still the only reused Python library; sherpa-onnx ASR/KWS runtime via fetch_deps; Chaquopy build/runtime infrastructure). Honest test-maintenance note: scope-header assertions in `test_beast_slice13.py` through `test_beast_slice43.py` minimally bumped (`b34e20c` slice 42 -> `94a798d` slice 43) for this header move; notices size/hash guards in slice15-43 tests superseded to the slice-44 state with slice-44 comments (historical record asserts keep prior hashes as literals); audit-only no-llama-token guards in slice21-43 tests superseded minimally where the integration surfaces now legitimately carry the tokens (slice-44 comments; slice-44 test guards the new surfaces exactly); all other guards preserved. Not a device claim. Guarded by `test_beast_slice44.py`. Evidence update (CI run `49232155624`, commit `3fe71078585fdaed8684d9b9497727be03c941f1`, 4/4 success attempt 1; lite artifact `jumi-voice-debug-apk-lite` 104494302 bytes id 16726011603, debug 123699357 bytes id 16724489485 metadata-only not downloaded; lite delta +5954416 bytes vs slice-42 lite 98539886 bytes; extracted lite APK 162436622 bytes sha256 `3fb80bb9c53b029e5a8b9b11a4f12fc2373ae9d708ef56cb4371788c62352779` inspected from own temp deleted after): 94/94 `.so` LOAD align >=0x4000 (82 baseline + 12 new llama-family: libjumi_llama_jni/libllama/libggml/libggml-base/libomp + 7 ggml-cpu-android variants), sherpa-onnx 2.0.4 + libonnxruntime 22249552B + Chaquopy layer unchanged side-by-side, DT_NEEDED resolves to packaged SONAME/system providers, libomp single provider needed only by ggml-base/variants (one-sided OpenMP), notices asset 293735B sha256 `3721072bf418b64471101164a05b7514fb0dd2defb850f1737f7849714d41a43` root==asset, asr/en 0, no INTERNET in binary manifest. Duplicate symbols HONESTLY: NOT zero — 1533 strong duplicates = 430 ggml-cpu variant-vs-variant + 1103 STL/ABI statically-linked copies shared across ggml-base/libllama/sherpa-cxx (551 ggml-base↔sherpa-cxx, all STL/ABI incl. 29 __cxa runtime symbols), 1102 weak duplicates; ZERO ggml_/llama_/sherpa API collisions and 0 strong shared with libonnxruntime; coexistence proven only to that extent, STL interposition runtime effect device-owed. Condition (a): abort-before-decode WIRING proven in source+CI build/test, RUNTIME NOT PROVEN (no GGUF/decode ran) — decode advancement NO-GO until weights-slice runtime abort proof. Condition (b): real-GGUF chat template NOT PROVEN, slot filesDir/models/jumi-1.gguf loaded=False, transfers to weights slice. Condition (c): Appendix-2 llama.cpp MIT captured from the shipped Route A surface, KleidiAI OFF recorded and confirmed in merged .so (0 KleidiAI strings), common-vendor texts not shipped/not listed; toolchain libomp runtime carries no separate Appendix-2 entry added in slice 44. Rankings/KEEP-PINs unchanged (llama 261cd49cda06bcecb74380acc9c6565a22fd0a79, LiteRT-LM 61c2248d536c4f7519490df43dae367baf0c38ef, ORT GenAI 13c2f68d48ef6df293a54e16dee0622545dbfdd5); NOT device-verified, no Pixel claim/step; EN excluded; sherpa 2.0.4; Chaquopy 16.1.0; smolagents 1.23.0 only reused Python library (+ llama.cpp vendored native runner as wired). Guarded by `test_beast_slice44.py`.

**Slice 45 record (2026-12-14):** AUDIT-ONLY execution-ready plan for the later weights/runtime-proof slice, on top of `328dce9` (`328dce97dae429a250352f4972481f7307219d36`) — no GGUF/weights download or generation into the repo, no training, no runtime decode advancement, no Gradle/CMake/Kotlin/runtime/fetch_deps/notices edit, no pin moved, no tracked binary; baseline 485 passed/49 files re-confirmed pre-edit; disk ~321MB free observed on the default computer, so no binary was downloaded this slice (HF API JSON + README small texts to own `/dev/shm/s45` temp only, deleted at close). Test-GGUF selection settled from that metadata: PRIMARY `bartowski/SmolLM2-135M-Instruct-GGUF` `SmolLM2-135M-Instruct-Q4_K_M.gguf` 105454432 bytes sha256 `2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d` apache-2.0 (community imatrix quant of HuggingFaceTB/SmolLM2-135M-Instruct; README ChatML prompt format recorded, in-GGUF template presence NOT proven by this audit); ALTERNATE `unsloth/SmolLM2-135M-Instruct-GGUF` same file 105454144 bytes sha256 `ed5fa30c487b282ec156c29062f1222e5c20875a944ac98289dbd242e947f747` apache-2.0; official `HuggingFaceTB/SmolLM2-360M-Instruct-GGUF` `smollm2-360m-instruct-q8_0.gguf` 386404992 bytes sha256 `48ab3034d0dd401fbc721eb1df3217902fee7dab9078992d66431f09b7750201` apache-2.0 kept CI-only (exceeds local free disk); Qwen2.5-0.5B smallest q2_k 415182688 bytes rejected on size; official 135M GGUF repo 401 unauthenticated, not relied on. Later-slice rule: temp-only download, size+sha256 verified before use, never tracked, deleted after; shipped slot `filesDir/models/jumi-1.gguf` stays loaded=False. Synthetic tiny GGUF evaluated as FALLBACK ONLY (gguf-py NOT vendored at pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`; `ggml/include/gguf.h` GGUF_MAGIC/GGUF_VERSION 3 + gguf.cpp present, but a hand writer still owes arch/tensor/tokenizer consistency); template-absent variant owed via a temp stripped copy or synthetic no-template file to prove the bridge CHATML fallback. Venue/method for (a): HOST harness (CI ubuntu primary; local computer only with disk freed) over a shared abort/decode core extracted from the JNI-only bridge with no `jni.h`/`android/log.h`; proof = callback counter >0 + `llama_process` return 2 abandonment within bounded elapsed + non-abort control >=1 token (cap 8) + repeat abort run; decode advancement NO-GO until it passes. Method for (b): `llama_model_chat_template` non-null + `llama_chat_apply_template` (use_jinja=false) ChatML render + tokenize/detokenize roundtrip on the primary file, and null-template + CHATML fallback on the stripped copy; success proves the plumbing on a real GGUF only — real Jumi^2 weights template re-proves later. libomp residual DECIDED: add an NDK-runtime Appendix-2 row in the later slice (libomp.so 961440B actually ships in the APK; exclusion rationale REJECTED as false; texts captured then from pinned NDK 27.0.12077973, notices root==asset rechecked; no notices edit here). Coexistence residual: duplicates NOT zero (1533 strong = 430 variant-vs-variant + 1103 STL/ABI, 1102 weak; zero ggml_/llama_/sherpa API collisions; 0 strong shared with libonnxruntime) carried from slice 44; host proof settles host load/API only, STL interposition runtime effect remains device/log-owed, emulator would settle Android-loader resolution, no Pixel claim/step. CI/rollback: from the 485 baseline, merged lite must not regress (94/94 LOAD >=0x4000, no INTERNET, asr/en 0, notices root==asset, metadata-only artifact sizes), feat-only revert path, main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. Verdict READY-FOR-LATER-WEIGHTS-RUNTIME-PROOF-SLICE (plan only). Slice-44 verdicts preserved (94/94; a wiring PROVEN / RUNTIME NOT PROVEN; b NOT PROVEN loaded=False; c PROVEN at pin `261cd49cda06bcecb74380acc9c6565a22fd0a79` KleidiAI OFF 0 KleidiAI strings; notices 293735B sha256 `3721072bf418b64471101164a05b7514fb0dd2defb850f1737f7849714d41a43` root==asset). Rankings unchanged (llama.cpp rank 1 `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN, LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN, ORT GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN); sherpa 2.0.4; Chaquopy 16.1.0 (25 pip entries); smolagents 1.23.0 only reused Python library (+ llama.cpp vendored native runner as wired); EN excluded (~339MB acceptance needed); NOT device-verified. Honest test-maintenance note: scope-header assertions in `test_beast_slice13.py` through `test_beast_slice44.py` minimally bumped (`94a798d` slice 43 -> `328dce9` slice 44) for this header move (including slice 29's assertion about the slice-13 test text); all other guards preserved. Guarded by `test_beast_slice45.py`.


**Slice 46 record (2026-12-14):** EXECUTION of the slice-45 weights/runtime-proof plan (conditions (a)-runtime and (b), libomp Appendix-2 residual), on top of `b722cd2` (`b722cd2d7c6c26d22d7fdbec2cae161a5c47124f`) — shared abort/decode core extracted from the slice-44 JNI bridge into `jumi_llama_core.h/.cpp` (counted abort callback installed BEFORE `llama_init_from_model`, explicit sampler chain, ctx clamped DOWN to trained, template + CHATML fallback in the core; bridge now a thin JNI wrapper, Android CMake builds both files into `libjumi_llama_jni.so`); host harness `cpp/host_test/` (standalone CMake, KleidiAI OFF, no FetchContent) + stdlib `strip_chat_template.py`; CI `python-test` job gained the "Host runtime proof (beast slice 46)" step downloading the pinned primary test GGUF (`https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/resolve/main/SmolLM2-135M-Instruct-Q4_K_M.gguf`, 105454432 bytes, sha256 `2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d`, apache-2.0) to runner temp ONLY, size+sha256 verified before use, never tracked/shipped/slotted, slot `filesDir/models/jumi-1.gguf` stays `loaded=False`. Local host proof (own temp, hash verified first, build exit 0): HOSTPROOF_OK, rendered_tokens=33, control_tokens=8 control_text_len=35 control_rc=0 control_callbacks=4635 control_elapsed_ms=81698, abort_prompt_tokens=2081, `abort_run=1 rc=2 callbacks=3 elapsed_ms=97`, `abort_run=2 rc=2 callbacks=3 elapsed_ms=101` (deadline_ms=50), STRIPPED keys=1, stripped template null + exact CHATML fallback. Verdicts separately: (a) HOST-RUNTIME PROVEN on host (rc==2 abandonment twice within bounded elapsed + non-abort control; counter increments every poll so rc==2 is the evidence), Android/device runtime still NOT PROVEN, decode NO-GO lifted at host level only per slice-45 criteria; (b) TEMPLATE PLUMBING PROVEN on the test GGUF only (real Jumi^2 weights template re-proof still owed); (c) libomp Appendix-2 entry ADDED — notices now 315037 bytes sha256 `c27b789e220fbf401aadfbfd1a4addefb158d1fb491148036ac37ebb4b796df5` root==asset (pre-slice-46 293735 bytes sha256 `3721072bf418b64471101164a05b7514fb0dd2defb850f1737f7849714d41a43`), libomp.so 961440 bytes from pinned NDK 27.0.12077973 via llvm-openmp `openmp/LICENSE.TXT` tag `llvmorg-18.1.8` blob `9907566382922012bef0c339f7b2b757c0f43e92` sha256 `fdad1758a9e1f9d5a81e18879b3406772115edc92c24bfa36b70c654f325e8e4` (libomp only; statically-linked libc++ STL/ABI copies remain a separate residual; no merged-APK notices inspection run this slice, claim is source-level root==asset). Carried truths: 94/94 LOAD align, duplicates NOT zero (1533 strong / 1102 weak, zero API collisions, STL runtime effect device/log-owed), rankings/KEEP-PINs llama `261cd49cda06bcecb74380acc9c6565a22fd0a79` / LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef` / ORT GenAI `13c2f68d48ef6df293a54e16dee0622545dbfdd5`, sherpa-onnx 2.0.4, Chaquopy 16.1.0 (25 pip entries), smolagents 1.23.0 only reused Python library (+ llama.cpp vendored as wired), EN excluded (~339MB acceptance still needed), NOT device-verified, no Pixel step. Honest maintenance: slice-44/45 bridge guards updated to bridge+core combined, slice-45 token surface dropped the workflow (now guarded positively by slice 46), slice-13–45 notices/header constants bumped to the new state — slice-46 record + audit section carry the new hash/bytes so rec-to-`---` / section-to-EOF assertions stay satisfiable. Guarded by `test_beast_slice46.py`.


**Slice 47 record (2026-12-14):** EVIDENCE slice — merged-lite notices proof + slice-46 artifact-variance evidence record, on top of `cbff13b` (`cbff13b257848e59accbf081b7158772eae54aba`), feat branch only (main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched), NO runtime/code/notices-content change (Step-1 inspection evidenced no defect in shipped content). Baseline exact-CI-list re-confirmed 504 passed / 51 files pre-edit. Slice-46 variance decision recorded (Main decision, ACCEPTED as nondeterministic venue variance, exact equality NOT required; criteria callbacks>0 + rc==2 bounded around 50ms + control>=1 token cap 8 + repeat abort pass independently in each venue): local (committed in slice 46, quoted as local, nothing overwritten) HOSTPROOF_OK rendered_tokens=33 control_tokens=8 control_text_len=35 control_rc=0 control_callbacks=4635 control_elapsed_ms=81698 abort_prompt_tokens=2081 `abort_run=1 rc=2 callbacks=3 elapsed_ms=97` `abort_run=2 rc=2 callbacks=3 elapsed_ms=101`; CI artifact `host-runtime-proof-log` id 16737963361 from run 49262083491: HOSTPROOF_OK rendered_tokens=33 control_tokens=8 control_text_len=35 control_rc=0 control_callbacks=4635 control_elapsed_ms=135 abort_prompt_tokens=2081 `abort_run=1 rc=2 callbacks=20 elapsed_ms=54` `abort_run=2 rc=2 callbacks=20 elapsed_ms=50`, template present/render/tokenize=1, stripped_template_absent=1, fallback_chatml_exact=1; CI stderr once per abort run `graph_compute: ggml_backend_sched_graph_compute_async failed with error 1` + `process_ubatch: failed to compute graph, compute status: 1` recorded as observed accompanying lines of the rc=2 runs (no proven cause beyond accompaniment claimed). MERGED NOTICES PROVEN (slice-46 (c) upgraded source-level -> merged): lite artifact `jumi-voice-debug-apk-lite` id 16739900270 (104503209 bytes) from CI run 49262083491 downloaded to own /dev/shm/s47 temp only (debug NOT downloaded), inspected, temp deleted after and verified absent; bundled `assets/third_party_notices.md` 315037 bytes sha256 `c27b789e220fbf401aadfbfd1a4addefb158d1fb491148036ac37ebb4b796df5` byte-identical to repo root at cbff13b (root==asset in the downloaded lite), libomp Appendix-2 entry text present in the merged asset; sanity re-list same lite: 94 .so total (36 top-level + 58 nested Chaquopy .imy), 94/94 LOAD >= 0x4000 (92 @0x4000, 2 @0x10000), libomp.so present 961440 bytes, asr/en 0 entries, no INTERNET in binary manifest — no regression vs slice-44 94 baseline. Merged proof remains cited to run 49262083491 lite (notices content unchanged in slice 47). Carried truths unchanged: (a) HOST-RUNTIME PROVEN on host per venue, Android/device runtime still NOT PROVEN; (b) TEMPLATE PLUMBING PROVEN on the test GGUF only, real Jumi^2 weights template re-proof owed at weights time, slot `filesDir/models/jumi-1.gguf` stays `loaded=False`; STL/ABI residual unchanged from slice 44 (1533 strong incl. 1103 STL/ABI + 430 variant-vs-variant, 1102 weak, zero ggml_/llama_/sherpa API collisions, device/log-owed); rankings/KEEP-PINs llama `261cd49cda06bcecb74380acc9c6565a22fd0a79` / LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef` / ORT GenAI `13c2f68d48ef6df293a54e16dee0622545dbfdd5`, sherpa-onnx 2.0.4, Chaquopy 16.1.0 (25 pip entries), smolagents 1.23.0 only reused Python library (+ llama.cpp vendored as wired), EN excluded (~339MB acceptance still needed), NOT device-verified, no Pixel step. Honest maintenance: scope-header assertions in earlier slice tests minimally bumped (`b722cd2` slice 45 -> `cbff13b` slice 46) for this header move; all other guards preserved. Guarded by `test_beast_slice47.py`.---

**Slice 48 record (2026-12-14):** FOUNDATION slice - v1-lock audit at `c867936` (`c86793617ebadd8b3fb8558b844a85b4014a7849`) plus scoped memory and the Jumi Network permission book, on top of slice 47, feat branch only (main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline exact-CI-list re-confirmed 509 passed / 52 files pre-edit. Lock audit verdicts at `c867936`: Layer 1 Device PRESENT (code) / runtime NOT PROVEN (Kotlin voice stack, Chaquopy bridge, `knowledge_vault.py`); Layer 2 Router PARTIAL (`micro_agents.py` keyword routing + orchestrator hint only, no Nano/Core/Reasoner/Network routing); Layer 3 Model stack PARTIAL (single honest `on_device_llm.py` slot, `loaded=False`); Layer 4 Memory PARTIAL (owner-scoped stores only, no scopes); Layer 5 Jumi Network MISSING as transport (no network/shared-project code at all); Layer 6 Agent system PRESENT core / PARTIAL specialists (one gate in `security.py`, LangGraph-pattern `workflow.py` with no framework dependency, micro-agent labels only). Implemented: `ScopedMemoryStore` in `memory.py` (MemoryScope personal/project/shared/temporary, ACL+expiry checked on recall, owner-only `revoke_access`/`forget`, content-free audit, RAM only, no SQLite backend, not yet wired into the orchestrator) and `NetworkPermissionLedger` in new `network.py` (Default = No Access; explicit project/file/calendar grants with read/write actions and optional TTL; revocable by grantor alone; auditable content-free events; SharedProject invite/approve/decline/revoke where approval grants nothing and `can_collaborate` needs active project + explicit grant). No transport: no sockets, pairing, identity verification, sync or disk surface. Stdlib only - no new dependency, no pin moved (llama.cpp `261cd49cda06bcecb74380acc9c6565a22fd0a79`, LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef`, ORT GenAI `13c2f68d48ef6df293a54e16dee0622545dbfdd5`, all KEEP-PIN; smolagents 1.23.0 only reused Python library; sherpa-onnx 2.0.4; Chaquopy 16.1.0, 25 pip entries). Carried truths unchanged: Android/device runtime NOT PROVEN (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API collisions), slot `filesDir/models/jumi-1.gguf` stays `loaded=False`, EN excluded (~339MB acceptance still needed), NOT device-verified, no Pixel step. Honest maintenance: scope-header assertions in earlier slice tests minimally bumped (`cbff13b` slice 46 -> `c867936` slice 47) for this header move; all other guards preserved. Guarded by `test_beast_slice48.py`.


**Slice 49 record (2026-12-14):** FOUNDATION slice - Router tier labels plus the shared-project LangGraph-style flow, on top of slice 48, feat branch only (main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline exact-CI-list re-confirmed 521 passed / 53 files at `b3f6e9ca1cd59f2d448c86abed20c6de9373e651` pre-edit. Implemented: `JumiRouter` and `route_request` in new `router.py` (RouteIntent simple_task / phone_control / knowledge_query / shared_project mapped to Jumi Nano / Jumi Core / Jumi Reasoner tier labels and nano / action / reasoning / network specialists, labels only over the one existing `on_device_llm:jumi-1` slot, permission_gate_required on every decision so the permission gate stays downstream, per-tool policy-table deny fail-closed when a tool is named, micro-agent hint preserved, executes nothing, grants nothing) and `SharedProjectFlow` in new `network_flow.py` (invite -> permission check -> approve? -> create shared space -> sync over `NetworkPermissionLedger` + `ScopedMemoryStore`; decline / expire / revoke terminal branches; approval grants nothing; sync needs an active project plus an explicit write grant; content-free flow audit; RAM only, no transport). OpenClaw-style skill manifest deferred as the proposed next portion (existing `skills.py` registry and `policy.py` fail-closed scoping already carry the pattern; not forced into this bounded slice). Stdlib only - no new dependency, no pin moved (llama.cpp `261cd49cda06bcecb74380acc9c6565a22fd0a79`, LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef`, ORT GenAI `13c2f68d48ef6df293a54e16dee0622545dbfdd5`, all KEEP-PIN; smolagents 1.23.0 only reused Python library; sherpa-onnx 2.0.4; Chaquopy 16.1.0, 25 pip entries). Carried truths unchanged: Android/device runtime NOT PROVEN (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API collisions), slot `filesDir/models/jumi-1.gguf` stays `loaded=False`, EN excluded (~339MB acceptance still needed), NOT device-verified, no Pixel step. Honest maintenance: scope-header assertions in earlier slice tests minimally bumped (`c867936` slice 47 -> `b3f6e9c` slice 48) for this header move; all other guards preserved. Guarded by `test_beast_slice49.py`.


**Slice 50 record (2026-12-14):** FOUNDATION slice - OpenClaw-style skill manifest/permission scoping over the existing `skills.py` allowlist registry and `policy.py` fail-closed table, on top of slice 49, feat branch only (main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline exact-CI-list re-confirmed 534 passed / 54 files at `0db70db1544f099a11be3488b1e8fc9cd0967625` pre-edit. Implemented: visible per-skill manifest data in `skills.py` (`permissions` field, `manifest()`/`as_dict()` emission, closed `KNOWN_PERMISSIONS` vocabulary, `SENSITIVE_PERMISSIONS` - `contacts.read`/`photos.read`/`location.precise`/`private_files.read`/`private_files.write` - denied by default with registration refusal, shipped `text_stats`/`notes` defaults declaring exactly their needs, enable/disable preserving the manifest) and the fail-closed checker in new `skill_manifest.py` (`SkillManifestGate`/`SkillDecision`/`SkillAuditEvent`: unknown/disabled skill, unlisted or unmapped tool, missing/over-privileged manifest, exceeds-manifest or sensitive requested permission and policy deny all deny; declared permissions must exactly equal the union its tools require; policy confirm passes through; content-free auditable decisions; executes nothing, grants nothing beyond the merged policy decision, shipped turn path not rewired). Stdlib only - no new dependency, no pin moved (llama.cpp `261cd49cda06bcecb74380acc9c6565a22fd0a79`, LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef`, ORT GenAI `13c2f68d48ef6df293a54e16dee0622545dbfdd5`, all KEEP-PIN; smolagents 1.23.0 only reused Python library; sherpa-onnx 2.0.4; Chaquopy 16.1.0, 25 pip entries). Carried truths unchanged: Android/device runtime NOT PROVEN (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API collisions), tier names are labels not weights, peer-owned sync entries remain in the RAM store after revoke until owner forgets, slot `filesDir/models/jumi-1.gguf` stays `loaded=False`, EN excluded (~339MB acceptance still needed), NOT device-verified, no Pixel step. Honest maintenance: scope-header assertions in earlier slice tests minimally bumped (`b3f6e9c` slice 48 -> `0db70db` slice 49) for this header move; all other guards preserved. Guarded by `test_beast_slice50.py`.
**Slice 51 record (2026-12-14):** WIRING slice - shipped-turn-path
integration of the already-built pieces (Copilot stack as concept/pattern
only: smolagents brain, Hermes-style scoped memory, LangGraph-style flow,
OpenClaw-style skills; no Hermes/OpenClaw/LangGraph code copied), on top of
slice 50, feat branch only (main `5b5c83bf4427126755d8756a6f1edcd2cde2b079`
untouched). Baseline exact-CI-list re-confirmed 548 passed / 55 files at
`9ae2608e66a38dcf1e9205457d1243b9e11d4477` pre-edit. Implemented in
`orchestrator.py` (driven unchanged by `android_bridge.py`, frozen
three-key wire dict preserved): `JumiRouter.decide()` on every turn with
`permission_gate_required=True` preserved and `last_route` recorded;
`SkillManifestGate` over the orchestrator's own `SkillRegistry` consulted
in `execute_verified()` before any claimed tool (canonical-aware claim
matching, most-restrictive wins: deny BLOCKED `skill_manifest_denied:<code>`
with no handler run, confirm NEEDS_CONFIRMATION without spending a grant,
`confirm()` re-checks via `DeferredApprovals.peek` before minting; unclaimed
tools - platform adapters, `forbidden_action` - unchanged under
allowlist/risky/policy + verifier); `ScopedMemoryStore` beside the legacy
pool (personal mirrors the legacy store which stays the persistence/context
authority, `remember_scoped`/`recall_scoped` for project/shared/temporary
only in the scoped store, scoped block injected into context by scope);
`NetworkPermissionLedger` + `SharedProjectFlow` held by the orchestrator
with check-only route engagement on `shared_project` intent (no invented
peer/project, check records grant presence without granting, approve alone
grants nothing, sync still requires `can_collaborate(write)`), surfaced
diagnostically via `beast_status()` (`last_route`, `last_skill_decision`,
`last_shared_check`). Sensitive permissions (`contacts.read`,
`photos.read`, `location.precise`, `private_files.read/write`) still denied
by default with no tool mapping/policy pathway. Stdlib only - no new
dependency, no pin moved, `THIRD_PARTY_NOTICES.md` unchanged (no transport
surface in `orchestrator.py`/`execution.py`/`android_bridge.py`/`memory.py`).
Carried truths unchanged: Android/device runtime NOT PROVEN (1533 strong
incl. 1103 STL/ABI, 1102 weak, zero API collisions), tier names are labels
not weights, peer-owned sync entries remain in the RAM store after revoke
until owner forgets, slot `filesDir/models/jumi-1.gguf` stays `loaded=False`,
EN excluded (~339MB acceptance still needed), NOT device-verified, no Pixel
step. Honest maintenance: the slice-50 no-rewire guard test now asserts the
slice-51 wiring (coverage moved, not deleted), and scope-header assertions
in earlier slice tests minimally bumped (`0db70db` slice 49 -> `9ae2608`
slice 50, `in slice 50 on` -> `in slice 51 on`) for this header move.
Guarded by `test_beast_slice51.py`.

**Slice 52 record (2026-12-14):** DURABLE-BOOKS slice - host-supplied
shared books across bridge invocations (Copilot stack as
concept/pattern only: smolagents brain, Hermes-style scoped memory,
LangGraph-style flow, OpenClaw-style skills; no Hermes/OpenClaw/
LangGraph code copied), on top of slice 51, feat branch only (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline
exact-CI-list re-confirmed 568 passed / 56 files at
`b008fd2f4e7acee63f6b623af47ea0c4c9eb5bb1` pre-edit. Implemented:
strict `export_state()`/`import_state()` snapshots on
`ScopedMemoryStore` (memory.py), `NetworkPermissionLedger`
(network.py) and `SharedProjectFlow` (network_flow.py, plus
`latest_active_flow_id()`); new `shared_books.py`
(`make_shared_books`, fail-closed export/import, and
`SqliteSharedBookStore` - one snapshot row in a host-chosen SQLite
file, stdlib `sqlite3`, same custody pattern as
`SqliteLongTermMemory`, writes only to the host-supplied path); the
`android_bridge` seam (`configure_shared_books` atomic install -
host objects or `sqlite_path`, never both - and
`configure_storage(..., shared_books_path)` positional arg 5, which
`JumiRuntime.kt`/`ChaquopyVoiceTransport.kt` pass as
`$filesDir/jumi-shared-books.db`; `persist_shared_books()` flush on
demand, best-effort after turns and on `close_storage()`; fresh
Orchestrators receive the shared books, working state/approvals
still per-invocation) and `Orchestrator._resolve_flow_id` (explicit
id wins, else instance's, else the shared flow's latest active run,
so the check-only route resumes across invocations). Default with
no host supply stays per-invocation RAM (slice-51 behaviour): no
persistence path invented, nothing written. All slice-48/49/51
semantics preserved across invocations (scope isolation, default
deny, check without granting, approve grants nothing, sync needs
`can_collaborate(write)`, revoke/expiry/TTL close future
collaboration, peer-owned entries owner-forget only); legacy store
remains persistence/context authority; frozen three-key wire dict
unchanged (`shared_books` diagnostics only in
`storage_status()`/`beast_status()`). Stdlib only - no new
dependency, no pin moved, `THIRD_PARTY_NOTICES.md` unchanged (no
transport surface in `shared_books.py`/`android_bridge.py`/
`orchestrator.py`/`memory.py`/`network.py`/`network_flow.py`).
Sensitive permissions (`contacts.read`, `photos.read`,
`location.precise`, `private_files.read/write`) still denied by
default with no tool mapping/policy pathway. Carried truths
unchanged: Android/device runtime NOT PROVEN (1533 strong incl. 1103
STL/ABI, 1102 weak, zero API collisions), tier names are labels not
weights, slot `filesDir/models/jumi-1.gguf` stays `loaded=False`,
EN excluded (~339MB acceptance still needed), NOT
device-verified, no Pixel step. Honest maintenance: scope-header
assertions in earlier slice tests minimally bumped (`9ae2608`
slice 50 -> `b008fd2` slice 51, `in slice 51 on` -> `in slice 52
on`) for this header move; all other guards preserved. Guarded by
`test_beast_slice52.py`.
**Slice 53 record (2026-12-14):** BRIDGE-HOST-LIFECYCLE slice -
host-invoked shared-project lifecycle API over the installed
durable books (Copilot stack as concept/pattern only: smolagents
brain, Hermes-style scoped memory, LangGraph-style flow,
OpenClaw-style skills; no Hermes/OpenClaw/LangGraph code copied),
on top of slice 52, feat branch only (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline
exact-CI-list re-confirmed 588 passed / 57 files at
`f57c664d7bda3ee57031b34ca99a2c806f5df5fc` pre-edit. Implemented:
`android_bridge.start_shared_project` / `check_shared_project` /
`approve_shared_project` / `create_shared_space` /
`grant_shared_project` / `sync_shared_project` /
`revoke_shared_project` / `shared_project_status` over the
slice-52 installed books (fresh Orchestrator per call, host
`callAttr`-by-name pattern, Kotlin startup unchanged - it already
passes the snapshot path), fail-closed `no_shared_books` when no
books installed, `_resolve_flow_id` semantics (explicit >
instance > latest active, explicit blank/wrong stays
`no_active_flow`), orchestrator approve resolving its flow id
like the other verbs, content-free returns (ids/state/live grant
presence only, never synced entry text), `persist_shared_books()`
after every mutation including denied-sync audit records. All
slice-48/49/51/52 semantics preserved (default deny, check
without granting, approve grants nothing, participants-only
explicit grants, sync needs `can_collaborate(write)`,
revoke/expiry close future collaboration); transcript text
starts nothing (`handle()` stays check-only, source-guarded);
legacy store remains persistence/context authority; frozen
three-key wire dict unchanged. Stdlib only - no new dependency,
no pin moved, `THIRD_PARTY_NOTICES.md` unchanged (no transport
surface in `android_bridge.py`/`orchestrator.py`/`shared_books.py`/
`memory.py`/`network.py`/`network_flow.py`). Sensitive
permissions (`contacts.read`, `photos.read`,
`location.precise`, `private_files.read/write`) still denied by
default with no tool mapping/policy pathway. Carried truths
unchanged: Android/device runtime NOT PROVEN (1533 strong incl.
1103 STL/ABI, 1102 weak, zero API collisions), tier names are
labels not weights, peer-owned sync entries remain owner-forget
only after revoke, snapshot timestamps are monotonic clocks not
wall-clock across reboots, slot `filesDir/models/jumi-1.gguf`
stays `loaded=False`, EN excluded (~339MB acceptance still
needed), NOT device-verified, no Pixel step. Honest maintenance:
scope-header assertions in earlier slice tests minimally bumped
(`b008fd2` slice 51 -> `f57c664` slice 52, `in slice 52 on` ->
`in slice 53 on`) for this header move; all other guards
preserved. Guarded by `test_beast_slice53.py`.

**Slice 54 record (2026-12-14):** KOTLIN-HOST-PARITY slice -
typed passthrough wrappers for the slice-53 lifecycle API in
both Kotlin hosts (Copilot stack as concept/pattern only:
smolagents brain, Hermes-style scoped memory, LangGraph-style
flow, OpenClaw-style skills; no Hermes/OpenClaw/LangGraph code
copied), on top of slice 53, feat branch only (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline
exact-CI-list before this slice: 605 passed / 58 files at
`f8571db0d03cf32d5a39b7cba7841f9eacbb7435`. Implemented:
`startSharedProject` / `checkSharedProject` /
`approveSharedProject` / `createSharedSpace` /
`grantSharedProject` / `syncSharedProject` /
`revokeSharedProject` / `sharedProjectStatus` in
`ChaquopyVoiceTransport` (direct `mod.callAttr`) and in
`JumiRuntime.EmbeddedPythonTransport` (reflective `callAttr`
invoke, same packing as its existing helper, no compile-time
Chaquopy types added to that file), each delegating by name to
`start_shared_project` / `check_shared_project` /
`approve_shared_project` / `create_shared_space` /
`grant_shared_project` / `sync_shared_project` /
`revoke_shared_project` / `shared_project_status` with the exact
Python parameter order and returning
`JumiCoreBridge.SharedProjectReply` (the `TransportReply`-pattern
content-free wire type: `ok`/`reason`/`flow_id`/`project_id`/
`state`/`grant_present` plus `entry_id` on sync and `grant_id`
on grant - never synced entry text). Host-invoked passthroughs
only: never triggered from transcript/handle text, no
peer/project/flow id invented, no new UI, no transport/network/
pairing, no Python behaviour change, and no single-grant revoke
surface in this slice. All slice-48/49/51/52/53 gates preserved
downstream in Python (fail-closed `no_shared_books`, default
deny, approve grants nothing, sync needs
`can_collaborate(write)`, revoke/expiry close collaboration,
persist after every mutation); legacy store remains
persistence/context authority; frozen three-key wire dict
unchanged. Existing patterns only - no new dependency (Kotlin
or Python), no pin moved, `THIRD_PARTY_NOTICES.md` unchanged (no
transport surface in `android_bridge.py`/`orchestrator.py`/
`shared_books.py`/`memory.py`/`network.py`/`network_flow.py` or
either Kotlin host). Sensitive permissions (`contacts.read`,
`photos.read`, `location.precise`, `private_files.read/write`)
still denied by default with no tool mapping/policy pathway.
Carried truths unchanged: Android/device runtime NOT PROVEN
(1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
collisions), tier names are labels not weights, peer-owned sync
entries remain owner-forget only after revoke, snapshot
timestamps are monotonic clocks not wall-clock across reboots,
slot `filesDir/models/jumi-1.gguf` stays `loaded=False`, EN
excluded (~339MB acceptance still needed), NOT device-verified,
no Pixel step. Honest maintenance: scope-header assertions in
earlier slice tests minimally bumped (`f57c664` slice 52 ->
`f8571db` slice 53, `in slice 53 on` -> `in slice 54 on`) for
this header move; all other guards preserved. Guarded by
`test_beast_slice54.py`.

**Slice 55 record (2026-12-14):** SINGLE-GRANT-REVOKE slice -
host-invoked `revoke_shared_grant` by grant id over the installed
durable shared books, plus the `revokeSharedGrant` Kotlin parity
wrapper in both hosts (Copilot stack as concept/pattern only:
smolagents brain, Hermes-style scoped memory, LangGraph-style
flow, OpenClaw-style skills; no Hermes/OpenClaw/LangGraph code
copied), on top of slice 54, feat branch only (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline
exact-CI-list before this slice: 616 passed / 59 files at
`ccc5f9a94d17063c4cd2be8c28757c2a838dc0f6`. Implemented:
`revoke_shared_grant(grant_id, by, flow_id)` in `android_bridge`
(fresh Orchestrator over the installed books per call; the grant
must be a project grant of the resolved/matched flow with both
people as participants, and only its grantor may revoke it via
the existing ledger `revoke`, default `by` = configured owner)
and `revokeSharedGrant` in `ChaquopyVoiceTransport` (direct
`mod.callAttr`) and in `JumiRuntime.EmbeddedPythonTransport`
(reflective `callAttr` invoke, no compile-time Chaquopy types
added), each delegating by the quoted name `revoke_shared_grant`
once and returning `JumiCoreBridge.SharedProjectReply`
(content-free: `ok`/`reason`/`flow_id`/`project_id`/`state`/
`grant_present` plus `grant_id` - never synced entry text).
Fail-closed: `no_shared_books`, `grant_id_required`,
`unknown_grant`, `foreign_grant`, `revoke_denied`,
`no_active_flow`. A successful revoke closes that grant's
`can_collaborate(write)` path, leaves other grants and the flow
state untouched, and persists via `persist_shared_books()`;
flow-level `revoke_shared_project` is unchanged. Host-invoked
only: never triggered from transcript/handle text, no
peer/project/flow id invented, no new UI, no transport/network/
pairing. Stdlib/existing patterns only, no new dependency, no
pin moved, `THIRD_PARTY_NOTICES.md` unchanged. Sensitive
permissions (`contacts.read`, `photos.read`,
`location.precise`, `private_files.read/write`) still denied
by default with no tool mapping/policy pathway. Carried truths
unchanged: Android/device runtime NOT PROVEN (1533 strong incl.
1103 STL/ABI, 1102 weak, zero API collisions), tier names are
labels not weights, peer-owned sync entries remain
owner-forget only after revoke, snapshot timestamps are
monotonic clocks not wall-clock across reboots, slot
`filesDir/models/jumi-1.gguf` stays `loaded=False`, EN excluded
(~339MB acceptance still needed), NOT device-verified, no Pixel
step. Honest maintenance: scope-header assertions in earlier
slice tests minimally bumped (`f8571db` slice 53 -> `ccc5f9a`
slice 54, `in slice 54 on` -> `in slice 55 on`) for this header
move; all other guards preserved. Guarded by
`test_beast_slice55.py`.

**Slice 56 record (2026-12-14):** OWNER-FORGET slice -
host-invoked `forget_shared_project_entry(entry_id, by, flow_id)`
over the installed durable shared books, plus the
`forgetSharedProjectEntry` Kotlin parity wrapper in both hosts
(Copilot stack as concept/pattern only: smolagents brain,
Hermes-style scoped memory, LangGraph-style flow,
OpenClaw-style skills; no Hermes/OpenClaw/LangGraph code
copied), on top of slice 55, feat branch only (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline
exact-CI-list before this slice: 629 passed / 60 files at
`8300d46cd3b5fd2c7b0909129034339578ce3d9c`. Implemented:
`forget_shared_project_entry(entry_id, by, flow_id)` in
`android_bridge` (fresh Orchestrator over the installed books
per call; only the configured owner, who must also be the
flow's `owner_jumi`, may forget, and only that flow's
registered peer PROJECT sync entry, re-checked via the new
read-only `entry_by_id` lookup and deleted through the flow's
`forget_peer_entry` reusing the scoped store's existing
author-keyed `forget`, default `by` = configured owner) and
`forgetSharedProjectEntry` in `ChaquopyVoiceTransport` (direct
`mod.callAttr`) and in `JumiRuntime.EmbeddedPythonTransport`
(reflective `callAttr` invoke, no compile-time Chaquopy types
added), each delegating by the quoted name
`forget_shared_project_entry` once and returning
`JumiCoreBridge.SharedProjectReply` (content-free:
`ok`/`reason`/`flow_id`/`project_id`/`state`/`grant_present`
plus `entry_id` - never entry text). Fail-closed:
`no_shared_books`, `entry_id_required`, `actor_required`,
`unknown_entry`, `foreign_entry`, `forget_denied`,
`no_active_flow`. A successful forget removes that one peer
entry locally, leaves grants, flow state and every other
entry untouched, and persists via `persist_shared_books()`;
flow-level `revoke_shared_project` and single-grant
`revoke_shared_grant` are unchanged. Host-invoked only: never
triggered from transcript/handle text, no peer/project/flow
id invented, no new UI, no transport/network/pairing.
Stdlib/existing patterns only, no new dependency, no pin
moved, `THIRD_PARTY_NOTICES.md` unchanged. Sensitive
permissions (`contacts.read`, `photos.read`,
`location.precise`, `private_files.read/write`) still denied
by default with no tool mapping/policy pathway. Carried
truths unchanged: Android/device runtime NOT PROVEN (1533
strong incl. 1103 STL/ABI, 1102 weak, zero API collisions),
tier names are labels not weights, peer-owned sync entries
remain author-forget at the library level or flow-owner-forget
through this surface after revoke, snapshot timestamps are
monotonic clocks not wall-clock across reboots, slot
`filesDir/models/jumi-1.gguf` stays `loaded=False`, EN excluded
(~339MB acceptance still needed), NOT device-verified, no
Pixel step. Honest maintenance: scope-header assertions in
earlier slice tests minimally bumped (`ccc5f9a` slice 54 ->
`8300d46` slice 55, `in slice 55 on` -> `in slice 56 on`) for
this header move; all other guards preserved. Guarded by
`test_beast_slice56.py`.

**Slice 57 record (2026-12-14):** PAIRING-TRANSPORT-DESIGN slice -
audit/design only, NO network code, no new dependency, no UI,
on top of slice 56, feat branch only (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline
exact-CI-list before this slice: 644 passed / 61 files at
`b8e0562c90279be5374e4d30bc05e0c547292676`. Audit basis: the
shipped single-device lifecycle (slice-48 scoped store +
permission ledger, slice-49 flow FSM, slice-52 durable books
SNAPSHOT_VERSION=1, slices 53-56 bridge/Kotlin host lifecycle,
single-grant revoke and owner-forget) and its nine
single-device/host assumptions (plain-string jumi ids with no
identity verification, both books in one process, local
sequential flow/grant/entry ids, single configured `_OWNER`,
no envelope/nonce/signature/replay protection, monotonic
clocks incomparable across devices, latest-active resolution,
one host SQLite path, no transport surface). Recommended MVP
channel: manual QR/code handoff of signed envelopes (file/
copied text carries the same envelope for long entries) -
offline, no server/account, no manifest permission change;
same-LAN discovery/sockets and cloud/WebSocket relay evaluated
and deferred with reasons in `docs/OPEN_SOURCE_REUSE_AUDIT.md`.
Design invariants: default deny; explicit user approval on
BOTH sides before pairing; pairing establishes identity +
permission scope only and grants nothing (project/file/
calendar grants stay separate ledger grants); envelopes are
canonical JSON signed HMAC-SHA256 with per-sender sequence,
epoch expiry and replay rejection; transport carries only
invite/check/approve/create/grant/sync/revoke/revoke_grant/
forget for PROJECT-scope entries - Personal/Shared/Temporary
memory and private data never traverse; every message/flow
action audited content-free; revoke/expiry/single-grant
revoke/owner-forget propagate and close sync on the peer.
Execution-ready slice-58 plan recorded (new `pairing.py`,
ledger `import_grant`, flow `receive_*` methods, snapshot v2
reading v1, orchestrator/bridge envelope surfaces, Kotlin
parity in both hosts, two-book simulation tests, rollback by
revert). Verdict: READY for that implementation slice; no
pairing/transport code exists yet. Stdlib/existing patterns
only, no new dependency, no pin moved, `THIRD_PARTY_NOTICES.md`
unchanged. Sensitive permissions (`contacts.read`,
`photos.read`, `location.precise`, `private_files.read/write`)
still denied by default with no tool mapping/policy pathway.
Carried truths unchanged: Android/device runtime NOT PROVEN
(1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
collisions), tier names are labels not weights, peer-owned
sync entries remain author-forget at the library level or
flow-owner-forget through the slice-56 surface after revoke,
snapshot timestamps are monotonic clocks not wall-clock across
reboots, slot `filesDir/models/jumi-1.gguf` stays
`loaded=False`, EN excluded (~339MB acceptance still needed),
NOT device-verified, no Pixel step. Honest maintenance:
scope-header assertions in earlier slice tests minimally
bumped (`8300d46` slice 55 -> `b8e0562` slice 56,
`in slice 56 on` -> `in slice 57 on`) for this header move;
all other guards preserved. Guarded by `test_beast_slice57.py`.


**Slice 58 record (2026-12-14):** SIGNED-ENVELOPE-PAIRING slice -
execution of the slice-57 pairing/transport design, one bounded
slice on feat branch only (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched), on top of slice 57
`54697d0d1b24a4c1e5bdea4c39d82106a69b03bd`. Baseline exact-CI-list before this slice:
654 passed / 62 files. Added `pairing.py` `PairingBook`
(handshake invite/accept/confirm, HMAC-SHA256 signed canonical
envelopes with per-sender sequence, epoch expiry and replay
rejection, fingerprint-only content-free audits), ledger
`import_grant`, the flow `receive_*` surfaces re-running every
shipped gate on the receiving books (only PROJECT-scope entries
traverse), snapshot v2 (`SNAPSHOT_VERSION`=2) carrying the
pairing book while still reading v1 and keeping the 3-tuple
APIs compatible, orchestrator/bridge pairing + envelope
surfaces fail-closed `no_pairing_book` without a book, and
Kotlin parity wrappers in both hosts. Channel stays
manual QR/code handoff only - no sockets, no relay, no new manifest
permission, no new dependency, no UI, and transcript text
starts nothing (frozen three-key wire dict unchanged).
Sensitive permissions (`contacts.read`, `photos.read`,
`location.precise`, `private_files.read/write`) still denied by default
with no tool mapping/policy pathway. Carried truths unchanged:
tier names are labels not weights, slot
`filesDir/models/jumi-1.gguf` stays `loaded=False`, EN excluded
(~339MB acceptance still needed), Android/device runtime NOT
PROVEN (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
collisions), snapshot timestamps monotonic not wall-clock
across reboots, NOT device-verified, no Pixel step.
`THIRD_PARTY_NOTICES.md` byte-identical. Honest maintenance:
scope-header assertions in earlier slice tests minimally bumped
(`b8e0562` slice 56 -> `54697d0` slice 57, `in slice 57 on` ->
`in slice 58 on`) for this header move, and the slice-57
pairing.py absence assertion flipped to the same no-network
guard now that the file exists; all other guards preserved.
Guarded by `test_beast_slice58.py`.


**Slice 59 record (2026-12-14):** UI-CALLER-SURFACE slice -
minimal app-UI caller only, one bounded slice on feat branch
only (main `5b5c83bf4427126755d8756a6f1edcd2cde2b079`
untouched), on top of slice 58
`97ab4d04af36b035e282fd74e0417a1007267f33`. Baseline
exact-CI-list before this slice: 672 passed / 63 files. Added
`SharedProjectsActivity` (MainActivity-style programmatic
screen, host-supplied peer/project/flow/grant/entry/kind/text/
envelope fields, one button per already-built surface) opened
from `MainActivity` and registered exported=false, plus
`JumiCoreBridge.SharedProjectTransport` declaring the 15 slice
53-58 wrappers once with their defaults; both Kotlin hosts
(`ChaquopyVoiceTransport`, reflective `EmbeddedPythonTransport`
in `JumiRuntime`) implement it via `override` reached through
`JumiRuntime.install`, so the caller keeps both-hosts parity
with no compile-time runtime type and no new passthrough.
Channel stays manual QR/code handoff only (signed envelope
shown as selectable copied text) - no sockets, no relay, no new
manifest permission, no new dependency, no Python behaviour
change, and transcript text starts nothing (frozen three-key
wire dict unchanged). Fail-closed through the caller surface:
blank fields pass null/blank for Python to deny
(`no_shared_books`/`no_pairing_book`), no runtime on a build
reports unavailable, and replies render content-free ids/state
with the envelope as the one handoff payload. Sensitive
permissions (`contacts.read`, `photos.read`,
`location.precise`, `private_files.read/write`) still denied by default
with no tool mapping/policy pathway. Carried truths unchanged:
tier names are labels not weights, slot
`filesDir/models/jumi-1.gguf` stays `loaded=False`, EN excluded
(~339MB acceptance still needed), Android/device runtime NOT
PROVEN (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
collisions), snapshot timestamps monotonic not wall-clock
across reboots, snapshot v2 still reads v1, NOT device-verified,
no Pixel step. `THIRD_PARTY_NOTICES.md` byte-identical. Honest
maintenance: scope-header assertions in earlier slice tests
minimally bumped (`54697d0` slice 57 to `97ab4d0` slice 58,
`in slice 58 on` to `in slice 59 on`) for this header move; all
other guards preserved. Guarded by `test_beast_slice59.py`.
**Slice 60 record (2026-12-15):** PEER-FORGET-SYMMETRY slice -
the forget path completed over the same manual QR/code handoff
(signed envelopes), one bounded slice on feat branch
only (main `5b5c83bf4427126755d8756a6f1edcd2cde2b079`
untouched), on top of slice 59
`8e76c011db0dc27746823b15e842f326375b522f`. Baseline
exact-CI-list before this slice: 682 passed / 64 files. One
host operation - bridge `forget_and_export_shared_entry`,
orchestrator `forget_and_export_shared_entry`, Kotlin
`forgetAndExportSharedEntry` on both hosts plus the
SharedProjectsActivity button - forgets ONE registered
PROJECT sync entry locally and returns the signed `forget`
envelope for the peer in the same call, as its author or
(as flow owner) for a peer-authored entry. The envelope body
always carries the AUTHOR-side entry id (translated through
the sender's mirror map on the owner case; per-book ids are
never trusted to coincide) and the receiver addresses only
through its mirror map - a remote id with no mirror row is
`unknown_entry`, never a guess at a local id. Everything
fails closed on the shipped gates (actor, registration,
stored author/scope/project, space-entry exclusion, paired
pairing; denials: `forget_denied`, `foreign_entry`,
`bad_scope`, `unknown_entry`, `no_local_flow`,
`pairing_not_paired`, `no_pairing_book`, `no_shared_books`,
`entry_id_required`, `actor_required`, replay/duplicate per
the slice-58 transport rules). Slice-56 semantics kept
honestly: a revoked grant or revoked flow denies new sync
but forget cleanup still propagates, or revoked peer entries
would be stuck forever. Channel stays manual QR/code
handoff only - no sockets, no relay, no new manifest
permission, no new dependency, and transcript text starts
nothing (frozen three-key wire dict unchanged). Replies stay
content-free ids/state with the envelope as the one handoff
payload. Sensitive permissions (`contacts.read`, `photos.read`,
`location.precise`, `private_files.read/write`) still denied by default
with no tool mapping/policy pathway. Carried truths unchanged:
tier names are labels not weights, slot
`filesDir/models/jumi-1.gguf` stays `loaded=False`, EN excluded
(~339MB acceptance still needed), Android/device runtime NOT
PROVEN (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
collisions), snapshot timestamps monotonic not wall-clock
across reboots, snapshot v2 still reads v1, NOT device-verified,
no Pixel step. `THIRD_PARTY_NOTICES.md` byte-identical. Honest
maintenance: inventory scope-header assertions in earlier slice
tests minimally bumped (`97ab4d0` slice 58 to `8e76c01` slice 59,
`in slice 59 on` to `in slice 60 on`) for this header move; all
other guards preserved. Guarded by `test_beast_slice60.py`.

**Slice 61 record (2026-12-15):** MIDNIGHT-OWNERSHIP-UI slice -
the Copilot-suggested UI/UX + colour direction landed as one
bounded slice on feat branch only (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched), on top of
slice 60 `29dbbb80352b362f9b448f374f13a6545ba5c87c`. Baseline
exact-CI-list before this slice: 697 passed / 65 files. After
this slice: 710 passed / 66 files. Theme tokens are now the
single source in `res/values/colors.xml`/`themes.xml`
(Background `#0B1020`, Surface `#161B2E`, Primary `#0A84FF`,
Accent `#38BDF8`, Success `#22C55E`, Warning `#F59E0B`,
Danger `#EF4444`, Text `#F8FAFC`; 80% neutral / 15% blue / 5%
accent worth, no purple-gradient/neon-everywhere palette, the
old `#1F6FEB` gone from resources and code), applied to the
existing Main, Shared Projects and Notices screens.
`MainActivity` now opens on an outcome-first home (greeting,
"What should we do today?", Today, Projects / Jumi Network /
Memory entries, Your Data, Permissions, Memory) ABOVE the
unchanged voice settings and transcript diagnostics; every
count and text block comes from the new host-only Python
`ui_home_status()` over live `beast_status()` counts, the
owner-scoped personal-memory recall, the declared skill
permissions and the shipped policy table - flat scalars only,
both Kotlin hosts implementing `HomeStatusTransport` /
`UiHomeReply` parity, transcript text never reaching it. The
permission surface is read-only derived text (Read Only /
Read & Write per-call-gate lines, sensitive lines Denied,
reminder_create/send_note Confirm-required; no stored expiry
invented, approval still grants nothing by itself, grant and
revoke stay only through the existing SharedProjects wrappers).
Count and permission lines are content-free; memory lines
show only the configured owner's own entries. Your Data shows
only real counts (stored-on-device basis, personal memory
entries, shared entries, network grants, shared projects)
and "Cloud Usage: 0% (no INTERNET permission in this build)"
- the manifest basis, never example numbers. Memory is
view-only here (owner-only recall lines, count);
Edit/Delete/Export UI buttons are honestly deferred, not
faked. Jumi Network reuses the slice-59 Shared Projects screen
restyled, copied-text signed envelopes only, no QR scan
invented, Private Notes/Personal Memory still denied by
default. The app icon vector is now midnight background +
electric-blue J stroke + cyan connected nodes; no Zozo assets
exist in the repo, so Zozo stays honestly deferred (the
brand-sheet image was reference only - not embedded, cropped
or regenerated as a lookalike). Frozen three-key wire dict
and MODEL_SLOT unchanged, no sockets/relay/permission added.
Sensitive permissions (`contacts.read`, `photos.read`,
`location.precise`, `private_files.read/write`) still denied by default
with no tool mapping/policy pathway. Carried truths unchanged:
tier names are labels not weights, slot
`filesDir/models/jumi-1.gguf` stays `loaded=False`, EN excluded
(~339MB acceptance still needed), Android/device runtime NOT
PROVEN (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
collisions), snapshot timestamps monotonic not wall-clock
across reboots, snapshot v2 still reads v1, NOT device-verified,
no Pixel step. `THIRD_PARTY_NOTICES.md` byte-identical. Honest
maintenance: inventory scope-header assertions in earlier slice
tests minimally bumped (`8e76c01` slice 59 to `29dbbb8` slice 60,
`in slice 60 on` to `in slice 61 on`) for this header move,
and the slice-59 host-declaration assertion was updated
test-only for the added `HomeStatusTransport` interface
(both interfaces now asserted); all other guards preserved. Guarded by `test_beast_slice61.py`.

**Slice 62 record (2026-12-15):** PRIVACY-CONTROL-PLANE slice -
slice 62 added the enforced default-deny PermissionGateway
(`permission_gateway.py`, stdlib only, no new dependency) on
feat branch only (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched), on top of
slice 61 `e1e7f4e4ce5ac17e576f193ae2af2531fc890f26`. Baseline
exact-CI-list before this slice: 710 passed / 66 files. After
this slice: 739 passed / 67 files. Scopes: resources file,
folder, memory, project, microphone, contacts, calendar;
capabilities read, write, execute, share, delete; subjects
local/specific peer/specific shared project; durations once,
session, timed, persistent; status active/expired/revoked
derived at check time. Default deny, unknown/malformed fail
closed and audit as empty string with a reason code only (raw
malformed kind no longer audited by the slice-48 ledger either);
microphone/contacts have no grant pathway; peer/project
personal memory always blocked; peer write/delete/share need a
matching grant plus explicit confirmation; ledger-backed
file/project/calendar peer checks consult the live slice-48
ledger at execution time so revocation is immediate; owner-only
grant/revoke; gateway faults fail closed in wired paths. Every
decision writes a local audit entry with ids/enums/reason codes
only, never private content. Memory: personal/project/shared/
temporary stores stay isolated, scoped recall and `entry_by_id`
are gateway-checked for non-owner requesters, cross-project
isolation holds, temporary TTL expiry purges the actual record,
forget/delete removes the actual row after its gateway check,
personal memory never enters shared implicitly. Wiring is
opt-in host-supplied (orchestrator claimed-tool + confirm-time
recheck, memory legacy/scoped recall/write/forget,
network_flow sync/create/receive/forget, android_bridge
content-free `permission_gateway_status` /
`grant_permission_gateway` / `revoke_permission_grant` host
surfaces; Kotlin parity for the new surfaces deferred with the
frozen UI, UI polish frozen, Zozo deferred). Persistence rides
the shared-books snapshot v2 as an optional gateway section
only when supplied; v1 stays readable; the snapshot is plain
JSON in a host-chosen SQLite file, so no encryption-at-rest is
claimed and true encryption remains a remaining risk. Vertical
proof: peer read-only grant on one project file works,
personal memory blocked, revoke then immediate retry denied,
audit shows grant/check/revoke, restart from SQLite preserves
state. Carried truths unchanged: sensitive permissions still
denied by default with no tool mapping/policy pathway, no
INTERNET/CAMERA manifest permission, no sockets/relay/transport,
tier names labels not weights, slot
`filesDir/models/jumi-1.gguf` stays `loaded=False`, EN ASR
excluded (339 MB acceptance still needed), Android/device
runtime NOT PROVEN, snapshot v2 still reads v1,
`THIRD_PARTY_NOTICES.md` byte-identical, not device-verified,
no Pixel step. Guarded by `test_beast_slice62.py`.

**Slice 63 record (2026-12-15):** ALWAYS-ON-GATEWAY + ENCRYPTION-SEAM
slice - slice 63 wired the slice-62 PermissionGateway always-on in
the shipped bridge/orchestrator configuration (explicit visible
opt-out only: `permission_gateway=False` is reported as
`opt_out=True, installed=False`, never silent), added the Patch D
mirror mode (`attach_to_books=False` for auto-created and bridge
mirror gateways: installed/reported, tool/confirm judging and
ledger-grant mirroring for the permission UI, but never attached
into the books, so legacy ledger-only flows keep working; a
host-supplied or book-adopted attachable gateway keeps full
slice-62 enforcement), the bridge grant mirror with revoke cascade
to the ledger, lazy gateway ensure and empty-gateway owner bind,
owner memory inspect/export/forget bridge surfaces (no edit surface
- the store has no edit API), and Kotlin parity in both hosts with
real MainActivity Allow once/session/timed-300s/Deny/Revoke and
Memory Inspect/Delete-first/Export buttons (Deny creates nothing),
on feat branch only (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched), on top of
slice 62 `d7709f4d77c9bb7624d6ef405bcb9364aff1bb0c`.
Baseline exact-CI-list before this slice: 739 passed / 67 files.
New dependency (CI/CPython seam only, NOT bundled in the APK):
`cryptography==44.0.3` - upstream license Apache-2.0 OR BSD-3-Clause
(dual-licensed as stated upstream; attribution
recorded here) - used lazily from `shared_books.py` only for the
AES-256-GCM snapshot envelope (12-byte random nonce, host-held
32-byte key file created 0600 when a host supplies a key path).
Pinned in CI only (`cryptography==44.0.3` added to the python-test
install step; `test_beast_slice63.py` inserted immediately after
slice62 in the exact-CI list); it is absent from the APK pip
closure / `build.gradle.kts` install list because Chaquopy ships
no Android wheel for it. Encryption state stated plainly: the
seam round-trips, migrates plain v1/v2 snapshots on keyed save,
and fails closed (generic `bad_shared_books_snapshot`) on wrong/
missing key or tamper under CPython/CI; shipped Android hosts pass
NO key path, so on device the gateway is always-on while
snapshot_encrypted=False and the snapshot remains plain JSON in
the host SQLite file - on-device encryption is NOT claimed.
True on-device encryption-at-rest remains a remaining risk until
a Chaquopy Android wheel (or an equivalent on-device keystore
design) exists; test-only fixes in this slice (no shipped guard
weakened): slice57 + slice58 allow the `cryptography` import root
only for `shared_books.py`; slice61 drops the now-backed
memory_delete/memory_export forbidden tokens while keeping
memory_edit and "89" forbidden; slice62 status keys gained
opt_out/snapshot_encrypted. Carried truths unchanged: sensitive
permissions still denied by default with no tool mapping/policy
pathway, no INTERNET/CAMERA manifest permission, no
sockets/relay/transport, tier names labels not weights, slot
`filesDir/models/jumi-1.gguf` stays `loaded=False`, EN ASR
excluded (339 MB acceptance still needed), Android/device runtime
NOT PROVEN, snapshot v2 still reads v1, `THIRD_PARTY_NOTICES.md`
byte-identical (cryptography is not bundled, so no bundled notice
change), not device-verified, no Pixel step (deferred by Rizvi
order to later). Guarded by `test_beast_slice63.py`.


**Slice 64 record (2026-12-15):** LAN/QR TRANSPORT + PHONE ENCRYPTION +
MODEL LOAD HARDENING slice - on top of slice 63
`347b80a572b14c2052c2c8fa2dd51f90f576e345` (parent `d7709f4d77c9bb7624d6ef405bcb9364aff1bb0c`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline exact-CI-list before
this slice: 751 passed / 68 files. New bundled dependencies (all
exact direct-URL pins in build.gradle.kts, pip closure 25 -> 29, full
license texts in THIRD_PARTY_NOTICES.md Appendix 1, assets copy
byte-identical): `cryptography==42.0.8` (Apache-2.0 OR BSD-3-Clause,
Chaquopy android_24 arm64 wheel direct URL, 1090096 bytes, sha256
efca75f2ad2b0e29e2c6994316af98b59fc8f28161065e599a816678f061258e);
`cffi==1.17.1` (MIT, Chaquopy direct URL, 184596 bytes, sha256
87f4d395d14d77f3cbe65a3468904b35214bd68c8c34233bc0fc6422a4c0052b);
`chaquopy-libffi==3.3` (MIT, Chaquopy direct URL, 35618 bytes, sha256
dc60147da7a265a29515b968edf989d37f2fd6bcb7aa946c6a7914c511f79e10; the
wheel LICENSE-BUILDTOOLS GPL file is not shipped runtime code and is
not reproduced); `pycparser==2.22` (BSD-3-Clause, PyPI direct URL,
117552 bytes, sha256
c3702b6d3dd8c7abc1afa565d7e63d53a1d0bd86cdc24edd75470f4de499cfcc).
Platform dependency added: ZXing core 3.5.3
`com.google.zxing:core:3.5.3` (Apache-2.0, Maven Central, 607650-byte
jar sha1 ca1349214a356cd7958651b2d5a0e1f3811a9c4b) for QR
encode/decode; no new Appendix 2 section (canonical Apache-2.0 text
already bundled for AndroidX/Kotlin), platform-table row added.
LAN transport uses CPython stdlib http.server/http.client (PSF-2.0,
already bundled) - `lan_pairing.py` - endpoints POST /v1/invite,
POST /v1/envelope, GET /v1/status; every access still passes
PairingBook HMAC verification then Permission Gateway/ledger
re-checks, personal memory stays blocked, revoke is immediate, audit
metadata-only; plain HTTP on trusted LAN only (envelope text visible
on LAN, integrity from pairing HMAC). Cloud relay NOT built (needs
account/server commitments outside local-first; exact blocker
reported). Encryption: both Kotlin hosts pass the app-private key
file `jumi-shared-books.key` (0600) as 6th configure_storage arg;
bridge probes `_aes_gcm_available()` and degrades to plain honestly
(`snapshot_encrypted=False`) if the wheel cannot load; plain v1/v2
still read/migrate, wrong key fails closed; measured ELF caveat -
cryptography `_rust.so` LOAD align 0x1000, so the 16KB-page claim no
longer extends to the APK (CI CPython pin stays `cryptography==44.0.3`).
English ASR recheck stays gated: sherpa-onnx release small.en fp32
tarball 635693775 bytes compressed, distil-small.en 453710017,
tiny.en 118071777 / base.en 208576005 rejected on accuracy, int8
358.1 MB source still license-unverified at origin; Bangla/wake-word
untouched. Real Jumi^2 slot stays empty `loaded=False`; load path
hardened opt-in only (expected_size_bytes/expected_sha256/
require_gguf_header, empty always fails), MODEL_SLOT unchanged.
Test-only fixes in this slice (no shipped guard weakened):
slice6/slice7/slice8/slice40 counts 25 -> 29 with the new pin dicts;
slice63 host/gradle/manifest assertions repointed to the shipped
wheel, key path and INTERNET/CAMERA; NOTICES_BYTES/SHA256 constants in
slice15-63 tests repointed (324932 bytes,
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106).
Carried truths unchanged: gateway always-on (Patch D mirror),
sensitive permissions denied by default, frozen three-key wire,
snapshot v2 reads v1, Android/device runtime NOT PROVEN (Pixel
deferred by Rizvi order, no Pixel step requested), Zozo deferred.
Guarded by `test_beast_slice64.py`.


Test-only allowances in this slice (no shipped guard weakened): the
slice57/58/59/60/61 manifest guards now treat INTERNET (LAN) and CAMERA
(QR) as deliberate slice-64 permissions, and the slice57/58 stdlib
import guards also allow the android_bridge `cryptography` probe
import beside shared_books. One shipped one-line fix: bridge
`_lan_result` now defaults `reason` to `ok` when an ok LAN reply
carries no reason key (the /v1/status shape).


**Slice 65 record (2026-12-15):** TOUCH-FEEL + JUMI NETWORK SURFACE
slice - on top of slice 64 `9e3e9b604c9dc2b3c48dd20468f4daaec801e3c4` (parent `b81a4d32bd183da43e7de357b9c1a2ed000d4df6`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079`
untouched). Baseline exact-CI-list before this slice: 761 passed /
69 files. No new bundled dependencies: the slice adds only
first-party Kotlin (`TouchFeel.kt`), a bridge timeline over the
existing audit books, strings and tests, so THIRD_PARTY_NOTICES.md
is byte-identical (324932 bytes,
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106,
root == bundled asset). Residuals rechecked and unchanged:
English ASR gated at 635693775 bytes compressed (licensed sherpa
small.en fp32 tarball; int8 source license-unverified; Bangla /
wake-word untouched); Cloud relay NOT built (in-repo relay would
still need account/server deployment outside the local-first
order - exact blocker reported, no live relay claimed); real
Jumi^2 slot stays empty `loaded=False` with MODEL_SLOT and the
frozen three-key wire unchanged; Zozo deferred (no approved
in-repo asset). Carried truths unchanged: gateway always-on by
default (Patch D mirror), personal memory blocked for peers,
immediate revoke, metadata-only audit and timeline, snapshot v2
reads v1, Midnight Ownership tokens, slice-63 real buttons working.
Guarded by `test_beast_slice65.py` (inserted after slice64 in the
exact-CI list).


**Slice 66 record (2026-12-15):** PURE-BLACK CHAT-FIRST INTERFACE
slice - on top of slice 65 `9e48d29f8ffe1e6deec1946669bceb8117357ed1` (parent `9e3e9b604c9dc2b3c48dd20468f4daaec801e3c4`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079`
untouched). Baseline exact-CI-list before this slice: 770 passed / 70 files. No new bundled dependencies: the slice adds only first-party Kotlin/resources/tests/docs, so THIRD_PARTY_NOTICES.md
is byte-identical (324932 bytes,
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106,
root == bundled asset). Interface: pure-black tokens replace the
rejected blue combination in both Kotlin hosts; a Grok-clean
chat-first MainActivity (minimal header, bubbles, Today /
Permissions / Memory / Jumi Network cards, pinned pill composer
with + voice entry and Send, real bridge handle/confirm/decline
including a NeedsApproval Confirm/Deny card) sits above the
unchanged slice-61/63 panel in one scroll; SharedProjectsActivity
uses raised-surface cards. Reference UIs were inspiration only -
no copied logos, assets, code or proprietary text; Jumi keeps its
own minimal J mark. Residuals rechecked and unchanged: English
ASR gated at 635693775 bytes compressed; Cloud relay NOT built
(LAN+QR+manual only, no live relay claimed); real Jumi^2 slot
stays empty `loaded=False` with MODEL_SLOT and the frozen
three-key wire unchanged; Zozo deferred (no approved in-repo
asset). Carried truths unchanged: gateway always-on by default,
personal memory blocked for peers, immediate revoke,
metadata-only audit and timeline, snapshot v2 reads v1,
TouchFeel >=48dp with instant pressed feedback. Guarded by
`test_beast_slice66.py` (inserted after slice65 in the exact-CI list).
Logo refinement: the owner-selected right-box winking Zozo crop
(204x221 `jumi_logo.png`) ships as the small UI logo/avatar only;
Zozo deferred otherwise, no lookalike or other asset added.


**Slice 67 record (2026-12-16):** PURE-BLACK CHAT-FIRST INTERFACE
slice - on top of slice 66 `e6f4b0210aef4596d23f79429218a203d62dc1ad` (main `5b5c83bf4427126755d8756a6f1edcd2cde2b079`
untouched). Baseline exact-CI-list before this slice: 780 passed / 71 files. No new bundled dependencies: the slice adds only first-party Kotlin/Python-template/resources/tests/docs, so THIRD_PARTY_NOTICES.md
is byte-identical (324932 bytes,
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106,
root == bundled asset). Working chat: HH:mm bubble times, toggleable
reactions plus bounded Jumi-initiated reactions, working indicator
tied to the real bridge handle, reply/quote, copy, two-step
local-view delete that cannot consume a pending approval,
reduced-motion auto-scroll, an in-chat Home section over existing
surfaces, and a details surface (Goals/Widgets/Chat theme/Chats,
Media|Files|Links over real session entries only) patterned on
hark.com/using-hark functional behaviour and the owner pics
A1648304/A1648305 as inspiration only - no copied code, assets or
text, and no fake search, themes, chats, sync or proactive engine.
Casual tone lives only in `tone.py` template lines; safety and
permission lines stay plain. Residuals rechecked and unchanged:
English ASR gated at 635693775 bytes compressed; Cloud relay NOT built
(LAN+QR+manual only, no live relay claimed); real Jumi^2 slot
stays empty `loaded=False` with MODEL_SLOT and the frozen
three-key wire unchanged; Zozo deferred beyond the logo crop.
Carried truths unchanged: gateway always-on by default,
personal memory blocked for peers, immediate revoke,
metadata-only audit and timeline, snapshot v2 reads v1,
TouchFeel >=48dp with instant pressed feedback. Guarded by
`test_beast_slice67.py` (inserted after slice66 in the exact-CI list).
Logo recrop: just inside the brand-sheet box border (176x194,
56902 bytes, sha256
`eb749efa26b22bd18e0de1d4951d791fd98a8b5795233e11d8378191d0e9cfcd`,
`jumi_logo.png`); hoodie/headphone dress visible in the crop, no
invented body or lookalike.


Addition 5 (same slice, Wabi-pattern audit sweep): local chat search
over this session's bubbles only is now real in the details surface
(`showDetailsSearch` over `chatSessionEntries`, honest empty/no-match
states); the complete React/Reply/Copy/Delete long-press menu was
verified already present. Composer attach and bubble pinning were
evaluated and omitted (no backed picker/media store or pin store
exists; nothing was faked). Cloud sync, connectors, payments,
generation, browser/computer use, multi-topic stores, unsend-edit/
forward and proactive notifications remain omitted-unbacked, and no
Wabi knowledge entered the Jumi^2 slot (`loaded=False` unchanged).


**Slice 68 record (2026-12-16):** TRUST-FIRST UI PASS - on top of
slice 67 `7765d50b85afaa15226ec61e6d2af94356df6db4` (main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline
exact-CI-list before this slice: 790 passed / 72 files. No new
bundled dependencies: first-party Kotlin/Python-template/resources/
tests/docs only, so THIRD_PARTY_NOTICES.md is byte-identical
(324932 bytes, sha256
`b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106`,
root == bundled asset). Semantic Midnight Ownership tokens locked
(background `#FF050507`, purple `#8B5CF6` brand/network, cyan
`#22D3EE` local processing, green `#34D399` safe/completed, amber
`#FBBF24` attention, red `#FB7185` denied/revoked). Home: greeting
plus "Your Jumi is ready." / "Private. Local. Yours.", first row
Today / Privacy / Network, Memory second row. Permission card:
exact action/resource/read-write scope/purpose/duration via
non-consuming peek, "Save result to" as its own section, scoped
buttons Allow once / Allow for session / Deny. Session reuse is
reads-only: a routine read inside its exact granted scope proceeds
without a fresh prompt (receipt/audit still recorded), while
consequential scopes are refused a session allow with
`consequential_prompt_required` and prompt exactly once; pending
items with an identical exact scope show one grouped count and
confirming one never widens to the others. Privacy Pulse shows real
gateway state only (no invented KB/counts); Permission Receipt
renders only from the live receipt; details gain Privacy &
ownership and Jumi Network sections; Shared Projects Access Ring
lists live grants with Revoke. Specialist multi-agent roster stays
honestly unbacked in this slice (label-only routing over the one
gated executor; no roster store or selection UI faked). Residuals:
English ASR gated at 635693775 bytes; Cloud relay NOT built
(LAN+QR+manual only); real Jumi^2 slot `loaded=False`; Zozo main-
Jumi companion only. Not a device claim: wiring proven in tests
and CI only. Guarded by `test_beast_slice68.py` (inserted after
slice67 in the exact-CI list).


**Slice 97 record (2026-12-17, adapted):** HERMES `cache_bounds`
INTEGRATION (MIT) + DESIGN DOCS - on top of slice 96
`2aca17c75566dda3ea296ba2d2b3b3c2dc3a5d06` (parent `bc9a1f83e149efb0e277056bd6d6757afc18e9e5`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched).
Baseline exact-CI-list before this slice: 1109 passed / 101 files.
New notice entry: Hermes Agent `agent/cache_bounds.py` at pinned
`8638d83597e89a1f14c18b5059e7dafa42a9cc1b`, MIT (Copyright (c) 2025
Nous Research; fork notice is OAuth-client only, not this module);
`drop_expired`/`evict_oldest`/`publish_lru` copied verbatim into
`jumi_runtime/bounded_cache.py` (stdlib only, no new dependency;
`live_loop_table` not copied). THIRD_PARTY_NOTICES.md is now
344015 bytes, sha256 `30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682`, root == bundled asset
(Appendix 5, Slice 99; superseding the Slice 97 state of 327308 bytes /
`07ce95f8cdc747a2f200a3fa84b98fe399051c8ba6f9fdb8b9edc70638e50f48`, Appendix 4). Historical slice 64-68 records above retain
their then-current 324932-byte / `b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106` evidence; only this
record states the current size/hash. The NOTICES_BYTES/SHA256
constants in slice15-96 tests are repointed to the current notices
(expected: they assert the current file bytes). Wiring status:
`bounded_cache` is UNWIRED - no runtime caller, no bridge caller and
no Kotlin caller; test-only use today; NOT functioning in the shipped
app flow. Goose/OpenClaw remain pattern-only (phone-fit rejected from
code). Secure box/Keystore: blocked-on-owner-decision (design in
`docs/SECURE_BOX_KEYSTORE_DESIGN.md`, three decisions OPEN,
`no_secure_custody`). Multi-agent: pattern-only, file/photo/browser
stay `tool_unmapped`. Learning: pattern-only, `background_daily`
stays `owner_approval_required` / `scheduler_not_shipped`. Pairing:
blocked-on-owner-decision (options only, no relay built;
`plain_handoff`, `encrypted=False`, `e2e=0`). No device/Pixel/
two-phone claim. Guarded by `test_beast_slice97.py` (inserted after
slice96 in the exact-CI list).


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
repo-root file by test. That closes the screen itself and both halves of this section: since
slice 7, the full license text(s) of all 22 pinned pip packages are
bundled in the APK (appendix to `THIRD_PARTY_NOTICES.md`, collected
2026-12-14 from the exact pinned PyPI wheels, SHA-256 verified against
PyPI digests; see the section 4 slice-7 record), including the one
wheel-shipped `NOTICE` file (`requests`); and since slice 8, the full license texts of the four platform components are bundled too
(Appendix 2 to `THIRD_PARTY_NOTICES.md`; see the section 4 slice-8
record). since slice 9, the ASR/KWS model-asset record is in Appendix 3:
the Bangla ASR (CC-BY-SA-4.0) and KWS zh-en (Apache-2.0) license texts
are bundled, and the assets themselves are fetched at build time by
`scripts/fetch_deps.sh` (since slice 11, 2026-12-14: full debug APK
and lite APK both contain Bangla + KWS only; `fetch_deps.sh` no longer
fetches the English asset - see the section 4 slice-11 record). The
English whisper-small.en gate is enforced by that exclusion: the
asset, recorded as an unverified exception, must not ship in a public
APK until its license is resolved at its exact download source. Tests guard both
halves: `test_beast_slice4.py` checks every pip `install(...)` entry in
`build.gradle.kts` is named in `THIRD_PARTY_NOTICES.md`,
`test_beast_slice5.py` checks the bundled copy is identical and the
activity/manifest/MainActivity wiring exists,
`test_beast_slice6.py` checks every entry is pinned to the recorded
version and the build comment count is true,
`test_beast_slice7.py` checks every pinned pip package has a full-text
section in the bundled notices (or a recorded exception - currently
none), and `test_beast_slice8.py` checks every platform component has
a full-text section in Appendix 2 (or a recorded exception - currently
none) and that the wording matches slice-8 reality, and
`test_beast_slice9.py` checks every ASR/KWS asset in
`scripts/fetch_deps.sh` is enumerated with its exact source,
destination and license identifier or explicit exception, that no
model file is tracked in git, that notices/inventory wording matches
the verified APK inclusion status with no bundled claim for the
English exception, and that the frozen wire and empty slot are
unchanged. Since slice 10, `test_beast_slice10.py` additionally checks
that `docs/OPEN_SOURCE_REUSE_AUDIT.md` pins Hermes Agent, OpenClaw and
Goose to exact full SHAs with their licenses and verdicts matching this
section's slice-10 record, that no code from those three projects is
vendored in this repo, and that the frozen wire and empty slot are
unchanged by the audit. Since slice 11, `test_beast_slice11.py`
additionally checks that `fetch_deps.sh` and `ASSET_SHA256SUMS.txt`
carry no English fetch, that no workflow/Gradle step re-adds the
English assets, that the notices state the excluded-from-builds gate
with the Bangla/KWS texts and the pip (22) and platform (4) appendices
intact, that no model file is tracked, and that the frozen wire and
empty slot are unchanged. Since slice 13, `test_beast_slice13.py`
additionally checks that `docs/OPEN_SOURCE_REUSE_AUDIT.md` pins Hermes
main HEAD at the fresh full SHA with the `NOASSERTION` caveat, records
the `skills/` structure counts (388 entries / 300 blobs / 43 SKILL.md)
and the format schema, compares field-by-field against
`jumi_runtime/skills.py` with the recorded verdicts, that no Hermes
skill content/code is vendored in this repo (no copied `skills/`
library paths, no `SKILL.md`, no `index-cache`), that the slice-12
`approval/` verdicts are unchanged, and that the frozen wire and
empty slot are unchanged by the audit. Since slice 14,
`test_beast_slice14.py` additionally checks that `skills.py` carries
the declarative `instructions`/`tags` fields with `examples` now
emitted by `as_dict()` (redacted like `description`), that register
validation and the `MAX_SKILLS` cap are unchanged and metadata
cannot widen a skill's tools, that enable/disable preserve the new
fields, that no loader/shell/network code entered `skills.py` (AST
guards; the `contracts.py` registry Protocol surface is unchanged),
that both docs' slice-14 records match (Hermes pattern pin + the
`NOASSERTION` caveat, no Hermes content/code vendored, smolagents
1.23.0 still the only library actually reused), and that the frozen
wire and empty slot are unchanged by the adaptation. Since slice 15,
`test_beast_slice15.py` additionally checks that this audit-only slice left
the English exclusion intact (no EN fetch in `fetch_deps.sh`, the 9-entry
manifest, and `THIRD_PARTY_NOTICES.md` unchanged by SHA-256), that the audit
doc's slice-15 section records the pinned upstream MIT weights evidence and
the sherpa `v1.12.14` conversion path with the GO-WITH-CONDITIONS
recommendation, that no model file is tracked, and that the frozen wire and
empty slot are unchanged. Since slice 16,
`test_beast_slice16.py` additionally checks that this audit-only slice left
the model slot honestly empty (loaded=False, no runner/weights), that the
audit doc's slice-16 section records the pinned llama.cpp/sherpa-onnx/
ONNX Runtime GenAI/MediaPipe evidence with the GO-WITH-CONDITIONS
recommendation, that no runner binary or model file is tracked and no
native runner dependency entered the Gradle/Chaquopy/fetch configuration,
and that the frozen wire and empty slot are unchanged. Since slice 17,
`test_beast_slice17.py` additionally checks that `loaded` requires a
runner, a valid manifest and a present model file together (missing
file => not loaded / `not_loaded` / empty answer with the runner never
called, present temp file => loaded answer-only with tools ignored, no
runner or invalid manifest still not loaded), that `file_present()`
semantics and the manifest schema are unchanged, that both docs'
slice-17 records match (shipped slot still empty, no runner/weights,
still only smolagents 1.23.0 actually reused as a library, llama.cpp
still rank-1 GO-WITH-CONDITIONS for a later explicit slice only), and
that the frozen wire, the slice-11 EN exclusion and the notices
SHA-256 are unchanged. Since slice 18,
`test_beast_slice18.py` additionally checks that this audit-only slice
closed the MediaPipe loose end without integrating anything (audit
doc's slice-18 section records the re-verified pin with no delta,
the Apache-2.0 license, the deprecated/LiteRT-LM surface, the
tflite + SentencePiece model format and PromptTemplates, and the
NO-GO verdict below llama.cpp rank 1 / ONNX Runtime GenAI rank 2),
that slice-17 loaded semantics, the frozen wire, the slice-11 EN
exclusion and the notices SHA-256 are unchanged, and that no
MediaPipe dependency or token (.task/.litertlm/native runner
library) entered the Gradle, fetch, workflow or runtime surfaces
and no model/runner binary is tracked.
Since slice 19,
`test_beast_slice19.py` additionally checks that this audit-only slice
closed the LiteRT-LM successor audit at pin
`61c2248d536c4f7519490df43dae367baf0c38ef` (Apache-2.0, .litertlm
format, automaticToolCalling=false gate condition, documented Maven
AAR coordinate, GO-WITH-CONDITIONS verdict ranked 2 below llama.cpp
rank 1) without integrating or downloading anything, that slice-17
loaded semantics, the frozen wire, the slice-11 EN exclusion and
the notices SHA-256 are unchanged, and that no LiteRT-LM/MediaPipe
dependency or token (litertlm/litertlm_jni/.litertlm) entered the
Gradle, fetch, workflow or runtime surfaces and no model/runner
binary is tracked.
Since slice 20,
`test_beast_slice20.py` additionally checks that this audit-only slice
closed the ONNX Runtime GenAI metadata-level candidate at pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` (exactly the slice-16 pin,
MIT, ONNX model-directory format with genai_config.json, evidenced
telemetry-off build plus GenAI.setTelemetry(false), no cancel/timeout
API in the Java layer, GO-WITH-CONDITIONS confirmed for the
ONNX-only track and demoted to rank 3 below llama.cpp rank 1 /
LiteRT-LM rank 2) without integrating or downloading anything, that
slice-17 loaded semantics, the frozen wire, the slice-11 EN
exclusion and the notices SHA-256 are unchanged, and that no ONNX
Runtime GenAI dependency or token entered the Gradle, fetch,
workflow or runtime surfaces and no model/runner binary is tracked.
Since slice 21,
`test_beast_slice21.py` additionally checks that this audit-only slice
deepened the llama.cpp Android route at pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (exactly the slice-16 pin,
MIT, arm64-v8a KleidiAI/OpenMP CMake route, GGUF path loading,
temperature-only exposed sampler, between-token cancel with no
native timeout, GGUF-internal template evidence, rank-1
GO-WITH-CONDITIONS confirmed at file level) without integrating
or downloading anything, that slice-17 loaded semantics, the
frozen wire, the slice-11 EN exclusion and the notices SHA-256
are unchanged, and that no llama.cpp dependency or token
(GGML_/KLEIDIAI/ai_chat/InferenceEngine) entered the Gradle,
fetch, workflow or runtime surfaces and no model/runner binary
is tracked.
Since slice 22,
`test_beast_slice22.py` additionally checks that this audit-only slice
deepened the llama.cpp native boundary at pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (exactly the slice-16 pin,
MIT, llama.h ggml_abort_callback CPU-only header evidence with
llama_process DECODE replacing deprecated llama_decode, sampler
defaults top_k = 40 / top_p = 0.95 / min_p = 0.05 / temp = 0.80
silently inherited by the example bridge correction,
GGUF-internal chat template via llama_model_chat_template with
CHATML fallback, llama-common compiling download.cpp/hf-cache.cpp/
http.h with cpp-httplib PRIVATE, 7 Android armv backend variants,
KleidiAI v1.32.0 FetchContent, rank-1 GO-WITH-CONDITIONS confirmed
at native-boundary level) without integrating or downloading
anything, that slice-17 loaded semantics, the frozen wire, the
slice-11 EN exclusion and the notices SHA-256 are unchanged, and
that no llama.cpp dependency or token (GGML_/KLEIDIAI/ai_chat/
InferenceEngine) entered the Gradle, fetch, workflow or runtime
surfaces and no model/runner binary is tracked.

Since slice 23, `test_beast_slice23.py` additionally checks that this audit-only slice
closed the slice-22 KleidiAI + trim conditions at pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (KleidiAI FetchContent v1.32.0 exact URL/MD5,
ARM-software/kleidiai mirror provenance, both LICENSES texts with the BSD template
caveat, tarball NOT downloaded, GGML_CPU_KLEIDIAI OFF fallback; llama-common
download.cpp/hf-cache.cpp/http.h compiled-in surface with arg.cpp/preset.cpp callers
bounded by read + code search and the trim list recorded; rank-1 GO-WITH-CONDITIONS
remains) without integrating or downloading anything, that slice-17 loaded semantics,
the frozen wire, the slice-11 EN exclusion and the notices SHA-256 are unchanged, and
that no llama.cpp/KleidiAI dependency or token entered the Gradle, fetch, workflow or
runtime surfaces and no model/runner binary is tracked.

Since slice 24, `test_beast_slice24.py` additionally checks that this audit-only slice
traced the ggml abort callback at pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` from llama.h through llama-context and the
CPU backend into the per-node ith==0 poll in ggml-cpu.c (return 2 = aborted, ubatch
positions rolled back, setters plain stores with a cplan snapshot, condition (a)
timeout/abort must be proven in the later integration slice else no-go) and resolved
file-lock.cpp as going with the slice-23 download trim (evidenced callers only in
download.cpp/hf-cache.cpp/server-service; rank-1 GO-WITH-CONDITIONS remains) without
integrating or downloading anything, that slice-17 loaded semantics, the frozen wire,
the slice-11 EN exclusion and the notices SHA-256 are unchanged, and that no
llama.cpp dependency or token entered the Gradle, fetch, workflow or runtime
surfaces and no model/runner binary is tracked.

Since slice 25, `test_beast_slice25.py` additionally checks that this audit-only slice
evidenced sherpa-onnx + llama.cpp coexistence obligations at the established pins
(sherpa tag v1.12.14 still `26aa2fa93210376a89de3a65a1a4dd320c37f5e9` delta none;
llama pin `261cd49cda06bcecb74380acc9c6565a22fd0a79` unchanged with the fresh-HEAD
delta `5e2a182d83913362371493031fe8f3a0c3aa1d82` noted; evidenced .so names
libsherpa-onnx-jni.so/libonnxruntime.so vs libai-chat.so/libllama.so/
libllama-common.so/libggml.so/libggml-base.so/libggml-cpu- variants with no overlap
claimed beyond the evidenced names and Chaquopy packaged names unproven; sherpa
-Wl,-z,max-page-size=16384 evidenced; llama GGML_OPENMP ON arm64-v8a evidenced with
sherpa-side OpenMP owed as a later-build DT_NEEDED check; ABI matrix lite arm64-v8a vs
full armeabi-v7a vs llama FATAL_ERROR elsewhere; sequential-thread proof and llama .so
delta vs lite baseline 93337858 bytes owed; rank-1 GO-WITH-CONDITIONS remains) without
integrating, building or downloading anything, that slice-17 loaded semantics, the
frozen wire, the slice-11 EN exclusion and the notices SHA-256 are unchanged, and that
no llama.cpp dependency or token entered the Gradle, fetch, workflow or runtime
surfaces and no model/runner binary is tracked.


Since slice 26, `test_beast_slice26.py` additionally checks that this audit-only slice
evidenced Chaquopy packaged-.so names at the exact pinned plugin 16.0.0 (chaquo/chaquopy
tag 16.0.0 = 8f02c3d6e1a68c8b960e31908e6a5e65e971180d, LICENSE.txt MIT blob
d1d406923181acdce84d3d98939ad30d5e3865fa 1076B; libpython3.11.so, libchaquopy_java.so,
libcrypto_chaquopy.so/libcrypto_python.so, libssl_chaquopy.so/libssl_python.so,
libsqlite3_chaquopy.so/libsqlite3_python.so per ABI with no evidenced overlap vs
libsherpa-onnx-jni.so/libonnxruntime.so or the llama/ggml set; chaquopy.so and stdlib
lib-dynload in assets bootstrap-native/stdlib- zips, pip .so inside requirements- asset
zips; supportedAbis for Python 3.11 includes armeabi-v7a; max-page-size=16384 and
ANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON for Chaquopy's own libs), narrowed sherpa OpenMP
to the external prebuilt libonnxruntime.so 1.17.1 binary check (sherpa tag v1.12.14 still
26aa2fa93210376a89de3a65a1a4dd320c37f5e9 delta none, zero OpenMP hits in sherpa build
files read, internal linkage unproven either way), prepared the armeabi-v7a option
matrix without implementing any decision or flavor change (Pixel 6 arm64, lite path
unaffected), kept llama pin 261cd49cda06bcecb74380acc9c6565a22fd0a79 unchanged with the
fresh-HEAD delta 5e2a182d83913362371493031fe8f3a0c3aa1d82 noted, and left APK delta vs
lite baseline 93337893 bytes owed (rank-1 GO-WITH-CONDITIONS remains, coexistence NOT
proven) without integrating, building or downloading anything, that slice-17 loaded
semantics, the frozen wire, the slice-11 EN exclusion and the notices SHA-256 are
unchanged, and that no Chaquopy/sherpa/llama .so token entered the Gradle, fetch,
workflow or runtime surfaces and no model/runner binary is tracked.


Since slice 27, `test_beast_slice27.py` additionally checks that this audit-only slice
assessed the llama.cpp pin-vs-fresh-HEAD delta at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` without moving the pin (KEEP-PIN verdict;
fresh HEAD `5e2a182d83913362371493031fe8f3a0c3aa1d82` recorded as delta only, never
float HEAD, never the audit target; LICENSE MIT blob
`e7dca554bcb802f98408383a864404e3aa4eacca` 1078B identical at pin and HEAD; compare API
ahead_by 3 / behind_by 0 / total_commits 3 / files 5, all OpenCL backend files
ggml-opencl.cpp/gemv_noshuffle_q4_k_f32.cl/quant_a_q8_1.cl/ops.h/mul_mat_adreno.cpp;
recursive-tree blob diff 5675 entries both sides truncated false with zero
Jumi-relevant changed paths including all 98 examples/llama.android/ files and the
llama.h/ggml-cpu abort-poll, common sampling/chat/download/http/file-lock, backend-DL
and KleidiAI CMake blobs identical, so abort/timeout, sampling top_k = 40 silently
inherited, chat-template condition b, armeabi FATAL_ERROR still present, slice-21
unclamped ctx bug still present, trim surface and licenses unchanged, no slice 21-26
condition invalidated; rankings intact, coexistence still NOT proven, APK delta vs
lite baseline 93337922 bytes owed) without integrating, building, cloning or
downloading anything beyond small API texts, that slice-17 loaded semantics, the
frozen wire, the slice-11 EN exclusion and the notices SHA-256 are unchanged, and that
no llama.cpp/OpenCL dependency or token entered the Gradle, fetch, workflow or runtime
surfaces and no model/runner binary is tracked.

Since slice 28, `test_beast_slice28.py` additionally checks that this audit-only slice
traced the sherpa pin download of the prebuilt onnxruntime 1.17.1 (`onnxruntime_version=1.17.1`
in both Android scripts at pin `26aa2fa93210376a89de3a65a1a4dd320c37f5e9`, URL
csukuangfj/onnxruntime-libs v1.17.1) to csukuangfj/onnxruntime-libs tag v1.17.1 commit
`067e50a187992178764cf66faa38b79bdb92c71b` (tree 8 entries truncated false: README 225B +
5 workflows, NO LICENSE file, NO committed .so, release-asset zip 25166852B metadata only
NOT downloaded; OpenMP tokens zero in all 5 workflows; no Android recipe at the tag, chain
ends at the missing Android build recipe hop) and one upstream hop to microsoft/onnxruntime
v1.17.1 commit `8f5c79cb63f09ef1302e85081093a3fe4da1bc7d` LICENSE MIT blob
`48bc6bb4996ac924359e8e28b9ae88970e5ed3fc` 1073B (build.py 125965B zero openmp hits no
--use_openmp arg; root CMake no onnxruntime_USE_OPENMP option, DNNL_OPENMP/TVM hits only;
threadpool option onnxruntime_USE_LOCK_FREE_QUEUE OFF; MLAS via ORT threadpool) without
overstating source-level OpenMP wording to binary-proven (readelf/nm owed regardless), that
sherpa session.cc sets BOTH SetIntraOpNumThreads and SetInterOpNumThreads to the caller
num_threads (Jumi ASR 2, KWS 1, code-evidenced only), that the prebuilt MIT attribution gap
in notices/inventory is recorded as a later obligation with THIRD_PARTY_NOTICES.md untouched,
that rankings + KEEP-PIN (llama pin `261cd49cda06bcecb74380acc9c6565a22fd0a79` NOT moved,
fresh HEAD delta only NEVER float HEAD) and coexistence NOT proven are intact, APK delta vs
lite baseline 93337881 bytes owed, and that slice-17 loaded semantics, the frozen wire, the
slice-11 EN exclusion and the notices SHA-256 are unchanged, and that no onnxruntime-libs
dependency or token entered the Gradle, fetch, workflow or runtime surfaces and no
model/runner binary is tracked.

Since slice 29, `test_beast_slice29.py` additionally checks that the
bundled notices carry the verbatim upstream ONNX Runtime v1.17.1 MIT
text (commit `8f5c79cb63f09ef1302e85081093a3fe4da1bc7d`, LICENSE blob `48bc6bb4996ac924359e8e28b9ae88970e5ed3fc`, 1073 bytes, SHA-256
`2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c`) in BOTH root and asset with root==asset at the new
recorded size/hash (271097 bytes, SHA-256 `ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`),
that the sherpa-onnx Apache-2.0 text remains present and distinct, that
the entry does not claim csukuangfj/onnxruntime-libs is MIT-licensed as
a repo (no LICENSE/Android recipe at tag v1.17.1, binary-internal
provenance still unproven, readelf/nm owed), that rankings + KEEP-PIN
(llama pin `261cd49cda06bcecb74380acc9c6565a22fd0a79` NOT moved, NEVER float HEAD) and coexistence
NOT proven are intact, and that slice-17 loaded semantics, the frozen
wire, slice-24 abort wording, and the slice-11 EN exclusion + 9-entry
`ASSET_SHA256SUMS.txt` are unchanged, and that no
onnxruntime-libs/libonnxruntime dependency or token entered the
Gradle, fetch, workflow or runtime surfaces and no model/runner
binary is tracked.



Since slice 30, `test_beast_slice30.py` additionally checks that this audit-only slice
assessed the LiteRT-LM pin-vs-fresh-HEAD delta at exact pin
`61c2248d536c4f7519490df43dae367baf0c38ef` without moving the pin (KEEP-PIN verdict;
fresh HEAD `4491d04ab93a83543d997944540b3a8f503eb712` recorded as delta only, never
float HEAD, never the audit target; LICENSE Apache-2.0 blob
`261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64` 11357B identical at pin and HEAD; compare API
ahead_by 3 / behind_by 0 / total_commits 3 / files 50, the 3 commits being the
FST/GemmaModelConstraintProvider purge and the --experimental_gpu_kernel_batch_size CLI
flag; recursive-tree blob diff pin 2445 entries / HEAD 2424 entries truncated false both,
17 removed blobs + 33 modified blobs = 50 blob paths, with all 22 Kotlin files, LICENSE,
getting_started.md, dependency_maven_integration.md and the Kotlin/JNI BUILD blobs
identical, so automaticToolCalling still defaults true (force false + empty tools), still
no Kotlin timeout API evidenced (wrapper timeout via cancelProcess), Maven coordinate
com.google.ai.edge.litertlm:litertlm-android unchanged (pin exact, never latest.release),
.litertlm + chatTemplate and SamplerConfig bounds unchanged, Kotlin network/telemetry
greps carried by blob identity with native bodies NOT read; rankings intact, coexistence
still NOT proven, APK delta vs lite baseline 93339862 bytes owed) without integrating,
cloning or downloading anything beyond small API texts, that slice-17 loaded semantics, the
frozen wire, the slice-11 EN exclusion and the notices SHA-256 are unchanged, and that
no LiteRT-LM dependency or token entered the Gradle, fetch, workflow or runtime surfaces
and no model/runner binary is tracked.

Since slice 31, `test_beast_slice31.py` additionally checks that this audit-only slice
assessed the ONNX Runtime GenAI pin-vs-fresh-HEAD delta at exact pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` without moving the pin (KEEP-PIN verdict;
fresh HEAD is exactly the pin, never float HEAD; LICENSE MIT blob
`9e841e7a26e4eb057b24511e7b92d42b257a80e5` 1141 bytes identical at pin and HEAD;
VERSION_INFO blob `10b5067180b8adb297628032ffb17d11a7b6bd4a` 10 bytes `0.20.0-dev`;
compare API status identical, ahead_by 0 / behind_by 0 / total_commits 0 / files 0;
recursive-tree blob diff pin 1968 entries / HEAD 1968 entries, truncated false both,
0 only-pin blobs, 0 only-HEAD blobs, 0 changed blobs, with LICENSE, Model.java,
Config.java, GeneratorParams.java, Generator.java, Tokenizer.java, GenAI.java,
SimpleGenAI.java, TelemetryInitializer.java, both AndroidManifest.xml blobs,
AndroidBuild.md, build-android.gradle and build_aar_package.py blobs identical, so
still no cancel/abort/timeout API in the Java layer, still no grammar/tool-execution
API beyond token-id getters, telemetry-off route unchanged (--no_telemetry plus
GenAI.setTelemetry(false)), packaging still self-built AAR only evidenced, genai_config
count 56 each side, max_length behaviour unchanged; rankings intact, coexistence
still NOT proven, APK delta vs lite baseline 93339965 bytes owed) without integrating,
cloning or downloading anything beyond small API texts, that slice-17 loaded semantics,
the frozen wire, the slice-11 EN exclusion and the notices SHA-256 are unchanged, and that
no ONNX Runtime GenAI dependency or token entered the Gradle, fetch, workflow or runtime
surfaces and no model/runner binary is tracked.


Since slice 32, `test_beast_slice32.py` additionally checks that this audit-only slice
assessed the sherpa-onnx pin-vs-fresh-HEAD delta at exact pin tag `v1.12.14` =
`26aa2fa93210376a89de3a65a1a4dd320c37f5e9` without moving the pin
(NEW-PIN-CANDIDATE-NEEDS-REAUDIT verdict; NEVER float HEAD; LICENSE Apache-2.0 blob
`d645695673349e3947e8e5ae42332d0ac3164cd7` 11358 bytes identical at pin and HEAD;
fresh HEAD `bac966d783e45b7661235bae406a0a38232cb3c4` (2026-12-12) ahead_by 995;
recursive trees pin 5562 / HEAD 9674 entries truncated false both, blobs 4204 ->
7477 with 226 only-pin / 3499 only-HEAD / 1560 changed; Android scripts' consumed
onnxruntime version 1.17.1 hard-coded at pin -> env-overridable default 1.28.2 at
HEAD (same ort-libs host), so the slice-29 1.17.1 MIT attribution would need redoing
on adoption; kotlin-api/java-api/JNI ASR-KWS binding files changed with every
Jumi-used field evidenced still present at HEAD but full compatibility NOT proven;
session.cc still intra=inter=num_threads in GetSessionOptionsImpl with new
CapNumThreads capping; root CMakeLists 16KB `-Wl,-z,max-page-size=16384` present at
pin and HEAD; zero NOTICE blobs either tree; zero telemetry/analytics/socket hits in
the HEAD files read; zero llm/llama paths either tree; rankings intact including all
three runner KEEP-PINs, coexistence still NOT proven, APK delta vs lite baseline
93339920 bytes owed) without integrating, cloning or downloading anything beyond
small API texts, that slice-17 loaded semantics, the frozen wire, the slice-11 EN
exclusion and the notices SHA-256 are unchanged, that fetch_deps SHERPA_VERSION stays
1.12.14, and that no sherpa-upgrade token entered the Gradle, fetch, workflow or
runtime surfaces and no model/runner binary is tracked.


Since slice 33, `test_beast_slice33.py` additionally checks that this audit-only slice
re-audited sherpa-onnx candidate tag `v2.0.4` =
`4d40f91e0ddedf4bc7937aee5a2ca5862785a745` (lightweight tag, resolved afresh; master
HEAD `bac966d783e45b7661235bae406a0a38232cb3c4` slice-32 context only, NEVER floated/adopted/targeted)
without moving the pin (CANDIDATE-ACCEPTABLE-FOR-LATER-EXPLICIT-UPGRADE-SLICE verdict with
enumerated conditions; LICENSE Apache-2.0 blob `d645695673349e3947e8e5ae42332d0ac3164cd7`
11358 bytes identical at pin, candidate, and HEAD-context; compare ahead_by 977 / behind_by 0 /
total_commits 977; recursive trees pin 5562 / candidate 9646 entries truncated false both, blobs
4204 -> 7452 with 226 only-pin / 3474 only-candidate / 1547 changed; Android scripts at repo ROOT
consume onnxruntime 1.28.2 at candidate via `${SHERPA_ONNX_ONNXRUNTIME_VERSION:-1.28.2}` plus
`SHERPA_ONNX_ONNXRUNTIME_ROOT` override, same ort-libs host, shipped pin still 1.17.1; ort-libs
v1.28.2 tag `5cc3d2e84d9eade2562cf29a93fa3a520a75ca57` exists with android-shared.yaml recipe but
still no LICENSE/no committed .so, release zip 33765715 bytes metadata only, upstream
microsoft/onnxruntime v1.28.2 `33ca9628233dc8f002435e868d4c2e9f82766ca1` LICENSE blob
`48bc6bb4996ac924359e8e28b9ae88970e5ed3fc` 1073 bytes identical to v1.17.1 so notices MIT text
already matches but attribution must be re-pointed on adoption; Jumi-used kotlin-api signatures
read pin vs candidate all changed-compatibly (FeatureConfig unchanged, require(ptr != 0L)
tightening, inserted defaulted OfflineModelConfig fields and OnlineModelConfig kaldi, trailing
qnnConfig, JNI-internal getResult returns), java-api unverified-not-read, no broken Jumi-used
kotlin signature found and no whole-API claim; session CapNumThreads with intra=inter=num_threads
preserved; root CMakeLists 16KB flag at candidate line 233; zero NOTICE/llm paths at candidate;
zero telemetry/analytics hits in candidate files read with websocket-default-ON proof owed in the
upgrade configure; rankings intact including all three runner KEEP-PINs (llama slice 27, LiteRT
slice 30, ORT GenAI slice 31), coexistence still NOT proven, APK delta vs lite baseline
93339953 bytes owed) without integrating, cloning or downloading anything beyond small API texts,
that slice-17 loaded semantics, the frozen wire, the slice-11 EN exclusion and the notices
SHA-256 are unchanged, that fetch_deps SHERPA_VERSION stays 1.12.14 with its SHA-256 unchanged,
and that no candidate token (2.0.4, candidate SHA, 1.28.2, SHERPA_ONNX_ONNXRUNTIME_VERSION)
entered the Gradle, fetch, workflow or runtime surfaces and no model/runner binary is tracked.

Since slice 34, `test_beast_slice34.py` additionally checks that this audit-only preflight
re-verified candidate `v2.0.4` = `4d40f91e0ddedf4bc7937aee5a2ca5862785a745` unchanged and still
the latest version tag, measured the 18-commit / 122-file candidate-vs-HEAD delta touching no
slice-33 surface, scoped java-api not-used-by-Jumi with AAR class-listing risk open, evidenced
the Android websocket gate (BINARY=OFF) with explicit OFF proof owed, recorded fetch_deps.sh
facts (SHERPA_VERSION still 1.12.14, candidate AAR 58117176 bytes metadata, SHA-1 cross-check
only, SHA-256 recompute owed streamed in CI), the notices 1.17.1 -> 1.28.2 repoint plan and
Kotlin/Gradle compile checklist, and the CapNumThreads observation plan — verdict
PREFLIGHT-READY-FOR-LATER-EXPLICIT-UPGRADE-SLICE, pin NOT moved, HEAD never floated, rankings
intact including all three runner KEEP-PINs, coexistence still NOT proven, APK delta vs lite
baseline 93339950 bytes owed) without integrating, cloning or downloading anything beyond small
API texts/metadata/HEAD checks, that slice-17 loaded semantics, the frozen wire, the slice-11 EN
exclusion and the notices SHA-256 are unchanged, that fetch_deps SHERPA_VERSION stays 1.12.14
with its SHA-256 unchanged, and that no candidate token (2.0.4, candidate SHA, 1.28.2,
SHERPA_ONNX_ONNXRUNTIME_VERSION) entered the Gradle, fetch, workflow or runtime surfaces and
no model/runner binary is tracked.


Since slice 35, `test_beast_slice35.py` additionally checks that `scripts/fetch_deps.sh` ships sherpa-onnx 2.0.4 with the recomputed SHA-256 read from the actual file (old pin/hash absent), the candidate commit, new hash and 1.28.2 tokens stay out of the Gradle, workflow, runtime and Kotlin executable surfaces, the repointed notices carry the new recorded size/hash root==asset, and no model/runner binary is tracked.
Since slice 36, `test_beast_slice36.py` additionally checks that this audit-only re-check re-verified the candidate export script at shipped pin 4d40f91e (22092 bytes, sha256 5e0ddabf..., opset 17, disable_sdpa wrap) against the slice-15 v1.12.14 script, the OpenAI MIT pin 86098128 unchanged (LICENSE blob d2555259, 1063 bytes, small.en segment f953ad0f, HEAD 483615683 not downloaded), fetch_deps still SHERPA_VERSION 2.0.4 with the slice-11 EN gate and the 9-entry manifest, JumiAsr asr/en spec + Bangla fallback code, the notices EN-exclusion wording at the unchanged 272038-byte hash root==asset, verdict GO-WITH-CONDITIONS (updated) with refreshed ~339 MB debug estimate and CI-only execution plan, rankings intact including all three runner KEEP-PINs, coexistence still NOT proven, and no model/runner binary tracked.

Since slice 37, `test_beast_slice37.py` additionally checks that this audit-only merged lite-APK inspection used CI run 49185113520 lite artifact (API zip 97885278 bytes, extracted APK 147096357 bytes sha256 53b7e7fc...) downloaded to own temp and deleted, the 79 counting-nested `.so` inventory (12 direct lib + 12 bootstrap-native + 7 pip + 48 stdlib-imy, all AArch64, no runner `.so`), the 76-vs-3 LOAD-alignment split (three 3688-byte Chaquopy shims at 0x1000, recorded as an open exception), libonnxruntime DT_NEEDED with no libomp/libgomp anywhere, the unresolved pip libjpeg_chaquopy/libfreetype/libyaml-0 supply question, 0 defined-dynsym overlaps, the merged-manifest permission list with no android.permission.INTERNET (scoped claim), asr/en 0 entries with BN 4 + KWS 5 by listing, notices asset 272038 bytes, rankings intact including all three runner KEEP-PINs, coexistence still NOT proven with CapNumThreads observation device/log-owed, and no binary tracked.
Since slice 38, `test_beast_slice38.py` additionally checks that this audit-only pip-dependency-supply + 16KB-shim audit used the exact Chaquopy pin 8f02c3d6e1a68c8b960e31908e6a5e65e971180d (package-target.sh shim link without -Wl,-z,max-page-size=16384 and without passing $LDFLAGS to a plain NDK clang CC; AndroidPlatform.loadNativeLibs System.loadLibrary of both suffixes so shim exclusion is rejected; importer.py chaquopy/lib/ extract_lib supply path; build-wheel.py host companions as build-time-only Requires-Dist), the Jumi --no-deps hand-list with no chaquopy-libjpeg/chaquopy-freetype/chaquopy-libyaml installs and zero direct PIL/yaml/markupsafe imports in jumi_runtime, the smolagents 1.23.0 agent_types.py unguarded PIL.Image chain, and the merged-APK re-inspection of CI run 49186713724 lite (APK 147096357 bytes sha256 d8aac09d955cc94d21fd4876683c114252d4cd325a6d8157d208a63a283500f; DT_SONAME sweep finding no packaged .so with SONAME libjpeg_chaquopy.so/libfreetype.so/libyaml-0.so, no chaquopy/lib/ entries, METADATA Requires-Dist chaquopy-libjpeg (>=1.5.3) / chaquopy-freetype (>=2.9.1) / chaquopy-libyaml (>=0.2.5), build.json extract_packages [], yaml pure-python fallback, markupsafe clean), verdicts BROKEN-BY-EVIDENCE at static packaging level for PIL with on-device import UNPROVEN until a Pixel log, rankings intact including all three runner KEEP-PINs, coexistence still NOT proven with CapNumThreads observation device/log-owed, and no binary tracked.
Since slice 39, `test_beast_slice39.py` additionally checks that this audit-only pip-companion preflight + Chaquopy 16.1.0 option-(1) check verified the three exact Chaquopy-index candidates (chaquopy-libjpeg==1.5.3 build 1, chaquopy-freetype==2.9.1 build 2, chaquopy-libyaml==0.2.5) with wheel sha256 5555be57.../7a8262dc.../77f594d8..., SONAMEs libjpeg_chaquopy.so/libfreetype.so/libyaml-0.so, LOAD aligns 0x10000/0x1000/0x4000 (freetype 16KB exception recorded), bundled license files LICENSE.md/FTL.TXT/License with hashes 5c08657e.../08c13575.../c4011244..., zero Requires-Dist transitives in the companion METADATA, and consumer constraints re-verified from the Chaquopy-index pillow 11.0.0 / pyyaml 6.0.3 wheels plus smolagents 1.23.0 pillow>=10.0.1, verdict PREFLIGHT-READY-FOR-LATER-EXPLICIT-PIP-FIX-SLICE with slice-38 BROKEN-BY-EVIDENCE static / device UNPROVEN wording carried, that Chaquopy 16.1.0 (commit 0500374981298fb3a8e5879b56afd64f4b9bc9e0) package-target.sh passes $LDFLAGS so the exported -Wl,-z,max-page-size=16384 reaches the stub link (option 1 GO at script level, CI re-proof owed; options 2/4 fallback, option 3 exclusion still rejected), rankings intact including all three runner KEEP-PINs, coexistence still NOT proven with CapNumThreads observation device/log-owed, and no binary (incl .whl) tracked.
Since slice 40, `test_beast_slice40.py` additionally checks that this EXECUTION re-verified the three companions unchanged at the Chaquopy index (libjpeg 1.5.3 build 1 sha256 5555be57..., freetype 2.9.1 resolved build 2 sha256 7a8262dc... with the highest-build float risk recorded, libyaml 0.2.5 build 0 sha256 77f594d8...; SONAMEs libjpeg_chaquopy.so/libfreetype.so/libyaml-0.so; aligns 0x10000/0x1000/0x4000 with freetype as a NEW 16KB exception so the merged APK remains NOT every-.so-16KB at Gradle/wheel level), that license file hashes re-verified from the fetched wheels match slice 39 (5c08657e.../08c13575.../c4011244...), that exactly 3 companion `install()` lines were added under the preserved `--no-deps` with the original 22 unchanged and the Chaquopy plugin still 16.0.0 (no bump this slice), that the notices root==asset carry 25 pip entries with the three full license texts and the NEW 288564-byte sha256 ef9388d0... superseding the slice-35 state, rankings intact including all three runner KEEP-PINs, coexistence still NOT proven with CapNumThreads observation device/log-owed, on-device import UNPROVEN until a Pixel log, and no binary (incl .whl) tracked.
Since slice 41, `test_beast_slice41.py` additionally checks that this EXECUTION re-verified Chaquopy 16.1.0 unchanged at commit 05003749... (`package-target.sh` passes `$LDFLAGS`, `android-env.sh` exports `-Wl,-z,max-page-size=16384`, changelog #1324 16 KB mode, `LICENSE.txt` byte-identical blob d1d4069... 1076 bytes sha256 338d9a4f..., CPython 3.11.10 micro unchanged), that the Gradle plugin coordinate alone moved 16.0.0 -> 16.1.0 with the 25-entry pip block under preserved `--no-deps` unchanged, that the notices root==asset repointed to 16.1.0 at the NEW 289859-byte sha256 2f1ba1c7... superseding the slice-40 state with license texts unchanged, rankings intact including all three runner KEEP-PINs, coexistence still NOT proven with CapNumThreads observation device/log-owed, on-device import UNPROVEN until a Pixel log, and no binary tracked.
Since slice 42, `test_beast_slice42.py` additionally checks that this EXECUTION re-verified both freetype builds at the Chaquopy index (build 1 wheel sha256 c2261797... LOAD 0x10000 vs build 2 sha256 7a8262dc... LOAD 0x1000; FTL.TXT identical sha256 08c13575...; exported symbols identical; host-pip resolver proof that == cannot pin build 1 and the direct URL downloads it exactly; Chaquopy 16.1.0 pip-20.1 direct-URL support with arm64-first TreeSet order and later-ABI name==version reconstruction scoping the claim to the lite APK), that Pillow declares no libz companion and libz is NDK system supply since API 3 with no packaged provider added, that only the freetype Gradle spec moved to the exact build-1 URL under the preserved --no-deps (25 installs, plugin still 16.1.0), that the notices root==asset carry the NEW 291104-byte sha256 8af00233... superseding the slice-41 state with the FTL text unchanged (CI run 49197860446 merged lite re-proof: 82/82 .so align >= 0x4000, freetype byte-identical to build 1, APK sha256 a05a7bb35f5935a61f35a30ebdbbb402e1796f936f877a8a3b990acbec15b85d), rankings intact including all three runner KEEP-PINs, coexistence still NOT proven with CapNumThreads observation device/log-owed, on-device import UNPROVEN until a Pixel log, and no binary tracked.
Since slice 43, `test_beast_slice43.py` additionally checks that this audit-only integration plan settles the later llama.cpp slice from slices 16-42 evidence (pin `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN not moved, vendoring surface at new `app/src/main/cpp/third_party/llama.cpp`, Jumi-owned bridge decision with Route A llama+ggml-only recommended and Route B trim list fallback including file-lock-goes-with-download, KleidiAI v1.32.0 MD5 `05f1953428ffe8e8c7f585dc6d508887` ON-vs-OFF decision owed, lite arm64 first with armeabi-v7a explicit open decision, contract/slot `loaded=False`/manifest wiring, explicit bounds never the ctx bug or silently inherited sampler defaults, conditions (a) abort-installed-before-decode (b) in-GGUF chat template (c) Appendix-2-from-real-build, coexistence merged-`.so`/symbol/16KB-vs-82/82-baseline checks, CI proof and feat-only rollback), verdict READY-FOR-LATER-EXPLICIT-INTEGRATION-SLICE with execution remaining a later explicit slice, rankings intact including all three runner KEEP-PINs, coexistence still NOT proven with CapNumThreads device/log-owed, slice-17 loaded semantics and the frozen wire unchanged, EN exclusion with the 9-entry manifest, sherpa 2.0.4 fetch pin/hash unchanged, Chaquopy 16.1.0 with the 25-entry pip block unchanged, notices unchanged at the 291104-byte sha256 `8af00233b40c39a36994618da82e415adcafd33b37c6a2f036b4720bec82e1b2` root==asset, no llama token in the Gradle/fetch/workflow/runtime surfaces beyond test wiring (baseline-grep zero), and no binary tracked.

---

Since slice 44, `test_beast_slice44.py` additionally checks that this EXECUTION vendored the source-only llama.cpp subtree at exact pin `261cd49c...` (403 files, no tracked binaries, vendor trim patch), landed Route A (no llama-common, no grammar, explicit sampler incl. seed, ctx clamp, abort-before-decode + watchdog + return-2 abandonment, CHATML fallback), KleidiAI OFF everywhere, arm64-only guard with armeabi-v7a honest loaded=False, `android-cpu` -> `CPU` backend mapping with `BACKENDS` unchanged, the Android-CPU wiring proof with runtime GGUF proof still owed (condition a), template proof transferred to the weights slice (condition b), notices root==asset at the NEW 293735-byte sha256 `3721072b...` with llama MIT text and no KleidiAI/common-vendor texts (condition c), rankings intact including all three runner KEEP-PINs, coexistence still NOT proven until the merged-lite evidence update, and no binary tracked.

Since slice 45, `test_beast_slice45.py` additionally checks that this AUDIT-ONLY plan pins the later weights-slice test GGUF by exact size+sha256 (`bartowski/SmolLM2-135M-Instruct-GGUF` `SmolLM2-135M-Instruct-Q4_K_M.gguf` 105454432 bytes sha256 `2e8040ce...` apache-2.0 primary; unsloth alternate 105454144 bytes `ed5fa30c...`; official 360M Q8_0 386404992 bytes `48ab3034...` CI-only; Qwen 0.5B rejected on size), that the synthetic-GGUF route is fallback-only (no gguf-py vendored at pin `261cd49c...`; gguf.h GGUF_MAGIC/GGUF_VERSION present) with a temp template-absent variant owed, that condition (a) runtime proof is a counted host harness (callback counter >0, return-2 abandonment in bounded elapsed, non-abort control >=1 token) over a shared core extracted from the JNI-only bridge with decode NO-GO until it passes, that condition (b) proof reads the real GGUF template and separately proves the CHATML fallback on a stripped copy, that the libomp Appendix-2 entry is decided INTO the later slice (exclusion rationale rejected: libomp.so ships), that STL interposition stays device/log-owed with no Pixel claim, slice-44 verdicts intact (94/94, duplicates NOT zero 1533=430+1103, a wiring proven/runtime not, b not proven loaded=False, c proven + libomp residual, notices 293735B `3721072b...` root==asset), rankings incl. all three KEEP-PINs, sherpa 2.0.4, Chaquopy 16.1.0, EN exclusion, no SmolLM2/bartowski token in the Gradle/fetch/workflow/runtime surfaces beyond test wiring, and no binary tracked.

Since slice 46, `test_beast_slice46.py` additionally checks that this EXECUTION extracted the shared core (no JNI/Android includes in the core, counted abort callback before init, thin bridge, host harness with KleidiAI OFF), wires the pinned test GGUF into CI temp-only with size+sha256 verification and no tokens, records the exact host-proof numbers (HOSTPROOF_OK, control + two rc==2 abort runs, template present/absent), lands the libomp Appendix-2 entry (315037 bytes, root==asset), and carries slice-44/45 truths (94/94, duplicates NOT zero, loaded=False, EN exclusion, NOT device-verified) unchanged.

Since slice 47, `test_beast_slice47.py` additionally checks that the slice-46 variance decision is recorded with BOTH local and CI exact numbers (control_elapsed_ms 81698 vs 135; abort callbacks/elapsed 3/97 and 3/101 vs 20/54 and 20/50; the two CI stderr lines as observed accompaniment; criteria pass in each venue), that the committed slice-46 local numbers and its source-level (c) wording remain unoverwritten, that the merged-lite verdict (MERGED NOTICES PROVEN) matches the inspected lite asset (315037 bytes, sha256 c27b789e…df5, root==asset in run 49262083491 lite id 16739900270), and that the sanity lines (94/94 LOAD >= 0x4000, libomp.so present, asr/en 0, no INTERNET) plus slice-44/45/46 truths (STL/ABI residual, loaded=False, EN exclusion, NOT device-verified) are carried unchanged.

Since slice 48, `test_beast_slice48.py` additionally checks the lock-audit verdicts and file evidence recorded for slice 47 head `c867936`, that `ScopedMemoryStore` enforces Personal/Project/Shared/Temporary visibility with fail-closed validation, temporary expiry/purge and owner-only revoke/forget, that `NetworkPermissionLedger` defaults to deny with explicit auditable revocable project/file/calendar grants and a shared-project flow where approval alone grants nothing, that no transport/socket/INTERNET surface entered `network.py`/`memory.py` or the manifest, and that the notices hash/size, `loaded=False`, EN exclusion and NOT-device-verified truths are carried unchanged. Since slice 49, `test_beast_slice49.py` additionally checks the Router tier mapping and labels-only slot bound with the permission gate required on every route, the shared-project flow order with decline/expire/revoke branches where approval grants nothing and sync needs an explicit write grant, that no transport surface entered `router.py`/`network_flow.py` or the manifest, and that the notices hash/size, `loaded=False`, EN exclusion and NOT-device-verified truths are carried unchanged. Since slice 50, `test_beast_slice50.py` additionally checks the visible skill manifest on `Skill` and the shipped defaults with enable/disable preservation, registration refusal of unknown and sensitive-by-default permissions (`contacts.read`, `photos.read`, `location.precise`, `private_files.read`/`private_files.write`), the `SkillManifestGate` fail-closed decisions (unknown/disabled skill, unlisted or unmapped tool, missing or over-privileged manifest, exceeds-manifest and sensitive requested permissions, policy deny, confirm passthrough) across both tool vocabularies, content-free audit records, no transport surface and no orchestrator rewiring, and that the notices hash/size, `loaded=False`, EN exclusion and NOT-device-verified truths are carried unchanged. Since slice 51, `test_beast_slice51.py` additionally checks the shipped-turn-path wiring (router decided every turn with `permission_gate_required` preserved, skill-manifest gate deny/confirm/allow before claimed tools with confirm-time re-check, scoped personal mirroring plus project/shared/temporary isolation and scoped context injection, check-only shared-project engagement through the ledger where approval grants nothing and sync needs an explicit write grant, bridge `beast_status()` diagnostics with the frozen wire dict unchanged), no transport surface in the wired modules or the manifest, and that the notices hash/size, `loaded=False`, EN exclusion and NOT-device-verified truths are carried unchanged. Since slice 52, `test_beast_slice52.py` additionally checks the durable shared books (two fresh Orchestrator/bridge invocations sharing host books - supplied objects or a host-chosen SQLite snapshot - see the same project/shared scoped state, ledger grants/revoke and flow state, with the check-only route resuming the latest active flow; without a shared store nothing leaks across invocations; mismatch/corrupt-snapshot/bad-path installs fail closed; scope isolation, default deny, approve-grants-nothing and `can_collaborate(write)` semantics preserved, peer-owned entries still owner-forget only; legacy store authority and the frozen three-key wire dict unchanged), no transport surface in the wired modules or the manifest, and that the notices hash/size, `loaded=False`, EN exclusion and NOT-device-verified truths are carried unchanged.

## 6. Supply-chain posture

- **There IS a transitive Python tree now.** 25 hand-listed `install(...)`
  entries (7 roots + 15 transitive + the 3 Chaquopy companions from
  slice 40) are pip-installed by Chaquopy with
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
  the other 21 resolved at APK-build time. Slice 7 collected each pinned wheel's full license text/`NOTICE`
  into the APK (§5); slice 8 bundled the platform-component texts
  (CPython PSF-2.0, Chaquopy plugin, AndroidX/Kotlin, sherpa-onnx) in
  Appendix 2. Slice 9 added the ASR/KWS asset record (Appendix 3, §5): Bangla and
  KWS texts bundled; the English whisper-small.en asset is excluded
  from all CI APK builds since slice 11 (2026-12-14) until a verifiable
  license or an own licensed conversion exists.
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

**Slice 99 record (2026-12-17, integrated):** HERMES `iteration_budget`
copied (MIT). Upstream `agent/iteration_budget.py` at pinned commit
`8638d83597e89a1f14c18b5059e7dafa42a9cc1b`
(https://github.com/NousResearch/hermes-agent/commit/8638d83597e89a1f14c18b5059e7dafa42a9cc1b);
`normalize_budget_warning_ratio` + `IterationBudget` verbatim,
`allows_another_model_call` deliberately omitted (Hermes model-loop
specific, documented in module + Appendix 5). Attribution:
THIRD_PARTY_NOTICES.md Appendix 5; new notices state 344015 bytes,
sha256 `30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682`
(root == APK asset). WIRED into AgentRosterService (consume after
gateway ALLOW, refund on executor exception) with explicit bridge
supply IterationBudget(64); constructor default None = unbounded.
Base HEAD `18dda8162898888d8252d7f62326fe8918d05cef` (parent
`b7f420fc728e7a56529998bda32c9baa03ae9c38`); main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. No new
dependency (stdlib `math` + `threading` only). Hermes
`tool_executor_deadline` (imports `tools.registry`),
`auxiliary_rate_limit_backoff` (imports `agent.retry_utils` + ladder),
`async_utils` (asyncio, no Jumi caller) and `battery` (`psutil`)
rejected for copy with code evidence in the Slice 99 audit section;
LangGraph/OpenManus/OpenClaw/Goose Slice 98 verdicts stand.


**Slice 101 record (2026-12-18, no new dependency, nothing
copied):** pairing-link phone wiring only (Kotlin transports +
SharedProjectsActivity buttons over the existing Jumi-original
Slice 95/96 `pairing_link.py` / bridge surfaces). No package,
wheel or native dependency was added; THIRD_PARTY_NOTICES.md
unchanged at 344015 bytes, sha256
`30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682`
(root == APK asset). Base HEAD
`69b43d8c424080178f41ea95b04bd410ec1f72d0` (Slice 100, CI
`50125400578` success); main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. Gated
owner proposals with recommended defaults (Keystore unlock,
backup/recovery, allowed secret types, SAS gating, first tool
`local_file_note_write`, cloud relay options, `background_daily`)
are recorded in the Slice 101 section of
docs/OPEN_SOURCE_REUSE_AUDIT.md; none is implemented here, and
durable custody remains refused `no_secure_custody`.

**Slice 102 record (2026-12-18, no new dependency, nothing
copied):** remaining host-surface wiring only
(`lan_pairing_peer_status`, `learning_schedule_status` flat
scalars, delegate-chain/budget-reset/secure-custody UI callers)
over existing Jumi-original Python/Kotlin surfaces. No package,
wheel or native dependency was added; THIRD_PARTY_NOTICES.md
unchanged at 344015 bytes, sha256
`30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682`
(root == APK asset). Base HEAD
`d2b576bdae4141f75a87129f7ac4852326805578` (Slice 101, CI
`50202112456` attempt 2 success); main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. Durable
custody remains refused `no_secure_custody`; `background_daily`
remains design-only (`session_time` shipped, no scheduler).
Details in the Slice 102 section of
docs/OPEN_SOURCE_REUSE_AUDIT.md and docs/SLICE102_REVIEW_REPORT.md.

**Slice 103 record (2026-12-18, no new dependency, nothing
copied):** owner decisions closed (per-use biometric-bound unlock;
backup loss accepted, no recovery passphrase v1; site-bound service
login + API key only) with shipped durable custody still refused
`no_secure_custody` (no backend registered); first gated file tool
`local_file_note_write` as original Jumi code, registered only when
the host supplies its confined writer; learning stays
`session_time` (no scheduler); pairing stays `plain_handoff`.
No package, wheel or native dependency was added;
THIRD_PARTY_NOTICES.md unchanged at 344015 bytes, sha256
`30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682`
(root == APK asset). Base HEAD
`7ac05d7e5b69c9ec2d1786865bc47f09e94d21bf` (Slice 102, CI
`50204805898` attempt 1 success); main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. Details in
the Slice 103 section of docs/OPEN_SOURCE_REUSE_AUDIT.md and
docs/SLICE103_REVIEW_REPORT.md.
