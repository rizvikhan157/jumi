# Jumi ? Mika-Adapted Hidden Screen & Wireless Debugging Helper Changes

Target branch: `feat/jumi-beast-architecture` (do NOT push/merge to `main`).
All paths inside this zip match the repository root layout so you can inspect and extract directly.

## Modified Files (5)
- `platform/android-voice/app/build.gradle.kts`
- `platform/android-voice/app/src/main/AndroidManifest.xml`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/JumiPhoneSessions.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/JumiScreenPort.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/PhoneControlSettingsActivity.kt`

## New Files (13)
- `platform/android-voice/app/src/main/aidl/dev/jumi/voice/phonecontrol/shell/IJumiShell.aidl`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/JumiHorizontalPreviewSizing.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/JumiHorizontalLiveOverlay.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/JumiAccessOnboardingGate.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/JumiShellHelperBridge.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/JumiShellHelperClient.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/JumiKnowledgeLoader.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/shell/JumiShellService.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/shell/JumiShellHelperMain.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/shell/JumiShellHandoffProvider.kt`
- `platform/android-voice/app/src/main/java/dev/jumi/voice/phonecontrol/shell/JumiWirelessDebugPairingConfig.kt`
- `docs/JUMI_WIRELESS_DEBUGGING_HELPER_DESIGN.md`
- `platform/android-voice/app/src/test/python/test_jumi_fixes.py`

## Preserved Safety & Pin Invariants
- `THIRD_PARTY_NOTICES.md` untouched (353397 bytes, sha256 `cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0`).
- No root (`su`, uid 0 refused), no Shizuku, no arbitrary `runSystemCommand`, no clipboard mutation.
- Default-deny, `password_field_blocked`, `payment_action_needs_user_takeover`, and `revokeAll()` preserved.
- Targeted verification: `pytest app/src/test/python/test_mika_seat.py app/src/test/python/test_jumi_fixes.py` -> 27 passed.

## Remaining Outside This Zip
- In-app Wireless Debugging ADB/TLS pairing client (for PC-free on-device 6-digit pairing).
- GitHub Actions Gradle/AIDL/APK build verification after push.
- Real Android 12/14+ device proof.
