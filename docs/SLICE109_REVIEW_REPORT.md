# Slice 109 review report

Base: `1f0cb21992a34077a3e3a9a313f45433e2f7f26b` (`1f0cb21`,
Slice 108, CI run 50280373213 attempt 1 success). Branch
`feat/jumi-beast-architecture` only; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. All new
code in this slice is original Jumi code; nothing is copied from
any upstream project, no new dependency is installed, and
`THIRD_PARTY_NOTICES.md` is unchanged (344015 bytes, sha256
`30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682`).

Owner order (18 Dec 2026): "jodi na pare kno parlo na karon
dekho and solve koro" — if Jumi cannot beat Wabi yet, find out
why, look at the reasons, and solve what can be solved in code.
This slice does the gap audit against the live code at HEAD and
installs every gap that is code-fixable now behind the existing
gates. No Pixel/device claim, no trained model, no live
search/relay/vision claim is made (see gates below).

## Why Jumi cannot beat Wabi yet — gap audit at 1f0cb21

Class (a) = code-fixable now, installed this slice.
Class (b) = owner-stage later by standing lock.
Class (c) = needs an external provider/endpoint/key/license
that has not been supplied. Nothing in class (b)/(c) was
invented, downloaded or silently enabled.

| Capability | Jumi state at base HEAD | Why it is not Wabi-parity | Class |
| --- | --- | --- | --- |
| Live brain/model | Integrity-bound Jumi2 slot (llama.cpp runner seam); `loaded` only with runner + valid manifest + present file passing size/sha256/GGUF checks. No weights shipped or installed. | No trained/installed model exists; chat has no live brain of its own. | (b) training + install later by owner lock |
| Browser use | `browser_open_url` installed (CONFIRM/EXTERNAL, validated https opener). `browser_search_web` installed in Python (Slice 108, config-gated) but **no Kotlin caller, no UI field and no startup restore**: on a phone the provider could never be configured, even with an owner template in hand. | Search existed only as unreachable Python. | (a) FIXED this slice |
| File access | Confined notes write/list/read, bounded file_read/list, text manual-import picker installed. Photos: metadata-only reader over the app-private `jumi-photos` folder, with **no user entry path** — files could enter only by host act, so the folder was empty on a real phone. | A user photo could not get in at all. | (a) FIXED this slice (user-picked copy-in) |
| Mail/calendar/computer connectors | None. Jumi is phone-local by design; no mail/calendar/computer provider is wired. | Wabi-class connectors do not exist here. | (c) owner provider decisions later; nothing invented |
| Voice ASR/TTS + wake | Bangla ASR (CC-BY-SA-4.0) + zh-en wake KWS (Apache-2.0) fetched at build; TTS via platform. English ASR code path exists (`JumiAsr` en spec) but the whisper-small.en asset has **no license at its exact source**, is excluded from all CI APKs since slice 11, and no licensed asset/license text exists in the repo (re-audited this slice: no `assets/asr/en`, `fetch_deps.sh` intentionally does not fetch it). | English speech recognition cannot ship honestly. | (c) needs licensed EN ASR asset + license text |
| Memory/learning | Isolated Personal/Project/Shared/Temporary memory, vault, learning preview/confirm, owner-armed daily scheduler installed. | Present by design; quality rides on the missing model (b). | installed |
| Multi-agent execution | Roster, specialist executor, delegate chain, Hermes iteration budget wired behind the gateway. | Present; search-web task now reachable when configured (see above). | installed |
| Network/pairing | LAN pairing + peer-E2E pinning code installed; relay transport code fail-closed with endpoint UI (Slice 105). Pairing honestly `plain_handoff` (not encrypted) until a real encrypted path is proven. | No relay server exists; no endpoint provisioned. | (c) owner https endpoint + provisioning later |
| Vision/describe-photo | Typed contract only (Slice 108), fail-closed `vision_tool_not_available`; metadata never presented as a description. | No vision capability. | (c) owner-approved vision provider later |
| On-device proof | CI already produces installable artifacts twice per run (`jumi-voice-debug-apk` + arm64 lite `jumi-voice-debug-apk-lite`, SHA-256 printed in the Report steps), but the only install checklist was stale M4 `dev33` (old Drive link/run, 2026-11-21). | No current, trustworthy path from CI artifact to a real Pixel proof. | (a) FIXED this slice (docs); actual proof stays (b) |

## What Slice 109 installs (all class (a))

- **Search-web Kotlin caller (both hosts + UI), mirroring relay.**
  New `SearchWebTransport`/`SearchWebReply` seam in
  `JumiCoreBridge.kt`; implemented in the direct Chaquopy host
  and the reflective host (`configure_search_web` /
  `search_web_status` bridge functions from Slice 108 — the
  Python side needed no change). Both hosts restore the
  owner template from `jumi_search` prefs after
  `configure_storage` (best effort; Python validation refuses
  an invalid stored value and search stays off). Details →
  Privacy & ownership gains a template field + Save button +
  status line (strings added); saving stores prefs then calls
  the same validated configure path, and details-open now also
  loads relay/search status honestly. Default (empty template)
  is unchanged: unconfigured provider, no tool registered, no
  network call, `search_provider_not_selected`. The template
  value is never echoed by status surfaces. Once the owner
  saves a real template later, the existing Slice 108 tool
  (CONFIRM/EXTERNAL, `browser.open`, metadata-only audit)
  becomes reachable from chat and from the browser specialist.
- **User-action system Photo Picker (confined copy-in).**
  `PickVisualMedia` (ImageOnly) launcher in `MainActivity` —
  no photo permission, no MediaStore query/scan, nothing opens
  until the owner taps "Add a photo (you pick)" in Details.
  The single picked item is copied capped at 8 MiB on a worker
  thread into the existing app-private `jumi-photos` folder
  under a generated bare name (`picked-<timestamp>.<ext>`), no overwrite, with the extension taken
  from magic bytes mirroring the Python `ConfinedPhotoReader`
  sniffer (jpeg/png/gif/webp), so picked files pass the
  reader's existing extension/content agreement. Status text
  reports the saved bare name or a reason token; bytes never
  leave the phone, no description is inferred, and the tools
  stay metadata-only (`local_photo_list`/`local_photo_info`
  behind the existing allowlist). Broader MediaStore access
  remains an explicit owner choice, not installed.
- **Current Pixel proof checklist.** New
  `docs/PIXEL_PROOF_CHECKLIST.md`: exact CI artifact names
  (lite recommended for Pixel), SHA-256 verification against
  the CI Report-step logs, install steps including the
  fresh-debug-key uninstall case, screenshot probes for chat,
  voice, confirmation deny, notes, photo picker, search/relay
  honesty and the secure box, the evidence pack to send back,
  and explicit non-claims. The stale M4 dev33 document is
  marked superseded by reference in the new sheet. No device
  proof is claimed by the document.

## What stays gated (unchanged by this slice)

- Jumi2 training/install, Pixel/second-phone proof: owner
  stages later by standing lock (checklist ready, proof not
  run or claimed here).
- Live search needs the owner's own validated https template
  saved on the phone (now possible via the new field);
  live relay needs the owner's https endpoint + provisioning;
  vision needs an owner-approved provider; licensed EN ASR
  needs a licensed asset with license text. No provider,
  endpoint, key, server or asset was invented or downloaded.

## Guards held

Default-deny permission gateway remains the sole authority;
allowlist-only registration; search stays CONFIRM/EXTERNAL
with metadata-only audit; photo entry is user-action only,
permission-free, capped and confined; executed/verified
success only on checked postconditions; no motion on
permission/secure surfaces was touched; notices unchanged.
Tests: `test_beast_slice109.py` encodes the search caller
wiring on both hosts, the picker constraints (no
permission/MediaStore), picked-name acceptance by the Python
reader, checklist currency, EN ASR absence evidence and the
unchanged notices hash. The workflow list in
`.github/workflows/android-build.yml` adds the Slice 109
test file after Slice 108.
