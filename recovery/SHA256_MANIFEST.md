# Jumi M0–M3 — Artifact Hash Manifest

All values produced on 2026-11-22 by hashing the actual files in this session.

## Recovery pack

```
3faa77266b683c0f0b24135332ba461b6726756011e4319159573ec70d1c799a  Jumi_M0-M3_Recovery_Pack_2026-11-22.zip   (945668 B)
```

## Pack members (all verified against SHA256SUMS_RECOVERY_PACK.txt)

```
5a75ff5695a1650621eca721708490d5ffc9434c14cd2f6ebe5502351fbfa7cf  jumi-m0-clean-foundation-v0.2.0.zip          (20900 B)
fea9007411203733ffc079bf80e5d6b5f34b3e5adfb0aab004a2eae676e14d31  jumi-m0-local-baseline.bundle                (17627 B)
43b74d259f341793f1ee3a775bf3770798c33f0cb6dd7ad8c8ec44c46291ce4b  jumi-m0-release.sha256                        (198 B)
559b92639c1b906e509a9e14db9b8a8720c9d1d2d5964e4460ddc2805a73dc72  jumi-m1-local-core-v1.0.0.zip                (56384 B)
5248fb7582905bfa7aec645fd1bd3b9cd84a2d5b0f382c2a5295820cdcccfd0a  jumi-m1-local-baseline.bundle                (53307 B)
4fefd7f091e1563dc70a1a52e5ed41125745e84eefe5f3c55bc8c9782126f61e  jumi-m1-release.sha256                        (300 B)
9341967177c44f5dfc9f76e059fdfdcfe1e0cb9c060bec9a363ae7d5898540f6  jumi-m2-brain-integration-v2.0.1.zip         (244539 B)
b9ae1a4dc5e1e68c224495af3d332f3b35b89e0dc6d78d6ae797265cc652b9e7  jumi-m2-v2.0.1.sha256                         (404 B)
096c17209cd9d0842850d89d983e86159d43b08913d1226742c0bd061467f438  jumi-m3-skills-foundation-v3.0.0-approved.zip (458697 B)
1012c83153eea6dd8eda3ad05ad827293cba47f646b5f753947a206cc761f935  jumi-m3-skills-foundation-v3.0.0-approved.bundle (134686 B)
5d447bf0a2a43e20993fd643e86fe1c2a95d6049673148991abf1d819c8f23fc  jumi-m3-v3.0.0-approved.sha256                 (552 B)
```

## Nested artifacts (verified inside their parent ZIP)

```
6580b712e0cdef34a6134d72b3f93ac9b3c7cea781620806b0df60e6dad1907b  M2 dist/jumi-m2-brain-integration-v2.0.1.bundle
47007039c04d8c8444f8e0cd0d5ce241dcb658d90a26f5c539e2eb1262188b51  M2 dist/jumi_core-2.0.1-py3-none-any.whl
e9b742f91375613c09abec59cfd6783b6f2311cf6aa36597693638c9ad0e27e7  M3 source/jumi-m3-skills-foundation-v3.0.0-source.zip
596396eb1f507058c6752031c56dbb3e59a861ec528c4b4f15367791d16a09fa  M3 dist/jumi_core-3.0.0-py3-none-any.whl
```

## Missing artifact

```
9794bdf3234038265643e5a975c114ebda508a832910161d907becacc5f540dc  jumi_m1_local_core-1.0.0-py3-none-any.whl   ← NOT PRESENT (see D-3)
```

## Git blob SHAs — proof of byte-exact restore

If a restored file's blob SHA matches these, it is byte-identical to the
approved release. Use `git ls-tree -r <ref>` to check.

### M3 approved — `src/jumi_core/`

```
1b7f003a3a1d1ac0c96636bf6165a91b9d3eae7c     759  src/jumi_core/__init__.py
d41e619558895f59db5de9bb07f1f0d691cd2b6c   45259  src/jumi_core/agent_runtime.py
1c90555cd1f3e8c5aed94927d88221de5f3794b7   30167  src/jumi_core/application.py
29cf3fae68508bd84c9fae222c31f328175bf3c5    1649  src/jumi_core/brain_adapter.py
608c153a9066987d07f8c952bffc6b09155cb49b    9039  src/jumi_core/data/plan.schema.json
9686c2014e48d26d1db475be817e4f5b1cd36667   21798  src/jumi_core/execution_contract.py
cf2658c3e5a8e944e7378ea94943b45b5a232bb9   16349  src/jumi_core/notes.py
59c3157324d45614fd5217beef2b0b04f0f143d7   21450  src/jumi_core/openai_compatible_brain.py
6be72ae1941771078d290a027120e5b20f0e9cd0     761  src/jumi_core/skills/__init__.py
b4856a397914f0a7d397a69f1cc3567b2f3b000b    6143  src/jumi_core/skills/registry.py
d6777296df0ab6f6c05aa7eff35c08bd6a6cbb6a   21274  src/jumi_core/skills/reminders.py
cdd67361fad7858af97e4f874922120453428bf6   16455  src/jumi_core/skills/workspace.py
```

### M3 approved — `tests/`

```
370b3421cc37f9a658e8918da15efce09abb5fdc    6775  tests/test_agent_runtime.py
6560c35478a9c7a4692c0bac925f9f79148d4de9    8708  tests/test_consolidated_security.py
9349a755de65d6b98b8eef43c6217c4e6b464098    2413  tests/test_execution_contract.py
8052c19be009213afeec4692c29545429c2a1575   16122  tests/test_m0_plan_integration.py
78c44aeaa36070806674f3853ac216d758667a3c   19410  tests/test_notes.py
e57066958cd8dc7870fa0485b1c99b66396f5f94   27053  tests/test_openai_compatible_brain.py
3accb3067a2796c57ac125b420da86e7a912d730   34821  tests/test_skills.py
```

### M3 approved — schema and docs

```
608c153a9066987d07f8c952bffc6b09155cb49b    9039  schemas/plan.schema.json
a37d7a5d012fba4e5fb92bde7fc35086cdb70c9d    1956  docs/M3_FOUNDER_ACCEPTANCE.md
0f75a542b480423d7afbf6ef35359617f279cbc6    5380  verification/M3_FINAL_AUDIT.md
742f1da24637d2029916f966ff67326a215d1282     433  pyproject.toml
```

### M2 v2.0.1 — key files

```
1592410680b1966dac50c7fca16b4cdeab23808e   34409  src/jumi_core/agent_runtime.py
4015095ede56ddf4d5cbee58b3c268bf2b09b3ee   17719  src/jumi_core/application.py
e32dcf5346b4198c768fc0a06a6342921fb36a4d   18405  src/jumi_core/openai_compatible_brain.py
671ee035c5f68330861d4e7df1533fe9eadc1d3d     391  pyproject.toml
```

### M1 v1.0.0 — key files

```
1592410680b1966dac50c7fca16b4cdeab23808e   34409  src/jumi_core/agent_runtime.py
4015095ede56ddf4d5cbee58b3c268bf2b09b3ee   17719  src/jumi_core/application.py
29cf3fae68508bd84c9fae222c31f328175bf3c5    1649  src/jumi_core/brain_adapter.py
bb779e1b1d1feed9e63c60fb60b725513d97f6b5     320  pyproject.toml
```

### M0 v0.2.0 — key files

```
608c153a9066987d07f8c952bffc6b09155cb49b    9039  schemas/plan.schema.json
ecbb456e67c209141337f51724a0f036c4140c21    2983  scripts/check_foundation.py
059e70c95478a826694493e570913f5c025bb46f    4246  tests/test_foundation.py
9486e9c8959a7459f34091a41e546e758a43a1be      20  requirements-dev.txt
```

> Note: `schemas/plan.schema.json` has the **same blob SHA**
> (`608c153a…`) in M0, M1, M2 and M3. The plan schema never changed across
> four milestones — that is a real, verifiable fact, not a copy error.

## Source snapshots (tar.gz, for convenience)

```
da7fb38f1320708e528a4425c91c7c4517547f02ce992342ef1e65125cd45062  jumi-m0-foundation-v0.2.0-src.tar.gz
 dcfa48ace5c34be57e2b5b3a80123287a246fed04a6f1549c1adbd366d7070a2  jumi-m1-local-core-v1.0.0-src.tar.gz
9c0a82c073c35eab0783beecbc7683678d9f366c494b217d526ae8db9fef5583  jumi-m2-brain-integration-v2.0.1-src.tar.gz
f15a6314739eefd62d799705da3bfc3fd79c9b32e2945cb187c08b954ab1d974  jumi-m3-skills-foundation-v3.0.0-approved-src.tar.gz
```

These are derived from the verified trees (`.git`, `__pycache__` and
`.pytest_cache` excluded). They are a convenience copy — the **bundles** are the
canonical artifacts because they carry the commit history.
