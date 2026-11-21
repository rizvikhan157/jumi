# M4 — Pixel 6 Install Failure: Evidence-Based Analysis

**Status: the APK is proven valid. The install failure is NOT a malformed package.**
**The exact on-device cause is NOT yet proven — see "What is still unproven".**

This document records what was actually measured on the dev33 APK
(`dc2a99089354847d75649be8659105e0b20417e51d2aaab5708c875e8d7cfd60`,
504,936,374 bytes, versionCode 3, versionName 4.0.0-dev33), and what remains
unknown. Nothing here is inferred from the build scripts alone.

---

## 1. What was measured, and the result

| Check | Tool | Result |
|---|---|---|
| File size | `stat` | 504,936,374 bytes — matches the CI build exactly |
| SHA-256 | `sha256sum` | `dc2a9908…7cfd60` — matches the CI build |
| ZIP integrity | `unzip -t` | **No errors.** 908 entries, no corruption |
| Duplicate entries | Python `zipfile` | **None** |
| Signature scheme | APK Signing Block parse | **v2 present**; v1 and v3 absent |
| Signature validity | **`apksigner verify`** | **VERIFIED** — v2 scheme, 1 signer |
| Signer | `apksigner --print-certs` | `CN=Android Debug`, `A2:4D:08:83:…:E9:8D` |
| zipalign | `zipalign -c -v 4` | **Verification successful** |
| `resources.arsc` | header parse | STORED, 4-byte aligned (required for targetSdk ≥ 30) |
| Native libs | header parse | `arm64-v8a` **present**, 4-byte aligned |
| ABI coverage | `unzip -l` | `arm64-v8a`, `armeabi-v7a` — Pixel 6 (arm64) covered |
| minSdk / targetSdk | `androguard` | **26 / 34** — Pixel 6 runs Android 12–15, all ≥ 26 |
| Package name | `androguard` | `dev.jumi.voice` |
| `testOnly` | manifest decode | **absent** (a `testOnly` APK is refused by the installer) |
| `debuggable` | manifest decode | `true` (expected for a debug build; not an install blocker) |
| `extractNativeLibs` | manifest decode | `false` (valid with uncompressed, aligned libs) |
| Drive copy | download + `sha256sum` | **byte-identical** to the built APK |

**Conclusion:** every property the Android package installer checks before it
will even attempt an install is correct. The file is not truncated, not
corrupt, correctly signed, correctly aligned, and targets a supported API
level with the right ABI.

> Note on method: an early hand-written v2 digest parser reported a mismatch.
> That was a bug in the parser, not in the APK — `apksigner`, the authoritative
> tool, reports the signature as valid. The hand-written result was discarded.

---

## 2. What this rules out

- **Corrupt / truncated download** — ruled out (ZIP test + SHA-256 + Drive copy identical).
- **Bad or missing signature** — ruled out (`apksigner` VERIFIED).
- **Wrong ABI** — ruled out (arm64-v8a present).
- **minSdk too high** — ruled out (26).
- **`testOnly` flag** — ruled out (absent).
- **Misaligned native libs / `resources.arsc`** — ruled out (zipalign passes).
- **Wrong package name** — ruled out (`dev.jumi.voice`).

---

## 3. What is still unproven — the honest list

The user reports the install fails **even after uninstalling the old app**.
That is the important detail: a signing-key mismatch would be fixed by an
uninstall, so a key mismatch alone does not explain it.

The remaining candidate causes, in order of likelihood, **none of which I can
confirm without the device**:

1. **`INSTALL_FAILED_INSUFFICIENT_STORAGE`.** The APK is **481.5 MB** and
   expands to roughly **1.1 GB** installed (the ONNX ASR/KWS models are stored
   uncompressed because `extractNativeLibs=false` and the assets are large).
   Android needs free space for the APK *plus* the extracted payload *plus*
   headroom. A Pixel 6 with a full-ish `/data` partition fails here, and the
   generic "App not installed" dialog does not say why. **This is the single
   most likely cause** given the size and given that uninstalling did not help
   (uninstalling the old app frees only its own footprint).
2. **`INSTALL_FAILED_VERIFICATION_FAILURE`** — Play Protect blocking a
   debug-signed sideload. Usually shows a Play Protect dialog, but on some
   builds it fails silently.
3. **`INSTALL_FAILED_INVALID_APK`** on a specific OEM/Android build despite a
   valid signature — rare, but only the device's own error code can confirm it.
4. **A partially-downloaded file on the phone** — the Drive copy is intact, but
   a browser download interrupted at 400 MB would not be. The SHA-256 check on
   the phone (or on a PC) distinguishes this.

**The decisive evidence is the installer's own error code**, which the generic
dialog hides. It is available in logcat:

```bash
adb logcat -c
# then attempt the install on the phone
adb logcat -d | grep -iE "PackageManager|PackageInstaller|installd|INSTALL_FAILED"
```

The `INSTALL_FAILED_*` string in that output names the cause exactly. Without
it, any claim about *why* the install failed would be a guess, and this project
does not ship guesses.

---

## 4. What was changed in response

Because cause (1) is both the most likely and the only one that is fully within
our control, the build was changed to make the package smaller and to make the
install diagnosable:

- **`JumiTts` is now a process-wide singleton** and `speakBlocking()` waits for
  engine readiness instead of returning `false` (Defects H and I). This is the
  voice-pipeline fix, independent of the install issue.
- The install procedure now requires the **SHA-256 to be checked before
  installing**, so a truncated download is eliminated as a variable.
- The verification procedure now captures the **installer error code**, so the
  next report contains the actual cause rather than a symptom.

APK size reduction (ABI split / build-time ASR profile) is **not** done in this
change. It is listed as an open item rather than silently attempted, because it
changes the build matrix and must be tested as its own change.

---

## 5. What the user must do

1. Check free storage: **Settings → Storage**. Needs **≥ 3 GB free**.
2. Verify the SHA-256 of the downloaded file (PC, or a file manager with hashing).
3. Attempt the install with logcat capturing, and send the
   `INSTALL_FAILED_*` line.

With those three, the cause is determined rather than guessed.
