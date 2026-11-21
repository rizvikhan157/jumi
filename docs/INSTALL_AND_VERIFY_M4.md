# Jumi M4 — Install & Verify on a Google Pixel 6

**Build:** `4.0.0-dev33` · **Package:** `dev.jumi.voice` · **Prepared:** 2026-11-21

> **Read this first.** The APK is built, tested and checksum-verified. **Nobody has run it on a
> Pixel 6 yet.** There is no phone and no `adb` in the build environment, so this document does
> not claim the voice bug is fixed on the device. Section 5 is the test that decides it.

---

## 1. Where the APK is

**One file. No ZIP. No login.**

| Route | Link | Login? |
|---|---|---|
| **Google Drive (use this)** | https://drive.google.com/file/d/1bz-Wfmwat4oUBPhbWfrQYnyN3Yfjewv1/view | **No** |
| GitHub Actions run | https://github.com/rizvikhan157/jumi/actions/runs/44869159614 | Yes (ZIP) |
| GitHub Release | https://github.com/rizvikhan157/jumi/releases/tag/m4-voice-fix-apk | Yes — **no APK attached** |

The Drive file is `jumi-m4-voice-fix.apk`, 504,936,374 bytes (481.5 MB). I downloaded it
back from Drive and hashed it: SHA-256 `dc2a99089354847d75649be8659105e0b20417e51d2aaab5708c875e8d7cfd60`,
an exact match to the CI build. Drive's MD5 `d9730e33c6a301b19d75329562d5b023` also matches.

**The GitHub Release has no APK on it.** The asset upload was rejected twice with HTTP 403
("the file key does not belong to this project or session"), and the 481 MB file exceeds the
150 MB upload limit available. The release page exists but is empty of assets. Do not send
anyone there expecting a download.

## 2. Build proof and checksum

| Item | Value |
|---|---|
| CI run | `44869159614` — SUCCESS |
| APK | `jumi-m4-voice-fix.apk` (same bytes as `app-debug.apk`) |
| Size | 504,936,374 bytes (481.5 MB) |
| versionCode / Name | `3` / `4.0.0-dev33` |
| minSdk / targetSdk | 26 (Android 8.0) / 34 (Android 14) |
| ABIs | `arm64-v8a`, `armeabi-v7a` — Pixel 6 uses arm64-v8a |
| Unit tests | 77 / 77 pass (48 existing + 29 new pipeline tests) |

**APK SHA-256**

```
dc2a99089354847d75649be8659105e0b20417e51d2aaab5708c875e8d7cfd60
```

**How to check it**

- Windows PowerShell: `Get-FileHash .\jumi-m4-voice-fix.apk -Algorithm SHA256`
- macOS: `shasum -a 256 jumi-m4-voice-fix.apk`
- Linux: `sha256sum jumi-m4-voice-fix.apk`

Android has no built-in checksum tool. Check it on a PC, or use a file manager with a hash
feature. If you cannot check it, say so rather than claiming you did.

## 3. Update, or uninstall first?

**Try installing it as an update. Only uninstall if Android refuses.**

Android allows an in-place update only when the new APK is signed with the **same key** as the
installed copy. This build is signed with an **Android Debug** key generated fresh on the build
machine at 05:07 on 21 Nov 2026:

```
CN = Android Debug, O = Android, C = US
SHA-256  A2:4D:08:83:33:8D:E9:99:60:14:34:C7:E2:A7:56:B2:6C:E1:FA:28:EB:E7:16:42:C8:A5:EE:CD:32:23:E9:8D
valid    21 Nov 2026 → 13 Nov 2056
```

CI does not use a stored keystore, so every build gets a new debug key. If the copy on your
phone came from a different build, the keys will not match.

| Case | What happens |
|---|---|
| Keys match | Update installs in place. Settings, Always-Ready preference and the assistant assignment all survive. |
| Keys differ | Android shows *"App not installed"* or *"package conflicts with an existing package"*. Uninstall the old Jumi first. |

**What uninstalling costs you.** Uninstalling deletes **all app data**: saved settings, the
Always-Ready preference, any stored transcripts, and the "default assistant" assignment. You
will re-grant the microphone permission and re-select Jumi as the digital assistant afterwards.
**Nothing outside the app is touched** — no photos, no other apps, no files.

There is no export feature in this build, so there is nothing to back up from inside the app.
Note down any settings you changed.

## 4. Install on the Pixel 6

All on the phone. No computer, no cable, no developer tools.

1. Open **Chrome** and go to the Drive link in Section 1.
2. Tap the download arrow. If Drive warns it cannot scan the file, tap **Download anyway**.
3. `jumi-m4-voice-fix.apk` downloads — 481.5 MB, so **use Wi-Fi**.
4. **There is no ZIP and nothing to extract.** The file is ready to install.
5. Open **Settings** → search **"Install unknown apps"** → find **Files** (or Files by Google,
   or Chrome if you tap the APK from the download notification) → turn **ON** "Allow from this
   source".
6. Open **Files** → **Downloads** → tap `jumi-m4-voice-fix.apk` → **Install**.
7. **Play Protect will likely warn you** — "Unsafe app blocked" or "doesn't recognise this
   app's developer". Tap **More details** → **Install anyway**. This is expected: a debug key
   means Google has never seen this signer. It does not mean the app is malicious.
   If it refuses outright: Settings → Play Store → Play Protect → gear → temporarily turn off
   scanning, install, **turn it back on immediately**.
8. If Android says **"App not installed"** or **"package conflicts"**, that is the signing-key
   mismatch from Section 3. Uninstall the old Jumi, then repeat step 6.
9. Open Jumi → grant the microphone → re-select it as the digital assistant if needed → turn on
   Always-Ready Voice.

## 5. Voice verification

See the numbered procedure in the install guide page. The decisive log line is:

```
JumiTts: speakBlocking done=true err=null
```

That plus audible speech confirms Defect A is fixed. `capture ended reason=SILENCE` with a
plausible `speechMs` confirms Defect B is fixed.

## 6. References

| Item | Value |
|---|---|
| Fix commit | `74ce73e5dd06d569525205faabd3909d710c4c4e` |
| Docs commit | `d53682d905b49e48f93d0cc0ce416992714e159e` |
| Install guide commit | `1530f7434ae0d7dd1fcfa766e16c8bee564346f9` |
| Drive correction commit | `6cf5b2e4f428074112b974b9e9cf735a4dfd8b4d` |
| Base commit | `f83f6af444bc27ed5b299321b87f754c2a63c197` |
| Repository | https://github.com/rizvikhan157/jumi (private) |
| CI run | https://github.com/rizvikhan157/jumi/actions/runs/44869159614 |
| Release | https://github.com/rizvikhan157/jumi/releases/tag/m4-voice-fix-apk (no APK attached) |
| Drive folder | https://drive.google.com/drive/folders/13R4lSRytVfNcymhTr8oqKSPiqlR7upFd |
| Drive APK | https://drive.google.com/file/d/1bz-Wfmwat4oUBPhbWfrQYnyN3Yfjewv1/view |
