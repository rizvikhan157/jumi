# P6 — Windows Pairing Foundation (Read-Only Audit + Design)

**Branch:** `p6/windows-pairing-foundation` (created from `main` @ `861cbe2`)
**Date:** 2026-11-22
**Status:** DESIGN ONLY — no code written, no source changed, no security relaxed

---

## 1. Read-only architecture audit

### 1.1 What exists today

There is **no** host/desktop component in the repository. `main` contains
`platform/android-voice/` (Kotlin) only; the M0–M3 Python core lives in the recovered
archives and the D-A spike. Therefore P6 is **greenfield**: there is no existing pairing
code to audit for vulnerabilities, and nothing to preserve.

What *does* constrain the design is the local security architecture:

| Component | Property that P6 must not break |
|---|---|
| `AgentRuntime` | instruction → typed plan → permission → execute → verify → log; Android must **not** bypass it |
| `SkillRegistry` | static, immutable, compiled-in; no dynamic loading |
| `ActionLogger` | redacted JSONL; user payload must not reach the log |
| `NoteStore` / `WorkspaceFileStore` / `ReminderStore` | atomic writes; path + symlink protections; bounded to one directory |
| Permission binding | `plan_id` + `plan_digest` binding; single-use confirmation tokens |

**Non-negotiable for P6:** a paired Windows host is an *untrusted peer* that may submit
**instructions**, never plans, never permissions. It must go through the exact same
`AgentRuntime` boundary as a local voice utterance. A remote caller must never be able
to name a tool, assert a risk label, or pre-approve its own action.

### 1.2 Threat model

| # | Threat | Mitigation direction |
|---|---|---|
| T1 | Unpaired device submits instructions | Pairing required; unpaired = reject before plan creation |
| T2 | Stolen/stale credential replayed | Per-device key + monotonic nonce + short-lived session tokens |
| T3 | Eavesdrop on the LAN | Mutual TLS; no plaintext; no downgrade |
| T4 | MITM / endpoint substitution | Certificate pinning to the paired device's public key |
| T5 | A paired host escalates beyond granted scopes | Scope-limited grants; per-scope revocation; runtime re-checks |
| T6 | Remote caller bypasses confirmation | Confirmation stays local & device-bound; remote **cannot** self-confirm |
| T7 | Remote caller reads private data | Explicit per-scope sharing; default deny; audit every remote call |
| T8 | Replay of a confirmation token | Single-use tokens, already the model; bind token to device + plan digest |
| T9 | Host impersonates the phone | Mutual authentication — both sides prove identity |
| T10 | Silent pairing (user unaware) | Pairing requires an on-device, out-of-band confirmation code |

---

## 2. Design

### 2.1 Device identity

* Each device generates a keypair **on-device**, non-exportable where the platform
  allows (Android Keystore; Windows TPM/DPAPI).
* `device_id` = SHA-256 of the public key (self-certifying; no registry needed to
  verify).
* No shared secret is ever shipped, and no key is stored in the repository.
* Human-readable `device_name` is a label only — never trusted for authorisation.

### 2.2 Pairing

1. Phone displays a short-lived pairing code (e.g. 6 digits, TTL 120 s — matching the
   existing `CONFIRMATION_TTL_SECONDS` convention).
2. Windows host presents the code **plus** its public key over a TLS channel.
3. Phone shows the host's fingerprint **on the phone screen**; the user approves
   locally. (Defeats T10 — the phone is the authority, not the host.)
4. Phone stores the host's public key + granted scopes; host stores the phone's public key.
5. Both sides pin the other's key (defeats T4).

### 2.3 Authentication and session

* **Mutual TLS** with the pinned keypairs.
* Session token: short-lived (minutes), bound to `device_id` **and** a session nonce.
* Every request carries a **monotonic counter**; the receiver rejects any counter it has
  already seen (defeats T2 replay).
* Tokens are never written to the audit log.

### 2.4 Authorisation scopes

Proposed scopes map onto the existing `permission_scope` vocabulary so there is one
policy language, not two:

| Scope | Grants | Default |
|---|---|---|
| `pairing.manage` | add/remove paired devices | deny |
| `notes.read` | read/search notes | deny |
| `notes.write` | create notes | deny |
| `reminders.write` | create reminders | deny |
| `workspace.read` | read workspace files | deny |
| `task.delegate` | submit an instruction for execution | deny |

**Default deny.** A newly paired host has `pairing.manage` only; every data scope must
be granted explicitly and is independently revocable.

### 2.5 The execution path (the part that matters)

```
Windows host
   │  instruction (text) + session token + nonce + scope request
   ▼
mTLS termination  →  identity check  →  replay check  →  scope check
   ▼
AgentRuntime.run(instruction)      <-- identical boundary to local voice
   ▼
permission → execute → verify → redacted audit (with origin=device_id)
   ▼
result  →  back to host
```

* The host **cannot** supply a plan, a tool name, a risk label, or a confirmation.
* Any action that requires confirmation triggers a prompt **on the phone**. The host's
  request stays pending; the host cannot approve it.
* File/note paths remain resolved by the local stores — the host never supplies an
  absolute path.

### 2.6 Revocation

* Revoke a single scope, a whole device, or all devices.
* Revocation is **local and immediate** — no network round-trip to take effect.
* Revoked devices fail closed; in-flight sessions are dropped.
* Revocation events are audited (without secrets).

### 2.7 Encrypted communication

* mTLS only; **no** plaintext fallback and no protocol downgrade (defeats T3).
* Certificate pinning to the paired public key; a changed key requires re-pairing.
* No bearer tokens in URLs, query strings, or logs.
* Transport payloads bounded, mirroring the adapter's existing limits (128 KB request /
  2 MB response) so a hostile peer cannot exhaust the phone.

---

## 3. What must NOT change

| Invariant | Why |
|---|---|
| `AgentRuntime` remains the only execution path | Non-negotiable security architecture |
| Confirmation is local and device-bound | A remote peer must never self-approve (T6) |
| Permission binding via `plan_id` + `plan_digest` | Prevents swap-after-approval |
| Single-use confirmation tokens | Replay defence |
| Audit log stays redacted | Privacy principle |
| No dynamic skill loading | Remote input must not become code |

---

## 4. Open questions for the founder

1. **Transport discovery** — manual IP entry, mDNS, or a relay? mDNS is LAN-only and
   leaks presence; a relay reintroduces a third party.
2. **Team Mode relationship** — is a paired Windows host a *device of one user* or a
   *second member*? This changes the identity model (device vs. principal).
3. **Is the host a peer of the phone, or a peer of the user?** Revoking the phone's
   device should not necessarily revoke the user's other devices.
4. **Windows packaging** — tray app, service, or CLI? A service can run without a
   signed-in user, which weakens "the user is present" assumptions.
5. **Scope granularity** — is `task.delegate` (submit *any* instruction) acceptable, or
   must every instruction be scoped per-tool?

---

## 5. Status

* Design only. **No implementation started.**
* No source file created or modified; this branch adds one document.
* `AgentRuntime` security is neither weakened nor touched.
* Blocked on founder answers to §4 before implementation.
