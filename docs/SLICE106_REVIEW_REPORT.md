# Slice 106 review report

Base: `fbc2796078329ade69c2a4c647fcb86e0686400a` (Slice 105, CI run
50246191647 attempt 1 success). Branch `feat/jumi-beast-architecture`
only; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
Original Jumi code only - nothing copied from upstream, no new
dependency, THIRD_PARTY_NOTICES.md unchanged (353397 bytes, sha256
`cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0`).

Done on the owner's 18 Dec 2026 order ("na hole koro" - if it is not
done, do it): finish the two code-feasible items Slice 105 left
unmapped, honestly inside the existing default-deny permission
gateway. Quality bar noted as ambition only: Grok-level
capability/UX on the phone within this locked architecture - no
parity claim and no device-proof claim is made.

## What Slice 106 does

- Confined photo find: `ConfinedPhotoReader` in `tools.py` mirrors
  the Slice 103/105 confined-note discipline over a host-supplied,
  app-private `jumi-photos` folder only - no MediaStore, no broad
  media-library scan, no photo permission in the manifest, no
  silent photo access. Only bare image filenames are accepted
  (.jpg/.jpeg/.png/.webp/.gif, case-insensitive, max name 80, max
  32 MiB); traversal, backslash, NUL, dotdot, leading-dot, symlink
  (in-folder or escaping), missing files and non-string names
  refuse. The format is sniffed from magic bytes (JPEG/PNG/GIF/
  WEBP) and must match the extension. Two tools are registered
  only when a host supplies a reader (the default registry is
  unchanged): `local_photo_list` (sorted valid-image names) and
  `local_photo_info` (metadata: filename, format, bytes, sha256
  prefix). Image bytes/content are never returned or audited -
  the audit holds metadata only. Empty or missing folder lists
  "0 local photos" and refuses info lookups.
- Permission vocabulary: a narrow new permission
  `confined_photos.read` is declared in `skills.py` and required
  by both tools in `skill_manifest.py`, explicitly distinct from
  the sensitive `photos.read` (broad library access), which
  stays denied at registration. `default_skills` gains a
  `confined_photos` skill only when the tools are actually
  registered. Both tools carry ALLOW/ROUTINE policy rows, and the
  Orchestrator gateway/scope mapping rides the existing
  file/read (info) and folder/read (list) resources - no new
  gateway resource is invented.
- Evidence verifiers: `verifiers()` re-derives both results
  fresh from the reader (re-list must equal the payload;
  re-derived metadata must equal the payload); a fabricated
  payload fails verification closed.
- Specialist executor mapping: `find-photo` maps to
  `local_photo_list`, and a bare image filename arriving via the
  descriptor `filename`, `resource_id`, or instruction text maps
  to `local_photo_info`. `ROLE_TOOLS["photo"]` is exactly those
  two tools. Host wiring: `configure_storage` gains
  `local_photos_dir` appended after `relay_endpoint` (every
  Slice 105 positional index holds), the reader global is
  cleared in `close_storage`, all three Orchestrator
  constructions and `default_orchestrator` pass it through, and
  both Kotlin hosts pass `"$base/jumi-photos"` in the same
  app-private pattern as `jumi-notes`.

## What stays fail-closed (not faked, not mapped)

- `describe-photo` stays `tool_unmapped` with the explicit reason
  `vision_tool_not_available`. Metadata is never labelled a
  description; a vision tool is later Jumi2 scope.
- `search-web` stays `tool_unmapped` with the explicit reason
  `search_provider_not_selected`. No search provider, URL
  template, API key or credential is invented here: choosing a
  provider (DuckDuckGo/Google/Bing/custom) is an owner
  product/privacy decision, and mapping search to bare-URL
  opening would dishonestly duplicate `open-link` (which itself
  stays behind its existing CONFIRM gate). Pairing/relay
  defaults are unchanged.
- No picker UI ships in this slice: files enter `jumi-photos`
  only by a host/owner act. A Photo Picker (user-selected single
  image) or MediaStore library permission, if the owner wants
  broader access than the confined folder, remains an owner
  decision - never silent access.

## Guards held

THIRD_PARTY_NOTICES.md unchanged; AndroidManifest still carries
no READ_MEDIA/READ_EXTERNAL_STORAGE; the registry carries no
search or describe tool; the default (readerless) registry is
unchanged; full workflow Python suite green locally (1233 tests,
111 files - Slice 105 baseline 1223/110 plus 10 new Slice 106
tests; the 7 impacted earlier test files carry minimal supersede
edits for the new mapping) before commit.

## Honestly remaining (not claimed here)

Owner decisions: search provider selection, and Photo
Picker/MediaStore scope if broader photo access is wanted;
`describe-photo` vision tool later. Real device/Pixel/
second-phone proof (later, by the owner); a live cloud relay
server (the owner supplies an https endpoint - transport code
only, no server exists); licensed English ASR later; Jumi^2
model later (slot ready, empty by plan); MCP, rust-libp2p and
LiteRT-LM remain candidates only - not integrated, pending
licence, phone-fit proof and an owner gate. No Grok parity
claim.

No device/Pixel/two-phone claim: this is code proven by
tests/CI only.
