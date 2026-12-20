# Slice 100 — review report (bounded delegation chain + usable Send Box via pairing SAS)

Base HEAD used: `2b3f132c715b34fea86968fa7faf5c1d51566202`
(feat/jumi-beast-architecture, Slice 99; CI run 50120047693 green
4/4 at that exact HEAD).
`main` verified unchanged at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`.

Owner order for this slice (17 Dec 2026): finish the remaining
independently actionable architecture work with multi-agent
engineers, look at OpenBot/open-source code first, then build;
fix the Send Box ("sendbox akhono hoi nai"); no mid-work excuse
bubbles — one final report. Guardrails kept: no durable Keystore
registration, no allowlist broadening, no cloud relay, no
`background_daily`, no device claim, feat branch only, no merge.

## Why the Send Box never appeared (root cause, now fixed)

The secure sheet, transport and submit/cancel paths all existed,
but no shipped code path ever created a pending request: the only
`.begin(` call sites were in tests (slice 82 even pins the absence
of a shipped registration). So `secure_input_status` always
reported `has_pending=False` in the real app and the sheet could
never show. Slice 100 adds the first real active step behind the
box — pairing SAS verification — through a fixed one-time-code
target catalog, without opening any free-text "begin" surface and
without touching durable custody.

## Upstream verdicts (exact code inspected at pin, API/tree reads)

| Source | Pin | Licence | Verdict |
|---|---|---|---|
| nightly-labs/openbot | `a92dade9041b1c0992a1c01ba7ab36c3d2eba02c` | PolyForm Noncommercial License 1.0.0, SPDX NOASSERTION | rejected for copy, pattern-only. Noncommercial terms bar commercial product reuse; TypeScript monorepo (13,288 blobs, no Python; Kotlin only inside React Native modules) — no separable phone-fit component to take |
| milind-soni/OpenMausBot | `5d8e98c0f381bda1dc0cf9cb76e965477f75d8d9` | Apache-2.0 core; `enterprise/` carved out in LICENSING.md | pattern-only, original Jumi equivalents built; no upstream code copied. TypeScript server/desktop/phone-protocol monorepo (12,144 blobs) — no separable Chaquopy-Python component |

Patterns read: OpenBot approval-request scope (answer scoped to
its own request), browser-secret metadata (value never in
metadata, https origin + digit bounds only), locked-keychain
per-key serialized queue; OpenMausBot delegated-level bounded
hop walk (authority never widens across a hop), fixed
credential-target catalog (target id is the authority surface),
subagent types + read-only tool policy. Full table in
docs/OPEN_SOURCE_REUSE_AUDIT.md (Slice 100 section). No upstream
code was copied this slice, so THIRD_PARTY_NOTICES.md is
unchanged (344015 bytes, sha256
`30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682`,
root == APK asset).

## What changed

1. **Multi-agent: bounded delegation chain (original Jumi code).**
   `AgentRosterService.delegate_chain` runs 1..4
   `(agent_id, task)` hops in order through the existing
   `request_execution` gate per hop — enabled/assigned, scope
   (can only narrow), bounded concurrency, gateway ALLOW,
   iteration budget, then the one host executor. Same
   resource/capability for every hop; delegation never widens
   reach. The chain stops at the first hop that did not execute;
   `executed=True` only when every hop executed verified.
   Malformed/empty/over-long chains refuse `bad_chain` before any
   executor call. Hop summaries carry ids/roles/tasks and fixed
   reason tokens only. Bridge surface
   `agent_roster_delegate_chain(agent_ids_text, tasks_text,
   resource, capability, resource_id)` (confirmed=False always);
   Kotlin `agentRosterDelegateChain` in both hosts behind
   JumiCoreBridge. Pattern source: OpenMausBot delegated-level —
   no code copied.
2. **Send Box becomes usable: pairing SAS (original Jumi code).**
   `PairingBook.sas_code` / `sas_code_for_peer` derive a 6-digit
   code (HMAC-SHA256 over the pairing id under the already-derived
   pairing secret, mod 1000000) locally on both sides; "" before
   the secret exists, on unknown pairings, and on
   expired/declined/revoked states. `SecureInputBox` gains a
   fixed `ONE_TIME_CODE_TARGETS` catalog with one target,
   `pairing_sas` (field "Pairing code", destination "other Jumi",
   purpose/submit from the catalog only); unknown targets refuse
   `unknown_target` and create nothing. Pattern source:
   OpenMausBot's fixed credential-target catalog — no code copied.
3. **Bridge + Kotlin SAS wiring.** Host-invoked only:
   `pairing_sas_display` (shows this Jumi's own code),
   `secure_input_request_pairing_sas` (registers the pending
   secure-sheet request; the expected code lives only in the
   pending consumer closure and is never returned; entered digits
   are space-stripped and compared with `hmac.compare_digest`),
   `pairing_sas_verified` (RAM-only session flag keyed by pairing
   id, cleared on reset/book-drop). Kotlin `PairingSasReply` +
   SecureInputTransport defaults, implemented in
   ChaquopyVoiceTransport and JumiRuntime. SharedProjectsActivity
   gains Show pairing code / Verify pairing code / Pairing code
   status buttons (peer from the peer field; code shown grouped
   3+3; verify reply never carries the code). MainActivity now
   re-checks the sheet in `onResume`, so returning from Shared
   Projects actually shows the pending request.
   Honest limits: a wrong code consumes the one-time request and
   verifies nothing (tap Verify again to retry); SAS-verified
   does NOT yet gate `confirm_pairing` — hard-gating pairing
   confirm on SAS stays an owner choice.
4. **Tests.** New `test_beast_slice100.py` (16 tests): chain
   all-hop success, stop-at-first-failure, gateway + scope denial
   propagation, bad-chain refusals with zero executor calls;
   SAS equality across two books, unavailable-before-secret,
   unknown-pairing fail-closed; catalog unknown-target refusal
   and pending creation; full bridge loop (display -> request ->
   wrong code not verified -> spaced correct code verified ->
   reset clears), code absent from replies and audit; no-book
   path; Kotlin callers in both hosts + interface + Shared
   screen + strings + MainActivity onResume; guards (no raw
   begin call site, no `begin_secure`, no `beginSecure`,
   KeystoreCustody uninstantiated, allowlist still
   word_count/send_note, notices unchanged); workflow + docs
   pins. Workflow python-test list gains slice100 after slice99.

## Gates held (not changed, not claimed)

- Durable Keystore custody: helper still present but NOT
  registered/instantiated; durable secrets still refuse
  `no_secure_custody`; the 3 owner decisions (unlock policy,
  backup/recovery, allowed secret types) remain OPEN.
- Tool allowlist unchanged (`word_count`, `send_note` only);
  file/photo/browser still `tool_unmapped`; first-tool proposal
  (`local_file_note_write`) still proposal-only.
- No cloud pairing relay (pairing stays
  `plain_handoff`/`encrypted=False`/`e2e=0`); `background_daily`
  still `owner_approval_required`/`scheduler_not_shipped`.
- No device/Pixel/second-phone proof claimed: pairing SAS and
  the Send Box are proven in code + two-book simulation only.
  Real-device proof remains the owner's later step, unchanged.

## Remaining owner-only decisions (unchanged, listed once)

1. Keystore unlock policy (per-use/biometric vs session).
2. Keystore backup: loss vs recovery passphrase.
3. Allowed durable secret types (proposal on file: site-bound
   service login + API key only; bank, non-Google email password,
   SSN refused).
4. Cloud pairing relay model/account/server/trust/hosting.
5. First tool surface approval (`local_file_note_write` proposal).
6. Daily background learning approval (currently session_time only).
7. Optional: hard-gate `confirm_pairing` on SAS verification.

Settled upstream verdicts respected without re-audit: Hermes
MIT `bounded_cache` (Slice 98) and `iteration_budget` (Slice 99)
really integrated and wired; LangGraph `4748a0f9…` and OpenManus
`3309bf4e…` rejected for copy (server-sized closures); OpenClaw
`1d87327f…` and Goose `b87aff27…` pattern-only. `main` untouched
at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`; feat only; no merge.
