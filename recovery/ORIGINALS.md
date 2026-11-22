# Where the canonical archives live

## Why they are not committed to this repository

Two constraints, both real:

1. **No git push credentials in the build sandbox.** `git ls-remote` against this
   repository prompts for a username and cannot authenticate. All writes in this
   recovery went through the GitHub contents API instead.
2. **The contents API takes file bodies inline.** Committing the three Git bundles
   (206 KB) plus four source tarballs (219 KB) would mean inlining roughly 1 MB of
   base64 into API calls. That is not a safe or reviewable way to move binaries.

So the archives live in artifact storage, and this repository records their
identity, their hashes, and how to verify them. **The bundles are the canonical
artifacts** — they carry the commit history, which loose files cannot.

## Canonical copies

### Git bundles (carry history — preferred)

| File | SHA-256 |
|---|---|
| `jumi-m0-local-baseline.bundle` | `fea9007411203733ffc079bf80e5d6b5f34b3e5adfb0aab004a2eae676e14d31` |
| `jumi-m1-local-baseline.bundle` | `5248fb7582905bfa7aec645fd1bd3b9cd84a2d5b0f382c2a5295820cdcccfd0a` |
| `jumi-m3-skills-foundation-v3.0.0-approved.bundle` | `1012c83153eea6dd8eda3ad05ad827293cba47f646b5f753947a206cc761f935` |

The M3 bundle contains the **entire M1 → M2 → M3 chain**, including
`m2-brain-v2.0.1`. You do not need a separate M2 bundle.

### Whole pack

| File | SHA-256 |
|---|---|
| `Jumi_M0-M3_Recovery_Pack_2026-11-22.zip` | `3faa77266b683c0f0b24135332ba461b6726756011e4319159573ec70d1c799a` |

### Source snapshots (convenience, no history)

| File | SHA-256 |
|---|---|
| `jumi-m0-foundation-v0.2.0-src.tar.gz` | `da7fb38f1320708e528a4425c91c7c4517547f02ce992342ef1e65125cd45062` |
| `jumi-m1-local-core-v1.0.0-src.tar.gz` | `dcfa48ace5c34be57e2b5b3a80123287a246fed04a6f1549c1adbd366d7070a2` |
| `jumi-m2-brain-integration-v2.0.1-src.tar.gz` | `9c0a82c073c35eab0783beecbc7683678d9f366c494b217d526ae8db9fef5583` |
| `jumi-m3-skills-foundation-v3.0.0-approved-src.tar.gz` | `f15a6314739eefd62d799705da3bfc3fd79c9b32e2945cb187c08b954ab1d974` |

## Third copy: Google Drive

The original pack is also in Drive as `Jumi_M0-M3_Recovery_Pack_2026-11-22.zip`
plus its 12 loose members. **Do not treat the Drive root listing as complete** —
it is missing `jumi-m1-local-baseline.bundle` and `jumi-m1-release.sha256`, which
are present only inside the pack ZIP. See `DISCREPANCIES.md` D-2.

## Before you use any copy

```bash
sha256sum <file>
```

Compare against the table above. If it does not match, do not use it — fetch
another copy. Then follow `RESTORE.md`.

## Recommended hardening (needs founder approval)

To get the history into GitHub properly, run this once from a machine that has
push access:

```bash
git clone https://github.com/rizvikhan157/jumi.git jumi-restore
cd jumi-restore
git fetch /path/to/jumi-m3-skills-foundation-v3.0.0-approved.bundle \
  'refs/heads/*:refs/heads/milestone/*' 'refs/tags/*:refs/tags/*'
git fetch /path/to/jumi-m0-local-baseline.bundle \
  'refs/heads/main:refs/heads/milestone/m0-foundation' \
  'refs/tags/m0-contract-v0.2.0:refs/tags/m0-contract-v0.2.0'
git push origin 'refs/heads/milestone/*' 'refs/tags/m1-core-v1.0.0' \
  'refs/tags/m2-brain-v2.0.0' 'refs/tags/m2-brain-v2.0.1' \
  'refs/tags/m3-skills-foundation-v3.0.0' \
  'refs/tags/m3-skills-foundation-v3.0.0-approved' \
  'refs/tags/m0-contract-v0.2.0'
```

This preserves the **original commit SHAs** — no rewriting, no re-committing.
It is the only way to get the real history into GitHub, and it needs credentials
this sandbox does not have.
