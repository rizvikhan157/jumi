# Jumi M4 — dev37b: versionCode 6 rebuild

**Date:** 2026-11-21
**Commit:** `a21041d4a427371df498a83ad2eca4ffb3e3f322`
**CI run:** 44925477268 — SUCCESS
**Artifact:** `jumi-m4-dev37b-vc6.apk`

---

## 1. What was changed

Exactly two lines in `platform/android-voice/app/build.gradle.kts`:

```diff
-        versionCode = 5
-        versionName = "4.0.0-dev36"
+        versionCode = 6
+        versionName = "4.0.0-dev37"
```

Verified with `diff` against the pre-edit file: **4 changed lines (2 removed, 2 added), nothing else.**
The committed blob SHA (`03ab91f16cdbce1de4343425d55e76a5762672ff`) matches
`git hash-object` on the local file, so the commit is byte-identical to the edit.

`versionNameSuffix = "-lite"` is applied by the build, so the final
`versionName` in the APK is **`4.0.0-dev37-lite`**.

### Why

dev37 shipped with `versionCode 5` and `versionName "4.0.0-dev36"` — identical
to dev36. Android therefore saw dev37 as the *same version* as dev36, and
because each CI run signs with a fresh debug key, an in-place update was
refused with `INSTALL_FAILED_UPDATE_INCOMPATIBLE` → "App not installed".

`versionCode 6` makes dev37b strictly newer than dev36 (5) and dev37 (5).

---

## 2. Nothing else was touched

All dev37 MicGate / wake-word fixes are present in the built APK. Verified by
grepping the extracted DEX files:

| Marker | Occurrences in DEX |
|---|---|
| `MicGate` | 12 |
| `rearm` | 3 |
| `nonZeroFrames` | 2 |
| `mic_silent_all_zero_frames` | 1 |
| `speakBlocking` | 4 |
| `awaitReady` | 2 |
| `initOnce` | 6 |
| `JumiMicForegroundService` | 12 |

---

## 3. APK verification

| Check | Result |
|---|---|
| Size | **111,406,545 bytes** |
| SHA-256 | **`e2d1270747d96660edc0f5bd9f318c287afa16e1ec58515f6d6819fe111a01ec`** |
| `file` | Android package (APK) |
| First bytes | `50 4b 03 04` (PK\x03\x04) |
| Last bytes | `50 4b 05 06` (valid EOCD) |
| `unzip -t` | No errors — 900 entries |
| Nested `.apk`/`.zip` | **NONE** |
| `apksigner verify` | **Verifies** — v2 scheme |
| Signer | `C=US, O=Android, CN=Android Debug`, RSA 2048 |
| Cert SHA-256 | `15e905b2c0ed7e4788d28e61a2a74ae4edb69960a154182909a2a821b3947cc3` |
| `zipalign -c -p 4` | **Verification successful** |
| Package | `dev.jumi.voice` |
| **versionCode** | **6** |
| **versionName** | **`4.0.0-dev37-lite`** |
| minSdk / targetSdk | 26 / 34 |
| ABI | `arm64-v8a` only |
| `testOnly` | absent |

### Manifest

Permissions:
```
android.permission.FOREGROUND_SERVICE
android.permission.FOREGROUND_SERVICE_MICROPHONE
android.permission.MANAGE_VOICE_KEYPHRASES
android.permission.POST_NOTIFICATIONS
android.permission.RECORD_AUDIO
dev.jumi.voice.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION
```

Services (all four present):
```
dev.jumi.voice.JumiVoiceInteractionService
dev.jumi.voice.JumiVoiceInteractionSessionService
dev.jumi.voice.JumiRecognitionService
dev.jumi.voice.JumiMicForegroundService
```

`res/xml/voice_interaction_service.xml` decoded from the APK:
```xml
<voice-interaction-service
    android:settingsActivity="dev.jumi.voice.MainActivity"
    android:sessionService="dev.jumi.voice.JumiVoiceInteractionSessionService"
    android:recognitionService="dev.jumi.voice.JumiRecognitionService"
    android:supportsAssist="true"
    android:supportsLaunchVoiceAssistFromKeyguard="true"/>
```

The dev35 assistant-picker fix (`recognitionService`) is intact.

### KWS assets present
```
assets/kws/encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx   4,599,656
assets/kws/decoder-epoch-13-avg-2-chunk-16-left-64.onnx          759,829
assets/kws/joiner-epoch-13-avg-2-chunk-16-left-64.int8.onnx       86,629
assets/kws/tokens.txt                                              1,928
assets/kws/keywords.txt                                               30
```

---

## 4. Anonymous download verification

The Drive file was made public (`anyone` / `reader`), then downloaded with
**no cookies and no authentication**:

```
http=200
size=111406545
type=application/octet-stream
file: Android package (APK)
SHA-256: e2d1270747d96660edc0f5bd9f318c287afa16e1ec58515f6d6819fe111a01ec
cmp anon.apk app-debug.apk -> BYTE-IDENTICAL
```

The downloaded copy was then re-verified independently:
`apksigner verify` OK · `zipalign -c -p 4` OK · `unzip -t` no errors.

**The link serves the exact APK bytes.**

---

## 5. Download

**Direct (no interstitial, no login):**
https://drive.usercontent.google.com/download?id=1K_idEt4SxEm2P0PZYphTkHG7dI_dHKjK&export=download&confirm=t

**Drive view:**
https://drive.google.com/file/d/1K_idEt4SxEm2P0PZYphTkHG7dI_dHKjK/view

---

## 6. Install on Pixel 6

1. **Uninstall the old Jumi first.** Every CI build gets a fresh debug key, so
   an in-place update is refused regardless of versionCode.
2. Open the direct link above — the download starts immediately.
3. Settings → "Install unknown apps" → **Files** → Allow.
4. Tap the APK → Install.
5. Play Protect warning → **More details** → **Install anyway** (expected for a
   debug-signed APK).
6. "App not installed" → uninstall again, retry, check ~2 GB free storage.

After install, Settings → Apps → Jumi should show **version 4.0.0-dev37-lite**.
That is the proof you are running this build and not dev36.

---

## 7. What is proven vs not proven

### Proven
- The version bump is the only source change (diff + blob SHA).
- CI built successfully (run 44925477268).
- The APK is structurally valid, correctly signed (v2), correctly aligned,
  arm64-v8a, package `dev.jumi.voice`, versionCode 6, versionName
  `4.0.0-dev37-lite`.
- All dev37 MicGate / wake-word fixes are in the DEX.
- All four services, all permissions, and the `recognitionService` metadata
  are in the built manifest.
- The public Drive link returns the exact APK bytes (SHA-256 matched,
  `cmp` byte-identical).

### NOT proven — requires the physical Pixel 6
- **That it installs on the Pixel 6.** No device and no `adb` in this
  environment.
- **That "Hey Jumi" wakes Jumi with the screen off.** Unverified on hardware.
- **That the dev37 microphone-handoff fix resolves "Heard: -" on device.**
- **Real Jumi intelligence.** `jumi_core` is not bundled, so Jumi reads the
  transcript back. That is not intelligence.
- **Bangla TTS.** Needs an offline `bn-BD` voice installed on the device.

**M4 remains open.** It closes when the screen-off wake-word test passes on the
physical Pixel 6.

---

## 8. Remaining blockers

1. Pixel 6 install + screen-off wake-word test (user's device)
2. `jumi_core` embed (Chaquopy + NDK) — real answers instead of readback
3. English ASR — not in the lite build
4. Bangla TTS — offline `bn-BD` voice required
5. **Stable release keystore** — would end the uninstall-every-build cycle

---

## 9. Backups

- **GitHub:** commit `a21041d4a427371df498a83ad2eca4ffb3e3f322` on `main`
- **Drive:** `jumi-m4-dev37b-vc6.apk` (111,406,545 bytes) in folder
  `13R4lSRytVfNcymhTr8oqKSPiqlR7upFd`
- All previous dev34/dev35/dev36/dev37 artifacts and reports untouched.
- Nothing deleted or overwritten. No secrets or keystores uploaded.
