# Slice 105 review report

Base: `8821aac7f5dbef667317c081aec8a4400f968077` (Slice 104, CI run
50241330354 attempt 1 success). Branch `feat/jumi-beast-architecture`
only; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
Original Jumi code only - nothing copied from upstream, no new
dependency, THIRD_PARTY_NOTICES.md unchanged (336336 bytes, sha256
`217e7225e676ba7c06544f6471a9ff58f8d227400c13b8b98cb4a4ae2ba689e1`).

Done on the owner's 18 Dec 2026 order ("ja boshao nai shob koro ami ar
bolbo na full ready kore dao"): install the previously gated
code-level items in safe recommended scope. Quality bar noted as
ambition only: Grok-level capability/UX on the phone within this
locked architecture - no parity claim and no device-proof claim is
made. Copilot Sense/Flow/Vault/Network wording (owner-pasted
18 Dec) is reference only: on-demand permissioned context, no
continuous surveillance, no Jumi Actions SDK / marketplace /
community library is built here.

## What Slice 105 does

- Confined note read/list tools: `local_file_note_read` (ALLOW) and
  `local_file_note_list` (ALLOW) over the Slice 103 `LocalNoteWriter`
  (bare `.txt` names, traversal/symlink refusal, metadata-only audit),
  beside the gated `local_file_note_write` (CONFIRM). A real verifier
  bug found in testing is fixed with evidence-backed checkers:
  `ToolRegistryImpl.verifiers()` builds a checker per tool from the
  actual handler state (write: expected payload + audit row
  filename/bytes/sha256-prefix; read: fresh confined re-read must
  equal the payload; list: fresh re-list must equal the payload;
  browser: validated host equality across args, payload and audit),
  and the Orchestrator merges them under caller-supplied
  `extra_verifiers`, which still win. Without host evidence a tool
  stays `UNKNOWN`/`unverified_tool` - proven by confirmed
  write/read/list/browser turns returning verified success.
- Validated https link opener: `browser_open_url` (CONFIRM) validates
  through `validate_https_url` (https only, no credentials, no
  private/loopback/reserved IP literals, no localhost/.local-style
  hosts, port 443 only when present), then the Kotlin
  `AndroidHttpsOpener` hands the validated link to the system browser
  (`ACTION_VIEW`). It fetches nothing itself and runs no page
  content. The orchestrator host-scope helpers reuse the same
  validator; no urllib import remains in `orchestrator.py`, so the
  historical no-transport guards hold unweakened.
- Durable-secret product step: `DURABLE_SECRET_TARGETS` registers
  `site_bound_service_login` and `api_key` only (4096-char limit
  aligned with the custody backend; anything else refuses
  `unknown_durable_kind`). The bridge gains
  `secure_input_request_durable_secret`, `secure_custody_entries`
  and `secure_custody_retrieve`; MainActivity gains the owner vault
  panel (save through the secure sheet, list metadata, retrieve).
  Retrieve runs only after a fresh `authenticateForDecrypt`
  biometric prompt and returns the value solely into that owner
  panel via the separate `CustodyRetrieveReply` type - never into
  chat, audit, status or memory. Bank / non-Google email password /
  SSN stay refused at the box and backend layers. Hosts without a
  custody bridge still refuse honestly (`no_secure_custody`).
- Daily learning scheduler core + host alarm wiring:
  `LearningSchedule` still defaults to `session_time`;
  `background_daily` needs explicit owner approval, then next run is
  the next 03:00 local, due at most once per calendar day, and a
  broken clock fails closed (not due). Kotlin
  `DailyLearningScheduler` arms one inexact daily `AlarmManager`
  alarm; the receiver only sets an app-private due flag - it never
  writes learning data. The MainActivity "Turn on daily learning
  (once a day)" owner tap arms the Python mode and the alarm
  together. Every write still goes only through preview/confirm
  with an explicit destination; Shared is never silent, Personal is
  never widened, Deny stores nothing.
- Opaque-envelope relay transport code (code only, no server):
  `relay_transport.py` forwards one already-encrypted PeerE2E packet
  to an owner-configured https endpoint. The envelope is an exact
  key allowlist - any extra key refuses `envelope_not_opaque`; the
  endpoint validator refuses non-https / credentialed / oversized
  endpoints fail-closed; sends fail closed `relay_not_configured`
  until the owner configures an endpoint. No relay server is
  provisioned or claimed by this slice; pairing stays
  `plain_handoff` by default.
- Specialist executor mappings: `read-file` ->
  `local_file_note_read`, `organize-files` -> `local_file_note_list`,
  `open-link` -> `browser_open_url`. The photo role stays empty and
  browser search-web stays unmapped - no photo tool is faked.

## Guards held

THIRD_PARTY_NOTICES.md unchanged; MainActivity exactly one
`.handle(`, MotionFeel. count 7; no new dependency in gradle;
permission gates intact (write/browser CONFIRM through the existing
gate, never auto-confirmed); full workflow Python suite green
locally (1223 tests, 110 files) before commit.

## Honestly remaining (not claimed here)

Real device/Pixel/second-phone proof (later, by the owner); a live
cloud relay server (the owner supplies an https endpoint - transport
code only ships here, no server exists); licensed English ASR later;
Jumi^2 model later (slot ready, empty by plan); MCP, rust-libp2p and
LiteRT-LM remain candidates only - not integrated, pending licence,
phone-fit proof and an owner gate. No Actions SDK, marketplace,
community library or continuous screen/document surveillance exists.
Grok-level remains an ambition bar, not a parity claim.

No device/Pixel/two-phone claim: this is code proven by tests/CI
only.
