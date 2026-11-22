# Jumi — Build and Artifact Inventory

**Snapshot:** 2026-11-22

## CI

Workflow: `.github/workflows/android-build.yml` (11,997 bytes, blob
`f2306b35b237149beeb7a1cb7684643afd6caec0`).
Jobs: `test`, `build`, `lite`.

| Run | Commit | Result |
|---|---|---|
| 44925477268 | `a21041d` (versionCode 6) | SUCCESS |
| 44918982292 | `f208fc5` | SUCCESS |
| 44918962959 | `149bb15` | SUCCESS |
| 44918913682 | `e39a882` | FAILURE (workflow file was a placeholder at that commit) |
| 44897691361 | `6583120` | SUCCESS |
| 44897645218 | `0c52184` | SUCCESS |

Total workflow runs on record: 34.

## Latest CI artifacts (run 44925477268, commit a21041d)

| Artifact | Size (bytes) | SHA-256 (artifact zip) | Expires |
|---|---|---|---|
| `jumi-voice-debug-apk` | 308,519,262 | `cc2ef02a92480fbff90faaf5961c4d65cd8f5c4f3ffc5e47fbfe1d5f6f0b35fd` | 2026-12-21 |
| `jumi-voice-debug-apk-lite` | 76,906,308 | `7189b2cbc552a560154e13d8a1b0700d2ec61a29b406a3dd3e6d5d05c24c419e` | 2026-12-21 |
| `test-logs` | 2,388 | `02be1a89b4e25d04028683058d30ff6367bfb9afbc9bda9dfd15dfd90d576ada` | 2026-11-28 |
| `build-logs` | 2,632 | `fdb19cfb29142fbc96da0c0c4e70acb5c5e9cc8c4a3a7f4dbfff1e0c5fd3ceb0` | 2026-11-28 |

**Note:** the SHA-256 above is the hash of the *artifact ZIP*, not of the APK
inside it. The APK hash must be computed after extraction.

## APK builds (from reports and Drive)

| Build | versionCode | versionName | Size | SHA-256 | Source |
|---|---|---|---|---|---|
| dev33 | 3 | 4.0.0-dev33 | 504,936,374 | `dc2a99089354847d75649be8659105e0b20417e51d2aaab5708c875e8d7cfd60` | GitHub Release `m4-voice-fix-apk` |
| dev34-lite | 4 | 4.0.0-dev34-lite | 111,400,093 | not recorded | Drive |
| dev35 | 5 | 4.0.0-dev35 | 111,402,513 | not recorded | Drive |
| dev36 | 5 | 4.0.0-dev36 | 111,406,545 | not recorded | Drive |
| dev37-lite | 5 | 4.0.0-dev36 (bug) | 111,406,545 | not recorded | Drive |
| **dev37b-vc6** | **6** | **4.0.0-dev37-lite** | **111,406,545** | `e2d1270747d96660edc0f5bd9f318c287afa16e1ec58515f6d6819fe111a01ec` | Drive `1K_idEt4SxEm2P0PZYphTkHG7dI_dHKjK` |

**dev37b-vc6 is the current candidate working build.** It is the only build
with `versionCode 6`, which is what makes it installable over dev36/dev37.

## Model / asset inventory (from ASSET_SHA256SUMS.txt)

| Asset | SHA-256 |
|---|---|
| `asr/en/decoder.onnx` | `710ccf890e10f3faa15f51ec346081a2723c9f3adb6e4da81c6573a5a6f877fb` |
| `asr/en/encoder.onnx` | `8bdac288f369aa94ee2194059238c465ed82ea9d47ee8fa4a8c0a891873e462f` |
| `asr/en/tokens.txt` | `306cd27f03c1a714eca7108e03d66b7dc042abe8c258b44c199a7ed9838dd930` |
| `asr/bn/decoder.onnx` | `a183a765346a050c8577dc947cb96e69beecb8a83a73ebef48ad0cdd387e18df` |
| `asr/bn/encoder.onnx` | `43d5bdfc8e956c8137b8652fca347a4deb8ae6742cc0a2840db47c02a5c4cd4a` |
| `asr/bn/joiner.onnx` | `bd9d5b3a02b0550fc09e55f222dce6ac72d38396b5c5087c462d67d0cb840fb4` |
| `asr/bn/tokens.txt` | `8edb5b3ef2587207c86cc3966f3f729ec3845250d3b040e5ba916ce935fcae2b` |
| `kws/encoder-...int8.onnx` | `408bbd740838c42d5bf6d1c5b80b3c88b616c7860b92d980328b5b068c76ae48` |
| `kws/joiner-...int8.onnx` | `190d4067b4cc20b72a42a1916e69d9205200fb7051a427ebb1bc72a69207dc1` |
| `kws/keywords.txt` | `da5b9b00bef065d3c38a64fcc65caf8490417cfdc0922cc50a127a8dcd5047e1` |
| `kws/tokens.txt` | `2d3f32311f9b692b964da3c90e830258d3e78e013cb0c992dbfb15cd5a1a71b0` |

Models are **not** in Git. `scripts/fetch_deps.sh` downloads and verifies them
at build time. The lite build deletes `assets/asr/en/` (375 MB).

## Size breakdown (from dev34 analysis)

| Component | Size |
|---|---|
| `assets/asr/en/` | 375 MB |
| `assets/asr/bn/` | 74 MB |
| `lib/` | 45 MB |
| `assets/kws/` | 6 MB |
