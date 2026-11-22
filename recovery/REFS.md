# Jumi M0–M3 — Exact Reference Map

Every value below was read from the cloned bundles in a clean workspace on
2026-11-22. These are the authoritative targets for restoration.

## M0 — Clean Foundation v0.2.0

Source: `jumi-m0-local-baseline.bundle`

```
7e7409959433a2234ca17309ad8ee7e788f485bb  refs/heads/main          (HEAD)
1324b2d80e5494df822412f88bf4b99b6e83bc48  refs/tags/m0-contract-v0.2.0   (annotated tag object)
```

Root commit: `7e7409959433a2234ca17309ad8ee7e788f485bb`
Commit count: 1
`git bundle verify`: OK — "The bundle records a complete history."

> **M0 is an orphan history.** It is a standalone root commit and is NOT an
> ancestor of M1, M2 or M3. See `DISCREPANCIES.md` item D-1.

## M1 — Local Core v1.0.0

Source: `jumi-m1-local-baseline.bundle`

```
5077eaea06e3693434589a7d602319d78b387f74  refs/heads/main          (HEAD)
64b9e075e20d07949dae656ee4e7e6f7c03ed2d6  refs/tags/m1-core-v1.0.0       (annotated tag object)
```

Root commit: `5077eaea06e3693434589a7d602319d78b387f74`
Commit count: 1
`git bundle verify`: OK

## M2 — Brain Integration v2.0.1

Source: tag inside `jumi-m3-skills-foundation-v3.0.0-approved.bundle`
(also inside `jumi-m2-brain-integration-v2.0.1.zip → dist/…bundle`)

```
c887230e0e1eead49d1470ff3e5ce36badc660f8  refs/tags/m2-brain-v2.0.0
50e1f3d50b689630f4f478c24a2dc223f5bcecfc  refs/tags/m2-brain-v2.0.1  ← approved M2 baseline
```

`git log -1 m2-brain-v2.0.1`:

```
50e1f3d50b689630f4f478c24a2dc223f5bcecfc
Jumi Audit Bot <audit@jumi.local>
Sun Nov 15 18:39:20 2026 +0000
chore(release): bump M2 package version to 2.0.1
```

> The recovery pack README states the v2.0.1 bundle was "not included".
> That is **true of the Drive root listing** but **false for the pack**: the
> v2.0.1 history is present and verifiable. See `DISCREPANCIES.md` item D-2.

## M3 — Skills Foundation v3.0.0 (approved)

Source: `jumi-m3-skills-foundation-v3.0.0-approved.bundle`

```
f7ea28d6602f00d317cc9c576d4ad1b467e95241  refs/heads/m3-skills-foundation  (HEAD)
bd87eb868f394b29d0cb96f6aa855d2974fd659d  refs/tags/m3-skills-foundation-v3.0.0
 e807e212b4be930687ed0737872764d6badfe1f1  refs/tags/m3-skills-foundation-v3.0.0-approved  ← APPROVED BASELINE
    → resolves to f7ea28d6602f00d317cc9c576d4ad1b467e95241
```

Commit count: 8. `git bundle verify`: OK — complete history.

Approved commit `f7ea28d`:

```
Jumi Release Engineering <release-engineering@jumi.invalid>
Sun Nov 15 23:58:58 2026 +0000
docs: record founder acceptance and close M3 v3.0.0
```

### Full linear history of the M1→M3 chain

```
f7ea28d  (m3-skills-foundation-v3.0.0-approved)  docs: record founder acceptance and close M3 v3.0.0
7419bdf  (m3-skills-foundation-v3.0.0)           docs(m3): record final release audit evidence
b13ac78                                          complete(m3): harden local skills foundation v3.0.0
01c3371                                          feat(m3): add bounded local skills foundation
50e1f3d  (m2-brain-v2.0.1)                       chore(release): bump M2 package version to 2.0.1
9b25cf7                                          fix(security): validate localhost opt-in before endpoint parsing
c887230  (m2-brain-v2.0.0)                       Complete M2 brain integration foundation
5077eae  (m1-core-v1.0.0)                        Complete Jumi M1 local core integration and verification
```

The chain is linear — no merges, no rewritten parents. M3's approved commit
differs from the v3.0.0 tag by exactly one document:

```
 docs/M3_FOUNDER_ACCEPTANCE.md | 34 ++++++++++++++++++++++++++++++++++
 1 file changed, 34 insertions(+)
```

## Dependency consistency

| Transition | Ancestry | Diff size |
|---|---|---|
| M0 → M1 | **none** (orphan) | — |
| M1 → M2 v2.0.1 | linear | 2 commits |
| M2 v2.0.1 → M3 approved | linear | 31 files, +5241 / −163 |
