# Jumi M0–M3 — Restore Procedure

How to reconstruct the exact milestone history from the preserved archives.

## Where the archives live

Two independent copies exist. Either is sufficient.

1. **GitHub** — `recovery/originals/` on branch `recovery/m0-m3-2026-11-22`
   (the three Git bundles, byte-exact).
2. **Artifact storage** — the eight files listed in `SHA256_MANIFEST.md`.

Always verify a hash before trusting a copy.

## Step 1 — Verify the archive you have

```bash
sha256sum -c SHA256SUMS_RECOVERY_PACK.txt
```

All 11 lines must print `OK`. If any line fails, stop — you have a corrupt copy.

## Step 2 — Verify each bundle

`git bundle verify` needs a repository context:

```bash
git init --bare /tmp/scratch.git
cd /tmp/scratch.git
git bundle verify /path/to/jumi-m0-local-baseline.bundle
git bundle verify /path/to/jumi-m1-local-baseline.bundle
git bundle verify /path/to/jumi-m3-skills-foundation-v3.0.0-approved.bundle
```

Each must say `is okay` and `records a complete history`.

## Step 3 — Reconstruct the M1 → M2 → M3 chain

The M3 approved bundle contains the **entire** chain, including M2 v2.0.1.
You only need this one bundle for M1–M3:

```bash
git clone jumi-m3-skills-foundation-v3.0.0-approved.bundle jumi-core
git -C jumi-core log --oneline --all --decorate
```

Expected:

```
f7ea28d (m3-skills-foundation-v3.0.0-approved) docs: record founder acceptance and close M3 v3.0.0
7419bdf (m3-skills-foundation-v3.0.0)          docs(m3): record final release audit evidence
b13ac78                                        complete(m3): harden local skills foundation v3.0.0
01c3371                                        feat(m3): add bounded local skills foundation
50e1f3d (m2-brain-v2.0.1)                      chore(release): bump M2 package version to 2.0.1
9b25cf7                                        fix(security): validate localhost opt-in before endpoint parsing
c887230 (m2-brain-v2.0.0)                      Complete M2 brain integration foundation
5077eae (m1-core-v1.0.0)                       Complete Jumi M1 local core integration and verification
```

## Step 4 — Reconstruct M0 separately

M0 is a **separate root** (see `DISCREPANCIES.md` D-1). Clone it on its own:

```bash
git clone jumi-m0-local-baseline.bundle jumi-m0
git -C jumi-m0 log --oneline --decorate
# 7e74099 (m0-contract-v0.2.0) Create Jumi M0 contract baseline 0.2.0
```

## Step 5 — Verify the restore

```bash
# M0
cd jumi-m0 && python3 -m pytest tests/ -q
# expect: 22 passed

# M1
cd ../jumi-core && git checkout m1-core-v1.0.0
PYTHONPATH=src python3 -m pytest tests/ -q
# expect: 83 passed, 7 subtests passed

# M2
 git checkout m2-brain-v2.0.1
PYTHONPATH=src python3 -m pytest tests/ -q
# expect: 120 passed, 47 subtests passed

# M3
 git checkout m3-skills-foundation-v3.0.0-approved
PYTHONPATH=src python3 -m pytest tests/ -q
# expect: 192 passed, 70 subtests passed
```

**Prerequisite:** `pip install pytest "jsonschema[format]"`.
Without the `format` extra, M0 reports 1 spurious failure (D-4).

## Step 6 — Prove the restore is byte-exact

Compare against the recorded blob SHAs in `SHA256_MANIFEST.md`:

```bash
git -C jumi-core ls-tree -r m3-skills-foundation-v3.0.0-approved \
  | grep 'src/jumi_core/agent_runtime.py'
# must be: d41e619558895f59db5de9bb07f1f0d691cd2b6c
```

If the blob SHA matches, the file is byte-identical to the approved release.

## What NOT to do

- Do **not** force-push over `main` or `backup/pre-handover-2026-11-22`.
- Do **not** move or re-create the approved tags.
- Do **not** "fix" M0's orphan root by rewriting history.
- Do **not** commit the `.bundle` files into a branch that CI builds from —
  they are archives, not source.
