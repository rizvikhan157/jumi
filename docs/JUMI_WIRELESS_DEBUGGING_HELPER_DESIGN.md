# Jumi Wireless Debugging Helper Design (Founder Decision, 2026-12-21)

## Decision
The founder lifted the previous "no shell-uid helper" restriction strictly for
an **opt-in, no-root, no-Shizuku Android Wireless Debugging helper** (shell-uid
2000) so Jumi can gain Mika-like hidden background screen operation.

## Mandatory First-Launch Access Gate
Enforced by `JumiAccessOnboardingGate.kt`:
- Default-deny: all four flags start `false`.
- Hidden-screen mode remains locked until the user grants:
  1. `ACCESSIBILITY` (`Settings.ACTION_ACCESSIBILITY_SETTINGS`)
  2. `OVERLAY` (`Settings.ACTION_MANAGE_OVERLAY_PERMISSION`) — for `JumiHorizontalLiveOverlay`
  3. `CAPTURE_CONSENT` (runtime MediaProjection dialog)
  4. `WIRELESS_DEBUGGING_PAIRING` (`Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS`)
- `revokeAll()` immediately blocks every session and clears active displays.
- Password fields and `stop-before-pay` remain enforced on every action.

## Mapping from Mika Upstream (`Mika-main`)
- `app/src/main/java/com/wangzan101/mika/cap/phone/shell/HelperProcess.kt` —
  starts shell-uid helper via on-device Wireless Debugging pairing (no PC, no root).
- `app/src/main/java/com/wangzan101/mika/shell/HelperMain.kt` —
  helper process entry point.
- `app/src/main/java/com/wangzan101/mika/cap/phone/shell/HelperHub.kt` —
  binder handoff and lifecycle management.
- `JumiHorizontalPreviewSizing.kt` + `JumiHorizontalLiveOverlay.kt` —
  pure Android horizontal live-screen preview consumer of `AgentDisplay.frames`.

## Next Implementation Steps (when JDK 17 + Android SDK + kotlinc 1.9.24 are installed)
1. Define a minimal `IJumiShell` AIDL interface mirroring only the gated ops
   (`createDisplay`, `resizeDisplay`, `releaseDisplay`, `injectTap`, `injectKey`,
   `launchOnDisplay`).
2. Wire Wireless Debugging pairing UI into `PhoneControlSettingsActivity` behind
   `JumiAccessOnboardingGate`.
3. Route `JumiHorizontalLiveOverlay` from `JumiPhoneSessions` when a user enables
   live preview and grants `SYSTEM_ALERT_WINDOW`.
4. Compile with pinned `kotlinc 1.9.24` and run device verification on Android 12/14+.
