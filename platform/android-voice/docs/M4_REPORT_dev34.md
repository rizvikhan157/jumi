# Jumi M4 — Voice Pipeline Re-Investigation Report (dev34)

**Date:** 2026-11-21
**Build:** 4.0.0-dev34-lite (versionCode 4)
**APK SHA-256:** `e8263bd40ab19c54eef2218fadfcbf67fdcf7801b2aa4fb6f88fd398e02cd693`
**APK size:** 111,400,093 bytes (106.2 MB)

---

## 1. Install failure — what was proven

The dev33 APK (`dc2a9908…7cfd60`, 481.5 MB) was examined from the inside. It is
**not corrupt and not malformed**:

| Check | Tool | Result |
|---|---|---|
| ZIP integrity | `unzip -t` | No errors, 908 entries |
| Duplicate entries | Python `zipfile` | None |
| Signature | **`apksigner verify`** | **VERIFIED**, v2 scheme |
| zipalign | `zipalign -c -v 4` | Successful |
| `resources.arsc` | header parse | STORED, 4-byte aligned |
| ABI | `unzip -l` | arm64-v8a present, aligned |
| minSdk / targetSdk | `androguard` | 26 / 34 |
| package | `androguard` | `dev.jumi.voice` |
| `testOnly` | manifest decode | absent |
| Drive copy | download + hash | byte-identical |

**Ruled out:** corruption, bad signature, wrong ABI, minSdk, testOnly,
misalignment, wrong package name, truncated download.

### The signing-key finding (this one is proven)

The two builds are signed with **different keys**:

- dev33: `a24d0883338de999601434c7e2a756b26ce1fa28ebe71642c8a5eecd3223e98d`
- dev34: `b99b5962b55c457eac5845382d180e6edc4bb330ed3646308789d950682e5f9d`

CI generates a fresh Android Debug key on every run and stores no keystore.
Android refuses an in-place update when the key differs, so **every new build
requires an uninstall first**. This is proven and is a real, recurring cause of
"App not installed" — but it does not explain a failure *after* an uninstall.

### The remaining hypothesis (NOT proven)

The dev33 APK is 481.5 MB and expands to roughly 1.1 GB installed. On a
Pixel 6 with limited free space this produces
`INSTALL_FAILED_INSUFFICIENT_STORAGE`, and Android's generic "App not
installed" dialog hides the code. This is the most likely remaining cause, but
**it is a hypothesis**. The decisive evidence is the installer's own
`INSTALL_FAILED_*` string in logcat, which has not been captured.

**Response:** a lite build was produced at 106.2 MB (see §3), which sidesteps
the size problem entirely.

---

## 2. Voice pipeline — two further defects found and fixed

Re-reading the pipeline after the install report found two defects that the
dev33 fix did not address. Both independently silence every response.

### Defect H — `speakBlocking()` returned `false` while the engine was still initialising

dev33 code:

```kotlin
if (!ready) { pending.addLast(text to locale); return false }
```

`TextToSpeech` initialises asynchronously and takes 1–3 s on a cold start. The
session saw `false`, logged a TTS failure, called `finish()`, and `onDestroy()`
called `shutdown()` which cleared `pending`. **The text was never spoken.** On a
cold start that is every session — exactly the reported symptom.

**Fix:** `speakBlocking()` now calls `awaitReady(8_000)` and only then speaks. A
not-ready engine is a delay, not a failure.

### Defect I — a new `TextToSpeech` engine per session

The session constructed `JumiTts(...)` in `onCreate()` and called `shutdown()`
in `onDestroy()`. Every session paid the full cold-start cost and raced the
initialiser, which is what made Defect H fire every time.

**Fix:** `JumiTts` is a process-wide singleton (`JumiTts.get`). The session
calls `initOnce()` and no longer shuts the engine down in `onDestroy()`.

### Previously fixed (dev33, retained)

A — TTS killed before speaking · B — blind 6 s capture window ·
C — `AudioRecord` unchecked · D — wake handoff was a no-op ·
E — `startForeground()` too late · F — wrong service class ·
G — no visible transcript.

---

## 3. The lite build

Measured payload of the full APK:

| Component | Size |
|---|---|
| `assets/asr/en/` | **375 MB** |
| `assets/asr/bn/` | 74 MB |
| `lib/` (2 ABIs) | 45 MB |
| `assets/kws/` | 6 MB |

The English ASR model is 78% of the package. The lite build removes it and
restricts to arm64-v8a (every Pixel 6 is arm64).

**Result: 106.2 MB** — a 78% reduction.

**What is lost:** English speech recognition. Bangla ASR and the wake-word
detector are both kept, and the default response language is already `bn`. If
the English model is absent, `JumiAsr.load("en")` fails and the session falls
back to the Bangla model rather than silently mislabelling a transcript.

---

## 4. Verification performed

| Check | Result |
|---|---|
| CI run 44878513468 | **SUCCESS** |
| `apksigner verify` | **VERIFIED**, v2, 1 signer |
| `zipalign -c -v 4` | Successful |
| `unzip -t` | No errors |
| ABI | arm64-v8a only |
| versionName / Code | 4.0.0-dev34-lite / 4 |
| minSdk / targetSdk | 26 / 34 |
| Fix markers in dex | `speakBlocking` 4, `awaitReady` 2, `initOnce` 6, `readyLatch` 1, `tts_init_timeout` 1 |
| Old broken marker | `tts_not_ready_queued` = **0** |
| Drive round-trip | SHA-256 **matches** |
| Unit tests | 77/77 pass |

---

## 5. What is NOT proven

1. **Installation on the Pixel 6** — no device or adb in this environment.
2. **Screen-off voice** — completely unverified. OEM- and battery-dependent.
3. **The exact install-failure cause** — hypothesis only; needs the
   `INSTALL_FAILED_*` line from logcat.
4. **Real Jumi intelligence** — `jumi_core` is not bundled in this build, so
   the session reads the transcript back. This is a pipeline proof, not
   intelligence.

---

## 6. Remaining work

1. Install and test on the Pixel 6 (user).
2. Screen-off voice — measure, do not assume.
3. Embed `jumi_core` (Chaquopy + NDK) — a build-environment change.
4. English ASR — absent from the lite build; needs a separate build if required.
5. Bangla TTS — depends on an offline `bn-BD` voice being installed.
6. **Stable signing key** — a release keystore would end the uninstall-every-time
   cycle. This is the highest-value remaining fix.

---

## 7. Security

Unchanged. No new permissions, no network access, the bridge still never plans,
picks a tool or executes, the wake phrase is still not authentication, and no
transcript is persisted to disk.
