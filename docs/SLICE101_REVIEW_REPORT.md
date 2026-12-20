# Slice 101 Review Report — pairing-link phone wiring (18 Dec 2026)

Base: `69b43d8c424080178f41ea95b04bd410ec1f72d0` (Slice 100, CI
`50125400578` attempt 1 success at exact HEAD, live-re-verified).
Branch: `feat/jumi-beast-architecture` only. Main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
No device / Pixel / two-phone claim.

## Why this slice

Audit of the 127 public bridge functions found most unwired
names were internal helpers or redundant aliases. The genuine
pairing gap: Slice 95 `pairing_link_encode`/`pairing_link_decode`
had no Kotlin caller, and Slice 99's `pairingLinkValidate`
transports had no Activity caller — the pairing-link flow could
not be used on the phone at all.

## What shipped (original Jumi code; nothing copied)

- `PairingLinkReply.link` flat scalar + `pairingLinkEncode` /
  `pairingLinkDecode` transport defaults in `JumiCoreBridge`.
- Both hosts (`ChaquopyVoiceTransport`, `JumiRuntime`) implement
  encode, decode and validate against the existing bridge
  surfaces (`pairing_link_encode`, `pairing_link_decode`,
  `pairing_link_validate`), parsing the flat reply including
  `link`.
- `SharedProjectsActivity`: "Make pairing link from envelope"
  shows the selectable `jumi://pair?...` link (field untouched);
  "Check pairing link" validates a pasted link and on success
  only fills the envelope field. Filling grants nothing —
  Accept/Confirm/Import gates unchanged. No separate Decode
  button: validate is strict decode + envelope checks.
- Honest labels unchanged: `plain_handoff`, encrypted=False,
  e2e=0.

## SAS gate analysis

Initiator `confirm_pairing` cannot be SAS-gated: no SAS exists
for the initiator before `confirm_local` derives the secret
inside confirmation. Responder-side gating of `pair_confirm`
import is possible but is an owner policy choice — recorded as
a gated proposal with recommended default "keep Slice 100
status quo", not shipped.

## Gated proposals (recommended defaults, none implemented)

Keystore per-use/biometric unlock; backup loss accepted with
loud warning (no recovery passphrase in v1); durable secret
types = site-bound service login + API key only (bank,
non-Google email password, SSN/ITIN refused); first-tool
candidate `local_file_note_write` confined to app-private notes
dir with exact-bytes/sha256 postcondition (allowlist still
`word_count`/`send_note` only); cloud relay options only,
recommended default no relay until owner picks trust model;
`background_daily` stays owner_approval_required /
scheduler_not_shipped, session_time only recommended.
Full text: Slice 101 section of `docs/OPEN_SOURCE_REUSE_AUDIT.md`.

## Guards held

Durable custody still refused `no_secure_custody`; notices file
unchanged (346030 bytes, sha256
`7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3`);
MainActivity untouched (one `.handle(`, MotionFeel. count 7);
no new dependency; settled OSS verdicts unchanged.
