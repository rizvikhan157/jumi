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
- `phonecontrol/JumiVirtualDisplayHost.kt` — Jumi-original interface plus
  `PublicVirtualDisplayHost`: creates/resizes/releases virtual displays
  with public flags only (`PUBLIC | OWN_CONTENT_ONLY`), range-validates
  size/dpi/surface, and dispatches launches via the public
  `setLaunchDisplayId` API. No reflection, no hidden APIs, no helper
  process.
- `JumiPhoneSessions` ops per agent session: `agent_display_status`
  (read-only; reports id/has-frame plus the constant
  `virtual_display_input_requires_shell_helper`), `agent_display_create`
  and `agent_display_launch` (gate order: revoked -> missing typed plan
  -> missing capture consent `virtual_display_needs_capture_consent`;
  launch success is reported as
  `launch_dispatched_public_api_unverified_on_device`), and
  `agent_display_release` (ungated cleanup; revoke-all also releases
  every session display).

## Precisely blocked without the shell-uid helper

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

Conclusion: each agent session can now own a public virtual-display
*capture surface* on-device (no cloud, no helper process), seated behind
Jumi's existing permission gate. Operating apps on that surface —
taps, keys, scrolls, trusted focus — remains blocked on the shell-uid
helper by design, and is documented here instead of being faked.
Main-display operation stays as wired before (`JumiScreenPort` through
the accessibility service, serialized per session). No Pixel/device
proof is claimed for any of this.
