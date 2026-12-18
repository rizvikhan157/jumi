# Slice 108 review report

Base: `ff7f7d9828494069a05c6de1668013b440360e38` (`ff7f7d9`, Slice
107, CI run 50267014265 attempt 1 success). Branch
`feat/jumi-beast-architecture` only; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. All new code
in this slice is original Jumi code; nothing is copied from any
upstream project, no new dependency is installed, and
`THIRD_PARTY_NOTICES.md` is unchanged (330095 bytes, sha256
`5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374`).

Owner order (18 Dec 2026): do the remaining items except Pixel
proof. This slice installs only the smallest safe
ready-to-enable steps that need no invented provider, endpoint,
permission or asset. No live search, live relay, vision, trained
model, licensed-ASR or device claim is made. No Pixel or
second-phone proof exists in this slice, and none is claimed.

## What Slice 108 installs

- Search-web, config-gated only: new original
  `jumi_runtime/search_web.py` validates an owner-supplied https
  search template (exactly one `{query}` placeholder, public host,
  port 443, no credentials, no other braces), validates and
  quotes the query, fetches at most 512KB with no retry, parses at
  most 5 http(s) result links, and audits metadata only (query
  sha256 prefix + count + host, never the query text). The
  `browser_search_web` tool registers only when a provider object
  reports `configured`; the bridge always holds an unconfigured
  provider by default, so nothing registers until the owner
  configures a template. Policy is CONFIRM/EXTERNAL, the skill
  permission is the existing `browser.open`, gateway scope is
  browser/execute with the provider host only as resource id, and
  the evidence verifier re-checks the cached result plus the
  audit digest without a second fetch. The specialist executor
  maps `search-web` dynamically for the browser role only when
  the live provider is configured. Unconfigured behaviour is
  unchanged and fail-closed: no tool, no network call, reason
  `search_provider_not_selected`. No search provider, URL, API
  key or credential is invented or hard-coded, and the configured
  template value is never echoed by status surfaces.
- Relay, preview only: `validate_relay_config` dry-run validates
  an owner-supplied https endpoint shape and configures/stores
  nothing. The existing transport still returns
  `relay_not_configured` until `configure` succeeds with a valid
  endpoint, sends only opaque E2E envelopes, and pairing still
  reports `plain_handoff` honestly (not encrypted, e2e 0) until a
  real encrypted path is proven. No relay server is provisioned
  and no endpoint or key is invented.
- Describe-photo/vision contract: a typed
  `DESCRIBE_PHOTO_CONTRACT` now states the required later
  contract (`vision_tool_not_available`, metadata is never a
  description, owner-approved vision provider behind the normal
  gates). No handler is registered and `describe-photo` stays
  fail-closed with reason `vision_tool_not_available`; confined
  photo name/format/size/hash metadata is never presented as a
  visual description.

## What stays fail-closed or owner-gated

- Search-web live use still needs an owner-supplied validated
  https template with a single `{query}` placeholder on a public
  host using port 443. Default remains
  `search_provider_not_selected`; there is no live-search claim
  in this slice.
- Relay live use still needs an owner-supplied clean https
  endpoint to configure and provision. Default remains
  fail-closed and pairing remains `plain_handoff`; there is no
  live-relay or encrypted-pairing claim in this slice.
- Describe-photo/vision still needs an owner-approved vision
  provider wired later as a gated tool. Default remains
  `vision_tool_not_available`; no fake vision and no description
  claim.
- Broader photo access is deliberately not installed. The
  confined app-private `jumi-photos` path is unchanged and broad
  `photos.read` stays denied. Exact owner choice still needed:
  keep confined-only, or approve a later user-action system
  Photo Picker path (no broad permission), or approve MediaStore
  broad access. The Photo Picker option is not silently chosen
  here because that Kotlin/UI wiring cannot be verified locally
  in this slice without risking the whole build.
- Licensed English ASR: no licensed asset path exists in the
  repo. The bundled notices in
  `platform/android-voice/app/src/main/assets/third_party_notices.md`
  record `English ASR whisper small.en` as **unverified
  (exception)** — no license stated at its exact former source —
  excluded from all CI APK builds since slice 11 and not to ship
  in a public APK until resolved. There is no `assets/asr/en`
  directory. Exact owner input still needed: a licensed English
  ASR asset source with license text and a pinned file before
  any bundling.
- Jumi2 model slot: already ready and integrity-bound from
  earlier slices (opt-in expected size/sha256/GGUF-header checks;
  `loaded` only with a runner, a valid manifest and a present
  file passing integrity). This slice makes no training, weight
  download or installed-model claim; the slot stays honestly
  unloaded without real weights.
- No Grok parity claim: Grok-level remains an ambition bar only.

## Candidate audit (none integrated)

Audit evidence was read live from GitHub on 18 Dec 2026. All
three remain `candidate` only; nothing below is installed,
copied, wired or attributed as a dependency in this slice.

| candidate | upstream | license shown by GitHub | HEAD observed | verdict |
| --- | --- | --- | --- | --- |
| MCP | `modelcontextprotocol/modelcontextprotocol` | NOASSERTION | `22b2c1a040990fbc07743a758002a72a278d3c33` | candidate/rejected for copy now: spec repo has no clean code license assertion, so no license-compatible code take is proven |
| rust-libp2p | `libp2p/rust-libp2p` | MIT | `7d4a2f52f199c4d4d4b7f75a5e08d85a61aac2a4` | candidate only: Rust P2P network stack with no Android phone-fit proof in this repo and a network surface in tension with current fail-closed invariants |
| LiteRT-LM | `google-ai-edge/LiteRT-LM` | Apache-2.0 | `da131a940a8a9ce645baa3db0e648c4c19e4385a` | candidate only: on-device inference runtime overlapping the existing llama.cpp/Jumi2 slot; needs model assets and Android phone-fit proof before any integration |

Earlier settled reuse is not redone: Hermes MIT `bounded_cache`
and `iteration_budget` were already really integrated and wired;
smolagents, llama.cpp, sherpa-onnx and Chaquopy/Kotlin predate
this slice. Pattern-only work stays labelled pattern-only and is
never presented as copied code.

## Guards held

Default-deny permission gateway remains the sole authority;
allowlist-only registration; risky search requires confirmation;
executed/verified success only on checked postconditions;
metadata-only audit carries no query text, photo content or
envelope plaintext; confined paths refuse traversal and broad
access; sensitive `photos.read` stays denied; no motion on
permission/secure surfaces was touched. Tests:
`test_beast_slice108.py` encodes the search template/query
validation, unconfigured-never-fetches, configured
confirmation/verification flow, executor dynamic mapping,
describe-photo contract, relay preview/opaque-only send, model
slot honesty, EN ASR blocker evidence, unchanged notices hash,
workflow wiring and bridge surface. The workflow list in
`.github/workflows/android-build.yml` adds the Slice 108 test
file after Slice 107.
