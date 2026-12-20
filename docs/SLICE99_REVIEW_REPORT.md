# Slice 99 — review report (Hermes iteration_budget really integrated + Kotlin callers)

Base HEAD used: `18dda8162898888d8252d7f62326fe8918d05cef`
(feat/jumi-beast-architecture, Slice 98 review-report tip), parent
`b7f420fc728e7a56529998bda32c9baa03ae9c38`.
`main` verified unchanged at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`.

Owner order for this slice (17 Dec 2026, applied in this order):
open-source reuse FIRST; read upstream code, list the change, then add
to Jumi; if a candidate cannot be taken directly, learn the pattern
and build the Jumi-original equivalent — never stop at pattern-only
for a capability Jumi needs, and never call a pattern a copy.

## What already worked (not rebuilt)

- `bounded_cache.py` (Hermes `agent/cache_bounds.py`, MIT, pin
  `8638d83597e89a1f14c18b5059e7dafa42a9cc1b`) integrated Slice 97 and
  wired to the memory-store learning-custody + tombstone caches in
  Slice 98. Not redone.
- Specialist execution through `specialist_scope` + the sole
  `Orchestrator.execute_verified` (Slice 94 explicit wiring, Slice 92
  executed=true-only-on-verified-success semantics). Preserved.
- Pairing-link, custody-status and roster Python bridge surfaces.
  They had no Kotlin transport callers; Slice 99 adds them (below).

## What changed

1. **Hermes `iteration_budget` really integrated (copied).**
   `jumi_runtime/iteration_budget.py` is an upstream copy of Hermes
   Agent `agent/iteration_budget.py` at pinned commit
   `8638d83597e89a1f14c18b5059e7dafa42a9cc1b` (MIT, LICENSE read at
   that SHA): `normalize_budget_warning_ratio` + `IterationBudget`
   verbatim (stdlib `math` + `threading` only).
   `allows_another_model_call` deliberately NOT copied — it tests a
   Hermes model-call loop Jumi does not have (same omission treatment
   as Slice 97 `live_loop_table`); documented in the module.
   Attribution: THIRD_PARTY_NOTICES.md Appendix 5 (root + APK asset
   byte-identical, 347634 bytes, sha256
   `559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3`).
2. **Budget wired into the roster.** `AgentRosterService` consumes one
   iteration only after preflight + gateway ALLOW, immediately before
   the executor call; exhaustion refuses `iteration_budget_exhausted`
   with `executed=false` and the executor never invoked; an executor
   exception refunds (the iteration never ran). Constructor default
   `iteration_budget=None` keeps pre-Slice-99 unbounded behaviour.
   Bridge supplies `IterationBudget(64)` explicitly in
   `_new_roster_service` (same explicit-wiring rule as Slice 94).
   Owner reset surface: `agent_roster_reset_iteration_budget`.
   The wiring around the copied class is original Jumi code.
3. **Kotlin callers (both hosts).** `pairingLinkValidate`
   (→ `pairing_link_validate`), `secureCustodyStatus`
   (→ `secure_custody_status`) and `agentRosterResetIterationBudget`
   exist in ChaquopyVoiceTransport and JumiRuntime behind
   JumiCoreBridge interfaces (`PairingLinkReply`, `CustodyStatusReply`,
   roster budget counters on `AgentRosterReply`). Pairing stays
   `plain_handoff` / `encrypted=False` / `e2e=0`.
4. **Keystore helper, honest state.** New Kotlin `KeystoreCustody`
   (AES-256-GCM key in AndroidKeyStore) behind the existing contract,
   deliberately NOT registered as the Python custody backend.
   Durable secrets stay refused `no_secure_custody`; the 3 owner
   decisions (unlock policy, backup/recovery, allowed secret types)
   remain OPEN and are flagged, not chosen. Helper is
   compile-checked by CI APK builds only — not device-proven.

## Hermes candidates evaluated this slice (code evidence)

| Candidate | Verdict | Evidence |
|---|---|---|
| `agent/iteration_budget.py` | **integrated** | stdlib only; wired above |
| `agent/tool_executor_deadline.py` | rejected for copy, pattern-only | imports Hermes-internal `tools.registry`; no Jumi deadline surface |
| `agent/auxiliary_rate_limit_backoff.py` | rejected for copy, pattern-only | imports `agent.retry_utils` + auxiliary-client ladder; Jumi ships no auxiliary network call |
| `agent/async_utils.py` | rejected, no caller | asyncio bridging; Jumi Chaquopy runtime is synchronous |
| `agent/battery.py` | rejected | imports `psutil` (new dependency); battery belongs to Kotlin later |
| `agent/bounded_response.py` | rejected (Slice 97 stands) | `httpx` + `threading` per read |

Settled Slice 98 verdicts respected without re-audit: LangGraph
`4748a0f9…` and OpenManus `3309bf4e…` rejected for copy (server-sized
closures); OpenClaw `1d87327f…` and Goose `b87aff27…` pattern-only.
Per the owner clarification, pattern-only means no verbatim copy, not
skipping the build: the Jumi-original equivalents (execute_verified
flow, SpecialistExecutor, specialist_scope) are already wired and
labelled original.

## First tool surface — proposal only (owner approval required)

Nothing here is shipped: file/photo/browser tasks stay `tool_unmapped`
and the allowlist stays `{word_count, send_note}`.

Proposed first tool: `local_file_note_write` — write one small text
note into Jumi's app-private notes directory only.

- Typed plan names the exact file (file name only, no path traversal,
  no absolute paths) and the exact bytes to write.
- Permission Checker: new gateway resource `local_note`, capability
  `write`; default-deny; ALLOW only for the owner-scoped notes dir.
- Execution: confined write primitive; no shell, no network.
- Postcondition: re-read the file and verify size + SHA-256 match the
  approved bytes exactly; mismatch → `executed=false`.
- Audit: metadata only (tool, resource, byte count, hash prefix) —
  never the note content.
- Owner approval required before any allowlist addition; until then
  every file/photo/browser specialist task refuses `tool_unmapped`.

## Pairing relay + daily learning (design only, unchanged)

- Pairing stays plain handoff (`encrypted=False`, `e2e=0`); no cloud
  relay built — account/server/trust/hosting model is an owner
  decision. Peer E2E remains configured+pinned only.
- Learning stays `session_time` (preview / Allow once / allow
  session / Deny; Deny stores nothing). `background_daily` stays
  `owner_approval_required` / `scheduler_not_shipped`.

## Tests

`test_beast_slice99.py`: 16 passed. Neighbours (73, 90-98): pass after
notices-constant repoint. Full exact-CI Python list (104 files,
parsed from the workflow): **1150 passed** locally (Python 3.14,
pytest 8.3.4 + cryptography 44.0.3). CI on this HEAD is the
authority for the pinned Python 3.11 list. `git diff --check`
clean; added-line secret scan clean.

## Remaining owner-only gates

- Keystore: unlock policy (per-use/biometric vs session); backup loss
  vs recovery passphrase; allowed secret types (proposed site-bound
  service login + API key only; bank, non-Google email password and
  SSN stay refused).
- First tool surface approval (`local_file_note_write` above).
- Cloud relay model; daily background learning approval.
- Pixel/two-phone proof later by the owner — no device claim here.
