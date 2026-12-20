# Slice 104 review report

Base: `338390ae829ee30c8b1d9b13227b46128300b078` (Slice 103, CI run
50238778119 attempt 1 success). Branch `feat/jumi-beast-architecture`
only; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
Original Jumi code only - nothing copied from upstream, no new
dependency, THIRD_PARTY_NOTICES.md unchanged.

Done on the owner's 18 Dec 2026 order to finish every remaining
problem from the Wabi side, under the already-closed recommended
Keystore decisions (per-use biometric-bound unlock; backup loss
accepted with a loud warning, no recovery passphrase in v1;
site-bound service login + API key only, bank / non-Google email
password / SSN still refused). Quality bar noted as ambition only:
Grok-level capability/UX on the phone within this locked
architecture - no parity claim and no device-proof claim is made.

## What Slice 104 does

- Python custody backend: `HostKeystoreCustodyBackend` in
  `secure_custody.py` wraps the Kotlin host bridge
  (`custodyKeystoreBacked`, `custodyBiometricAvailable`,
  `custodyEncrypt`, `custodyDecrypt`, `custodyStore`,
  `custodyLoad`, `custodyDelete`) fail-closed. `put` validates
  kind (durable container or an approved type), site (non-empty,
  bounded, no bank / non-Google mail / tax-social markers) and
  value, encrypts through the host, then stores by an opaque
  handle. `get` returns None on any failure, including an
  unauthenticated decrypt. `register_host_custody_backend` plus
  `CustodyRegistry.clear()` manage the shipped registry lifecycle;
  status gains `registered` and `biometric_bound`.
- Bridge wiring: the shipped box is
  `SecureInputBox(custody=_SHIPPED_CUSTODY)`; `configure_storage`
  gains `custody_bridge` as the 9th positional argument;
  `close_storage()` clears the registry. Without a bridge the
  shipped state stays the honest `no_secure_custody` refusal.
- Kotlin Keystore custody: `KeystoreCustody.kt` gains an
  app-private ciphertext store, a one-shot
  biometric-authenticated cipher stash (freshness-guarded,
  mode-checked, consumed on use), framework `BiometricPrompt`
  flows (`authenticateForEncrypt` / `authenticateForDecrypt` with
  CryptoObject), the custody bridge methods (refusing
  `custody_not_authenticated` without a fresh stash), a strong-
  biometric probe, and the `KeystoreCustodyHolder` singleton.
  Framework APIs only - no AndroidX biometric dependency.
- Both Kotlin hosts (direct Chaquopy and reflective) create the
  singleton with an app-private `jumi-custody` directory and pass
  it as the 9th `configure_storage` argument.
- Secure sheet gate: MainActivity stores the pending kind; a
  `durable_secret` submit runs `authenticateForEncrypt` first,
  then submits through the existing box on success or cancels
  (storing nothing) on error. Manifest declares `USE_BIOMETRIC`
  with fingerprint `required=false`; the prompt subtitle carries
  the loud backup-loss warning.
- Unchanged decisions: learning stays `session_time` only (no
  scheduler shipped); pairing stays `plain_handoff`
  (`encrypted=False`, `e2e=0`, no relay).

## Guards held

THIRD_PARTY_NOTICES.md unchanged (344015 bytes, sha256
`30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682`);
MainActivity exactly one `.handle(`, MotionFeel. count 7; no new
dependency in gradle; refusal classes (bank, non-Google email
password, tax/social) survive registration at both the box and
the backend layers.

## Honestly remaining (not claimed here)

Real device/Pixel proof of the Keystore + BiometricPrompt flow
(later, by the owner); a retrieval UI step (today `backend.get()`
fails closed unless a host UI authenticates a decrypt first); a
shipped step that begins a `durable_secret` request (only the
`pairing_sas` one-time target exists today); a cloud relay if the
owner later chooses one; a background scheduler if the owner
later approves `background_daily`; licensed English ASR later;
Jumi^2 model later. MCP, rust-libp2p and LiteRT-LM remain
candidates only - not integrated, pending licence, phone-fit
proof and an owner gate.

No device/Pixel/two-phone claim: this is code proven by tests/CI
only.
