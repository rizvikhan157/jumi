# Security Policy

Jumi is developed in the open on the `feat/jumi-beast-architecture`
branch of this public repository. `main` only receives work after the
branch checks pass. There is no supported release channel yet, so
fixes land on the feature branch first.

## Reporting a vulnerability

Please report suspected vulnerabilities privately through GitHub:
**Security → Report a vulnerability** (private vulnerability
reporting) on this repository. Do not open a public issue with
exploit details, and never include real tokens, packet bodies,
private keys or personal data in a report.

What helps a report land fast: the affected file/component, the
branch/commit you tested, exact steps to reproduce, and the impact
you observed. Acknowledgement is best-effort - this is a small
solo project, but reports are read and confirmed issues are fixed
on the feature branch with tests before any merge.

## Handling rules baked into the code

- **Relay (protocol v3):** the Cloudflare mailbox worker
  (`tools/cloudflare-relay/worker.js`) requires
  `Authorization: Bearer <RELAY_TOKEN>` on every mailbox operation.
  `RELAY_TOKEN` is a Worker secret set with
  `wrangler secret put RELAY_TOKEN` - it must never be committed,
  pasted into chat, or baked into an APK. If the secret is unset the
  worker fails closed (503) and serves no mailbox traffic. The
  Android client sends the token only from owner configuration and
  never echoes it in status output.
- **Packets stay opaque:** the relay only ever carries allowlisted
  `jumi_e2e` envelopes (ciphertext + nonce + fingerprints). No
  plaintext path exists in the transport by construction.
- **URL checks fail closed:** fetched https URLs reject embedded
  credentials (including empty-userinfo `https://@host`), non-443
  ports, private/loopback/reserved IP literals, and hostnames that
  resolve to non-public addresses. Redirects are re-validated per
  hop. Honest limit: validation is check-then-connect, so DNS
  rebinding between check and connect is narrowed, not eliminated.
- **Secrets on device:** durable secrets belong in the Android
  Keystore custody surface (site logins and API keys only); bank,
  non-Google email and tax/identity numbers are refused by design.
  Snapshot encryption on-device still depends on the cryptography
  wheel being present in the build; shipped hosts honestly report
  `snapshot_encrypted=False` when it is not - treated as a known
  separate bridge item, not a silent pass.
- **No secrets in this repo:** model binaries, KV namespace ids in
  production, relay tokens and signing material are never committed.
  Download steps in CI verify SHA-256 (e.g. the pinned Kotlin
  compiler) before use.

## Out of scope

- Deployments the owner runs themselves (their own relay endpoint,
  KV namespace and token rotation) - the code fails closed when
  they are misconfigured, but operating them is the owner's.
- Third-party services Jumi talks to (GitHub, Cloudflare, model
  hosts) - please report those to the respective providers.
