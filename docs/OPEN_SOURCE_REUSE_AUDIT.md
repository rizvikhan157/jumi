# Jumi — Open-Source Reuse Audit (slice 10)

**Date:** 2026-12-14 (Asia/Dhaka)
**Base:** branch `feat/jumi-beast-architecture` at
`ebdac0d659a6c6543e0fb8dc5726e4fcae4d9146` (slice 9)
**Scope of this slice:** exact-commit audit of Hermes Agent, OpenClaw and
Goose only. **No code was vendored, copied or imported in this slice**, and
no runtime behaviour changed. The only library actually reused by Jumi so
far remains **smolagents 1.23.0 (Apache-2.0)** through Jumi's own guarded
adapter (see `docs/DEPENDENCY_LICENSE_INVENTORY.md` §2).

## Jumi's gates (the compatibility yardstick)

Every candidate is judged against Jumi's non-negotiable chain, stated in
`docs/ARCHITECTURE.md`:

> instruction → typed plan → allowlisted permission → local execution →
> postcondition verification → JSONL log

with these exclusions: no arbitrary shell, no unrestricted paths, no silent
network actions. **The model only proposes**; permission, approval,
verifier and allowlist decisions happen outside the model.

Runtime fit is also judged: phone-first Android, Chaquopy Python 3.11,
sherpa-onnx voice stack, low disk/RAM. A candidate whose core assumes a
desktop/server host, a shell, a daemon, or cloud calls starts with a
presumption against it, whatever its license says.

Verdicts below mean:

- **adaptable** — a separable component could be adapted in a later slice
  under Jumi's gates without importing the project's own agent loop;
- **pattern-only** — only the design pattern is usable (reimplemented in
  Jumi's own code); wholesale reuse would break a gate;
- **incompatible** — the project's core assumptions conflict with Jumi's
  gates or runtime, so not even component reuse is recommended without a
  fresh, file-level audit saying otherwise.

## Method and its limits (stated plainly)

- This repo's docs named "Hermes Agent", "OpenClaw" and "Goose" without
  URLs (`docs/ARCHITECTURE.md` §5, inventory §4). Canonical repos were
  identified by exact name + the specific feature each doc already credits
  (Hermes: procedural skills; OpenClaw: session/event/plugin shape;
  Goose: extensible tool + MCP integration). Same-named unrelated projects
  were excluded on that basis (e.g. `pressly/goose`, a database migration
  tool, is not the Goose credited in Jumi's docs).
- Each pinned SHA is the repo's `main` HEAD at audit time, resolved through
  the GitHub API. Licenses were read at that exact SHA (`LICENSE` file via
  the license endpoint with `?ref=<pinned-sha>`).
- Structure was assessed from GitHub API metadata at the pinned SHA:
  language bytes, repo size, root and selected subdirectory listings, and
  README content. **No repo was cloned** (disk was critically low and a
  clone was unnecessary for this slice's questions), and **no candidate
  module was read file-by-file**. Verdicts therefore rest on each
  project's observable host/runtime/tool assumptions (terminal backends,
  gateways, daemons, browser tools, MCP execution), not on a line-level
  code audit. Any future adaptation slice must first audit the exact
  files it proposes to touch.

## Summary

| Source | Canonical repo | Pinned commit (full SHA) | License at pinned SHA | Verdict |
|---|---|---|---|---|
| Hermes Agent | https://github.com/NousResearch/hermes-agent | `b12615d9a6c6962bc055b3de92dc1a5b65e8155d` | MIT (license-file text; GitHub detection NOASSERTION — see §Hermes) | pattern-only |
| OpenClaw | https://github.com/openclaw/openclaw | `1d87327f74b72c7d976b35a80071b09a7f3e9e18` | MIT | incompatible |
| Goose | https://github.com/aaif-goose/goose | `b87aff279222ebf269f228651120043023c749bf` | Apache-2.0 | incompatible |

Commit dates at the pinned SHAs: Hermes `2026-12-13T18:53:12Z`;
OpenClaw `2026-12-13T18:54:51Z`; Goose `2026-12-11T22:58:45Z`.
Goose note: `block/goose` now resolves to `aaif-goose/goose` (same
creation date, `gh repo view block/goose` reports `aaif-goose/goose`);
the current canonical URL above is the one to cite.

---

## Hermes Agent — NousResearch/hermes-agent

- **Canonical URL:** https://github.com/NousResearch/hermes-agent
- **Pinned commit:** `b12615d9a6c6962bc055b3de92dc1a5b65e8155d`
  (https://github.com/NousResearch/hermes-agent/commit/b12615d9a6c6962bc055b3de92dc1a5b65e8155d)
- **License:** MIT by license-file text (`LICENSE` at the pinned SHA,
  Copyright (c) 2025 Nous Research, 1540 bytes), **with a caveat**: after
  the MIT text the file appends a "Third-Party Credentials and Fork
  Notice" (forks/redistributions must use their own Google Cloud OAuth
  client and must not reuse Nous Research's). Because of that appended
  notice GitHub's license detection reports `NOASSERTION` / "Other" for
  this repo, even though the README badge says MIT. Recorded here as
  **MIT (license-file text; GitHub SPDX NOASSERTION)** — any future
  vendoring must bundle the full file including the fork notice and must
  not reuse their OAuth client ID.
- **Observed shape at the pinned SHA:** Python 67.8% / TypeScript 28.2%
  (GitHub language bytes); repo size 1,752,277 KB. Root includes
  `agent/`, `approval/`, `tools/`, `skills/`, `gateway/`, `cron/`,
  `browser/`, `terminal_backends/`, `plugins/`, `providers/`, messaging
  bots and a TUI. The README describes a single gateway process serving
  Telegram/Discord/Slack/WhatsApp/Signal/CLI, subagent delegation, and
  six built-in terminal backends (local, Docker, SSH, Modal, Daytona,
  Vercel Sandbox).
- **Gate assessment:** Hermes has its own approval machinery
  (`approval/gate.py`, `tools/approval*.py` were listed, not audited
  file-by-file) and a Python core, which is closer to Jumi's runtime than
  the other two. But its centre of gravity is a host agent: terminal
  backends that run commands, browser tools, cron, gateway channels and
  provider/cloud calls. Importing that loop wholesale would put execution
  *inside* the model-driven agent — exactly what Jumi's
  propose-only-then-allowlist design forbids — and would drag a
  desktop/server assumption set (Docker/SSH backends, always-on gateway)
  onto a phone.
- **Verdict: pattern-only.** The one pattern Jumi already took is the
  right one: the declarative procedural-skill record with no code
  loading, reimplemented in `jumi_runtime/skills.py` (a skill references
  only already-allowlisted tools and refuses dynamic import/eval).
- **First candidate (for a later slice, Main's call):** none to vendor
  yet. The closest separable idea remains that skill record, already
  adapted as a pattern. If a later slice wants more from Hermes, it
  should start with a file-level audit of one named module under
  `skills/` or `approval/` at a newly pinned SHA — not with importing
  the Hermes loop, gateway, terminal backends or tools.
- **Non-goals:** no Hermes code, skills, prompts or tool definitions are
  copied by this slice; no terminal/browser/cron/gateway capability is
  adopted.

## OpenClaw — openclaw/openclaw

- **Canonical URL:** https://github.com/openclaw/openclaw
- **Pinned commit:** `1d87327f74b72c7d976b35a80071b09a7f3e9e18`
  (https://github.com/openclaw/openclaw/commit/1d87327f74b72c7d976b35a80071b09a7f3e9e18)
- **License:** MIT (`LICENSE` at the pinned SHA; GitHub SPDX `MIT`;
  Copyright (c) 2026 OpenClaw Foundation).
- **Observed shape at the pinned SHA:** TypeScript 88.7% / Swift 5.1% /
  Kotlin 2.0% (GitHub language bytes); repo size 23,277,943 KB — by far
  the largest of the three. Root includes a Node/TypeScript core
  (`src/agents`, `src/channels`, `src/daemon`, `extensions/`, `gateway-*`
  entrypoints, `openclaw.mjs`), plus `apps/` (android/ios/macos/linux
  shells) that was listed but not audited file-by-file. The README
  describes an assistant that "runs on your own computer", meets users in
  20+ external channels, installs a daemon (`openclaw onboard
  --install-daemon`), and ships a daily update check on by default.
- **Gate assessment:** the core is a long-lived Node gateway/daemon
  speaking to external messaging channels and external model harnesses —
  the opposite pole from Jumi's phone-local, no-silent-network design.
  Its plugin/channel ecosystem executes through the gateway's own tool
  surface, not through Jumi's allowlist → approval → verifier chain.
  TypeScript/Node also does not run inside Jumi's Chaquopy Python phone
  runtime, and the repo's scale alone disqualifies wholesale reuse on a
  phone-class budget. (The `apps/android` shell existing at top level
  does not change this: it was not audited, and the agent core it would
  talk to is still the gateway.)
- **Verdict: incompatible** for reuse as a Jumi component. The only thing
  Jumi took — and the only thing this audit endorses taking further — is
  vocabulary already recorded in `docs/ARCHITECTURE.md` §5: the
  session/event/plugin *shape* as a naming pattern.
- **First candidate:** none. No OpenClaw component is recommended for
  adaptation in a later slice on this evidence.
- **Non-goals:** no OpenClaw code, skills, extensions or channel/provider
  integrations are copied or adopted; Jumi takes no daemon, gateway, or
  update/telemetry behaviour from it.

## Goose — aaif-goose/goose (formerly block/goose)

- **Canonical URL:** https://github.com/aaif-goose/goose
- **Pinned commit:** `b87aff279222ebf269f228651120043023c749bf`
  (https://github.com/aaif-goose/goose/commit/b87aff279222ebf269f228651120043023c749bf)
- **License:** Apache-2.0 (`LICENSE` at the pinned SHA; GitHub SPDX
  `Apache-2.0`). Clean, standard text; no exception recorded.
- **Observed shape at the pinned SHA:** Rust 72.7% / TypeScript 22.8% /
  Python 1.2% (GitHub language bytes); repo size 1,008,045 KB. A Rust
  workspace (`crates/goose`, `goose-cli`, `goose-mcp`, `oi-kit-*`),
  `workflow_recipes/`, desktop app and terminal client. The README
  describes a general-purpose agent for coding/research/automation that
  installs, executes, edits and tests, extensible via MCP.
- **Gate assessment:** Goose's value proposition is an autonomous agent
  that executes tools (including through MCP extensions) on a
  desktop/terminal host. That execution model — the agent loop owning
  tool calls, edits and shell-adjacent work — conflicts with Jumi's
  propose-only gate, and a Rust workspace cannot be reused inside
  Chaquopy Python on Android. The Apache-2.0 license is not the obstacle;
  the host/runtime/tool assumptions are.
- **Verdict: incompatible** for reuse as a Jumi component. As with
  OpenClaw, the recorded pattern ("extensible tool + MCP integration
  shape", `docs/ARCHITECTURE.md` §5) is the only takeaway, and Jumi has
  not imported anything from it.
- **First candidate:** none. No Goose component is recommended for
  adaptation in a later slice on this evidence.
- **Non-goals:** no Goose code, recipes, MCP extensions or oi-kit crates
  are copied or adopted.

---

## Cross-cutting conclusion

1. **No whole framework fits Jumi.** Hermes's loop assumes terminal
   backends and a gateway; OpenClaw's assumes a Node daemon and external
   channels; Goose's assumes a Rust desktop agent that executes. Each
   would break at least one of: model-only-proposes, allowlisted
   permission, postcondition verification, no arbitrary shell, no
   unrestricted paths, no silent network.
2. **Licenses are not the blocker** — MIT (Hermes, with its fork-notice
   caveat; OpenClaw) and Apache-2.0 (Goose) all permit reuse with notice.
   Runtime/host fit is the blocker. That is why slice 10 vendors nothing:
   there is currently no audited, separable, gate-compatible component
   whose code Jumi should carry.
3. **What Jumi actually reused stays:** smolagents 1.23.0 as a library
   (guarded adapter, `ToolCallingAgent` only) and patterns reimplemented
   in Jumi's own stdlib code (Hermes skill record → `skills.py`;
   OpenClaw session/event/plugin and Goose tool/MCP shapes as vocabulary
   in `docs/ARCHITECTURE.md` §5, nothing imported).
4. **If Rizvi wants more open-source *code* inside Jumi next**, the honest
   next step is a file-level audit of one small, named, separable Hermes
   module (Python, closest runtime) at a fresh pinned SHA — with the
   English whisper license gate and the Pixel proof still handled as
   their own separate items. Slice 10 deliberately decides none of that.

## Explicit non-goals of slice 10

- No vendored/copied code from Hermes Agent, OpenClaw or Goose.
- No runtime, architecture, build or APK behaviour change; the frozen
  `spoken`/`status`/`pending_token` wire and the honestly empty on-device
  Jumi-1 slot (`loaded=False`, no runner, no weights) are unchanged.
- No resolution of the English whisper-small.en license gate (separate
  item: unverified, in full debug APK via `fetch_deps.sh`, excluded from
  lite, must not ship in a public APK until resolved). Slice 11 later
  enforced this gate in the build by excluding the asset from all CI
  APK builds via `fetch_deps.sh` (see the inventory slice-11 record).
- No device-verified claim. Phone proof still requires Rizvi's Pixel 6
  install of the CI lite APK plus screenshot/log evidence.
