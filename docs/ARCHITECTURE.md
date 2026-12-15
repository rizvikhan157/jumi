# Jumi — Unified Architecture

**Branch:** `agent/jumi-architecture-15day`
**Base:** S2 head `c29fc6aa06f42a3d446468bbaf1ae22266d57560` (verified descendant, `behind_by: 0`)
**Runtime:** `platform/android-voice/app/src/main/python/jumi_runtime/` — 14 modules, 2329 lines
**Tests:** 96 passing (`test_architecture.py`, `test_runtime_s2.py`)

---

## 1. The one invariant

> **The model only proposes. Every enforcement decision happens outside it.**

This is not a convention — it is structural. `ModelProvider.propose()` returns a
`Proposal` and holds no handle on a tool, a permission decision, or a memory
write. The gate, the approval ledger and the verifier are separate objects the
model cannot reach.

---

## 2. Layer map

```
┌──────────────────────────────────────────────────────────────────────┐
│  ANDROID (Kotlin)                                                    │
│  MainActivity · JumiVoiceInteractionService · JumiAsr · JumiTts      │
│  MicGate · KwsEngine · BanglishNormalizer · JumiRuntime.kt           │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ Chaquopy callAttr
┌───────────────────────────────▼──────────────────────────────────────┐
│  android_bridge.py   — the only Kotlin→Python entrypoint             │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│  orchestrator.py  — composes one turn                                │
│                                                                      │
│   transcript                                                         │
│     → voice.normalize()        Bangla / Banglish / English           │
│     → memory.build_context()   bounded, redacted                     │
│     → provider.propose()       UNTRUSTED                             │
│     → permission.check()       outside the model                     │
│     → tool handler             allowlisted only                      │
│     → verifier.verify()        independent                           │
│     → memory.remember()        only on verified success              │
│     → Reply                                                          │
└───┬────────┬────────┬────────┬────────┬────────┬────────┬────────────┘
    │        │        │        │        │        │        │
┌───▼──┐ ┌───▼──┐ ┌───▼──┐ ┌───▼──┐ ┌───▼──┐ ┌───▼──┐ ┌───▼────┐
│voice │ │memory│ │skills│ │tools │ │secur │ │work  │ │observ  │
│.py   │ │.py   │ │.py   │ │_reg  │ │ity.py│ │flow  │ │ability │
│      │ │      │ │      │ │.py   │ │      │ │.py   │ │.py     │
└──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └────────┘
    │        │        │        │        │        │        │
    └────────┴────────┴────────┼────────┴────────┴────────┘
                               │
                    ┌──────────▼──────────┐
                    │  contracts.py       │
                    │  Protocol seams     │
                    │  (no behaviour)     │
                    └─────────────────────┘

┌──────────────────────────────────────────────────────────────────────┐
│  providers.py  — model/provider abstraction (Jumi-1 plugs in here)   │
│  platform.py   — Windows companion + robotics interfaces             │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 3. Module responsibilities

| Module | Lines | Responsibility |
|---|---|---|
| `security.py` | 257 | Allowlist, approval ledger, gated executor, verifier, redaction |
| `tools.py` | 95 | The allowlisted tool set — no shell, no filesystem, no network |
| `model.py` | 60 | Provider seam + `ScriptedModel` test double |
| `agent.py` | 190 | Minimal S2 runtime loop (unchanged) |
| `android_bridge.py` | 110 | Chaquopy entrypoint matching `JumiRuntime.kt` |
| `contracts.py` | 220 | Protocol seams every layer talks through |
| `voice.py` | 104 | Bangla / Banglish / English detection + normalisation |
| `memory.py` | 149 | Working + long-term memory (owner-scoped, redacted) |
| `skills.py` | 152 | Reusable skill registry + lifecycle |
| `tool_registry.py` | 235 | Typed tool registry + platform adapters |
| `providers.py` | 130 | Model/provider abstraction for Jumi-1 |
| `workflow.py` | 165 | Stateful workflows, checkpointing, recovery |
| `observability.py` | 100 | Redacted logging and tracing |
| `platform.py` | 110 | Windows companion + robotics interfaces |
| `orchestrator.py` | 265 | Composes all of the above into one turn |

---

## 4. Security chain (five layers, in order)

1. **ALLOWLIST** — only named tools exist. Unknown name → `BLOCKED`.
2. **RISK CLASS** — each tool tagged safe or risky.
3. **APPROVAL** — risky tools need a single-use, argument-bound, expiring grant.
4. **TOOL BODY** — may still refuse; refusal maps to `REFUSED`, never success.
5. **VERIFIER** — re-derives truth from the return value. A tool with no
   verification path returns `UNKNOWN`, so an unverified success can never be
   reported as success.

### Approval ledger properties

- **Single-use** — `consume()` pops the key, so a replay finds nothing.
- **Argument-bound** — key is `sha256(tool + canonical-json(args))`, so an
  approval for one action cannot authorise a different one.
- **Expiring** — default TTL 60 s, checked against a monotonic clock.

---

## 5. What each external framework contributed

| Source | What was taken | What was NOT taken |
|---|---|---|
| **smolagents** | `ToolCallingAgent` adapter (`smolagents_model.py`) | `CodeAgent` — never constructed, permanently forbidden |
| **LangGraph** | The *pattern*: typed state, explicit nodes, checkpoint-per-node, resume | The package (pulls pydantic/orjson/langchain-core, tens of MB) |
| **Hermes Agent** | Procedural-skill idea: declarative record, no code loading | Dynamic import / eval |
| **Agno** | Agent-team orchestration shape (future) | Nothing imported yet |
| **Goose** | Extensible tool + MCP integration shape | Nothing imported yet |
| **OpenClaw** | Session/event/plugin shape | Nothing imported yet |
| **OpenHands** | Isolated-execution + task-orchestration shape | Nothing imported yet |
| **OpenManus** | Plan-execute-observe loop shape | Nothing imported yet |
| **Agent Zero** | Agent hierarchy + execution-environment shape | Nothing imported yet |

**No framework is a runtime dependency.** Every pattern was reimplemented in
stdlib Python. This is deliberate: an APK cannot carry nine agent frameworks,
and a security boundary that depends on a third party's internals is not a
boundary you control.

---

## 6. Deliberate non-goals in this milestone

- **No disk persistence.** Memory is RAM-only. The `MemoryStore` contract exists
  so a durable backend can be dropped in later without touching the runtime.
- **No network.** No HTTP client, no API-key reading, no retry against a paid
  endpoint anywhere in the runtime.
- **No shell, no filesystem, no process spawn.**
- **No model fine-tuning.** Jumi-1 integration is a seam, not an implementation.
- **No real model.** The shipped default is `UnconfiguredProvider`, which
  proposes nothing and says "no model configured". It never fabricates.

---

## 7. Known limitations

1. **`ScriptedProvider` is a test double, not intelligence.** It replays canned
   proposals. It must never be reported as reasoning.
2. **Android build is BLOCKED in this environment** — no Android SDK, no Gradle,
   no `adb`. See `ARCHITECTURE_FREEZE_REPORT.md`.
3. **Device verification remains BLOCKED** pending the founder's Pixel 6 test.
4. **`platform.py` is an interface + in-memory reference**, not a working
   Windows or robotics transport.

---

## 8. Slice 62 - PermissionGateway (privacy control plane)

Slice 62 turns the slice-61 view-only Permission/Memory surfaces
into enforced systems on the feature branch (on top of slice 61
`e1e7f4e4ce5ac17e576f193ae2af2531fc890f26`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched; 739 passed / 67 files
in the exact-CI-list suite, baseline 710 passed / 66 files).

`PermissionGateway` (`permission_gateway.py`, stdlib only) is the
single default-deny gateway every agent, tool and peer-Jumi action
passes at execution time: resources file/folder/memory/project/
microphone/contacts/calendar, capabilities read/write/execute/
share/delete, subjects local/specific peer/specific shared
project, durations once/session/timed/persistent. Malformed
scopes fail closed and audit as an empty string with a reason
code only; microphone/contacts have no grant pathway; peer
personal memory is always blocked; peer write/delete/share need a
grant plus explicit confirmation; file/project/calendar peer
checks consult the live slice-48 ledger so revocation is
immediate; the local audit log holds ids and reason codes, never
private content.

Memory stays four isolated stores (personal/project/shared/
temporary) enforced through the same gateway: scoped recall,
`entry_by_id`, legacy context recall, writes and forget all pass
the gateway when attached, cross-project access denies without
its own grant, temporary entries expire by TTL with the actual
record purged, and deletion removes the stored row. Personal
memory never enters shared memory implicitly. The orchestrator
re-checks the gateway at confirm time, `network_flow` gates
sync/create/receive/forget, and `android_bridge` exposes
content-free host surfaces (`permission_gateway_status`,
`grant_permission_gateway`, `revoke_permission_grant`). The
gateway persists as an optional section of the shared-books
snapshot v2 (v1 still readable) - plain JSON in a host-chosen
SQLite file, so no encryption-at-rest is claimed. One end-to-end
test proves the vertical: peer read-only grant on one project
file works, personal memory blocked, owner revoke, next peer
request denied, audit lifecycle visible, state survives restart.
UI polish and Zozo remain deferred; the Jumi^2 slot stays
`loaded=False`; this is not device-verified (no Pixel proof).


---

## 9. Slice 63 - always-on gateway, encryption seam, real buttons

Slice 63 completes the non-Pixel remainder on the feature branch only
(on top of slice 62 `d7709f4d77c9bb7624d6ef405bcb9364aff1bb0c`, parent
`e1e7f4e4ce5ac17e576f193ae2af2531fc890f26`; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched; baseline
739 passed / 67 files in the exact-CI-list suite). Pixel proof is
deferred by Rizvi order (later, not now); this is not device-verified.

Always-on wiring (Patch D): the bridge and orchestrator now install
the PermissionGateway by default. The only opt-out is the explicit
sentinel `permission_gateway=False`, recorded and reported as
`opt_out=True` with `installed=False` - never a silent gateway-less
run. Patch D is the compatibility core: an auto-created orchestrator
gateway and the bridge mirror-mode gateway carry
`attach_to_books=False`, so they judge tool execution, confirm-time
rechecks and the permission UI without re-deciding the books, and
legacy ledger-only flows (slices 51-60 peer sync/recall through the
slice-48 ledger alone) pass again. Only a host-supplied or
book-adopted gateway with attach enabled attaches into the scoped
store and shared flow and keeps full slice-62 book enforcement
(ledger grant alone insufficient, confirmation required). The bridge
mirrors active ledger PROJECT grants (grantor is the gateway owner)
into memory/project gateway rows (ledger actions, read added
alongside write) for the flat `permission_gateway_grants` UI;
revoking a mirrored gateway grant cascades to its ledger
counterpart(s), so the next sync fails through the shipped ledger
checks immediately. An empty gateway rebinds to the configured owner
(`_bind_gateway_owner`), fixing configure-order hosts; a gateway
carrying grants/restored state is never rewritten. A lazy ensure in
`handle()` creates the mirror-mode gateway only when books are
installed, so a bare bridge still honestly reports installed=False.

Encryption-at-rest seam (honest limits): `shared_books.py` can write
the snapshot payload as an AES-256-GCM envelope
(`{"jumi_enc":1,"alg":"AES-256-GCM","nonce":b64,"ct":b64}`, 12-byte
random nonce per save) under a host-held 32-byte key via
`cryptography` 44.0.3 (Apache-2.0 OR BSD-3-Clause), used only from
CPython/CI. Plain v1/v2 payloads stay readable and migrate to
encrypted on the next keyed save; an envelope with a missing/wrong
key, tampered ciphertext, malformed envelope or missing package
fails closed with the generic `bad_shared_books_snapshot` (no private
content in the error). `cryptography` is pinned in CI only and is NOT
in the APK pip closure. Shipped Android hosts pass NO key path -
Chaquopy has no Android wheel for `cryptography` yet - so on device
the gateway stays always-on while `snapshot_encrypted=False` is
reported plainly; on-device encryption is NOT claimed active.

Permission/Memory UI is now backed, not view-only: both Kotlin hosts
(Chaquopy direct and reflective embedded) implement
PermissionGatewayTransport + MemoryPanelTransport with the same five
permission and three memory bridge names. MainActivity has real
buttons: Allow once / Allow for session / Allow timed 300s (template
grant disclosed in text: peer-device may read project "home" memory
only; personal memory stays always blocked for peers), Deny (creates
nothing - default-deny already; the handler calls no grant API),
Revoke first listed, Refresh, plus Memory Inspect /
Delete-first / Export backed by owner-only bridge surfaces
(`memory_inspect` / `memory_export_text` / `memory_forget` over the
legacy store; actor is always the configured owner). There is no
Memory edit button because the store has no edit API - none is faked.

Test-only fixes in this slice (no shipped guard weakened): slice57
and slice58 import-root assertions now allow `cryptography` only for
`shared_books.py` (its lazy AES-GCM import); slice61 forbidden-token
checks drop the now-real memory_delete/memory_export buttons while
keeping memory_edit (no edit API) and "89" forbidden. `test_beast_slice63.py`
guards all of the above. Carried truths unchanged: sensitive
permissions denied by default with no pathway, no INTERNET/CAMERA,
no sockets/relay/transport, frozen three-key wire dict, MODEL_SLOT
and empty slot (`filesDir/models/jumi-1.gguf` stays `loaded=False`),
EN ASR excluded, snapshot v2 still reads v1, monotonic snapshot
clocks, `THIRD_PARTY_NOTICES.md` byte-identical, Zozo deferred, UI
cosmetic polish frozen. Remaining risks: true on-device encryption
waits for a Chaquopy Android wheel (or another on-device keystore
design), Pixel runtime proof is deferred to Rizvi's later step, and
the real Jumi^2 model is a later mission into the empty slot.

## 10. Slice 64

Slice 64 (2026-12-15) closed the remaining non-Pixel code gaps on top of
slice 63 `347b80a572b14c2052c2c8fa2dd51f90f576e345` (parent `d7709f4d77c9bb7624d6ef405bcb9364aff1bb0c`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched; baseline 751 passed / 68
files, CI run 49530239844 attempt 1 SUCCESS 4/4). No Pixel/device proof
is claimed: Rizvi deferred Pixel testing to a later step, and Zozo
stays deferred (no approved in-repo asset).

Jumi Network transport beyond manual handoff: QR pairing (ZXing core
3.5.3, Apache-2.0, Maven Central; encode to a bitmap in
SharedProjectsActivity, Camera2 scan in QrScanActivity fills the
envelope field only) and a local LAN transport (`lan_pairing.py`,
CPython stdlib http.server/http.client, PSF-2.0 - no new server
dependency). POST /v1/invite and POST /v1/envelope hand the signed
envelope text straight to the existing bridge accept/import
functions, so every peer access still passes PairingBook verification
and then the default-deny Permission Gateway / ledger re-checks;
personal memory never traverses (sync scope stays exactly project),
revoke takes effect immediately through the existing ledger cascade,
and audit stays metadata-only (handler logs suppressed, response keys
whitelisted, body capped at 65536 bytes fail-closed). Plain HTTP on a
trusted LAN only: integrity comes from the pairing HMAC, not the
transport, and envelope text is visible on the LAN - stated honestly,
not hidden. Cloud relay was NOT built: it would need account/server
commitments outside the local-first order, so the exact blocker is
reported instead; manual copied-text and QR handoff remain fallbacks.

Phone-active encryption-at-rest: the slice-63 AES-256-GCM seam now
ships in the APK. Chaquopy hosts Android cp311 wheels slice 63 missed:
`cryptography==42.0.8` (Apache-2.0 OR BSD-3-Clause, direct URL,
1090096 bytes), `cffi==1.17.1` (MIT), `chaquopy-libffi==3.3` (MIT),
`pycparser==2.22` (BSD-3-Clause, PyPI direct URL) - pip closure
25 -> 29, all exact direct-URL pinned like the slice-42 freetype
precedent, full license texts in THIRD_PARTY_NOTICES.md Appendix 1.
Both Kotlin hosts now pass the app-private key file
(`jumi-shared-books.key`, 0600, created by the bridge) as the 6th
configure_storage argument, and the bridge probes
`_aes_gcm_available()` first: if the wheel cannot load on a device,
storage degrades to plain honestly (`snapshot_encrypted=False`)
instead of failing closed entirely. Plain v1/v2 snapshots still read
and migrate; wrong/missing key still fails closed. Known risk:
cryptography `_rust.so` has ELF LOAD align 0x1000, so the slice-42
16KB-page claim no longer extends to the APK (Pixel 6 is 4KB-page and
unaffected; the probe is the honest fallback). CI CPython keeps
`cryptography==44.0.3` (same AESGCM API). No homebrew crypto.

English ASR stays gated after the slice-64 recheck: the licensed
k2-fsa sherpa-onnx release `sherpa-onnx-whisper-small.en.tar.bz2` is
fp32 at 635693775 bytes compressed (extracted larger; distil-small.en
453710017; tiny.en 118071777 and base.en 208576005 already rejected on
accuracy evidence), while the measured int8 small.en (358.1 MB) still
has no verifiable license at its exact source (fetch_deps.sh section
3). Including EN would balloon the full APK by roughly 700 MB and
exceed this machine's free disk (about 412 MB), so it is left gated
with Bangla/wake-word paths untouched.

Real Jumi^2 slot: still empty (`loaded=False`, no fabricated or
downloaded weights). The load path is hardened opt-in only:
OnDeviceLLM accepts expected_size_bytes / expected_sha256 /
require_gguf_header; when supplied, a real file must match size/hash
(and GGUF magic when required) or loaded stays False fail-closed, and
empty files always fail. Legacy no-expectation behavior is identical
(Manifest still exactly 4 fields), MODEL_SLOT stays
`on_device_llm:jumi-1`, and the frozen three-key wire is unchanged.

Test-only fixes in this slice (no shipped guard weakened):
slice6/7/8/40 pip-count and closure guards updated 25 -> 29 for the
four slice-64 entries; slice63 host/manifest/gradle assertions updated
for the now-real key path, INTERNET/CAMERA permissions and shipped
cryptography wheel; NOTICES_BYTES/SHA256 constants in slice15-63
test files repointed to the new notices (324932 bytes). Carried
truths: gateway always-on by default (Patch D mirror unchanged),
sensitive permissions denied by default, frozen wire, snapshot v2
reads v1, EN ASR excluded, Zozo deferred. Guarded by
`test_beast_slice64.py`.

## 11. Slice 65

On top of slice 64 (`9e3e9b604c9dc2b3c48dd20468f4daaec801e3c4`, parent `b81a4d32bd183da43e7de357b9c1a2ed000d4df6`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079`
untouched). Baseline: 761 passed / 69 files.

Touch feel: `TouchFeel.kt` is the slice-65 UI pass for the two
shipped classic-View hosts - 48dp minimum targets, instant
pressed feedback (stateListAnimator removed, clicks never
consumed), smooth scroll/over-scroll on every ScrollView, light
haptics on touch-down skipped when ANIMATOR_DURATION_SCALE is 0
(reduced motion). ThirdPartyNoticesActivity shows its frame at
once and reads the bundled asset on a background thread. Existing
surfaces, wiring, slice-61 addView order and slice-63 real
Permission/Memory buttons are preserved; Midnight Ownership
tokens unchanged.

Jumi Network: SharedProjectsActivity becomes the outcome-first
flagship surface - plain-language summary per reply (invited,
checked, approved, created, synced, revoked, declined, expired,
plus honest no-books/no-flow/failed lines), the previous raw
id/state block beneath it, and a metadata-only activity timeline.
Bridge-side `shared_activity_timeline(flow_id)` merges the ledger,
flow, pairing and project/shared-memory audit books with strict
field whitelists (pairing fingerprint never rendered, personal
scope never included), wrong explicit flow ids fail closed with an
empty timeline, and output is capped at 40 newest-first rows. The
Kotlin contract adds only an optional `timelineText` (default "")
and a default interface method, so both hosts parse it identically
and older replies are unaffected. All slice-62 gateway, slice-63
always-on wiring and slice-64 LAN/QR gates underneath stay as-is.

Residuals unchanged and honestly gated: English ASR at 635693775
bytes compressed (licensed fp32 tarball), cloud relay not built
(deployment commitments outside local-first), Jumi^2 slot empty
with loaded=False, Zozo deferred. No new dependency; notices
unchanged. Guarded by `test_beast_slice65.py`.
