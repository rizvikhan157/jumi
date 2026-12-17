# Secure box — Android Keystore custody design (Slice 97, design only)

**Status:** design + owner decisions. **No code was added, no custody is
claimed, and the shipped refusal `no_secure_custody` is unchanged.**

## Current shipped state (verified)

- `secure_input.py` — one-time in-memory codes only. Durable secrets are
  refused `no_secure_custody`.
- `secure_custody.py` — `CustodyBackend` protocol, `CustodyRegistry`
  (refuses any backend not `keystore_backed is True`), `OWNER_DECISIONS`
  (three OPEN), `durable_allowed()` returns False while any is open.
- `SHIPPED_CUSTODY` has no backend registered.
- `android_bridge.secure_custody_status()` → `available=False`,
  `keystore_backed=False`, `reason=no_secure_custody`.
- No Kotlin Keystore code exists in the repo.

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

## Owner decisions — all OPEN, none chosen here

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
