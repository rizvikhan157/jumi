# Mika track 1 audit — AgentDisplay / IMikaShell host (2026-12-20)

Scope: what Mika's virtual-display host actually needs, what of it Jumi
can seat with public APIs only (no root, no Shizuku, no shell-uid helper),
and the precise blocker for the rest. Upstream pin:
`wangzan101/Mika@5c54a5af75bea779fc9cbf75e576f0e2c7fb088e` (Apache-2.0).
Paths below are relative to that pin. This document describes code-side
seating only; no device behaviour is claimed.

## What upstream needs

`AgentDisplay` (`app/src/main/java/com/wangzan101/mika/cap/phone/display/AgentDisplay.kt`,
246 lines) is the frame pipeline: it owns an `ImageReader`, asks a host
for a display id, then copies/strides frames at <=10fps (33ms interactive)
into preview/full bitmaps. Its host dependency is the AIDL interface
`IMikaShell` (`app/src/main/aidl/com/wangzan101/mika/shell/IMikaShell.aidl`):
`createDisplay` (line 12, transaction 1), `releaseDisplay` (line 13),
`injectKey` (line 18), `injectTap` (line 19), `resizeDisplay` (line 145,
transaction 62). That interface runs in a shell-uid (2000) helper process:
`HelperProcess.kt` lines 31-33 show it started over wireless debugging as
`CLASSPATH=<base.apk> app_process /system/bin ... HelperMain` (rooted
phones via `su 2000 -c`), and line 77 drops a root-started helper to the
shell uid with `Os.setuid`. Jumi adds no root and no Shizuku shell
helper, so that process cannot exist here.

The shell-side implementation (`cap/phone/shell/`) shows exactly which
operations depend on shell uid:

- Display flags are hidden bits defined in `ShellService.kt` lines
  775-800: `FLAG_SUPPORTS_TOUCH` (775), `FLAG_ROTATES_WITH_CONTENT`
  (776), `FLAG_TRUSTED` (778), `FLAG_OWN_DISPLAY_GROUP` (779),
  `FLAG_ALWAYS_UNLOCKED` (780), `FLAG_OWN_FOCUS` (782), assembled at
  lines 791-800 (trusted adds TRUSTED|OWN_DISPLAY_GROUP|ALWAYS_UNLOCKED;
  API34 trusted adds OWN_FOCUS|STEAL_TOP_FOCUS_DISABLED). The comment at
  line 787 notes shell may lack ADD_TRUSTED_DISPLAY and creation retries
  untrusted on SecurityException.
- Input injection (`ShellInputOps.kt`): reflection on
  `injectInputEvent` (line 40), the hidden 3-arg overload
  `injectInputEvent(event, mode, targetUid)` (line 69), obtained via
  `InputManagerGlobal` on API34+ (line 81); key refusal without
  `INJECT_EVENTS` is recorded at lines 54 and 118-122, with a shell
  `input keyevent` fallback that needs the same permission.
- Launching onto a display (`ShellLaunchOps.kt`): the public half is
  `ActivityOptions.makeBasic().setLaunchDisplayId(displayId)` (line 45),
  but the actual start is the hidden
  `IActivityTaskManager.startActivityAsUser` binder call as the shell
  package (line 51), falling back to shell-exec `am start --display`
  (lines 98, 246, 290, 311).
- Fullscreen windowing mode, IME policy, rotation freeze and task
  move/remove in the shell service likewise go through hidden
  `WindowManagerGlobal`/binder calls or shell commands.

## Public android-34 probe (javap on the pinned android.jar)

- `DisplayManager.createVirtualDisplay(String,int,int,int,Surface,int)`
  is public. The public flag constants are only
  `VIRTUAL_DISPLAY_FLAG_PUBLIC=1`, `VIRTUAL_DISPLAY_FLAG_PRESENTATION=2`,
  `VIRTUAL_DISPLAY_FLAG_SECURE=4`, `VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY=8`,
  `VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR=16`. `SUPPORTS_TOUCH` and
  `ROTATES_WITH_CONTENT` do not exist in the public stub.
- `VirtualDisplay.resize/setSurface/release/getSurface/getDisplay` are
  public.
- `ActivityOptions.makeBasic()` and `setLaunchDisplayId(int)` are public.

## Seated in track 1 (this pass)

- `phonecontrol/mika/AgentDisplay.kt` — upstream frame pipeline seated
  adapted (package renamed; shell dependency replaced by the Jumi
  interface below; the single upstream `MikaLog.w` replaced by
  `android.util.Log.w`; logic otherwise untouched, verified byte-identical
  to upstream under that normalization). It reuses the already-seated
  `copyStridedFrame`, `uprightDisplayFrame`, `DisplayFrameGeometry`.
- `phonecontrol/JumiVirtualDisplayHost.kt` — Jumi-original interface,
  `PublicVirtualDisplayHost` for capture-only use, and
  `ShellVirtualDisplayHost`, a per-session facade over the confirmed
  shell-uid helper bridge. The public host never claims touch capability.
- `JumiPhoneSessions` ops per agent session: `agent_display_status`
  (read-only; reports id/has-frame plus the constant
  `virtual_display_input_requires_shell_helper`), `agent_display_create`
  and `agent_display_launch` (gate order: revoked -> missing typed plan
  -> missing capture consent `virtual_display_needs_capture_consent`;
  launch success is reported as
  `launch_dispatched_public_api_unverified_on_device`), and
  `agent_display_release` (ungated cleanup; revoke-all also releases
  every session display).

## Confirmed shell-helper path and limits

The helper starts only in Android's Wireless Debugging shell uid (2000),
checks an app-created one-shot nonce plus the Binder caller uid, and becomes
paired only after the provider accepts a live helper Binder whose identity
reports uid 2000. The helper resolves a real package `Context` before it
starts and exits if that resolution fails; it never creates a display service
with a null context. There is no root or Shizuku path. The Jumi bridge owns
at most three active display ids and rejects launch, resize, tap, or key calls
for ids it did not create. Revocation releases all owned displays and drops
the Binder.

The seated Mika frame pipeline now receives those shell-created display
surfaces. Its `agent_display_launch` and shell input operations target the
agent's owned display. Main-screen `JumiScreenPort` operations still use the
single accessibility service and remain serialized by `deviceMutex`; the
hidden display host can hold up to three distinct session displays, but
dispatcher actions are not parallelized. App launch is reported as dispatched,
not as a verified task placement or completed user action. No Pixel/device
proof is claimed.

## Remaining platform limits

1. Trusted-display behaviour: TRUSTED / OWN_DISPLAY_GROUP /
   ALWAYS_UNLOCKED / OWN_FOCUS / STEAL_TOP_FOCUS_DISABLED are hidden flag
   bits (`ShellService.kt` 778-800) the shell may only set with
   ADD_TRUSTED_DISPLAY; a regular app uid cannot request them at all.
2. Touch/key/text injection into the virtual display:
   `InputManager.injectInputEvent` needs the signature permission
   `INJECT_EVENTS` (shell uid), and the targeted overload is hidden
   (`ShellInputOps.kt` 40, 69, 81). Public `SUPPORTS_TOUCH` does not
   exist, so even the display will not advertise touch support.
3. Reliable launch/task placement: hidden-binder `startActivityAsUser`
   as shell plus `am start --display`/`moveTask` are shell-only
   (`ShellLaunchOps.kt` 45-51, 98). The public-API dispatch seated here
   may be refused or ignored by the platform for another uid's display;
   it is reported as unverified dispatch, never as success.
4. Fullscreen windowing mode, IME policy and rotation freezing go
   through hidden `WindowManagerGlobal` reflection or `wm` shell
   commands — unavailable from Jumi's uid.
5. `ROTATES_WITH_CONTENT` is a hidden flag bit (776); without it (and
   without rotation freezing) a virtual display's orientation behaviour
   differs from Mika's, though the seated frame pipeline still uprights
   frames by the reported rotation.

Up to three per-agent virtual-display surfaces can be hosted concurrently
after the explicit Wireless Debugging shell-helper handoff, subject to
Android device policy and display-resource limits. Their actions are
serialized by the current dispatcher. This is code-level support, not
device verification or proof that every third-party app accepts a hidden
display launch. Payment remains stop-before-pay; typed plans, permissions,
capture consent, password blocking, and content-free audit checks remain in
force.


## Accessibility port binding (Jumi integration)

The existing Mika `ScreenPort` interface is now session-bound to the owned
AgentDisplay ID. On Android 11+, snapshots select AccessibilityWindowInfo only
from that ID and public accessibility gestures and screenshots target that same display ID. A
missing window returns `no_accessibility_window_on_target_display`; no main
screen fallback is used. AccessibilityService requests interactive window
retrieval. The session dispatcher stays serialized and supports up to three
owned display surfaces; this does not prove third-party app placement or
multi-agent parallel action execution. Devices/apps that do not expose the
virtual display through accessibility fail closed.
