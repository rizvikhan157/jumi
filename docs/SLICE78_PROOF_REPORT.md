# Slice 78 proof report — still-owed Slice 68 rendered deliverables

Starting point: clean HEAD `988853cbc8be94456938cefc43aaab1b36a4d066`
(Slice 77), feat branch only. Main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched by this portion.
This slice adds docs, concept renders and tests only. No shipped
layout, permission, motion or memory code changed.

Owner words preserved verbatim, not guessed or expanded:
"valo motion graphics usr korio gpt level er";
"motion design thakbe gpy 6.3astra er moto" (`gpy 6.3astra` was
never identified and is not expanded here);
"tahole to valo repo lagbe jumir jonnnh";
"kire vai tahole multi agent kotha theke? taole ki open maus bot akta ase repo oita theke nuba";
"kisu to akta koro"; https://github.com/milind-soni/OpenMausBot

## Method label — read this first

**No genuine app screenshots were produced in this portion, and none
of the images below is a screenshot or a device capture.**

Why, plainly: on the working Computer there is no emulator binary or
system image (`emulator` not found; the local Android SDK holds
build-tools/platforms only), no attached phone/Pixel, and only about
412 MB disk free — not enough for a safe emulator/system-image
download. So the honest deliverable allowed by the Slice 78 brief is
**clearly labelled concept renders**: `docs/slice78-proof/render_concepts.py`
(Pillow, 2 px per dp) draws the shipped Slice 68 copy and layout at
fixed dp widths. Every image carries the banner
"CONCEPT — NOT A SCREENSHOT · NOT DEVICE". These renders prove what
the locked copy/layout looks like at those widths; they do **not**
prove the app ran, rendered on Android, or was seen on a device.
Device/Pixel proof remains gated and unclaimed.

Files produced (all concept renders, all banner-labelled):

- `01-before-home-concept.png` — 720×1360 px (360dp wide). The
  crowded "before" state from the owner's review: separate Home card
  header, hero Zozo plus header avatar plus per-message avatars plus
  working-indicator avatar, "Ready to explore, human?", four
  shortcuts in one row, oversized composer buttons.
- `02-after-home-concept.png` — 720×1360 px (360dp). Header kept
  (Jumi + search + menu, small Zozo avatar, `● Local` Privacy Pulse
  pill), no separate Home card header, greeting
  "Good morning. Your Jumi is ready." / "Private. Local. Yours.",
  first shortcut row Today / Privacy / Jumi Network only, Memory in
  the second row, chat avatar only on the first message of the
  group, working indicator without an avatar, 48dp composer buttons.
- `03-after-permission-concept.png` — 720×1680 px (360dp). Shield
  prominent, no mascot on the permission surface; exact detail
  "Jumi wants to read Project Alpha", Purpose, Access (Project
  Alpha folder / Read only / No personal memory), Duration Once;
  "Save result to" as its own section below the scope; Allow once /
  Allow for session / Deny buttons; Permission Receipt
  ("Completed locally", Used, "Shared externally: Nothing",
  View receipt); Privacy Pulse expanded ("Processing: On device",
  active grants from live gateway status only — no invented counts
  or KB figures, matching shipped behaviour).
- `04-after-profile-concept.png` — 720×1800 px (360dp). Recommended
  hierarchy: Your Jumi (Identity & voice, Goals, Personalization);
  Privacy & ownership (Permissions, Memory, Activity log, Export my
  data, Delete my data in danger red); Jumi Network (Connected
  people, Shared projects, Active access, Revoked access);
  Appearance (Theme, Widgets); Local activity below.
- `05-after-320dp-large-text-concept.png` — 640×1520 px (320dp wide).
  Large-text concept: greeting and permission title wrap without
  clipping, "Jumi Network" fits on one line in its column (measured
  in the generator), permission buttons stack full-width at 48dp,
  composer with nav-bar safe-area note.

## 1. Before/after and locked-requirement check

| Locked requirement | Render | Shipped-source evidence |
|---|---|---|
| Header (Jumi + search + menu) kept | 01, 02, 05 | `MainActivity.kt` header row; strings `chat_header_subtitle` |
| Separate Home card header removed | 02 (absent vs 01 `Home`) | Slice 68 `buildHomeSection` (test_beast_slice68) |
| Greeting copy "Good morning. Your Jumi is ready." / "Private. Local. Yours." | 02, 05 | `home_greeting_morning` + `home_ready_suffix` + `home_ready_subtitle` (time-of-day prefix shipped) |
| First shortcut row Today / Privacy / Network only; Memory second row | 02, 05 | `shortcutRow1` Today/Privacy/Network, `shortcutRow2` Memory (slice68 test asserts order) |
| Zozo small in header; large only empty/onboarding; chat avatar first-in-group only; permission shield, no mascot | 01 vs 02 vs 03 | Slice 68 avatar rules; 03 draws shield only |
| Exact permission detail: Project Alpha read, Purpose, Read only, No personal memory, Once | 03, 05 | `approval_detail` (slice68 test: resource/file_read, purpose "Create today's task summary", duration Once); Kotlin renders "- Read only" for capability read |
| "Save result to" separate from permission scope | 03, 05 | `save_result_to` section added after detail, reports proposal's own destination or "Not specified by this action" — no fake selector in shipped card |
| Scoped buttons, never bare "Allow"; Deny equally accessible | 03, 05 | `perm_allow_once_real` "Allow once", `perm_allow_session_real` "Allow for session", `chat_decline` "Deny" beside them; `TouchFeel.configureTree(card)` gives 48dp minima |
| Privacy Pulse `● Local` | 02 header pill, 03 expanded | `privacy_pulse_local`, `privacy_pulse_processing` "Processing: On device"; shipped detail shows real gateway status/grants, deliberately no invented "Network sent: 0 KB" / counts |
| Permission Receipt | 03 lower card | `receipt_completed_locally`, `receipt_used`, `receipt_shared_nothing`, `receipt_view`; renders only from a live verified receipt |
| Profile hierarchy Your Jumi / Privacy & ownership / Jumi Network / Appearance | 04 | `chat_details_*` strings + section order asserted in slice68 test |
| Semantic colours (purple brand/network, cyan active/local, green safe/completed, amber attention, red danger, white primary only) | all renders | `colors.xml` semantic tokens (section 2) |

Honest gaps between render and shipped app, stated plainly:
the shipped greeting is time-of-day aware ("Good morning/afternoon/
evening." + "Your Jumi is ready."), so the render's morning line is
one shipped form, not a hardcoded string. The shipped Privacy Pulse
detail does not print invented KB/count figures. The shipped
permission card's session button appears only for a mapped exact
read scope with no active session allow. Renders simplify icons to
drawn glyphs (search magnifier, shield, "Z" avatar marker) — they
are layout/copy concepts, not pixel-identical app frames.

## 2. Design-token change report

**Token changes in Slice 78: NONE.** This portion touched no
`colors.xml`, layout or Kotlin. Locked Midnight Ownership colours
verified byte-for-byte against
`platform/android-voice/app/src/main/res/values/colors.xml`:

Background `#050507`, Surface `#111116`, Raised `#19191F`,
Border `#2A2A34`, Primary Purple `#8B5CF6`, Network Cyan `#22D3EE`,
Local Green `#34D399`, Warning Amber `#FBBF24`, Danger Red
`#FB7185`, Text Primary `#F8FAFC`, Text Secondary `#A7A7B3`,
Text Muted `#737380` (plus shipped aliases accent/local_cyan/
success/warning/danger/muted and bubble_user `#26262E`).

Radius/spacing: the locked reference system is radius 12/16/24dp
and spacing 4/8/12/16/24/32dp, and the Slice 78 renders use only
12/16/24dp radii. Pre-existing shipped layouts also use pill radii
(14/20/28dp for bubbles/composer pills) and intermediate dp paddings
from Slice 68; Slice 78 changes none of that and does not claim
perfect lock compliance in shipped layouts. No redesign from
scratch; current visual direction (Midnight Ownership, Zozo as
companion, purple/cyan) retained.

## 3. Accessibility checks (method and limits)

Method: (a) contrast ratios **computed** from the locked hex tokens
with the WCAG relative-luminance formula (scripted in
`test_beast_slice78.py`, not eyeballed); (b) rendered large-text
concept (image 05: larger type, wrapped title, stacked 48dp
buttons); (c) source inventory of `contentDescription`
assignments and 48dp target enforcement. Limits: **no device
screen-reader run was done**, no Android font-scale run was done,
and button text labels (Android exposes Button text as its
accessibility label) are not counted in the contentDescription
inventory. Nothing here is a device accessibility certification.

Computed contrast (normal text, WCAG AA threshold 4.5:1):

- Text Primary on Background/Surface/Raised: 19.46 / 17.99 / 16.72 — passes AA and AAA.
- Text Secondary on Background/Surface/Raised: 8.55 / 7.91 / 7.35 — passes AA and AAA.
- **Text Muted on Background/Surface/Raised: 4.36 / 4.03 / 3.74 — FAILS AA for normal text on all three.** Muted is used in shipped code for 12sp timestamps, hints and meta lines. This is a real residual defect against the locked token, recorded plainly. Slice 78 does not change the locked muted token; fixing it needs an owner token decision (brighten muted or stop using it for text). The renders use secondary (not muted) for timestamps to avoid presenting the defect as acceptable; shipped code still uses muted there.
- Semantic accents on Background: Cyan 11.27, Green 10.59, Amber 12.20, Red 7.57 — pass AA normal; Purple 4.81 — passes AA normal on Background only (lower on raised surfaces; purple is used for large/section/icon roles in shipped code, so treat small purple text cautiously).
- Dark text on white primary fill: 20.36 — passes AAA.

Labels/targets (source evidence):

- 18 `contentDescription` assignments across `MainActivity.kt` +
  `SharedProjectsActivity.kt`, including Privacy Pulse
  ("Privacy Pulse"), composer "+" ("Start voice"), secure-entry
  field, reaction chip ("Reaction: emoji"), bubble overflow ("Message actions"), details rows and
  import controls. Icon-only controls that carry text (buttons)
  expose that text as their label.
- Touch targets: `TouchFeel.MIN_TARGET_DP = 48`;
  `configureTree`/`configureButton` sets minimumHeight/Width 48dp,
  and the permission card calls `TouchFeel.configureTree(card)`, so
  Allow once / Allow for session / Deny all get 48dp minima.
  Composer +/overflow use explicit `dp(48)` layouts; import and
  secure-entry controls set `minimumHeight = dp(48)`.
- Timestamps: shipped `HH:mm` at 12sp in muted (see contrast
  failure above); renders show the required readable form.

## 4. Permission-flow prototype evidence — which is which

Behaviour evidence is **tests + shipped source** (not the render):
`test_beast_slice68.py` proves the exact-scope flow —
Allow once / Allow for session (session button only when
`hasMapping && !sessionAllowed && capability == "read"`), Deny
never widened, same-exact-scope session reuse without re-prompt
for routine reads, grouped identical-scope pending count without
widening, microphone/no-grant refused, session end expires allows,
revoke re-prompts. The rendered image 03 is a **concept only**; no
UI runtime was executed to produce it.

Honest scope limit: **"Always allow" is not in the shipped
exact-scope permission card.** Shipped real-card buttons are
Allow once, Allow for session (conditional, above) and Deny. A
separate template-access panel offers once/session/5-minutes for a
template grant, which is a different surface and is not presented
as the exact-scope card. Slice 78 does not add Always allow.

Inspect equally accessible: the card fetches exact detail
non-consumingly (`approvalDetail` peek), shows action/resource/
purpose/access/duration as selectable text, starts at "Loading
exact permission…" and falls back honestly when detail is
unavailable. Deny sits beside Allow once at the same 48dp minimum.

## 5. Small-device layout proof

Image 05 is a **rendered concept at exactly 320dp width**
(640px at 2px/dp), not a device capture and not an Android layout
run. It shows: header fits, greeting wraps to two lines, shortcut
row fits with "Jumi Network" on one line (the generator asserts
the measured text width fits its column at the rendered size),
permission title wraps, the three permission buttons stack
full-width at 48dp each, and the composer sits above a safe-area
note. Shipped safe-area evidence is source-level:
`MainActivity.kt` composer adds `insets.systemWindowInsetBottom`
to its bottom padding via `setOnApplyWindowInsetsListener`.
No clipped label is claimed beyond this rendered concept; real
320dp device/emulator rendering remains unproven and gated.

## Guards and residuals (unchanged)

No motion on permission/secure surfaces (Slice 68 card has zero
`MotionFeel` calls; Slice 72/76 semantics stand — motion preference
recorded verbatim above, native MotionFeel only). Exactly one
`.handle(` in `MainActivity.kt`. `THIRD_PARTY_NOTICES.md`
byte-identical (324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106);
no dependency added. Default-deny gate and isolated
Personal/Project/Shared/Temporary memory untouched. Sparklet, not
Zozo, for specialist agents; no Grok/OpenMausBot branding.

Residuals gated, not claimed: EN ASR gated 635693775 bytes; cloud
relay not built (LAN/QR/manual only); Jumi^2 loaded=False; Zozo
beyond logo deferred; Slice 69 peer E2E is transport-only
(configured+pinned) with local same-device chat NOT E2E and plain
sync NOT encrypted-labelled; Slice 70 durable secrets refused
`no_secure_custody` (secure sheet not in normal flow); Slice 71
Project/Shared import UI omitted and native ChatGPT/Claude shapes
unsupported; Slice 74 learning is session_time host-invoked Python
API only (no phone wiring, RAM-only keys); Slice 75/77 specialists
are role labels over ONE gated executor (per-agent independent
execution NOT backed, no phone wiring); muted-text contrast
failure above; no Pixel/device/two-phone proof of any kind.
