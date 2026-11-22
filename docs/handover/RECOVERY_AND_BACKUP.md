# Jumi — Recovery and Backup Record

**Created:** 2026-11-22

## Authoritative source

| Item | Value |
|---|---|
| Repository | `rizvikhan157/jumi` (private) |
| Default branch | `main` |
| HEAD at handover | `861cbe2a938e25e0530bb4affd928d044a4dbd09` |
| HEAD commit message | `docs: dev37b report — versionCode 6 rebuild, verification evidence` |
| HEAD commit date | 2026-11-21T16:43:58Z |
| Branches | `main` only (before this preservation) |
| Tags | `m4-voice-fix-dev33`, `m4-voice-fix-apk`, `jumi-m4-dev33` |
| Releases | `m4-voice-fix-dev33` (prerelease), `m4-voice-fix-apk` |

## Preservation branch

| Item | Value |
|---|---|
| Branch | `backup/pre-handover-2026-11-22` |
| Created from | `861cbe2a938e25e0530bb4affd928d044a4dbd09` |
| Verified remote | yes — `GET /git/refs/heads/backup/pre-handover-2026-11-22` returned the ref |

This branch is a **pure preservation point**. It adds only `docs/handover/`.
No application source, manifest, permission, build or CI file is changed.

## Recovery path

1. `git fetch origin`
2. `git checkout backup/pre-handover-2026-11-22` — this is the exact state of
   the project at handover, plus the handover documents.
3. To return to the working line: `git checkout main`.

If `main` is ever damaged, the recovery point is
`861cbe2a938e25e0530bb4affd928d044a4dbd09`.

## What was deliberately NOT done

- No force push.
- No branch deletion.
- No history rewrite.
- No APK or model binary committed to Git (the repo is 284 KB; APKs are
  111 MB–481 MB and belong in Releases/Drive).
- No credentials, tokens, keystores or personal data committed.

## Google Drive backups (verified to exist)

| Folder | ID | Contents |
|---|---|---|
| Jumi M4 Voice Fix - APK 2026-11-21 | `13R4lSRytVfNcymhTr8oqKSPiqlR7upFd` | dev34–dev37b APKs, guides, one Kotlin file |
| Jumi M4 Voice Pipeline Backup 2026-11-21 | `1-5XEU1REGCeOOEa5Ts8w9TVXLNIZd6KI` | `BACKUP_MANIFEST.md`, `docs/`, `logs/`, `source/` |
| Jumi M4 Dev29 Backup | `1xeJTpYZgphxlT_rKKFDks-kjghBMIwRl` | **EMPTY** — folder exists, no children |

**Caveat:** the Drive `source/` folder holds Kotlin files copied on
2026-11-21 05:11–05:13, i.e. **before** the dev37 MicGate fix. It is a
snapshot of the dev33-era source, not of HEAD. Do not treat it as a backup of
the current working source. GitHub `main` is the only current source of truth.

## Integrity notes

- Drive APK `jumi-m4-dev37b-vc6.apk` (111,406,545 bytes) is the artifact the
  DEV37B report records as SHA-256
  `e2d1270747d96660edc0f5bd9f318c287afa16e1ec58515f6d6819fe111a01ec`.
  The hash was recorded by the previous agent; this agent did not re-download
  and re-hash the 111 MB file.
- Drive `Jumi M4 Dev29 Backup` is empty and must not be counted as a backup.
