# Slice 97 — Review report (external patch as received: no push; adapted acceptance below)

**Base HEAD used:** `2aca17c75566dda3ea296ba2d2b3b3c2dc3a5d06`
(`feat/jumi-beast-architecture`, Slice 96), parent
`bc9a1f83e149efb0e277056bd6d6757afc18e9e5`.
**Remote `main`:** `5b5c83bf4427126755d8756a6f1edcd2cde2b079` — untouched.
**Branch:** `local/slice97` (local only; no push, no remote ref updated).

**Adapted acceptance (owner decision, 2026-12-17):** this report ships in
an adapted Slice 97 on `feat/jumi-beast-architecture` only (`main` untouched).
Adaptations from the external patch as received: (1) historical notices
evidence in `docs/OPEN_SOURCE_REUSE_AUDIT.md` and
`docs/DEPENDENCY_LICENSE_INVENTORY.md` restored to its pre-Slice-97 values
(324932 bytes, sha256 `b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106`) — only the Slice 97
records state the current 327308 / `07ce95f8cdc747a2f200a3fa84b98fe399051c8ba6f9fdb8b9edc70638e50f48`; the slice15-96
test constants stay repointed because they assert the current notices file.
(2) `bounded_cache.py` is explicitly **UNWIRED** (see §5): present-in-tree
with attribution and tests, but no runtime caller, no bridge caller and no
Kotlin caller — test-only use today, NOT functioning in the shipped app flow.

## Summary of dispositions

| # | Item | Disposition |
|---|---|---|
| 1 | Send box / secure box — Android Keystore custody | **blocked-on-owner-decision** (design only, no code change) |
| 2 | Multi-agent + tool calling | **pattern-only** (Slice 94 wiring unchanged; no new tool) |
| 3 | Hermes-style learning loop | **pattern-only** (gate unchanged; `background_daily` still not shipped) |
| 4 | Jumi network pairing | **blocked-on-owner-decision** (relay options only; no relay built) |
| 5 | Open-source component | **integrated** — Hermes `agent/cache_bounds.py` (MIT), adapted |

**Upstream integrated: one component** — Hermes Agent
`agent/cache_bounds.py` at `8638d83597e89a1f14c18b5059e7dafa42a9cc1b`
(MIT). Everything else remains pattern-only or blocked.

---

## 1. Send box / secure box — Android Keystore custody

**Shipped state (unchanged):** one-time in-memory codes only; durable
secrets refused `no_secure_custody`; `secure_custody.py` contract exists;
durable-put-before-consumer fail-closed (Slice 95); throwing
`keystore_backed` fail-closed (Slice 96).

**Audit finding:** there is no Android Keystore-backed custody in Jumi.
`secure_custody.py` is a contract + honest refusal; `SHIPPED_CUSTODY` has
no backend registered; `android_bridge.secure_custody_status()` reports
`available=False, keystore_backed=False`. No Kotlin Keystore code exists
(`grep -rn "Keystore" --include=*.kt` → no hits).

**Design:** see `docs/SECURE_BOX_KEYSTORE_DESIGN.md`. It is a Kotlin-side
design only — no code was added, no custody is claimed, and the three
owner decisions stay OPEN:

1. `unlock_policy` — per-use unlock / biometric vs session unlock
2. `backup_recovery` — backup loss accepted vs recovery passphrase
3. `allowed_secret_types` — proposed: site-bound service login + API key
   only; bank, non-Google email password and SSN stay refused

**No fake custody:** no Python plaintext store, no key-in-file store, no
base64 blob. `OWNER_DECISIONS` was not closed.

---

## 2. Multi-agent + tool calling

**Shipped state (unchanged):** Slice 94 explicit wiring — the bridge
supplies `SpecialistExecutor`; `executor=None` means no-run. Allowlisted
`word_count` / `send_note` only, via the sole
`Orchestrator.execute_verified` path (skill manifest → default-deny
permission gateway → allowlisted handler → independent verifier).

**Slice 92 semantics preserved:** `executed=True` only on verified
success; partial / blocked / needs_confirmation / failure / exception =
`executed=False`; preflight denials never call an executor.

**Pattern study (read-only, no code copied):**

- **OpenClaw** (`1d87327f74b72c7d976b35a80071b09a7f3e9e18`, MIT):
  tool-call handling lives in a Node/TypeScript daemon —
  `packages/ai/src/providers/openai-completions-tool-calls.ts`,
  `packages/agent-core/src/tool-call-outcome.ts`,
  `packages/tool-call-repair/`. 51,372 `.ts` files in the tree; the
  agent loop owns tool execution. **Pattern-only** — cannot run inside
  Chaquopy Python on a phone, and its loop conflicts with Jumi's
  propose-only gate.
- **Goose** (`b87aff279222ebf269f228651120043023c749bf`, Apache-2.0):
  tool calling is a Rust workspace —
  `crates/goose/src/acp/server/tool_calls/{chain,conversion,enrichment}.rs`,
  `crates/goose/src/agents/state_machine/ops_toolcalling.rs`. 657 `.rs`
  files. **Pattern-only** — Rust cannot be reused inside Chaquopy Python
  on Android.

**No new tool surface.** `file` / `photo` / `browser` stay
`tool_unmapped`. No unlimited host access, no arbitrary shell, no
unrestricted paths.

---

## 3. Hermes-style learning loop

**Shipped state (unchanged):** `session_time` only; preview / Allow once
/ allow session / Deny; Deny stores nothing; inspect / edit / delete.
`learning_schedule.py` ships no scheduler; `background_daily` is
`owner_approval_required` / `scheduler_not_shipped`.

**Pattern study:** Hermes `approval/` was audited file-by-file in Slice
12 (42 files) — no adaptation justified. The learning-mutation
inspect/edit/delete journey is already reimplemented in
`daily_learning.py` (Slice 74). No new code this slice.

**Invariants unchanged:** Personal never widened to Project/Shared;
Shared never silent; Deny stores nothing; preview/confirm is the only
write path.

---

## 4. Jumi network pairing

**Shipped state (unchanged):** `pairing_link.py` gives
`jumi://pair?e=...` — `plain_handoff`, `encrypted=False`, `e2e=0`;
decode requires `PairingBook.parse_envelope`; `validate_pairing_link`
optional HMAC `bad_signature`; bridge `pairing_link_validate`.

**Relay options (owner decision — nothing built):** see
`docs/SECURE_BOX_KEYSTORE_DESIGN.md` §"Pairing relay options". No cloud
relay, no account, no server, no socket was added. Peer E2E stays
configured + pinned only; plain sync is never labelled encrypted; no
two-phone/device claim.

---

## 5. Open-source component — integrated

**Component:** Hermes Agent `agent/cache_bounds.py`
**Upstream:** https://github.com/NousResearch/hermes-agent
**Pinned commit:** `8638d83597e89a1f14c18b5059e7dafa42a9cc1b`
**License:** MIT (LICENSE at that SHA, Copyright (c) 2025 Nous Research;
the appended fork notice concerns Google Cloud OAuth client IDs only and
does not apply — no OAuth client, credential or network code is carried).
**Phone-fit proof:** stdlib only (`typing`), ~40 lines, no I/O, no
threads, no network, no new dependency.
**Adapted into:** `platform/android-voice/app/src/main/python/jumi_runtime/bounded_cache.py`
**Wiring status: UNWIRED.** No runtime caller, no bridge caller and no
Kotlin caller uses `bounded_cache.py` today; references are limited to
`test_beast_slice97.py` and the slice73 guard exemption. It is dead until a
real Jumi cache is wired to it — do not present it as functioning in the
shipped app flow.
**Copied:** `drop_expired`, `evict_oldest`, `publish_lru` verbatim.
**Not copied:** `live_loop_table` (asyncio loop table — no caller in
Jumi; no gateway).
**Attribution:** `THIRD_PARTY_NOTICES.md` Appendix 4 (Slice 97), plus the
module docstring. The in-app asset
`app/src/main/assets/third_party_notices.md` was re-synced byte-identical.

**Rejected for phone-fit (proven from code, not guessed):**

- Hermes `agent/bounded_response.py` — imports `httpx` and `threading`;
  a new dependency and a thread per read. Rejected.
- Hermes `agent/auxiliary_error_policy.py` — imports
  `agent.error_classifier` / `agent.auxiliary_call_outcome` (Hermes
  runtime). Rejected.
- Goose — Rust workspace (657 `.rs` files). Rejected.
- OpenClaw — Node/TypeScript daemon (51,372 `.ts` files). Rejected.

---

## Files changed

| File | Change |
|---|---|
| `platform/android-voice/app/src/main/python/jumi_runtime/bounded_cache.py` | **new** — adapted Hermes cache helpers |
| `THIRD_PARTY_NOTICES.md` | Appendix 4 (Slice 97) appended |
| `platform/android-voice/app/src/main/assets/third_party_notices.md` | re-synced byte-identical |
| `platform/android-voice/app/src/test/python/test_beast_slice97.py` | **new** — Slice 97 tests |
| `platform/android-voice/app/src/test/python/test_beast_slice90..96.py` | notices size/hash constants updated to the new file |
| `.github/workflows/android-build.yml` | `test_beast_slice97.py` added to the explicit test list |
| `docs/SLICE97_REVIEW_REPORT.md` | **new** — this report |
| `docs/SECURE_BOX_KEYSTORE_DESIGN.md` | **new** — Keystore design + relay options |
| `docs/OPEN_SOURCE_REUSE_AUDIT.md` | Slice 97 section appended |

## Invariants checked

- Default-deny permission gateway is sole authority — unchanged.
- Metadata-only audit, no private content in logs — unchanged.
- Exactly one `.handle(` in MainActivity; `MotionFeel.` count 7 — asserted
  in Slice 97 tests.
- No new dependency — `bounded_cache.py` is stdlib only.
- New tests start at Slice 97; Slice 90–96 history not overwritten.

## Honest limits

- External patch as received: no push, no remote ref updated. Adapted Slice 97: `feat/jumi-beast-architecture` only, `main` untouched.
- `bounded_cache.py` is UNWIRED (no runtime/bridge/Kotlin caller; test-only today).
- No Kotlin caller added for any bridge surface.
- No device / Pixel / two-phone proof; no works-on-phone claim.
- The Keystore design is a design, not an implementation; custody stays
  refused.
