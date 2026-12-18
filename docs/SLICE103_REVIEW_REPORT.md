# Slice 103 review report

Base: `7ac05d7e5b69c9ec2d1786865bc47f09e94d21bf` (Slice 102, CI run
50204805898 attempt 1 success). Branch `feat/jumi-beast-architecture`
only; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
Original Jumi code only - nothing copied from upstream, no new
dependency, THIRD_PARTY_NOTICES.md unchanged.

Done on the owner's 18 Dec 2026 order to complete the remaining
work today, using the recommended package recorded in the journal
where his earlier orders left security choices open. Where a
compatible open-source component could not be copied, the code was
read first and this slice builds Jumi's own version in Jumi's style,
labelled original - never presented as copied code.

## What Slice 103 does

- Secure-box owner decisions closed: `secure_custody.py` now records
  unlock_policy (per-use, biometric-bound), backup_recovery (loss
  accepted with a loud warning, no recovery passphrase in v1) and
  allowed_secret_types (site-bound service login + API key only;
  bank, non-Google email password and SSN stay refused) as CLOSED
  2026-12-18. `APPROVED_DURABLE_TYPES` equals the previously proposed
  tuple; the proposed name is kept for compatibility and both lists
  ride in `custody_status()`.
- Shipped custody is still honestly refused: no backend is
  registered, `keystore_backed` stays False, and the shipped box
  still answers `no_secure_custody` for durable secrets. Closing a
  decision stores nothing by itself; a registered fake backend in
  tests now satisfies `durable_allowed()` because the decisions are
  closed, exactly as designed in Slice 95.
- Keystore key spec: `KeystoreCustody.kt` gains
  `setUserAuthenticationRequired(true)` and
  `setInvalidatedByBiometricEnrollment(true)`, encoding the closed
  per-use biometric choice. The helper stays NOT registered:
  registration still needs the BiometricPrompt crypto flow and a
  real device proof, so no active-custody claim is made.
- First gated file tool: `local_file_note_write` is registered only
  when the host supplies a `LocalNoteWriter` confined to its own
  notes directory. Bare `.txt` filenames only (max 64 chars, no
  directories, traversal, absolute paths, backslashes, NUL or
  dot-dot); text max 2000 chars; existing files and symlinks are
  refused; every write is verified by re-read (size + SHA-256);
  audit and the tool result carry metadata only, never note
  content. The tool is risky, so the permission gate and owner
  confirmation still apply, and the orchestrator maps it to
  file/write in both its gateway decision and its tool scope. A
  `local_notes` skill appears only when the tool is registered.
  Specialist-executor mapping is unchanged (`tool_unmapped` for
  file/photo/browser specialist tasks stays as shipped).
- Host wiring: `configure_storage` gains `local_notes_dir` as the
  8th positional argument; both Orchestrator constructions in the
  bridge pass the writer; `close_storage` clears it. Both Kotlin
  hosts pass the app-private `jumi-notes` directory.
- Learning and relay decisions confirmed at the same closure:
  learning stays `session_time` only (`background_daily` remains
  owner_approval_required / scheduler_not_shipped, no scheduler
  code added), and pairing stays `plain_handoff`
  (`encrypted=False`, `e2e=0`, no relay built).

## Guards held

Default registry without a writer is exactly the shipped
`word_count`/`send_note`/`forbidden_action` set; specialist
TASK_TOOL values unchanged; durable custody NOT registered; no
relay; no background scheduler; pairing still `plain_handoff`;
MainActivity exactly one `.handle(`, MotionFeel. count 7;
THIRD_PARTY_NOTICES.md unchanged (330095 bytes, sha256
`5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374`).

## Honestly remaining (not claimed here)

Real Keystore registration on a device with the BiometricPrompt
flow and Pixel proof (owner, later); on-phone behaviour of the new
tool until a device install proves it; a cloud relay server/account
if the owner later chooses one; a WorkManager/background scheduler
if the owner later approves `background_daily`; responder-side SAS
policy (status quo kept); licensed English ASR later; Jumi^2 model
later. MCP, rust-libp2p and LiteRT-LM remain candidates only - not
integrated, pending licence, phone-fit proof and an owner gate.

No device/Pixel/two-phone claim: this is code proven by tests/CI
only.
