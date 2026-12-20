# Slice 107 review report

Base: `44abdbdf581abc96c2ab0bde9baffbc2d4df6868` (Slice 106, CI run
50264081260 attempt 1 success). Branch `feat/jumi-beast-architecture`
only; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
All new code is original Jumi code - the reference app named by
the owner is pattern/inspiration only, nothing copied, no new
dependency, THIRD_PARTY_NOTICES.md unchanged (346030 bytes, sha256
`7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3`).

Done on the owner's 18 Dec 2026 order: make the chat like the
reference app and give the architecture its finishing. The slice
first audited the current chat/UI (header, Home section, composer,
voice seam, working/reaction indicators, touch feel) and the
confined-tool wiring (registry, skills, policy, specialist
executor, host bridge, relay transport), then installed only the
safe code-level finishing found missing. No device proof is
claimed: No device or Pixel proof exists in this slice, and none
is claimed.

## What Slice 107 installs

- Clean chat opening: the in-chat Home section now starts
  collapsed - `homeCollapsed` initializes to true,
  `homeSectionBody` is built with `visibility = View.GONE`, and
  the toggle starts on "Show Home" (`chat_home_show`). So the
  first screen is the pure-black chat (platform color tokens
  unchanged: `jumi_background` #FF050507) with greeting, subtitle
  and toggle above the bubbles, and no Today/Privacy/Network
  tile rows or home panels shown by default. Nothing is deleted:
  every shortcut card, panel and quick action is still built in
  `buildHomeSection()` and reachable by expanding Home;
  `toggleHome()` and `showHomeSection()` are unchanged, and any
  one-tap surface that calls `showHomeSection()` still opens it.
- Call beside Send: the composer is now plus, input, Call, Send.
  The new Call button (`chat_call` / `chat_call_desc`) opens the
  same existing on-device voice session as the + button through
  `onTestVoice()` - the real `JumiVoiceInteractionService`
  seam with its mic-permission path. No telephony is invented
  (no ACTION_CALL, no TelephonyManager, no placebo dialer).
- Working indicator can no longer stick: `sendChat()` and
  `runChatContinuation()` now wrap their background thread bodies
  in try/catch. Bridge dispatch already returned a refusal on
  runtime errors, but bridge creation (`chatBridgeOrNull()`)
  happened outside that protection, so a creation failure killed
  the thread and left "Jumi is working..." spinning forever with
  no reply. The catch now hides the indicator and posts the
  `chat_failed` bubble ("Sorry, something went wrong. Nothing
  was changed."). The continuation catch deliberately does not
  clear `pendingChatToken`, because confirm never ran. The
  single `.handle(text, false)` seam, the
  show-on-send/continuation and hide-on-render lifecycle, and
  the auto-reaction rules are all unchanged.
- Header audit confirmed (no code change needed): the chat
  header is logo/mark, title, subtitle and the small Privacy
  Pulse pill, with a tap opening the details surface. There is
  no corner search icon and no 3-dot control on the header;
  search lives only inside the details panel
  (`showDetailsSearch`). The pill is a trust signal showing real
  gateway state, not a Today/Privacy/Network tile.
- Touch feel audit confirmed: `TouchFeel` (48dp minimum targets,
  instant press state, haptics gated by the reduced-motion read
  at touch time, smooth scrolling) and `MotionFeel` (short
  entrances that settle to exact rest) already give the
  responsive Wabi-like touch behaviour; the new Call button
  rides the existing `TouchFeel.configureTree(screenRoot)` pass.
- Confined-tool reachability audit confirmed coherent, no new
  defects found and no wiring changed: the default registry is
  still only forbidden_action/send_note/word_count; confined
  tools register only when a host supplies their component
  (LocalNoteWriter for note read/list/write, browser opener for
  the risky CONFIRM-gated `browser_open_url`, ConfinedPhotoReader
  over the app-private `jumi-photos` folder for metadata-only
  photo list/info). Skills claim exactly the registered tools
  (`local_notes`, `browser_open`, `confined_photos` with the
  narrow `confined_photos.read` permission; broad `photos.read`
  stays sensitive and denied). Specialist mapping is unchanged:
  find-photo, read-file, organize-files and open-link are
  mapped; both Kotlin hosts still pass `$base/jumi-notes` and
  `$base/jumi-photos`.

## What stays fail-closed (not faked, not installed)

- `search-web` stays `tool_unmapped` with reason
  `search_provider_not_selected`: no provider, URL template, API
  key or network action is invented. Choosing a provider is an
  owner decision.
- `describe-photo` stays `tool_unmapped` with reason
  `vision_tool_not_available`: photo metadata is never presented
  as a visual description. Vision is later Jumi2 scope.
- Relay: transport code only, no server provisioned. Without an
  owner-supplied clean https endpoint (http and userinfo forms
  are refused) sends return `relay_not_configured`, and pairing
  stays `plain_handoff`.
- No photo picker UI and no broader photo access: files enter
  the confined folder only by host/owner act; no MediaStore, no
  broad scan, no photo permission in the manifest.
- No MCP, no rust-libp2p and no LiteRT-LM installation: all stay
  candidates pending license and phone-fit proof, as locked.
- No model training, no Jumi2 install, no licensed English ASR
  claim, and no Grok parity claim: Grok-level remains an
  ambition bar only.
- No Pixel or second-phone proof in this slice; that stage
  stays later, by the owner's standing order.

## Guards held

Default-deny permission gateway, confirmation for risky actions,
evidence verification, and audit logging are untouched. Gated
tools remain reachable only through those existing gates: the
finishing changed presentation and one failure path, no
permissions, policy rows, tool registrations or executor
mappings. Tests: `test_beast_slice107.py` encodes the audit
(clean opening, Call beside Send on the real voice seam, working
indicator failure path, header controls, confined-tool
reachability and gates, relay fail-closed, notices/colors/
workflow invariants) and is wired into
`.github/workflows/android-build.yml` after the Slice 106 entry.
