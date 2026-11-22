# Jumi M0–M3 Recovery Record

This directory preserves the verified state of the Jumi core milestones
(M0 → M1 → M2 v2.0.1 → M3 v3.0.0 approved) alongside the M4 Android voice work
that already lives on `main`.

It was created on **2026-11-22** from the `Jumi_M0-M3_Recovery_Pack_2026-11-22.zip`
archive retrieved from Google Drive, and every claim below was reproduced locally
in a clean workspace — not copied from a previous agent report.

## Contents

| File | Purpose |
|---|---|
| `VERIFICATION_REPORT.md` | Per-milestone verification results, with actual command output |
| `REFS.md` | Exact `ref → commit SHA` map for all four milestones |
| `SHA256_MANIFEST.md` | Every recovery-pack artifact hash, as verified |
| `RESTORE.md` | Step-by-step procedure to reconstruct the history from the archives |
| `DISCREPANCIES.md` | Everything that was missing, inconsistent, or unexplained |
| `originals/` | Byte-exact copies of the original recovery-pack archives |
| `manifests/` | The pack-level and per-milestone SHA-256 manifests, unmodified |

## Read this first

The **approved M3 baseline** is tag `m3-skills-foundation-v3.0.0-approved`
→ commit `f7ea28d6602f00d317cc9c576d4ad1b467e95241`.

That tag is immutable. Do not move it, do not force-push over it, do not
re-tag it. Future work branches *from* it.

## Preservation rules for this repository

1. `main` holds the M4 Android voice pipeline. Never rewrite its history.
2. `backup/pre-handover-2026-11-22` holds the pre-recovery source snapshot.
3. `recovery/*` branches hold recovery records. Treat them as append-only.
4. Approved milestone tags are immutable. Corrections go on a new branch.
