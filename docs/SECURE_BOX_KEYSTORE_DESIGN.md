# Secure box — Android Keystore custody design (Slice 97 design; Slice 103 update)

**Status:** owner decisions CLOSED 18 Dec 2026; custody itself is
still NOT registered. **No custody is claimed, and the shipped
refusal `no_secure_custody` is unchanged.** The Slice 103 update is
in the section at the end; the Slice 97 design below is kept as the
record of what was proposed and why.

## Current shipped state (verified)

- `secure_input.py` — one-time in-memory codes only. Durable secrets are
  refused `no_secure_custody`.
- `secure_custody.py` — `CustodyBackend` protocol, `CustodyRegistry`
  (refuses any backend not `keystore_backed is True`), `OWNER_DECISIONS`
  (Slice 103: three CLOSED), `APPROVED_DURABLE_TYPES` (site-bound
  service login + API key only), `durable_allowed()` still returns
  False in the shipped state because no backend is registered.
- `SHIPPED_CUSTODY` has no backend registered.
- `android_bridge.secure_custody_status()` → `available=False`,
  `keystore_backed=False`, `reason=no_secure_custody`.
- `KeystoreCustody.kt` exists (Slice 99): an AES-256-GCM
  AndroidKeyStore helper whose key spec now encodes the closed
  per-use biometric decision. It is deliberately NOT registered:
  registration needs the BiometricPrompt crypto flow plus a real
  device proof, neither of which exists yet.

## Proposed architecture (Kotlin side, not implemented)

1. **`JumiKeystoreCustody.kt`** (new, future slice) — a Kotlin class that
   owns an Android Keystore key:
   - `KeyGenParameterSpec` with `setUserAuthenticationRequired(true)`
     (per-use biometric) or `false` (session unlock) — **owner decision 1**.
   - AES-GCM key, `setInvalidatedByBiometricEnrollment(true)`.
   - `put(kind, site, value) -> handle`: encrypts the value with the
     Keystore key, stores ciphertext + IV in app-private storage, returns
     an opaque handle (never the value).
   - `get(handle) -> value`: decrypts only after the unlock policy is
     satisfied.
   - `delete(handle) -> bool`.
   - `keystore_backed = true` only when the key is a real Android
     Keystore / StrongBox handle.
2. **Bridge surface** — a host-invoked Python function that registers the
   Kotlin backend into `CustodyRegistry` (one backend, fail-closed). No
   chat-transcript reachability.
3. **Gate** — `durable_allowed()` stays False until all three owner
   decisions are closed. `SecureInputBox.submit` already stores via
   `backend.put` before the consumer runs (Slice 95) and rolls back on
   consumer failure.

## Owner decisions — CLOSED 18 Dec 2026 (Slice 103)

The owner ordered the remaining work completed on 18 Dec 2026,
closing the three decisions with the previously recorded
recommended package:

| Key | Decision | Options |
|---|---|---|
| `unlock_policy` | per-use unlock / biometric vs session unlock | per-use biometric (stronger, more friction) vs session unlock (one prompt per session) |
| `backup_recovery` | backup loss accepted vs recovery passphrase | accept loss (no backup) vs recovery passphrase (adds a secret to protect) |
| `allowed_secret_types` | which durable secrets may be stored | **proposed:** site-bound service login + API key only. Bank, non-Google email password, SSN stay refused |

`OWNER_DECISIONS` in `secure_custody.py` was **not** modified.

## What is explicitly forbidden

- No Python plaintext store, no key-in-file store, no base64 blob.
- No fake custody claim; `keystore_backed` must be a real Keystore handle.
- No lifting of the existing refusal classes (bank, non-Google email
  password, tax/social number).

## Pairing relay options (owner decision — nothing built)

`pairing_link.py` ships `jumi://pair?e=...` as `plain_handoff`,
`encrypted=False`, `e2e=0`. No cloud relay, account, server or socket
exists. If a relay is ever wanted, the owner must choose:

| Option | What it needs | Trade-off |
|---|---|---|
| No relay (shipped) | manual QR / copy / file handoff | no server, no account; user carries the link |
| Self-hosted relay | a server the owner runs | hosting cost, trust in that server |
| Hosted relay | a third-party account + server | account, trust, hosting model |

Peer E2E stays configured + pinned only. Plain sync is never labelled
encrypted. No two-phone/device claim without real devices.


## Slice 103 update (18 Dec 2026) — decisions closed, custody still not registered

- `unlock_policy`: CLOSED — per-use unlock, biometric-bound. The
  Kotlin key spec gains `setUserAuthenticationRequired(true)` and
  `setInvalidatedByBiometricEnrollment(true)`.
- `backup_recovery`: CLOSED — backup loss accepted with a loud
  warning; no recovery passphrase in v1.
- `allowed_secret_types`: CLOSED — site-bound service login + API
  key only. Bank, non-Google email password and SSN stay refused.
  `APPROVED_DURABLE_TYPES` in `secure_custody.py` equals the
  previously proposed tuple; the old proposed name is kept for
  compatibility.
- Shipped state is unchanged where it matters: `SHIPPED_CUSTODY` has
  no backend registered, `keystore_backed` stays False, and the
  shipped box still refuses durable secrets with
  `no_secure_custody`. A closed decision stores nothing by itself.
- Still missing before any registration: the BiometricPrompt crypto
  flow around decrypt on device, and a real Pixel/device proof.
  Until both exist, claiming active custody would be a fake claim.
- Pairing/relay decision also confirmed at the same closure:
  `plain_handoff`, `encrypted=False`, `e2e=0`, no relay yet.
- Learning decision confirmed at the same closure: `session_time`
  only; `background_daily` stays owner_approval_required /
  scheduler_not_shipped.


## Slice 104 update (18 Dec 2026) — Keystore custody registered behind BiometricPrompt

- Owner order: finish every remaining problem from the Wabi side.
  The BiometricPrompt flow that Slice 103 left missing is now built
  and registered, under the already-closed recommended decisions
  (per-use biometric-bound unlock; backup loss accepted with a loud
  warning and no recovery passphrase in v1; site-bound service
  login + API key only).
- Kotlin `KeystoreCustody.kt` (original Jumi code, framework APIs
  only, no new dependency): AES-256-GCM AndroidKeyStore key with
  `setUserAuthenticationRequired(true)` and
  `setInvalidatedByBiometricEnrollment(true)`; framework
  `BiometricPrompt` with a CryptoObject around a prepared cipher;
  a one-shot authenticated-cipher stash (60s freshness, consumed
  on first use, wrong mode refused); and an app-private JSON
  ciphertext store (`jumi-custody-store.json` in filesDir).
  `custodyEncrypt`/`custodyDecrypt` throw
  `custody_not_authenticated` without that fresh stash.
- Python `HostKeystoreCustodyBackend` in `secure_custody.py` adapts
  the Kotlin bridge (custodyKeystoreBacked /
  custodyBiometricAvailable / custodyEncrypt / custodyDecrypt /
  custodyStore / custodyLoad / custodyDelete), validating kind,
  site and value length and refusing bank / non-Google mail /
  tax-social sites even if a caller bypasses the box classifier.
  `register_host_custody_backend` clears then registers into the
  shipped registry; `CustodyRegistry.clear()` supports
  reconfigure/close. Status gains `registered` and
  `biometric_bound` booleans (no secret, no handle).
- Bridge wiring: `_SECURE_INPUT_BOX = SecureInputBox(custody=
  _SHIPPED_CUSTODY)`; `configure_storage` gains `custody_bridge`
  as the 9th positional argument after `local_notes_dir`;
  `close_storage()` clears the shipped registry. Both Kotlin hosts
  pass the `KeystoreCustodyHolder` singleton. Host test installs
  without a bridge keep the honest refusal
  (`available=False`, `no_secure_custody`, `keystore_backed=False`).
- Secure sheet: MainActivity stores the reply kind and, for
  `durable_secret` submits only, runs `authenticateForEncrypt`
  first; biometric success submits through the existing box (which
  stores via custody before the consumer), error/cancel cancels
  the pending request and stores nothing. The manifest declares
  `USE_BIOMETRIC` and fingerprint `required=false`. The prompt
  subtitle carries the loud backup-loss warning.
- Honest limits kept: no device/Pixel proof yet (later, by the
  owner); no shipped UI step currently begins a `durable_secret`
  request (only the `pairing_sas` one-time-code target exists), so
  the capability is wired through the box API plus this sheet gate,
  not a new product step; `backend.get()` fails closed unless a
  host UI first authenticates a decrypt cipher for that payload,
  and no retrieval UI step exists yet; encrypt uses the
  just-authenticated cipher promptly after biometric success.
- Unchanged: learning stays `session_time` only (no scheduler
  shipped); pairing stays `plain_handoff`, `encrypted=False`,
  `e2e=0`, no relay; bank / non-Google email password / SSN still
  refused; THIRD_PARTY_NOTICES.md unchanged.

## Slice 105 update (18 Dec 2026) — durable-secret product step shipped over Slice 104 custody

- Owner order: install everything not yet installed, in safe
  recommended scope. The capability Slice 104 wired through the box
  API now has its product step: `DURABLE_SECRET_TARGETS` in
  `secure_input.py` registers exactly `site_bound_service_login`
  ("Service password") and `api_key` ("API key"), and
  `SecureInputBox.request_durable_secret(kind, site)` begins a
  `durable_secret` request for those kinds only - anything else
  refuses `unknown_durable_kind`. Values are bounded to 4096
  characters, aligned with the custody backend limit.
- The bridge gains `secure_input_request_durable_secret`,
  `secure_custody_entries` (metadata list: handle/kind/site lines
  only, carried by the separate `CustodyEntriesReply`) and
  `secure_custody_retrieve` (the value in the separate
  `CustodyRetrieveReply`, flat reply for the owner's own panel only
  - it never enters chat, audit, status or memory).
- MainActivity gains the owner vault panel: save goes through the
  existing secure sheet behind the Slice 104 `authenticateForEncrypt`
  gate; retrieve runs `authenticateForDecrypt` first and only then
  calls the retrieve seam, so `backend.get()` still fails closed
  (`custody_retrieve_failed` / `no_secure_custody`) whenever no
  fresh biometric-authenticated cipher is stashed.
- Refusal classes are unchanged at both layers: bank, non-Google
  email password and tax/social sites stay refused by the box
  classifier and by the custody backend; hosts without a custody
  bridge keep the honest `no_secure_custody` refusal.
- Unchanged by this slice: per-use biometric-bound unlock and the
  loud backup-loss warning from the closed owner decisions; no
  device/Pixel proof is claimed (later, by the owner);
  THIRD_PARTY_NOTICES.md unchanged.
