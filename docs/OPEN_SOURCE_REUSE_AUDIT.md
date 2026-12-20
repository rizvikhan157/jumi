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

---

## Slice 12 — Hermes `approval/` module file-level audit (2026-12-14)

### Re-pin and license re-verification

- Fresh Hermes main HEAD at slice-12 audit time:
  `8638d83597e89a1f14c18b5059e7dafa42a9cc1b` (2026-12-13T19:10:44Z),
  https://github.com/NousResearch/hermes-agent/commit/8638d83597e89a1f14c18b5059e7dafa42a9cc1b
- Delta vs slice-10 pin: this SHA differs from the slice-10 pin
  `b12615d9a6c6962bc055b3de92dc1a5b65e8155d`. It is a newer main HEAD
  (2026-12-13 evening UTC, after the slice-10 audit). The LICENSE file
  is unchanged in size (1540 bytes).
- License re-verified at this exact SHA via the GitHub API at
  `?ref=8638d83597e89a1f14c18b5059e7dafa42a9cc1b`: the file is still the MIT license text
  (Copyright (c) 2025 Nous Research) with the appended
  "Third-Party Credentials and Fork Notice" tail (forks need their own
  Google OAuth client; the MIT text does not grant reuse of the Nous
  client ID). GitHub SPDX at `?ref=8638d83597e89a1f14c18b5059e7dafa42a9cc1b` is still `NOASSERTION`.
  The NOASSERTION caveat therefore persists; the license-file text is
  MIT, but no clean SPDX identification exists at this SHA either.
- Method limits (honest): the Hermes repository (~1.7 GB) was **not**
  cloned (disk critically low). All evidence came from the GitHub API
  tree/contents endpoints and raw file reads of the chosen module
  only, one file at a time into own temp, deleted immediately. Every
  one of the 42 files in `approval/` was scanned programmatically
  (line count, top-level definitions, import roots, and
  exec/network/filesystem/gateway-terminal/dynamic-import/credential
  keyword flags). Import sections and module docstrings were
  close-read for `gate.py`, `prompt.py`, `floors.py`,
  `detection/patterns.py`, and all of `provenance.py`. The two largest
  files were **not** read line-by-line in full: `gate.py` is 1634
  lines and `detection/patterns.py` is 1897 lines; their verdicts rest
  on the scan, the close-read heads, and their import graphs. No
  other Hermes module was read in this slice.

### Chosen module: `approval/` — and why `skills/` is deferred

Chosen: **`approval/`** (42 files: 17 top-level `.py` files plus
`detection/` with 25 files). Rationale: `approval/` is actual Python
code whose job — allow / prompt / deny / allowlist decisions before
execution — maps directly onto Jumi's permission gate
(`jumi_runtime/policy.py`, `security.py`, `execution.py`). A
file-level audit there answers the concrete slice-10 question: is any
piece separable into Jumi's chain (model only proposes → typed plan →
allowlisted permission → local execution → postcondition verification
→ JSONL log)?

Deferred: **`skills/`** was **not** audited file-by-file. At the
pinned SHA, `skills/` listed via the API is a bundled *content*
library — `AGENTS.md` plus category directories (`apple`,
`autonomous-ai-agents`, `creative`, `devops`, `email`, `index-cache`,
`media`, `note-taking`, `productivity`, `research`, `social-media`,
`software-development`, `web`) — not a code module comparable to
Jumi's `jumi_runtime/skills.py` (`Skill`, `SkillRegistry`,
`default_skills`, 152 lines, stdlib + `.security.redact` only).
Auditing content files would not answer a code-separability question,
so `skills/` is explicitly deferred to a possible future,
separately-scoped content-format comparison. Nothing in this slice
changes the slice-10 note that the declarative skill-record pattern
was already reimplemented in Jumi's `skills.py`.

### Jumi comparison surface (read first, current code)

- `policy.py` (233 lines, stdlib only): `ToolPolicy`,
  `ToolPolicyTable`, `ALLOW`/`CONFIRM`/`DENY` with a rank map and
  `most_restrictive`. Decisions are over **typed tool names**, never
  over shell command text.
- `security.py` (341 lines, stdlib + `.policy`): `Status`, `Outcome`,
  `ToolSpec`, `PermissionDenied`, `Allowlist` (unknown tool name ⇒
  BLOCKED), `ApprovalLedger`, `GatedExecutor`, `Verifier`, `redact`.
- `execution.py` (140 lines): `DeferredApprovals`,
  `VerifiedExecutor`, `denial_wording`, `confirm_outcome` — the
  confirm path rides the frozen `pending_token` wire, on-device.
- `skills.py` (152 lines): `Skill`, `SkillRegistry`, `default_skills`.
- `tools.py` / `tool_registry.py`: typed registry over allowlisted
  `ToolSpec`s. `orchestrator.py` wires execution/emotion/memory/
  micro-agents/shadow/skills. There is **no shell at all** in Jumi:
  no subprocess surface, no terminal backend, no gateway queues.

### Per-file verdicts — `approval/` at `8638d83597e89a1f14c18b5059e7dafa42a9cc1b`

Line counts and import roots are from the slice-12 programmatic scan.
Verdict key: **inseparable** = imports/operates inside Hermes
`agent`/`gateway`/`tools`/`terminal_backends`/`hermes_cli` runtime or
polls/prompts through it; **shell-only pattern** = separable Python
but its whole purpose is classifying arbitrary shell command text, a
surface Jumi excludes by design; **duplicate** = pure code whose
pattern Jumi already implements in cleaner form.

| File | Lines | Coupling (scan) | Verdict |
|---|---|---|---|
| `approval/__init__.py` | 22 | intra-repo package marker | inseparable (package entry, no standalone logic) |
| `approval/gate.py` | 1634 | imports `agent, gateway, tools, hermes_cli, hermes_constants, hermes_yaml, utils`; gateway/terminal hits 119; dynamic import | **inseparable** — the session approval engine (yolo, gateway queues, denial breaker) is built into the Hermes runtime |
| `approval/context.py` | 510 | imports `agent, gateway, tools, hermes_cli, utils`; gateway/terminal hits 41 | **inseparable** — contextvars for CLI/gateway/cron approval contexts |
| `approval/prompt.py` | 376 | imports `prompt_toolkit, tools, agent`; gateway/terminal hits 13 | **inseparable** — CLI prompt surface for `gate.py`; Jumi confirms on-device via `pending_token`, no terminal prompt |
| `approval/floors.py` | 281 | imports `hermes_cli, tools, utils` + `approval.detection.*` | **inseparable** — pre-gate deny/allowlist over shell-command globs; Jumi's `ToolPolicyTable` DENY is over typed tool names, already implemented |
| `approval/write_approval.py` | 416 | imports `gateway, tools, hermes_cli, utils`, filesystem staging | **inseparable** — staged-write approval for Hermes file tools; Jumi has no such write tool surface |
| `approval/gateway_wait.py` | 312 | imports `agent, gateway`-adjacent `tools`; gateway/terminal hits 21 | **inseparable** — blocking gateway round-trip waiting for a human answer |
| `approval/clarify_gateway.py` | 301 | imports `terminal_backends, tools, hermes_cli, approval` | **inseparable** — gateway clarify-question plumbing |
| `approval/smart.py` | 248 | imports `agent, approval` | **inseparable** — "guardian LLM" policy hook inside the Hermes agent loop; Jumi's model only proposes and cannot approve |
| `approval/human_wait.py` | 160 | imports `agent, terminal_backends, approval` | **inseparable** — human-wait ceilings/heartbeats for terminal backends |
| `approval/human_input_hooks.py` | 72 | imports `agent, gateway, hermes_cli, approval` | **inseparable** — hook firing into agent/gateway surfaces |
| `approval/notify_lease.py` | 110 | imports `approval` only (stdlib `contextvars, weakref`) but gateway/terminal hits 9 | **inseparable** — session notify-lease for the gateway approval flow; depends on `gate.py` session state |
| `approval/slash_confirm.py` | 106 | imports `approval` only; gateway/terminal hits 4 | **inseparable** — slash-command confirm registry for the Hermes CLI/gateway |
| `approval/yolo.py` | 111 | imports `tools, approval`; gateway/terminal hits 4 | **inseparable** — session yolo-mode toggles incl. gateway restore; opposite of Jumi's always-on gate |
| `approval/clarify_batch.py` | 31 | stdlib only, but gateway/terminal hits 2; purpose is settling gateway clarify batches | **inseparable** (pattern) — tiny helper whose only caller is the gateway clarify flow |
| `approval/provenance.py` | 49 | **no imports at all** | **duplicate** — pure result-record helpers (`preapproved_result`, `allowlisted_result`, `preapproval_note`) ≈ Jumi's typed `Outcome`/`Status` records in `security.py`, which Jumi already has in cleaner form |
| `approval/threat_patterns.py` | 270 | imports `re, unicodedata` only | **duplicate** — text threat scanning ≈ Jumi `redact()` territory in `security.py`; no shell-free Jumi surface needs a second redactor |
| `approval/detection/__init__.py` | 29 | package marker | inseparable (package entry) |
| `approval/detection/patterns.py` | 1897 | imports `agent, cron, utils, tempfile` + most of `detection/`; gateway/terminal hits 79, credential hits 39 | **inseparable** — the dangerous-command pattern table; imports Hermes `agent.file_safety` and cron internals, and classifies shell text Jumi never produces |
| `approval/detection/self_repo_guard.py` | 579 | imports `subprocess, importlib, hermes_cli, hermes_constants`; exec hits 5, dynamic imports | **inseparable** — shells out and dynamically imports inside the Hermes repo layout |
| `approval/detection/sudo_stdin.py` | 186 | imports `agent, approval` | **inseparable** — sudo-stdin shell guard, coupled to `agent` |
| `approval/detection/home_fold.py` | 193 | imports `hermes_constants, hermes_platform`; credential hits 5 | **inseparable** — Hermes-home path folding for shell detection |
| `approval/detection/hermes_store.py` | 33 | imports `hermes_cli, re` | **inseparable** — Hermes store path constants |
| `approval/detection/config_set.py` | 33 | no imports; data constants | shell-only pattern (Hermes config-set rules; no Jumi shell/config surface) |
| `approval/detection/remote_vcs.py` | 124 | imports `importlib, approval, re`; dynamic imports 2 | shell-only pattern — git remote-write detection for shell commands |
| `approval/detection/applescript.py` | 306 | imports `approval, re`; exec hit 1 | shell-only pattern — osascript command classification |
| `approval/detection/wmic.py` | 67 | imports `approval, re`; gateway/terminal hits 5 | shell-only pattern — WMIC shadow-delete shell matcher |
| `approval/detection/wrappers.py` | 456 | imports `approval, itertools, os, re` | shell-only pattern — command-wrapper unwrapping for shell detection |
| `approval/detection/fetch_exec.py` | 205 | imports `approval, re` | shell-only pattern — download-then-run shell matcher |
| `approval/detection/shell_heredoc.py` | 360 | imports `re` only | shell-only pattern — heredoc parsing to classify shell text |
| `approval/detection/env_split.py` | 204 | imports `approval, re, shlex` | shell-only pattern — env-assignment splitting for shell detection |
| `approval/detection/quoted_args.py` | 170 | imports `approval, re` | shell-only pattern — quoted-argument rewriting for shell detection |
| `approval/detection/ansi_c.py` | 135 | imports `re` only | shell-only pattern — ANSI-C quoting expansion for shell detection |
| `approval/detection/parser_budget.py` | 301 | imports `approval` + stdlib | shell-only pattern — scan budget/memoisation for the shell parser |
| `approval/detection/git_options.py` | 84 | imports `re` only | shell-only pattern — git option parsing for shell detection |
| `approval/detection/grep_spans.py` | 83 | imports `approval, os` | shell-only pattern — grep-span variants for shell detection |
| `approval/detection/shell_tokens.py` | 82 | imports `approval` only | shell-only pattern — shell tokeniser with spans |
| `approval/detection/windows_hardline.py` | 78 | imports `re` only | shell-only pattern — Windows hardline shell patterns |
| `approval/detection/deny_projection.py` | 90 | imports `approval, os` | shell-only pattern — deny-rule projection for shell detection |
| `approval/detection/quoted_newlines.py` | 38 | imports `approval` only | shell-only pattern — quoted-newline masking for shell detection |
| `approval/detection/pipe_launchers.py` | 39 | no imports; one regex | shell-only pattern — pipe-launcher regex for shell detection |
| `approval/detection/variation_selectors.py` | 19 | imports `re` only | shell-only pattern — unicode variation-selector masking for shell detection |

Counts: 42 files audited. Inseparable from the Hermes runtime: the
17 top-level files except `provenance.py`/`threat_patterns.py`, plus
`detection/__init__.py`, `patterns.py`, `self_repo_guard.py`,
`sudo_stdin.py`, `home_fold.py`, `hermes_store.py` (23 files).
Shell-only patterns (separable Python, no Jumi surface): 17
`detection/` files. Pure duplicates of patterns Jumi already has: 2
files (`provenance.py`, `threat_patterns.py`).

### Overall verdict

**No adaptation from Hermes `approval/` is justified.** Three
independent reasons, any one sufficient:

1. The decision engine itself (`gate.py`, `context.py`, `prompt.py`,
   `floors.py`, the gateway/human waits, `smart.py`, `yolo.py`) is
   inseparable from Hermes's `agent` / `gateway` / `tools` /
   terminal-backends runtime. Carrying any of it would drag in the
   loop Jumi's design forbids.
2. The separable bulk (`detection/`) exists to classify **arbitrary
   shell command text** — heredocs, sudo-stdin, fetch-then-run,
   WMIC, osascript. Jumi has no shell by design: tools are typed,
   allowlisted `ToolSpec`s, and an unknown name is BLOCKED before any
   text classification could apply. There is no Jumi surface for
   these patterns to attach to.
3. The only two pure, runtime-free files duplicate what Jumi already
   implements: `provenance.py` result records ≈ `Outcome`/`Status`
   (`security.py`), user-deny-before-prompt ≈ `ToolPolicyTable` DENY
   (`policy.py`, over typed names rather than shell globs), and
   `threat_patterns.py` text scanning ≈ `redact()` (`security.py`).
   Rewriting them would add a second implementation of existing
   gates, not a new capability.

This confirms, at file level, the slice-10 repo-level verdict for
Hermes (pattern-only). OpenClaw and Goose verdicts are unchanged and
were not re-audited in this slice. Nothing was vendored; the only
library actually reused in Jumi remains **smolagents 1.23.0**.
`THIRD_PARTY_NOTICES.md` is untouched by this slice (nothing new is
bundled), and the slice-11 English-whisper exclusion from all CI APK
builds is intact.

### Slice-13 recommendation

**Honestly none — no slice-13 adaptation from Hermes `approval/`.**
Do not vendor, copy, or rewrite any `approval/` file into Jumi; the
audit shows there is no separable, gate-compatible piece whose
pattern Jumi does not already have. If a future slice wants a Hermes
follow-up at all, the only unfalsified candidate is the deferred
`skills/` *content-format* comparison against `skills.py` — a
separate, explicitly-scoped audit decision for Rizvi/Main, not an
approval-code adaptation. The already-open items (Pixel 6 proof,
licensed English ASR conversion, real Jumi-1 runner/weights) remain
separate later slices.

### Explicit non-goals of slice 12

- No vendored/copied/adapted Hermes code; no runtime, architecture,
  build, or APK behaviour change. The frozen `spoken`/`status`/
  `pending_token` wire and the honestly empty Jumi-1 slot
  (`loaded=False`, no runner, no weights) are unchanged.
- No `skills/` file-level audit (deferred above); no OpenClaw or
  Goose re-audit.
- No English whisper re-inclusion or conversion (slice-11 build
  exclusion intact); no Jumi-1 weights/training/runner.
- No device-verified claim. Phone proof still requires Rizvi's
  Pixel 6 install of the newest CI lite APK plus screenshot/log.

## Slice 13 — Hermes `skills/` content-format comparison vs Jumi `skills.py` (2026-12-14)

Scope: the one unfalsified Hermes follow-up left by slice 12. Slice 12
deferred `skills/` because at its pin it is a bundled **content
library**, not code comparable line-by-line to
`jumi_runtime/skills.py`. Slice 13 therefore compares **format** —
file layout, frontmatter/metadata schema, activation, tool/permission
declarations, versioning, body structure, and the index mechanism —
against Jumi's current declarative `Skill` record. Audit/comparison
only: **no Hermes skill content or code is vendored, copied, or
adapted in this slice, and there is no runtime change.** Under the
license caveat below (MIT text + appended Third-Party Credentials and
Fork Notice, GitHub SPDX still `NOASSERTION`), **no sample skill
content may be copied into Jumi in this slice**; this is a comparison
of format only, no content reuse. OpenClaw, Goose, and Hermes
`approval/` were not re-audited.

### Fresh pin and license re-verification

Hermes main HEAD was re-pinned live at audit time via the GitHub API:

- `8638d83597e89a1f14c18b5059e7dafa42a9cc1b`, committer date
  `2026-12-13T19:10:44Z`,
  https://github.com/NousResearch/hermes-agent/commit/8638d83597e89a1f14c18b5059e7dafa42a9cc1b
- Delta: this is **unchanged from the slice-12 pin**
  `8638d83597e89a1f14c18b5059e7dafa42a9cc1b` (same SHA, same date — no
  new Hermes commit landed between the slice-12 and slice-13 audits),
  and it differs from the slice-10 pin
  `b12615d9a6c6962bc055b3de92dc1a5b65e8155d`.

LICENSE re-verified at that exact SHA via the GitHub API at
`?ref=8638d83597e89a1f14c18b5059e7dafa42a9cc1b`: still 1540 bytes, MIT
text (Copyright (c) 2025 Nous Research) plus the appended
Third-Party Credentials and Fork Notice; GitHub SPDX is still
`NOASSERTION` (the caveat persists, confirmed via
`gh api repos/NousResearch/hermes-agent/license?ref=<sha>` →
`spdx_id: NOASSERTION`, `size: 1540`).

### `skills/` structure at the pin

Method: no clone (repo ~1.7 GB, disk critically low); GitHub API
recursive tree (streamed through a counting script, `truncated=
False`, 32751 total repo entries) plus raw reads of `skills/` files
only, one file at a time, piped — nothing saved to the worktree.

- `skills/` tree entries: **388**; blobs (files): **300**.
- Skills (`SKILL.md` files): **43**, in 43 distinct
  `skills/<category>/<skill>/` directories.
- Category directories (12) plus `AGENTS.md` (6053 bytes, the governing
  authoring doc, read in full) plus `index-cache/` (3 json files).
  Blob counts by top-level directory (includes each skill's support
  files): `creative` 153 (9 skills), `productivity` 59 (8 skills),
  `autonomous-ai-agents` 27 (4 skills), `software-development` 26
  (8 skills), `research` 9 (3 skills), `apple` 5 (4 skills), `email`
  5 (2 skills), `media` 4 (1 skill), `web` 3 (1 skill),
  `social-media` 2 (1 skill), `note-taking` 2 (1 skill), `devops` 1
  (1 skill), `index-cache` 3, `AGENTS.md` 1. Sum of skill counts:
  4+4+9+1+2+1+1+8+3+1+8+1 = 43.
- File extensions across the 300 blobs: `.md` 237, `.py` 46, `.sh` 5,
  `.json` 3 (all in `index-cache/`), `.js` 2, `.html` 2, `.mjs` 1,
  `.yaml` 1, extensionless 3 (per-skill `LICENSE` files). There is
  **no JSON schema file** in `skills/`; the only `.json` files are the
  three `index-cache/` hub caches.
- Per-skill layout: `skills/<category>/<skill>/SKILL.md` is the entry
  point. Optional sibling support directories follow the loader's
  support-dir set (`references/`, `templates/`, `assets/`, `scripts/`
  — `SKILL_SUPPORT_DIRS` in the loader): e.g. `github` carries
  `references/*.md`, `scripts/gh-env.sh`, `templates/`; `p5js`
  carries `scripts/*.js|sh` + `templates/viewer.html`; `maps` carries
  `scripts/maps_client.py`; `microsoft-office` and `pdf` carry
  `scripts/` + `tests/` + a per-skill `LICENSE`. Some skills are
  markdown-only (`obsidian`, `arxiv`).

### Format schema (from `skills/AGENTS.md`, samples, and the one loader)

Governing doc: `skills/AGENTS.md` states the frontmatter fields and
authoring standards (a `tests/skills/test_authoring_standards.py`
enforces them in Hermes CI — that test file was **not** read in this
slice; the standard is taken from `AGENTS.md` wording only).

Frontmatter (YAML between `---` markers at the top of `SKILL.md`).
Present in **all 12 samples** read (core set):

- `name` (string; equals the skill directory name in every sample)
- `description` (string; AGENTS authoring standard: ≤60 chars, one
  sentence, ends with a period, capability not implementation, no
  marketing words)
- `version` (string, semver-style, e.g. `1.0.1`, `2.2.1`)
- `author` (string; AGENTS: human contributor first, "Hermes Agent"
  second)
- `license` (string; `MIT` in all 12 samples)
- `platforms` (list of OS strings, e.g. `[macos]`, `[linux, macos]`,
  `[linux, macos, windows]` — an OS gate; loader: absent = all
  platforms)
- `metadata.hermes.tags` (list of strings — the discovery keywords)

Optional `metadata.hermes.*` subfields, observed across samples:
`category` (string; AGENTS: top-level `tags:`/`category:` are also
accepted and mirrored from `metadata.hermes.*` by the loader),
`related_skills` (list of skill names), `homepage` (string),
`upstream_skill` (URL string, e.g. `xurl` credits an OpenClaw
upstream), `requires_toolsets` (list, e.g. `[terminal]`, `[kanban]`),
`supersedes` (list, e.g. `maps` supersedes `find-nearby`), `config`
(AGENTS-documented: `config.yaml` settings stored under
`skills.config.<key>`, prompted at setup, injected at load — **not
observed in the 12 sample heads**, recorded as documented-only).

Other top-level fields observed in samples: `prerequisites.commands`
(list of external CLI names, e.g. `[memo]`, `[himalaya]`, `[xurl]`),
`environments` (list, e.g. `[kanban]` on `sdlc-review`). The loader
additionally supports `requires_apps` (offer-time filter; **not
observed in samples**).

Body structure: `# <Skill>` heading, a 2–3 sentence intro, then the
AGENTS "modern section order": `## When to Use`, `## Prerequisites`,
`## How to Run`, `## Quick Reference`, `## Procedure`, `## Pitfalls`,
`## Verification` (~200 lines complex, ~100 simple). Samples vary the
order in practice (e.g. `obsidian` opens with vault-path resolution,
`claude-code` with Prerequisites), so the section order is an
authoring standard, not a loader-enforced schema. Prose references
native Hermes tools in backticks (`terminal`, `read_file`,
`search_files`, `web_extract`, `browser_exec`, `delegate_task`, …);
third-party CLIs and pipelines are supposed to live inside `scripts/`
files, not as the headline surface.

Activation / triggers: **there is no explicit trigger field** in any
sample frontmatter. A skill becomes active by semantic matching: the
agent matches the request against `description` + `metadata.hermes.tags`
+ the `When to Use` prose, then loads the full `SKILL.md` body into
context (AGENTS: no pagination on skill-loading tools — the agent must
read a skill fully; `skill_view` refuses names in the disabled list).
`platforms` / `environments` / `requires_apps` are offer-time gates
applied by the loader before a skill is offered, not triggers.

Tool / permission declarations: **frontmatter declares no permission
allowlist.** Authority comes from (a) prose convention — backticked
native tool names the body expects the agent to call, (b)
`prerequisites.commands` naming external CLIs the agent shells out to
via the `terminal` tool, (c) `requires_toolsets` naming Hermes
toolsets, and (d) Hermes's runtime approval layer (audited in
slice 12), which is not part of the skill format. Scripts under
`scripts/` are executed through the terminal tool; nothing in the
format restricts which tools a skill's prose may invoke — the gate is
whatever the Hermes runtime enforces at call time.

Versioning: per-skill `version` string in frontmatter; no lockfile or
registry manifest inside `skills/`. Lifecycle beyond versioning (the
curator: usage telemetry in `~/.hermes/skills/.usage.json`,
auto-archive of stale **agent-created** skills, pin/pause/resume CLI)
lives in `agent/curator.py` + `tools/skill_usage.py` per `AGENTS.md`
— lifecycle machinery outside the format, not read in this slice
beyond the `AGENTS.md` summary.

Index / cache mechanism — two different things that must not be
confused:

1. **Bundled-skill discovery is filesystem-based, not index-based.**
   The one loader file read for the format contract is
   `agent/skill_utils.py` (918 lines; grep-scanned plus heads of
   `parse_frontmatter`, `skill_matches_platform/environment/apps`
   read — honestly **not** read line-by-line in full). It parses YAML
   frontmatter via a shared safe loader with a `key:value` fallback
   (`parse_frontmatter`), applies the `platforms` gate (absent = all),
   `environments` and `requires_apps` offer-time filters, reads the
   disabled-skill names from `config.yaml`, and discovers skills by
   walking search roots (`get_skill_search_roots` /
   `get_all_skills_dirs`: local `~/.hermes/skills/` first, then
   external dirs) with `rglob` for `SKILL.md`, excluding support dirs.
   It lazily imports `hermes_constants` / `hermes_yaml` /
   `hermes_cli` config modules and is shared by Hermes's prompt
   builder and skills tool — runtime-coupled, like everything else in
   slice 12. No `index-cache` reference appears in `skill_utils.py`
   (grep-verified); which file builds/reads the cache was **not**
   pursued (one-loader scope).
2. **`skills/index-cache/` is a cache of external skill-hub indexes,
   not an index of the 43 bundled skills.** Its 3 files are
   `anthropics_skills_skills_.json` (9858 bytes; trusted GitHub
   entries from `anthropics/skills`), `lobehub_index.json` (251446
   bytes; `schemaVersion: 1` agent catalog), and
   `openai_skills_skills_.json` (2 bytes, `[]` — empty). Heads of the
   first two were read to establish this; bodies were not copied
   anywhere.

### Sampling (honest limits)

12 of the 43 `SKILL.md` files were sampled — their frontmatter plus
heads (~38 lines each) — covering **all 12 categories**: `apple-notes`
(apple), `claude-code` (autonomous-ai-agents), `p5js` (creative),
`sdlc-review` (devops), `himalaya` (email), `youtube-content`
(media), `obsidian` (note-taking), `maps` (productivity), `arxiv`
(research), `xurl` (social-media), `github` (software-development),
`blocked-page-recovery` (web). The remaining 31 `SKILL.md` bodies were
**not** read; sample bodies were not read in full; no `scripts/`,
`references/`, `templates/`, or `tests/` content-file bodies were
read (existence/sizes come from the tree listing only); the
`apps/docs/.../creating-skills.md` long-form guide and the
authoring-standards test were not read; `optional-skills/` (mentioned
in `AGENTS.md` as the heavier, not-active surface) is out of scope and
was not audited; the other skill-adjacent loader files
(`agent/skill_commands.py`, `agent/skill_preprocessing.py`,
`agent/skill_bundles.py`, `agent/skills_index_delta.py`, desktop
`frontmatter.ts`) were identified by name in the tree listing only —
exactly one loader file, `agent/skill_utils.py`, was read for the
format contract, and even it was grep-scanned rather than read
line-by-line in full. Schema claims rest on `skills/AGENTS.md` (read
in full) + the 12 sample frontmatters + that loader scan; coverage
beyond the 12 samples is claimed only for tree-level structure
(counts, layout, extensions), which the untruncated recursive tree
establishes for all 300 blobs.

### Jumi's current surface (read first)

`jumi_runtime/skills.py` (the whole file was read): a frozen `Skill`
dataclass — `name: str`, `version: str`, `description: str`,
`tools: tuple[str, ...]` (required, non-empty), `bangla_first: bool =
False`, `enabled: bool = False`, `examples: tuple[str, ...] = ()`.
`SkillRegistry` caps at `MAX_SKILLS = 64`, requires a simple
identifier name, and **refuses to register any skill whose `tools`
are not already in the caller-supplied allowlist** — a skill cannot
widen the tool surface. Lifecycle is manual `register` / `enable` /
`disable` / `active` / `all` / `tools_for`; enabling makes tools
*eligible to be proposed* only — the permission layer still gates
every call. `as_dict()` emits name/version/description (redacted via
`redact()`)/tools/`bangla_first`/`enabled` — note honestly:
**`examples` is set on the shipped defaults but is not emitted by
`as_dict()` and is consumed by nothing in `skills.py`** (grep-verified
across the runtime: `orchestrator.py` only constructs the registry
and registers `default_skills()`, i.e. `text_stats` with
`word_count` and `notes` with `send_note`, both `bangla_first=True`,
enabled). The module docstring already states the design intent
plainly: "the Hermes 'procedural skill' idea reduced to … a small
declarative record, no code loading, no dynamic import, no eval", and
"A skill is NOT executable on its own." There is **no file format**:
no `SKILL.md` loader, no `skill.json` parser anywhere in this branch
(grep-verified; the old unrelated-history Kotlin `SkillCreator` is not
present in the feature branch), no frontmatter, no tags/category/
author/license/`platforms`/`related_skills`/`prerequisites` fields,
no `scripts/`/`references/`/`templates/` support dirs, and no
index/cache — the registry is an in-memory dict, `SkillRegistry`
being duplicated as a typing `Protocol` in `contracts.py` with the
same register/get/enable/disable/active contract.

### Field-by-field comparison

Verdict key: **already covered** = Jumi has the element (same or
stricter); **pattern worth adapting** = declarative, gate-safe element
Jumi lacks, candidate for a later explicit slice; **content-only, not
applicable** = meaningful only inside Hermes's bundled library/hub
machinery; **conflict with Jumi gates** = adapting it would breach
Jumi's chain (model only proposes → typed plan → allowlisted
permission → local execution → postcondition verification → JSONL
log; no arbitrary shell, unrestricted paths, or silent network).

| Hermes element | Jumi equivalent | Verdict |
|---|---|---|
| `name` / `version` / `description` core trio | `name`, `version`, `description` fields; Jumi name is stricter (simple-identifier validation) | **already covered** |
| `tools` binding as prose backtick references + `requires_toolsets` | `tools: tuple[str, ...]` typed names, register **refuses** any tool outside the allowlist — stricter than Hermes prose convention | **already covered** (Jumi stronger) |
| Enable/disable lifecycle (`skills.disabled` in config; `skill_view` refuses disabled) | `enabled` flag + `enable()`/`disable()`; eligibility only, permission layer still gates | **already covered** (different mechanism, same invariant) |
| `metadata.hermes.tags` discovery keywords | none — but `examples: tuple[str, ...]` exists on the record/defaults and is dropped by `as_dict()` and consumed by nothing | **pattern worth adapting**: surface discovery metadata honestly (tags and/or emit `examples`); declarative string tuples, no gate impact |
| Body guidance (`# Title`, intro, `When to Use` / `Procedure` / `Verification` sections loaded into model context) | `description` is a one-liner; no instructions/when-to-use text field exists | **pattern worth adapting**: a declarative `instructions` text field, redacted on output like `description`, usable only as proposal hint — never execution (Jumi's slice-3 shadow-hint precedent) |
| `author` + per-skill `license` fields | missing (Jumi is sole author; nothing external is bundled) | **content-only, not applicable now** — provenance fields matter only if external skills are ever imported, which slice 13 forbids |
| `category` (directory nesting + `metadata.hermes.category`) | flat in-memory dict, `MAX_SKILLS = 64` cap | **content-only, not applicable** at Jumi's scale (2 shipped defaults); flat registry is deliberate |
| `platforms` OS gate | missing; Jumi is Android-only by design (Windows later) | **content-only, not applicable** now |
| `related_skills` / `supersedes` | missing | **content-only, not applicable** — no library to relate or supersede |
| `prerequisites.commands` (external CLIs to shell out to) + `scripts/` helper code run via `terminal` | none, by design: skills are NOT executable, no code loading/eval; tools are typed allowlisted `ToolSpec`s | **conflict with Jumi gates** — shell/CLI prerequisites and skill scripts would bypass the typed-plan → permission → verify chain; do not adapt |
| `requires_apps` / `environments` offer-time filters + Hermes config plumbing (`skills.config.*`, curator usage telemetry/auto-archive) | `bangla_first` flag is Jumi's only context marker; no config file, no telemetry, manual lifecycle | **conflict / not applicable** — auto-lifecycle driven by an LLM review ("curator") contradicts Jumi's no-silent-action gate; config-file plumbing has no Jumi surface |
| Activation by semantic description/tag matching + full-body load (`skill_view`) | no matcher; skills are registered defaults whose tools become proposal-eligible when enabled | **pattern partially noted, not directly adaptable** — Jumi activation is intentionally narrower (nothing is offered that was not registered); the adaptable residue is the two declarative rows above |
| `skills/index-cache/*.json` external hub caches | none; in-memory dict, no network at runtime by design | **content-only, not applicable** (and a hub/cache would need silent-network exceptions Jumi forbids) |
| Description ≤60-char authoring standard + authoring-standards test | no length rule; shipped descriptions happen to be short sentences | **pattern worth adapting as convention only** — cheap authoring discipline if a loader ever lands; not code in this slice |

### Overall verdict

**The Hermes `skills/` format does not justify vendoring or copying
any skill content or code into Jumi, and its executable/network half
conflicts with Jumi's gates.** The declarative core Hermes and Jumi
share — named, versioned, described, tool-mapped, enable/disable —
Jumi already implements, and Jumi's tool binding is stricter
(register-time allowlist refusal vs Hermes prose convention). What
Hermes has that Jumi lacks is (a) model-facing *guidance text* (body
sections, tags, when-to-use prose) and (b) a large *content library*
plus hub/curator machinery. (a) contains two small declarative
elements worth adapting in a later explicit slice (below); (b) is
content-only for Jumi: its skills shell out to CLIs, run helper
scripts through a terminal tool, call external APIs, and are
discovered/matched/curated by runtime machinery Jumi's design
excludes (no shell, no silent network, model only proposes). The
license caveat reinforces the no-copy line independently: MIT text
plus Fork Notice, SPDX `NOASSERTION` — and in this slice **no sample
skill content may be copied into Jumi** (comparison of format only).
Nothing was vendored; the only library actually reused in Jumi
remains **smolagents 1.23.0**. `THIRD_PARTY_NOTICES.md` is untouched
by this slice (nothing new is bundled), and the slice-11
English-whisper exclusion from all CI APK builds is intact.

### Slice-14 recommendation

**Slice 14 (recommended, one concrete adaptation): declarative
guidance fields in `jumi_runtime/skills.py` only.** Add (i) an
`instructions: str = ""` field — when-to-use/procedure prose in the
spirit of Hermes's body sections, emitted redacted by `as_dict()`
exactly like `description`, and consumed only as a read-only proposal
hint (the slice-3 shadow-mode precedent), never as execution; and
(ii) discovery metadata parity: a `tags: tuple[str, ...] = ()` field
**and** emit the existing `examples` from `as_dict()` (today they are
set on defaults and then dropped — an internal inconsistency slice 13
found). Gate implications: `SkillRegistry.register` validation is
unchanged (name identifier rule, non-empty tools, allowlist refusal,
`MAX_SKILLS = 64` cap); the new fields are plain redacted strings/
tuples that cannot widen the tool surface, load code, or reach the
network; `enable`/`disable` constructors must carry the new fields;
the two shipped defaults keep their current tools/`bangla_first`/
enabled state. Explicitly **not** slice 14: any `SKILL.md`/`skill.json`
file loader, `scripts/`/`references/` support dirs,
`prerequisites.commands`, `platforms`, hub/index-cache, or curator —
each is either conflict or not-applicable per the table above. If
Main/Rizvi prefers zero runtime change until Pixel proof, the honest
alternative is slice 14 = none; the audit's judgement is that the
declarative-only adaptation above is justified on its own merits and
is the sole element of the Hermes format worth carrying over.

### Explicit non-goals of slice 13

- No vendored/copied Hermes skill content or code; no runtime,
  architecture, build, or APK behaviour change. The frozen
  `spoken`/`status`/`pending_token` wire and the honestly empty
  Jumi-1 slot (`loaded=False`, no runner, no weights) are unchanged.
- No file-level audit of the 31 unsampled `SKILL.md` files, of any
  skill body beyond sample heads, of `scripts/`/`references/`/
  `templates/`/`tests/` contents, of `optional-skills/`, or of any
  loader file other than `agent/skill_utils.py` (grep-scanned, not
  read line-by-line in full).
- No `approval/`, OpenClaw, or Goose re-audit (verdicts unchanged).
- No English whisper re-inclusion or conversion (slice-11 build
  exclusion intact); no Jumi-1 weights/training/runner.
- No device-verified claim. Phone proof still requires Rizvi's
  Pixel 6 install of the newest CI lite APK plus screenshot/log.

## Slice 14 — declarative instructions/tags adaptation in `skills.py` (2026-12-14)

This slice implements the ONE adaptation recommended at the end of the
slice-13 section: the two declarative elements of the Hermes `skills/`
format that are gate-safe — guidance text and discovery tags — plus
emitting the `examples` Jumi already stored but dropped. It is an own
implementation patterned on that format: **no Hermes content or code
is copied or vendored here**, and the only library actually reused in
Jumi remains **smolagents 1.23.0**.

Pattern source and license caveat (unchanged from slices 12–13): Hermes
main HEAD `8638d83597e89a1f14c18b5059e7dafa42a9cc1b`
(2026-12-13T19:10:44Z,
https://github.com/NousResearch/hermes-agent/commit/8638d83597e89a1f14c18b5059e7dafa42a9cc1b),
unchanged from the slice-12/13 pin and differing from the slice-10 pin
`b12615d9a6c6962bc055b3de92dc1a5b65e8155d`. The LICENSE was verified
in slice 13 at `?ref=8638d83597e89a1f14c18b5059e7dafa42a9cc1b`:
1540 bytes, MIT text plus the appended Third-Party Credentials and
Fork Notice, GitHub SPDX still `NOASSERTION`. That caveat is recorded
here again because it is the reason this slice adapts a *pattern* in
Jumi's own words/code instead of copying any Hermes skill content or
code.

### What changed (`jumi_runtime/skills.py` only)

- `instructions: str = ""` — when-to-use/procedure guidance text in
  the spirit of the Hermes body sections. It is emitted by `as_dict()`
  through the existing `redact()` helper from `security.py`, exactly
  like `description`, and it is a proposal-hint only: a read-only hint
  the runtime may one day surface to a proposal (the slice-3
  shadow-mode precedent), never execution. The stored field itself is
  unchanged (redaction happens on output, as with `description`).
- `tags: tuple[str, ...] = ()` — discovery metadata in the spirit of
  `metadata.hermes.tags`. Normalized deterministically in
  `__post_init__`: strip whitespace, drop empties, dedupe preserving
  first-seen order; a non-string tag raises `SkillError`. Emitted by
  `as_dict()` as a list, like `tools`.
- `examples` — the field already existed and was set on both shipped
  defaults, but `as_dict()` silently dropped it (found in slice 13).
  `as_dict()` now emits `examples` as a list, redacting each entry
  through the same `redact()` helper as `description`/`instructions`.
- Both new fields sit **after** `examples` with defaults, so every
  existing `Skill(...)` call site (positional calls in the tests and
  the two shipped defaults) works unchanged. The shipped defaults
  (`text_stats`, `notes`) keep their tools, `bangla_first`, enabled
  state and examples exactly; the new fields default empty on them.
- `SkillRegistry.enable()` / `disable()` reconstructions now carry
  `instructions` and `tags` through (they previously reconstructed
  every field explicitly, so omitting the new ones would have
  silently dropped them on the first toggle).

### What deliberately did not change

- **Register validation is unchanged**: simple-identifier name rule,
  tools required and non-empty, refusal of any tool outside the
  caller-supplied allowlist, and the `MAX_SKILLS = 64` cap. A skill
  whose `instructions`/`tags` merely *name* a forbidden tool (e.g.
  `rm_rf`) still registers with only its allowlisted `tools` —
  guarded by a slice-14 test, because metadata must never widen the
  tool surface.
- **`contracts.py` is unchanged.** Its `SkillRegistry` Protocol
  mirrors the registry lifecycle only (`register` / `get` / `enable`
  / `disable` / `active`); it does not mirror the `Skill` record or
  `as_dict()`, so no signature moves. The concrete registry still
  satisfies the Protocol (guarded by the slice-14 tests).
- The two shipped defaults, the frozen `spoken`/`status`/
  `pending_token` wire, and the honestly empty Jumi-1 slot
  (`loaded=False`, no runner, no weights) are unchanged.
  `THIRD_PARTY_NOTICES.md` is untouched (nothing new is bundled),
  and the slice-11 English-whisper exclusion from all CI APK builds
  is intact. The slice-12 `approval/` verdict and the slice-13
  overall format verdict are unchanged.

### Explicit non-goals of slice 14

- No `SKILL.md` / `skill.json` file loader or parser, no frontmatter.
- No `scripts/` support dirs or helper-code execution, no
  `prerequisites` commands, no shell/network execution paths.
- No `platforms` / environments gates, no hub / `index-cache`, no
  curator or any auto-lifecycle, no related-skills/supersedes graph.
- No vendored/copied Hermes skill content or code (pattern only,
  own implementation, NOASSERTION caveat above); no English whisper
  re-inclusion or conversion; no Jumi-1 weights/training/runner.
- No device-verified claim. Phone proof still requires Rizvi's
  Pixel 6 install of the newest CI lite APK plus screenshot/log.

The new fields stay declarative metadata behind Jumi's existing
chain — model only proposes → typed plan → allowlisted permission →
local execution → postcondition verification → JSONL log — and
cannot load code, reach the network, or widen the tool surface.
Guarded by `test_beast_slice14.py`. One honest test-maintenance
note: `test_beast_slice13.py`'s inventory scope-header assertion was
minimally bumped (`c061132` slice 12 → `37012a0` slice 13) because
slice 14 moves that header; its guards are otherwise preserved.

## Slice 15 — English ASR licensed-conversion feasibility audit (2026-12-14)

This slice is **audit only**. It studies whether Jumi can later ship
English ASR through its *own* licensed conversion of the upstream
OpenAI Whisper weights, instead of the slice-9/11 asset
(`csukuangfj/sherpa-onnx-whisper-small.en`, revision
`d9533f69affd85061aee349af7fea5cb2996dbbe`) whose license remains
unverified at its exact source and which slice 11 excluded from all
CI APK builds. **No asset was downloaded, no conversion was run, no
file was re-included, and `THIRD_PARTY_NOTICES.md` /
`scripts/fetch_deps.sh` / `ASSET_SHA256SUMS.txt` are untouched.**
English ASR is still absent from every CI APK. The only library
actually reused in Jumi remains **smolagents 1.23.0**.

### Upstream license evidence (OpenAI Whisper weights are MIT)

- Repository pinned at main HEAD
  `86098128c0b4f24f0e2aa2994de830614b474227` (2026-08-31,
  https://github.com/openai/whisper/commit/86098128c0b4f24f0e2aa2994de830614b474227).
- Its `LICENSE` file (blob `d25552598bb9c5400612159ed4bab92ce12a5ce5`,
  1063 bytes) is the MIT text, GitHub SPDX `MIT`, "Copyright (c) 2022
  OpenAI".
- Decisively, the README at that pin states: **"Whisper's code and
  model weights are released under the MIT License."** The MIT grant
  therefore expressly covers the `small.en` checkpoint itself, not
  only the code — the exact point slice 9 could not establish at the
  csukuangfj source.
- The checkpoint is distributed from the pinned code's `_MODELS`
  table: `small.en` -> `https://openaipublic.azureedge.net/main/whisper/models/f953ad0fd29cacd07d5a9eda5624af0f6bcf2258be67c92b79389873d91e0872/small.en.pt`
  (HEAD request only in this audit: HTTP 200,
  `content-length: 483615683`; the file was **not** downloaded).
  The multilingual `small` checkpoint in the same table is
  `9ecf779972d90ba49c06d968637d720dd632c55bbf19d441fb42bf17a411e794/small.pt`;
  the choice between them is treated under Practical gates below.

### sherpa-onnx conversion path (same tag Jumi pins)

- Jumi pins the sherpa-onnx **1.12.14** AAR; the conversion tooling
  was read at the matching tag `v1.12.14`, commit
  `26aa2fa93210376a89de3a65a1a4dd320c37f5e9`. The repository `LICENSE`
  at that tag is Apache-2.0 (11358 bytes, SPDX `Apache-2.0`) — the
  same text Appendix 2 already bundles for the AAR.
- Conversion entry point: `scripts/whisper/export-onnx.py` at that
  tag (21259 bytes, 643 lines, sha256
  `7597ca162a14b5348677f7afc340e621d1806d9470fa11040a5315739d6452e9`).
  Its header records "Copyright 2023 Xiaomi Corp. (authors: Fangjun
  Kuang)" and that the code is modified from
  `TadaoYamaoka/whisper`'s `to_onnx.py`; that source repository's
  `LICENSE` is likewise MIT (1063 bytes, SPDX `MIT`), checked in
  this audit. The script takes `--model small.en` (an argparse
  choice), loads the checkpoint via `whisper.load_model(name)` for
  non-distil models — i.e. the openai-whisper package downloads the
  Azure checkpoint above — writes `{name}-tokens.txt` from the
  package's `gpt2.tiktoken` asset for English-only models
  (`convert_tokens`), exports encoder/decoder ONNX at opset 13 via
  `torch.onnx.export`, and then generates int8 models with
  `onnxruntime.quantization.quantize_dynamic` over MatMul weights.
- The sherpa workflow `.github/workflows/export-whisper-to-onnx.yaml`
  at the same tag is the reference conversion run: its matrix
  includes `small.en` (and `small`); it installs
  `torch==1.13.0`/`torchaudio==0.13.0` (CPU) plus unpinned
  `openai-whisper`, `onnxruntime`, `onnx`, `soundfile`, `librosa`;
  runs `python3 ./export-onnx.py --model small.en`; tests the float
  and int8 outputs with `scripts/whisper/test.py`; and its Publish
  step uploads the converted files to the
  `csukuangfj/sherpa-onnx-whisper-<model>` Hugging Face repos. That
  publish step explains the *provenance* of the slice-9 asset — it
  does not cure its license statement problem, because the HF repo
  itself still states no license (slices 9/11, unchanged).
- `scripts/whisper/requirements.txt` at the tag is the single line
  `openai-whisper`; `scripts/whisper/README.md` (427 bytes) only
  points at the sherpa export documentation page. That HTML docs
  page was not separately fetched/parsed in this audit — the
  script and workflow at the pinned tag are the primary evidence.

### Own conversion vs copying csukuangfj files

| Route | License evidence | Verdict |
|---|---|---|
| Copy `csukuangfj/sherpa-onnx-whisper-small.en` files | No license at the exact source (slice 9/11 re-checks stand: no card, no LICENSE, `cardData` null at rev `d9533f69...`). Sherpa's workflow publish step documents provenance, not a license grant at that repo. | **NO-GO for copying csukuangfj files** without new license evidence at that exact source. |
| Jumi converts upstream weights itself | Weights: MIT expressly including model weights (pinned README + LICENSE above). Tooling: sherpa Apache-2.0 at `v1.12.14`, script's acknowledged source MIT. Runtime already expects the output names (below). | **GO-WITH-CONDITIONS** for a later explicit conversion slice (conditions below). This audit does not execute it. |

Expected output file set from the script for `small.en`:
`small.en-encoder.onnx`, `small.en-decoder.onnx`,
`small.en-tokens.txt`, plus int8 variants
`small.en-encoder.int8.onnx` / `small.en-decoder.int8.onnx` from
`quantize_dynamic`. Jumi historically fetched only the int8 pair +
tokens and renamed them to `asr/en/encoder.onnx`, `decoder.onnx`,
`tokens.txt` (git history before slice 11, names only — not license
evidence). That matches the runtime contract still in code:
`JumiAsr.kt`'s whisper spec expects `dir = "asr/en"` with files
`encoder.onnx`, `decoder.onnx`, `tokens.txt`. A later slice would
therefore restore the same destination names with *new* recorded
hashes from Jumi's own conversion output, never the historical
csukuangfj hashes (encoder
`8bdac288f369aa94ee2194059238c465ed82ea9d47ee8fa4a8c0a891873e462f`,
decoder `710ccf890e10f3faa15f51ec346081a2723c9f3adb6e4da81c6573a5a6f877fb`,
tokens `306cd27f03c1a714eca7108e03d66b7dc042abe8c258b44c199a7ed9838dd930`,
retained in Appendix 3 as history only).

### Practical gates

- **Size / APK impact (evidenced, not estimated from downloads):**
  Hugging Face *metadata only* for the csukuangfj repo lists
  `small.en-encoder.int8.onnx` at 112442483 bytes,
  `small.en-decoder.int8.onnx` at 262223042 bytes and
  `small.en-tokens.txt` at 835554 bytes (375501079 bytes raw for the
  shipped trio; the float pair at 409528992 + 559124757 bytes was
  never shipped by Jumi). Jumi's own CI history prices the APK
  effect: full debug was 330606641 bytes with the EN trio fetched
  (slice 10) vs 108008697 bytes without it (slice 11) — roughly
  +223 MB compressed in the full debug APK if the int8 trio returns;
  the lite APK historically excluded EN (`rm -rf asr/en` step still
  in the workflow). Whether that size is acceptable is a product
  decision for the later slice, recorded here as a condition.
- **Runtime compatibility:** conversion script and workflow come
  from the same `v1.12.14` tag as the AAR Jumi pins, and that
  toolchain's outputs are exactly what pre-slice-11 builds shipped
  to the same `JumiAsr` whisper spec. Compatibility risk is
  therefore low, but a later slice must still prove it by build +
  tests, not by this audit.
- **`small.en` vs multilingual `small`:** keep `small.en`. It is
  the historically integrated asset, its English-only tokenizer path
  (`gpt2.tiktoken`) is the one the script takes for `.en` models,
  and Jumi's design already falls back to Bangla when EN assets are
  missing. Switching to multilingual `small` would change tokens,
  metadata and language-token behaviour for no recorded need.
- **Hash / reproducibility:** sherpa's workflow pins only torch
  (`torch==1.13.0`, python 3.8); `openai-whisper`, `onnxruntime`,
  `onnx` are unpinned there. Byte-reproducible conversion therefore
  cannot be claimed from that workflow. A later Jumi slice must pin
  the conversion environment exactly, record the full SHA-256 of
  the downloaded input checkpoint (483615683 bytes at the Azure URL
  above) before converting, record output SHA-256s into
  `ASSET_SHA256SUMS.txt`, and rely on the existing verify-on-fetch
  pattern — hashes recorded from the actual run, not assumed
  reproducible.
- **Test audio provenance:** sherpa's workflow tests with
  `test_wavs/0.wav` fetched from a csukuangfj HF repo — the same
  unstated-license problem in miniature. A later slice must use
  Jumi-owned or clearly licensed test audio, not copy those wavs.
- **Build resources:** conversion needs the ~484 MB checkpoint plus
  a CPU torch/onnxruntime environment; that is a later-slice
  logistics decision (this audit machine had ~366 MB disk free and
  deliberately downloaded nothing).

### Recommendation: GO-WITH-CONDITIONS (later slice only)

A later explicit conversion slice may proceed **only if** all of
these hold: (1) it converts the upstream OpenAI `small.en`
checkpoint itself (pinned Azure URL + recorded full SHA-256),
never copies csukuangfj files; (2) conversion tooling is the
pinned sherpa `v1.12.14` script run externally — not vendored into
Jumi — with the conversion environment versions pinned and logged;
(3) Appendix 3 is then updated in that slice to bundle the MIT
license text (1063 bytes, Copyright 2022 OpenAI, weights expressly
MIT at the pin above) and record the sherpa Apache-2.0 tooling
provenance (Appendix 2 already bundles sherpa's Apache text) plus
the MIT-licensed TadaoYamaoka script source credit; (4) outputs
shipped are only the int8 pair + tokens renamed to `asr/en/*` with
fresh hashes in `ASSET_SHA256SUMS.txt`, and the APK-size product
decision above is accepted explicitly; (5) `fetch_deps.sh` fetches
only Jumi's own converted outputs (hosted by Jumi) with hash
verification, restoring the EN block only in that slice; (6) test
audio is Jumi-owned/licensed, and no device claim is made without
Pixel evidence. Until that later slice exists and passes, the
verdict of this audit changes nothing in the build: **English ASR
remains excluded, no English license text is bundled, and the
slice-9 unverified exception for the csukuangfj files stands.**

### Sampling limits and explicit non-goals of slice 15

- Read at pins: OpenAI LICENSE + README license line + `_MODELS`
  small.en/small entries at `86098128...`; sherpa LICENSE at
  `v1.12.14`; `scripts/whisper/export-onnx.py` header, args,
  `convert_tokens` and `main` input/output/quantize path (wrapper
  forward bodies grep-scanned, not read line-by-line in full);
  the export workflow's install/export/publish/test steps;
  `scripts/whisper/{README.md,requirements.txt}` in full.
  Not read: `scripts/whisper/test.py` body (identified by workflow
  usage only), the linked HTML docs page, any model file (only
  HF/Azure metadata: sibling sizes and a HEAD content-length).
- No repo was cloned; GitHub API/raw reads were one file at a time
  into own temp and deleted immediately.
- No `THIRD_PARTY_NOTICES.md` change, no `fetch_deps.sh` change, no
  weights/models downloaded or committed, no conversion executed,
  no EN re-inclusion, no runner/training, no main/merge, no
  Pixel/device claim. Frozen wire, empty slot, slice-11 exclusion,
  slice-12/13/14 verdicts and records remain intact. Guarded by
  `test_beast_slice15.py`.

## Slice 16 — on-device Jumi-1 runner feasibility audit (2026-12-14)

Audit only. No runner was integrated, no weights were downloaded,
no training was run, and no runtime integration was attempted in
this slice. The question was narrow: if a real Jumi-1 GGUF artifact
exists later, which evidenced open-source runner could fill the
empty on-device slot on Android arm64 without breaking Jumi's
gates, and what must a later explicit integration slice prove
first? Until that later slice exists, still only smolagents 1.23.0
is actually reused as a library in Jumi, and the slot is still
honestly empty (loaded=False).

### Current slot behavior, read locally before auditing anyone

Read in this repo at `b6651db` (slice 15): `jumi_runtime/on_device_llm.py`,
`install_on_device_slot` in `jumi_runtime/android_bridge.py`, and
`ChaquopyVoiceTransport.configure()` in Kotlin.

- `ModelManifest` carries exactly four fields: `model_id`, `path`,
  `quant`, `backend`. `validate()` returns `unknown_model`,
  `bad_quant` (only `Q4_K_M`, `Q4_0`, `Q8_0` allowed) or
  `bad_backend` (only the label values `NNAPI`, `CoreML`,
  `DirectML`, `CPU`). The `jumi-1` family row records 4 params
  (B), a 3.0 GB footprint and `Q4_K_M`. The backend names are
  labels only — nothing in the repo implements NNAPI/CoreML/
  DirectML today.
- `OnDeviceLLM.loaded` is true only when a runner callable is
  handed in AND the manifest validates. With no runner the status
  reason is `not_loaded` and `propose()` returns an empty answer.
  Honest gap recorded, not fixed in this audit slice: `loaded`
  does not check file presence. The `file_present()` helper
  exists in the same module, but `loaded`, `status()` and
  `propose()` never call it — a fake runner plus a nonexistent
  path reports `loaded=True` (that is exactly what the slice-1
  fake-runner test does with `model.gguf`). A later integration
  slice must close this: loaded should require the real artifact
  file to exist (and ideally match a recorded size/hash), or the
  status must surface a missing file honestly instead of `ok`.
- `propose(prompt, tools)` ignores the tools list entirely. The
  runner is a plain `prompt -> str` callable and can only ever
  produce `Proposal(kind="answer")`, never a tool call. That is
  the correct gate shape and any candidate below must preserve
  it: the runner generates text only; Jumi retains the whole
  chain instruction -> typed plan -> allowlisted permission ->
  local execution -> postcondition verification -> JSONL log.
  The runner gets no shell, no network and no tools.
- `install_on_device_slot(model_id, path, runner=None)` installs
  that slot as the bridge model. Kotlin `configure(context)`
  installs `jumi-1` at `$filesDir/models/jumi-1.gguf` with NO
  runner, in its own best-effort try/catch, and logs that the
  slot is empty until runner + weights exist. The frozen
  `spoken`/`status`/`pending_token` wire is untouched by all of
  this.
- Slot contract gaps a later slice must define: there is no
  tokenizer field, no chat-template field, no context-size,
  thread-count, max-tokens or timeout field, and no
  artifact size/checksum field anywhere in the manifest or
  `status()` (status keys are `model_id`, `loaded`, `backend`,
  `footprint_gb`, `valid`, `reason`). There is also a backend
  label mismatch waiting to happen: an arm64 CPU/KleidiAI native
  engine is not NNAPI, so the manifest's backend value must be
  reconciled with whatever engine actually loads the model.

### Candidate 1 — llama.cpp (`ggml-org/llama.cpp`), ranked first

Evidence read at a fresh pin via GitHub API/raw (no clone): master
HEAD `261cd49cda06bcecb74380acc9c6565a22fd0a79`, commit date
2026-12-13T19:20:51Z (pushed 2026-12-13T19:49:33Z, not archived,
139124 stars, 3097 open issues — a daily-moving upstream, which
is precisely why a later slice must pin, never track master).
LICENSE blob `e7dca554bcb802f98408383a864404e3aa4eacca`, 1078
bytes, SPDX `MIT`, "Copyright (c) 2023-2026 The ggml authors".
The latest release at audit time was `v1.1.1` (published
2026-12-04): a later integration slice should re-pin an exact
release tag or full SHA then, and record which one it used.

Android arm64 routes, evidenced at that pin:

- `examples/llama.android` is a full Android Studio/Gradle JNI
  example. Its `lib/src/main/cpp/CMakeLists.txt` builds a SHARED
  `ai_chat` library from `ai_chat.cpp`, links `llama` +
  `llama-common` + `android` + `log`, and for `arm64-v8a` sets
  `GGML_SYSTEM_ARCH=ARM`, `GGML_CPU_KLEIDIAI=ON` and
  `GGML_OPENMP=ON` (x86_64 is the other supported ABI in the
  example; anything else is a fatal error there). The Kotlin
  layer is `com.arm.aichat`: `AiChat.getInferenceEngine(context)`
  returns an `InferenceEngine` with `loadModel(pathToModel)`,
  `setSystemPrompt(...)`, `sendUserPrompt(message,
  predictLength): Flow<String>`, `bench(pp, tg, pl, nr)`,
  `cleanUp()`/`destroy()`, plus a `GgufMetadataReader` that
  parses GGUF metadata from a `ContentResolver` Uri or an
  app-private `File` — the same app-private shape as Jumi's
  `$filesDir/models/jumi-1.gguf` slot path.
- `docs/android.md` also documents an NDK CMake cross-compile
  (`ANDROID_ABI=arm64-v8a`, toolchain file, `LLAMA_OPENSSL=OFF`)
  producing a portable arm64-v8a CLI. That proves the NDK/CMake
  route but a CLI binary is not an APK integration; the JNI
  example above is the integration-shaped evidence. The Termux
  CLI route in the same doc is recorded only to exclude it: it
  is not an in-app runner.
- `.github/workflows/build-android.yml` exists upstream, so an
  upstream Android build is maintained — but Jumi's CI has no
  NDK/CMake step today, and adding one is a later-slice cost.

Format fit: the slot already expects a single `.gguf` file path
with quant `Q4_K_M`, which is llama.cpp's native format. A real
Jumi-1 artifact must additionally ship/declare its tokenizer
and chat template (in GGUF metadata or a sidecar the later
slice defines — the example's metadata reader is the evidenced
place to verify them on the actual artifact), its license, and
its recorded SHA-256/size. System prompt stays Jumi-supplied
(`setSystemPrompt` is the evidenced hook). Context size is
evidenced as a CLI `-c` knob in the docs read; thread/RAM
controls were not evidenced in the files read here and must be
pinned down in the later slice, not assumed.

Gate fit: the evidenced `InferenceEngine` surface only loads a
model file and streams generated tokens back. No shell, network
or tool surface appears in the API read. The integration work
is the bridge shape: Jumi's runner is a synchronous Python
`prompt -> str` callable behind Chaquopy, while this engine is
Kotlin coroutines/`Flow`. A later slice must design that bridge
(Kotlin-side synchronous generate with timeout/cancellation and
bounded max-tokens/context, called from Python, or a Kotlin-side
runner registration) and prove it cannot deadlock the voice
session, cannot outlive its invocation, and still returns only
answer text into the typed-plan pipeline. Any grammar/tool-
calling surface llama.cpp offers must stay off by design.

Risks specific to Jumi's current pins: the native `.so` lands
inside the APK (the GGUF weights themselves stay in `filesDir`,
outside the APK, by the current slot design), so APK growth must
be measured in the later slice — this audit ran no build and
claims no byte figure; at slice 15 the lite APK was 93337704
bytes and the full debug APK 108009438 bytes with no runner.
Coexistence with the sherpa-onnx AAR's bundled native libraries
(ABI/symbol collisions) can only be settled by that later build
plus a device proof. The 4B `Q4_K_M` footprint recorded in the
family table (3.0 GB) says nothing about Pixel 6 RAM, thread
counts or thermals until measured on the phone. License work
for later: bundle llama.cpp's MIT text (1078 bytes at the pin
above) as a new platform component in `THIRD_PARTY_NOTICES.md`
Appendix 2, and check the vendored subtrees actually compiled
(`ggml/`, `common/`, any `vendor/` code) for their own license
files — those subtree LICENSE files were not read in this slice.

### Candidate 2 — sherpa-onnx LLM path at Jumi's pin, NO-GO

Jumi already depends on sherpa-onnx `v1.12.14` (commit
`26aa2fa93210376a89de3a65a1a4dd320c37f5e9`, 2025-09-18, LICENSE
Apache-2.0, Appendix 2 of the notices), so its LLM path was the
natural first candidate to check. At that exact pinned tag the
full recursive tree contains zero paths matching llm/qwen/gemma.
At current master HEAD `bac966d783e45b7661235bae406a0a38232cb3c4`
(2026-12-12) the count of paths matching offline-llm/llm is
still zero; the qwen paths that do exist are Qwen3-ASR speech
recognition (`offline-qwen3-asr-*`), not a general text LLM.
Verdict: **NO-GO for sherpa-onnx as the Jumi-1 runner at the
pinned v1.12.14** — sherpa loads ONNX ASR/KWS graphs, the slot
expects a GGUF, and even upstream master evidences no general
chat-LLM runner here. Sherpa's role in Jumi stays ASR/KWS only.
A sherpa upgrade slice would not change this verdict on the
evidence read.

### Candidate 3 — ONNX Runtime GenAI, contrast only

Evidence at HEAD `13c2f68d48ef6df293a54e16dee0622545dbfdd5`
(2026-12-13T06:08:22Z), LICENSE blob
`9e841e7a26e4eb057b24511e7b92d42b257a80e5`, 1141 bytes, SPDX
`MIT`, Copyright Microsoft Corporation. Android is a first-class
route upstream: `src/java/AndroidBuild.md` builds with the
Android SDK/NDK (`--android_abi` arm64-v8a for a device), needs
the `onnxruntime-android` AAR from Maven as `--ort_home`, and
`tools/ci_build/github/android/build_aar_package.py` builds an
AAR with arm64-v8a libraries. Two honesty flags: the AAR
manifest declares INTERNET/ACCESS_NETWORK_STATE when telemetry
is enabled, so Jumi would have to build it without telemetry to
keep the no-silent-network rule; and the README advertises
grammar specification for tool calling, a surface Jumi's design
must keep off. Format fit is the deciding mismatch: this runner
consumes ONNX model directories with a tokenizer object
(`og.Tokenizer(model)` in the README), not a single GGUF file,
so adopting it means changing the slot contract and exporting
Jumi-1 to ONNX instead of GGUF. Viable alternate only if the
model artifact is ONNX; ranked below llama.cpp for the current
GGUF-shaped slot. Its Java API bodies were not read in this
slice (metadata + build doc + README lines only).

### Candidate 4 — MediaPipe LLM Inference, metadata level only

Evidence at HEAD `d94719827cf7103eea9af86968f8112acfba0251`
(2026-12-12T01:32:04Z), LICENSE blob
`0e03e3911e0ac02c72ed527b34efe250f0fb9bef`, 12331 bytes, SPDX
Apache-2.0. A GitHub code search for `LlmInference` returned 20
hits, headed by the Java tasks API under
`mediapipe/tasks/java/com/google/mediapipe/tasks/genai/llminference/`
(`LlmInference.java`, `LlmInferenceSession.java`,
`PromptTemplates.java`, listeners/options). That is all this
slice evidences: no Java API body, model packaging format,
Android distribution route or size figure was read, so none is
claimed. Ranked last: interesting upstream surface, insufficient
evidence in this slice to recommend it over anything.

### Gate-compatibility summary

| Candidate | Runner surface (evidenced) | Tools/shell/network | Jumi chain preserved? |
| --- | --- | --- | --- |
| llama.cpp JNI | load GGUF path, system prompt, token Flow | none in API read | yes, if bridge returns answer text only |
| sherpa-onnx @v1.12.14 | ONNX ASR/KWS graphs only | none | n/a — no LLM runner at pin |
| ORT GenAI | ONNX LLM loop + tokenizer | telemetry network unless built off; tool grammar exists upstream | only with telemetry off + grammar unused + slot contract change |
| MediaPipe LLM | Java tasks API names only | not read | unknown until API/model packaging are read at a pin |

### Recommendation: GO-WITH-CONDITIONS (later slice only)

Rank 1, conditions first: **GO-WITH-CONDITIONS** for a later
explicit llama.cpp runner-integration slice, and only if all of
these hold: (1) the Pixel 6 proof of the current APK exists
first — no runner work is device-verified by CI, and the phone
step is still open at slice 15's run; (2) a real Jumi-1 GGUF
artifact exists with recorded SHA-256, size, quant, tokenizer
and chat-template location, and license — this audit invents no
Jumi-1 specs beyond the repo's 4B/`Q4_K_M`/3.0 GB family row;
(3) the integration slice pins an exact llama.cpp release/SHA
(the audit pin `261cd49cda06bcecb74380acc9c6565a22fd0a79` or
release `v1.1.1` are the candidates to re-check then, never
floating master), builds the arm64-v8a JNI library through
NDK/CMake in CI, and measures the APK-size delta against the
93337704-byte lite baseline before claiming it acceptable;
(4) the `loaded` file-presence gap above is closed and the
manifest gains whatever tokenizer/template/context/thread/
checksum fields the real artifact needs; (5) the Kotlin->Python
runner bridge is synchronous-safe with timeout/cancellation and
bounded generation, returns answer text only, and keeps every
tool/grammar/network surface off; (6) `THIRD_PARTY_NOTICES.md`
gains the llama.cpp MIT text plus any subtree licenses actually
compiled, in that slice only; (7) sherpa-onnx ASR/KWS still
loads alongside the new native library, proven by build, tests
and the Pixel install — not by this audit. Rank 2 is ONNX
Runtime GenAI only if Jumi-1 ships as ONNX instead of GGUF.
MediaPipe stays unranked until its Java API and model packaging
are read at a pin. Sherpa-onnx is NO-GO as the Jumi-1 runner.
Until that later slice exists and passes, nothing changes in
the build: **no runner is integrated or bundled, no native
library is added, the slot stays honestly empty (loaded=False)
at filesDir/models/jumi-1.gguf, and still only smolagents
1.23.0 is actually reused as a library.**

### Sampling limits and explicit non-goals of slice 16

- Read locally: `on_device_llm.py` and `install_on_device_slot`
  in full, Kotlin `configure()` and its KDoc, `build.gradle.kts`
  (Chaquopy 16.0.0, CPython 3.11, 22 pinned pip entries, sherpa
  AAR line, abiFilters), `fetch_deps.sh` pins. Baseline
  exact-CI-list suite re-run before edits: 267 passed.
- Read at pins via GitHub API/raw only (no clone, no model
  files): repo metadata + HEAD commits + LICENSE blobs for all
  four candidates; llama.cpp recursive-tree path filters for
  android, `docs/android.md` key lines, the llama.android lib
  `CMakeLists.txt`, and the `AiChat`/`InferenceEngine` Kotlin
  API lines; sherpa-onnx recursive-tree llm/qwen/gemma filters
  at both the pinned tag and master HEAD; ORT GenAI android
  tree paths, `AndroidBuild.md` and README key lines; MediaPipe
  code-search result paths only.
- Not read: llama.cpp core inference, chat-template or
  tokenizer code; the `ai_chat.cpp` JNI body; ggml/common/vendor
  subtree licenses; ORT GenAI Java API bodies; MediaPipe
  `LlmInference.java` body or any model packaging; any release
  binary. No Android build was attempted, so APK size, RAM,
  threads and sherpa-coexistence are all unmeasured unknowns,
  recorded as later-slice proof obligations above.
- No `THIRD_PARTY_NOTICES.md` change, no `fetch_deps.sh` or
  Gradle/Chaquopy dependency change, no EN conversion (slice-15
  GO-WITH-CONDITIONS still needs its own later explicit slice),
  no runner/weights/training, no main/merge, no Pixel/device
  claim. Frozen wire, empty slot, slice-11 EN exclusion,
  slice-14 skills behavior and slice-15 verdict remain intact.
  Guarded by `test_beast_slice16.py`.


## Slice 17 — loaded/file-presence honesty fix in `on_device_llm.py` (2026-12-14)

Implementation, not an audit. This slice closes the honest
loaded/file-presence gap that slice 16 recorded, in
`jumi_runtime/on_device_llm.py` only (plus tests/docs). No runner was
integrated, no weights were downloaded or trained, no manifest schema
was expanded, and no runtime integration was attempted. Precise
wording up front: the slot is still honestly empty (loaded=False) in
the shipped app — Kotlin still installs `jumi-1` at
`filesDir/models/jumi-1.gguf` with no runner and no weights — and still
only smolagents 1.23.0 is actually reused as a library in Jumi. No
candidate is vendored. llama.cpp at
`261cd49cda06bcecb74380acc9c6565a22fd0a79` remains rank 1,
GO-WITH-CONDITIONS, for a later explicit integration slice only; one
of that slice's conditions (close the loaded/file-presence gap) is now
already satisfied locally, and every other condition (Pixel proof
first, a real Jumi-1 GGUF artifact with recorded SHA-256/tokenizer/
chat-template/license, an exact upstream pin re-checked then, an
arm64-v8a NDK/CMake CI build with a measured APK delta, a text-only
bridge, notices updated in that slice) is unchanged. Not a device
claim: nothing here was run on a phone.

### The gap, re-verified in current code before editing

Read in full at `ff06c73` (slice 16): `on_device_llm.py`,
`install_on_device_slot` and its consumers in `android_bridge.py`,
Kotlin `ChaquopyVoiceTransport.configure()`, the slice-16 slot tests,
and every test constructing `OnDeviceLLM` (grep: `test_beast.py`,
`test_beast_slice3.py`, `test_beast_slice16.py`; the many
`install_on_device_slot` calls in slices 4–16 pass no runner, so the
fix cannot change them). Before this slice, `loaded` was literally
`runner is not None and manifest.validate() is None`. The
`file_present()` helper (non-empty path that is a regular file)
existed in the same module but `loaded`, `status()` and `propose()`
never called it, so a fake runner plus a nonexistent model path
reported `loaded=True` with status reason `ok`. The slice-16 section
above records that behavior as it stood at audit time; this section
supersedes only that gap statement.

### Exact behavior change

- `loaded` is now True only when a runner is present AND the manifest
  is valid AND the model file is present. Presence uses the existing
  `file_present()` semantics, unchanged: a non-empty path for which
  `os.path.isfile` holds.
- `status()` and `propose()` needed no new wording: both already
  branch on `loaded`, so a missing file — with or without a runner —
  now follows the same honest not-loaded path as the previous
  no-runner case (`reason` = `not_loaded`, `propose()` returns the
  empty answer, and the runner is never called). A nonexistent file
  can never produce a loaded answer.
- `propose(prompt, tools)` stays answer-only: the tools list is
  ignored, the runner is a plain `prompt -> str` callable, and the
  only proposal kind is still `answer`. The gate chain is untouched:
  instruction -> typed plan -> allowlisted permission -> local
  execution -> postcondition verification -> JSONL log.

### Deliberately NOT changed

- Manifest schema: still exactly `model_id`, `path`, `quant`,
  `backend`. Validation rules (unknown_model/bad_quant/bad_backend),
  `MODEL_FAMILY` and `BACKENDS` are unchanged. No tokenizer or
  chat-template fields, no size/checksum/context/thread fields — those
  belong to the later runner-integration slice, when a real artifact
  exists to describe.
- `file_present()` itself: same meaning as before (see above).
- The frozen `spoken`/`status`/`pending_token` wire, the Kotlin slot
  install (still no runner), `THIRD_PARTY_NOTICES.md`, `fetch_deps.sh`,
  Gradle/Chaquopy configuration, the slice-11 EN exclusion, slice-14
  skills behavior and the slice-15 conversion verdict.

### Tests and honest test-maintenance note

New `test_beast_slice17.py` (9 tests), wired into
`.github/workflows/android-build.yml` after slice 16: fake runner +
nonexistent path => not loaded / `not_loaded` / empty answer with the
runner never called; fake runner + real temporary file => loaded,
answer-only, tools ignored; no runner + present file => not loaded;
invalid manifest + runner + present file => still not loaded
(`unknown_model`); `file_present()` semantics unchanged (file True;
missing, empty string and directory False); manifest schema and
`MODEL_FAMILY`/`BACKENDS` pinned unchanged; the bridge consumer
agrees (fake runner + missing file via `install_on_device_slot` =>
not loaded, runtime still answers "no model configured" on the frozen
wire); both docs' slice-17 records and header move; prior guards
(EN exclusion, 9-entry manifest, notices SHA-256, gradle pins, no
tracked model/runner binaries, no new native runner tokens, Kotlin
honest-empty slot).

Pre-existing tests touched by the behavior change, stated plainly:
`test_beast_slice16.py`'s pinned-gap assertion was updated from the
old expected behavior (loaded=True from a nonexistent path) to the
fixed behavior, with the change called out in that file and here;
`test_beast.py` (`test_on_device_loaded_runner`) and
`test_beast_slice3.py`
(`test_on_device_slot_fake_runner_answers_through_bridge`), which
relied on loaded-without-file, now write a real temporary file first;
the scope-header assertions in `test_beast_slice13.py`,
`test_beast_slice14.py`, `test_beast_slice15.py` and
`test_beast_slice16.py` were minimally bumped (`b6651db` slice 15 ->
`ff06c73` slice 16) for the inventory header move, guards preserved.
Baseline exact-CI-list suite re-run before edits: 276 passed. Guarded
by `test_beast_slice17.py`.

## Slice 18 — MediaPipe LlmInference pin-level audit (2026-12-14)

Audit only. This slice closes slice 16's unranked MediaPipe loose end
by reading the actual LlmInference Java API bodies at a pin. No SDK or
model was downloaded, no candidate is vendored or integrated in this
slice, no Gradle/notices/fetch change was made, and no runner exists
in the shipped app: the slot is still honestly empty (loaded=False)
at filesDir/models/jumi-1.gguf, loaded now requires the model file to
be present (slice 17), and still only smolagents 1.23.0 is actually
reused as a library in Jumi. Not a device claim: nothing here ran on
a phone.

### Pin re-verification, no delta

Fresh HEAD of google-ai-edge/mediapipe at audit time is still
`d94719827cf7103eea9af86968f8112acfba0251` (2026-12-12T01:32:04Z),
the same commit slice 16 recorded — no delta. LICENSE at that pin
(re-verified via the license API at `?ref=<sha>` and the raw file
head): blob `0e03e3911e0ac02c72ed527b34efe250f0fb9bef`, 12331 bytes,
SPDX Apache-2.0, clean (no NOASSERTION-style caveat like Hermes).

### Sampling honesty: what was actually read

Via GitHub API/raw only, one file at a time into own temp, deleted
immediately after summarizing; no clone, no model files. Read in
full: `LlmInference.java` (307 lines), `PromptTemplates.java`
(74 lines), the genai `AndroidManifest.xml`, and the genai `BUILD`.
Read core bodies plus a full signature grep:
`LlmInferenceSession.java` (466 lines). Read by signature/native-
declaration grep plus lock and predict/cancel bodies:
`LlmTaskRunner.java` (400 lines). Read directly:
`GraphOptions.java`, `AudioModelOptions.java`,
`VisionModelOptions.java`, `ProgressListener.java`,
`ErrorListener.java`, `LlmTaskRunnerDelegate.java`. Directory
listings at the pin for the llminference Java dir and its `jni/`
subdir, and a recursive-tree path filter over the whole repo.
Not read: the native C++ inference engine behind the JNI
declarations, any model file or bundle, the LiteRT-LM successor
repository, and any Maven Central packaging page (no in-repo
evidence for one was found; see Packaging below).

### Findings at the pin

- **Deprecated upstream.** Every Java file read carries the same
  class-level notice: `@Deprecated` with javadoc "Migrate to
  LiteRT LM instead" (google-ai-edge/LiteRT-LM). The MediaPipe
  LlmInference Java API is a dead-end surface upstream.
- **Text generation surface (evidenced).** `LlmInference.createFromOptions(Context, options)`
  takes modelPath, maxTokens (builder default 512), maxTopK
  (default 40), maxNumImages (default 0), supported LoRA ranks,
  optional vision/audio model options, and a preferred backend
  enum (DEFAULT/CPU/GPU). Generation is text-in/text-out:
  `generateResponse(String)` synchronously returns a String, and
  `generateResponseAsync` returns a Guava ListenableFuture with an
  optional ProgressListener for partial results. Sessions support
  multiple `addQueryChunk(String)` calls, `cloneSession()`,
  `updateSessionOptions` (LoRA path and graph config immutable
  after creation), sampler options (topK/topP/temperature/
  randomSeed), an opaque optional `constraintHandle` (not
  investigated further here; left unset it does nothing), and
  `close()` (AutoCloseable). No tool-call or grammar API appears
  in the Java layer read.
- **Threading and cancellation (evidenced).** Only one generation
  may run at a time per engine: an internal lock is acquired for
  async generation and released on done, `validateState()` throws
  while a previous invocation is processing, and the javadoc
  states simultaneous calls on sessions from the same engine are
  not allowed. `cancelGenerateResponseAsync()` exists and maps to
  the native pending-process cancellation — a real cancellation
  surface, unlike slice 16's llama.cpp unknown. The sync call
  blocks in native predict, so any Jumi bridge would need its own
  threading/timeout design around it.
- **Model format and tokenizer.** `modelPath` is documented in
  the Java API as "the path that points to the tflite model
  file". No `.task` or `.litertlm` literal appears in the Java
  bodies read: the Java layer passes one filesystem path to the
  native engine, and whatever bundle/tokenizer packaging lives
  inside that model file was not read here. Tokenization is
  native-side: `sizeInTokens` and a SentencePiece processor handle
  owned by the engine (`nativeGetSentencePieceProcessor`). There
  is no separate tokenizer-file setting in the Java options. The
  chat-template equivalent is caller-supplied strings:
  PromptTemplates user/model/system prefix and suffix (all default
  empty). So a MediaPipe route needs a TFLite-format Jumi-1
  artifact, a SentencePiece tokenizer embedded with it, and the
  right PromptTemplates strings recorded — none of which exists
  today.
- **Vision/audio surfaces exist but default off.** addImage /
  addAudio, VisionModelOptions (encoder/adapter paths),
  AudioModelOptions (max audio sequence length, default 0), and
  GraphOptions modality flags (vision/audio default false) are
  present. A text-only Jumi use would leave all of them off, as
  conditions, not by assumption.
- **Packaging.** The genai BUILD at the pin defines a Bazel
  android_library exporting the library manifest plus
  `mediapipe_build_aar_with_jni(name = "tasks_genai")`, a JNI
  binary `llm_inference_engine_jni` loaded via
  System.loadLibrary, with protobuf-javalite, Guava and AutoValue
  deps. No Gradle or Maven Android sample exists in the repo at
  this pin (recursive-tree filter: no llm_inference Android
  example path; code search for the Maven-style coordinate found
  only the web TypeScript README's npm line). For Jumi the only
  evidenced route is therefore: obtain or Bazel-build the
  tasks-genai AAR, drop it in app/libs like the existing
  sherpa-onnx AAR (implementation(files("libs/sherpa-onnx.aar"))),
  and wrap it from Kotlin — mechanically plausible, but AAR
  provenance, version pinning and APK-size delta are all unproven
  in this slice.
- **Manifest, permissions, network.** The library manifest
  (package com.google.mediapipe.tasks.genai, minSdk 21,
  targetSdk 34) declares no uses-permission at all — no INTERNET —
  and only optional uses-native-library declarations for
  libOpenCL variants (required=false). Across the Java files read
  there are no telemetry/analytics/http/download tokens (grep;
  only documentation links matched). Honest limit: the native
  engine binary/source was not read, so absence of network or
  telemetry inside the native library is NOT proven here; the
  Java layer does pass context.getCacheDir() into the native
  model settings as its engine cache dir.
- **Model license/size/download.** Nothing was downloaded. No
  size figure for any model is evidenced by the files read, and
  no Jumi-1 TFLite artifact exists to license or measure. Recorded
  as unknown, not estimated.

### Gate compatibility vs the Jumi slot contract

| Jumi slot need | MediaPipe LlmInference at pin |
| --- | --- |
| text-only runner -> answer-only Proposal | possible via generateResponse(String) behind a Kotlin wrapper; vision/audio/constraint surfaces must stay off by construction |
| typed plan -> allowlisted permission -> execution -> verification -> JSONL log | downstream of the runner, untouched either way |
| cancellation | evidenced: cancelGenerateResponseAsync -> native cancellation |
| model artifact | TFLite model file + embedded SentencePiece tokenizer + caller PromptTemplates; Jumi's slot is GGUF-shaped (manifest model_id/path/quant/backend, Q4_K_M-family labels, filesDir/models/jumi-1.gguf) — adopting MediaPipe means replacing the artifact format and expanding the manifest (context/maxTokens, backend enum CPU/GPU vs Jumi BACKENDS labels, tokenizer/template location) |
| packaging | Bazel AAR + JNI in-repo; no Gradle/Maven route evidenced at pin; sherpa-AAR-style libs/ route unproven for this AAR |
| upstream health | whole Java API @Deprecated, migrate to LiteRT LM |

### Verdict: NO-GO for MediaPipe LlmInference as the Jumi-1 runner

MediaPipe LlmInference is now ranked, and ranked out: **NO-GO** as
a Jumi-1 runner integration target. Three independent reasons,
any one sufficient: (1) the entire Java API at the pin is
@Deprecated in favor of the separate LiteRT-LM project, so
integrating it builds on a surface upstream has already left;
(2) its model format is a TFLite model file with an embedded
SentencePiece tokenizer, which replaces Jumi's GGUF-shaped slot
contract and requires a Jumi-1 TFLite artifact that does not
exist; (3) no Gradle/Maven packaging route is evidenced in the
repo at the pin, so even the AAR provenance would be new unproven
work. This closes slice 16's unranked loose end: MediaPipe sits
below llama.cpp (still rank 1, GO-WITH-CONDITIONS for a later
explicit slice only, pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79`) and below ONNX Runtime
GenAI (still rank 2, only if the artifact is ONNX). The successor
LiteRT-LM is a different repository and format and was not
audited here; any future interest in that lineage needs its own
pin-level audit slice. Nothing in this verdict changes the build:
no MediaPipe dependency, native library or model asset entered
the Gradle, fetch or workflow configuration, the frozen wire and
slice-17 loaded semantics are unchanged, and the slice-11 English
exclusion and `THIRD_PARTY_NOTICES.md` are untouched. Guarded by
`test_beast_slice18.py`.

## Slice 19 — LiteRT-LM pin-level audit (2026-12-14)

Audit only. This slice closes slice 18's loose end (the MediaPipe
Java API at its pin is @Deprecated in favor of LiteRT-LM) with a
pin-level audit of that successor repository. Precise wording: no
candidate is vendored or integrated, no SDK, model or AAR was
downloaded, the shipped Jumi slot is still honestly empty
(loaded=False), loaded now requires the model file to be present
(slice 17), and still only smolagents 1.23.0 is actually reused as
a library in Jumi. Not a device claim.

### Pin and license (re-verified 2026-12-14)

Canonical repo resolved from evidence, not assumed: slice 18
recorded MediaPipe's deprecation text naming LiteRT-LM
(google-ai-edge/LiteRT-LM), and the GitHub API verifies
`google-ai-edge/LiteRT-LM` (default branch `main`, SPDX
Apache-2.0, pushed_at 2026-12-13T20:18:20Z). Fresh HEAD at audit
time is `61c2248d536c4f7519490df43dae367baf0c38ef`
(2026-12-13T13:14:36Z, "Make Tokenizer::TextToTokenIds const.").
LICENSE re-verified at that pin: blob
`261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64`, 11357 bytes, SPDX
Apache-2.0.

### What was read (sampling honesty)

The recursive tree at the pin was streamed (2445 paths); counts
include 664 .cc, 429 .h, 22 .kt, 31 .tflite and 22 .litertlm
paths. Read in full: Engine.kt (287 lines), ResponseFormat.kt
(70), NativeLibraryLoader.kt (173), example/Main.kt (48), the
Kotlin BUILD (41 lines), jni/BUILD (104),
prebuilt/android_arm64/BUILD (24),
agents/skills/create-litert-lm-android-demo-app/references/dependency_maven_integration.md
(73), and kotlin/README.md (1-line redirect). Core bodies plus
signature greps: Conversation.kt (1204 lines;
sendMessage/sendMessageStream/sendMessageAsync overload
signatures, the handleToolCalls and cancelProcess cores read; not
every overload body line-by-line), Session.kt (619;
generateContent/runDecode/cancelProcess/clone cores plus
signatures), Config.kt (422; Backend, EngineConfig,
ConversationConfig, SamplerConfig, SessionConfig fields),
Message.kt (411; Role/Message/Contents/Content shapes by
signature and heads), Tool.kt (425; ToolProvider, OpenApiTool,
ToolManager core), LiteRtLmJni.kt (803; external-fun signature
grep only), docs/api/kotlin/getting_started.md (623; Gradle,
model-delivery, tool sections). Not read: the native C++
runtime/schema/support tokenizer bodies, jni/litertlm.cc and
jni_utils.*, models/*/README, *.pbtext and *.jinja bodies,
python/litert_lm_builder, bodies of ModelSync.kt,
EmbeddingEngine.kt, Benchmark.kt, JsonConverters.kt,
ExperimentalFlags.kt, ToolChoice.kt, and the published Maven
artifact itself (coordinate below evidenced only by in-repo
docs). No clone; small text files fetched one at a time via raw
URLs into own temp, deleted after summarizing. Nothing else
downloaded: no weights, SDK, AAR or .so.

### API surface at the pin

- **Engine lifecycle.** `Engine(EngineConfig(modelPath = ...))`,
  then `engine.initialize()` (docs: can take ~10 seconds depending
  on model size/hardware; call on a background thread), then
  `createConversation(...)` / `createSession(...)`, then
  `close()`. EngineConfig.modelPath: "The file path to the
  LiteRT-LM model"; backend null lets the engine choose (CPU on
  Android/desktop per config docs).
- **Backends.** Sealed Backend: CPU(threadCount), GPU,
  NPU(nativeLibraryDir), GOOGLE_TENSOR (name
  "GOOGLE_TENSOR_ARTISAN"); optional vision/audio backends (null =
  executor not initialized). Jumi BACKENDS labels (android NNAPI,
  ios CoreML, windows DirectML, linux CPU) do not match this
  vocabulary; a mapping belongs to an integration slice.
- **Generation + bounds.** Conversation: sendMessage (sync),
  sendMessageStream (Flow/callback; sendMessageAsync is the
  pre-rename name), cancelProcess(), clone(), getTokenCount().
  Session: generateContent (+stream), runPrefill/runDecode
  (+stream/async), cancelProcess(), clone(). No timeout parameter
  appears in the Kotlin files read (grep timeout: zero hits);
  bounds are SamplerConfig(topK, topP, temperature, seed),
  ConversationConfig.maxOutputToken, SessionConfig.maxOutputTokens
  and EngineConfig.maxNumTokens (KV-cache size). Any wall-clock
  timeout would be new caller wrapper code around cancelProcess().
- **Constrained decoding.** ResponseFormat REGEX / JSON_OBJECT
  (`ResponseFormat.json(schema)` / `regex(pattern)`), gated by
  ConversationConfig.enableResponseFormat and
  ExperimentalFlags.enableConversationConstrainedDecoding.
- **Multimodal.** Message/Contents carry Text, Image, Audio,
  VideoFrame; text-only use must be enforced by construction
  (Text contents only, vision/audio backends null).

### Tool calling — the gate-relevant finding

ConversationConfig.automaticToolCalling defaults to **true**
(Conversation's own default parameter is also true). In automatic
mode the library itself closes the tool loop: model tool_calls go
through `handleToolCalls`, which calls
`toolManager.execute(functionName, arguments)` — ToolManager.execute
in Tool.kt dispatches registered ToolProvider / OpenApiTool /
@Tool-annotated reflection tools by name and feeds the result back
as a tool response within the same turn. If real tools were
registered that way, model-named function execution would happen
inside the library, bypassing Jumi's typed plan -> allowlisted
permission -> local execution -> postcondition verification ->
JSONL log entirely. That default configuration is incompatible
with the Jumi slot contract.

The evidenced safe configuration is documented in-repo:
`automaticToolCalling = false` with an empty tools list. The turn
then ends with toolCalls carried as data on the Message; the
caller decides what runs and sends a Message.tool(...) response
back (getting_started.md tool sections). Under Jumi that caller
step is proposal extraction only: toolCalls would enter the
typed-plan/allowlist/permission pipeline like any other model
output, and ToolManager.execute would never be wired to real
tools. A toolChoice parameter also exists on sendMessage
(signature evidence; ToolChoice.kt body not read).

### Model format, tokenizer, chat template

modelPath is a single `.litertlm` file path (getting started uses
"/path/to/model.litertlm"; models sit in the HuggingFace
litert-community org and are "often hundreds of MB"). No tokenizer
file parameter exists in EngineConfig, ConversationConfig or
SessionConfig as read; test fixture names evidence the tokenizer
traveling inside the .litertlm (runtime/testdata:
test_hf_tokenizer.litertlm,
test_lm_deepseek_metadata_tokenizer.litertlm,
test_tokenizer_tflite.litertlm; schema/testdata siblings) —
native loader behavior was not read, so this is
fixture-evidenced, not proven. All 22 .litertlm paths in the tree
are test fixtures (runtime/testdata/, schema/testdata/). models/
holds per-family LlmMetadataProto *.pbtext and chat_template.jinja
used when building artifacts (families: gemma4, granite4_2,
qwen2_5, qwen3, qwen3_5, qwen4, embeddinggemma2, inkling2, lfm2,
minicpm5, prem_1b_sql); support for a brand-new Jumi-1
architecture is NOT evidenced by that list. Chat template:
embedded in model metadata by default; override is
ConversationConfig.chatTemplate (a String? passed to
nativeCreateConversation, falling back to
ExperimentalFlags.overwritePromptTemplate);
SessionConfig.applyPromptTemplate (Boolean?) governs the Session
path. No MediaPipe-style caller PromptTemplates pair exists here.

### Packaging route evidenced in-repo

In-repo primary build is Bazel: kt_android_library
"litertlm-android" plus kt_jvm_library "litertlm-jvm" (JVM target
carries the jni resource), cc_binary `litertlm_jni`
(linkshared = 1) from jni/litertlm.cc. prebuilt/android_arm64/
BUILD only exports libGemmaModelConstraintProvider.so and
libwebgpu_dawn.so — the main JNI library is Bazel-built, not
prebuilt in-tree. Unlike MediaPipe at its pin (slice 18), a
Gradle/Maven route IS documented in-repo: getting_started.md
("Getting Started with Gradle") gives
`implementation("com.google.ai.edge.litertlm:litertlm-android:latest.release")`
(and the -jvm twin) from maven.google.com, and
dependency_maven_integration.md gives the same coordinate
com.google.ai.edge.litertlm:litertlm-android:latest.release via
rules_jvm_external/Bzlmod with pinned version-conflict policy.
latest.release is floating — any Jumi slice must pin an exact
version; docs warn 0.17.0/0.17.1/0.18.0/0.18.1 carry Kotlin
metadata 2.4.0 with incompatibility warnings on older compilers.
NativeLibraryLoader loads `litertlm_jni` (JNI_LIBNAME =
"litertlm_jni") via System.loadLibrary first, falling back to
extracting the .so from JAR resource
com/google/ai/edge/litertlm/jni/ into a temp dir
(litertlm_native_libraries-*) and System.load(). No
AndroidManifest.xml exists anywhere in the 2445-path tree (only
js/apps/*/public/manifest.json and a JS model_manifest.ts), and
example/ is a JVM `suspend fun main` — no Android example app
ships in-repo (samples/ holds only ios_and_mac). The library
manifest/permissions are therefore NOT evidenced here; a Maven
AAR would carry its own manifest, uninspected in this slice.

### Manifest, permissions, network

Covered above: no library AndroidManifest in-tree to declare (or
withhold) permissions. Across the Kotlin files actually read,
greps for http/url/telemetry/analytics/socket/OkHttp find zero
hits besides license-header links. Honest limit: the native C++
engine was not read, so absence of network/telemetry inside the
native library is NOT proven here. The getting-started doc's
model-delivery sections (Play asset packs, app-requested
downloads) describe the app's own chosen delivery path, not a
library default; nothing silent-network was evidenced in the
Kotlin layer read.

### Model license/size/download

Nothing was downloaded. Docs state .litertlm models are often
hundreds of MB and available via the HuggingFace litert-community
org. No Jumi-1 .litertlm artifact exists to license or measure;
per-model licenses were not audited (they would ride with the
artifact). Recorded as unknown, not estimated.

### Gate compatibility vs the Jumi slot contract

| Jumi slot need | LiteRT-LM at pin |
| --- | --- |
| text-only runner -> answer-only Proposal | possible via sendMessage/sendMessageStream behind a Kotlin wrapper ONLY with tools empty, automaticToolCalling=false forced, Text contents only, vision/audio backends null |
| typed plan -> allowlisted permission -> execution -> verification -> JSONL log | downstream and mandatory: default automaticToolCalling=true auto-executes model tool calls via ToolManager.execute in-library (incompatible as-is); manual mode returns toolCalls as data for the gates |
| cancellation / bounds | cancelProcess() on Conversation and Session; maxOutputToken/maxOutputTokens/maxNumTokens + SamplerConfig; NO timeout API in Kotlin layer read (caller wrapper required) |
| model artifact | single .litertlm file, tokenizer inside (fixture-evidenced), chatTemplate String override; Jumi slot is GGUF-shaped (filesDir/models/jumi-1.gguf, Q4 labels, manifest model_id/path/quant/backend) — adopting means a Jumi-owned .litertlm conversion + manifest expansion in a later slice; new-arch support unproven |
| packaging | Bazel in-repo + documented Maven AAR com.google.ai.edge.litertlm:litertlm-android (pin exact version, never latest.release); JNI lib litertlm_jni via System.loadLibrary/JAR extraction; sherpa-AAR precedent shows a Kotlin-side native lib route in this app, APK delta unmeasured |
| backends | CPU/GPU/NPU/GOOGLE_TENSOR_ARTISAN vs Jumi BACKENDS NNAPI/CoreML/DirectML/CPU — mapping undefined until an integration slice |

### Verdict: GO-WITH-CONDITIONS, ranked 2 (.litertlm-only), below llama.cpp rank 1

LiteRT-LM is a live, non-deprecated successor with a real Kotlin
Android API and a documented Maven AAR route — materially ahead
of MediaPipe, which stays NO-GO (slice 18). It is not rank 1:
llama.cpp (pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`) stays
rank 1 GO-WITH-CONDITIONS because its GGUF artifact matches the
existing slot path/shape natively and slice 16 evidenced a
text-only JNI route with no in-library tool-execution loop.
LiteRT-LM ranks 2 as a .litertlm-artifact-only alternative; the
ONNX Runtime GenAI rank-2 position remains the alternative for
an ONNX artifact, and LiteRT-LM is preferred over it only if
Jumi-1 actually ships as .litertlm. Conditions for any later
explicit integration slice (all required): (1) Pixel proof first,
unchanged gate; (2) a real Jumi-1 .litertlm from Jumi-owned
conversion with recorded SHA-256/size and
tokenizer/chat-template provenance and license, with evidenced
support for Jumi-1's architecture; (3) exact Maven version pinned
(never latest.release) with Kotlin-metadata compatibility
checked; (4) automaticToolCalling=false and empty tools by
construction, toolCalls treated strictly as proposals through
Jumi gates, ToolManager.execute never wired to real tools;
(5) bounded generation plus a caller wrapper timeout using
cancelProcess() (no in-API timeout evidenced); (6) backend
mapping vs the manifest defined, manifest expansion only in
that slice; (7) THIRD_PARTY_NOTICES Appendix gains the LiteRT-LM
Apache-2.0 text plus shipped transitive deps, and CI measures
the APK delta against the lite baseline; (8) sherpa ASR/KWS
coexistence proven by build + tests + Pixel. Nothing here
changes the build: no LiteRT-LM/MediaPipe dependency, native
library or model asset entered the Gradle, fetch or workflow
configuration, the frozen wire and slice-17 loaded semantics are
unchanged, and the slice-11 English exclusion and
`THIRD_PARTY_NOTICES.md` are untouched. Guarded by
`test_beast_slice19.py`.

## Slice 20 — ONNX Runtime GenAI pin-level audit (2026-12-14)

Audit only. This slice closes slice 16's remaining loose end (ONNX
Runtime GenAI was ranked there on metadata + build-doc evidence
only, with its Java API bodies unread and its telemetry condition
unverified in code). Precise wording: no candidate is vendored or
integrated, no SDK, model or AAR was downloaded, the shipped Jumi
slot is still honestly empty (loaded=False), loaded now requires
the model file to be present (slice 17), and still only
smolagents 1.23.0 is actually reused as a library in Jumi. Not a
device claim.

### Pin and license (re-verified 2026-12-14)

Canonical repo microsoft/onnxruntime-genai verified via the
GitHub API (full_name `microsoft/onnxruntime-genai`, default
branch `main`, SPDX MIT, pushed_at 2026-12-13T19:30:44Z) — not
assumed. Fresh HEAD at audit time is
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`
(2026-12-13T06:08:22Z, "Add OgaLoadImagesFromPixels for decoded
image input (#3022)"), which is exactly the slice-16 pin:
delta from slice 16 is none. LICENSE re-verified at that pin:
blob `9e841e7a26e4eb057b24511e7b92d42b257a80e5`, 1141 bytes,
SPDX MIT, Copyright Microsoft Corporation. `VERSION_INFO` at the
pin reads `0.20.0-dev` (a development HEAD, not a release tag);
the latest release at audit time is `v0.20.0` (2026-11-14).

### What was read (sampling honesty)

The recursive tree at the pin was streamed (1968 paths). Read in
full: Model.java (55 lines), Config.java (102),
GeneratorParams.java (196), SimpleGenAI.java (131),
TelemetryInitializer.java (71, the Android source set), both
manifests (src/main/AndroidManifest.xml and
src/main/android/AndroidManifest.xml), src/java/AndroidBuild.md
(63), src/java/build-android.gradle, the test-android app
build.gradle, src/java/README.md, the 13-line
cmake/telemetry/android_telemetry_bridge.cpp, GenerationTest.java
(165), GeneratorParamsTest.java (36), the empty test MainActivity
(10), and two genai_config.json files (the tiny-random-gpt2-fp32
test config in full, the nemotron-parse config head). Public API
plus signature greps: Generator.java (331 lines; thin JNI wrappers
around the native loop), Tokenizer.java (334; public
signatures), GenAI.java (302; init/telemetry/loadLibrary sections
plus signature grep), build.gradle (desktop JAR; dependency grep),
tools/ci_build/github/android/build_aar_package.py (267;
telemetry/ABI sections), TestUtils.java (path grep). Not read:
the native C++ runtime and every JNI .cpp body
(src/java/src/main/native/*, src/engine/*), any model file or
weights, the onnxruntime-android AAR, any published GenAI AAR
binary, the bodies of MultiModalProcessor/Images/Audios/
Adapters/Tensor beyond their path listing, the androidTest
SimpleTest.kt body, and the C#/Python APIs. No clone; small text
files fetched one at a time via raw URLs into own temp, deleted
after summarizing. Nothing else downloaded.

### API surface at the pin

- **Model/Config loading.** `new Model(String modelPath)` or
  `new Model(Config)`; `new Config(String modelPath)` takes a
  configuration directory, then clearProviders(),
  appendProvider(providerName) (insertion order = execution order),
  setProviderOption(name, key, value), and overlay(json) to layer
  JSON over the config file. SimpleGenAI's javadoc states the
  model path "should also contain the GenAI configuration files".
- **Generation.** Generator is an Iterator over token ids: the
  caller loops `while (!generator.isDone())` calling
  generateNextToken() (the Iterator's next() does exactly that),
  after setInputs(NamedTensors), appendTokens(int[]) or
  appendTokenSequences(Sequences). getSequence(index) returns the
  id array; tokenCount(), rewindTo(length),
  getLastTokenInSequence and getOutput("logits") also exist.
  SimpleGenAI wraps this for the common case:
  SimpleGenAI(modelPath) builds Model+Tokenizer,
  createGeneratorParams(), then generate(params, prompt, listener)
  returns the decoded String; the optional Consumer listener is
  called sequentially inside the token loop and generation blocks
  until listener.accept returns. This is a text-in/text-out shape
  a Kotlin wrapper could place behind the bridge — with one gap:
  see cancellation below.
- **Bounds.** GeneratorParams.setSearchOption(String, double or
  boolean) is stringly-typed: test-evidenced options are
  "max_length" (bounding the total sequence, used as 10/20/200 in
  the tests), "batch_size" and "early_stopping" (read back true
  by default in GenerationTest), plus speculative-decoding
  options ("max_draft_tokens", "min_adaptive_k"). An unknown
  option name throws GenAIException (GeneratorParamsTest).
- **Cancellation/timeout.** None evidenced in the Java layer
  read: a grep for cancel/abort/timeout/interrupt/Executor/thread
  across the fetched Java API and tests returns zero hits. The
  caller owns the loop, so work can stop between tokens by
  abandoning the loop and closing the Generator, but interrupting
  an in-flight blocking generateNextToken() call is not evidenced
  anywhere read; wall-clock timeout would need a worker-thread
  design whose abandonment semantics are unproven.
- **Tokenizer.** Tokenizer(Model), Tokenizer(Config) or
  Tokenizer(String modelPath): encode/encodeBatch, decode/
  decodeBatch, createStream(), applyChatTemplate(...),
  updateOptions(Map), toTokenId, and bos/pad/eos id getters.
  getBotTokenId()/getEotTokenId() return the beginning/end of
  tool-call token ids, or -1 when the model defines none; they
  are the only tool-related tokens in the Java API read. No
  grammar or tool-execution API appears in the Java bodies read
  (the grammar-for-tool-calling surface slice 16 saw was in the
  README/Python surface, not evidenced here); under Jumi such a
  surface stays entirely unwired and any BOT/EOT-framed output
  is just text data for the gates, never executed in-library.

### Model format, tokenizer, chat template

The unit is a model directory, not a single file: 56
genai_config.json paths exist in the tree. The tiny-random-gpt2
test config shows the shape — model.type, bos/eos/pad ids,
vocab_size, context_length, and a decoder block naming its graph
file ("filename": "past.onnx") with input/output tensor names.
That test directory carries past.onnx, tokenizer.json,
tokenizer_config.json and vocab.json side by side, so tokenizer
files ride in the model directory and Tokenizer(Model) loads them
(the native loader body was not read). Chat templating is
Tokenizer.applyChatTemplate in the API (the tests apply a phi-2
template via a test helper). The root README's example model is
microsoft/Phi-3-mini-4k-instruct-onnx downloaded from Hugging
Face as an ONNX directory (cpu-int4 variant) — per-model licenses
ride with such artifacts and were not audited; nothing was
downloaded. No Jumi-1 ONNX directory exists; producing one is a
Jumi-owned conversion slice, with support for any brand-new
Jumi-1 architecture not evidenced by the test-model list.

### Packaging route evidenced in-repo

There is no published-Maven-AAR route evidenced in the bodies
read (unlike LiteRT-LM, slice 19): the Android route is building
the AAR yourself. AndroidBuild.md requires the Android SDK/NDK
plus the onnxruntime-android AAR from Maven
(com.microsoft.onnxruntime:onnxruntime-android), unzipped as
--ort_home (its jni/ + headers/ folders), then build.sh with
--build_java --android --android_abi arm64-v8a for a device; or
tools/ci_build/github/android/build_aar_package.py, whose default
ABIs are arm64-v8a and x86_64, producing the AAR under aar_out.
build-android.gradle is an Android-library Gradle build
(group com.microsoft.onnxruntime, namespace
ai.onnxruntime.genai, maven-publish POM naming MIT).
GenAI.init() loads three native libraries on Android via
System.loadLibrary: onnxruntime, onnxruntime-genai and
onnxruntime-genai-jni. The upstream test app wires a locally
built file AAR (implementation(name: "onnxruntime-genai",
ext: "aar")) plus onnxruntime-android:latest.release — floating;
a Jumi slice must pin exact versions of both AARs and of the
build settings, and re-check sherpa-onnx AAR coexistence (three
GenAI-stack .so files, not one) by build, with the APK delta
measured against the lite baseline. Min/target SDK come from
build-script properties, not fixed in the library build read.

### Telemetry: the slice-16 condition, now evidenced in code

Slice 16 flagged this runner for requiring a telemetry-off
build; at the pin that switch is concretely evidenced at three
levels. (1) Build time: build-android.gradle enables telemetry
only when telemetryJavaSrcDir and telemetryResourceDir are set
together (otherwise a GradleException); only then does it add
the Android source set (TelemetryInitializer), swap in
src/main/android/AndroidManifest.xml, add the telemetry
resources/proguard rules and a compileOnly androidx.annotation
dependency. Without them the library manifest is the empty
src/main/AndroidManifest.xml. build_aar_package.py mirrors this:
telemetry is on by default and --no_telemetry in the build
params turns it off (with a hard error if dirs are missing while
enabled). (2) Manifest/permissions: the telemetry variant
manifest declares android.permission.INTERNET and
android.permission.ACCESS_NETWORK_STATE — AndroidBuild.md states
manifest merging adds these to the consuming app and that they
are required for the bundled 1DS transport — plus the
TelemetryInitializer ContentProvider
(authorities ${applicationId}.onnxruntime_genai_telemetry_initializer,
exported=false, initOrder 100). TelemetryInitializer.onCreate
loads the "mat" native library and constructs
com.microsoft.applications.events.HttpClient; the 13-line bridge
(android_telemetry_bridge.cpp) reports readiness only when that
1DS HttpClient instance exists. (3) Runtime: the Java API exposes
GenAI.setTelemetry(boolean) -> setTelemetryNative. Honest limit:
the native bodies were not read, so the native default state and
any native-side sending inside a telemetry-enabled build are NOT
proven here. For Jumi the condition is therefore belt and braces:
build the AAR with --no_telemetry (no provider, no INTERNET
permissions in the merged manifest — verifiable in CI output) and
call GenAI.setTelemetry(false) at startup.

### Gate compatibility vs the Jumi slot contract

| Jumi slot need | ONNX Runtime GenAI at pin |
| --- | --- |
| text-only runner -> answer-only Proposal | possible via SimpleGenAI.generate(...) returning a String, or Generator loop + Tokenizer.decode(getSequence(0)); search option "max_length" bounds output; BOT/EOT ids are data only, no tool execution in the Java API read |
| typed plan -> allowlisted permission -> execution -> verification -> JSONL log | downstream and mandatory; nothing in the Java API read executes model-named tools (grammar/tool surface, if used from other bindings, stays unwired) |
| cancellation / bounds | max_length + early_stopping bound the work and the caller loop can abandon between tokens; NO cancel/abort/timeout API in the Java layer read (weaker than LiteRT-LM's cancelProcess) |
| model artifact | an ONNX model directory (genai_config.json + decoder .onnx graph(s) + tokenizer.json/tokenizer_config.json) vs the GGUF-shaped slot (filesDir/models/jumi-1.gguf, manifest model_id/path/quant/backend) — adopting means a Jumi-owned ONNX conversion + manifest expansion in a later slice; Q4_K_M labels do not map directly |
| packaging | self-built AAR (build_aar_package.py, arm64-v8a) + pinned onnxruntime-android AAR as --ort_home; three native libs via System.loadLibrary (onnxruntime, onnxruntime-genai, onnxruntime-genai-jni); no published Maven coordinate evidenced in-repo; sherpa-AAR coexistence and APK delta unmeasured |
| telemetry / network | telemetry-off build evidenced (--no_telemetry: no TelemetryInitializer provider, no INTERNET/ACCESS_NETWORK_STATE) plus runtime GenAI.setTelemetry(false); native default not proven (native not read) |
| backends | Config.appendProvider takes string EP names in insertion order vs Jumi BACKENDS labels (NNAPI/CoreML/DirectML/CPU) — mapping undefined until an integration slice proves the on-device EP list |

### Verdict: GO-WITH-CONDITIONS confirmed for the ONNX-only track, demoted to rank 3 overall

Relative to the current ranks — llama.cpp rank 1 GO-WITH-CONDITIONS
(pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`), LiteRT-LM rank 2
GO-WITH-CONDITIONS for a .litertlm artifact only (slice-19 pin
`61c2248d536c4f7519490df43dae367baf0c38ef`), MediaPipe NO-GO
(slice 18), sherpa-onnx NO-GO as runner — ONNX Runtime GenAI is
**confirmed GO-WITH-CONDITIONS as an ONNX-artifact-only track but
demoted to overall rank 3**, resolving slice 16/19's ambiguous
dual "rank 2". Its Java API is real and gate-shaped (no
in-library tool execution found in the bodies read, a text-out
SimpleGenAI.generate, test-evidenced max_length bounds), and the
telemetry-off condition is now build-evidenced rather than
asserted. It ranks below LiteRT-LM because it has no
cancel/timeout API in the Java layer read (LiteRT-LM has
cancelProcess) and no published Maven AAR route evidenced
in-repo (LiteRT-LM documents one) — its route is building the
AAR with --ort_home. Conditions for any later explicit
integration slice (all required): (1) Pixel proof first,
unchanged gate; (2) a real Jumi-1 ONNX directory from Jumi-owned
conversion with genai_config.json and tokenizer files recorded
(SHA-256/size/license) and evidenced support for Jumi-1's
architecture; (3) exact pins for the GenAI pin/release, the
self-built AAR settings and onnxruntime-android (never
latest.release), built with --no_telemetry, merged-manifest
output checked for zero INTERNET/provider, plus
GenAI.setTelemetry(false) at startup; (4) no grammar/tool
surface wired, BOT/EOT-treated output as text only through Jumi
gates; (5) "max_length" set explicitly with early_stopping
stated, and a timeout design proven (worker abandonment of a
blocking generateNextToken is currently unevidenced — if it
cannot be proven then, that is a no-go at that point);
(6) backend/provider mapping and manifest expansion (model
directory, not a single .gguf path) defined in that slice;
(7) THIRD_PARTY_NOTICES Appendix gains the MIT text plus the
onnxruntime-android and any actually-shipped subtree licenses
(their texts were not read here), and CI measures the APK delta
against the lite baseline; (8) sherpa ASR/KWS coexistence proven
by build + tests + Pixel. Nothing here changes the build: no
ONNX Runtime GenAI dependency, native library or model asset
entered the Gradle, fetch or workflow configuration, the frozen
wire and slice-17 loaded semantics are unchanged, and the
slice-11 English exclusion and `THIRD_PARTY_NOTICES.md` are
untouched. Guarded by `test_beast_slice20.py`.

---

## Slice 21 — llama.cpp Android route file-level audit (2026-12-14)

Audit only. Slice 16 ranked llama.cpp rank 1 GO-WITH-CONDITIONS
on route-level evidence (tree paths and docs at the pin), and
slices 18–20 then gave MediaPipe, LiteRT-LM and ONNX Runtime
GenAI full pin-level body audits. This slice closes that depth
gap for the rank-1 candidate: it reads the actual bodies of the
Android route at one pin before any later integration prep. No
candidate is vendored or integrated, nothing was downloaded,
built or converted, and no llama.cpp code, dependency or binary
entered this repo. The shipped Jumi slot is still honestly
empty (loaded=False, Kotlin installs no runner at
filesDir/models/jumi-1.gguf), loaded now requires the model
file to be present (slice 17), and still only smolagents 1.23.0
is actually reused as a library in Jumi.

### Pin and license, re-verified

Canonical repo verified via the GitHub API (not assumed):
ggml-org/llama.cpp, default branch master, SPDX MIT,
pushed_at 2026-12-13T19:49:33Z. Fresh HEAD at audit time is
`261cd49cda06bcecb74380acc9c6565a22fd0a79`
(2026-12-13T19:20:51Z) — exactly the slice-16 pin, delta none.
LICENSE re-verified at that pin: blob
`e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes, MIT
("Copyright (c) 2023-2026 The ggml authors"; body read at the
pin). Release candidates noted in slice 16 were re-checked:
tag `v1.1.1` exists (tag object
`731c011799cf4944c5655e333ff055c5b6a29902`), and the current
release naming at audit time is build-number tags (latest seen
`b13171`, 2026-12-11). The audit pin chosen for this slice is
explicitly `261cd49cda06bcecb74380acc9c6565a22fd0a79` (fresh
HEAD, equal to the slice-16 pin). A later integration slice
must re-check its exact pin then and never float master. The
recursive tree at the pin (5675 entries, not truncated) was
streamed via the API to locate the Android route and the
in-repo license files.

### Bodies read, and sampling honesty

Method: no clone; GitHub API/raw reads one file at a time into
own temp (/tmp/llama21), deleted immediately after
summarizing; nothing beyond small text files was fetched. Read
in full: LICENSE, docs/android.md, the example CMakeLists.txt
(56 lines), lib/app/root build.gradle.kts files,
gradle/libs.versions.toml, gradle.properties,
settings.gradle.kts, both AndroidManifest.xml files,
AiChat.kt, InferenceEngine.kt, InferenceEngineImpl.kt
(324 lines), GgufMetadata.kt, MainActivity.kt (275 lines) and
logging.h. ai_chat.cpp (565 lines) was read for the
init/load/prepare/context/sampler/system-prompt/user-prompt/
token-generation/unload/shutdown paths, with benchModel read
at signature/structure level only. GgufMetadataReader.kt was
read in full; GgufMetadataReaderImpl.kt (590 lines) was read
by structure and key sections (magic/version checks, skip-key
handling, structured-build fields), not every parse line.
In-repo license candidate files were read at their heads to
identify each license (see below). Not read: the ggml/llama
native core bodies (llama.h/common/chat/sampling
implementations), ggml backend sources, model files, other
examples or platforms, and the root/ggml/common CMakeLists
that decide which vendored subtrees actually compile into the
Android library.

### Build and packaging route evidenced in the bodies

`examples/llama.android` is a full Android Studio project
(:app example + :lib library): AGP 8.13.2, Kotlin 2.3.0,
compileSdk 36 / targetSdk 36 / minSdk 33, NDK
29.0.13113456, CMake 3.31.6. The library's Gradle config sets
abiFilters to arm64-v8a and x86_64 and passes
BUILD_SHARED_LIBS=ON, LLAMA_BUILD_APP=OFF,
LLAMA_BUILD_COMMON=ON, LLAMA_OPENSSL=OFF, GGML_NATIVE=OFF,
GGML_BACKEND_DL=ON, GGML_CPU_ALL_VARIANTS=ON and
GGML_LLAMAFILE=OFF to CMake. The example CMakeLists.txt then
branches on ANDROID_ABI: for arm64-v8a it sets
GGML_SYSTEM_ARCH=ARM, GGML_CPU_KLEIDIAI ON and GGML_OPENMP ON;
for x86_64 both KleidiAI and OpenMP are OFF; any other ABI is
a CMake FATAL_ERROR. It builds one shared library `ai_chat`
from ai_chat.cpp linked against `llama` and `llama-common`
(plus android/log). docs/android.md also documents a
cross-compile CLI route (NDK toolchain file,
ANDROID_ABI=arm64-v8a, ANDROID_PLATFORM=android-28,
GGML_NATIVE=OFF, GGML_OPENMP=OFF there, GGML_LLAMAFILE=OFF,
LLAMA_OPENSSL=OFF) and a Termux route; neither is the Jumi
route, but both confirm the same OFF defaults for OpenSSL and
llamafile. Two packaging facts matter for a later slice:
(1) GGML_BACKEND_DL=ON with GGML_CPU_ALL_VARIANTS=ON plus
ggml_backend_load_all_from_path(nativeLibDir) at init means
multiple CPU-backend-variant native libraries ship in the APK
and are loaded at runtime (the example app manifest sets
extractNativeLibs=true), so the APK delta is a measured CI
number to be proven, not assumed; (2) Jumi today builds
compileSdk 34 / minSdk 26 with lite=arm64-v8a only and
full=arm64-v8a+armeabi-v7a, while the example supports only
arm64-v8a/x86_64 at minSdk 33 — SDK/NDK alignment and the
armeabi-v7a full flavor are open decisions for the
integration slice (the example CMake would FATAL_ERROR on
armeabi-v7a as-is).

### How a GGUF path is loaded

Kotlin `InferenceEngine.loadModel(pathToModel)` first checks
File exists/isFile/canRead on Dispatchers.IO-limited
single-threaded dispatcher, then JNI load() calls
llama_model_load_from_file(model_path,
llama_model_default_params()) and prepare() builds the
context, batch, chat templates and sampler. The example
MainActivity copies a user-picked file into app-private
filesDir/models/ (DIRECTORY_MODELS = "models") and calls
engine.loadModel(modelFile.path) — the same location shape as
Jumi's filesDir/models/jumi-1.gguf slot. Auxiliary evidence:
GgufMetadataReader parses the GGUF v3 header/metadata
("GGUF" magic checked, little-endian, streaming, tensor data
never loaded), exposing basic name/sizeLabel/uuid,
architecture, dimensions (including contextLength),
attention/rope/expert fields and tokenizer info, while its
default skip keys deliberately skip tokenizer.chat_template,
tokenizer.ggml.scores/tokens/token_type (arrays over 1000
elements are summarised, not materialised). That reader is
evidence for what a later slice could validate from a real
GGUF; it is not wired into Jumi by this audit.

### Generation parameters actually exposed

The Kotlin surface is small: loadModel(path),
setSystemPrompt(String) (allowed only immediately after load),
sendUserPrompt(message, predictLength = 1024) returning a
Flow<String>, bench(...), cleanUp() and destroy(). Native
constants in ai_chat.cpp: DEFAULT_CONTEXT_SIZE 8192,
BATCH_SIZE 512 (n_batch and n_ubatch), threads clamped to
2..4 from online processor count minus 2 headroom, and
DEFAULT_SAMPLER_TEMP 0.3. The sampler factory sets only
sparams.temp on a common_params_sampling defaults struct and
calls common_sampler_init — so in the files read, temperature
is the only sampler knob exposed; there is no top_k, no
top_p, no seed and no min_p parameter anywhere in the
Kotlin/JNI bridge read. predictLength bounds output through
the native stop position. There is no timeout parameter or
API in the bridge read. Honest bridge bug noted: init_context
logs "Enforcing" the model's trained context size when
8192 exceeds it, but then still assigns the unclamped n_ctx —
a later Jumi slice must set and clamp its own context size
rather than inherit this default blindly.

### Streaming, stop and cancel surface

Generation is token-by-token: the Kotlin Flow repeatedly
calls JNI generateNextToken() on the single-threaded llama
dispatcher, emits each non-empty UTF-8-valid piece as a
String, and stops when the native side returns null (EOG
token via llama_vocab_is_eog, stop position reached, or
decode failure). Context-full handling is native KV shifting
that discards the older half of post-system-prompt tokens.
Cancellation is Kotlin-side only: a volatile
_cancelGeneration flag checked between tokens (set by
cleanUp/destroy), Flow CancellationException handling back to
ModelReady, and the example's generationJob cancel onStop.
The native decode step itself is one synchronous JNI call per
token, so cancellation lands between tokens, never mid-decode,
and there is no native abort/timeout in the bridge read. For
Jumi this is the same class of condition as LiteRT-LM/ORT:
a wrapper deadline plus abandonment-between-tokens must be
proven in the integration slice, and a single long decode
that cannot be interrupted is a no-go fact to re-check then.

### Tokenizer and chat-template source

At prepare(), the bridge calls
common_chat_templates_init(g_model, "") — no external
template file is passed at the JNI layer (second argument
empty). System/user prompts are then formatted only if
common_chat_templates_was_explicit(...) is true, via
common_chat_format_single with use_jinja=false, and tokenized
with common_tokenize(add_special/parse_special tied to that
same flag); chat history is kept in a native static vector.
As evidenced at the bridge layer, tokenizer and chat template
come from inside the GGUF (the native loader/templating
bodies were not read, so this is bridge-level evidence, not a
core proof). The Kotlin metadata reader cannot supply the
template (it skips tokenizer.chat_template by default), so a
later slice must record template/tokenizer facts from the
real GGUF artifact itself. Whether any future Jumi-1 GGUF
carries a usable chat template is artifact-dependent and
unproven — no such artifact exists yet.

### Sampler, grammar, tool-calling and network surfaces

In the bodies read there is no grammar API and no
tool-calling/tool-execution API at all: the bridge is
system/user/assistant text in, token text out, which is
exactly the shape Jumi's answer-only Proposal needs (the
model proposes text; typed plan, allowlist permission,
execution, verification and JSONL log stay downstream and
mandatory). Grep over the Kotlin/C++/Gradle/docs files read
found no socket, HTTP-client, telemetry or analytics tokens
(https occurrences are documentation links only); the library
AndroidManifest.xml is empty (no uses-permission merged from
the lib), LLAMA_OPENSSL=OFF and GGML_LLAMAFILE=OFF are set in
both documented routes, and the example app manifest declares
no INTERNET permission (it does set allowBackup=true and
extractNativeLibs=true, example-app choices a Jumi slice
should not inherit blindly). Honest limit: native core
(llama/ggml/common) bodies were not read, so network behavior
inside the compiled libraries is NOT proven here — the later
slice needs OFF build flags as evidenced plus a CI
merged-manifest check for zero INTERNET permission.

### License candidates in-repo (for a later notices slice only)

License files present at the pin (tree-evidenced; heads read
to identify each): root LICENSE MIT 1078B blob e7dca554 (the
llama.cpp/ggml text a later Appendix 2 entry needs);
licenses/LICENSE-jsonhpp MIT 1075B (nlohmann json);
vendor/cpp-httplib/LICENSE MIT 1075B (yhirose);
vendor/hash/sha256/LICENSE public domain (41B, Igor Pavlov);
vendor/hash/xxhash/LICENSE BSD-2-Clause 1389B;
vendor/hash/rotate-bits/LICENSE.md MIT 1088B;
vendor/wuffs/LICENSE MIT-or-Apache-2.0 11372B;
gguf-py/LICENSE MIT 1072B (Georgi Gerganov; Python tooling,
likely not compiled into the Android library); ui/* LICENSE
files (web UI, not compiled into the Android library). Which
of these subtrees actually compile/link into a Jumi Android
build depends on the root/ggml/common CMakeLists (not read);
a later integration slice must determine the actually-shipped
set from its own build and bundle those texts then. This
audit bundles nothing.

### Gate compatibility vs the Jumi slot contract

| Jumi slot need | llama.cpp Android route at pin |
| --- | --- |
| single GGUF file at filesDir/models/jumi-1.gguf | exact match: loadModel(path) -> llama_model_load_from_file(path); example copies into filesDir/models/ |
| manifest model_id/path/quant/backend | path fits today; quant maps to GGUF file_type (metadata reader pattern evidenced); backend labels (NNAPI/CoreML/DirectML/CPU) vs native CPU-backend-variant loading from nativeLibDir — mapping/expansion defined in the integration slice |
| loaded honesty (slice 17) | compatible shape: Jumi loaded = runner + valid manifest + file present; example loadModel does its own exists/isFile/canRead check and throws on load failure — integration must keep Jumi's no-runner => loaded=False semantics on top |
| answer-only Proposal -> typed plan -> permission -> execution -> verification -> JSONL | Flow<String> text out, no tool execution in bridge read; downstream Jumi gates unchanged and mandatory |
| bounded generation | predictLength (default 1024) + stop position; ctx 8192/batch 512/threads 2-4/temp 0.3 are example constants, one with the unclamped-ctx bug noted — later slice chooses and records its own bounds |
| cancellation/timeout | between-token Kotlin flag + Flow cancel only; no native timeout — wrapper deadline must be proven then |
| tokenizer/chat template | GGUF-internal at bridge level (common_chat_templates_init(model, ""), jinja off); artifact-dependent, unproven for a future Jumi-1 GGUF |
| grammar/tools/network | none in bridge read; LLAMA_OPENSSL=OFF, GGML_LLAMAFILE=OFF, empty library manifest — native core not proven, merged-manifest check required then |
| packaging | arm64-v8a (x86_64 emulator) NDK/CMake shared lib ai_chat + GGML_BACKEND_DL all-variants .so set; armeabi-v7a FATAL_ERROR as-is; APK delta vs lite baseline unmeasured; sherpa AAR coexistence unproven |

### Verdict: rank 1 confirmed, GO-WITH-CONDITIONS stands — now file-level evidenced

Relative to the current ranks — LiteRT-LM rank 2
GO-WITH-CONDITIONS for a .litertlm artifact only (slice-19
pin `61c2248d536c4f7519490df43dae367baf0c38ef`), ONNX Runtime
GenAI rank 3 GO-WITH-CONDITIONS ONNX-only (slice-20 pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`), MediaPipe NO-GO
(slice 18), sherpa-onnx NO-GO as runner — llama.cpp is
**confirmed rank 1 GO-WITH-CONDITIONS**, and this slice
upgrades its evidence from route-level (slice 16) to
file-level without changing the verdict. The GGUF-native
artifact match, the small Kotlin Flow surface, KleidiAI/OpenMP
arm64 CMake flags, OFF OpenSSL/llamafile defaults and the
absence of grammar/tool surfaces in the bridge all hold up
in the bodies read; the gaps are concrete and bounded
(between-token cancel only, example-constant generation
bounds with the unclamped-ctx wart, backend-DL variant
packaging at minSdk 33/SDK 36 vs Jumi minSdk 26/SDK 34,
armeabi-v7a unsupported, native core and shipped-license set
not proven). Conditions for any later explicit integration
slice (all required): (1) Pixel proof first, unchanged gate;
(2) a real Jumi-1 GGUF from Jumi-owned training/conversion
with recorded SHA-256/size/quant/tokenizer+chat-template/
license, evidenced to load on arm64; (3) exact pin re-checked
then (261cd49cda06bcecb74380acc9c6565a22fd0a79, the v1.1.1 tag
731c011799cf4944c5655e333ff055c5b6a29902, or a newer pin
recorded then — never floating master); (4) NDK/CMake CI
build for arm64-v8a with the armeabi-v7a full-flavor question
decided explicitly, backend-variant .so set counted, and the
APK delta measured against the lite baseline; (5) a minimal
text-only bridge only (grammar/tool/server surfaces unwired),
generation bounds chosen and recorded in-slice (context
clamped to trained size, threads, temperature, predictLength),
a timeout design proven (between-token cancel plus wrapper
deadline — if a single decode cannot be bounded then, that
is a no-go at that point); (6) manifest/backend mapping
defined in that slice (CPU-backend loading vs Jumi BACKENDS
labels) with slice-17 loaded semantics preserved (no runner
=> loaded=False); (7) THIRD_PARTY_NOTICES Appendix 2 gains
the llama.cpp MIT text plus the actually-shipped subtree
licenses determined from that build (candidates listed
above), root and bundled asset updated together, merged
manifest checked for zero INTERNET permission; (8) sherpa
ASR/KWS coexistence proven by build + tests + Pixel. Nothing
here changes the build: no llama.cpp dependency, native
library or model asset entered the Gradle, fetch or workflow
configuration, the frozen wire and slice-17 loaded semantics
are unchanged, and the slice-11 English exclusion and
`THIRD_PARTY_NOTICES.md` are untouched. Guarded by
`test_beast_slice21.py`. Not a device claim: no Pixel
install/screenshot/log exists for any of this; phone
operation remains unproven until Rizvi's Pixel step.

## Slice 22 — llama.cpp native-boundary + shipped-subtree audit (2026-12-14)

Audit only. Slice 21 confirmed the llama.cpp Android route at
file level for the bridge/example layer and left the native
boundary open: `include/llama.h`, the `common/` headers and
implementations behind the bridge, and the root/common/ggml
CMake lists that decide what the `ai_chat` target actually
compiles. This slice closes that gap at the same pin before any
later integration prep. No candidate is vendored or integrated,
nothing was downloaded beyond small text files, built or
converted, and no llama.cpp code, dependency or binary entered
this repo. The shipped Jumi slot is still honestly
empty (loaded=False, Kotlin installs no runner at
filesDir/models/jumi-1.gguf), loaded now requires the model
file to be present (slice 17), and still only smolagents 1.23.0
is actually reused as a library in Jumi.

### Pin and license, re-verified

Canonical repo verified via the GitHub API (not assumed):
ggml-org/llama.cpp, default branch master, SPDX MIT,
pushed_at 2026-12-13T19:49:33Z. Fresh HEAD at audit time is
`261cd49cda06bcecb74380acc9c6565a22fd0a79`
(2026-12-13T19:20:51Z) — exactly the slice-16/slice-21 pin,
delta none. LICENSE re-verified at that pin: blob
`e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes, MIT.
The audit pin chosen for this slice is explicitly
`261cd49cda06bcecb74380acc9c6565a22fd0a79`. A later integration
slice must re-check its exact pin then and never float master.
The recursive tree at the pin (5675 entries, not truncated)
was streamed via the API to locate the headers and CMake lists.

### Bodies read, and sampling honesty

Method: no clone; GitHub API/raw reads one file at a time into
own temp (/tmp/llama22), deleted after summarizing; nothing
beyond small text files was fetched. Read in full or in the
relevant sections: include/llama.h (model load, context params,
llama_process, sampler and chat-template declarations; relevant
sections and greps, not every one of its 1777 lines),
common/common.h, common/chat.h and common/sampling.h,
common/chat.cpp (common_chat_templates_init body and the legacy
apply path), common/sampling.cpp (common_sampler_init body),
examples/llama.android ai_chat.cpp sampler/template/process
lines, root CMakeLists.txt, the example CMakeLists.txt,
common/CMakeLists.txt, src/CMakeLists.txt, ggml/src/CMakeLists.txt
(ggml-base sources, backend-DL module rule, CPU backend variants),
ggml-cpu KleidiAI FetchContent block, vendor CMake files for
nlohmann/sheredom/cpp-httplib/hash/wuffs, tools/CMakeLists.txt
and tools/server/CMakeLists.txt, and tools/mtmd link lines.
Header heads read for nlohmann json.hpp (version 3.12.0, MIT),
sheredom subprocess.h (public-domain dedication) and miniaudio.h
(public domain or MIT-0 choice). Not read: ggml/llama native
core .cpp bodies beyond the headers, chat/sampling code and
CMake lists above, backend sources beyond their CMake,
KleidiAI sources or its license text, the full miniaudio body,
sha1 license, model files, and other examples/platforms. Native
behavior beyond what was read is NOT proven.

### Native boundary: llama.h (new vs slice 21)

Slice 21 found no timeout/abort surface in the example bridge.
At the llama.h level there IS one, and the distinction matters:
`llama_context_params` carries `ggml_abort_callback
abort_callback` plus `abort_callback_data`, with the header
comment "if it returns true, execution of llama_decode() will
be aborted; currently works only with CPU execution", and
`llama_set_abort_callback(ctx, callback, data)` is declared at
llama.h level. `ggml_abort_callback` is `bool (*)(void*)` in
ggml.h. This is header-level evidence only: whether it bounds a
single decode on the Android CPU backend in practice is not
proven by anything read, and the example bridge exposes no
timeout at all. A later Jumi slice must prove a Jumi-owned
timeout/abort design using this callback (or between-token
abandonment plus a wrapper deadline) — if a single decode
cannot be bounded then, that is a no-go at that point.

Decode API: `llama_decode` is DEPRECATED in favour of
`llama_process` with `LLAMA_PROCESS_TYPE_DECODE` (return 2 =
aborted, processed ubatches retained). The example bridge
already uses llama_process DECODE (its log strings still say
llama_decode); a Jumi bridge should follow the process API.
Grammar samplers also exist natively at llama.h level
(llama_sampler_init_grammar and
llama_sampler_init_grammar_lazy_patterns) even though the
example bridge exposes none — Jumi must leave grammar unwired,
exactly as slice 21 required; presence in the header is not
permission to use it.

### Sampler defaults correction (refines slice 21)

Slice 21 recorded that the bridge "sets only temp". That is
true at bridge-assignment level: ai_chat.cpp does
`sparams.temp = temp;` and returns `common_sampler_init(g_model,
sparams)`. But `common_params_sampling` in common/common.h
carries defaults top_k = 40, top_p = 0.95, min_p = 0.05,
temp = 0.80, penalty_last_n = 64 and a default sampler chain
(PENALTIES, DRY, TOP_N_SIGMA, TOP_K, TYPICAL_P, TOP_P, MIN_P,
XTC, TEMPERATURE), and common_sampler_init builds the chain
from that list. So the example's effective sampling is NOT
temperature-only — it silently inherits the full common
defaults with only temp overridden. A later Jumi slice must
set and record the FULL sampling parameters explicitly (seed,
top_k/top_p/min_p, penalties, chains) and never inherit them
silently. This correction strengthens slice-21 condition 5;
it does not change the verdict.

### Chat template: GGUF-internal implementation evidence

common_chat_templates_init(g_model, "") in the bridge passes
an empty override. Read in common/chat.cpp, the init body then
calls llama_model_chat_template(model, nullptr) for the
default template and llama_model_chat_template(model,
"tool_use") for the tool-use variant, sets
has_explicit_template when either is found in the GGUF, and
falls back to CHATML_TEMPLATE_SRC (CHATML) only when the model
carries no template. With use_jinja=false the bridge path goes
through common_chat_templates_apply_legacy, which calls
llama_chat_apply_template(src) — pre-defined templates only, no
jinja parser. So slice-21's bridge-level "GGUF-internal"
finding is now implementation-evidenced: the template source
comes from inside the GGUF artifact unless overridden. Whether
a future real Jumi-1 GGUF contains a usable chat template and
tokenizer is still artifact-dependent and unproven — no such
artifact exists yet. A later slice must evidence template and
tokenizer facts from the real GGUF itself (the Kotlin metadata
reader skips tokenizer.chat_template, slice 21).

### What the ai_chat build actually compiles (CMake graph)

Root CMakeLists.txt: LLAMA_STANDALONE is ON only for a
top-level build; LLAMA_BUILD_COMMON/TESTS/TOOLS/EXAMPLES/
SERVER/APP all default to LLAMA_STANDALONE. The example is a
separate top project that does add_subdirectory on the llama
source tree, so in that sub-build STANDALONE=OFF and
TOOLS/EXAMPLES/SERVER/APP/TESTS default OFF. The example
CMakeLists builds `ai_chat` SHARED from ai_chat.cpp only and
links llama + llama-common + android + log.

common/CMakeLists.txt is the shipped-subtree surprise:
llama-common's source list is unconditional and includes
arg.cpp, chat.cpp (plus parsers/sources.cmake: parsers.cpp and
24 specialized parser .cpp files), common.cpp, console.cpp,
download.cpp, fit.cpp, hf-cache.cpp, http.h, imatrix-loader.cpp,
json-schema-to-grammar.cpp, llguidance.cpp, log.cpp, peg-parser.cpp,
preset.cpp, sampling.cpp, speculative.cpp, subproc.cpp and the
jinja/*.cpp parser/runtime files — and it links vendor::nlohmann
and vendor::sheredom PUBLIC and cpp-httplib PRIVATE. So linking
llama-common as-is compiles HTTP-client code (cpp-httplib +
http.h), model-download code (download.cpp, hf-cache.cpp,
common/hf-cache) and CLI/server-adjacent surfaces into the
shipped library, far beyond a text-only bridge. The example
bridge never calls download/http, but the compiled-library
surface is present, and with BUILD_SHARED_LIBS=ON llama-common
is a shared library, so unreferenced-object dropping cannot be
assumed. A later slice must either build a trimmed common or
prove these surfaces unreachable from its bridge AND merge a
zero-INTERNET manifest — neither is proven here.

src/CMakeLists.txt: the llama library is LLAMA_CORE_SOURCES
(llama.cpp, llama-grammar.cpp, llama-sampler.cpp,
llama-vocab.cpp, kv-cache variants, models/*.cpp glob, unicode)
linking ggml PUBLIC, with no vendor links. ggml/src/CMakeLists.txt:
ggml-base sources are ggml.c, ggml.cpp, ggml-alloc.c,
ggml-backend.cpp, ggml-backend-meta.cpp, ggml-opt.cpp,
ggml-threading.cpp, ggml-quants.c and gguf.cpp; GGML_BACKEND_DL
without BUILD_SHARED_LIBS is a FATAL_ERROR, and with DL each
backend is a MODULE library loaded at runtime, not linked into
ggml. Only the CPU backend is evidenced default-ON
(GGML_CPU ON); the other ggml_add_backend lines (BLAS/CANN/CUDA/
HIP/METAL/Vulkan/etc.) are option-gated and their defaults were
not all read, so the non-CPU shipped set is not fully proven.
For Android ARM with GGML_CPU_ALL_VARIANTS=ON the CPU backend
defines 7 Android CPU backend variants:
android_armv8.0_1, android_armv8.2_1 (DOTPROD),
android_armv8.2_2 (+FP16_VECTOR), android_armv8.6_1
(+MATMUL_INT8), android_armv9.0_1 (+SVE2), android_armv9.2_1
(+SVE SME) and android_armv9.2_2 (+SVE2 SME) — seven backend
MODULE .so files on top of ggml-base/libllama/libllama-common
and the ai_chat-equivalent. A later slice must count the .so
files it ships and measure the APK delta against the lite
baseline; armeabi-v7a still hits the example CMake FATAL_ERROR
as-is (slice 21).

KleidiAI: when GGML_CPU_KLEIDIAI is ON (the arm64 example
route), ggml-cpu/CMakeLists.txt FetchContent-downloads KleidiAI
v1.32.0 source tarball from github.com/ARM-software/kleidiai
releases (URL_HASH MD5 05f1953428ffe8e8c7f585dc6d508887) at build
time and add_subdirectory's it EXCLUDE_FROM_ALL via the
ggml-cpu/kleidiai shim. KleidiAI is therefore a build-time
fetched subtree, not vendored source in this repo: its license
text was NOT read this slice and must be read and bundled from
the real later build (Appendix 2, condition (c) below).

Vendor narrowing: vendor/CMakeLists.txt always configures
hash, miniaudio, nlohmann, sheredom and wuffs subdirectories,
and cpp-httplib only under LLAMA_BUILD_COMMON. Of these, the
files read evidence nlohmann (INTERFACE header-only, MIT,
json.hpp 3.12.0), sheredom (INTERFACE header-only, public
domain) and cpp-httplib (STATIC, MIT) as linked into
llama-common. vendor::hash, vendor::wuffs and vendor::miniaudio
are linked only by tools/mtmd (target_link_libraries mtmd
PRIVATE vendor::hash vendor::miniaudio vendor::wuffs
vendor::sheredom) — and tools/ is OFF in the Android sub-build
(TOOLS defaults OFF; mtmd is unconditional only inside tools).
So hash (xxhash BSD-2-Clause 1389B, sha256 public-domain 41B,
rotate-bits MIT 1088B, plus sha1 whose license was not read),
wuffs (MIT-or-Apache-2.0 11372B) and miniaudio (public domain
or MIT-0 per its header) are configured-but-not-evidenced-linked
in the ai_chat route. gguf-py (MIT tooling) and ui/* licenses
are likewise not in the build graph read. Server: tools/server
(server-context STATIC from server-chat/task/queue/common/
decision/context/realtime/stream/tools/mcp/schema/slot-sched)
is added only under LLAMA_BUILD_SERVER, which defaults OFF in
the Android sub-build — server/tool-execution exclusion is
option-proven for the example route, while llama-common's own
chat/grammar/download/http surfaces remain the ones to exclude
or neutralize. The still-unproven remainder stands: the
actually-shipped subset must be determined from the real later
build (linker map / .so list). This audit bundles nothing.

Network/telemetry over the files actually read this slice
(llama.h, common headers, chat.h, sampling.h, ai_chat.cpp,
chat.cpp, sampling.cpp, common CMake): zero telemetry tokens
(telemetry/analytics/sentry/crashlytics/firebase grep clean).
Network-capable code IS compiled into llama-common per its
source list (http.h httplib::Client + socket use, download.cpp/
hf-cache.cpp, reuse_port/service_sock fields in common.h).
Phrase precisely: no telemetry tokens in files read; download/
http surfaces present in the compiled library; runtime
reachability from a Jumi text-only bridge not proven.

### Gate compatibility vs the Jumi slot contract

| Jumi slot need | llama.cpp native boundary at pin |
| --- | --- |
| single GGUF file at filesDir/models/jumi-1.gguf | unchanged exact match (slice 21): llama_model_load_from_file(path) |
| manifest model_id/path/quant/backend | unchanged: quant/tokenizer/template facts must come from the real GGUF; backend-variant loading vs Jumi BACKENDS labels defined in the integration slice |
| loaded honesty (slice 17) | compatible: Jumi loaded = runner + valid manifest + file present; example load checks preserved on top, never instead |
| answer-only Proposal -> typed plan -> permission -> execution -> verification -> JSONL | unchanged: text out only; grammar samplers exist in llama.h/common but must stay unwired; downstream Jumi gates mandatory |
| bounded generation | example ctx bug carried forward: init_context logs enforcing trained ctx but assigns unclamped n_ctx — Jumi imposes its own clamped recorded bounds, never copies it; sampler defaults must be set explicitly (correction above) |
| cancellation/timeout | NEW header evidence: ggml_abort_callback (CPU-only comment) + llama_set_abort_callback exist at llama.h level, but bridge exposes no timeout and single-decode bounding on Android CPU is unproven — must be proven in the later slice else no-go |
| tokenizer/chat template | now implementation-evidenced GGUF-internal: llama_model_chat_template(nullptr/"tool_use") in common init, CHATML fallback, legacy non-jinja apply; real Jumi-1 GGUF template existence still unproven |
| grammar/tools/network | grammar present in llama.h/common (unwire it); server OFF by option; llama-common compiles download.cpp/hf-cache.cpp/http.h + cpp-httplib — trim or prove unreachable + zero-INTERNET merged manifest required |
| packaging | ai_chat links llama+llama-common only; BACKEND_DL = 7 Android armv CPU variant MODULEs evidenced; KleidiAI v1.32.0 fetched at build time (license unread); armeabi-v7a FATAL_ERROR as-is; APK delta vs lite baseline unmeasured; sherpa coexistence unproven |

### Verdict: rank 1 confirmed, GO-WITH-CONDITIONS stands — native boundary now evidenced

Relative to the current ranks — LiteRT-LM rank 2
GO-WITH-CONDITIONS for a .litertlm artifact only (slice-19
pin `61c2248d536c4f7519490df43dae367baf0c38ef`), ONNX Runtime
GenAI rank 3 GO-WITH-CONDITIONS ONNX-only (slice-20 pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`), MediaPipe NO-GO
(slice 18), sherpa-onnx NO-GO as runner — llama.cpp is
**rank 1 confirmed GO-WITH-CONDITIONS**, and this slice
upgrades its evidence from the bridge/example layer (slice 21)
to the native boundary (llama.h, common implementations, CMake
build graph) without changing the verdict. The slice-21 gaps
narrow but none closes outright: an abort callback exists in
the header (CPU-only, unproven on Android), the sampler chain
is now fully understood (and the bridge-defaults inheritance
it hides), the chat template is implementation-proven to come
from the GGUF, and the shipped-subtree question is narrowed
by CMake evidence (nlohmann/sheredom/cpp-httplib linked into
llama-common; hash/wuffs/miniaudio only via mtmd under tools
OFF; KleidiAI fetched at build time) while the compiled
download/http surface in llama-common becomes a concrete new
condition. Updated conditions for any later explicit
integration slice (all required): (1) Pixel proof first,
unchanged gate; (2) a real Jumi-1 GGUF from Jumi-owned
training/conversion with recorded SHA-256/size/quant/
tokenizer+chat-template/license, evidenced to load on arm64;
(3) exact pin re-checked then (never floating master);
(4) CI arm64-v8a NDK/CMake build with the armeabi-v7a
full-flavor question decided explicitly, the backend .so
set counted (7 Android armv variant MODULEs evidenced) and
the APK delta measured against the lite baseline;
(5) a minimal text-only bridge only — grammar/tool/server
surfaces unwired, llama-common download/http surfaces trimmed
or proven unreachable with a zero-INTERNET merged-manifest
check, generation bounds chosen and recorded in-slice
(context clamped to trained size — never the example's
unclamped assignment — threads, FULL sampling parameters set
explicitly, never silently inherited common defaults,
predictLength); (a) TIMEOUT/ABORT: a timeout design must be
proven in that slice using the llama.h ggml_abort_callback /
llama_set_abort_callback surface (CPU-only per its comment) or
between-token abandonment plus wrapper deadline — if a single
decode cannot be bounded then, that is a no-go at that point;
(b) CHAT TEMPLATE: a usable chat template and tokenizer must
be evidenced inside the real Jumi-1 GGUF artifact itself
(llama_model_chat_template path), not assumed;
(c) APPENDIX 2: THIRD_PARTY_NOTICES gains the llama.cpp MIT
text plus the actually-shipped subtree licenses determined
from that build — CMake-evidenced candidates (nlohmann MIT,
sheredom public domain, cpp-httplib MIT, root MIT) plus the
build-time-fetched KleidiAI v1.32.0 license read from that
build, with hash/wuffs/miniaudio included only if the real
build links them; (6) manifest/backend mapping defined in
that slice with slice-17 loaded semantics preserved (no
runner => loaded=False); (7) sherpa ASR/KWS coexistence
proven by build + tests + Pixel. Nothing here changes the
build: no llama.cpp dependency, native library or model asset
entered the Gradle, fetch or workflow configuration, the
frozen wire and slice-17 loaded semantics are unchanged, and
the slice-11 English exclusion and `THIRD_PARTY_NOTICES.md`
are untouched. Guarded by `test_beast_slice22.py`. Not a
device claim: no Pixel install/screenshot/log exists for any
of this; phone operation remains unproven until Rizvi's Pixel
step.

## Slice 23 — KleidiAI license/provenance + llama-common download/http trim-surface audit (2026-12-14)

Audit only. Slice 22 confirmed llama.cpp rank 1 at
ggml-org/llama.cpp pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` at native-boundary level
and left two of its conditions open: (c) the build-time-fetched
KleidiAI v1.32.0 license was NOT read (only the FetchContent
evidence: version tag and MD5), and llama-common compiles
download.cpp/hf-cache.cpp/http.h with cpp-httplib PRIVATE, so a
Jumi text-only bridge must trim that surface or prove it
unreachable. This slice closes both gaps at the same pin with
file-level evidence, before any later integration prep. No
candidate is vendored or integrated, nothing was downloaded
beyond small text files, no candidate code was built or cloned,
and the KleidiAI release tarball itself was NOT downloaded.
The shipped Jumi slot is still honestly empty (loaded=False,
Kotlin installs no runner at filesDir/models/jumi-1.gguf),
loaded now requires the model file to be present (slice 17),
and still only smolagents 1.23.0 is actually reused as a
library in Jumi.

### Pin and license, re-verified

Canonical repo verified via the GitHub API (not assumed):
ggml-org/llama.cpp, default branch master, SPDX MIT,
pushed_at 2026-12-13T19:49:33Z. Fresh HEAD at audit time is
`261cd49cda06bcecb74380acc9c6565a22fd0a79`
(2026-12-13T19:20:51Z) — exactly the slice-16/slice-21/
slice-22 pin, delta none. LICENSE re-verified at that pin:
blob `e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes,
MIT. The audit pin chosen for this slice is explicitly
`261cd49cda06bcecb74380acc9c6565a22fd0a79`. A later integration
slice must re-check its exact pin then and never float master.
The recursive tree at the pin (5675 entries, not truncated)
was streamed via the API to locate the headers and CMake lists.
Baseline grep before wiring: zero llama.cpp/KleidiAI tokens
(llama.cpp, llama_cpp, ggml, ai_chat, com.arm.aichat,
InferenceEngine, llama.android, KLEIDIAI, GGML_, KleidiAI,
kleidiai, litertlm, onnxruntime-genai) in the Gradle, fetch,
workflow or runtime executable surfaces; those tokens appear
only in the audit docs and guard tests.

### Bodies read, and sampling honesty

Method: no clone; GitHub API/raw reads one file at a time into
own temp (/tmp/llama23), deleted after summarizing; nothing
beyond small text files was fetched, and the KleidiAI tarball
was not downloaded. Read: ggml/src/ggml-cpu/CMakeLists.txt
KleidiAI FetchContent block (lines 630-715) plus the ggml
CMake option context (ggml/CMakeLists.txt, GGML_CPU_KLEIDIAI
option), the Android example lib CMakeLists.txt ABI block and
root CMakeLists.txt STANDALONE option gating (relevant
sections), common/CMakeLists.txt in full (195 lines),
common/download.h in full (170 lines), common/download.cpp
structure-grepped plus head read (1257 lines, NOT read
line-by-line), common/hf-cache.h in full (45 lines),
common/hf-cache.cpp function grep plus spot reads (524 lines),
common/http.h lines 1-80 and 180-360 (352 lines total),
the ai_chat.cpp text-generate path (re-fetched, grep plus
includes), and grep-only evidence over common.cpp (2535
lines), chat.cpp (2245 lines), sampling.cpp (1099 lines),
arg.cpp (4910 lines) and preset.cpp. Caller reachability was
also checked with GitHub code search at the pin for each
download symbol. For KleidiAI: both LICENSES/ texts fetched
in full (small files), the README license section, and
sampled source/build headers (kai/kai_common.h head, KleidiAI
CMakeLists.txt head, CMakePresets.json.license). Not read:
the KleidiAI release tarball or its source bodies beyond the
sampled heads, any per-file SPDX sweep of KleidiAI, download.cpp
line-by-line, arg.cpp/common.cpp/chat.cpp/sampling.cpp/
preset.cpp line-by-line, ggml/llama native core bodies,
file-lock.cpp's dependency direction (whether only download
uses it is NOT verified), model files, and the .license
sidecar files beyond listing them. Native/server behavior
beyond what was read is NOT proven, and reachability is not
claimed beyond the files actually read or searched.

### Part A — KleidiAI: FetchContent block, provenance, license

Block (ggml/src/ggml-cpu/CMakeLists.txt, lines 630-715): the
whole block triggers only when GGML_CPU_KLEIDIAI is ON and
requires CMake >= 3.16 (FATAL_ERROR otherwise). The AArch64
gate admits GGML_SYSTEM_ARCH STREQUAL "ARM" with APPLE,
WIN32, or CMAKE_SYSTEM_NAME Linux/Android/OHOS, and a
processor/arch of aarch64/arm64/ARM64/arm64-v8a (including
CMAKE_ANDROID_ARCH_ABI arm64-v8a); anything else is a
FATAL_ERROR, so on the Android arm64-v8a route the block runs
and fetches. Exact version: set(KLEIDIAI_COMMIT_TAG "v1.32.0").
Exact URL: https://github.com/ARM-software/kleidiai/releases/download/v1.32.0/kleidiai-v1.32.0-src.tar.gz
(constructed in CMake as
https://github.com/ARM-software/kleidiai/releases/download/${KLEIDIAI_COMMIT_TAG}/kleidiai-${KLEIDIAI_COMMIT_TAG}-src.tar.gz).
Expected hash: MD5 05f1953428ffe8e8c7f585dc6d508887 passed as
URL_HASH MD5= to FetchContent, with DOWNLOAD_EXTRACT_TIMESTAMP
NEW appended on CMake >= 3.24. The block forces
KLEIDIAI_BUILD_TESTS OFF and KLEIDIAI_BUILD_BENCHMARK OFF,
declares the fetch (FetchContent_Declare(kleidiai ...)),
builds a ggml-cpu/kleidiai wrapper target (kleidiai-wrapper,
EXCLUDE_FROM_ALL, FATAL_ERROR if the kleidiai target is not
created, POSITION_INDEPENDENT_CODE ON), links kleidiai
PRIVATE into each GGML_CPU_NAME backend variant, defines
GGML_USE_CPU_KLEIDIAI, and appends the wrapper sources to
every GGML_CPU_NAME backend built with the option ON.
Defaults and fallback: the ggml option itself is
`option(GGML_CPU_KLEIDIAI ... OFF)` (ggml/CMakeLists.txt
line 153), so GGML_CPU_KLEIDIAI OFF is the standard upstream
default and skips the whole block including the build-time
network fetch; the Android example flips it ON only for
ANDROID_ABI arm64-v8a (OFF for x86_64, FATAL_ERROR otherwise)
and exports GGML_CPU_KLEIDIAI=$<BOOL:${GGML_CPU_KLEIDIAI}> as a compile definition. The
performance cost of the OFF fallback is unproven by
anything read here — say so plainly.
Canonical upstream, resolved from the CMake URL evidence
itself (not guessed): ARM-software/kleidiai on GitHub, whose
repository description states it is a read-only mirror of
https://gitlab.arm.com/kleidi/kleidiai — so the provenance
chain is llama.cpp CMake URL -> GitHub release asset ->
mirror of the GitLab upstream. Default branch main, pushed
2026-12-13T09:27:49Z; GitHub reports no root LICENSE (SPDX
null). Tag refs/tags/v1.32.0 object
`7b7359975b54e5beb1d8f388bb5dd178f87a6a8e` (an annotated tag
whose target is a further tag object, message "v1.32.0
release"). License files at that tag: there is NO top-level
LICENSE; instead a LICENSES/ directory with exactly two
files — LICENSES/Apache-2.0.txt (10280 bytes, git blob
`137069b823873b8bcf42979bcf8e9371052d26a2`, sha256 of the
fetched raw `074e6e32c86a4c0ef8b3ed25b721ca23aca83df277cd88106ef7177c354615ff`,
the full canonical Apache-2.0 text) and
LICENSES/BSD-3-Clause.txt (1460 bytes, git blob
`ea890afbc70c94011b765722a95e2c8c7d4f1233`, sha256
`5a93d5831e1297ab10fe643e1a631e83be392896da14ee2951285a79012df69d`;
NOTE the fetched BSD text is an un-filled template starting
"Copyright (c) <year> <owner>." — the placeholder is still in
the text). The README license section states "KleidiAI is
distributed under the software licenses in LICENSES
directory" and the README header SPDX is Apache-2.0.
Sampled heads are SPDX Apache-2.0: kai/kai_common.h
("Copyright 2024-2026 Arm Limited and/or its affiliates") and
KleidiAI's own CMakeLists.txt (project VERSION 1.32.0, SPDX
Apache-2.0, but its header also carries "Copyright 2026
Fujitsu Limited" and "Copyright 2026 Meta Platforms, Inc.
and affiliates." lines — multi-holder), plus
CMakePresets.json.license (SPDX Apache-2.0). The tree also
carries .license sidecar files (docs/*.png.license,
third_party benchmark/googletest .zip.license files) that
were only listed, not all read. Honest limit: which shipped
files, if any, are under BSD-3-Clause versus Apache-2.0 was
NOT determined in this slice (heads sampled only, no tarball
downloaded, no full tree read), and the un-filled BSD
template cannot be bundled as-is for any specific file. The
Apache-2.0 text as read permits redistribution with notice
retention. Conditions for the later slice: Appendix 2 must
capture KleidiAI from the real later build — both LICENSES
texts as shipped in that build tarball plus their per-file
SPDX as actually shipped, with the BSD template caveat
resolved from the shipped files, never claimed resolved
here; the build-time network fetch must be decided
explicitly (CI fetches the GitHub release tarball at
configure time when KleidiAI is ON, which breaks offline and
reproducible builds unless the tarball is vendored or cached
with the MD5 05f1953428ffe8e8c7f585dc6d508887 verified — the
FetchContent URL_HASH MD5 is the integrity gate evidenced);
and the GGML_CPU_KLEIDIAI OFF fallback (the ggml default)
skips fetch and link entirely at an unproven performance
cost.

### Part B — llama-common download/http trim surface

common/CMakeLists.txt builds the llama-common target from an
UNCONDITIONAL source list that includes download.cpp,
hf-cache.cpp, http.h (header-only, still in the list),
arg.cpp, preset.cpp, subproc.cpp, file-lock.cpp, the jinja/
sources, 24 specialized chat parsers, chat.cpp, sampling.cpp
and common.cpp. It links vendor::nlohmann and
vendor::sheredom PUBLIC, llama-common-base PUBLIC, cpp-httplib
PRIVATE, and llama plus Threads::Threads PUBLIC, at
cxx_std_17; with BUILD_SHARED_LIBS it sets PIC and
WINDOWS_EXPORT_ALL_SYMBOLS ON (with a "TODO: make fine-grained
exports" comment). No CMake option in that file removes
download.cpp/hf-cache.cpp/http.h. An optional LLAMA_LLGUIDANCE
block would ExternalProject git-clone guidance-ai/llguidance
and cargo-build it — another build-time network surface,
evidenced OFF in the Android example route in slices 21-22
and to be re-checked in any later slice.
What the trimmed files actually implement (download.h in
full, download.cpp structure): a complete remote-model
downloader — common_remote_params (headers, timeout where
0 means no timeout, max_size, a per-hop resolve_host callback
that can throw to refuse), common_remote_get_content
returning http_code plus raw body, common_download_file_single
with etag sidecar files, common_download_run_tasks with
callbacks and lock files, common_download_get_hf_plan
(planning a Hugging Face download including mmproj/mtp/
eagle3/dflash/dspark/preset sidecars, find_best_model/
find_best_sibling over HF file lists),
common_download_resolve_path (HF repo:tag to a local cached
path, no network), common_download_get_all_parts (multi-part
GGUF), common_list_cached_models, common_download_remove,
and common_docker_resolve_model (Docker registry: an
auth.docker.io token fetch, then registry-1.docker.io
manifest and blob pulls). It is implemented over an
httplib::Client; common_download_opts defaults offline=false
with bearer_token and every sidecar boolean false, and the
callback interface's is_cancelled() defaults false. This is
real, unconditional-compiled network download code, not stubs.
hf-cache (hf-cache.h in full, hf-cache.cpp grep plus spots):
the hf_cache namespace get_repo_files(repo_id, token) hits
the Hugging Face API (api/models/<repo>/refs, then
/tree/<commit>?recursive=true, building resolve URLs),
get_cached_files reads the local HF hub cache
(~/.cache/huggingface/hub or $XDG_CACHE_HOME/huggingface/hub),
get_lock_path places .locks beside the cache (shared with
the hf CLI), and finalize_file takes that lock (throwing if
it cannot) before snapshot link/move/copy. So hf-cache both
talks to huggingface.co when asked and manages a
host-filesystem cache layout — neither belongs in a Jumi
text-only bridge.

http.h (lines 1-80 and 180-360 read): a header-only common
HTTP layer over cpp-httplib — common_http_parse_url
(http/https only, user:password basic auth in the URL,
bracketed IPv6), common_http_format_host,
common_http_resolve_location (redirects),
common_http_is_loopback, common_http_proxy_bypass (NO_PROXY
matching, "*" bypasses all), and common_http_client(url)
returning an httplib::Client. That client throws for https
unless CPPHTTPLIB_OPENSSL_SUPPORT is defined (its error text
demands -DLLAMA_BUILD_BORINGSSL=ON, -DLLAMA_BUILD_LIBRESSL=ON
or -DLLAMA_OPENSSL=ON) — the Android example route sets
LLAMA_OPENSSL=OFF (slice 21), so https throws at runtime
there, but the plain-http Client code still compiles. It
sets follow-location on, takes basic auth from the URL,
honors HTTP_PROXY/HTTPS_PROXY environment variables (upper
and lower case) with loopback and NO_PROXY bypass plus proxy
basic auth, logs and ignores a malformed proxy URL without
logging the URL itself, masks credentials in
common_http_show_masked_url, and binds port 0 in
common_http_get_free_port. Zero telemetry tokens were found
in the files read; this is nevertheless an active HTTP
client with proxy-environment honoring, so a Jumi bridge must
trim it or prove it unreachable.
Callers and reachability (bounded to files read plus GitHub
code search at the pin): ai_chat.cpp (re-fetched this slice)
has ZERO download/http/hf/httplib/socket tokens and includes
only sampling.h, logging.h, chat.h, common.h and llama.h
besides android/log and jni; its load path is the slice-21
direct file path. common.cpp (grep) has ZERO "download"
tokens and common_model_load goes to
llama_model_load_from_file / _from_splits directly. chat.cpp
and sampling.cpp (grep) carry zero download and zero http.h/
httplib tokens. Code search at the pin:
common_download_file_single appears only in
common/download.h/.cpp definitions; common_remote_get_content
in download.h/.cpp plus tools/server/server-common.cpp and
tests/test-arg-parser.cpp; get_repo_files in hf-cache.h/.cpp
plus download.cpp; common_download_resolve_path in download.*
plus tools/server/server-models.cpp; common_download_run_tasks
in download.* plus common/arg.cpp; common_docker_resolve_model
in download.* plus common/arg.cpp; common_download_get_hf_plan
in download.* plus common/arg.cpp,
tools/server/server-models.cpp and tests; and
common_list_cached_models in download.* plus
common/preset.cpp cached-model listing, common/arg.cpp and
tests. arg.cpp (grep) includes "download.h" (line 6); its
common_models_handler_apply (line 477) builds download tasks
from HF plans/URL parts and calls common_download_run_tasks
(line 728), with download_opts_for_url at line 420.
Conclusion, bounded exactly that way: the ai_chat
text-generate path evidenced in slices 21-22 does NOT reach
download/http/hf code in the files read or searched; the only
in-common callers found are arg.cpp (CLI model
resolution/download) and preset.cpp (cached-model listing),
plus the server tools, which are OFF by default in the
example sub-build (LLAMA_BUILD_SERVER, root CMakeLists.txt).
BUT download.cpp/hf-cache.cpp/http.h are still COMPILED into
llama-common unconditionally and linked with cpp-httplib
PRIVATE under BUILD_SHARED_LIBS=ON — compiled-in is not
reachable, and slice 22 already warned against assuming
dead-code dropping. Reachability beyond the files read or
searched is NOT proven.

Trim list for the later Jumi text-only bridge: exclude or
stub download.cpp, hf-cache.cpp and http.h; check
file-lock.cpp (whether only download uses it is NOT verified
— verify before trimming it); remove or stub the arg.cpp
models-handler/download sections (or exclude arg.cpp if the
bridge carries its own params) and the preset.cpp
cached-listing call; decide parsers/jinja/subproc.cpp from
what the minimal bridge actually needs (the legacy template
path needs chat.cpp, while use_jinja=false leaves jinja/
compiled but unused — decide then, from the real build); and
then prove in that build: zero remaining download/http/hf
symbols (nm/readelf on the built .so), zero INTERNET
permission in the merged manifest, and cpp-httplib no longer
linked. Options that already evidence exclusion: root
CMakeLists.txt LLAMA_STANDALONE gating makes
LLAMA_BUILD_TOOLS / LLAMA_BUILD_EXAMPLES / LLAMA_BUILD_SERVER
/ LLAMA_BUILD_APP default OFF in the example sub-build, and
LLAMA_OPENSSL=OFF makes https throw at runtime — but plain
http compiles, so that option alone is not sufficient.

### Carried slice-21/22 findings and the Jumi contract

Carried forward unchanged: the slice-21 ctx-clamp bridge bug
(example init_context logs enforcing trained ctx but assigns
unclamped n_ctx — Jumi imposes its own clamped recorded
bounds, never that bug); no timeout API in the example
bridge, with cancel working only between tokens; the
slice-22 llama.h ggml_abort_callback / llama_set_abort_callback
surface is header-level, "currently works only with CPU
execution", and not exposed by the example bridge (condition
(a) unchanged); the slice-22 sampler correction (ai_chat.cpp
assigns sparams.temp = temp only, but common defaults
top_k = 40, top_p = 0.95, min_p = 0.05, temp = 0.80 plus
penalty_last_n=64 and the full default chain are silently
inherited via common_sampler_init — a later slice sets and
records the FULL sampling parameters explicitly); chat
template is GGUF-internal at bridge level
(common_chat_templates_init(g_model, "") ->
llama_model_chat_template, CHATML fallback, use_jinja=false
legacy apply path) with the real Jumi-1 GGUF artifact still
unproven (condition (b) unchanged); grammar samplers exist
natively (llama_sampler_init_grammar) and must stay unwired;
7 Android CPU backend variants were evidenced in slice 22
(android_armv8.0_1 through android_armv9.2_2); and zero
telemetry tokens were found in the files read so far, with
native behavior NOT proven. Against the Jumi slot contract
(text-only runner -> answer-only Proposal -> typed plan ->
allowlisted permission -> local execution -> postcondition
verification -> JSONL log; GGUF path
filesDir/models/jumi-1.gguf; manifest fields
model_id/path/quant/backend; slice-17 loaded semantics:
runner + valid manifest + model file present), every
download/http/HF/Docker surface above and the KleidiAI
build-time fetch sit outside the contract and are trim/off
conditions, not features to carry over.

### Updated conditions and verdict

Rankings are unchanged by this slice: llama.cpp remains rank 1
GO-WITH-CONDITIONS at pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (fresh HEAD exactly
that pin this slice, delta none), LiteRT-LM remains rank 2 for
a .litertlm artifact only (slice-19 pin
`61c2248d536c4f7519490df43dae367baf0c38ef`), ONNX Runtime GenAI
remains rank 3 for an ONNX artifact only (slice-20 pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`), and MediaPipe and
sherpa-onnx remain NO-GO as the Jumi-1 runner. Updated
llama.cpp conditions for a later explicit integration slice:
(1) Pixel proof first; (2) a real Jumi-1 GGUF with recorded
SHA-256/size/quant/tokenizer+chat-template/license and an
evidenced arm64 load; (3) the exact pin re-checked then,
never floating master; (4) a CI arm64-v8a NDK/CMake build with
the armeabi-v7a question explicit, the backend-DL variant .so
set counted, and the APK delta measured against the lite
baseline; (5) a minimal text-only bridge with
grammar/tool/server unwired, recorded clamped bounds (never
the example unclamped ctx), FULL sampling parameters set
explicitly (never silently inherited common defaults), and
the llama-common trim list above executed with symbol-level
proof (no download/http/hf symbols, zero INTERNET in the
merged manifest, cpp-httplib unlinked); (a) TIMEOUT/ABORT:
a timeout design must be proven in that slice using the
llama.h ggml_abort_callback / llama_set_abort_callback
surface (CPU-only per its comment) or between-token
abandonment plus a wrapper deadline — if a single decode
cannot be bounded then, that is a no-go at that point;
(b) CHAT TEMPLATE: a usable chat template and tokenizer
must be evidenced inside the real Jumi-1 GGUF artifact itself
(llama_model_chat_template path), not assumed;
(c) APPENDIX 2: THIRD_PARTY_NOTICES gains the llama.cpp MIT
text plus the actually-shipped subtree licenses determined
from that build — including KleidiAI from that build: both
LICENSES texts (Apache-2.0.txt and BSD-3-Clause.txt) as
shipped in the fetched tarball with per-file SPDX, the BSD
un-filled template caveat resolved from the shipped files,
the FetchContent MD5 05f1953428ffe8e8c7f585dc6d508887 verified
at fetch time (or the tarball vendored/cached, or
GGML_CPU_KLEIDIAI OFF recorded with its unproven performance
cost) — plus nlohmann/sheredom/cpp-httplib only if the real
trimmed build still ships them; (6) manifest/backend mapping
defined in that slice with slice-17 loaded semantics
preserved (no runner => loaded=False); (7) sherpa ASR/KWS
coexistence proven by build + tests + Pixel. Nothing here
changes the build: no llama.cpp/KleidiAI dependency, native
library or model asset entered the Gradle, fetch or workflow
configuration, the frozen wire and slice-17 loaded semantics
are unchanged, the slice-11 English exclusion and
`THIRD_PARTY_NOTICES.md` are untouched, and the KleidiAI
tarball was not downloaded. Guarded by
`test_beast_slice23.py`. Not a device claim: no Pixel
install/screenshot/log exists for any of this; phone
operation remains unproven until Rizvi's Pixel step.

## Slice 24 — ggml abort-callback implementation + file-lock direction audit (2026-12-14)

Audit only. Slice 22 found the ggml abort surface at header
level only (`llama_context_params` ggml_abort_callback +
`llama_set_abort_callback`, comment "currently works only with
CPU execution", not exposed by the example bridge), and
slice 21 found the bridge itself has no timeout API, cancel
only between tokens, native decode synchronous per token.
Slice 23 put download.cpp/hf-cache.cpp/http.h on the trim
list and left file-lock.cpp's direction explicitly NOT
verified. This slice traces the abort callback through the
implementation bodies that actually consume it at the same
pin, and resolves the file-lock direction from its callers,
before any later integration prep. No candidate is vendored
or integrated, nothing was downloaded beyond small text
files, no candidate code was built or cloned, and no runner
or weights were added. The shipped Jumi slot is still
honestly empty (loaded=False, Kotlin installs no runner at
filesDir/models/jumi-1.gguf), loaded now requires the model
file to be present (slice 17), and still only smolagents
1.23.0 is actually reused as a library in Jumi.

### Pin and license, re-verified

Canonical repo verified via the GitHub API (not assumed):
ggml-org/llama.cpp, default branch master, SPDX MIT,
pushed_at 2026-12-13T19:49:33Z. Fresh HEAD at audit time is
`261cd49cda06bcecb74380acc9c6565a22fd0a79`
(2026-12-13T19:20:51Z) — exactly the slice-16/slice-21/
slice-22/slice-23 pin, delta none. LICENSE re-verified at
that pin: blob `e7dca554bcb802f98408383a864404e3aa4eacca`,
1078 bytes, MIT. The audit pin chosen for this slice is
explicitly `261cd49cda06bcecb74380acc9c6565a22fd0a79`. A
later integration slice must re-check its exact pin then
and never float master. Baseline grep before wiring: zero
llama.cpp tokens (llama.cpp, llama_cpp, ggml, ai_chat,
com.arm.aichat, InferenceEngine, llama.android, KLEIDIAI,
KleidiAI, kleidiai, GGML_, abort_callback, file-lock,
common_file_lock) in the Gradle, fetch, workflow or runtime
executable surfaces; those tokens appear only in the audit
docs and guard tests.

### Bodies read, and sampling honesty

Method: no clone; GitHub API/raw reads one file at a time
into own temp (/tmp/llama24), deleted after summarizing;
nothing beyond small text files was fetched. Read (full
files, relevant sections, or greps as stated):
include/llama.h abort/process sections (1777 lines total;
llama_context_params abort fields, deprecated
llama_decode/llama_encode vs llama_process,
llama_set_abort_callback declaration), ggml/include/ggml.h
abort typedefs and ggml_status (relevant sections),
ggml/include/ggml-backend.h abort typedef,
ggml/include/ggml-cpu.h struct ggml_cplan and the CPU
setter declaration, src/llama-context.h abort fields,
src/llama-context.cpp set_abort_callback body, the
constructor's initial llama_set_abort_callback call,
process_ubatch, the decode abort return path and
graph_compute (relevant sections of 5292 lines),
ggml/src/ggml-backend.cpp sched compute-splits bodies plus
a full-file grep showing ZERO abort_callback tokens (3194
lines), ggml/src/ggml-cpu/ggml-cpu.cpp CPU setter, cplan
snapshot copies and the proc-address registration
(relevant sections of 815 lines),
ggml/src/ggml-cpu/ggml-cpu.c ggml_graph_compute_thread
polling loop, the ggml_threadpool abort field and
ggml_graph_compute dispatch (relevant sections of 4100
lines), ggml/src/ggml.c fatal ggml_abort body only
(lines 246-278) plus grep, common/file-lock.h and
common/file-lock.cpp in full (36 and 179 lines),
common/download.cpp and common/hf-cache.cpp caller
contexts plus greps, tools/server/server-service.cpp/.h
caller contexts plus greps, common/CMakeLists.txt
file-lock lines, and examples/llama.android/lib/src/main/
cpp/ai_chat.cpp by grep (565 lines; correct path — the
short examples/llama.android/ai_chat.cpp path does not
exist at this pin). Caller reachability was also checked
with GitHub code search at the pin. Not read: ggml-alloc.c
bodies, any ggml-threading.cpp, per-op CPU kernel bodies,
Vulkan/Metal/SYCL backend bodies (Metal abort hits are
code-search path listings only, bodies NOT read),
ggml.c beyond the fatal-abort body and grep, the quantize
abort path, server bodies beyond the caller contexts
above, model graph-build internals, and model files.
Native behavior beyond what was read is NOT proven, and
Android CPU device behavior is NOT proven by anything
here.

### Part A — abort callback: storage, polling, return path

Two different things are both called "abort callback" and
must not be conflated. (1) The Jumi-relevant mechanism:
`ggml_abort_callback` is `typedef bool (*)(void * data)`
(ggml/include/ggml.h line 560; its typedef comment says
"called before ggml computation" — the implementation
below polls more often than that comment suggests).
(2) The fatal mechanism: `ggml_abort_callback_t`
(`void (*)(const char *)`), `ggml_set_abort_callback` and
`GGML_ABORT`/`ggml_abort` in ggml/src/ggml.c lines
246-275 format a message, run the fatal callback or print
a backtrace, then call abort(). That is a crash path, not
a timeout mechanism, and no Jumi design may use it as one.

Storage and propagation, traced end to end:
llama_context_params carries abort_callback +
abort_callback_data (include/llama.h lines 413-416, comment
"if it returns true, execution of llama_decode() will be
aborted; currently works only with CPU execution"). The
llama context constructor installs them via
llama_set_abort_callback(this, params.abort_callback,
params.abort_callback_data) (src/llama-context.cpp line
547). llama_context::set_abort_callback (lines 1444-1456)
plain-stores both fields on the context, then for every
backend looks up the "ggml_backend_set_abort_callback"
proc address on the backend registration and calls it if
present — a silent no-op for backends that do not export
it. The public llama_set_abort_callback (llama.h line
1139; src/llama-context.cpp lines 4762-4763) is exactly
that method. The CPU backend's setter
ggml_backend_cpu_set_abort_callback
(ggml/src/ggml-cpu/ggml-cpu.cpp lines 272-278, registered
for the proc name at lines 763-764) plain-stores both
fields into the CPU backend context. At graph compute
time the CPU backend snapshots those two fields into the
ggml_cplan it builds for the call (ggml-cpu.cpp lines
186-187 in ggml_backend_cpu_graph_compute; lines 146-147
in the plan-create path); struct ggml_cplan itself is
ggml/include/ggml-cpu.h lines 12-24. The scheduler in
ggml/src/ggml-backend.cpp carries NO abort field and
performs NO abort check (full-file grep: ZERO
abort_callback tokens); ggml_backend_set_abort_callback_t
(ggml/include/ggml-backend.h line 240) is only the
proc-address contract. The scheduler instead propagates
status: ggml_backend_sched_compute_splits returns the
first non-success backend status immediately (lines
2398-2402), skipping remaining splits, and its
graph_compute_async entry is ggml_backend_sched_graph_compute_async (lines 2674-2687).

Polling — where and how often (ggml/src/ggml-cpu/
ggml-cpu.c, ggml_graph_compute_thread lines 3258-3331):
the loop walks graph nodes; empty NOPs and nodes without
the COMPUTE flag are skipped with continue BEFORE any
check; a fused-op group counts as one step (node_n
advances by n_fused). After each actually computed node
(ggml_compute_forward, or the fused group), thread ith==0
ONLY evaluates `cplan->abort_callback &&
cplan->abort_callback(cplan->abort_callback_data)`; on
true it atomic-stores node_n + 1 into the threadpool's
atomic abort field (struct ggml_threadpool line 506,
reset to -1/-SUCCESS per graph at lines 3487 and 3572)
and sets tp->ec = GGML_STATUS_ABORTED. Every thread then
barriers, and the loop-top condition
`atomic_load(&tp->abort) != node_n` exits all threads at
the next node boundary. Both dispatch routes funnel into
this same thread function: the OpenMP route (lines
3576-3598, one OpenMP thread per worker slot, ith from
the worker slot) and the non-OpenMP route (kickoff plus
the calling thread running workers[0], line 3610); with
n_threads == 1 the check runs on the calling thread.
Answer, bounded exactly by this evidence: yes — flipping
the user flag does stop a single in-flight CPU graph
compute (one llama_process DECODE ubatch graph, including
prompt processing), promptly at the next computed-node
boundary, not only between llama_process calls, and not
only between tokens. The promptness bound is the longest
single op (or fused group) on the Android CPU backend:
there is no mid-op interruption anywhere in the code
read. Worker threads other than ith==0 never invoke the
callback; they observe the atomic abort at the next
node boundary/barrier.

Return path and partial state: ggml_graph_compute
returns threadpool->ec (GGML_STATUS_ABORTED == 1,
ggml.h ggml_status); the scheduler returns it at once;
llama_context::process_ubatch reports it as ret with a
null result; the decode loop (llama-context.cpp lines
2453-2482) removes the aborted ubatch's positions from
the memory module (memory->seq_rm(s, pos_min[s], -1),
with a warn log) and returns 2; the encode path likewise
returns 2 (lines 2028-2037). include/llama.h re-confirmed:
llama_decode is DEPRECATED in favour of llama_process
with LLAMA_PROCESS_TYPE_DECODE (lines 1015-1018),
llama_process "Return values are the same as
llama_decode()" (line 1110), return 2 means aborted with
already-processed ubatches remaining in memory (query
llama_memory_seq_pos_min/max), and the example bridge
treats every non-zero llama_process result as a decode
failure log (ai_chat.cpp lines 178, 195, 344, 511) — a
Jumi bridge must special-case 2 as timeout/abandon, not
fatal error. ai_chat.cpp carries ZERO abort_callback and
ZERO timeout tokens (grep, correct path above), so the
slice-21/22 finding stands: nothing in the example bridge
exposes this surface.

Thread-safety caveats, evidenced in code: both setters
are PLAIN stores with no mutex, lock or atomic
(llama_context::set_abort_callback and
ggml_backend_cpu_set_abort_callback above), and the
in-flight cplan holds a SNAPSHOT of the callback/data
pair taken at compute start. Therefore calling
llama_set_abort_callback concurrently with an in-flight
decode races on those plain fields and, snapshot or
not, does not reliably change the in-flight graph — the
evidenced safe design is: install the callback and its
Jumi-owned data pointer BEFORE decode (context params
preferred), flip only an atomic bool/deadline inside
that data (the callback may itself compare a monotonic
deadline), and keep the callback cheap, lock-free and
free of llama API calls — it runs on compute thread
ith==0. Data lifetime stays the caller's problem; the
library stores the raw pointer.

What a later Jumi bridge could and could not prove from
this: it could build bounded generation as max tokens
(primary bound) plus an abort callback reading a Jumi
atomic deadline, abandoning the whole generation on
return 2 — including during prompt processing, before
any token is sampled. It could NOT claim a native
timeout API (none exists; the deadline logic would be
Jumi's own callback code), mid-op interruption, any
non-CPU backend (the llama.h comment says CPU execution
only; Metal bodies were NOT read), or Android CPU
promptness on a real phone. Condition (a) wording stays
exact: timeout/abort must be proven in the later
integration slice else no-go — this audit informs that
proof (an implementation exists and polls per computed
node on CPU), it does not satisfy it.

### Part B — file-lock direction: go with the download trim

common/file-lock.h (36 lines, read in full) declares
common_file_lock: a cross-process exclusive lock — flock
on POSIX, LockFileEx on Windows — lazy (acquire() opens
the lock file, so a read-only cache works if the lock is
never acquired); acquire(keep_waiting) polls the callback
before each 100 ms retry and returns false when locking
is unavailable; copy is deleted. common/file-lock.cpp
(179 lines, read in full): POSIX open with
O_RDWR|O_CREAT|O_CLOEXEC|O_NOFOLLOW mode 0664,
flock(fd, LOCK_EX|LOCK_NB), EWOULDBLOCK/EAGAIN/EACCES
count as busy contention, other errors (the comment
names some NFS/FUSE mounts) are an error rather than a
race; acquire() creates the lock file's parent directory
first; close() unlocks and closes but NEVER deletes the
lock file (comment lines 154-155: another process could
then create a fresh file at the same path and lock that).
The Windows LockFileEx branch exists in the same file and
is irrelevant on Android.

Callers, bounded by GitHub code search at the pin for
common_file_lock (exactly: common/file-lock.h/.cpp,
common/download.cpp, common/hf-cache.cpp,
tools/server/server-service.h/.cpp, plus a README-dev.md
mention) and by the bodies read: (1) common/download.cpp
line 301 inside common_download_file_single_online —
common_file_lock lock(path + ".lock") (or the caller's
lock_path), acquired before touching the download cache
("take the lock before touching the cache, so two
processes cannot race on the same file") with
keep_waiting wired to the download callback's
is_cancelled(), and a finish() lambda that closes the
lock on every exit because the completion callback may
itself take the same lock. (2) common/hf-cache.cpp line
465 inside finalize_file — lock(get_lock_path(repo_id,
oid)), explicitly shared with huggingface_hub ("another
process may be finalizing the same blob"), throwing if
the lock cannot be acquired or the wait is cancelled
under the lock. (3) tools/server/server-service.cpp
lines 53 and 170 — a probe in server_service_running()
and a process-lifetime mutex ("held until the process
exits", server-service.h line 75) making the process the
only service of its config directory; server tools are
the OFF-by-default surface from slices 22-23. Zero
file-lock tokens this slice (full-file greps):
common/common.cpp (2535 lines), common/chat.cpp (2245
lines), common/sampling.cpp (1099 lines) and
examples/llama.android/lib/src/main/cpp/ai_chat.cpp
(565 lines), whose local load path is
llama_model_load_from_file (line 67) with no lock.
common/CMakeLists.txt lines 83-84 still compile
file-lock.cpp/.h into llama-common unconditionally,
alongside download.cpp (line 79) and hf-cache.cpp
(line 85).

Concrete instruction for the later trim: file-lock.cpp
GOES WITH the download trim — exclude file-lock.cpp and
file-lock.h together with download.cpp, hf-cache.cpp and
http.h in the Jumi text-only bridge, and no stub is
needed for that bridge, because every evidenced caller
is exactly one of the trimmed/OFF surfaces (download,
hf-cache, server-service). If a later build retains any
of those callers, file-lock.cpp stays. This direction is
bounded by the code search at the pin plus the files
read/searched above — it is not claimed beyond that
search — and the real later build must still prove it
with symbols (zero common_file_lock/download/http/hf
symbols, zero INTERNET in the merged manifest,
cpp-httplib unlinked), per slice 23.

### Carried slice-21/22/23 findings and the Jumi contract

Carried forward unchanged: the slice-21 ctx-clamp bridge
bug (example init_context logs enforcing trained ctx but
assigns unclamped n_ctx — Jumi imposes its own clamped
recorded bounds, never that bug); the slice-22 sampler
correction (common defaults top_k = 40, top_p = 0.95,
min_p = 0.05, temp = 0.80 plus the full default chain are
silently inherited via common_sampler_init — a later
slice sets and records the FULL sampling parameters
explicitly); chat template is GGUF-internal at bridge
level (llama_model_chat_template path, CHATML fallback,
use_jinja=false legacy) with the real Jumi-1 GGUF
artifact still unproven (condition (b) unchanged);
grammar samplers (llama_sampler_init_grammar) must stay
unwired; KleidiAI v1.32.0 has both LICENSES texts
(Apache-2.0.txt and BSD-3-Clause.txt) at
ARM-software/kleidiai with the shipped split undetermined
and the GGML_CPU_KLEIDIAI OFF fallback existing
(condition (c), from the real later build); the slice-23
trim list (download.cpp/hf-cache.cpp/http.h excluded or
stubbed, arg.cpp/preset.cpp download sections removed)
NOW with file-lock.cpp resolved as going with that trim;
7 Android CPU backend variants evidenced in slice 22;
and zero telemetry tokens in the files read so far, with
native behavior NOT proven. Against the Jumi slot
contract (text-only runner -> answer-only Proposal ->
typed plan -> allowlisted permission -> local execution
-> postcondition verification -> JSONL log; GGUF path
filesDir/models/jumi-1.gguf; manifest fields
model_id/path/quant/backend; slice-17 loaded semantics:
runner + valid manifest + model file present), the
abort callback fits only as a Jumi-owned deadline guard
around the text-only runner: it proposes nothing, calls
no tools, and its return-2 outcome must map to abandoning
that generation, never to executing anything.

### Updated conditions and verdict

Rankings are unchanged by this slice: llama.cpp remains
rank 1 GO-WITH-CONDITIONS at pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (fresh HEAD
exactly that pin this slice, delta none), LiteRT-LM
remains rank 2 for a .litertlm artifact only (slice-19
pin `61c2248d536c4f7519490df43dae367baf0c38ef`), ONNX
Runtime GenAI remains rank 3 for an ONNX artifact only
(slice-20 pin `13c2f68d48ef6df293a54e16dee0622545dbfdd5`),
and MediaPipe and sherpa-onnx remain NO-GO as the Jumi-1
runner. Updated llama.cpp conditions for a later explicit
integration slice: (1) Pixel proof first; (2) a real
Jumi-1 GGUF with recorded SHA-256/size/quant/
tokenizer+chat-template/license and an evidenced arm64
load; (3) the exact pin re-checked then, never floating
master; (4) a CI arm64-v8a NDK/CMake build with the
armeabi-v7a question explicit, the backend-DL variant .so
set counted, and the APK delta measured against the lite
baseline; (5) a minimal text-only bridge with
grammar/tool/server unwired, recorded clamped bounds
(never the example unclamped ctx), FULL sampling
parameters set explicitly (never silently inherited
common defaults), and the llama-common trim list executed
with symbol-level proof (no download/http/hf symbols, no
common_file_lock symbols, zero INTERNET in the merged
manifest, cpp-httplib unlinked) — file-lock.cpp goes
with that trim per Part B; (a) TIMEOUT/ABORT: a timeout
design must be proven in that slice — the traced design
is callback installed before decode with Jumi-owned
atomic deadline data, polled per computed graph node on
ith==0 in the CPU backend (this slice's evidence), with
return 2 handled as abandonment and max tokens as the
primary bound; if a single decode (prompt processing
included) cannot be bounded on the real Android CPU
build then, that is a no-go at that point; (b) CHAT
TEMPLATE: a usable chat template and tokenizer must be
evidenced inside the real Jumi-1 GGUF artifact itself
(llama_model_chat_template path), not assumed;
(c) APPENDIX 2: THIRD_PARTY_NOTICES gains the llama.cpp
MIT text plus the actually-shipped subtree licenses
determined from that build — including KleidiAI from that
build: both LICENSES texts (Apache-2.0.txt and
BSD-3-Clause.txt) as shipped in the fetched tarball with
per-file SPDX, the BSD un-filled template caveat resolved
from the shipped files, the FetchContent MD5
05f1953428ffe8e8c7f585dc6d508887 verified at fetch time
(or the tarball vendored/cached, or GGML_CPU_KLEIDIAI OFF
recorded with its unproven performance cost) — plus
nlohmann/sheredom/cpp-httplib only if the real trimmed
build still ships them; (6) manifest/backend mapping
defined in that slice with slice-17 loaded semantics
preserved (no runner => loaded=False); (7) sherpa ASR/KWS
coexistence proven by build + tests + Pixel. Nothing
here changes the build: no llama.cpp dependency, native
library or model asset entered the Gradle, fetch or
workflow configuration, the frozen wire and slice-17
loaded semantics are unchanged, the slice-11 English
exclusion and `THIRD_PARTY_NOTICES.md` are untouched, and
no candidate tarball, SDK or model was downloaded. Guarded
by `test_beast_slice24.py`. Not a device claim: no Pixel
install/screenshot/log exists for any of this; phone
operation remains unproven until Rizvi's Pixel step.

## Slice 25 — AUDIT-ONLY sherpa-onnx + llama.cpp coexistence in one Android APK (2026-12-14)

Audit only. No candidate is vendored or integrated, nothing was
downloaded beyond small texts, neither candidate was built, and no APK
was built locally in this slice. sherpa-onnx is already Jumi's ASR/KWS
runtime via `fetch_deps.sh` (the pinned AAR) — this slice did not newly
integrate sherpa-onnx, and it did not integrate llama.cpp. The shipped
slot is still honestly empty (loaded=False;
`filesDir/models/jumi-1.gguf`, Kotlin installs no runner), and still
only smolagents 1.23.0 is actually reused as a library. Not a device claim.

### Question and governing condition

Slice 21 condition (8) requires sherpa ASR/KWS coexistence proven by
build + tests + Pixel in the later integration slice. This audit-only
slice prepares that proof by evidencing, at the pins already
established, whether the two native stacks can sit in one APK and what
the later build must check. Coexistence is NOT proven by this slice:
every question below is answered only as far as the named files
evidence it, with an explicit unproven list. Rankings unchanged:
llama.cpp remains rank 1 GO-WITH-CONDITIONS, LiteRT-LM rank 2
.litertlm-only (`61c2248d536c4f7519490df43dae367baf0c38ef`), ORT GenAI
rank 3 ONNX-only (`13c2f68d48ef6df293a54e16dee0622545dbfdd5`),
MediaPipe and sherpa-onnx-as-runner NO-GO (sherpa-onnx remains the
ASR/KWS stack, not a runner).

### Fresh pin re-verification (this slice)

- sherpa-onnx: tag `v1.12.14` still resolves to commit
  `26aa2fa93210376a89de3a65a1a4dd320c37f5e9` (2025-09-18T07:09:10Z) —
  delta none against the pin Jumi already ships; LICENSE at the pin is
  Apache-2.0, blob `d645695673349e3947e8e5ae42332d0ac3164cd7`, 11358
  bytes. (Repo HEAD has moved past the tag; the tag/commit is the pin,
  exactly as `fetch_deps.sh` pins the 1.12.14 AAR by SHA-256.)
- llama.cpp: pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`
  (2026-12-13T19:20:51Z) still exists unchanged, LICENSE MIT blob
  `e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes. NOTED DELTA:
  fresh upstream HEAD has since moved to
  `5e2a182d83913362371493031fe8f3a0c3aa1d82` (2026-12-13T21:49:22Z).
  The audit target remains the exact pin from slices 16/21/22/23/24;
  the later integration slice must re-check its exact pin then and
  must never float HEAD. No ranking change follows from the HEAD move.

### Local Jumi evidence (read in repo, unchanged by this slice)

- `platform/android-voice/scripts/fetch_deps.sh`:
  `SHERPA_VERSION="1.12.14"`, downloads the release AAR
  `sherpa-onnx-1.12.14.aar` (SHA-256 pinned) into `app/libs/` — the
  sherpa .so files therefore arrive packaged inside that AAR's
  jniLibs, not as loose files copied by the script; the script copies
  only the Bangla ASR and KWS model assets (EN intentionally not
  fetched since slice 11) and verifies all 9 entries of
  `ASSET_SHA256SUMS.txt` (4 Bangla + 5 KWS).
- `app/build.gradle.kts`: Chaquopy plugin 16.0.0, Python 3.11; one
  source of truth for ABIs — `ndk.abiFilters` is `arm64-v8a` only
  under `-PjumiLite=true`, else `arm64-v8a` + `armeabi-v7a`, with the
  in-file comment "Only the ABIs the sherpa-onnx AAR ships"; Chaquopy
  reads the same abiFilters (comment in the chaquopy block). sherpa
  enters as `implementation(files("libs/sherpa-onnx.aar"))`. No
  tracked `.so`/`.aar`/`.gguf` exists in git (`git ls-files` shows
  none; no tracked jniLibs directory), so the exact packaged .so
  names inside the built APK are a later-build listing, not repo fact.
- Load paths: `JumiAsr.kt` (OfflineRecognizer, `numThreads` = 2 via
  `THREADS = 2`, assets `asr/bn/...`; returns false with an
  "ASR assets missing" log when absent) and `KwsEngine.kt`
  (KeywordSpotter, `numThreads = 1`, assets `kws/...`). Both use the
  Kotlin API `com.k2fsa.sherpa.onnx` from the AAR.

### sherpa-onnx side at pin (GitHub API/raw, one file at a time)

Bodies read at pin: root `CMakeLists.txt` (18146 bytes),
`sherpa-onnx/jni/CMakeLists.txt`, `build-android-arm64-v8a.sh`,
`build-android-armv7-eabi.sh`,
`.github/workflows/android.yaml`, `cmake/onnxruntime.cmake`,
`cmake/onnxruntime-linux-aarch64.cmake`, and the offline-recognizer
JNI thread field. Not read: sherpa C++ core bodies, the AAR binary
itself (not downloaded), onnxruntime binary internals.

- Shipped .so names (evidenced): `sherpa-onnx-jni/CMakeLists.txt`
  declares `add_library(sherpa-onnx-jni SHARED ...)` linked against
  `sherpa-onnx-core` (STATIC in `sherpa-onnx/csrc/CMakeLists.txt`),
  i.e. `libsherpa-onnx-jni.so`. The Android build scripts default
  `BUILD_SHARED_LIBS=ON`, in which case both `libsherpa-onnx-jni.so`
  and `libonnxruntime.so` must be copied (script header comment;
  `onnxruntime_version=1.17.1` from csukuangfj/onnxruntime-libs);
  the release workflow copies `install/lib/*.so` per ABI into
  jniLibs and packages the AAR from `arm64-v8a`, `armeabi-v7a`, `x86`,
  `x86_64`. The exact full `*.so` set inside Jumi's pinned AAR was
  NOT listed this slice (AAR not downloaded) — the later build must
  list it.
- ABI list (evidenced): arm64-v8a, armeabi-v7a, x86, x86_64.
- OpenMP: NO OpenMP link flag or `find_package(OpenMP)` appears in the
  root CMake, JNI CMake, or Android build scripts read at pin. What
  libonnxruntime.so links internally was NOT read, so a duplicate
  OpenMP runtime is neither evidenced nor excluded — later-build
  DT_NEEDED/readelf check (below).
- Threadpool: sherpa-onnx takes caller-set `numThreads` through JNI
  (`offline-recognizer.cc`: `numThreads` -> `model_config.num_threads`);
  Jumi sets 2 for ASR and 1 for KWS. ONNX Runtime's internal
  threadpool behavior inside libonnxruntime.so was not read.
- 16 KB page size (evidenced): root `CMakeLists.txt` Android block
  sets `CMAKE_SHARED_LINKER_FLAGS ... -Wl,-z,max-page-size=16384`
  (citing onnxruntime PR 22076 / sherpa issue 2413). The later llama
  build must be checked/set to the same, and Chaquopy's packaged
  libs checked, before any 16 KB-page device claim.

### llama.cpp side at pin (coexistence facts only; slices 21–24 stand)

Bodies re-read at pin for coexistence only:
`examples/llama.android/lib/src/main/cpp/CMakeLists.txt`,
`examples/llama.android/lib/build.gradle.kts`,
`ggml/src/ggml-cpu/CMakeLists.txt` (variant/KleidiAI/OpenMP sections),
`ggml/src/CMakeLists.txt` (backend-library rule), root and common
CMakeLists (library targets), `ai_chat.cpp` JNI entry names.

- .so/target names (evidenced): the example JNI library target is
  project `ai-chat` -> `libai-chat.so`, loaded in Kotlin by
  `System.loadLibrary("ai-chat")`; it links `llama` and
  `llama-common`. With `BUILD_SHARED_LIBS=ON` (example Gradle) the
  shipped set is `libllama.so`, `libllama-common.so`, `libggml.so`,
  `libggml-base.so`, plus backend-DL MODULE libraries built by
  `ggml_add_backend_library` as `ggml-cpu-${tag_name}` — the 7 Android
  CPU variants from slice 22 (`android_armv8.0_1` …
  `android_armv9.2_2`), i.e. `libggml-cpu-android_armv8.0_1>.so` style names. Exact packaged filenames
  (versioned sonames/symlinks) are a later-build listing. A Jumi
  bridge would use its own JNI target name, not `ai-chat`, and must
  not copy the com.arm.aichat example surface.
- OpenMP (evidenced): example CMake sets `GGML_OPENMP ON` for
  arm64-v8a (OFF for x86_64); `ggml/src/CMakeLists.txt` then links
  OpenMP targets into ggml-base and each CPU backend variant
  (`GGML_USE_OPENMP`, `${GGML_OPENMP_TARGET_C/CXX}` via
  find_package(OpenMP) on this route). Whether the NDK clang route
  statically links libomp or leaves a DT_NEEDED was NOT evidenced
  in files read — later-build check.
- Threads (slice 21 stands): example bridge clamps threads to
  `clamp(nproc-2, 2..4)`; Jumi's contract remains one-shot utterance
  then answer (below).
- `BUILD_SHARED_LIBS=ON` implication: every llama/ggml target above
  is its own .so that must be packaged and counted; the trim from
  slices 23–24 (llama-common download.cpp/hf-cache.cpp/http.h/
  file-lock.cpp with the download trim) applies before any of this
  ships, with symbol proof in the real build.

### Coexistence questions — evidenced answers and the unproven list

1. .so name collisions. Evidenced names side by side:
   sherpa-copied: `libsherpa-onnx-jni.so`, `libonnxruntime.so`;
   llama/ggml targets: `libai-chat.so` (example name only),
   `libllama.so`, `libllama-common.so`, `libggml.so`,
   `libggml-base.so`, `libggml-cpu-android_armv8.0_1>.so` and siblings. No evidenced name overlaps
   between the sherpa-copied set and the llama/ggml target set.
   UNPROVEN: Chaquopy's packaged Python .so names do not appear
   anywhere in the repo tree (no tracked jniLibs/.so listing; the
   Gradle file evidences only plugin 16.0.0 + Python 3.11 + shared
   abiFilters), and the exact packaged filenames inside both the
   sherpa AAR and a future llama build (versioned sonames) are not
   listed. A collision claim either way for Chaquopy is therefore
   NOT made; the later build must list APK `lib/*/.so` for all three stacks side by side before any
   coexistence-proven wording.
2. Duplicate OpenMP runtime. Evidenced: llama.cpp links OpenMP on
   arm64 (above). NOT evidenced in files read at pin: any OpenMP
   linkage in sherpa-onnx's own CMake/JNI/build scripts, and NOT
   read: libonnxruntime.so internals or the NDK libomp packaging on
   either route. Recorded as a later-build symbol check
   (DT_NEEDED + readelf/nm for libomp/libgomp entries and duplicate
   `omp_*`/`GOMP_*` symbols), not as proven or disproven.
3. ABI matrix the later integration slice must resolve:
   lite `arm64-v8a` only (clean intersection: sherpa AAR ships it,
   llama example supports it, Chaquopy follows abiFilters) vs full
   `arm64-v8a`+`armeabi-v7a` (sherpa AAR ships armeabi-v7a, but the
   llama example CMake FATAL_ERRORs on any ABI other than arm64-v8a/
   x86_64, slice 21) vs sherpa copied ABIs (arm64-v8a, armeabi-v7a,
   x86, x86_64) vs Chaquopy (follows Jumi abiFilters). Exact decision
   owed: drop armeabi-v7a from the full build, add a llama
   armeabi-v7a route with evidence, or ship llama arm64-only with
   ABI splits — stated explicitly in that slice, never silent.
4. Thread contention. Both stacks own threadpools: sherpa/ONNX
   Runtime honours caller `numThreads` (Jumi: ASR 2, KWS 1) with
   internal pools unproven; llama example clamps 2..4. Jumi's
   contract is one-shot utterance then answer. Needed later proof,
   recorded here without claiming it: sequential use only (no
   simultaneous ASR+generate), thread counts for every pool recorded
   in the bridge, and a Pixel run of the full
   wake-word -> ASR -> answer path.
5. Asset/memory size. Sherpa models already in the APK are
   evidenced in repo docs (Bangla zipformer int8 + KWS; full debug
   108009546 bytes and lite 93337858 bytes at slice 24, both CI
   artifacts not downloaded locally). The llama .so delta is still
   unmeasured until an integration build exists; the later slice
   must measure it against the lite baseline 93337858 bytes and
   count every shipped .so (7 backend-DL variant MODULEs included).
6. Symbol-level proof owed later (none claimed now): readelf/nm
   duplicate-symbol check across the sherpa, Chaquopy and llama .so
   sets; DT_NEEDED lists for every .so; the slices 22–23 trim
   executed (download.cpp/hf-cache.cpp/http.h/file-lock.cpp
   excluded with the download trim, cpp-httplib unlinked) with
   zero-download/http/hf/file-lock symbols; zero-INTERNET merged
   manifest; 16 KB page-size flag/alignment evidenced for every
   packaged .so; APK delta vs lite baseline 93337858 bytes.

### Carried conditions (unchanged, still gating the integration slice)

Slice-24 abort design: callback+data installed BEFORE decode, flip
only the pointed-to Jumi atomic deadline mid-flight, polled per
computed CPU graph node, return 2 = abandonment, never the fatal
ggml_abort path; condition (a) timeout/abort must be proven in the
later integration slice else no-go — this audit does not satisfy it.
Slice-21 ctx-clamp bug (example logs enforcing trained ctx but
assigns unclamped) must not be copied; later bridge imposes its own
clamped recorded bounds. Sampler defaults (top_k = 40, top_p = 0.95,
min_p = 0.05, temp = 0.80) are silently inherited by the example
route — the later slice sets the full sampling explicit. Slice-23
KleidiAI Apache-2.0 + BSD-3-Clause texts with the shipped-file split
undetermined and the GGML_CPU_KLEIDIAI OFF fallback recorded —
condition (c) resolves from the real build. Chat template is
GGUF-internal at the bridge level with the real Jumi-1 GGUF artifact
unproven — condition (b).

### Verdict

No pin-level reason to change any ranking. llama.cpp remains rank 1
GO-WITH-CONDITIONS, now with the coexistence proof obligations
above added to its condition set; LiteRT-LM rank 2 (.litertlm-only,
automaticToolCalling=false) and ORT GenAI rank 3 (ONNX-only,
telemetry-off) unchanged; MediaPipe and sherpa-onnx-as-runner NO-GO
unchanged. On evidenced names alone the sherpa and llama native
sets do not collide, sherpa evidences 16 KB max-page-size linker
flags, and arm64-v8a is the clean common ABI — but coexistence
itself is unproven until the later integration build lists every
.so, passes the symbol/DT_NEEDED/manifest checks, and runs the
sequential wake-word -> ASR -> answer path on a real Pixel. Nothing
here changes the build: no llama.cpp dependency, native library or
model asset entered the Gradle, fetch, workflow or runtime
configuration; the frozen wire, slice-17 loaded semantics, slice-11
English exclusion and `THIRD_PARTY_NOTICES.md` (268170 bytes,
SHA-256 c0845c0a41e44af46aa0c7cbb4bc0dd6c8aa6facfe57abc4103974c8a35cbda4,
root==asset) are untouched. Guarded by `test_beast_slice25.py`.
Not a device claim: no Pixel install/screenshot/log exists for any
of this; phone operation remains unproven until Rizvi's Pixel step.

## Slice 26 — AUDIT-ONLY Chaquopy packaged-.so evidence + sherpa-side OpenMP evidence + armeabi-v7a decision preparation (2026-12-14)

Audit only. No candidate is vendored or integrated, nothing was
downloaded beyond small texts, neither candidate was built, and no APK
was built locally in this slice. No Gradle, plugin, SDK, fetch or
notices change was made, and no flavor or ABI change was made.
sherpa-onnx is already Jumi's ASR/KWS runtime via `fetch_deps.sh` (the
pinned AAR) — this slice did not newly integrate sherpa-onnx, and it
did not integrate llama.cpp or Chaquopy (Chaquopy was already Jumi's
embedded-Python plugin; this slice only reads its pinned upstream
source). The shipped slot is still honestly empty (loaded=False;
`filesDir/models/jumi-1.gguf`, Kotlin installs no runner), and still
only smolagents 1.23.0 is actually reused as a library. Not a device claim.

### Question and governing conditions

Slice 25 recorded coexistence NOT proven and named three gaps that
pinned public sources might close: (1) Chaquopy packaged .so names
unproven from the repo tree, (2) sherpa-side OpenMP unproven either
way, (3) the full-flavor armeabi-v7a vs llama.cpp decision owed. This
slice answers (1) and most of (2) with file-level evidence at the
exact pins Jumi already uses, and prepares (3) as an evidenced option
matrix only. Coexistence is NOT proven by this slice: the merged-APK
listing, symbol/DT_NEEDED checks, per-.so alignment and the Pixel run
still belong to the later integration build. Rankings unchanged:
llama.cpp remains rank 1 GO-WITH-CONDITIONS at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (fresh upstream HEAD moved
to `5e2a182d83913362371493031fe8f3a0c3aa1d82` per slice 25 — delta
noted, NEVER float HEAD, the audit target stays the pin), LiteRT-LM
rank 2 .litertlm-only (`61c2248d536c4f7519490df43dae367baf0c38ef`),
ORT GenAI rank 3 ONNX-only
(`13c2f68d48ef6df293a54e16dee0622545dbfdd5`), MediaPipe and
sherpa-onnx-as-runner NO-GO (sherpa-onnx remains the ASR/KWS stack,
not a runner).

### Fresh pin re-verification (this slice)

- sherpa-onnx: tag `v1.12.14` still resolves to commit
  `26aa2fa93210376a89de3a65a1a4dd320c37f5e9`, LICENSE Apache-2.0 blob
  `d645695673349e3947e8e5ae42332d0ac3164cd7`, 11358 bytes — delta none.
- llama.cpp: pin `261cd49cda06bcecb74380acc9c6565a22fd0a79` still the
  audit target, LICENSE MIT blob
  `e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes. The
  fresh-HEAD delta `5e2a182d83913362371493031fe8f3a0c3aa1d82` from
  slice 25 stands; never float HEAD.
- Chaquopy (new pin resolution this slice): canonical repo is
  `chaquo/chaquopy` ("Chaquopy: the Python SDK for Android", default
  branch `master`, repo license SPDX MIT) — the look-alike
  `chaquopy/chaquopy` name does not exist (404), so the spelling
  matters. Tag `16.0.0` is a lightweight ref to commit
  `8f02c3d6e1a68c8b960e31908e6a5e65e971180d` (2024-10-13T12:36:37Z,
  "Reduce parallelism of runtime build"); `VERSION.txt` at the tag
  reads `16.0.0`. LICENSE at the pin is `LICENSE.txt`, MIT, blob
  `d1d406923181acdce84d3d98939ad30d5e3865fa`, 1076 bytes
  ("Copyright (c) 2017-2022 Chaquo Ltd and contributors"). Fresh
  Chaquopy tags 17.x exist upstream but are NOT the audit target:
  Jumi pins plugin 16.0.0, so 16.0.0 is the target and nothing floats.
  Bundled nothing from this license; recorded for the record only.

### Local Jumi evidence (read in repo, unchanged by this slice)

- `platform/android-voice/app/build.gradle.kts`:
  `id("com.chaquo.python") version "16.0.0"` (comment: Chaquopy 16.x
  targets Python 3.11), chaquopy block `version "3.11"`, ABI selection
  NOT repeated in the chaquopy block (comment: Chaquopy reads
  `android.defaultConfig.ndk.abiFilters`), one source of truth for
  ABIs — `arm64-v8a` only under `-PjumiLite=true`, else `arm64-v8a` +
  `armeabi-v7a`; sherpa enters as
  `implementation(files("libs/sherpa-onnx.aar"))`; no
  `extractPackages` setting is present; no jniLibs directory and no
  tracked `.so`/`.aar`/`.gguf` exists in the tree.
- `platform/android-voice/scripts/fetch_deps.sh`: sherpa AAR 1.12.14
  by pinned SHA-256 into `app/libs/` (unchanged since slice 25).

### Part A — Chaquopy packaging at plugin 16.0.0 (pinned source read)

Bodies read at tag 16.0.0 via GitHub API/raw, one file at a time into
own temp, deleted after summarizing: `LICENSE.txt`, `VERSION.txt`,
`product/buildSrc/.../Common.java`,
`product/gradle-plugin/src/main/kotlin/PythonPlugin.kt`,
`PythonTasks.kt`, `PythonDsl.kt`,
`product/gradle-plugin/src/main/python/chaquopy/pip_install.py`,
`product/runtime/CMakeLists.txt`, `product/runtime/build.gradle`,
`target/android-env.sh`, `target/package-target.sh`,
`target/python/patches/soname.patch`, plus the AbiFilters
integration-test build files. Not read: the plugin jar, the target
zips or any APK (none downloaded); Chaquopy's own unit-test bodies
beyond the AbiFilters data files named.

- Supported ABIs (evidenced): `Common.supportedAbis(pythonVersion)`
  returns `arm64-v8a` and `x86_64` always, plus `armeabi-v7a` and
  `x86` for Python 3.8–3.11 — so for Jumi's Python 3.11 the Chaquopy
  supported set is arm64-v8a, armeabi-v7a, x86, x86_64.
  `PythonPlugin.getAbis` reads `android.defaultConfig.ndk.abiFilters`
  plus flavor abiFilters, refuses an empty set, and rejects any ABI
  outside that supported set. Jumi's lite (arm64-v8a) and full
  (arm64-v8a+armeabi-v7a) filters are therefore both Chaquopy-valid.
- Packaged jniLibs .so names per ABI (evidenced, the slice-25 gap):
  `PythonTasks.createConfigs` declares, per ABI, runtimeJni
  `libchaquopy_java.so`, runtimeModules `chaquopy.so`, and the
  targetNative zip for that ABI. `createJniLibsTasks` copies the
  target zip's `jniLibs/**` into `jniLibs/<variant>/<abi>/` and the
  runtimeJni artifact into the same directory, then merges that
  folder into the app's jniLibFolders — i.e. these files land in the
  APK under `lib/<abi>/`. Inside the target zip, `package-target.sh`
  puts, per ABI: `libpython3.11.so` for Jumi's Python 3.11
  (`libpython<version_short>.so`), and for each of crypto, ssl and
  sqlite3 BOTH `lib<name>_chaquopy.so` (built with that SONAME for
  wheel compatibility) and `lib<name>_python.so` — concretely
  `libcrypto_chaquopy.so`, `libcrypto_python.so`,
  `libssl_chaquopy.so`, `libssl_python.so`,
  `libsqlite3_chaquopy.so`, `libsqlite3_python.so`. Together with
  `libchaquopy_java.so` the evidenced Chaquopy jniLibs set per ABI is
  those eight names. None of them overlaps the evidenced sherpa set
  (`libsherpa-onnx-jni.so`, `libonnxruntime.so`) or the evidenced
  llama/ggml target set (`libai-chat.so`, `libllama.so`,
  `libllama-common.so`, `libggml.so`, `libggml-base.so`,
  `libggml-cpu-` variants) — that part of slice 25 is now evidenced,
  not merely unproven-from-the-Jumi-tree. Stated limit: this is the
  plugin's declared packaging flow at the pin; the exact merged
  filenames inside a built Jumi APK (AGP merging/stripping, any
  versioned sonames) still require the later integration-build
  listing, which remains owed verbatim.
- Where the other .so files go (evidenced, and easy to confuse):
  `chaquopy.so` (runtimeModules) is NOT a jniLibs file — it is copied
  into the assets tree under `bootstrap-native/<abi>/java/`. The
  CPython stdlib dynamic modules (`lib-dynload/*.so` in the target
  zip, tag suffix stripped) mostly go into the `stdlib-<abi>` asset
  zip; eleven bootstrap modules named in `PythonTasks.kt` (_bz2,
  _ctypes, _datetime, _lzma, _random, _sha512 (or _sha2 on 3.12+),
  _struct, binascii, math, mmap, zlib) are pre-extracted under
  `assets/chaquopy/bootstrap-native/<abi>/`.
- Pip-installed packages (evidenced): `pip_install.py` installs per
  ABI into a per-ABI tree with platform tag `android_<api>_<abi>`,
  merges pure-Python files into a `common` tree, and
  `createReqsTask`/`reqsAssetsTask` zip each tree (common + each ABI)
  into a `requirements-<abi>` (or `requirements-common`) asset zip.
  So pip package .so files land INSIDE asset zips loaded via
  AssetFinder, not in APK `lib/<abi>/` — unless a package is listed
  in `extractPackages`, which Jumi does not set (grep-verified
  absent). Their exact .so names are whatever Jumi's pinned wheels
  contain; from the plugin source alone they are not enumerable, and
  no collision claim is made for them.
- 16 KB page size (evidenced for Chaquopy's own libs):
  `target/android-env.sh` exports
  `LDFLAGS="-Wl,--build-id=sha1 -Wl,--no-rosegment -Wl,-z,max-page-size=16384"`
  for the target build, and `product/runtime/build.gradle` passes
  `-DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON` when building
  `chaquopy`/`libchaquopy_java` via CMake. Honest limit: alignment of
  individual pip-wheel .so files is not proven by the plugin source;
  the later build must readelf-check every packaged .so (jniLibs and
  extracted assets alike) before any 16 KB claim.

### Part B — sherpa-side OpenMP (pinned build chain traced)

Bodies read at pin: root `CMakeLists.txt` (18146 bytes),
`cmake/onnxruntime.cmake`, `sherpa-onnx/jni/CMakeLists.txt`,
`build-android-arm64-v8a.sh`, `build-android-armv7-eabi.sh`,
`.github/workflows/android.yaml`, plus the SherpaOnnxAar manifest and
build file. A grep for OpenMP tokens (openmp, fopenmp, libgomp,
GOMP_) across all of those fetched files returned zero OpenMP hits.
Not read/downloaded: the AAR binary, any .so binary, sherpa C++
core bodies beyond the CMake already read in slice 25.

- `libonnxruntime.so` is NOT built by sherpa. Both Android build
  scripts pin `onnxruntime_version=1.17.1` and download the external
  prebuilt `onnxruntime-android-1.17.1.zip` from
  `csukuangfj/onnxruntime-libs`, exporting its
  `jni/<abi>/` directory as `SHERPA_ONNXRUNTIME_LIB_DIR`; with
  `BUILD_SHARED_LIBS=ON` (the script default) the release workflow
  copies `install/lib/*.so` per ABI into `jniLibs/<abi>/` and the AAR
  job copies them into `SherpaOnnxAar` jniLibs and assembles
  `sherpa-onnx-1.12.14.aar` — the artifact Jumi's `fetch_deps.sh`
  downloads by SHA-256. `cmake/onnxruntime.cmake` consumes that
  prebuilt as an IMPORTED shared library (or a downloaded per-platform
  prebuilt off-Android); sherpa's own `sherpa-onnx-jni` target links
  only `sherpa-onnx-core`.
- Conclusion at source-text level: sherpa's own build chain adds no
  OpenMP — no OpenMP link flag, `find_package(OpenMP)`, or `-fopenmp`
  appears in any file read at the pin. The duplicate-OpenMP question
  therefore narrows to inside the external prebuilt
  `libonnxruntime.so` 1.17.1 (and to any other prebuilt .so inside
  the AAR, whose full set is still unlisted). That linkage is NOT
  determinable from the source texts read — the current-head
  `android-shared.yaml` in csukuangfj/onnxruntime-libs also greps
  zero OpenMP hits, but that workflow file does not exist at tag
  v1.17.1 (404 there), so it is not the 1.17.1 build recipe and
  proves nothing about the shipped binary. Recorded exactly as
  unproven either way: the later integration build must run
  `readelf -d` (DT_NEEDED) and nm on the actual AAR
  `libonnxruntime.so` per ABI, looking for libgomp/libomp entries and
  duplicate `omp_*`/`GOMP_*` symbols against the llama side. No
  claim is made in either direction.
- Comparison: llama.cpp arm64 evidences `GGML_OPENMP ON` (slices
  21/25). So the evidenced state is one-sided — llama brings OpenMP,
  sherpa's own code does not, and the only remaining sherpa-side
  OpenMP carrier could be the prebuilt `libonnxruntime.so`, checked
  by binary inspection later, never assumed now.
- 16 KB (already evidenced, restated for the matrix):
  sherpa root CMake Android block sets
  `-Wl,-z,max-page-size=16384` for its own targets; that flag does
  not cover the prebuilt `libonnxruntime.so`, whose alignment is part
  of the same later readelf check.

### Part C — armeabi-v7a decision preparation (NO decision implemented)

Evidenced matrix, per stack:

- lite flavor (arm64-v8a only): sherpa AAR ships arm64-v8a, Chaquopy
  Python 3.11 supports arm64-v8a, llama example supports arm64-v8a.
  Clean intersection — unchanged from slice 25.
- full flavor (arm64-v8a + armeabi-v7a): sherpa ships armeabi-v7a
  (`build-android-armv7-eabi.sh` + workflow `jniLibs/armeabi-v7a`),
  Chaquopy 3.11 supports armeabi-v7a (Part A), but the llama example
  CMake FATAL_ERRORs on any ABI other than arm64-v8a/x86_64 (slice
  21), and the 7 ggml Android CPU variants evidenced in slice 22 are
  all armv8+ (`android_armv8.0_1` … `android_armv9.2_2`) — no
  armeabi-v7a variant evidenced anywhere at the pins read.

Options, with evidenced consequences only (audit recommendation
labeled; the product decision stays with Rizvi and the later
integration slice — this slice implements none of them and changes
no flavor):

1. Keep full armeabi-v7a without llama (llama only where arm64):
   full keeps working sherpa+Chaquopy on 32-bit devices; llama
   simply absent on armeabi-v7a. Evidenced cost: two capability
   tiers to document; no porting work.
2. Drop armeabi-v7a from the full flavor: one arm64-only world;
   simplest coexistence proof. Evidenced cost: 32-bit-only devices
   lose the full build entirely (lite already is arm64-only, so this
   narrows full to match lite's ABI set).
3. Llama arm64-only in both flavors via ABI splits: technically
   possible packaging, but no split configuration is evidenced in
   Jumi's Gradle today; evidenced cost: new split/packaging surface
   to build and prove, for no evidenced user need yet.
4. Port ggml/llama to armeabi-v7a: evidenced cost is the largest —
   the example CMake rejects the ABI outright and every evidenced
   CPU variant is armv8+; this is new porting work, not a flag flip.

Audit recommendation (recommendation only): decide between options 1
and 2 in the integration slice, based on whether any real 32-bit
device must run Jumi; option 4 should not be started without a
device that needs it. Pixel 6 is arm64: the lite path is unaffected
by any of these options, and neither is the Pixel proof step.

### Carried conditions (unchanged, still gating the integration slice)

Slice-24 abort design: callback+data installed BEFORE decode, flip
only the pointed-to Jumi atomic deadline mid-flight, polled per
computed CPU graph node, return 2 = abandonment, never the fatal
ggml_abort path; condition (a) timeout/abort must be proven in the
later integration slice else no-go — this audit does not satisfy it.
Slice-21 ctx-clamp bug (example logs enforcing trained ctx but
assigns unclamped) must not be copied. Sampler defaults
(top_k = 40, top_p = 0.95, min_p = 0.05, temp = 0.80) are silently
inherited by the example route — the later slice sets the full
sampling explicit. Slice-23 KleidiAI Apache-2.0 + BSD-3-Clause texts
with the shipped-file split undetermined and the
GGML_CPU_KLEIDIAI OFF fallback recorded — condition (c) resolves
from the real build. Chat template GGUF-internal at the bridge
level, real Jumi-1 GGUF unproven — condition (b). Slice-25
obligations stand, now narrowed: list every packaged .so for all
three stacks side by side in the real APK; readelf/nm duplicate
symbols; DT_NEEDED for every .so including the OpenMP check on
`libonnxruntime.so` from Part B; 16 KB alignment for every .so;
zero-INTERNET merged manifest; sequential wake-word -> ASR ->
answer thread proof; APK delta measured against the lite baseline
93337893 bytes (slice-25 CI run 49169514046).

### Verdict

No ranking change. llama.cpp remains rank 1 GO-WITH-CONDITIONS at
exact pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`, now with the
Chaquopy jniLibs names evidenced (libpython3.11.so,
libchaquopy_java.so and the libcrypto/libssl/libsqlite3 pairs — no
evidenced overlap with sherpa or llama names), the sherpa-side
OpenMP question narrowed to the prebuilt libonnxruntime.so 1.17.1
binary check, and the armeabi-v7a options prepared above; LiteRT-LM
rank 2 (.litertlm-only, automaticToolCalling=false) and ORT GenAI
rank 3 (ONNX-only, telemetry-off) unchanged; MediaPipe and
sherpa-onnx-as-runner NO-GO unchanged. Coexistence is NOT proven:
that still needs the later integration build's APK listing,
DT_NEEDED/symbol/alignment checks, zero-INTERNET manifest and the
sequential Pixel run. Nothing here changes the build: no Chaquopy,
sherpa or llama dependency, native library or model asset entered
the Gradle, fetch, workflow or runtime configuration; the frozen
wire, slice-17 loaded semantics, slice-11 English exclusion and
`THIRD_PARTY_NOTICES.md` (268170 bytes, SHA-256
c0845c0a41e44af46aa0c7cbb4bc0dd6c8aa6facfe57abc4103974c8a35cbda4,
root==asset) are untouched. Guarded by `test_beast_slice26.py`.
Not a device claim: no Pixel install/screenshot/log exists for any
of this; phone operation remains unproven until Rizvi's Pixel step.

## Slice 27 — AUDIT-ONLY llama.cpp pin-vs-fresh-HEAD delta assessment (2026-12-14)

Audit only. No candidate is vendored or integrated, nothing was
downloaded beyond small GitHub API texts, the candidate was not
built or cloned, and no APK was built locally in this slice. The
pin is NOT moved in this slice regardless of the verdict, and
fresh HEAD is NOT adopted. No Gradle, plugin, SDK, fetch or
notices change was made, and no flavor or ABI change was made.
sherpa-onnx is already Jumi's ASR/KWS runtime via `fetch_deps.sh`
(the pinned AAR) — this slice did not newly integrate sherpa-onnx,
and it did not integrate llama.cpp. The shipped slot is still
honestly empty (loaded=False;
`filesDir/models/jumi-1.gguf`, Kotlin installs no runner), and
still only smolagents 1.23.0 is actually reused as a library.
Not a device claim.

### Question and governing conditions

Slices 21-26 evidence is all at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (LICENSE MIT blob
`e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes). Slice 25
noted fresh upstream HEAD had moved past the pin, and slice 26
repeated that delta note. This slice assesses only that delta's
relevance to Jumi's integration conditions: it does NOT move the
pin, does NOT adopt fresh HEAD, and does NOT re-run the full
audits. The verdict is KEEP-PIN below (the alternative was
NEW-PIN-CANDIDATE-NEEDS-REAUDIT). Rankings unchanged: llama.cpp
remains rank 1 GO-WITH-CONDITIONS at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79`, LiteRT-LM rank 2
.litertlm-only (`61c2248d536c4f7519490df43dae367baf0c38ef`), ORT
GenAI rank 3 ONNX-only
(`13c2f68d48ef6df293a54e16dee0622545dbfdd5`), MediaPipe and
sherpa-onnx-as-runner NO-GO (sherpa-onnx remains the ASR/KWS
stack, not a runner). Fresh HEAD is recorded as a delta only,
NEVER float HEAD, and fresh HEAD is never the audit target.

### Fresh pin and HEAD re-verification (this slice)

Method: GitHub API level only, no clone, no downloads beyond
small texts, own temp deleted immediately after summarizing.
- Pin commit still exists unchanged:
  `261cd49cda06bcecb74380acc9c6565a22fd0a79`,
  2026-12-13T19:20:51Z, "convert: add MiniMind
  (jingyaogong/minimind-3) tokenizer to pre-tokenizer table
  (#34536)".
- Fresh HEAD at audit time (re-verified, not assumed):
  `5e2a182d83913362371493031fe8f3a0c3aa1d82`,
  2026-12-13T21:49:22Z, "opencl: only fuse q4_K gate/up GLU for
  GLU ops the kernel implements (#34518)".
- LICENSE at the pin and at fresh HEAD is the identical blob:
  MIT blob `e7dca554bcb802f98408383a864404e3aa4eacca`, 1078 bytes,
  SPDX MIT both times.
- Recursive trees at pin and at fresh HEAD each list 5675 entries
  and neither is truncated (truncated false both).

### Compare-API delta (pin...fresh HEAD)

GitHub compare API for
`261cd49cda06bcecb74380acc9c6565a22fd0a79...5e2a182d83913362371493031fe8f3a0c3aa1d82`:
status ahead, ahead_by 3, behind_by 0, total_commits 3, files 5.
The 3 commits are:
`539e713d69f5551e4babf0959c5745b798f59366`
(2026-12-13T21:47:27Z, "opencl: check weight widths in fused norm
and rms_norm (#34535)"),
`9e3fbd30fd3a8d5e4d09049115a1a2289b29d168`
(2026-12-13T21:48:26Z, "opencl: add A7 DP4A GEMM for Q4_0, Q4_K,
Q5_K, Q6_K and Q8_0 (#32510)"), and
`5e2a182d83913362371493031fe8f3a0c3aa1d82`
(2026-12-13T21:49:22Z, "opencl: only fuse q4_K gate/up GLU for GLU
ops the kernel implements (#34518)"). The 5 changed files are all
in the OpenCL backend: `ggml/src/ggml-opencl/ggml-opencl.cpp`
(modified, +28/-11), `ggml/src/ggml-opencl/kernels/gemv_noshuffle_q4_k_f32.cl`
(+3/-1), `ggml/src/ggml-opencl/kernels/quant_a_q8_1.cl` (+70/-0),
`ggml/src/ggml-opencl/ops.h` (+17/-0), and
`ggml/src/ggml-opencl/ops/mul_mat_adreno.cpp` (+183/-0).
Compare-API limit, stated honestly: the files list returned all
5 files for 3 commits, far below any compare-API file cap, so no
truncation is indicated; independently, the recursive-tree blob
diff below corroborates exactly those 5 blob files changed (plus
5 parent tree objects) between 5675-entry trees. The
changed-path selection is therefore complete, not sampled.

### Jumi-relevant paths: blob-identical pin vs fresh HEAD

Tree blob comparison (path -> blob SHA at pin vs at fresh HEAD)
found zero changed paths under any Jumi-relevant surface
established in slices 21-26. Key blobs, identical at pin and at
HEAD: `include/llama.h`
`b4a6ee628e7ced63793a28911ad9ea01cb47c234`;
`ggml/src/ggml-cpu/ggml-cpu.c`
`2dcb345ae7ac9bb1ba68a41dd44c5b6b9d7afdb0`;
`ggml/src/ggml-cpu/ggml-cpu.cpp`
`4c6499dfea3236cf8d8823d75e05b08890267163`;
`ggml/include/ggml-cpu.h`
`dc6453c6eaa16667f720f987659ad42d03a403a2`;
`ggml/include/ggml-backend.h`
`d5f7a9d83fa260bf43d0b8c40f090d0b0ad2eacb`;
`ggml/src/ggml-backend.cpp`
`560dc94d66a9943b86c9db309c692f2f5d054b58`;
`common/sampling.cpp`
`078bfd984f424573199841633a7fb419ea5d5591`;
`common/chat.cpp`
`6420652ef3b2eca3d99fa830eaf3b1215c553a2d`;
`examples/llama.android/lib/src/main/cpp/ai_chat.cpp`
`33151203577657cf09a1aa2272260873670ec10d`;
`examples/llama.android/lib/src/main/cpp/CMakeLists.txt`
`20c9e3b2c1fdf5bcac0c5a1d5615e60352d00a98`;
`ggml/src/ggml-cpu/CMakeLists.txt`
`172789bd70fa474948fadb67edf7af365a093d9f`;
`common/file-lock.cpp`
`553a06687f9e19b86af741f7caeda0fd7bec1674`.
All 98 files under `examples/llama.android/` are blob-unchanged,
as are `common/{common.h,common.cpp,chat.h,sampling.h,download.cpp,download.h,hf-cache.cpp,hf-cache.h,http.h,file-lock.h,CMakeLists.txt}`,
root `CMakeLists.txt`, and the `ggml/src/ggml-cpu/kleidiai/` files.

### Questions answered from the delta, per surface

- Abort/timeout surface: unchanged. `include/llama.h`, the ggml-cpu
  poll files (`ggml-cpu.c`, `ggml-cpu.cpp`, `ggml-cpu.h`), and the
  backend files (`ggml-backend.cpp`, `ggml-backend.h`) are
  blob-identical, and no abort-path file appears in the 5-file
  changed list, so no new timeout/cancel API is evidenced in the
  delta. The slice-24 abort design carries unchanged (below) and
  condition (a) remains owed in the integration slice.
- Sampling: unchanged. `common/sampling.cpp`,
  `common/sampling.h`, `common/common.cpp` and `common/common.h`
  are blob-identical, so the slice-22 correction stands: defaults
  top_k = 40, top_p = 0.95, min_p = 0.05, temp = 0.80 are silently
  inherited by the example route, and the later slice still sets
  the full sampling explicit.
- Chat template: unchanged. `common/chat.cpp` and
  `common/chat.h` are blob-identical, so the jinja/legacy template
  path and template init are exactly as read at the pin in slices
  21-22; condition (b) (template evidenced inside the real Jumi-1
  GGUF) is unchanged and still unproven.
- Android example: unchanged. All 98 files under
  `examples/llama.android/` are blob-identical, including
  `ai_chat.cpp` and its `CMakeLists.txt` and the Gradle build
  files, so the slice-21 facts carry verbatim: the armeabi-v7a
  FATAL_ERROR is still present in the example CMake, GGML_OPENMP
  ON for arm64-v8a is unchanged, thread defaults (clamp 2..4) are
  unchanged, and the slice-21 ctx-clamp bug (logs enforcing
  trained ctx but assigns unclamped) is still present in the
  example bridge — not fixed by this delta, and still to be
  avoided, never copied.
- Shipped surface: unchanged. `common/download.cpp`,
  `common/download.h`, `common/hf-cache.cpp`, `common/hf-cache.h`,
  `common/http.h` and `common/file-lock.cpp`/`file-lock.h` are
  blob-identical, so the slice-23 download/http trim list and the
  slice-24 file-lock-with-download-trim instruction are unchanged.
  Root `CMakeLists.txt` and `common/CMakeLists.txt` are
  blob-identical (no CMake option/structure change), and
  `ggml/src/ggml-cpu/CMakeLists.txt` is blob-identical, so the
  backend-DL variant list (7 Android CPU variants, slice 22) and
  the KleidiAI FetchContent block (slice 23) are unchanged.
- Licenses: unchanged. Root LICENSE blob
  `e7dca554bcb802f98408383a864404e3aa4eacca` (1078 bytes, MIT) is
  identical at pin and HEAD, and the tree diff shows
  `licenses/LICENSE-jsonhpp`, `vendor/cpp-httplib/LICENSE`,
  `vendor/hash/sha256/LICENSE`, `vendor/hash/xxhash/LICENSE`,
  `vendor/hash/rotate-bits/LICENSE.md` and `vendor/wuffs/LICENSE`
  all blob-unchanged. No license candidate changed at HEAD.
- Breaking changes: none evidenced. No slice 21-26 condition
  statement is invalidated by this delta, because every file those
  conditions rest on is blob-identical at fresh HEAD. The only
  changed surface is the OpenCL backend (`ggml-opencl.cpp`,
  `ops.h`, the two `.cl` kernels and `mul_mat_adreno.cpp`), which
  is not part of Jumi's established Android CPU route (arm64-v8a
  CPU variants, GGML_OPENMP, KleidiAI — slices 21-23). If a future
  slice ever wanted an OpenCL/Adreno GPU backend, that would be a
  new surface needing its own re-audit slices; adopting HEAD for
  the current CPU route would gain nothing evidenced.

### Not-read list (explicit)

No file bodies at fresh HEAD were read in this slice: the changed
OpenCL file bodies were NOT read (compare metadata, commit
messages and tree blob SHAs only), unchanged relevant files were
NOT re-read (blob identity against the pin is the evidence; their
bodies were read at the pin in slices 21-24), no native core
beyond slices 21-24 was re-read, no model file was touched, the
KleidiAI tarball was NOT downloaded, and nothing was cloned,
built or downloaded beyond the small API texts into own temp,
deleted immediately.

### Carried conditions (unchanged, still gating the integration slice)

Slice-24 abort design: callback+data installed BEFORE decode,
flip only the pointed-to Jumi atomic deadline mid-flight, polled
per computed CPU graph node, return 2 = abandonment, never the
fatal ggml_abort path; condition (a) timeout/abort must be proven
in the later integration slice else no-go — this audit does not
satisfy it. Slice-21 ctx-clamp bug (example logs enforcing
trained ctx but assigns unclamped) must not be copied. Sampler
defaults (top_k = 40, top_p = 0.95, min_p = 0.05, temp = 0.80) are
silently inherited by the example route — the later slice sets
the full sampling explicit. Slice-23 KleidiAI Apache-2.0 +
BSD-3-Clause texts with the shipped-file split undetermined and
the GGML_CPU_KLEIDIAI OFF fallback recorded — condition (c)
resolves from the real build. Chat template GGUF-internal at the
bridge level, real Jumi-1 GGUF unproven — condition (b).
File-lock goes with the download trim (slice 24), symbol proof
owed in the real build. Slice-25/26 coexistence obligations stand,
now narrowed as recorded there (Chaquopy .so names evidenced;
sherpa build chain zero OpenMP hits with the prebuilt
libonnxruntime.so 1.17.1 internal check still owed; armeabi-v7a
options prepared, no decision implemented); APK delta to be
measured against the lite baseline 93337922 bytes (slice-26 CI
run 49171177160). this slice did not newly integrate sherpa-onnx
(already the ASR/KWS runtime via fetch_deps at v1.12.14).

### Verdict

KEEP-PIN. The pin-vs-HEAD delta is 3 commits and 5 files, all in
the OpenCL backend, with zero Jumi-relevant changed paths: every
file slices 21-26 rest on is blob-identical at fresh HEAD
`5e2a182d83913362371493031fe8f3a0c3aa1d82`, and the root LICENSE
is unchanged. Moving the pin to HEAD would gain nothing on Jumi's
Android CPU route and would discard pin-level evidence for no
evidenced benefit, so NEW-PIN-CANDIDATE-NEEDS-REAUDIT is not
triggered. The audit target remains exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79`; fresh HEAD is a delta
note only, NEVER float HEAD. Rankings unchanged: llama.cpp
remains rank 1 GO-WITH-CONDITIONS at the pin, LiteRT-LM rank 2
(.litertlm-only, automaticToolCalling=false) and ORT GenAI rank 3
(ONNX-only, telemetry-off) unchanged; MediaPipe and
sherpa-onnx-as-runner NO-GO unchanged. Coexistence is NOT proven:
that still needs the later integration build. Nothing here
changes the build: no llama.cpp dependency, native library or
model asset entered the Gradle, fetch, workflow or runtime
configuration; the frozen wire, slice-17 loaded semantics,
slice-11 English exclusion and `THIRD_PARTY_NOTICES.md` (268170
bytes, SHA-256
c0845c0a41e44af46aa0c7cbb4bc0dd6c8aa6facfe57abc4103974c8a35cbda4,
root==asset) are untouched. Guarded by `test_beast_slice27.py`.
Not a device claim: no Pixel install/screenshot/log exists for
any of this; phone operation remains unproven until Rizvi's Pixel
step.

## Slice 28 — AUDIT-ONLY onnxruntime prebuilt provenance/source-level OpenMP evidence (2026-12-14)

Audit only. No candidate is vendored or integrated, nothing was
downloaded beyond small texts, no binary or tarball was fetched, no
candidate was built, and no APK was built locally in this slice. One
small text release asset (`deps.txt`, 6846 bytes) was read; no `.zip`,
`.aar` or `.so` body was downloaded or read. sherpa-onnx is already
Jumi's ASR/KWS runtime via `fetch_deps.sh` (the pinned AAR) — this
slice did not newly integrate sherpa-onnx. The shipped slot is still
honestly empty (loaded=False; `filesDir/models/jumi-1.gguf`, Kotlin
installs no runner), and still only smolagents 1.23.0 is actually
reused as a library. Not a device claim.

### Question and governing conditions

Slice 26 narrowed the sherpa-side OpenMP question to inside the
external prebuilt `libonnxruntime.so` 1.17.1: sherpa's own build chain
has zero OpenMP hits at pin v1.12.14, and that prebuilt is downloaded
from csukuangfj/onnxruntime-libs, so its internal linkage was unproven
either way. This slice audits that provenance chain at source level:
the exact ref sherpa's pin references, what that repo/tag actually
contains, whether any Android build recipe is evidenced there, what
the one upstream hop (microsoft/onnxruntime at the version those
scripts use) shows about OpenMP defaults, what thread settings sherpa
passes to ONNX Runtime sessions, and whether the shipped prebuilt's
license is already attributed in Jumi's notices/inventory. Binary
proof (`readelf -d` DT_NEEDED / nm on the actual `.so`) remains owed
in the later integration build regardless of these findings. Rankings
unchanged: llama.cpp remains rank 1 GO-WITH-CONDITIONS at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (slice-27 verdict KEEP-PIN;
fresh HEAD `5e2a182d83913362371493031fe8f3a0c3aa1d82` is delta only,
NEVER float HEAD, the audit target stays the pin; pin NOT moved in
this slice), LiteRT-LM rank 2 .litertlm-only
(`61c2248d536c4f7519490df43dae367baf0c38ef`), ORT GenAI rank 3
ONNX-only (`13c2f68d48ef6df293a54e16dee0622545dbfdd5`), MediaPipe and
sherpa-onnx-as-runner NO-GO. Coexistence is NOT proven.

### Step 0 — sherpa pin evidence for the exact provenance pointers

Bodies read at sherpa pin `26aa2fa93210376a89de3a65a1a4dd320c37f5e9`
(tag v1.12.14 re-verified this slice, 2025-09-18T07:09:10Z, LICENSE
Apache-2.0 blob `d645695673349e3947e8e5ae42332d0ac3164cd7`, 11358
bytes — delta none): `cmake/onnxruntime.cmake` (8620 bytes, blob
`801133f36246cb5de9a1b10f4884c4c0e98ae5ac`),
`build-android-arm64-v8a.sh` (8180 bytes, blob
`7de2e6815206da9f5b68d0386fcc75f1675f5e5d`),
`build-android-armv7-eabi.sh` (6549 bytes, blob
`e08b8855207e5d4cb3f2a05523e898d2be77ac95`) and
`.github/workflows/android.yaml` (10216 bytes, blob
`f550b386ccb78c88238ae053889f6c47d147c02e`), plus the local
`platform/android-voice/scripts/fetch_deps.sh` (SHERPA_VERSION
`1.12.14`, AAR by pinned SHA-256). Exact pointers evidenced, not
assumed: both Android scripts set `onnxruntime_version=1.17.1` and,
when `BUILD_SHARED_LIBS=ON` (the script default), download
`https://github.com/csukuangfj/onnxruntime-libs/releases/download/v${onnxruntime_version}/onnxruntime-android-${onnxruntime_version}.zip`
with `wget`, unzip it, and export
`SHERPA_ONNXRUNTIME_LIB_DIR=$dir/$onnxruntime_version/jni/arm64-v8a/`
(respectively `jni/armeabi-v7a/`) plus the headers dir;
`cmake/onnxruntime.cmake` then consumes that directory as an IMPORTED
shared library (`libonnxruntime.so`, falling back to static
`libonnxruntime.a` only when the shared file is absent). So the audit
target for Part A is exactly csukuangfj/onnxruntime-libs tag v1.17.1 —
verified, and the same ref slice 26 expected.

### Part A — csukuangfj/onnxruntime-libs at v1.17.1 (metadata + small texts)

Via GitHub API/raw only, one file at a time, no clone, no release
asset bodies downloaded except the small `deps.txt` text noted below:

- Tag `v1.17.1` resolves to commit
  `067e50a187992178764cf66faa38b79bdb92c71b` (2024-02-16T13:28:26Z,
  "disable auto build"). The GitHub release `v1.17.1` (published
  2024-02-29, target `master`) body cites PR #10 (fix building
  onnxruntime 1.17.0 shared lib for arm) — no Android recipe in the
  body.
- Recursive tree at the tag commit: 8 entries, truncated false —
  `README.md` (225 bytes, blob
  `972a8749a7d531bc28f8a1ff3f9a6eb4c26ceafb`), `.github/workflows/`
  with exactly five files (`arm-linux-gnueabihf.yaml` 7524,
  `ios.yaml` 25227, `macos-static.yaml` 7647, `windows-x64.yaml`
  7052, `windows-x86.yaml` 7072 bytes), and their parent trees.
  There is NO `LICENSE` file at this ref (contents listing shows
  only README + `.github`; the license endpoint returns 404 and the
  repo license is null), and NO `.so` binary is committed in the
  git tree at this ref — tree metadata only, bodies never fetched.
  The binaries exist as RELEASE ASSETS (metadata only, NOT
  downloaded): `onnxruntime-android-1.17.1.zip` 25166852 bytes, and
  the static variants `onnxruntime-android-arm64-v8a-static_lib-1.17.1.zip`
  160796563 bytes / `onnxruntime-android-armeabi-v7a-static_lib-1.17.1.zip`
  142124165 bytes, plus `deps.txt` 6846 bytes. README at the tag
  (225 bytes, read verbatim): "This repo provides pre-compiled
  onnxruntime shared and static libraries for various platforms.
  Please visit https://huggingface.co/csukuangfj/onnxruntime-libs/
  to download pre-compiled onnxruntime libraries."
- Build provenance at the tag: the five workflow files above are the
  whole recipe surface in the tree. A grep for OpenMP tokens
  (openmp, fopenmp, libgomp) across all 5 workflow files returned
  zero hits in every file, and a grep for `android` returned zero
  mentions in all 5. There is no Android workflow at tag v1.17.1
  (an `android-shared.yaml` exists only at later HEAD; it is not
  the 1.17.1 recipe and proves nothing about the shipped zip).
  The non-Android workflows do evidence the general upstream hop:
  `actions/checkout` of `microsoft/onnxruntime` at
  `ref: v${{ env.ONNXRUNTIME_VERSION }}` followed by
  `python3 ./tools/ci_build/build.py` with per-platform flags
  (e.g. arm-linux `--build_shared_lib --arm` + CMake system defines;
  macos `--use_xcode --osx_arch --build_apple_framework`; windows
  `--enable_msvc_static_runtime`) — none passes any OpenMP flag,
  because none mentions OpenMP at all. `deps.txt` (the one text
  asset read, 6846 bytes) is the upstream dependency manifest
  (abseil/eigen/flatbuffers/protobuf 21.12 etc. with URLs+SHA1s),
  consistent with an upstream microsoft/onnxruntime build, but it
  is a dependency list, not a build command.
- Part A conclusion: provenance is evidenced as far as "release
  assets of csukuangfj/onnxruntime-libs v1.17.1, produced by an
  upstream microsoft/onnxruntime v1.17.1 build" (assets + deps.txt
  + the other-platform workflows' checkout pattern). The exact
  Android build command/flags that produced
  `onnxruntime-android-1.17.1.zip` are NOT in the tag tree. The
  evidence chain ends at this missing Android build recipe hop —
  stated exactly, not filled by assumption.

### Part B — one upstream hop: microsoft/onnxruntime v1.17.1 defaults

Targeted reads at upstream tag `v1.17.1` -> commit
`8f5c79cb63f09ef1302e85081093a3fe4da1bc7d`; LICENSE is MIT, blob
`48bc6bb4996ac924359e8e28b9ae88970e5ed3fc`, 1073 bytes, SPDX MIT
(recorded for Part D; nothing bundled this slice).

- `tools/ci_build/build.py` (125965 bytes, blob
  `31f242cce1a2397256fe0b38844f823b158c1731`, read at the pin):
  grep for openmp returns 0 hits, and the `--use_*`/`--enable_*`
  argument list read contains no `--use_openmp` argument. Android
  support is present as `--android`, `--android_abi` (default
  `arm64-v8a`; choices armeabi-v7a/arm64-v8a/x86/x86_64),
  `--android_api` (default 27), `--android_sdk_path`,
  `--android_ndk_path`, `--android_cpp_shared`; the Android CMake
  block adds only the NDK toolchain file and `-DANDROID_PLATFORM` /
  `-DANDROID_ABI` / `-DANDROID_MIN_SDK` (plus `ANDROID_STL=c++_shared`
  only with `--android_cpp_shared`) — no OpenMP define.
- `cmake/CMakeLists.txt` (81968 bytes, blob
  `94d650f6852357786e0e669c6d1140fc18948e50`): openmp-word count 4 —
  `DNNL_OPENMP` compile definition inside
  `if (onnxruntime_USE_DNNL)` (that option defaults OFF),
  `set(USE_OPENMP gnu CACHE STRING "Only defined for TVM")` inside
  the TVM block, and two `/bert_ort/openmpi` path lines. There is
  NO `onnxruntime_USE_OPENMP` option. The threadpool-related option
  is `onnxruntime_USE_LOCK_FREE_QUEUE` ("Build with lock-free task
  queue for threadpool"), default OFF.
  `cmake/onnxruntime.cmake` (15778 bytes) and
  `cmake/adjust_global_compile_flags.cmake` (14650 bytes): zero
  openmp hits in each.
- MLAS threading at the pin
  (`onnxruntime/core/mlas/lib/threading.cpp`, 132 lines, read):
  in the normal ONNX Runtime build, `MlasExecuteThreaded` /
  `MlasTrySimpleParallel` / `MlasTryBatchParallel` dispatch through
  the ORT threadpool (`TrySimpleParallelFor` / `TryBatchParallelFor`);
  the "Fallback to OpenMP" comment branch is only for
  `BUILD_MLAS_NO_ONNXRUNTIME` standalone MLAS, and even there the
  code serializes. `include/onnxruntime/core/platform/threadpool.h`
  (4 openmp-word hits, all comments) and `threadpool.cc` (1 hit, a
  comment) describe OpenMP-built variants conditionally.
- Docs inconsistency recorded, not resolved: `docs/NotesOnThreading.md`
  at the same pin says the `--use_openmp` build switch chooses OpenMP
  for intra-op parallelism, but `build.py` at v1.17.1 has no such
  argument (0 openmp hits). The docs describe a mechanism the pinned
  build script does not expose.
- Part B answer, at source level only: in the upstream files read at
  v1.17.1, no OpenMP enable switch or default-on path is evidenced
  for an Android build — build.py would need an explicit switch
  that does not exist there, and the CMake default surface read has
  no OpenMP option. BUT because Part A found no Android build recipe
  at the ort-libs tag, which upstream command (if any) produced the
  shipped zip is not determinable from texts. OpenMP state is
  therefore recorded only at evidenced level with the hop where the
  chain ends: missing Android recipe in csukuangfj/onnxruntime-libs
  v1.17.1. This is NOT a binary-proven "no OpenMP" claim; the later
  integration build must still run `readelf -d` (DT_NEEDED for
  libgomp/libomp) and nm (`omp_*`/`GOMP_*`) on the actual AAR
  `libonnxruntime.so` per ABI.

### Part C — thread settings sherpa passes to ONNX Runtime sessions

Files read at sherpa pin: `sherpa-onnx/csrc/session.cc` (10341 bytes,
blob `a33594f0b57059cf98f087ced706fd8d7368b485`), `session.h`
(1246 bytes, blob `131023e8829a2c73e2f22b457cc7082fbff560aa`),
`provider.cc`, `provider.h`, `offline-recognizer.cc`,
`keyword-spotter.cc` (6 files searched for num_threads/intra/inter
settings). Evidenced: `GetSessionOptionsImpl` in session.cc sets
BOTH `sess_opts.SetIntraOpNumThreads(num_threads)` and
`sess_opts.SetInterOpNumThreads(num_threads)` with the same
caller-supplied value — sherpa does not leave inter-op at the ORT
default; it mirrors intra-op. Jumi's own callers set that one value
per recognizer: OfflineRecognizer `numThreads = THREADS` with
`THREADS = 2` (`JumiAsr.kt`), KeywordSpotter
`OnlineModelConfig.numThreads = 1` (`KwsEngine.kt`). So as
code-evidenced (not runtime-claimed): ASR sessions are created with
intra=2/inter=2 and KWS sessions intra=1/inter=1 when Jumi loads
them. No claim is made about actual runtime thread behavior; the
later sequential-use thread proof must account for sherpa setting
inter-op equal to its intra-op value for both recognizers.

### Part D — notices/inventory attribution for the shipped prebuilt (read-only)

Checked current wording, changed nothing: grep over
`THIRD_PARTY_NOTICES.md` for `libonnxruntime`, `onnxruntime-libs`
and `1.17.1` returns zero hits — the notices bundle sherpa-onnx
1.12.14 Apache-2.0 full text (Appendix 2) and a sherpa AAR table
row, but no row, identifier or text for the prebuilt ONNX Runtime
`libonnxruntime.so` that the sherpa AAR carries into Jumi's APK.
`docs/DEPENDENCY_LICENSE_INVENTORY.md` records the provenance in
prose (slice-25/26 records: external prebuilt onnxruntime 1.17.1
from csukuangfj/onnxruntime-libs) but its license table row for
what Jumi ships lists only sherpa-onnx Apache-2.0; the prebuilt's
MIT license is not recorded there either (identifier-only attribution
also absent). Exact current state: provenance recorded in inventory
prose, license attribution for the prebuilt MISSING in both files.
Gap recorded as a later-integration-slice obligation: when the
merged-APK `.so` listing is confirmed in the integration build, add
the upstream ONNX Runtime MIT text (microsoft/onnxruntime v1.17.1
LICENSE, blob `48bc6bb4996ac924359e8e28b9ae88970e5ed3fc`, 1073 bytes,
SPDX MIT — evidenced in Part B) plus a notices table row identifying
the prebuilt `libonnxruntime.so`. This slice does NOT edit
`THIRD_PARTY_NOTICES.md` (unchanged: 268170 bytes, SHA-256
c0845c0a41e44af46aa0c7cbb4bc0dd6c8aa6facfe57abc4103974c8a35cbda4,
root==asset).

### Not-read list (explicit)

No `.so`, `.aar` or `.zip` body was downloaded or read (release
asset sizes are API metadata only); the one text asset read was
`deps.txt` (6846 bytes). Nothing was cloned and nothing was built.
Upstream microsoft/onnxruntime was read only in the targeted files
named above (build.py, root CMake, two cmake files, MLAS
threading.cpp, two threadpool files by grep, two docs by grep) —
not the whole repo. The ort-libs later-HEAD `android-shared.yaml`
body was NOT read as a 1.17.1 recipe (its existence at later HEAD
was noted from the tree listing only). No model file was touched.

### Carried conditions (unchanged, still gating the integration slice)

Slice-24 abort design: callback+data installed BEFORE decode, flip
only the pointed-to Jumi atomic deadline mid-flight, polled per
computed CPU graph node, return 2 = abandonment, never the fatal
ggml_abort path; condition (a) timeout/abort must be proven in the
later integration slice else no-go — this audit does not satisfy
it. Slice-21 ctx-clamp bug (example logs enforcing trained ctx but
assigns unclamped) must not be copied. Sampler defaults (top_k = 40,
top_p = 0.95, min_p = 0.05, temp = 0.80) are silently inherited by
the example route — the later slice sets the full sampling explicit
(top_k = 40 silently inherited; later explicit). Slice-23 KleidiAI
Apache-2.0 + BSD-3-Clause texts with the shipped-file split
undetermined and the GGML_CPU_KLEIDIAI OFF fallback recorded —
condition (c) resolves from the real build. Chat template
GGUF-internal at the bridge level, real Jumi-1 GGUF unproven —
condition (b). File-lock goes with the download trim (slice 24),
symbol proof owed in the real build. Slice-25/26 coexistence
obligations stand, now narrowed as recorded here (sherpa build chain
zero OpenMP hits; ort-libs v1.17.1 tag has no Android recipe and no
LICENSE; upstream v1.17.1 files read show no OpenMP enable
switch/default; binary DT_NEEDED/nm check on libonnxruntime.so still
owed regardless; prebuilt MIT attribution gap owed); armeabi-v7a
options prepared in slice 26, no decision implemented; APK delta to
be measured against the lite baseline 93337881 bytes (slice-27 CI
run 49172428939). this slice did not newly integrate sherpa-onnx
(already the ASR/KWS runtime via fetch_deps at v1.12.14).

### Verdict

Source-level OpenMP evidence narrowed, not binary-proven. Sherpa's
pin downloads onnxruntime-android-1.17.1 from
csukuangfj/onnxruntime-libs tag `v1.17.1` (commit
`067e50a187992178764cf66faa38b79bdb92c71b`), whose git tree contains
no LICENSE, no committed `.so` and no Android build recipe — the
evidence chain ends at that missing Android build recipe hop.
Upstream microsoft/onnxruntime v1.17.1 (commit
`8f5c79cb63f09ef1302e85081093a3fe4da1bc7d`, LICENSE MIT blob
`48bc6bb4996ac924359e8e28b9ae88970e5ed3fc` 1073 bytes) shows no
OpenMP enable switch/default in the files read (build.py 0 openmp
hits, no onnxruntime_USE_OPENMP option). Sherpa sets both intra-op
and inter-op thread counts to its single caller num_threads (Jumi:
ASR 2, KWS 1). The prebuilt's MIT attribution is missing from
notices/inventory and becomes a later-integration-slice obligation;
`THIRD_PARTY_NOTICES.md` is untouched this slice. Rankings
unchanged: llama.cpp remains rank 1 GO-WITH-CONDITIONS at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (KEEP-PIN stands; fresh
HEAD delta only, NEVER float HEAD), LiteRT-LM rank 2
(.litertlm-only, automaticToolCalling=false) and ORT GenAI rank 3
(ONNX-only, telemetry-off) unchanged; MediaPipe and
sherpa-onnx-as-runner NO-GO unchanged. Coexistence is NOT proven:
that still needs the later integration build, including the
readelf/nm check on the actual libonnxruntime.so. No candidate is
vendored or integrated; nothing here changes the build: no
onnxruntime-libs dependency, native library or model asset entered
the Gradle, fetch, workflow or runtime configuration; the frozen
wire, slice-17 loaded semantics, slice-11 English exclusion and
`THIRD_PARTY_NOTICES.md` (268170 bytes, SHA-256
c0845c0a41e44af46aa0c7cbb4bc0dd6c8aa6facfe57abc4103974c8a35cbda4,
root==asset) are untouched. Guarded by `test_beast_slice28.py`.
Not a device claim: no Pixel install/screenshot/log exists for any
of this; phone operation remains unproven until Rizvi's Pixel step.

## Slice 29 — IMPLEMENTATION prebuilt ONNX Runtime MIT attribution in bundled notices (2026-12-14)

Implementation (license attribution only). No new component is
integrated, no runtime/Kotlin/Gradle/fetch configuration changes, no
`.zip`/`.so`/model/tarball was downloaded, nothing was built beyond
the existing CI, and sherpa-onnx is not newly integrated (already
Jumi's ASR/KWS runtime via `fetch_deps.sh` at v1.12.14). This slice
closes only the slice-28 Part D attribution gap for a prebuilt Jumi
already ships. The shipped slot is still honestly empty
(loaded=False; `filesDir/models/jumi-1.gguf`, Kotlin installs no
runner), and still only smolagents 1.23.0 is actually reused as a
library. Not a device claim.

### Scope

Bundle the upstream ONNX Runtime MIT license text for the prebuilt
1.17.1 `libonnxruntime.so` that the sherpa-onnx pin consumes, in root
`THIRD_PARTY_NOTICES.md` (Platform components table row + Appendix 2
section after the sherpa-onnx Apache-2.0 record, kept intact and
distinct) and in the byte-identical bundled asset
`platform/android-voice/app/src/main/assets/third_party_notices.md`.
Record the same attribution in `docs/DEPENDENCY_LICENSE_INVENTORY.md`
(section 3 prebuilt row + slice-29 record + section 5 guard). Guard it
with `test_beast_slice29.py`, wired into CI after slice 28. This slice
does NOT re-audit provenance beyond the slice-28 evidence reused
below, integrate any component, convert English ASR, move any pin, or
claim coexistence or device operation.

### Exact fetch verification

Fetched ONLY the single upstream LICENSE text at exact
microsoft/onnxruntime v1.17.1 commit `8f5c79cb63f09ef1302e85081093a3fe4da1bc7d` via raw GitHub (slice 28
evidence reused, not redone: sherpa pin `26aa2fa93210376a89de3a65a1a4dd320c37f5e9` scripts set
`onnxruntime_version=1.17.1` and download
`onnxruntime-android-1.17.1.zip` from csukuangfj/onnxruntime-libs tag
v1.17.1 commit `067e50a187992178764cf66faa38b79bdb92c71b`; that tag tree has no LICENSE, no
committed `.so` and no Android build recipe — the chain ends there).
Fetched bytes verified before bundling: 1073 bytes, git blob SHA-1
`48bc6bb4996ac924359e8e28b9ae88970e5ed3fc` (matches the required blob exactly), SHA-256
`2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c`. No other file was fetched.

### Notices change

Root `THIRD_PARTY_NOTICES.md` gained (a) a Platform components table
row identifying the prebuilt ONNX Runtime 1.17.1 `libonnxruntime.so`
as consumed by the sherpa-onnx pin via the csukuangfj/onnxruntime-libs
v1.17.1 release, MIT upstream, and (b) an Appendix 2 section
"Full license text: prebuilt ONNX Runtime 1.17.1 `libonnxruntime.so`"
immediately after the sherpa-onnx 1.12.14 Apache-2.0 full text and
before Appendix 3, reproducing the upstream MIT text verbatim. The
entry states the evidenced facts only: upstream MIT text bundled for
the prebuilt as consumed; the ort-libs tag itself has no LICENSE/
Android recipe (slice 28); binary-internal provenance of the shipped
`.so` is still unproven (readelf/nm still owed in the later
integration build). It does NOT claim the csukuangfj/onnxruntime-libs
repository is MIT-licensed as a repo. The bundled asset was rewritten
byte-identical from the root file (root==asset, `cmp` clean). New
notices size 271097 bytes, SHA-256 `ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5` (was
268170 bytes before this slice; historical slice records keep their
then-current hashes). Prior notices-hash guards in
`test_beast_slice15.py` through `test_beast_slice28.py` were minimally
updated to the new recorded state with a slice-29-supersedes comment
for that hash guard only; no other prior guard was weakened, and all
prior verdict wording (coexistence NOT proven, EN excluded, OpenMP
binary proof owed, KEEP-PIN) stands.

### What did not change

No runtime, Kotlin, Gradle or `fetch_deps.sh` change; no new
dependency, `.so`, `.gguf` or runner token entered the Gradle, fetch,
workflow or runtime surfaces (baseline grep at slice start: zero hits
for onnxruntime-libs/libonnxruntime-style tokens in those surfaces);
no pin moved (llama.cpp pin `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN stands, sherpa pin
unchanged); the frozen spoken/status/pending_token wire, slice-17
loaded semantics (loaded=False shipped slot; loaded requires runner +
valid manifest + file present), slice-24 abort wording (callback+data
BEFORE decode, condition (a) still owed), slice-11 EN exclusion and
the 9-entry `ASSET_SHA256SUMS.txt`, and the sherpa-onnx Apache-2.0
Appendix 2 record are all unchanged.
Carried conditions also unchanged: sampler top_k = 40 silently
inherited (later explicit), chat-template condition (b), KleidiAI
condition (c), and the slice-21 ctx unclamped bug to avoid.

### Verdict

Attribution closed, integration unchanged. The bundled notices now
attribute the already-shipped prebuilt ONNX Runtime 1.17.1
`libonnxruntime.so` to upstream microsoft/onnxruntime MIT (commit
`8f5c79cb63f09ef1302e85081093a3fe4da1bc7d`, LICENSE blob `48bc6bb4996ac924359e8e28b9ae88970e5ed3fc`, 1073 bytes, SHA-256 `2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c`),
with the ort-libs repo itself not claimed MIT-licensed and
binary-internal provenance still unproven. Rankings unchanged:
llama.cpp remains rank 1 GO-WITH-CONDITIONS at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (KEEP-PIN stands; pin NOT moved, NEVER float HEAD),
LiteRT-LM rank 2 (pin `61c2248d536c4f7519490df43dae367baf0c38ef`,
.litertlm-only, automaticToolCalling=false) and ORT GenAI rank 3
(pin `13c2f68d48ef6df293a54e16dee0622545dbfdd5`, ONNX-only,
telemetry-off) unchanged; MediaPipe and
sherpa-onnx-as-runner NO-GO unchanged. Coexistence is NOT proven;
that still needs the later integration build, including the readelf/
nm check on the actual `libonnxruntime.so`. Guarded by
`test_beast_slice29.py`. Not a device claim: no Pixel
install/screenshot/log exists for any of this; phone operation
remains unproven until Rizvi's Pixel step.
## Slice 30 — AUDIT-ONLY LiteRT-LM pin-vs-fresh-HEAD delta assessment (2026-12-14)

Audit only. This slice applies the slice-27 pin-vs-fresh-HEAD delta
method to the rank-2 alternative LiteRT-LM. Precise wording: no
candidate is vendored or integrated, no SDK, model, AAR, tarball or
`.so` was downloaded, nothing was built beyond the existing CI, and
sherpa-onnx did not newly integrate — sherpa remains Jumi's existing
ASR/KWS runtime via `fetch_deps.sh`, not a newly integrated runner.
The shipped Jumi slot is still honestly empty (loaded=False;
`filesDir/models/jumi-1.gguf`, Kotlin installs no runner, and loaded
requires runner + valid manifest + file present per slice 17), and
still only smolagents 1.23.0 is actually reused as a library. Not a
device claim.

### Pin and fresh HEAD (both re-verified 2026-12-14)

Audit target remains the exact slice-19 pin
`61c2248d536c4f7519490df43dae367baf0c38ef` (2026-12-13T13:14:36Z,
"Make Tokenizer::TextToTokenIds const."), re-verified unchanged via
the GitHub API at audit time. LICENSE at the pin: Apache-2.0 blob
`261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64`, 11357 bytes.

Fresh `main` HEAD resolved at audit time (not assumed) is
`4491d04ab93a83543d997944540b3a8f503eb712`
(2026-12-13T22:20:47Z, "Remove the unused FST constraint provider,
protos, testdata, and build flags."). Fresh HEAD is delta only,
never the audit target: NEVER float HEAD, HEAD is never
floated/adopted/targeted, and the pin is NOT moved in this slice
regardless of the verdict (pin NOT moved).

Compare API `pin...HEAD`: status ahead, ahead_by 3, behind_by 0,
total_commits 3, files 50 (compare files 50, no truncation state
reported beyond the file list itself; corroborated by the
recursive-tree diff below, whose blob delta is also exactly 50).
The 3 commits are:
`644308d784aed7e670f1705fbc8f407ed85938f0`
(2026-12-13T21:45:44Z, "Purge legacy GemmaModelConstraintProvider
prebuilt binaries and FST provider paths."),
`73da6b250a1dbcf467a02ae22e055231b3110fea`
(2026-12-13T22:11:43Z, "Add --experimental_gpu_kernel_batch_size to
litert_lm_main and litert_lm_advanced_main to configure periodic GPU
flushes."), and
`4491d04ab93a83543d997944540b3a8f503eb712` (HEAD, above).

### Recursive-tree blob diff (corroboration)

Recursive tree at the pin: 2445 entries, truncated false.
Recursive tree at fresh HEAD: 2424 entries, truncated false
(truncated false both). Blob delta: 17 removed blobs and 33 modified
blobs (50 blob paths total, matching compare files 50 exactly), plus
21 removed tree entries and 24 changed common tree objects. Zero
entries exist only at HEAD.

Removed blobs (17, all FST/GemmaModelConstraintProvider purge):
`cmake/patches/stubs/gemma_model_constraint_provider.cc`,
`prebuilt/android_arm64/libGemmaModelConstraintProvider.so`,
`prebuilt/android_x86_64/libGemmaModelConstraintProvider.so`,
`prebuilt/ios_arm64/BUILD`,
`prebuilt/ios_arm64/libGemmaModelConstraintProvider.dylib`,
`prebuilt/ios_sim_arm64/BUILD`,
`prebuilt/ios_sim_arm64/libGemmaModelConstraintProvider.dylib`,
`prebuilt/linux_arm64/libGemmaModelConstraintProvider.so`,
`prebuilt/linux_x86_64/libGemmaModelConstraintProvider.so`,
`prebuilt/macos_arm64/libGemmaModelConstraintProvider.dylib`,
`prebuilt/windows_arm64/libGemmaModelConstraintProvider.dll`,
`prebuilt/windows_arm64/libGemmaModelConstraintProvider.lib`,
`prebuilt/windows_x86_64/libGemmaModelConstraintProvider.dll`,
`prebuilt/windows_x86_64/libGemmaModelConstraintProvider.lib`,
`runtime/components/constrained_decoding/fst_constraint_config.h`,
`runtime/components/constrained_decoding/gemma_model_constraint_provider.h`,
`runtime/components/constrained_decoding/proto/BUILD`.

Modified blobs (33, native C++/build/test only):
`.github/workflows/ml-ci-build.yml`, `build_config/BUILD`,
`c/engine_test.cc`, `cmake/packages/litert_lm/CMakeLists.txt`,
`python/litert_lm/BUILD`,
`runtime/components/constrained_decoding/BUILD`,
`runtime/components/constrained_decoding/CMakeLists.txt`,
`runtime/components/constrained_decoding/constrained_decoder_test.cc`,
`runtime/components/constrained_decoding/constraint_provider_config.h`,
`runtime/components/constrained_decoding/external_constraint_provider_test.cc`,
`runtime/conversation/BUILD`,
`runtime/conversation/conversation_test.cc`,
`runtime/conversation/model_data_processor/BUILD`,
`runtime/conversation/model_data_processor/function_gemma_data_processor.cc`,
`runtime/conversation/model_data_processor/function_gemma_data_processor.h`,
`runtime/conversation/model_data_processor/gemma3_data_processor.cc`,
`runtime/conversation/model_data_processor/gemma3_data_processor.h`,
`runtime/conversation/model_data_processor/gemma3_data_processor_test.cc`,
`runtime/conversation/model_data_processor/gemma4_data_processor.cc`,
`runtime/conversation/model_data_processor/gemma4_data_processor.h`,
`runtime/conversation/model_data_processor/gemma4_data_processor_config.h`,
`runtime/conversation/model_data_processor/gemma4_data_processor_test.cc`,
`runtime/conversation/model_data_processor/gemma_data_processor.bzl`,
`runtime/engine/engine_settings.cc`,
`runtime/engine/engine_settings.h`,
`runtime/engine/engine_settings_test.cc`,
`runtime/engine/litert_lm_advanced_main.cc`,
`runtime/engine/litert_lm_lib.cc`, `runtime/engine/litert_lm_lib.h`,
`runtime/engine/litert_lm_lib_test.cc`,
`runtime/engine/litert_lm_main.cc`, `runtime/engine/shared_flags.cc`,
`runtime/engine/shared_flags.h`.

### Jumi-relevant paths: blob-identical pin vs HEAD

Every Jumi-relevant path from slice 19 is blob-unchanged
(blob-identical pin vs HEAD; unchanged files evidenced by blob
identity, NOT re-read):

- LICENSE blob `261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64` (11357 bytes,
  SPDX Apache-2.0 also at HEAD; contents API at HEAD returns the same
  sha/size).
- Kotlin `Engine.kt` blob
  `ed56d517d44cc50f5b19913c0e76eadd28771c37`.
- Kotlin `Conversation.kt` blob
  `aa4a9d38b06014f15c185fdb28ab6323ccf381c1`.
- Kotlin `Session.kt` blob
  `a6aebfdb76a22c19d6e47e998b50af524d40f6d1`.
- Kotlin `Config.kt` blob
  `3f9953b5c893da36c591349263c254409927cb07`.
- Kotlin `Message.kt` blob
  `e59fab0e6942876d34bfed611026428f1139e242`.
- Kotlin `Tool.kt` blob
  `13c1bbe319579f2d8d631ffaa7ff71c2191ecc1a`.
- Kotlin `ResponseFormat.kt` blob
  `61c859faaa227706c5e146f5dcf0b3e61487055c`.
- Kotlin `NativeLibraryLoader.kt` blob
  `3516b25c55ec6a2c30c79a0d8280750db662f759` (litertlm_jni naming
  unchanged: JNI_LIBNAME "litertlm_jni" surface is in this unchanged
  file and in `LiteRtLmJni.kt` blob
  `d2bfa01a9cb8f71b8679cdf200d740cedd19bf88`).
- All 22 `.kt` files in the pin tree are blob-identical at HEAD
  (including `ExperimentalFlags.kt` blob
  `87548c1709ad8e54dea1beb7a6c565ed7917bee1` and `ToolChoice.kt` blob
  `5cc037481d1e11dbd3ef5ce6b3d5842cf460d48d`): zero `.kt` paths in the
  compare file list.
- `docs/api/kotlin/getting_started.md` blob
  `fb1722e1422c801eba12ad3a55af11c3be5f7390` (Maven coordinate
  com.google.ai.edge.litertlm:litertlm-android, .litertlm format and
  tool-calling guidance unchanged by blob identity).
- `agents/skills/create-litert-lm-android-demo-app/references/dependency_maven_integration.md`
  blob `c52ec2475f74c5dca7c6a5d2108114362ee99aae`.
- Kotlin `BUILD` blob `bfe625b2377258b3a72793042879bb0a5f5c2004` and
  `jni/BUILD` blob `bde2ce031d43431d17408171479d32fe462f01ab`
  (both unchanged; the changed BUILD files listed above are native
  `runtime/`, `build_config/`, `cmake/` and `python/` BUILD files,
  not the Kotlin/JNI BUILD files).
- `prebuilt/android_arm64/BUILD` blob
  `99ac1acde9865618a02b77679f4f29142650f606` (736 bytes) is itself
  unchanged, even though the `libGemmaModelConstraintProvider.so`
  beside it was removed at HEAD. Slice 19 read that BUILD at the pin
  (it exported that lib plus libwebgpu_dawn.so); its body was NOT
  re-read at HEAD in this slice. Recorded honestly: the in-repo
  Bazel prebuilt route at HEAD is therefore not evidenced as working
  by this delta — one more reason never to float HEAD — while the
  documented Maven route below is unchanged by blob identity.

### Per-surface answers vs slice-19 conditions

- automaticToolCalling default risk: unchanged. `Config.kt` and
  `Conversation.kt` are blob-identical, so automaticToolCalling still
  defaults to true and still auto-executes model tool calls via
  ToolManager.execute in-library in the default configuration. The
  slice-19 gate condition stands exactly: any later integration must
  force automaticToolCalling=false with an empty tools list by
  construction, treat toolCalls strictly as proposals through Jumi
  gates, and never wire ToolManager.execute to real tools.
- cancel/timeout surface: unchanged. `Conversation.kt`/`Session.kt`
  are blob-identical (cancelProcess still exists; generate/stream
  signatures unchanged by blob identity). Still no Kotlin timeout API
  is evidenced in the delta (no new timeout/cancel API): slice 19
  grepped the Kotlin files read for timeout with zero hits, and blob
  identity means that evidence carries to HEAD. A wall-clock timeout
  remains caller wrapper code around cancelProcess() (slice-19
  condition 5 stands).
- Maven exact-pin route: unchanged. Both Maven docs are
  blob-identical, so the documented coordinate
  com.google.ai.edge.litertlm:litertlm-android (and -jvm twin) from
  maven.google.com is unchanged, still documented with floating
  latest.release upstream. For Jumi the slice-19 condition stands:
  pin an exact version, never latest.release, and check
  Kotlin-metadata compatibility then. The published Maven artifact
  itself was not read or downloaded in this slice (unchanged from
  slice 19's limit).
- .litertlm single-file + chatTemplate override: unchanged.
  `Engine.kt`/`Config.kt`/`Message.kt` and getting_started.md are
  blob-identical: modelPath is still a single .litertlm file
  (tokenizer inside, fixture-evidenced per slice 19), and
  ConversationConfig.chatTemplate (String override) /
  SessionConfig.applyPromptTemplate are unchanged by blob identity.
- SamplerConfig bounds: unchanged. `Config.kt` blob-identical:
  SamplerConfig(topK, topP, temperature, seed),
  ConversationConfig.maxOutputToken, SessionConfig.maxOutputTokens
  and EngineConfig.maxNumTokens carry over exactly; no new bounds
  surface in the delta.
- LICENSE/SPDX: unchanged. LICENSE blob
  `261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64`, 11357 bytes, identical
  at pin and HEAD; SPDX Apache-2.0 at HEAD per the license API.
- Network/telemetry tokens in Kotlin files read: unchanged for the
  Kotlin layer. Slice 19 grepped the Kotlin files actually read
  (http/url/telemetry/analytics/socket/OkHttp: zero hits besides
  license-header links; files searched are the slice-19 read list).
  All 22 `.kt` files are blob-identical at HEAD, so no new Kotlin
  network/telemetry token can have entered the Kotlin layer in this
  delta. Honest limit unchanged: native C++ bodies were NOT read in
  slice 19 or here, so absence of network/telemetry inside the native
  library is NOT proven.

### What the delta actually changed (native only)

The 3-commit delta is a native purge plus a CLI flag: (a) removal of
the legacy GemmaModelConstraintProvider prebuilt binaries, FST
constraint provider headers/proto/stub and related build flags
(commits 1 and 3, including the Gemma3/Gemma4/FunctionGemma data
processor and constrained-decoding BUILD/CMake/test changes listed
above); (b) `--experimental_gpu_kernel_batch_size` added to the
native CLI mains `litert_lm_main`/`litert_lm_advanced_main` via
`engine_settings`/`shared_flags`/`litert_lm_lib` (commit 2). None of
these paths is a Kotlin API, the LICENSE, or the Maven/getting-started
docs, and none changes any slice-19 per-surface answer above. The
Kotlin constrained-decoding surface (`ResponseFormat.kt`, `Config.kt`,
`ExperimentalFlags.kt`) is blob-identical, so the Kotlin API gate is
unchanged; if a later integration slice wanted the removed native
FST/Gemma constraint-provider route specifically, that route changed
and would need its own re-audit then — Jumi's slice-19 rank-2
conditions do not depend on it (text-only, automaticToolCalling=false,
bounded generation, no FST provider required). No slice-19 condition
is invalidated by this delta, and no slice-19 statement is
contradicted by it: no correction to slice 19 is needed beyond this
delta record (history is not rewritten).

### Explicit not-read list

No file bodies at fresh HEAD were read. Changed native bodies were
NOT read (constrained_decoding, data processors, engine_settings,
litert_lm_lib/main, shared_flags, BUILD/CMakeLists bodies at HEAD);
unchanged relevant files were NOT re-read (blob identity is the
evidence). Also not read/downloaded, unchanged from slice 19: native
C++ runtime/schema/tokenizer bodies, jni/litertlm.cc, model files,
the published Maven artifact/AAR, any .so/.dylib/.dll binary (the
removed prebuilt binaries were listed by tree entry only, never
fetched). Method: GitHub API/raw metadata only, no clone, own temp
deleted immediately after use.

### What did not change

No notices edit: `THIRD_PARTY_NOTICES.md` is untouched at its
slice-29 state (271097 bytes, SHA-256
`ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`,
root==asset). No runtime, Kotlin, Gradle or `fetch_deps.sh` change;
no LiteRT-LM dependency or token entered the Gradle, fetch, workflow
or runtime surfaces (baseline grep at slice start: zero hits for
litertlm/LiteRtLmJni/com.google.ai.edge-style tokens in those
surfaces); no pin moved (llama.cpp pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN from slice 27
stands, LiteRT-LM pin `61c2248d536c4f7519490df43dae367baf0c38ef`
unchanged). The frozen spoken/status/pending_token wire, slice-17
loaded semantics (loaded=False shipped slot), slice-24 abort wording
(callback+data installed BEFORE decode, condition (a) timeout/abort
must be proven in the later integration slice else no-go; this audit
does not satisfy it), slice-11 EN exclusion and the 9-entry
`ASSET_SHA256SUMS.txt` are all unchanged. Carried llama.cpp
conditions also unchanged: sampler top_k = 40 silently inherited
(later explicit), chat-template condition (b), KleidiAI
condition (c), and the slice-21 ctx unclamped bug to avoid. APK
delta measurement vs the lite baseline 93339862 bytes (slice 29) is
still owed in any later integration slice.

### Verdict: KEEP-PIN

KEEP-PIN. The pin-vs-HEAD delta (ahead_by 3, files 50) has zero
Jumi-relevant Kotlin, LICENSE, Maven-doc or Kotlin-BUILD changes:
all 22 `.kt` blobs, LICENSE, getting_started.md,
dependency_maven_integration.md and the Kotlin/JNI BUILD blobs are
blob-identical pin vs HEAD, and every slice-19 per-surface answer
(automaticToolCalling default risk, cancel/no-timeout surface, Maven
exact-pin route, .litertlm + chatTemplate, SamplerConfig bounds,
LICENSE/SPDX, Kotlin network/telemetry greps) carries over exactly.
The changed surface is native-only (FST/Gemma constraint-provider
purge + `--experimental_gpu_kernel_batch_size` CLI flag) and
invalidates no slice-19 condition; NEW-PIN-CANDIDATE-NEEDS-REAUDIT is
not triggered. Pin NOT moved regardless of verdict; fresh HEAD
`4491d04ab93a83543d997944540b3a8f503eb712` is never floated/adopted/
targeted, and adopting it (or any newer HEAD) later would still need
its own re-audit, including the native constrained-decoding and
Bazel-prebuilt changes recorded above. Rankings unchanged:
llama.cpp remains rank 1 GO-WITH-CONDITIONS at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79`, LiteRT-LM remains rank 2
GO-WITH-CONDITIONS .litertlm-only at pin
`61c2248d536c4f7519490df43dae367baf0c38ef` (automaticToolCalling=false
condition stands), ORT GenAI rank 3 ONNX-only at pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` unchanged; MediaPipe and
sherpa-onnx-as-runner NO-GO unchanged. Coexistence is NOT proven;
that still needs the later integration build. Guarded by
`test_beast_slice30.py`. Not a device claim: no Pixel
install/screenshot/log exists for any of this; phone operation
remains unproven until Rizvi's Pixel step.

## Slice 31 — ONNX Runtime GenAI pin-vs-fresh-HEAD delta assessment (2026-12-14)

Audit only. This slice repeats the slice-27 (llama.cpp) and slice-30
(LiteRT-LM) pin-freshness check for the rank-3 runner alternative,
ONNX Runtime GenAI. Precise wording: no candidate is vendored or
integrated, no SDK, model or AAR was downloaded, the shipped Jumi
slot is still honestly empty (loaded=False), loaded now requires
the model file to be present (slice 17), and still only
smolagents 1.23.0 is actually reused as a library in Jumi.
Method: GitHub API/raw metadata only, no clone, own temp under
/tmp/ort31 deleted after use.

### Pin, fresh HEAD, and license (re-verified 2026-12-14)

Fresh HEAD is exactly the pin. Canonical repo
microsoft/onnxruntime-genai, default branch main: the branch
commit at audit time is
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`
(2026-12-13T06:08:22Z, "Add OgaLoadImagesFromPixels for decoded
image input (#3022)"), which is exactly the slice-20 pin, so the
delta is zero by construction. Pin re-verified unchanged: same
SHA, same committer date and message as slice 20 recorded.
LICENSE at the pin and at HEAD (the same commit): MIT blob
`9e841e7a26e4eb057b24511e7b92d42b257a80e5`, 1141 bytes, SPDX MIT,
identical at pin and HEAD. `VERSION_INFO` blob
`10b5067180b8adb297628032ffb17d11a7b6bd4a`, 10 bytes, body
`0.20.0-dev` with no trailing newline (the only body fetched in
this slice, via raw at the pin/HEAD commit; a development HEAD,
not a release tag). Latest release context at audit time:
`v0.20.0` (published 2026-11-14T21:20:28Z), unchanged from slice
20; recorded for context only, it is not targeted, adopted or
floated.

### Delta evidence: zero

Compare API pin...HEAD: status identical, ahead_by 0,
behind_by 0, total_commits 0, files 0, no commits, no truncation
question arises. Recursive-tree blob diff corroborates:
1968 entries at the pin and 1968 entries at HEAD, truncated
false both; 0 only-pin blobs, 0 only-HEAD blobs, 0 changed
blobs — the trees are the same tree because the commits are the
same commit. There are therefore no changed paths to list and
no slice-20 statement can have been contradicted by upstream
movement. Jumi-relevant paths from slice 20 are blob-unchanged
(blob-identical, not merely similar): LICENSE blob above; Model.java blob
`558bb2593e486a320d740f2d009735dbdb7b6b2d`; Config.java blob
`1b9aa83141e88ea411270c7544488010b57ecf51`; GeneratorParams.java
blob `9e9f820ec1a43504104c16d6edb46e20077d8f1b`; Generator.java
blob `946ed15d9f89b16dee69c7ad3eb4c6e0d364dde4`; Tokenizer.java
blob `03f20f963b8ba8f930f902ff721ad475e9259ead`; GenAI.java blob
`09f102ee5f97f7cd6daf0a2cd5896c5cdb9d4e18`; SimpleGenAI.java blob
`8939dbea3d7c3159a0e6fb3314f857e089d3e4fd`; TelemetryInitializer.java
blob `fc045295807ed9cd6f562d6893c23a30b10e1172`;
android_telemetry_bridge.cpp blob
`c2dcfb15d0c8008206ebe71fe92177091eafb911`; src/java/README.md
blob `f02a92414ad3caeb560447a34f47a38739d40410`; the empty
library manifest src/main/AndroidManifest.xml blob
`94cbbcfc396aca20240417158bac4d52ba4e1a14` and the telemetry
manifest src/main/android/AndroidManifest.xml blob
`e6c9af9029f02793dec29c3a30767c19316e9c9f`; AndroidBuild.md blob
`69a7521810a681f3ccbd6e46fdd190e4cb0f1d93`; build-android.gradle
blob `d46a30d7e1dd0d5987e1b66dded924758d0a06f2`; src/java/build.gradle
blob `a5c75bccec9ad50f8c20b4191cd627ad70d74304`; the test-android
build.gradle blobs `b340b013a6b6cc04fb56805a72d463b87ead9e8c`
(app) and `d7672e1e15a30278e2ff09701d32bab4cf2f7bd2` (root);
build_aar_package.py blob
`682c86206e556a4e94819c6dbbc488789d6515ab`; GenerationTest.java
blob `f9a7ffe5e3d814026f79a6035afe1d314756be0e`;
GeneratorParamsTest.java blob
`3806b4775e2e1ae71f54b24e85bc55c30e539d74`. The tree still
carries 56 genai_config.json paths at pin and HEAD (each side),
unchanged.

### Per-surface answers vs slice 20

Because HEAD is the identical commit, every slice-20 answer
carries over exactly by blob identity; nothing below was
re-read at HEAD (see the not-read list).

- Cancel/abort/timeout in the Java layer: still zero hits for
  cancel/abort/timeout/interrupt across the Java API and tests
  read in slice 20, and still no cancel/abort/timeout API in
  that layer; any new API would have changed a blob, and none
  changed.
- Grammar/tool-execution API in the Java bodies: still none
  beyond token-id getters — getBotTokenId()/getEotTokenId()
  returning data ids (or -1) are still the only tool-related
  tokens in the Java API read in slice 20; no grammar or
  tool-execution surface appeared.
- Telemetry-off route: unchanged — the --no_telemetry AAR build
  flag in build_aar_package.py, no TelemetryInitializer
  provider and no INTERNET or ACCESS_NETWORK_STATE in the empty
  library manifest, plus runtime GenAI.setTelemetry(false) in
  GenAI.java, all blob-unchanged; a later slice still needs
  BOTH the build switch off and GenAI.setTelemetry(false), and
  the native default remains NOT proven from slice 20's reads.
- Packaging route: unchanged — self-built AAR only evidenced
  in-repo (AndroidBuild.md + build_aar_package.py, default ABIs
  arm64-v8a + x86_64, pinned onnxruntime-android AAR unzipped
  as --ort_home); still no published GenAI AAR Maven coordinate
  evidenced, so no exact-pin Maven guidance can be recorded
  this slice.
- Model input + search options: unchanged — a model directory
  (genai_config.json + tokenizer files in-dir,
  Tokenizer.applyChatTemplate) and stringly setSearchOption
  with test-evidenced max_length/batch_size/early_stopping and
  an unknown option throwing GenAIException, all blob-unchanged.
- LICENSE/SPDX: unchanged, MIT blob above at pin and HEAD.

### Explicit not-read list

No changed-path bodies exist to read (delta zero), and no
unchanged relevant body was re-read at HEAD: blob identity is
the evidence, so the slice-20 full reads and greps stand as
recorded there. The sole body fetched in this slice was the
10-byte VERSION_INFO noted above. Also not read/downloaded,
unchanged from slice 20: native C++/JNI bodies
(src/java/src/main/native/*, src/engine/*), model files or
weights, the onnxruntime-android AAR, any published GenAI AAR
binary, MultiModal bodies beyond listing, and the C#/Python
APIs. Method: GitHub API/raw small texts only, no clone, own
temp deleted immediately after use.

### What did not change

No notices edit: `THIRD_PARTY_NOTICES.md` is untouched at its
slice-29 state (271097 bytes, SHA-256
`ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`,
root==asset). No runtime, Kotlin, Gradle or `fetch_deps.sh`
change; no ONNX Runtime GenAI dependency or token entered the
Gradle, fetch, workflow or runtime surfaces (baseline grep at
slice start: zero hits for the genai tokens guarded by
test_beast_slice31.py in those surfaces); no pin moved
(llama.cpp pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`
KEEP-PIN from slice 27 stands, LiteRT-LM pin
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN from slice
30 stands, ORT GenAI pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` unchanged because it
is HEAD). The frozen spoken/status/pending_token wire,
slice-17 loaded semantics (loaded=False shipped slot at
filesDir/models/jumi-1.gguf), slice-24 abort wording
(callback+data installed BEFORE decode, condition (a)
timeout/abort must be proven in the later integration slice
else no-go; this audit does not satisfy it), slice-11 EN
exclusion and the 9-entry `ASSET_SHA256SUMS.txt` are all
unchanged. Carried llama.cpp conditions also unchanged:
sampler top_k = 40 silently inherited (later explicit),
chat-template condition (b), KleidiAI condition (c), and the
slice-21 ctx unclamped bug to avoid. APK delta measurement vs
the lite baseline 93339965 bytes (slice 30) is still owed in
any later integration slice. Sherpa-onnx was not newly
integrated in this slice.

### Verdict: KEEP-PIN

KEEP-PIN. Fresh HEAD is exactly the pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5`: compare status
identical with ahead_by 0 and files 0, recursive trees
1968 entries truncated false both with zero blob differences,
and every slice-20 per-surface answer (no cancel/timeout API
in the Java layer, no grammar/tool-execution API beyond
token-id getters, telemetry-off build+runtime route,
self-built-AAR-only packaging, model-directory inputs,
max_length search-option behaviour, LICENSE/SPDX MIT) carries
over exactly. NEW-PIN-CANDIDATE-NEEDS-REAUDIT is not triggered:
there is no newer HEAD to adopt, and the pin is NOT moved in
this slice regardless of the verdict; NEVER float HEAD — if a
later slice wanted a released tag such as v0.20.0 instead of
this development HEAD, that would be a different artifact
needing its own re-audit including native/binary surfaces.
Rankings unchanged: llama.cpp remains rank 1 GO-WITH-CONDITIONS
at exact pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`,
LiteRT-LM remains rank 2 GO-WITH-CONDITIONS .litertlm-only at
pin `61c2248d536c4f7519490df43dae367baf0c38ef` (slice-30
KEEP-PIN stands), ORT GenAI remains rank 3 GO-WITH-CONDITIONS
ONNX-only at pin `13c2f68d48ef6df293a54e16dee0622545dbfdd5`;
MediaPipe and sherpa-onnx-as-runner NO-GO unchanged.
Coexistence is NOT proven; that still needs the later
integration build. Guarded by `test_beast_slice31.py`. Not a
device claim: no Pixel install/screenshot/log exists for any
of this; phone operation remains unproven until Rizvi's Pixel
step.

## Slice 32 — AUDIT-ONLY sherpa-onnx pin-vs-fresh-HEAD delta assessment (2026-12-14)

Audit only. This slice repeats the slice-27 (llama.cpp), slice-30
(LiteRT-LM) and slice-31 (ONNX Runtime GenAI) pin-freshness check
for sherpa-onnx, the one native component Jumi actually ships
(Bangla ASR + KWS via `fetch_deps.sh`, prebuilt AAR v1.12.14
consuming prebuilt onnxruntime 1.17.1). Precise wording: nothing
was vendored, integrated, built or downloaded beyond small text
files read through the GitHub API/raw; no version was moved, no
model or binary was fetched, the shipped slot is still honestly
empty (loaded=False, slice-17 semantics), and still only
smolagents 1.23.0 is actually reused as a library in Jumi
(sherpa-onnx is the pre-existing ASR/KWS runtime, not newly
integrated here). Method: GitHub API/raw only, no clone, own
temp under /tmp/sherpa32 deleted after use.

### Pin, fresh HEAD, and license (re-verified 2026-12-14)

Canonical repo k2-fsa/sherpa-onnx (the host in
`fetch_deps.sh`'s SHERPA_URL), default branch `master`. Tag
`v1.12.14` still resolves to commit
`26aa2fa93210376a89de3a65a1a4dd320c37f5e9` (2025-09-18T07:09:10Z,
"Release v1.12.14 (#2608)") — exactly the slice-25/26/28 pin,
unchanged. LICENSE at the pin and at HEAD: Apache-2.0 blob
`d645695673349e3947e8e5ae42332d0ac3164cd7`, 11358 bytes,
identical at pin and HEAD. Fresh HEAD of master at audit time:
`bac966d783e45b7661235bae406a0a38232cb3c4`
(2026-12-12T04:22:11Z, "Add C API example for streaming NeMo CTC
models (#4486)"). Latest version-tag context at audit time:
`v2.0.4` (published 2026-12-09T09:38:11Z); the releases/latest
endpoint returned a non-version packaging release `js-vad`
(2026-12-12T02:16:29Z). Both recorded for context only; neither
is targeted, adopted or floated, and HEAD here is a development
commit, not a release tag.

### Delta evidence: large and Jumi-relevant

Compare API pin...HEAD: status ahead, ahead_by 995,
behind_by 0, total_commits 995. The compare response's files
list (300 entries returned) and commits list (250 entries
returned) are API-capped, so completeness is taken from the
recursive-tree blob diff instead: pin tree 5562 entries /
HEAD tree 9674 entries, truncated false both. Blob counts:
pin 4204 blobs, HEAD 7477 blobs; 226 only-pin blobs, 3499
only-HEAD blobs, 1560 changed blobs. Unlike slices 27/30/31,
this delta is large and touches Jumi-relevant paths directly
(see per-surface answers), so the verdict below is not
KEEP-PIN. No slice-25/26/28 statement about the pin is
contradicted — those described the pin, which is unchanged;
HEAD-side differences are recorded here as delta.

### Per-surface answers vs slices 25/26/28

- (a) onnxruntime version consumed by the Android build
  scripts: CHANGED at HEAD. At the pin both Android scripts
  hard-code `onnxruntime_version=1.17.1`
  (build-android-arm64-v8a.sh blob `7de2e681...` 8180 bytes;
  build-android-armv7-eabi.sh blob `e08b8855...` 6549 bytes),
  downloaded as a zip from csukuangfj/onnxruntime-libs (the
  slice-28 chain). At HEAD both scripts read
  `onnxruntime_version=${SHERPA_ONNX_ONNXRUNTIME_VERSION:-1.28.2}`
  (arm64 blob `4d477a39...` 9673 bytes; armv7 blob
  `ee3b327e...` 7880 bytes) with the same ort-libs zip URL
  pattern plus static-lib variants, and
  cmake/onnxruntime.cmake also changed (blob `801133f3...`
  8620 bytes -> `392056c0...` 9727 bytes, android-aarch64 /
  android-arm includes incl. -static). Adopting a newer sherpa
  would therefore change the shipped prebuilt onnxruntime
  version away from 1.17.1, and the slice-28/29 provenance +
  MIT notices attribution recorded for 1.17.1 would NOT carry
  over; it would need to be redone for the new version. The
  shipped pin still consumes 1.17.1; this slice changes
  nothing about that.
- (b) ASR/KWS JNI/Kotlin/Java signatures Jumi calls:
  CHANGED as files, with Jumi-used fields still evidenced at
  HEAD. The AAR-module Kotlin files are path stubs into
  sherpa-onnx/kotlin-api (sample: OfflineRecognizer.kt shim
  blob `faa3ab4a...` 73 bytes, unchanged). In kotlin-api,
  FeatureConfig.kt is UNCHANGED (blob `2d2eba45...` 301 bytes),
  while OfflineRecognizer.kt CHANGED (`43e09196...` 25719
  bytes -> `6ecc289f...` 57275 bytes), KeywordSpotter.kt
  CHANGED (`5b3cdbb7...` 4917 -> `0468a580...` 5062 bytes)
  and OnlineStream.kt CHANGED (`cb15a9a4...` 811 ->
  `10497eb0...` 1178 bytes). In java-api, FeatureConfig.java
  and KeywordSpotterConfig.java are UNCHANGED, while
  OfflineRecognizer.java, OfflineRecognizerConfig.java,
  OfflineModelConfig.java, OfflineTransducerModelConfig.java,
  OfflineWhisperModelConfig.java, KeywordSpotter.java,
  OnlineModelConfig.java, OnlineTransducerModelConfig.java,
  OnlineStream.java and OfflineStream.java CHANGED (largely
  additive new model families). The native JNI sources
  offline-recognizer.cc, keyword-spotter.cc,
  online-recognizer.cc, offline-stream.cc and
  online-stream.cc CHANGED, and sherpa-onnx/jni/CMakeLists.txt
  CHANGED (blob `cff5ea6e...` 1321 bytes -> `380f6696...`
  1785 bytes): it adds sources (common.cc, forced-aligner.cc,
  offline-diacritization.cc, online-speech-denoiser.cc,
  speech-denoiser.cc) and, on Android/UNIX, a
  `-Wl,--version-script=sherpa-onnx-symbols.lds` link flag.
  Greps of the HEAD kotlin-api/java-api bodies read show
  every field Jumi's Kotlin sets is still present
  (featConfig, decodingMethod, maxActivePaths, modelConfig,
  transducer/whisper, encoder/decoder/joiner,
  tokens, numThreads, modelType, language, task;
  keywordsFile, keywordsScore, keywordsThreshold,
  numTrailingBlanks; createStream). Full signature
  compatibility is NOT proven by this audit: changed bodies
  were grep-checked for the used symbols, not diffed
  field-by-field, and no build was run.
- (c) Session threadpool options: main impl unchanged in
  shape, new capping added. sherpa-onnx/csrc/session.cc
  CHANGED (blob `a33594f0...` 10341 bytes -> `902d5f27...`
  33547 bytes; session.h also changed). At HEAD,
  GetSessionOptionsImpl still calls
  SetIntraOpNumThreads(num_threads) and
  SetInterOpNumThreads(num_threads) (HEAD lines 443/445), so
  the slice-28 statement (intra = inter = num_threads)
  carries over for that impl — with one nuance: num_threads
  is now passed through a new CapNumThreads clamp to the
  process CPU limit. HEAD also adds a separate
  GetProbeSessionOptions setting 1/1 and a SpacemiT EP path
  setting 1/1; neither is evidenced as the Jumi ASR/KWS path.
  Jumi's local callers are unchanged (ASR numThreads=2, KWS
  numThreads=1).
- (d) 16KB max-page-size evidence: unchanged. Root
  CMakeLists.txt CHANGED as a file (blob `a4ed2d52...`
  18146 bytes -> `4ad4f8a6...` 24825 bytes) but both pin
  (line 149) and HEAD (line 233) set
  `-Wl,-z,max-page-size=16384` via CMAKE_SHARED_LINKER_FLAGS.
  sherpa-onnx/jni/CMakeLists.txt and
  sherpa-onnx/csrc/CMakeLists.txt have zero max-page-size
  hits on either side; the flag is root-level, as slice 25
  recorded for the pin.
- (e) LICENSE/SPDX/NOTICE: unchanged. LICENSE blob identical
  at pin and HEAD (above); zero NOTICE-named blobs exist in
  either tree (recursive-tree listing search); no new vendor
  license candidate appeared in the Android/JNI build path
  files read.
- (f) Network/telemetry in relevant files read at HEAD:
  none evidenced. Greps for telemetry/analytics/socket over
  the HEAD files read (session.cc, jni offline-recognizer /
  keyword-spotter / online-recognizer, java-api
  OfflineRecognizer/OfflineRecognizerConfig/OfflineModelConfig/
  OfflineTransducerModelConfig/OfflineWhisperModelConfig/
  KeywordSpotter/OnlineModelConfig/OnlineTransducerModelConfig/
  OnlineStream/OfflineStream, kotlin-api OfflineRecognizer/
  KeywordSpotter/OnlineStream/FeatureConfig,
  jni/CMakeLists.txt, both Android build scripts,
  cmake/onnxruntime.cmake) returned zero hits; https hits
  were documentation comments only (Oracle JNI guides,
  onnxruntime.ai EP docs). The Android build scripts wget
  the ort-libs zip at BUILD time on both pin and HEAD — a
  pre-existing build-time fetch, not a runtime telemetry
  surface, and not evidenced beyond the files read. Native
  core bodies beyond session/JNI signatures were not read,
  so this is not a whole-tree network proof.
- LLM-runner re-check: zero llm/llama paths exist in either
  tree (path search over both recursive listings), so the
  slice-16 verdict stands unchanged: sherpa-onnx-as-LLM-runner
  NO-GO; sherpa remains the ASR/KWS runtime either way.

### Explicit not-read list

Not read/downloaded: native ASR/KWS core bodies in
sherpa-onnx/csrc beyond session.cc's thread-options section
and signatures; model files or weights; prebuilt .so/zip/AAR
binaries (the ort-libs repo was not re-audited here; the
slice-28 chain note stands for the shipped pin); non-Android
platforms; other examples/apps and their bodies; full bodies
of the changed kotlin-api OfflineRecognizer.kt (57KB at HEAD,
grep-checked for used symbols only, not read line-by-line);
any changed-path body beyond the files listed in (b)/(c)
except the targeted greps recorded there. Method: GitHub
API/raw small texts only, no clone, own temp (/tmp/sherpa32
trees and fetched files) deleted immediately after use.

### What did not change

No notices edit: `THIRD_PARTY_NOTICES.md` is untouched at its
slice-29 state (271097 bytes, SHA-256
`ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`,
root==asset). No runtime, Kotlin, Gradle or `fetch_deps.sh`
change: SHERPA_VERSION stays `1.12.14` and SHERPA_SHA256 stays
`5a629a899888cb2760e245d9d5340858b15591aee7fa13644cf57199ff2829b9`;
no sherpa-upgrade token (1.28.2, v2.0.4, the HEAD SHA) entered
the Gradle, fetch, workflow or runtime surfaces (baseline
grep at slice start: zero hits). No pin moved anywhere
(llama.cpp pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`
KEEP-PIN slice 27, LiteRT-LM pin
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN slice 30,
ORT GenAI pin `13c2f68d48ef6df293a54e16dee0622545dbfdd5`
KEEP-PIN slice 31). The frozen spoken/status/pending_token
wire, slice-17 loaded semantics (loaded=False shipped slot at
filesDir/models/jumi-1.gguf), slice-24 abort wording
(callback+data installed BEFORE decode; condition (a)
timeout/abort must be proven in the later integration slice
else no-go; this audit does not satisfy it), slice-11 EN
exclusion and the 9-entry `ASSET_SHA256SUMS.txt` are all
unchanged. Carried llama.cpp conditions unchanged: sampler
top_k = 40 silently inherited (later explicit), chat-template
condition (b), KleidiAI condition (c), slice-21 ctx
unclamped bug to avoid. APK delta vs the lite baseline
93339920 bytes (slice 31) is still owed in any later
integration slice. Sherpa-onnx was not newly integrated in
this slice.

### Verdict: NEW-PIN-CANDIDATE-NEEDS-REAUDIT

NEW-PIN-CANDIDATE-NEEDS-REAUDIT. Fresh HEAD
`bac966d783e45b7661235bae406a0a38232cb3c4` is 995 commits
ahead of pin `26aa2fa93210376a89de3a65a1a4dd320c37f5e9`
(trees 5562 -> 9674 entries, truncated false both; blobs
4204 -> 7477, 226 only-pin / 3499 only-HEAD / 1560 changed),
and the delta materially touches every Jumi-relevant sherpa
surface: the Android scripts' default onnxruntime version
(1.17.1 hard-coded at pin -> env-overridable default 1.28.2
at HEAD, same ort-libs host), the kotlin-api/java-api/JNI
ASR-KWS bindings (changed files, Jumi-used fields evidenced
still present but full compatibility unproven), session.cc
(same intra=inter=num_threads main impl, plus new
CapNumThreads capping), while LICENSE (identical blob),
root-CMakeLists 16KB flag (present both sides) and
zero-NOTICE status are unchanged. The pin is NOT moved in
this slice regardless of the verdict — v1.12.14 stays in
`fetch_deps.sh` and the notices (slice-29 state), and HEAD
is NEVER floated/adopted/targeted. If a later explicit slice
wants a newer sherpa, that candidate (an exact tag/commit
re-verified then, never floating HEAD) needs its own
re-audit: field-by-field JNI/Kotlin signature diff against
Jumi's Kotlin, the onnxruntime version change with slice-28
style provenance and a redone notices MIT attribution for
the new prebuilt version, session capping behaviour,
binary readelf/nm/DT_NEEDED proofs incl. coexistence with
any runner, APK delta vs the 93339920-byte lite baseline,
and Pixel proof. Rankings unchanged: llama.cpp remains
rank 1 GO-WITH-CONDITIONS at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (slice-27
KEEP-PIN), LiteRT-LM remains rank 2 GO-WITH-CONDITIONS
.litertlm-only at pin
`61c2248d536c4f7519490df43dae367baf0c38ef` (slice-30
KEEP-PIN), ORT GenAI remains rank 3 GO-WITH-CONDITIONS
ONNX-only at pin `13c2f68d48ef6df293a54e16dee0622545dbfdd5`
(slice-31 KEEP-PIN); MediaPipe and sherpa-onnx-as-runner
NO-GO unchanged (zero llm/llama paths either tree).
Coexistence is NOT proven; that still needs the later
integration build. Guarded by `test_beast_slice32.py`. Not a
device claim: no Pixel install/screenshot/log exists for any
of this; phone operation remains unproven until Rizvi's
Pixel step.

## Slice 33 — AUDIT-ONLY sherpa-onnx candidate v2.0.4 re-audit (2026-12-14)

Audit only. This slice follows the slice-32 verdict
NEW-PIN-CANDIDATE-NEEDS-REAUDIT by re-auditing exactly one
candidate — sherpa-onnx version tag `v2.0.4` (2026-12-09) —
resolved afresh at audit time, instead of slice 32's
fresh-master-HEAD delta context. Precise wording: nothing was
vendored, integrated, built, cloned or downloaded beyond
small text files read through the GitHub API/raw (release-asset
metadata only for binaries); no version was moved, no fetch
script or notices file was edited, the shipped slot is still
honestly empty (loaded=False, filesDir/models/jumi-1.gguf,
slice-17 semantics), and still
only smolagents 1.23.0 is actually reused as a library in
Jumi (sherpa-onnx is the pre-existing ASR/KWS runtime, not
newly integrated in slice 33 — shipped pin v1.12.14 unchanged).

### Candidate resolution and compare counts

Candidate tag `v2.0.4` is a lightweight tag (ref object type
commit) = `4d40f91e0ddedf4bc7937aee5a2ca5862785a745`
(2026-12-09T09:28:34Z, "Release v2.0.4 (#4455)", tree
`bdafd437add866022176cb56fee538529248d08c`). Pin tag
`v1.12.14` is also lightweight = commit
`26aa2fa93210376a89de3a65a1a4dd320c37f5e9`
(2025-09-18T07:09:10Z, tree
`cbaf40e7be0e77619076da7c8ab58de236de0799`), re-verified
unchanged. LICENSE Apache-2.0 blob
`d645695673349e3947e8e5ae42332d0ac3164cd7` 11358 bytes is
identical at pin, candidate, and HEAD-context
(`bac966d783e45b7661235bae406a0a38232cb3c4`, slice-32
context only, NEVER floated/adopted/targeted in this slice).
Compare API pin...candidate: status ahead, ahead_by 977,
behind_by 0, total_commits 977 (files returned 300 and
commits returned 250, both API-capped, so completeness is
from recursive trees: pin 5562 entries, candidate 9646
entries, truncated false both; 4204 blobs at pin -> 7452
blobs at candidate, 226 only-pin blobs, 3474 only-candidate
blobs, 1547 changed blobs). Zero llm/llama paths in either
tree and zero NOTICE-named blobs in either tree, so
sherpa-as-runner NO-GO (slice 16) is unchanged at candidate.

Path correction recorded precisely (prior slice-32 text is
not rewritten): the Android build scripts live at the repo
ROOT — `build-android-arm64-v8a.sh` and
`build-android-armv7-eabi.sh` — not under `scripts/`.
Candidate blobs for the Jumi-relevant files below are
identical to the slice-32 HEAD blobs, i.e. the exact
`v2.0.4` tag itself already carries the HEAD-side versions:
arm64 script pin `7de2e681...` 8180 bytes -> candidate
`4d477a39...` 9673 bytes; armv7 script pin `e08b8855...`
6549 bytes -> candidate `ee3b327e...` 7880 bytes;
`cmake/onnxruntime.cmake` pin `801133f3...` 8620 bytes ->
candidate `392056c0...` 9727 bytes; root `CMakeLists.txt`
candidate blob `4ad4f8a6...` (pin `a4ed2d52...`);
`session.cc` pin `a33594f0...` 10341 bytes -> candidate
`902d5f27...` 33547 bytes; `session.h` pin `131023e8...`
-> candidate `6ad86886...`.

### Android consumption at candidate + ort provenance 1.28.2

At the exact candidate tag (not assumed from HEAD): both
Android scripts consume
`onnxruntime_version=${SHERPA_ONNX_ONNXRUNTIME_VERSION:-1.28.2}`
(arm64 line 93, armv7 line 94) — env-overridable default
1.28.2, replacing the pin's hard-coded 1.17.1. Candidate
scripts also add a `SHERPA_ONNX_ONNXRUNTIME_ROOT` override
branch that uses a local root (jni/<abi> + headers) and
skips the download when given. Default download path is
the same ort-libs host pattern as pin:
`https://github.com/csukuangfj/onnxruntime-libs/releases/download/v${onnxruntime_version}/onnxruntime-android-${onnxruntime_version}.zip`
(arm64 line 104, armv7 line 105), plus static-lib variants
when BUILD_SHARED_LIBS is OFF. This confirms slice 32's
HEAD observation at the exact tag; the shipped pin still
consumes 1.17.1.

Ort provenance for the candidate-consumed version 1.28.2
(metadata and workflow text only, zip never downloaded):
csukuangfj/onnxruntime-libs tag v1.28.2 EXISTS as
lightweight commit
`5cc3d2e84d9eade2562cf29a93fa3a520a75ca57`
(2026-09-01T03:54:25Z); recursive tree 59 entries,
truncated false, including
`.github/workflows/android-shared.yaml` (7470 bytes) and
other platform workflows — unlike the v1.17.1 tag (slice
28, 8 entries, no Android recipe). Still NO LICENSE file
in the tree (license endpoint 404) and NO committed .so
files at v1.28.2. The Android recipe at the tag checks
out microsoft/onnxruntime at `v${ONNXRUNTIME_VERSION}`,
builds with tools/ci_build/build.py --android for
arm64-v8a/armeabi-v7a/x86/x86_64 at --android_api 27,
steps `-Wl,-z,max-page-size=16384`, and packages
`jni/<abi>/libonnxruntime.so` + headers into
`onnxruntime-android-<version>.zip` uploaded to release
tag `v${version}` (a Maven onnxruntime-android AAR
fallback for merging jni libs is also in the workflow).
Release v1.28.2 (published 2026-09-03T10:09:15Z, 92
assets) metadata only: `onnxruntime-android-1.28.2.zip`
33765715 bytes (vs 1.17.1 zip 25166852 bytes, slice 28).
Upstream microsoft/onnxruntime tag v1.28.2 = lightweight
commit `33ca9628233dc8f002435e868d4c2e9f82766ca1`; its
LICENSE via contents API is blob
`48bc6bb4996ac924359e8e28b9ae88970e5ed3fc` 1073 bytes —
IDENTICAL git blob to v1.17.1 (blob identity =
byte-identical MIT text). Consequence recorded: the MIT
text bytes are already bundled (slice 29, SHA-256
`2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c`),
but a later adoption must re-point the notices
attribution/version record from prebuilt 1.17.1 to
candidate-consumed 1.28.2 in the upgrade slice; the
ort-libs repo itself must NOT be claimed MIT-licensed
(no LICENSE at v1.28.2 either), and binary-internal
provenance (readelf/nm on the actual
libonnxruntime.so) is still owed.

### Signature compatibility — Jumi-used kotlin-api surface

Local Jumi inventory first (from this repo's Kotlin):
`JumiAsr.kt` uses FeatureConfig(sampleRate, featureDim),
OfflineRecognizerConfig(featConfig, decodingMethod,
maxActivePaths, modelConfig),
OfflineModelConfig(transducer =
OfflineTransducerModelConfig(encoder, decoder, joiner),
tokens, numThreads=2, modelType="zipformer"; whisper =
OfflineWhisperModelConfig(encoder, decoder, language,
task) in the excluded-EN code path),
OfflineRecognizer(assetManager, config), createStream(),
acceptWaveform(samples, SAMPLE_RATE), decode(stream),
`.getResult(stream).text`, release() on stream and
recognizer. `KwsEngine.kt` uses FeatureConfig,
KeywordSpotterConfig(featConfig, modelConfig =
OnlineModelConfig(transducer =
OnlineTransducerModelConfig(encoder, decoder, joiner),
tokens, numThreads=1, modelType=""), keywordsFile,
keywordsScore=1.5f, keywordsThreshold=0.25f,
numTrailingBlanks=2), KeywordSpotter(assetManager,
config), createStream(), acceptWaveform, isReady(stream),
decode(stream), `.getResult(stream).keyword`,
reset(stream), release(). Jumi calls no
OnlineRecognizer-class constructor/methods directly (the
class was read anyway, below). Bodies read at pin AND
candidate in sherpa-onnx/kotlin-api (the authoritative
AAR surface; the android AAR files are tiny path stubs
into kotlin-api). Per-group verdicts, scoped to exactly
this Jumi-used surface — no whole-API claim:

- FeatureConfig.kt is UNCHANGED (identical blob
  `2d2eba45...` 301 bytes both sides):
  `FeatureConfig(sampleRate=16000, featureDim=80,
  dither=0.0f)` identical. Verdict: unchanged.
- OfflineStream.kt: class `OfflineStream(var ptr: Long)`
  unchanged; Jumi-used `acceptWaveform(samples,
  sampleRate)` and `release()` unchanged. Candidate adds
  `init { require(ptr != 0L) }` and additive
  setOption/getOption. Verdict: changed-compatibly.
  Nuance: constructing with a zero ptr now throws instead
  of silently existing.
- OnlineStream.kt: class `OnlineStream(var ptr: Long = 0)`
  unchanged; `acceptWaveform`, `release()`,
  `inputFinished()` unchanged; candidate adds the same
  `require(ptr != 0L)` init and setOption/getOption.
  Verdict: changed-compatibly. Nuance for KwsEngine:
  Jumi checks `stream.ptr == 0L` after
  spotter.createStream(); at candidate the OnlineStream
  constructor throws on p==0 before that check —
  KwsEngine.load() catches Throwable and records
  lastError, so failure remains handled, but the explicit
  ptr==0 branch becomes unreachable. Recorded, not
  called broken.
- KeywordSpotter.kt: KeywordSpotterConfig fields/defaults
  IDENTICAL pin vs candidate (featConfig, modelConfig,
  maxActivePaths=4, keywordsFile="keywords.txt",
  keywordsScore=1.5f, keywordsThreshold=0.25f,
  numTrailingBlanks=2) — every Jumi-set field unchanged;
  KeywordSpotterResult(keyword, tokens, timestamps)
  unchanged (candidate adds toString()); constructor
  `(assetManager = null, config)` unchanged, candidate
  init adds `require(ptr != 0L)`; public
  createStream(keywords=""), decode, reset, isReady,
  getResult, release unchanged. The private external
  getResult return changed Array<Any> (pin) ->
  KeywordSpotterResult (candidate) — a JNI-internal
  change whose public Kotlin signature is unchanged; the
  candidate JNI must match candidate Kotlin in an AAR
  rebuild (normal for the upgrade slice, noted).
  Verdict: changed-compatibly.
- OfflineRecognizer.kt (OfflineRecognizer,
  OfflineRecognizerConfig, OfflineModelConfig,
  OfflineTransducerModelConfig,
  OfflineWhisperModelConfig, OfflineRecognizerResult):
  OfflineTransducerModelConfig encoder/decoder/joiner
  unchanged, candidate adds trailing
  `qnnConfig: QnnConfig = QnnConfig()`.
  OfflineWhisperModelConfig encoder/decoder/
  language="en"/task="transcribe"/tailPaddings=1000
  unchanged, candidate adds trailing
  enableTokenTimestamps=false, enableSegmentTimestamps=
  false, qnnConfig. OfflineModelConfig: every Jumi-used
  named parameter is present at candidate with the same
  name/type/default (transducer, whisper, tokens="",
  numThreads=1, debug=false, provider="cpu",
  modelType="", modelingUnit="", bpeVocab=""); candidate
  inserts new defaulted model-family fields (omnilingual,
  medasr, funasrNano, qwen3Asr, fireRedAsrCtc after
  wenetCtc; cohereTranscribe, w2vBertCtc, kaldi around
  canary) before teleSpeech — Jumi's call uses named
  arguments, so insertions with defaults are compatible
  for Jumi's call shape (positional-arg users would
  break; Jumi does not use positional there).
  OfflineRecognizerConfig featConfig/modelConfig/hr/
  decodingMethod="greedy_search"/maxActivePaths=4/
  hotwordsFile/hotwordsScore/ruleFsts/ruleFars/
  blankPenalty unchanged, candidate adds trailing
  ctcFstDecoderConfig. OfflineRecognizerResult text
  first field unchanged, candidate adds trailing
  `words: IntArray = IntArray(0)`; Jumi uses .text only.
  OfflineRecognizer constructor `(assetManager = null,
  config)` unchanged, candidate init adds
  `require(ptr != 0L)`; public createStream(), decode,
  getResult, release unchanged (candidate adds a
  createStream(hotwords) overload and setConfig,
  additive); private external getResult return
  Array<Any> -> OfflineRecognizerResult is JNI-internal.
  Verdict for the ASR group: changed-compatibly for
  every Jumi-used symbol read; no broken Jumi-used
  signature found in this group.
- OnlineModelConfig / OnlineTransducerModelConfig
  (defined in OnlineRecognizer.kt; the tier slice 32
  read only by grep): OnlineTransducerModelConfig
  encoder/decoder/joiner unchanged, candidate adds
  trailing `qnnConfig: QnnConfig = QnnConfig()`.
  OnlineModelConfig transducer/tokens=""/numThreads=1/
  debug=false/provider="cpu"/modelType=""/modelingUnit/
  bpeVocab unchanged; candidate inserts one defaulted
  field `kaldi: KaldiModelConfig = KaldiModelConfig()`
  before tokens — Jumi's KwsEngine call uses named
  arguments (transducer=, tokens=, numThreads=1,
  modelType=""), so the insertion is compatible for
  Jumi's call shape. Verdict: changed-compatibly.
  The OnlineRecognizer class itself (not called by
  Jumi) was also read: constructor unchanged + candidate
  `require(ptr != 0L)`, public createStream/decode/
  isReady/getResult/release unchanged,
  OnlineRecognizerResult(text, tokens, timestamps)
  gains trailing ysProbs, external getResult return is
  JNI-internal. Recorded for completeness; no Jumi-used
  OnlineRecognizer symbol exists to break.
- Java-api bodies were NOT signature-read in slice 33
  (blob-level status only, as in slice 32): verdict
  unverified-not-read for java-api. The shipped route
  is the Kotlin/AAR surface above, so the overall
  verdict is scoped to kotlin-api/AAR and must not be
  read as whole-API compatibility. No broken Jumi-used
  kotlin-api signature was found in the groups read;
  the upgrade slice must still prove this by compiling
  Jumi's Kotlin against the candidate AAR.

### Session/thread, build flags, network grep at candidate

session.cc at candidate (blob identical to slice-32
HEAD): new CapNumThreads at lines 391-410 caps
num_threads via GetCpuLimit() /
CapThreadsToCpuLimit(num_threads, cpu_limit,
hardware_concurrency) and logs once per distinct pair
when lowering a positive value above the limit;
session.h lines 42-48 document that num_threads <= 0
becomes the limit only when constrained below host CPUs,
otherwise it is left unchanged so ONNX Runtime keeps its
default. GetSessionOptionsImpl (lines 419-445) still
does `num_threads = CapNumThreads(num_threads)` then
SetIntraOpNumThreads(num_threads) and
SetInterOpNumThreads(num_threads) — the intra=inter=
num_threads shape is preserved for the main impl, with
the capping nuance. New GetProbeSessionOptions sets
1/1 for metadata-probe sessions, not evidenced as the
Jumi ASR/KWS path. Jumi callers are unchanged (ASR
numThreads=2, KWS numThreads=1); whether capping touches
those values depends on the process CPU limit at
runtime — not proven, recorded as a nuance for the
upgrade slice's sequential test. Root CMakeLists.txt
16KB flag present at candidate: line 233 sets
CMAKE_SHARED_LINKER_FLAGS with
`-Wl,-z,max-page-size=16384` (pin line 149, same flag).

Network/telemetry grep over candidate files actually
read in slice 33 (both root Android build scripts,
cmake/onnxruntime.cmake, root CMakeLists.txt,
session.cc/session.h, kotlin-api FeatureConfig/
OfflineStream/OnlineStream/KeywordSpotter/
OfflineRecognizer/OnlineRecognizer.kt, plus ort-libs
v1.28.2 android-shared.yaml + README): zero
telemetry/analytics hits and zero socket-client hits in
these files. Every https hit is a build-time wget (ort
zip / librknnrt in the Android scripts; Maven wget and
git clone/push in the ort-libs workflow) or a
documentation comment URL (session.cc provider-doc
links, kotlin-api model-doc links). One honest
exception surface, unchanged pin->candidate: root
CMakeLists.txt declares
`SHERPA_ONNX_ENABLE_WEBSOCKET` option ON by default
(candidate lines 62/594-595 include(websocketpp); pin
lines 41/394-395), while both candidate Android build
scripts have zero websocket hits — so the Android route
as evidenced does not pass a websocket flag either way.
The upgrade slice must prove from its actual Android
configure that websocket server/client code is OFF or
unwired in the shipped AAR, or set it OFF explicitly;
this audit does not prove the native core beyond the
files read, and build-time wget is not runtime
telemetry.

### fetch_deps facts (record only, nothing edited)

Current `platform/android-voice/scripts/fetch_deps.sh`:
SHERPA_VERSION="1.12.14", SHERPA_URL pattern
`.../releases/download/v${SHERPA_VERSION}/sherpa-onnx-${SHERPA_VERSION}.aar`,
SHERPA_SHA256
`5a629a899888cb2760e245d9d5340858b15591aee7fa13644cf57199ff2829b9`.
A later execution slice would use version string 2.0.4
and MUST recompute SHERPA_SHA256 for the candidate AAR
archive (hash not computed here, archive not
downloaded) — version and hash together, never either
alone. BN assets come from BN_BASE
SayedShaun/bangla-zipformer-onnx (int8 encoder/decoder/
joiner + tokens) and KWS from the sherpa-onnx-kws-
zipformer-zh-en-3M-2025-12-20 tarball; no evidence in
the candidate files read shows those asset URLs/names
changed. The model repos themselves were not re-audited
beyond the slice-9/11 record.

### Verdict

CANDIDATE-ACCEPTABLE-FOR-LATER-EXPLICIT-UPGRADE-SLICE
with enumerated conditions — evidence level only, this
slice executes nothing. The pin is NOT moved in this
slice regardless of the verdict — v1.12.14 stays in
fetch_deps.sh and the notices (slice-29 state), HEAD is
NEVER floated/adopted/targeted, and the candidate tag
commit must be re-verified at upgrade time. Conditions
for a later explicit upgrade slice: (1) exact pin-move
execution — SHERPA_VERSION 1.12.14 -> 2.0.4 together
with a recomputed SHERPA_SHA256 for the candidate AAR,
never either alone; candidate commit
`4d40f91e0ddedf4bc7937aee5a2ca5862785a745` re-checked
then. (2) Signature compile proof — Jumi Kotlin must
compile against the candidate AAR covering the
OfflineModelConfig inserted defaulted fields, the
OnlineModelConfig kaldi insertion, the
`require(ptr != 0L)` tightening in OfflineStream/
OnlineStream/KeywordSpotter/OfflineRecognizer
(including the KwsEngine ptr==0 branch becoming
unreachable-throw, handled by its catch Throwable), and
the JNI-internal getResult external return changes;
java-api remains unverified-not-read and is not the
shipped route. (3) Ort notices redo — re-point the
slice-29 MIT attribution from prebuilt 1.17.1 to
candidate-consumed 1.28.2 (upstream LICENSE blob
`48bc6bb4...` 1073 bytes identical, text already
bundled), never claim the ort-libs repo (no LICENSE at
v1.28.2) is MIT-licensed, and prove the actual
libonnxruntime.so by readelf/nm. (4) Binary/build
proofs — merged .so listing for Chaquopy/sherpa side by
side (plus any runner later), duplicate-symbol check,
DT_NEEDED incl. libonnxruntime.so internal linkage,
16KB alignment for every .so incl. pip .so per-file,
zero-INTERNET merged manifest, websocket option proven
OFF/unwired in the actual Android configure,
CapNumThreads behaviour observed for ASR numThreads=2 /
KWS numThreads=1 sequential use, and APK delta measured
vs lite baseline 93339953 bytes (slice-32 run
49179038703). (5) Pixel proof — install the candidate
lite APK on the real Pixel 6 and send screenshot/log;
no device claim before that. (6) fetch_deps BN/KWS
asset URLs/names re-checked then (unchanged in the
evidence read here). Rankings unchanged: llama.cpp
remains rank 1 GO-WITH-CONDITIONS at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (slice-27
KEEP-PIN), LiteRT-LM remains rank 2 GO-WITH-CONDITIONS
.litertlm-only at pin
`61c2248d536c4f7519490df43dae367baf0c38ef` (slice-30
KEEP-PIN), ORT GenAI remains rank 3
GO-WITH-CONDITIONS ONNX-only at pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` (slice-31
KEEP-PIN); MediaPipe and sherpa-onnx-as-runner NO-GO
unchanged. Carried llama conditions unchanged:
condition (a) timeout/abort still owed (callback+data
installed BEFORE decode; this audit does not satisfy
it), condition (b) chat template in the real GGUF,
condition (c) KleidiAI/subtree licenses from the real
build, sampling top_k = 40 silently inherited (later
explicit), and the slice-21 ctx unclamped bug to avoid
(never copy it). Coexistence is NOT proven; that still
needs the later integration build. `THIRD_PARTY_NOTICES.md`
is untouched (271097 bytes, SHA-256
`ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`,
root==asset). Guarded by `test_beast_slice33.py`. Not a
device claim: no Pixel install/screenshot/log exists
for any of this; phone operation remains unproven
until Rizvi's Pixel step.

## Slice 34 — AUDIT-ONLY sherpa-onnx upgrade preflight (2026-12-14)

Audit only, on top of `82ada56` (slice 33). This preflight closes
slice-33 evidence gaps that can be closed without moving the pin, and
turns the six slice-33 conditions into a concrete execution checklist
for a later explicit upgrade slice. The pin is NOT moved in this slice
regardless of the verdict: shipped sherpa stays v1.12.14
(`26aa2fa93210376a89de3a65a1a4dd320c37f5e9`) in `fetch_deps.sh`
(`SHERPA_VERSION` = `1.12.14`, `SHERPA_SHA256` =
`5a629a899888cb2760e245d9d5340858b15591aee7fa13644cf57199ff2829b9`),
and HEAD is NEVER floated/adopted/targeted. Fresh master HEAD is
delta-only context. Method limits: GitHub API/raw + small bodies only,
no clone, NO archive/zip/tarball/.so/model downloads; release/tag
metadata only, HEAD requests for asset liveness only, own temp
deleted. The candidate AAR was NOT downloaded this slice.

### 1. Fresh re-verification (afresh)

Pin tag `v1.12.14` = `26aa2fa93210376a89de3a65a1a4dd320c37f5e9`
UNCHANGED. Candidate tag `v2.0.4` is still a lightweight tag =
`4d40f91e0ddedf4bc7937aee5a2ca5862785a745` (2026-12-09T09:28:34Z,
Release v2.0.4 (#4455)) — exists unchanged, not moved. LICENSE
Apache-2.0 blob `d645695673349e3947e8e5ae42332d0ac3164cd7` 11358 bytes
identical at pin, candidate and fresh HEAD-context. Recent-tags
metadata (first 15): `xcframework`, `vocoder-models`, then `v2.0.4`,
`v2.0.3`, `v2.0.2`, `v2.0.1`, `v2.0.0`, `v1.13.8` … `v1.13.2`. So
`v2.0.4` is still the latest version tag (the two names above it are
not version tags); no newer version tag is targeted.

### 2. Candidate-vs-fresh-HEAD delta (HEAD never targeted)

Fresh HEAD resolved afresh: `bac966d783e45b7661235bae406a0a38232cb3c4`
(2026-12-12T04:22:11Z) — same HEAD as slice 32/33. Compare API
`v2.0.4...master`: status ahead, ahead_by 18, behind_by 0,
total_commits 18, files 122, lists not truncated. Recursive trees:
candidate 9646 entries, HEAD 9674 entries truncated false both. The 18
commits are VAD/FireRedVAD/Cohere/Supertonic/example/CI work. Relevant
changed paths among the 122: only `sherpa-onnx/csrc/CMakeLists.txt`
plus example/python-test CMakeLists. The csrc diff read (patch only)
adds `fire-red-vad-model-config.cc`, `fire-red-vad-model.cc`,
`vad-stream-state.cc` to the source list, a `-lm` link guard change
(`NOT WIN32 AND NOT APPLE`), and test-source additions. It does NOT
touch: Android build scripts, onnxruntime version default, kotlin-api
or java-api bindings, `session.cc` CapNumThreads, root CMakeLists
websocket option / 16KB flag, LICENSE, any NOTICE path, or any
llm/llama path. So HEAD drift since candidate touches NO slice-33
surface: no slice-33 condition is affected by the 18-commit delta.
NO HEAD bodies were read beyond: the compare file list/patch for
`csrc/CMakeLists.txt`, LICENSE blob metadata at HEAD, and tree
metadata. Candidate bodies read this slice are listed in sections
3-4 and 7. Everything else at HEAD: not read.

### 3. java-api scoping (candidate)

Local inventory (slice 33, re-used): Jumi calls the Kotlin API only
(`JumiAsr.kt`, `KwsEngine.kt`); no Java-api class is called. Candidate
tree: `sherpa-onnx/java-api/` has 122 entries (Maven `pom.xml`,
`src/main/java/com/k2fsa/sherpa/onnx/*.java` including
`OfflineRecognizer.java`, `KeywordSpotter.java`, `FeatureConfig.java`
— package `com.k2fsa.sherpa.onnx`, same package as the Kotlin API);
`sherpa-onnx/kotlin-api/` has 30 flat `.kt` files. Key java-api
ASR/KWS-equivalent heads were read at candidate (the three files
above, small bodies). Whether both APIs land in the shipped AAR:
the AAR is built from the Android scripts + jniLibs route, and the
Kotlin sources are packaged upstream as the Android API (slice-33
route); no text evidence read this slice shows the Maven java-api
classes being compiled into the Android AAR. Scoped verdicts:
java-api = not-used-by-Jumi (no Jumi call site exists); packaging
overlap = packaging-overlap-risk UNRESOLVED at text level — same
package name means a later upgrade slice must list the candidate
AAR's classes.jar contents and prove kotlin-api classes present and
no duplicate-class conflict, before claiming anything. Bodies beyond
the three heads: unverified-not-read. No whole-API claim.

### 4. Websocket surface at candidate

Root `CMakeLists.txt` at candidate: line 62
`option(SHERPA_ONNX_ENABLE_WEBSOCKET "Whether to build websocket server/client" ON)`;
line 233 `-Wl,-z,max-page-size=16384`; line 245 logs the option;
lines 594-597 `if(SHERPA_ONNX_ENABLE_WEBSOCKET) include(websocketpp); include(asio)`.
`csrc/CMakeLists.txt`: websocket server/client executables are added
ONLY under `if(SHERPA_ONNX_ENABLE_WEBSOCKET AND SHERPA_ONNX_ENABLE_BINARY)`
(line 774), linking `sherpa-onnx-core`. Android scripts at candidate
(`build-android-arm64-v8a.sh` 259 lines, `build-android-armv7-eabi.sh`
216 lines, both read): ZERO websocket hits; they default
`SHERPA_ONNX_ENABLE_BINARY=OFF` (arm64 lines 156-157, armv7 lines
153-154) and pass it as `-DSHERPA_ONNX_ENABLE_BINARY=...`, and never
set `SHERPA_ONNX_ENABLE_WEBSOCKET`. Conclusion, precisely: on the
Android route NO websocket server/client executable is compiled or
linked by default (BINARY=OFF gate), but the WEBSOCKET option stays
ON at configure time, so websocketpp/asio are still included/fetched
at configure. OFF is therefore NOT proven as a configure state.
Later upgrade-slice proof method: configure with
`-DSHERPA_ONNX_ENABLE_WEBSOCKET=OFF` recorded in the build log/env,
prove no websocketpp/asio fetch in the configure log, and check the
merged APK for zero websocket symbols/executables plus the
zero-INTERNET merged manifest. Websocket source files at candidate:
`csrc/{online,offline}-websocket-*.{cc,h}` (6 files) — never
compiled on the Android route per above, not read this slice beyond
CMake references.

### 5. Local fetch_deps.sh execution facts + asset liveness

Read actual local `platform/android-voice/scripts/fetch_deps.sh`:
`SHERPA_VERSION="1.12.14"`; `SHERPA_URL` =
`https://github.com/k2-fsa/sherpa-onnx/releases/download/v${SHERPA_VERSION}/sherpa-onnx-${SHERPA_VERSION}.aar`;
`SHERPA_SHA256="5a629a899888cb2760e245d9d5340858b15591aee7fa13644cf57199ff2829b9"`.
Flow: if `libs/sherpa-onnx.aar` absent, fetch to
`$CACHE/sherpa-onnx-${SHERPA_VERSION}.aar` then copy to
`$APP/libs/sherpa-onnx.aar`; then `verify` (sha256sum compare, abort
on mismatch) always runs. BN ASR: `$BN_BASE/int8/{encoder,decoder,joiner}.onnx`
+ `tokens.txt` from `https://huggingface.co/SayedShaun/bangla-zipformer-onnx/resolve/main`,
verified against `ASSET_SHA256SUMS.txt` (9 entries). KWS: tarball
`https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20.tar.bz2`
extracted to cache, 4 files copied to `assets/kws/`, verified by the
same manifest. EN block: absent by design (slice-11 comments intact).
Candidate AAR facts obtainable WITHOUT downloading (release metadata):
asset `sherpa-onnx-2.0.4.aar` = 58117176 bytes; release `checksum.txt`
(36677 bytes, fetched as small text) lists
`sherpa-onnx-2.0.4.aar` with 40-hex `1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc`
(SHA-1 length — NOT a SHA-256). So a later upgrade slice must change
`SHERPA_VERSION` 1.12.14 -> 2.0.4 AND recompute `SHERPA_SHA256` from
the candidate archive itself, together, before any build trusts it.
How/where given ~339 MB free local disk: stream the download in CI
(`curl | sha256sum`, no local store) or on a higher-disk machine;
do NOT store the 58 MB AAR locally to compute it this way. BN/KWS
liveness re-checked this slice (HEAD only, nothing downloaded):
Bangla encoder.onnx URL returns HTTP 302 redirect to the HF CDN
(live); KWS tarball URL returns HTTP 302 (live). Interplay recorded:
the slice-15 EN conversion (if ever executed) uses the pinned
sherpa export script — upgrading sherpa first requires re-checking
that script at the candidate version; no conversion executed here.

### 6. Notices/inventory repoint plan + Kotlin/Gradle compile checklist (record only)

Texts mentioning prebuilt `1.17.1` today: `THIRD_PARTY_NOTICES.md`
line 142 Platform table row (title + attribution body) and Appendix 2
section at line 4293 (`### Full license text: prebuilt ONNX Runtime
1.17.1 ...`, body line 4294, `#### LICENSE (microsoft/onnxruntime
v1.17.1, verbatim)` line 4296); inventory section-3 row (line 173)
plus historical slice records (28/29/32/33 prose, kept as history,
NOT rewritten). Replacement constraints for the upgrade slice: MIT
text bytes already bundled are byte-identical (blob
`48bc6bb4996ac924359e8e28b9ae88970e5ed3fc`, 1073 bytes, SHA-256
`2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c`),
so ONLY attribution/version wording changes: Platform row + Appendix
2 entry must name ONNX Runtime 1.28.2 consumed via the candidate pin,
upstream commit `33ca9628233dc8f002435e868d4c2e9f82766ca1`, and must
NOT claim the ort-libs repo is MIT-licensed (at v1.28.2 ort-libs
still has no LICENSE, though unlike v1.17.1 it now has the
`android-shared.yaml` recipe, slice 33). The sherpa Apache-2.0 entry
gets its version wording 1.12.14 -> 2.0.4 in the same slice. Asset
copy stays byte-identical (cmp proof). No notices text edited in
slice 34. Kotlin/Gradle compile checklist for the upgrade slice
(per slice-33 signature findings, none edited here):
`platform/android-voice/app/src/main/java/dev/jumi/voice/JumiAsr.kt`
(named Offline* args — inserted defaulted fields call-compatible,
prove by compile) and `KwsEngine.kt` (KeywordSpotter
`require(ptr != 0L)` tightening: ptr==0 path becomes
unreachable-throw, must stay inside catch-Throwable); Gradle file
`app/build.gradle.kts` itself needs no version edit (AAR consumed as
`libs/sherpa-onnx.aar`) but its compile is the proof. JNI-internal
`getResult` return changes are upstream-internal; compile + runtime
Pixel proof must confirm.

### 7. CapNumThreads observation plan (candidate session.cc read)

Candidate `sherpa-onnx/csrc/session.cc`: `CapNumThreads` (line 391)
gets the process CPU limit, calls `CapThreadsToCpuLimit(num_threads,
cpu_limit, hardware_concurrency)`, logs once per distinct
(num_threads, cpu_limit) pair when capped, and returns the capped
value; `GetSessionOptionsImpl` (line 440) applies it, then
`SetIntraOpNumThreads(num_threads)` + `SetInterOpNumThreads(num_threads)`
(lines 443/445) — intra=inter preserved. Upgrade/Pixel proof must
observe: ASR caller numThreads=2 and KWS caller numThreads=1 pass
through uncapped on an 8-core-class phone (cap only bites above the
process CPU limit), no cap log line for 2/1, and sequential
wake-word -> ASR -> answer thread behavior unchanged. No device
claim here; observation owed in the upgrade + Pixel steps.

### 8. Verdict + execution checklist

Verdict: PREFLIGHT-READY-FOR-LATER-EXPLICIT-UPGRADE-SLICE. Candidate
`v2.0.4` = `4d40f91e0ddedf4bc7937aee5a2ca5862785a745` re-verified
unchanged and still latest version tag; HEAD delta (18 commits, 122
files) touches no slice-33 surface; java-api scoped
not-used-by-Jumi with AAR class-listing proof owed; websocket
Android-route gate evidenced (BINARY=OFF) with explicit
WEBSOCKET=OFF configure proof owed. The later upgrade slice executes,
in order, each with its proof: (1) pin + SHA together — set
`SHERPA_VERSION` 1.12.14 -> 2.0.4 and recompute `SHERPA_SHA256` from
the candidate AAR (58117176 bytes, metadata-proven; expected SHA-1
`1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc`
from release checksum.txt is a cross-check only), never float HEAD
`bac966d783e45b7661235bae406a0a38232cb3c4`; (2) Kotlin compile proof
vs candidate AAR (`JumiAsr.kt`/`KwsEngine.kt`, inserted defaulted
fields, `require(ptr != 0L)`, catch-Throwable) + AAR classes.jar
listing (kotlin-api present, no java-api duplicate-class conflict);
(3) notices repoint (1.17.1 -> 1.28.2 attribution, MIT bytes
unchanged, sherpa version wording, root==asset cmp) — never claim
ort-libs MIT-licensed; (4) websocket OFF proof
(`-DSHERPA_ONNX_ENABLE_WEBSOCKET=OFF` recorded, no fetch, no symbols);
(5) binary proofs — merged .so listing, nm/readelf duplicate-symbol
check, DT_NEEDED incl. new libonnxruntime.so internal linkage, 16KB
alignment EVERY .so incl. pip .so per-file, zero-INTERNET merged
manifest; (6) CapNumThreads observation for ASR=2/KWS=1; (7) BN/KWS
URLs re-checked then (live this slice: BN 302, KWS 302); (8) APK
delta measured vs lite baseline 93339950 bytes (slice-33 run
49180977293); (9) Pixel proof (install + screenshot/log) before any
on-device claim. Rankings unchanged: llama.cpp rank 1
GO-WITH-CONDITIONS pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`
KEEP-PIN slice 27, LiteRT-LM rank 2 .litertlm-only pin
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN slice 30, ORT
GenAI rank 3 ONNX-only pin
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN slice 31,
MediaPipe and sherpa-as-runner NO-GO. Carried llama conditions
unchanged: condition (a) timeout/abort still owed (callback+data
installed BEFORE decode; this audit does not satisfy it), condition
(b) chat template in the real GGUF, condition (c) KleidiAI/subtree
licenses from the real build, sampling top_k = 40 silently inherited
(later explicit), slice-21 ctx unclamped bug to avoid (never copy
it). Coexistence is NOT proven. Shipped slot loaded=False
(`filesDir/models/jumi-1.gguf`, no runner installed); still only
smolagents 1.23.0 is actually reused as a library; sherpa-onnx not
newly integrated in slice 34. `THIRD_PARTY_NOTICES.md` is untouched
(271097 bytes, SHA-256
`ad0869f57f48987c6ef71c58d5bfb4da8498eb0de5adf4bbab3aacd2deb2fdf5`,
root==asset). Guarded by `test_beast_slice34.py`. Not a device
claim: no Pixel install/screenshot/log exists for any of this;
phone operation remains unproven until Rizvi's Pixel step.

## Slice 35 — sherpa-onnx upgrade EXECUTION to v2.0.4 (2026-12-14)

On top of `e94adef` (slice 34). This slice EXECUTES the slice-34
9-step preflight checklist: the shipped sherpa-onnx pin moves from
v1.12.14 to v2.0.4 with its recomputed SHA-256 in the same change.
sherpa-onnx is Jumi's already-shipped ASR/KWS runtime being
version-upgraded here, not a newly integrated component; still only
smolagents 1.23.0 is actually reused as a library. The pin
`26aa2fa93210376a89de3a65a1a4dd320c37f5e9` (v1.12.14) is superseded
for the shipped build; the fresh HEAD
`bac966d783e45b7661235bae406a0a38232cb3c4` remains delta-only context,
NEVER floated/adopted/targeted. LICENSE Apache-2.0 blob
`d645695673349e3947e8e5ae42332d0ac3164cd7` (11358 bytes) is identical
at v1.12.14, candidate v2.0.4 and HEAD (slices 33-34).

Step 1 — candidate re-verified, AAR verified in own temp only.
Candidate tag v2.0.4 = `4d40f91e0ddedf4bc7937aee5a2ca5862785a745`
re-verified unchanged afresh (lightweight tag object is that commit).
`sherpa-onnx-2.0.4.aar` was downloaded ONLY into own temp
(`/tmp/sherpa35`, deleted after inspection, never committed/tracked):
size exact 58117176 bytes. The release `checksum.txt` (36677 bytes)
line for the AAR is a 64-hex value, i.e. SHA-256 — the slice-34
wording calling `1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc`
"SHA-1" was a label error, corrected here: computed SHA-256
`1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc` matches checksum.txt exactly, so the pin move
proceeds on an exact file match (computed SHA-1
`c58b5884bb430cc937dd056eeae10c71e204cd23` recorded for completeness).
This is an algorithm-label correction only, not a file mismatch.

Step 2 — AAR listing / classes.jar (kotlin-api proof). The AAR has 26
entries: `classes.jar` plus `jni/arm64-v8a`, `jni/armeabi-v7a`,
`jni/x86` and `jni/x86_64`, each with `libonnxruntime.so`,
`libsherpa-onnx-c-api.so`, `libsherpa-onnx-cxx-api.so` and
`libsherpa-onnx-jni.so`. No websocket executable, entry or class
anywhere in the listing. The AAR `AndroidManifest.xml` declares
minSdk 21 and no uses-permission. `classes.jar` has 140 entries and
134 classes with 0 duplicate entries: the Kotlin API is present
(`*Kt` facade classes and the `sherpa_onnx_release.kotlin_module`
metadata) together with the Jumi-used `OfflineRecognizer`,
`KeywordSpotter`, `FeatureConfig`, `OfflineStream` and `OnlineStream`
classes, closing the slice-34 AAR class-listing risk at text level;
Kotlin compile against the candidate AAR is the CI proof in this
slice (no Kotlin source edit was needed unless CI says otherwise).

Step 3 — arm64 binary evidence (readelf/nm, tools available).
`libonnxruntime.so` DT_NEEDED is only libdl/liblog/libm/libc — no
OpenMP DT_NEEDED and no omp/GOMP dynamic symbols in any of the four
arm64 libs (no OpenMP linkage evidenced at binary level for arm64);
the sherpa jni/c-api/cxx-api libraries need `libonnxruntime.so`;
every arm64 LOAD segment align is 0x4000 (16KB); zero
defined-dynamic-symbol overlap among the four arm64 libs. Honest
limits: arm64 only — other ABIs, the merged APK .so listing,
duplicate-symbol and DT_NEEDED proof across the merged APK, 16KB
alignment for every .so including pip .so files, and a
zero-INTERNET merged-manifest check are still owed in the later
llama integration build. `CapNumThreads` observation for ASR=2 /
KWS=1 (candidate `GetSessionOptionsImpl` caps at the process CPU
limit, then `SetIntraOpNumThreads(num_threads)`) is likewise still
owed on device; this slice does not claim it.

Step 4 — pin + hash moved together. `fetch_deps.sh`
`SHERPA_VERSION` 1.12.14 -> 2.0.4 AND `SHERPA_SHA256` ->
`1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc` changed together (URL pattern
`.../download/v${SHERPA_VERSION}/sherpa-onnx-${SHERPA_VERSION}.aar`),
so CI fetch verifies the new AAR against the new hash on every run.

Step 5 — notices repointed, root==asset byte-identical
(272038 bytes, SHA-256 `4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`).
Prebuilt ONNX Runtime attribution 1.17.1 -> 1.28.2 (Platform row +
Appendix 2): upstream `33ca9628233dc8f002435e868d4c2e9f82766ca1`,
LICENSE blob `48bc6bb4996ac924359e8e28b9ae88970e5ed3fc` 1073 bytes
byte-identical to v1.17.1 so the bundled MIT text bytes are
unchanged; consumed via candidate sherpa / ort-libs v1.28.2
`5cc3d2e84d9eade2562cf29a93fa3a520a75ca57`. The wording never claims
the ort-libs repo itself is MIT-licensed. sherpa-onnx Appendix 2
version wording 1.12.14 -> 2.0.4, license text byte-identical.

Step 6 — websocket adapted proof. Library-only AAR contents, no
websocket executable/classes, and Jumi does not wire websocket APIs.
An explicit CMake `SHERPA_ONNX_ENABLE_WEBSOCKET=OFF` configure proof
is NOT claimable for prebuilt-AAR consumption; the upstream Android
route evidence stands (`SHERPA_ONNX_ENABLE_BINARY=OFF`, no
executables compile/link, slice 34), and the adapted proof above is
stated precisely instead of overclaiming a configure flag Jumi
never runs.

Step 7 — assets unchanged. BN (`int8/encoder.onnx`) and KWS tarball
HEAD re-checked: both HTTP 302 live. `ASSET_SHA256SUMS.txt` still 9
entries; EN still excluded since slice 11; no EN conversion executed
in this slice (the slice-15 licensed-conversion path remains a
separate later explicit slice, and its export-script version must be
re-checked against sherpa 2.0.4 then).

Step 8 — APK delta recorded from CI (lite baseline 93339925 bytes,
slice-34 run 49182020354; slice-35 artifact sizes are in the CI
report for this commit, metadata only, artifacts not downloaded
locally). Kotlin compile proof is CI (Gradle Kotlin tests + both APK
builds consume the candidate AAR via fetch_deps).

Rankings unchanged: llama.cpp rank 1
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN (slice 27),
LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN
(slice 30), ORT GenAI rank 3
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN (slice 31);
MediaPipe and sherpa-as-runner remain NO-GO. Coexistence is NOT
proven — a sherpa version upgrade does not prove llama coexistence,
and the slice-25/26/28 merged-build obligations stand. The slice-24
abort design (callback installed BEFORE decode, condition (a) still
owed) is unchanged and this sherpa slice does not satisfy it; the
silent sampler defaults (top_k = 40 etc.) and the slice-21
unclamped ctx bridge bug remain later-runner-slice obligations.
Shipped slot still honestly empty: loaded=False at
`filesDir/models/jumi-1.gguf`; frozen spoken/status/pending_token
wire unchanged; no runner/weights/training; `THIRD_PARTY_NOTICES.md`
repointed as above (root==asset). Guarded by
`test_beast_slice35.py`. Not a device claim.

## Slice 36 — English ASR licensed-conversion re-check vs sherpa-onnx 2.0.4 (2026-12-14)

On top of `fc688ac` (slice 35). This slice is **audit only**,
re-checking the slice-15 English ASR licensed-conversion path
against the sherpa-onnx version Jumi now ships (v2.0.4, slice 35).
**No asset was downloaded, no conversion was run, no file was
re-included, and `THIRD_PARTY_NOTICES.md` /
`scripts/fetch_deps.sh` / `ASSET_SHA256SUMS.txt` are untouched.**
English ASR is still absent from every CI APK. The only library
actually reused in Jumi remains **smolagents 1.23.0**. Verdict:
**GO-WITH-CONDITIONS (updated)** for a later explicit conversion
slice — the slice-15 route stands, with two changed conditions
(script version/opset and environment coherence) recorded below;
copying csukuangfj files remains NO-GO.

### Candidate export script at shipped pin 4d40f91e

- Shipped sherpa-onnx v2.0.4 tag = commit
  `4d40f91e0ddedf4bc7937aee5a2ca5862785a745` (slice 35). At that
  exact pin, `scripts/whisper/export-onnx.py` still exists:
  22092 bytes, 669 lines, git blob
  `739000adf8d56630f8010cdd4b497ade97efed06`, sha256
  `5e0ddabfac8330ee9aecaba4c1b4286d1cd9f88df4cd30e54706b611bf976e45`
  (small text fetched to own temp, deleted after reading; no clone).
  The sherpa `LICENSE` at that pin is Apache-2.0 blob
  `d645695673349e3947e8e5ae42332d0ac3164cd7`, 11358 bytes,
  byte-identical to the v1.12.14 text already bundled.
- Diff vs the slice-15 v1.12.14 script (21259 bytes, 643 lines,
  sha256 `7597ca162a14b5348677f7afc340e621d1806d9470fa11040a5315739d6452e9`
  at commit `26aa2fa93210376a89de3a65a1a4dd320c37f5e9`) is confined
  to three hunks: (1) `torch.set_num_threads(1)` /
  `set_num_interop_threads(1)` moved from module import into the
  `__main__` block; (2) the model-loading branches extracted into
  a `load_model(name)` helper returning `whisper.load_model(...)`
  (standard models still via `whisper.load_model(name)`, distil
  models still require a pre-downloaded local file); (3) the whole
  `main()` wrapped in `with disable_sdpa():` (from
  `whisper.model`, fixing the `scaled_dot_product_attention`
  `is_causal` TypeError, sherpa issue #1764) in `__main__`.
- One material change: `opset_version` 13 -> **17**. Input->output
  file set for `small.en` is otherwise unchanged:
  `small.en-encoder.onnx`, `small.en-decoder.onnx`,
  `small.en-tokens.txt`, plus int8 variants
  `small.en-encoder.int8.onnx` / `small.en-decoder.int8.onnx`
  from the unchanged `quantize_dynamic(..., op_types_to_quantize=["MatMul"],
  weight_type=QuantType.QInt8)` calls. Tokens handling is
  unchanged: `convert_tokens` writes `{name}-tokens.txt` from
  `gpt2.tiktoken` for English-only models. `--model small.en`
  remains an argparse choice. The script header still records
  Xiaomi/Fangjun Kuang copyright and modification from
  `TadaoYamaoka/whisper` `to_onnx.py` (MIT source credit carries).
  The encoder/decoder wrapper bodies are blob-unchanged in the
  diff (only the three hunks above).
- Honest consequence: opset-17 outputs from the candidate script
  are NOT the byte-identical outputs slice 15 priced. Same-version
  tooling (script at the shipped v2.0.4 pin) strengthens the
  compatibility argument, but opset-17 runtime acceptance by the
  shipped sherpa 2.0.4 AAR + ORT 1.28.2 must still be proven in the
  later conversion slice by build + tests (and Pixel for any
  device claim), not assumed here.

### Candidate workflow at shipped pin

- `.github/workflows/export-whisper-to-onnx.yaml` at
  `4d40f91e...` (7236 bytes) vs v1.12.14 (7216 bytes): the only
  substantive change is `python-version: ["3.12"]` (was `3.8`),
  plus an extra `ls -lh`. The model matrix still includes
  `small.en`; it still installs `torch==1.13.0` /
  `torchaudio==0.13.0` (CPU) plus unpinned `openai-whisper`,
  `onnxruntime`, `onnx`, `soundfile`, `librosa`; runs
  `export-onnx.py --model small.en`; tests with `test.py`; and
  publishes to the `csukuangfj/sherpa-onnx-whisper-<model>` HF
  repos (provenance, not a license cure — unchanged).
- ENVIRONMENT INCOHERENCE found: `torch==1.13.0` has no CPython
  3.12 wheels, so the candidate workflow's python 3.12 +
  torch 1.13.0 combination cannot be copied blindly. The candidate
  script also imports `whisper.model.disable_sdpa`, so the pinned
  `openai-whisper` version in a later slice must expose that
  symbol. `scripts/whisper/requirements.txt` at the pin is still
  the single line `openai-whisper` (unpinned). A later conversion
  slice must pin one coherent, logged environment (python +
  torch/torchaudio CPU + onnxruntime + onnx + openai-whisper exact
  versions) and prove the script runs in it — recorded as new
  condition (7) below. The workflow's test audio is still fetched
  from csukuangfj HF repos (`test_wavs/0.wav` etc.) — still not
  usable for a Jumi-owned conversion test (condition 6 carries:
  Jumi-owned/licensed test audio only).

### Upstream OpenAI pin re-verified (unchanged)

- `openai/whisper` at `86098128c0b4f24f0e2aa2994de830614b474227`:
  `LICENSE` blob `d25552598bb9c5400612159ed4bab92ce12a5ce5`,
  1063 bytes, sha256
  `b5d65a59060e68c4ff940e1eddfa6f94b2d68fdf58ed7f4dd57721c997e35e9d`,
  MIT text "Copyright (c) 2022 OpenAI" — identical to slice 15.
  README at that pin still states "Whisper's code and model
  weights are released under the MIT License." `_MODELS` still maps
  `small.en` to segment
  `f953ad0fd29cacd07d5a9eda5624af0f6bcf2258be67c92b79389873d91e0872`;
  HEAD check only: HTTP 200, `content-length: 483615683`. The
  checkpoint was **not** downloaded in this slice.

### Local Jumi surfaces (read directly this slice)

- `fetch_deps.sh`: `SHERPA_VERSION="2.0.4"`,
  `SHERPA_SHA256="1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"`
  (slice 35), slice-11 INTENTIONALLY NOT FETCHED gate intact, no
  EN_BASE / `asr/en` fetch. `ASSET_SHA256SUMS.txt` still exactly
  9 entries (4 Bangla + 5 KWS).
- `JumiAsr.kt` (read this slice): `SUPPORTED` whisper spec still
  `dir = "asr/en"` with `whisperLanguage = "en"` and files
  `encoder.onnx` / `decoder.onnx` / `tokens.txt`;
  `JumiVoiceInteractionSession.kt` still falls back to another
  loaded ASR model (Bangla) when the preferred model is missing
  (code evidence only, not a device claim).
- `THIRD_PARTY_NOTICES.md` Appendix 3 English section unchanged:
  EN asset "excluded from all CI APK builds", revision
  `d9533f69affd85061aee349af7fea5cb2996dbbe`,
  "no license text is bundled for this asset", "must not ship in a
  public APK until its license is resolved". Notices unchanged by
  this audit-only slice (272038 bytes, sha256
  `4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`,
  root==asset).

### Refreshed APK-growth estimate (estimate, not a measured build)

Method: slice-15/10/11 CI history priced the compressed EN delta
at 330606641 - 108008697 = 222597944 bytes for the int8 trio
(raw 375501079 bytes: encoder.int8 112442483 + decoder.int8
262223042 + tokens 835554). Against the slice-35 CI sizes without
EN (lite 97885369 bytes, debug 116679401 bytes), a converted EN
trio would put the full debug APK at roughly
116679401 + 222597944 = **339277345 bytes (~339 MB)**, while the
lite APK historically deletes `asr/en` (workflow `rm -rf
app/src/main/assets/asr/en` step) and would stay ~97885369 bytes.
Uncertainty stated honestly: opset-17 outputs and the sherpa
2.0.4 runtime may compress slightly differently; this is an
estimate from historical deltas, not a measured conversion build.
Rizvi's explicit APK-size/hosting acceptance is still required
before any conversion execution (condition 4 carries with these
refreshed numbers).

### Execution-environment plan for a later conversion slice

Local disk is critically low (~334 MB free), and conversion needs
the 483615683-byte checkpoint plus a torch CPU environment plus
float + int8 outputs (~1.4 GB working set) — it cannot run on
this machine as-is. Plan recorded for the later explicit slice:
(1) run conversion in a CI job (or comparable disposable runner),
never locally, with the checkpoint streamed into CI temp only;
(2) pin one coherent environment exactly and log it — python
version, torch/torchaudio CPU builds with wheels for that python,
`onnxruntime`, `onnx`, `openai-whisper` versions that between them
satisfy the candidate script (including `whisper.model.disable_sdpa`);
(3) record the full SHA-256 of the downloaded `small.en.pt`
checkpoint before converting; (4) run the pinned candidate script
externally at `4d40f91e...` (not vendored), keep only the int8
pair + tokens, hash all three outputs, and discard float outputs
in CI temp; (5) host only Jumi's own converted outputs and add
their fresh hashes to `ASSET_SHA256SUMS.txt` in that slice;
(6) test with Jumi-owned/licensed audio only. No conversion was
run under this audit.

### Verdict: GO-WITH-CONDITIONS (updated)

Slice-15 conditions, disposition under sherpa 2.0.4: (1) CARRIES —
convert upstream OpenAI `small.en` itself, never copy csukuangfj
files (copying remains NO-GO). (2) CHANGES — tooling is now the
pinned sherpa v2.0.4 script (commit `4d40f91e...`, sha256
`5e0ddabfac8330ee9aecaba4c1b4286d1cd9f88df4cd30e54706b011bf976e45`)
run externally, opset 17, with runtime acceptance to be proven
by build/tests in that slice. (3) CARRIES — Appendix 3 bundles
the OpenAI MIT text (1063 bytes) only in that slice, plus sherpa
Apache-2.0 provenance and the TadaoYamaoka MIT credit.
(4) CARRIES with refreshed numbers — int8-only `asr/en/*` with
fresh hashes; Rizvi accepts ~339 MB full-debug estimate (lite
unchanged) and hosting explicitly. (5) CARRIES — fetch only
Jumi-hosted converted outputs with hash verification, restoring
the EN block only in that slice. (6) CARRIES — Jumi-owned/
licensed test audio only; no device claim without Pixel.
(7) NEW — one coherent pinned environment (python 3.12 +
torch 1.13.0 from the candidate workflow is incoherent; pin a
compatible logged set incl. a `disable_sdpa`-capable
openai-whisper). Until that later slice exists and passes,
**English ASR remains excluded, no English license text is
bundled, and the slice-9 unverified exception stands.**

Rankings unchanged: llama.cpp rank 1
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN (slice 27),
LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef`
KEEP-PIN (slice 30), ORT GenAI rank 3
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN (slice 31);
MediaPipe and sherpa-as-runner NO-GO. Coexistence is NOT proven;
slice-24 abort condition (a) still owed (callback installed
BEFORE decode; this audit does not satisfy it), silent sampler
defaults (top_k = 40 etc.) and the slice-21 unclamped ctx bug
remain later-runner-slice obligations. Shipped slot still
honestly empty: loaded=False at `filesDir/models/jumi-1.gguf`;
frozen spoken/status/pending_token wire unchanged; no
runner/weights/training; `THIRD_PARTY_NOTICES.md`/
`fetch_deps.sh`/`ASSET_SHA256SUMS.txt` untouched (notices 272038
bytes, sha256 `4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`
root==asset, SHERPA_VERSION 2.0.4 / SHERPA_SHA256
`1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc`).
Guarded by `test_beast_slice36.py`. Not a device claim.

### Sampling limits and explicit non-goals of slice 36

- Read at pins (small texts to own temp, deleted immediately, no
  clone): candidate `export-onnx.py` in full diff vs v1.12.14,
  candidate export workflow (diff vs v1.12.14),
  `scripts/whisper/requirements.txt` + `README.md` at candidate,
  candidate sherpa `LICENSE`, OpenAI `LICENSE` + README MIT line +
  `_MODELS` small.en entry, checkpoint HEAD (content-length
  only). Not read: `test.py` body, the linked HTML docs page,
  wrapper bodies beyond the diff (diff-confined hunks are the
  evidence), any model file.
- No `THIRD_PARTY_NOTICES.md` change, no `fetch_deps.sh` change,
  no weights/models downloaded or committed, no conversion
  executed, no EN re-inclusion, no runner/training, no
  main/merge, no Pixel/device claim. Frozen wire, empty slot,
  slice-11 exclusion, slice-12/13/14 verdicts and records remain
  intact.

## Slice 37 — AUDIT-ONLY merged lite-APK binary/manifest inspection (2026-12-14)

On top of `3b9aa69` (slice 36). This slice is **audit only**:
the already-built lite APK from CI run `49185113520` was
downloaded into own temp, inspected as a zip/binary artifact,
and deleted after inspection. **No runtime, fetch, Gradle,
Kotlin or notices code was changed, no `.apk`/`.so` was
committed or tracked, and the debug artifact was not
downloaded.** English ASR remains excluded. The only library
actually reused in Jumi remains **smolagents 1.23.0**. Rankings
are unchanged, including all three runner KEEP-PINs
(llama.cpp `261cd49cda06bcecb74380acc9c6565a22fd0a79` slice 27,
LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef` slice 30,
ONNX Runtime GenAI `13c2f68d48ef6df293a54e16dee0622545dbfdd5`
slice 31). Coexistence is NOT proven by this slice (see limits
below). Verdict: **MERGED-APK EVIDENCE NARROWED, WITH A 16 KB
EXCEPTION AND PIP DEPENDENCY-SUPPLY QUESTION RECORDED** —
the sherpa/Chaquopy/pip merged-APK part of the slice-25/26/28
obligations is now evidenced for the lite arm64 APK only;
sequential on-device coexistence is still owed.

### Source artifact and method

- CI run `49185113520` (headSha
  `3b9aa69b731a57f215d62495cb5ca5ce2d21e564`), artifact
  `jumi-voice-debug-apk-lite`, API `size_in_bytes` 97885278
  bytes (the artifact zip size). Downloaded with `gh run
  download` into own temp (`/dev/shm/apk37`, RAM-backed,
  deleted after inspection; `/dev/shm` free space verified
  back afterwards). The extracted APK inside it,
  `app-debug.apk`, is 147096357 bytes, sha256
  `53b7e7fcb9f446876816b88b5bec85f519607d531cf9047094e0f9165f0c08a9`.
  The debug artifact was NOT downloaded. Inspection tools
  actually present and used: `readelf`, `nm`, Python
  `zipfile`, and `aapt2` at
  `android-sdk/build-tools/34.0.0/aapt2` (`aapt2 dump
  permissions` exit 0, plus `dump badging` for context).
  `apkanalyzer`/`apktool` were absent and were not needed.
  Badging context only: package `dev.jumi.voice`,
  versionCode 6, versionName `4.0.0-dev37-lite`, minSdk 26,
  targetSdk 34.

### Packaged `.so` inventory: direct vs nested

- The APK zip has 928 entries. Direct `.so` entries total
  24: 12 under `lib/arm64-v8a/` and 12 under
  `assets/chaquopy/bootstrap-native/arm64-v8a/`. Only the
  `arm64-v8a` ABI appears in `lib/` and in bootstrap-native
  (lite is arm64-only; the full-debug armeabi-v7a question
  from slice 26 was not inspected this slice).
- Direct `lib/arm64-v8a/` (12): Chaquopy side —
  `libpython3.11.so` 5384072, `libchaquopy_java.so` 153312,
  `libcrypto_chaquopy.so` 3688, `libcrypto_python.so`
  3715952, `libssl_chaquopy.so` 3688, `libssl_python.so`
  623688, `libsqlite3_chaquopy.so` 3688,
  `libsqlite3_python.so` 1178920; sherpa/ORT side —
  `libonnxruntime.so` 22249560, `libsherpa-onnx-c-api.so`
  6535656, `libsherpa-onnx-cxx-api.so` 1490296,
  `libsherpa-onnx-jni.so` 6957408. No runner `.so` is
  present (no llama/ggml/LiteRT/ORT-GenAI library name in
  the inventory).
- Bootstrap-native direct assets (12, all under
  `assets/chaquopy/bootstrap-native/arm64-v8a/`):
  `_bz2.so`, `_ctypes.so`, `_datetime.so`, `_lzma.so`,
  `_random.so`, `_sha512.so`, `_struct.so`, `binascii.so`,
  `java/chaquopy.so`, `math.so`, `mmap.so`, `zlib.so`.
- Nested Chaquopy `.imy` zip archives (read as zips, listed
  honestly as inside-zip rather than direct entries):
  `assets/chaquopy/requirements-arm64-v8a.imy` is a 22-byte
  empty zip (0 entries, 0 `.so`);
  `assets/chaquopy/requirements-common.imy` is 4793223
  bytes with 1374 entries and 7 pip `.so` —
  `PIL/_imaging.so` 482952, `PIL/_imagingft.so` 30520,
  `PIL/_imagingmath.so` 22736, `PIL/_imagingmorph.so`
  7800, `PIL/_imagingtk.so` 10232,
  `markupsafe/_speedups.so` 11624, `yaml/_yaml.so` 281024;
  `assets/chaquopy/stdlib-arm64-v8a.imy` has 48 entries,
  all 48 `.so` (CPython lib-dynload modules);
  `stdlib-common.imy`, `bootstrap.imy` and `app.imy`
  contain 0 `.so`.
- Total: 79 packaged `.so` entries counting nested
  (12 direct lib + 12 bootstrap-native + 7 pip + 48
  stdlib-imy). All 79 extracted to own temp for ELF checks
  are ELF64 with `readelf -h` Machine `AArch64`.

### LOAD alignment, DT_NEEDED, defined dynsyms

- LOAD alignment (`readelf -lW`, minimum LOAD `Align` per
  file): 76 of 79 have minimum >= 0x4000 (16384, the 16 KB
  value). **Three exceptions:** `libcrypto_chaquopy.so`,
  `libssl_chaquopy.so` and `libsqlite3_chaquopy.so`
  (3688 bytes each, the Chaquopy shim libraries) have
  minimum LOAD align 0x1000. So the merged lite APK does
  **not** satisfy "every `.so` is 16 KB-aligned" — this
  exception is recorded honestly, no fix was made this
  slice (audit only, no Gradle change), and a later build
  slice must address it or explicitly accept it. This
  narrows the slice-26 "pip `.so` alignment still owed"
  item to a precise answer for this APK: the 7 pip `.so`
  and the 48 stdlib-imy `.so` are >= 0x4000; the 3 shims
  are not.
- DT_NEEDED (`readelf -dW`) on the 12 direct libraries:
  `libonnxruntime.so` needs only `libdl.so`, `liblog.so`,
  `libm.so`, `libc.so` (merged-APK confirmation of the
  slice-35 AAR finding); `libsherpa-onnx-c-api.so` needs
  `libandroid.so`, `liblog.so`, `libonnxruntime.so`,
  `libm.so`, `libdl.so`, `libc.so`;
  `libsherpa-onnx-cxx-api.so` needs
  `libsherpa-onnx-c-api.so` plus the same set;
  `libsherpa-onnx-jni.so` needs `libandroid.so`,
  `liblog.so`, `libonnxruntime.so`, `libm.so`, `libdl.so`,
  `libc.so`; `libchaquopy_java.so` needs
  `libpython3.11.so`, `liblog.so`, `libm.so`, `libdl.so`,
  `libc.so`; `libpython3.11.so` needs `libm.so`,
  `libdl.so`, `libc.so`; each `_chaquopy` shim needs its
  matching `_python` library plus `libdl.so`, `libc.so`;
  `libcrypto_python.so`/`libssl_python.so`/
  `libsqlite3_python.so` need only `libm.so` (+ `libz.so`
  for sqlite3, + `libcrypto_python.so` for ssl) with
  `libdl.so`, `libc.so`. Across all 79 `.so` read, there
  is no DT_NEEDED entry named `libomp.so` or
  `libgomp.so`.
- Pip DT_NEEDED question (unresolved, recorded honestly):
  `PIL/_imaging.so` needs `libjpeg_chaquopy.so`,
  `PIL/_imagingft.so` needs `libfreetype.so`, and
  `yaml/_yaml.so` needs `libyaml-0.so`. No packaged `.so`
  entry with any of those three names exists in the direct
  listing or inside any `.imy` zip listing scanned. Whether
  the Chaquopy runtime supplies them another way is not
  evidenced by the APK listing and is not claimed either
  way here: PIL/yaml C-extension import remains unproven
  until an import/device test, and this slice claims
  neither "working" nor "broken" for those imports.
- Defined dynamic symbols (`nm -D --defined-only`, version
  suffixes after `@` stripped when counting) on the 12
  direct libraries: sherpa side — `libonnxruntime.so` 7,
  `libsherpa-onnx-c-api.so` 195, `libsherpa-onnx-cxx-api.so`
  2219, `libsherpa-onnx-jni.so` 139; Chaquopy side —
  `libpython3.11.so` 1655, `libchaquopy_java.so` 30,
  `libcrypto_python.so` 5377, `libssl_python.so` 517,
  `libsqlite3_python.so` 274, and 0 each for the three
  3688-byte shims. Result: 0 overlapping defined-symbol
  names across every sherpa-vs-Chaquopy-direct pair, 0
  overlapping pairs within the sherpa group, and 0 within
  the Chaquopy-direct group.

### Merged manifest permissions

- `aapt2 dump permissions` on the binary APK (merged
  manifest, exit 0) declares exactly these uses-permissions:
  `android.permission.RECORD_AUDIO`,
  `android.permission.FOREGROUND_SERVICE`,
  `android.permission.FOREGROUND_SERVICE_MICROPHONE`,
  `android.permission.POST_NOTIFICATIONS`,
  `android.permission.MANAGE_VOICE_KEYPHRASES`, and the
  app's own `dev.jumi.voice.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`.
  There is no `android.permission.INTERNET` and no
  `android.permission.ACCESS_NETWORK_STATE` in the merged
  permissions. The zero-INTERNET claim is scoped exactly
  to these merged-manifest permission declarations: it
  does not by itself prove network-capable bundled code
  (e.g. Chaquopy/OpenSSL libraries) unreachable or runtime
  network behaviour.

### Assets by zip listing

- `assets/asr/en` — 0 entries: no English whisper asset is
  in this lite APK (slice-11 exclusion holds in the built
  artifact, not only in `fetch_deps.sh`).
- Bangla ASR present: `assets/asr/bn/` encoder.onnx
  72828389, decoder.onnx 540689, joiner.onnx 259417,
  tokens.txt 6578 (4 files).
- KWS present: `assets/kws/` encoder int8 onnx 4599656,
  decoder onnx 759829, joiner int8 onnx 86629, tokens.txt
  1928, keywords.txt 30 (5 files). 4 + 5 = 9 asset paths,
  matching the 9-entry `ASSET_SHA256SUMS.txt` by path
  (contents were not re-hashed this slice).
- Notices asset: `assets/third_party_notices.md` central
  directory file size 272038 bytes, exactly matching the
  source notices size (listing evidence only this slice).

### What this does not prove

- Coexistence is NOT proven. Sequential on-device use
  (wake word -> ASR with 2 threads / KWS with 1 thread ->
  answer) was not run, and the CapNumThreads ASR=2/KWS=1
  observation remains device/log-owed — it is not claimed.
  Merged-APK binary evidence narrows, but does not prove,
  sequential on-device coexistence.
- The 16 KB exception (3 shims at 0x1000) and the pip
  `libjpeg_chaquopy.so`/`libfreetype.so`/`libyaml-0.so`
  supply question remain open for a later build/device
  slice. The full-debug APK (including its armeabi-v7a
  decision) was not downloaded or inspected.
- Shipped slot still honestly empty: loaded=False at
  `filesDir/models/jumi-1.gguf`; frozen
  spoken/status/pending_token wire unchanged; no runner,
  weights or training; `THIRD_PARTY_NOTICES.md` (272038
  bytes, sha256
  `4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`
  root==asset), `fetch_deps.sh` (SHERPA_VERSION 2.0.4 /
  SHERPA_SHA256
  `1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc`),
  Gradle, Kotlin and runtime untouched. Guarded by
  `test_beast_slice37.py`. Not a device claim.

### Sampling limits and explicit non-goals of slice 37

- Inspected: the lite artifact APK zip listing in full
  (928 entries), every `.imy` zip listing, `aapt2 dump
  permissions` + `dump badging`, `readelf -h/-l/-d` on
  temp-extracted copies of all 79 `.so`, and `nm -D
  --defined-only` on the 12 direct `lib/arm64-v8a/`
  libraries. Not read: DEX/resource bodies, native code
  bodies beyond ELF headers/DT_NEEDED/dynsym names,
  runtime import or device behaviour, the debug APK.
- No code change of any kind, no `.apk`/`.so` tracked or
  committed, no EN download/conversion/re-inclusion, no
  runner/weights/training, no main/merge, no Pixel/device
  claim. Frozen wire, empty slot, slice-11 exclusion and
  all prior slice verdicts/records remain intact.
## Slice 38 — AUDIT-ONLY pip-dependency-supply + 16KB-shim fix-feasibility (2026-12-14)

On top of `ceabd6dd852f3162eb8ceb5917502311a906ef50` (slice
37). This slice is **audit only**: **no Gradle, runtime,
fetch, Kotlin or notices code was changed, no fix was applied,
and no `.apk`/`.so` was committed or tracked.** It follows
the slice-37 merged lite-APK findings (3 Chaquopy shims at
LOAD align 0x1000; pip `libjpeg_chaquopy.so`/`libfreetype.so`/
`libyaml-0.so` supply unresolved) and closes the mechanism
question at the exact Chaquopy pin, plus a merged-APK
re-inspection for SONAME/path evidence. English ASR remains
excluded. The only library actually reused in Jumi remains
**smolagents 1.23.0**. Rankings are unchanged, including all
three runner KEEP-PINs (llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` slice 27,
LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef` slice 30,
ONNX Runtime GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` slice 31).
Coexistence is NOT proven by this slice. Verdict:
**PIP COMPANION SUPPLY BROKEN-BY-EVIDENCE AT STATIC PACKAGING
LEVEL FOR PIL, DEVICE IMPORT OUTCOME UNPROVEN; SHIM 16KB
GENERATION MECHANISM EVIDENCED, FIX DEFERRED TO A LATER
EXPLICIT BUILD SLICE**. No phone working/broken claim is made
without a Pixel import log.

### Chaquopy pin evidence (exact pin, no clone)

- Canonical repo `chaquo/chaquopy`, tag `16.0.0` = commit
  `8f02c3d6e1a68c8b960e31908e6a5e65e971180d`; `LICENSE.txt`
  MIT blob `d1d406923181acdce84d3d98939ad30d5e3865fa` 1076
  bytes (record only; bundled nothing this slice). Recursive
  tree at pin: 3429 entries, truncated false. Small pin files
  were fetched one at a time via API/raw into own temp and
  deleted after inspection; no repo was cloned. GitHub
  code-search API was rate-limited once during the audit
  (403); raw fetches were unaffected and were used instead.
- `target/android-env.sh` (read full): `ndk_version=
  27.1.12297006`; `CC`/`CXX` are plain NDK clang drivers
  (`${clang_triplet}${api_level}-clang`, no LDFLAGS-injecting
  wrapper) and the script exports
  `LDFLAGS="-Wl,--build-id=sha1 -Wl,--no-rosegment -Wl,-z,max-page-size=16384"`
  plus `-Wl,--no-undefined`. Plain clang does not consume
  the `LDFLAGS` environment variable by itself.
- `product/runtime/build.gradle`: CMake configure for
  non-host ABIs passes
  `-DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON` — consistent
  with Chaquopy's own CMake-built libraries being
  16KB-aligned in slice 37.
- Shim generation, `target/package-target.sh`: after
  sourcing `android-env.sh` ("For CC and STRIP"), for
  `crypto`/`ssl`/`sqlite3` it links
  `lib<name>_chaquopy.so` with
  `"$CC" -shared "-L$prefix/lib" "-l<name>_python" "-Wl,-soname=lib<name>_chaquopy.so"`.
  That link command does not pass `$LDFLAGS` and does not
  pass `-Wl,-z,max-page-size=16384` explicitly. The comment
  states the `_chaquopy` libraries exist "for compatibility
  with existing wheels". `target/unpackage-target.sh`
  symlinks `*_chaquopy.so` -> stripped name at build time.
  This generation mechanism is consistent with the slice-37
  observation (three 3688-byte shims at LOAD align 0x1000);
  the exact reason the exported flag did not apply remains
  a strongly evidenced inference, not a binary proof.
- Shim loading is real startup behaviour, not dead weight:
  `AndroidPlatform.loadNativeLibs()` (pin lines 261-276,
  "The "python" suffix is the actual library; "chaquopy" is
  a stub for compatibility with existing wheels") pre-loads
  OpenSSL/SQLite by looping suffixes `chaquopy`/`python`
  and calling `System.loadLibrary("crypto_"+suffix)`,
  `("ssl_"+suffix)`, `("sqlite3_"+suffix)`. Excluding the
  shims from the APK therefore risks `UnsatisfiedLinkError`
  at Python init; excluding the shims is rejected (see fix
  options below).
- Pip native-dependency supply path,
  `product/runtime/src/main/python/java/android/importer.py`:
  `ExtensionAssetLoader.create_module` calls
  `finder.extract_so(path)` -> `extract_if_changed` +
  `load_needed(path)`; `load_needed` reads `DT_NEEDED` and
  for each soname tries `ctypes.CDLL(soname, RTLD_GLOBAL)`,
  recording `None` on `FileNotFoundError`. The CDLL/finder
  overrides (`extract_lib`,
  `CDLL_init_override`) extract `chaquopy/lib/<filename>`
  from the requirements zip on demand. So the intended
  supply path for pip companion libraries is a
  `chaquopy/lib/<soname>` entry inside the requirements
  `.imy` zip, extracted at import time.
- `server/pypi/build-wheel.py`: `STANDARD_LIBS` includes the
  Chaquopy-provided `libcrypto_chaquopy.so`,
  `libsqlite3_chaquopy.so`, `libssl_chaquopy.so` at api
  level 0; host requirements are build-time only (host
  wheels are unzipped into `host_env/chaquopy/lib` during
  the wheel build, NOT packaged into the built wheel);
  unknown linked libraries fail the build; and host
  companion packages are added as `Requires-Dist` to wheel
  METADATA when not already declared. That is exactly the
  METADATA shape seen in the merged APK below.
- Companion recipes at pin: `chaquopy-libjpeg` builds
  libjpeg-turbo then renames to `lib/libjpeg_chaquopy.so`
  (SONAME patch avoids clash with the system copy);
  `chaquopy-freetype` SONAME is `libfreetype.so`;
  `pillow` meta at pin lists host `chaquopy-libjpeg 1.5.3`
  and `chaquopy-freetype 2.9.1`. The `pyyaml`/
  `chaquopy-libyaml` in-tree recipe paths were 404 at pin,
  so the libyaml mechanism at pin is NOT evidenced by an
  in-tree recipe.
- `product/runtime/docs/sphinx/changelog.rst` at pin tops
  at 15.0.1 (2023-12-24) with zero hits for
  `16384`/`16KB`/page-size/flexible: the changelog is stale
  relative to the 16.0.0 tag and gives no 16KB-fix context
  at pin. `android.rst` documents `extractPackages` as
  extracting declared packages to real files at runtime;
  Jumi declares none (see local facts).

### Jumi local facts (read directly)

- `app/build.gradle.kts`: Chaquopy plugin `16.0.0` (line 7);
  `compileSdk 34`, `targetSdk 34`, `minSdk 26`, versionCode
  6, versionName `4.0.0-dev37` (`-lite` suffix under
  `-PjumiLite`); the `packaging` block only excludes
  `META-INF/*.kotlin_module` (no `jniLibs` options, no
  `useLegacyPackaging`, no `extractNativeLibs`, no
  `extractPackages` anywhere); `gradle.properties` has no
  page-size/flexible property.
- Pip block (lines 91-110): `options("--no-deps")` is
  deliberate — the comment states it is the ONLY way to
  keep `hf-xet` out — with a hand-listed closure of 22
  pinned entries (7 roots + 15 transitive), including
  `smolagents==1.23.0`, `pillow==11.0.0`, `pyyaml==6.0.3`,
  `markupsafe==3.0.3`. There are NO
  `chaquopy-libjpeg`/`chaquopy-freetype`/`chaquopy-libyaml`
  installs in the block: the companion packages that the
  pillow/pyyaml wheel METADATA declare are deliberately
  not installed by the hand-list.
- Jumi's own runtime code imports none of the `.so`-bearing
  packages directly: grep for `PIL`/`yaml`/`markupsafe`
  under `jumi_runtime/` returns zero hits. The exposure is
  indirect, through smolagents (next section).
  `jumi_runtime/smolagents_model.py` guards the smolagents
  import (`try: from smolagents import Tool,
  ToolCallingAgent`, except sets
  `_SMOLAGENTS_AVAILABLE = False`) and `available()` returns
  that flag, so a failed smolagents import degrades
  honestly instead of crashing at import of Jumi itself.

### smolagents 1.23.0 import chain (pinned wheel grepped)

Downloaded only the pinned `smolagents==1.23.0` wheel from
PyPI to own temp, grepped it, and deleted it after
inspection. Chain:

- `smolagents/__init__.py` line 19: `from .agent_types
  import *` (first import).
- `agent_types.py` line 23: unguarded top-level
  `import PIL.Image`.
- `agents.py` line 33: unguarded `import yaml`; the PIL
  imports in `agents.py` line 45 and `memory.py` line 12
  are `TYPE_CHECKING`-guarded (not runtime).
- `tools.py:696` and `_function_type_hints_utils.py:419`
  import PIL function-locally; `vision_web_browser.py:6`
  and `remote_executors.py:33` import `PIL.Image` at top
  level (`remote_executors` is in the `__init__` import
  list).
- So `import smolagents` -> `agent_types` -> `PIL.Image`
  -> `PIL/Image.py` line 97 `from . import _imaging as
  core` -> `PIL/_imaging.so`, whose `DT_NEEDED` includes
  `libjpeg_chaquopy.so`. This is a runtime import chain,
  not a Jumi-code direct import.

### Merged-APK re-inspection (run 49186713724 lite)

Re-downloaded only the already-audited lite artifact of CI
run `49186713724` (headSha
`ceabd6dd852f3162eb8ceb5917502311a906ef50`) via `gh` into
own temp (`/dev/shm/apk38`, deleted after inspection); the
debug artifact was not downloaded. Extracted
`app-debug.apk` 147096357 bytes, sha256
`d8aac09d955cc94d21fd4876683c114252d4cd325a6d8157d208a63a283500f`;
928 entries; the 79 `.so` inventory and sizes match slice
37 exactly (3 shims 3688 bytes each). New checks this slice:

- Name searches across direct + nested `.imy` entries: no
  entry named with `jpeg`/`freetype`/`libyaml` `.so`
  anywhere (only PIL Python plugin files), and NO
  `chaquopy/lib/` entries in any `.imy` — the intended
  `extract_lib` supply path is absent from the package.
- `DT_SONAME` sweep (`readelf -d` on all 79 extracted
  `.so`): no packaged `.so` has SONAME
  `libjpeg_chaquopy.so`, `libfreetype.so` or `libyaml-0.so`
  under any filename. Pip confirmations:
  `PIL/_imaging.so` NEEDED includes `libjpeg_chaquopy.so`;
  `PIL/_imagingft.so` NEEDED `libfreetype.so`;
  `yaml/_yaml.so` NEEDED `libyaml-0.so`;
  `markupsafe/_speedups.so` NEEDED only
  `libm.so`/`libpython3.11.so`/`libdl.so`/`libc.so` (clean).
  Shims carry their own SONAME and NEED the matching
  `_python` lib plus `libdl.so`/`libc.so`.
- Wheel METADATA inside `requirements-common.imy`:
  pillow-11.0.0 declares `Requires-Dist:
  chaquopy-freetype (>=2.9.1)` and `chaquopy-libjpeg
  (>=1.5.3)`; pyyaml-6.0.3 declares `Requires-Dist:
  chaquopy-libyaml (>=0.2.5)`; markupsafe-3.0.3 declares
  none. The companion packages are declared runtime
  dependencies that Jumi's `--no-deps` hand-list
  deliberately does not install.
- `assets/chaquopy/build.json`: `"extract_packages": []`
  (Jumi sets no `extractPackages`, confirmed in the built
  artifact).
- `yaml/__init__.py` in the APK:
  `try: from .cyaml import *; __with_libyaml__ = True;
  except ImportError: __with_libyaml__ = False` — a
  pure-python fallback is code-evidenced in the shipped
  file.

### Verdicts (exact scoped wording)

- **PIL companion supply: BROKEN-BY-EVIDENCE at static
  packaging level.** `PIL/_imaging.so` (and
  `PIL/_imagingft.so`) declare `libjpeg_chaquopy.so`
  (`libfreetype.so`) in `DT_NEEDED`; the declared companion
  packages are excluded by the `--no-deps` hand-list and
  are absent by filename, by SONAME, and by the intended
  `chaquopy/lib/` path in the merged APK. The expected
  on-device path is `import smolagents` -> unguarded
  `PIL.Image` in `agent_types.py` -> `_imaging` load
  failure -> Jumi's guarded fallback
  (`_SMOLAGENTS_AVAILABLE=False`, `available()` False).
  The on-device import outcome remains UNPROVEN until a
  Pixel log showing the actual import/`available()`
  result exists; this slice does not claim the phone is
  broken or working.
- **yaml companion supply: absent, but fallback
  code-evidenced.** `yaml/_yaml.so` needs
  `libyaml-0.so`, which is not packaged under any name/
  SONAME/path either; however the shipped `yaml/__init__.py`
  pure-python fallback (`__with_libyaml__ = False` on
  `ImportError`) means `import yaml` is expected to
  survive without the C extension (`CLoader` unavailable).
  Same device-proof caveat: UNPROVEN on phone until a log.
- **markupsafe supply: fine by evidence.**
  `markupsafe/_speedups.so` `DT_NEEDED` is clean (only
  `libm`/`libpython3.11`/`libdl`/`libc`).
- **16KB shims: generation mechanism evidenced, fix
  deferred.** The pin's `package-target.sh` link command
  lacks `-Wl,-z,max-page-size=16384` and does not pass
  `$LDFLAGS`; `CC` is a plain NDK clang driver that does
  not read `LDFLAGS` from the environment — consistent
  with the observed align 0x1000 for the three shims.
  Fix options for a later explicit build slice, with
  risks: (1) check a newer Chaquopy pin whose
  `package-target.sh` may pass the flag (the pin changelog
  has no 16KB entries; never float a pin without its own
  audit); (2) relink/replace the 3 shims in the CI build
  with explicit `-Wl,-z,max-page-size=16384` against the
  matching `_python` libs, re-proving SONAME/NEEDED/align
  (fragile: modifies Maven-distributed artifacts);
  (3) EXCLUDE the shims — REJECTED by evidence:
  `AndroidPlatform.loadNativeLibs()` `System.loadLibrary`s
  both suffixes at startup, so exclusion risks
  `UnsatisfiedLinkError` breaking Python init;
  (4) explicit acceptance while `targetSdk=34` (Pixel 6
  is a 4KB-page device), with a revisit obligation at
  targetSdk 35 / 16KB devices. Recommendation recorded
  for the later slice: try (1) first, else (2), else (4)
  documented; not (3). No Gradle change this slice.
- **Pip fix recorded for a later slice:** add exact-pinned
  companion installs (`chaquopy-libjpeg`,
  `chaquopy-freetype`, `chaquopy-libyaml`) to the
  `--no-deps` hand-list — preserving `--no-deps` (the
  `hf-xet` exclusion is deliberate) — after verifying
  chaquo-index availability, wheel contents
  (`chaquopy/lib/*.so`), and adding the companion license
  texts (libjpeg-turbo/freetype/libyaml are NOT currently
  in the notices) in that slice. `extractPackages` does
  not supply missing libraries and is not a fix.

### What this does not prove

- Coexistence is NOT proven. Sequential on-device use
  (wake word -> ASR with 2 threads / KWS with 1 thread ->
  answer) was not run, and the CapNumThreads ASR=2/KWS=1
  observation remains device/log-owed — it is not claimed.
- Shipped slot still honestly empty: loaded=False at
  `filesDir/models/jumi-1.gguf`; frozen
  spoken/status/pending_token wire unchanged; no runner,
  weights or training; `THIRD_PARTY_NOTICES.md` (272038
  bytes, sha256
  `4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`
  root==asset), `fetch_deps.sh` (SHERPA_VERSION 2.0.4 /
  SHERPA_SHA256
  `1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc`),
  Gradle, Kotlin and runtime untouched. English whisper
  remains excluded from all CI APK builds (9-entry
  `ASSET_SHA256SUMS.txt`). Guarded by
  `test_beast_slice38.py`. Not a device claim.

### Sampling limits and explicit non-goals of slice 38

- Read at pin: `android-env.sh` full, `package-target.sh`,
  `unpackage-target.sh`, `AndroidPlatform.java`
  `loadNativeLibs`, `importer.py` loader paths,
  `build-wheel.py` requirement handling, companion recipes
  named above, `changelog.rst` (grep), `android.rst`
  `extractPackages` docs. NOT read: full Chaquopy tree
  bodies, native C++ bodies, the libyaml in-tree recipe
  (404 at pin), newer Chaquopy pins (option 1 untested).
- Merged-APK checks: zip listings direct + nested,
  `readelf -d` DT_NEEDED/DT_SONAME on all 79 `.so`,
  METADATA greps, `build.json` read, `yaml/__init__.py`
  fallback read. NOT done: any device install/import run,
  relinking, Gradle change, companion download/install.
- No code change of any kind, no `.apk`/`.so` tracked or
  committed, no EN download/conversion/re-inclusion, no
  runner/weights/training, no main/merge, no Pixel/device
  claim. Frozen wire, empty slot, slice-11 exclusion and
  all prior slice verdicts/records remain intact except
  where slice-38 evidence explicitly narrows the pip/shim
  questions above.
## Slice 39 — AUDIT-ONLY pip-companion exact-pin/license preflight + Chaquopy 16.1.0 16KB-shim option (1) check (2026-12-14)

On top of `edbc9715d88c6412061103b750a3d9e09c1712ff` (slice
38). This slice is **audit only**: **no Gradle, runtime,
fetch, Kotlin or notices code was changed, no pip fix and no
pin move was applied, and no `.apk`/`.so`/`.whl` was committed
or tracked.** It preflights the two later fixes recorded in
slice 38: (Part A) exact-pin/license verification for the
three declared Chaquopy pip companions, and (Part B) whether
a newer Chaquopy pin already links the three `_chaquopy`
stubs in 16 KB mode (slice-38 option 1). Scoped wording from
slice 38 is carried verbatim where it still applies: PIL
companion supply is **BROKEN-BY-EVIDENCE at static packaging
level**, and the on-device import outcome remains **UNPROVEN**
until a Pixel import log exists; this slice does not claim
phone import works or is broken. English ASR remains
excluded. The only library actually reused in Jumi remains
**smolagents 1.23.0**. Rankings are unchanged, including all
three runner KEEP-PINs (llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` slice 27,
LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef` slice 30,
ONNX Runtime GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` slice 31).
Coexistence is NOT proven by this slice. Verdict:
**PART A PREFLIGHT-READY-FOR-LATER-EXPLICIT-PIP-FIX-SLICE;
PART B OPTION (1) GO VIA CHAQUOPY 16.1.0 (SCRIPT-LEVEL
EVIDENCE, CI RE-PROOF OWED IN THE LATER BUILD SLICE)**.

### Part A evidence — Chaquopy pip companions (index + wheels)

- Index: `https://chaquo.com/pypi-13.1/` is the native
  package repository used by Chaquopy 13.1 and later
  (16.0.0 included); the three companion package pages
  return HTTP 200 there. Wheel downloads for inspection
  went to own temp (`/dev/shm/s39pip`, `/dev/shm/s39pip2`)
  and were **deleted after inspection**; nothing was copied
  into the repo and no binary is tracked.
- Exact pin candidates (minimum versions satisfying the
  re-verified consumer constraints below, and the only
  versions in the index for libjpeg/libyaml):
  - `chaquopy-libjpeg==1.5.3` resolves to
    `chaquopy_libjpeg-1.5.3-1-py3-none-android_21_arm64_v8a.whl`
    (176242 bytes, sha256
    `5555be57a2633fb5a3c0c810e89c8b705c471e3dabd95aa596fc7fdd48322728`;
    the index carries only build 1 for this version).
  - `chaquopy-freetype==2.9.1` resolves at preflight time to
    build 2,
    `chaquopy_freetype-2.9.1-2-py3-none-android_21_arm64_v8a.whl`
    (533849 bytes, sha256
    `7a8262dc69d1bbf7209b3b7576744743670bd5a8cba48c7d8f08c151943ccbc7`;
    build 1 also exists in the index — `==2.9.1` picks the
    highest build, so the later slice must re-verify the
    resolved filename/hash in the CI download log; this
    build-tag float is recorded as a risk, not hidden).
  - `chaquopy-libyaml==0.2.5` resolves to
    `chaquopy_libyaml-0.2.5-0-py3-none-android_24_arm64_v8a.whl`
    (58012 bytes, sha256
    `77f594d82adf2a1baf5f8340324ef06b7f54b1b0725b7d9b4ce8367e270ad5a2`).
  All three tags are `py3-none-android_*_arm64_v8a`
  (Python-version agnostic, compatible with Chaquopy 16.0.0 /
  Python 3.11; `android_21`/`android_24` platform tags are
  at or below Jumi `minSdk 26`).
- Declaring consumer constraints re-verified from the
  Chaquopy-index wheels themselves (not generic PyPI
  wheels): `pillow-11.0.0-0-cp311-cp311-android_24_arm64_v8a.whl`
  (582690 bytes, sha256
  `c40b2d55a04720f60792769717c54442924dfb776d73a4312e9c2e7ae6aee3dc`)
  METADATA declares `Requires-Dist: chaquopy-freetype
  (>=2.9.1)` and `chaquopy-libjpeg (>=1.5.3)`;
  `pyyaml-6.0.3-0-cp311-cp311-android_24_arm64_v8a.whl`
  (136080 bytes, sha256
  `75013ba172066d8e009cf8c7a2fa7a2b2d9e83fc9913470d7f5f707872c4885d`)
  METADATA declares `chaquopy-libyaml (>=0.2.5)`;
  `smolagents-1.23.0` PyPI wheel (148412 bytes, sha256
  `4851cb6a27e5adc1b916b61991d1d2a7cedf4947677d0ae92b3a9cc6d29c5528`)
  declares `pillow>=10.0.1` (11.0.0 satisfies it) and no
  direct chaquopy/yaml requirement (the known hand-list
  compensation stands).
- Wheel contents / license metadata / packaged libraries
  (each wheel METADATA is Metadata-Version 1.2 with only
  Name/Version/empty Summary — **no License field and no
  Requires-Dist**, so each companion declares **zero**
  further pip transitive requirements; license identity
  comes from the dist-info license files bundled in the
  wheel):
  - libjpeg wheel carries
    `chaquopy/lib/libjpeg_chaquopy.so` (483520 bytes,
    sha256
    `d2f3b50ac7f4a7019de5b0a7394e2f7f1fe7335f56c285f9550e64333597b193`),
    DT_SONAME `libjpeg_chaquopy.so` (matches the
    `DT_NEEDED` slice 38 found in `PIL/_imaging.so`),
    DT_NEEDED only `libm.so`/`libdl.so`/`libc.so`, every
    LOAD align `0x10000` (16 KB-safe). License file
    `chaquopy_libjpeg-1.5.3.dist-info/LICENSE.md` (5343
    bytes, sha256
    `5c08657eda60b7946a913ee22ac73603335a468a6aa95204506a1586a8d677ee`):
    the libjpeg-turbo roll-up covering the IJG License,
    the Modified (3-clause) BSD License, and the zlib
    License.
  - freetype wheel carries `chaquopy/lib/libfreetype.so`
    (834864 bytes, sha256
    `8301778e995a698b9273cd0a95d4e884fd30be6802b55a246cbf60ae09216172`),
    DT_SONAME `libfreetype.so`, DT_NEEDED
    `libm.so`/`libz.so`/`libdl.so`/`libc.so`, every LOAD
    align `0x1000` (**not** 16 KB-aligned — adding this
    wheel introduces a new 16 KB exception that the later
    slice must record explicitly; it does not block
    `targetSdk 34` / Pixel 6 4 KB operation, but the pip
    fix alone must not be described as making the APK
    16 KB-clean). License file
    `chaquopy_freetype-2.9.1.dist-info/FTL.TXT` (6743
    bytes, sha256
    `08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1`):
    the FreeType Project License (2006-Jan-27). The wheel
    bundles FTL only (no Apache-2.0 text in the wheel).
  - libyaml wheel carries `chaquopy/lib/libyaml-0.so`
    (193040 bytes, sha256
    `408d052e0bbf658ab3f9c45d70c371767e42045e09d379cb02555e07e5860871`),
    DT_SONAME `libyaml-0.so`, DT_NEEDED only
    `libm.so`/`libdl.so`/`libc.so`, every LOAD align
    `0x4000` (16 KB-safe). License file
    `chaquopy_libyaml-0.2.5.dist-info/License` (1101
    bytes, sha256
    `c40112449f254b9753045925248313e9270efa36d226b22d82d4cc6c43c57f29`):
    MIT-style text (Ingy döt Net / Kirill Simonov).

### Part A execution plan recorded for the later explicit pip-fix slice

1. `platform/android-voice/app/build.gradle.kts` pip block,
   under the preserved `options("--no-deps")` (the `hf-xet`
   exclusion stays deliberate), add exactly:
   `install("chaquopy-libjpeg==1.5.3")`,
   `install("chaquopy-freetype==2.9.1")`,
   `install("chaquopy-libyaml==0.2.5")`
   (22 hand-listed installs become 25; update the count
   comment in that slice).
2. Notices owed in that slice (not this one): bundle the
   three wheel license texts verbatim (libjpeg-turbo
   `LICENSE.md` 5343 bytes sha256 `5c08657e...`, FreeType
   `FTL.TXT` 6743 bytes sha256 `08c13575...`, libyaml
   `License` 1101 bytes sha256 `c4011244...`) in Appendix
   1/2 of `THIRD_PARTY_NOTICES.md`, root==asset
   byte-identical, new size/hash recorded then.
3. CI proof steps in that slice: merged-APK listing shows
   `chaquopy/lib/libjpeg_chaquopy.so`,
   `chaquopy/lib/libfreetype.so` and
   `chaquopy/lib/libyaml-0.so` in the requirements zip;
   `readelf` re-proof that each DT_SONAME matches its
   filename, that `PIL/_imaging.so`/`PIL/_imagingft.so`
   DT_NEEDED entries are now satisfiable by packaged name,
   per-file LOAD align (expect the freetype `0x1000`
   exception recorded, not hidden), and evidence for how
   `libfreetype.so`'s `libz.so` DT_NEEDED is supplied
   (packaged or system); Python import evidence only as
   far as CI allows — host import tests are not on-device
   proof, and the Pixel import/`available()` log remains
   the device proof step.
4. Risks/rollback: freetype build-tag float (verify the
   resolved wheel filename and sha256 `7a8262dc...` in the
   CI log; if the index publishes a newer build, stop and
   re-audit that build's contents), freetype 16 KB align
   exception (explicit acceptance at `targetSdk 34` or a
   separate relink decision — never silently claim
   16 KB-clean), `libz.so` supply to be evidenced in CI,
  chaquo.com index availability at build time. Rollback is
   removing the three install lines (and reverting the
   notices addition) on the feature branch; main is never
   touched.
5. Verdict: **PREFLIGHT-READY-FOR-LATER-EXPLICIT-PIP-FIX-SLICE**
   under the four recorded conditions above. Slice-38
   scoped wording is unchanged: static BROKEN-BY-EVIDENCE,
   device UNPROVEN until a Pixel import log.

### Part B evidence — newer Chaquopy pins and the shim link

- Upstream `chaquo/chaquopy` releases newer than the exact
  pin `8f02c3d6e1a68c8b960e31908e6a5e65e971180d` (tag
  16.0.0): **16.1.0** (changelog 2025-05-07, release
  2025-05-08, commit
  `0500374981298fb3a8e5879b56afd64f4b9bc9e0`), **17.0.0**
  (2025-12-01), **17.1.0** (2026-10-12), **17.2.0**
  (2026-10-26, commit
  `1f63c93d8beaf7062fbe51888ab9235475df3bb8`). There is no
  16.0.1.
- `target/package-target.sh` (fetched raw at each tag into
  own temp, deleted after inspection; no clone):
  - at 16.0.0 (5169 bytes, sha256
    `dbbc8236ea282811f4f024bbce5717482b775845784b793066c42642221551b4`)
    line 102 is `"$CC" -shared ... "-Wl,-soname=$chaquopy_name"`
    — **no `$LDFLAGS`** (the slice-38 mechanism).
  - at 16.1.0 and 17.0.0 (identical, 5085 bytes, sha256
    `99b8a249f632fe17bec638af52ed2ef7e05224c55516c8b7d01d0df686bbb5b8`)
    line 102 is `"$CC" $LDFLAGS -shared ...`.
  - at 17.1.0 and 17.2.0 (identical, 5102 bytes, sha256
    `56ff97828b65f24bc81a585d9726fbd9e73f0d869d462b0e61343254c8399dad`)
    the same `"$CC" $LDFLAGS -shared ...` line.
- `target/android-env.sh` at 16.0.0, 16.1.0, 17.0.0 and
  17.2.0 alike: line 62 exports
  `LDFLAGS="-Wl,--build-id=sha1 -Wl,--no-rosegment -Wl,-z,max-page-size=16384"`
  (with `--no-undefined`, `-lm` and `-L$prefix/lib`
  appended later), and `CC` is a plain NDK clang driver
  (line 46). So from 16.1.0 the exported
  `-Wl,-z,max-page-size=16384` actually reaches the stub
  link command; at 16.0.0 it did not.
- Changelog (`product/runtime/docs/sphinx/changelog.rst`)
  16.1.0 Features: "The `_chaquopy` stub libraries for
  OpenSSL and SQLite are now **linked in 16 KB mode**
  (#1324)"; "Android Gradle plugin version 8.9 is now
  supported (#1340)"; `.pth`-processing and importer
  SOABI-suffix bugfixes; the default-Python
  fewer-packages warning removed (#1272). The 16.1.0
  section lists no runtime-Python update and no `minSdk`
  raise (16.0.0's `minSdk` at least API 24 and runtime
  Python 3.11.10 carry; Jumi `minSdk 26` / Python 3.11
  unaffected). 17.0.0 additionally: pip `--only-binary`,
  `buildPython` must match the app Python major/minor,
  default Python 3.10 with 3.8/3.9 dropped, AGP 7.0–7.2
  dropped, AGP 9.0–9.4 supported, runtime Python 3.11.14,
  and "Devices with 16 KB pages are now supported by
  Chaquopy itself. However, many existing Android wheels
  will still fail to load on 16 KB devices. For best
  compatibility with these devices, use Python 3.13 or
  later. (#1171)". At the 17.2.0 tag the changelog's
  newest section is still 17.1.0 (no 17.2.0 section at
  tag — recorded as observed).
- Compatibility surface vs Jumi (AGP 8.5.2, Kotlin
  1.9.24, Java 17, compile/targetSdk 34, minSdk 26,
  Python 3.11 explicit, plugin 16.0.0, Kotlin DSL):
  16.1.0 is the same 16.x plugin/DSL line — Kotlin DSL
  support is carried from 15.0.1, no compileSdk/targetSdk
  raise and no Python-version change appear in the
  sections read, and the asset/stub layout is unchanged
  (same script loop generating the same three
  `_chaquopy` names). AGP 8.5.2 is below the newly
  supported 8.9, but no 16.x section drops 8.5.x (15.0.1
  supported 8.1–8.5; 16.0.0 added 8.6–8.8), and Jumi CI
  already builds plugin 16.0.0 with AGP 8.5.2 today —
  the later slice's CI run is the proof step, not an
  assumption. 17.x passes the same flag but adds
  `--only-binary`, same-minor `buildPython`, and AGP-9
  surface that this fix does not need.
- Verdict on slice-38 option (1): **GO via Chaquopy
  16.1.0** (commit
  `0500374981298fb3a8e5879b56afd64f4b9bc9e0`) — the
  smallest newer pin whose `package-target.sh` passes
  `$LDFLAGS` and whose changelog states the stubs are
  linked in 16 KB mode. This is script-level evidence
  only: the later explicit build slice must bump the
  plugin version string 16.0.0 -> 16.1.0 and re-prove in
  the merged APK that all three shims reach LOAD align
  >= 0x4000 with SONAME/NEEDED unchanged. If that CI
  proof fails, option (2) CI relink remains the fallback,
  else option (4) documented acceptance at `targetSdk
  34`. Option (3) exclusion remains **rejected** —
  slice-38's `AndroidPlatform.loadNativeLibs()`
  evidence stands and no new evidence overturns it.
  Note the wider 16 KB-device caveat stands regardless:
  Part A's freetype `.so` sits at align `0x1000`, and the
  17.0.0 changelog warns many existing Android wheels
  may still fail on 16 KB devices; Pixel 6 (4 KB pages)
  at `targetSdk 34` is unaffected.

### What this does not prove

- Coexistence is NOT proven. Sequential on-device use
  (wake word -> ASR with 2 threads / KWS with 1 thread ->
  answer) was not run, and the CapNumThreads ASR=2/KWS=1
  observation remains device/log-owed — it is not claimed.
- Shipped slot still honestly empty: loaded=False at
  `filesDir/models/jumi-1.gguf`; frozen
  spoken/status/pending_token wire unchanged; no runner,
  weights or training; `THIRD_PARTY_NOTICES.md` (272038
  bytes, sha256
  `4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`
  root==asset), `fetch_deps.sh` (SHERPA_VERSION 2.0.4 /
  SHERPA_SHA256
  `1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc`),
  Gradle (plugin still 16.0.0, `--no-deps` hand-list
  unchanged, no companion installs yet), Kotlin and
  runtime untouched. English whisper remains excluded
  from all CI APK builds (9-entry
  `ASSET_SHA256SUMS.txt`). Guarded by
  `test_beast_slice39.py`. Not a device claim.

### Sampling limits and explicit non-goals of slice 39

- Read/verified: Chaquopy pip index pages for the three
  companions; the three candidate arm64 wheels in full
  (entry lists, METADATA, dist-info license files,
  `readelf` SONAME/NEEDED/LOAD-align on their `.so`);
  Chaquopy-index pillow 11.0.0 and pyyaml 6.0.3 wheel
  METADATA; smolagents 1.23.0 PyPI wheel METADATA;
  GitHub releases list for `chaquo/chaquopy`;
  `package-target.sh` at 16.0.0/16.1.0/17.0.0/17.1.0/17.2.0;
  `android-env.sh` at 16.0.0/16.1.0/17.0.0/17.2.0;
  changelog sections 16.0.0–17.1.0 at the relevant tags.
  NOT read: full Chaquopy trees or native bodies, other
  ABIs' companion wheels, freetype build 1's contents
  (only its existence in the index), companion build
  recipes, any merged APK (no fix applied to inspect).
- Small wheel/text downloads went to own temp
  (`/dev/shm/s39pip`, `/dev/shm/s39pip2`, `/dev/shm/s39chaq`,
  `/dev/shm/s39chaq2`, `/dev/shm/s39chg`) and were deleted
  after inspection; no repo was cloned and nothing beyond
  small texts/wheels was downloaded.
- No code change of any kind, no `.apk`/`.so`/`.whl`
  tracked or committed, no EN download/conversion/
  re-inclusion, no runner/weights/training, no pin move,
  no main/merge, no Pixel/device claim. Frozen wire,
  empty slot, slice-11 exclusion and all prior slice
  verdicts/records remain intact except where slice-39
  evidence explicitly narrows the pip-fix and
  option-(1) questions above.

## Slice 40 — EXECUTION pip companion supply fix (preflight-ready in slice 39) (2026-12-14)

On top of `0b089413950019206500aaae6e7c5389b0d2f15b` (slice
39). This slice **executes** the pip companion supply fix
preflight-ready in slice 39, and nothing else: exactly 3 new
`install(...)` lines in the Chaquopy pip block of
`platform/android-voice/app/build.gradle.kts` under the
preserved `options("--no-deps")`, plus the three full license
texts in the notices (root + bundled asset, byte-identical),
docs and tests. **No Chaquopy plugin bump this slice** (plugin
stays 16.0.0; the 16.1.0 shim fix is the next separate gate),
no runtime/Kotlin/fetch_deps/sherpa changes, no pin moves, no
English ASR change, no runner/weights. Scoped wording carried
from slices 38-39: the static supply defect was evidenced
missing by filename/SONAME in the pre-fix merged APK; whether
the on-device import actually works remains **UNPROVEN** until
a Pixel import log exists — this slice claims no phone result
in either direction. English ASR remains excluded. The only
library actually reused in Jumi remains **smolagents 1.23.0**.
Rankings are unchanged, including all three runner KEEP-PINs
(llama.cpp `261cd49cda06bcecb74380acc9c6565a22fd0a79` slice 27,
LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef` slice 30,
ONNX Runtime GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` slice 31).
Coexistence is NOT proven by this slice. CapNumThreads ASR/KWS threading remains device/log-owed and is not claimed here.

### Step 0 re-verification (unchanged, else stop)

Index `https://chaquo.com/pypi-13.1/` re-listed live: libjpeg
carries only build 1 for 1.5.3; freetype carries builds 1 and
2 for 2.9.1 (so `==2.9.1` resolving the highest build is a
recorded build-tag float risk — resolved filename/hash must
match the evidence below or the slice stops); libyaml carries
only build 0 for 0.2.5. The three arm64 wheels were fetched to
own temp (`/dev/shm/s40wheels`), hashed, `readelf`-checked and
deleted after license extraction; no wheel/binary was
committed:

- `chaquopy-libjpeg==1.5.3` -> build 1
  `chaquopy_libjpeg-1.5.3-1-py3-none-android_21_arm64_v8a.whl`
  (176242 bytes, sha256
  `5555be57a2633fb5a3c0c810e89c8b705c471e3dabd95aa596fc7fdd48322728`),
  `chaquopy/lib/libjpeg_chaquopy.so` SONAME
  `libjpeg_chaquopy.so`, LOAD align 0x10000.
- `chaquopy-freetype==2.9.1` -> resolved build 2
  `chaquopy_freetype-2.9.1-2-py3-none-android_21_arm64_v8a.whl`
  (533849 bytes, sha256
  `7a8262dc69d1bbf7209b3b7576744743670bd5a8cba48c7d8f08c151943ccbc7`),
  `chaquopy/lib/libfreetype.so` SONAME `libfreetype.so`, LOAD
  align 0x1000 — a NEW 16KB exception this fix introduces;
  the merged APK remains NOT every-.so-16KB. Its DT_NEEDED
  includes `libz.so`; libz supply in the merged APK is checked
  at CI inspection.
- `chaquopy-libyaml==0.2.5` -> build 0
  `chaquopy_libyaml-0.2.5-0-py3-none-android_24_arm64_v8a.whl`
  (58012 bytes, sha256
  `77f594d82adf2a1baf5f8340324ef06b7f54b1b0725b7d9b4ce8367e270ad5a2`),
  `chaquopy/lib/libyaml-0.so` SONAME `libyaml-0.so`, LOAD align
  0x4000.

All three hashes/SONAMEs match the slice-39 evidence exactly;
nothing floated. Bundled license files re-verified from the
fetched wheels: libjpeg-turbo `LICENSE.md` (5343 bytes, sha256
`5c08657eda60b7946a913ee22ac73603335a468a6aa95204506a1586a8d677ee`),
FreeType `FTL.TXT` (6743 bytes, sha256
`08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1`),
libyaml `License` (1101 bytes, sha256
`c40112449f254b9753045925248313e9270efa36d226b22d82d4cc6c43c57f29`).

### Implementation

- Gradle pip block: added exactly
  `install("chaquopy-libjpeg==1.5.3")`,
  `install("chaquopy-freetype==2.9.1")` and
  `install("chaquopy-libyaml==0.2.5")` after the original 22,
  under the unchanged `options("--no-deps")`; the existing 22
  pinned entries are unchanged and no other Gradle line
  changed (plugin still `id("com.chaquo.python") version
  "16.0.0"`). Live pip count is now 25 (7 roots + 15 transitive
  + 3 companions); the build-file comment states 25.
- Notices root `THIRD_PARTY_NOTICES.md` + bundled asset
  (byte-identical, cmp clean): 3 new pip table rows, live
  counts 22 -> 25 in the limits, and the three full license
  texts appended as sections at the end of the slice-7
  appendix (verbatim from the verified wheels above). NEW
  notices state: 288564 bytes, sha256
  `ef9388d0b2bcee17d6ea4f785b8e81270f645afbea03f01c54e6306d2fdea9f7`,
  superseding 272038 bytes /
  `4007923610caa7164c343852d4667e86af6f6d88697dfa8abb7fb70047937703`.
  Historical slice records keep their original counts.
- Verdict (evidence update): **PIP COMPANION SUPPLY FIX APPLIED
  AND STATIC SUPPLY FIXED IN THE MERGED APK; ON-DEVICE IMPORT
  UNPROVEN UNTIL A PIXEL LOG**. CI run `49192638690` for commit
  `4aa9745c2e5d3e1b5e957e1f319d793d5c670b36` succeeded 4/4
  attempt 1 (lite artifact 98401419 bytes, debug 117615755 bytes,
  artifact-store sizes). The merged lite APK was inspected from
  own temp (deleted immediately after; debug not downloaded):
  Python packages live in
  `assets/chaquopy/requirements-common.imy`, which now carries
  `chaquopy/lib/libjpeg_chaquopy.so` (483520 bytes, SONAME
  `libjpeg_chaquopy.so`, LOAD align 0x10000),
  `chaquopy/lib/libfreetype.so` (834864 bytes, SONAME
  `libfreetype.so`, LOAD align 0x1000) and
  `chaquopy/lib/libyaml-0.so` (193040 bytes, SONAME
  `libyaml-0.so`, LOAD align 0x4000) by filename + DT_SONAME,
  with matching dist-info directories. Consumer DT_NEEDED is
  now satisfiable by packaged name/SONAME: `PIL/_imaging.so`
  needs `libjpeg_chaquopy.so`, `PIL/_imagingft.so` needs
  `libfreetype.so`, `yaml/_yaml.so` needs `libyaml-0.so`.
  `libfreetype.so` DT_NEEDED includes `libz.so`, but there is
  no packaged `libz.so` provider by filename or DT_SONAME in
  any checked layer; `PIL/_imaging.so` itself also DT_NEEDS
  `libz.so` (pre-existing), so libz remains an Android
  system-library dependency evidenced only as DT_NEEDED, not
  as packaged supply. Across all 82 `.so` files (outer APK +
  imy layers), 78/82 have LOAD align >= 0x4000; the 4 below
  are the 3 Chaquopy shims at 0x1000 plus the new
  `libfreetype.so` at 0x1000, so the merged APK remains NOT
  every-.so-16KB. The notices asset inside the APK is 288564
  bytes, `asr/en` has 0 entries, and the binary manifest
  contains no INTERNET string. The 16KB shim fix remains owed
  as the next separate slice (Chaquopy 16.1.0 option-1 GO from
  slice 39; plugin bump + CI re-proof then).
- Guarded by `test_beast_slice40.py`. Not a device claim.

### Sampling limits and explicit non-goals of slice 40

- Read/verified: Chaquopy index pages for the three
  companions; the three resolved arm64 wheels in full (entry
  lists, dist-info license files, `readelf` SONAME/NEEDED/
  LOAD-align). NOT read: other ABIs' wheels, freetype build
  1's contents (existence only), companion build recipes.
- Wheel downloads went to own temp (`/dev/shm/s40wheels`,
  `/dev/shm/s40lic`, `/dev/shm/s40x`) and were deleted after
  license extraction; no wheel/binary tracked or committed.
- No Chaquopy version bump, no runtime/Kotlin/fetch_deps/
  sherpa/EN change, no runner/weights/training, no pin move,
  no main/merge, no Pixel/device claim. Frozen wire, empty
  slot (`loaded=False`, `filesDir/models/jumi-1.gguf`) and
  all prior slice verdicts remain intact except where this
  execution explicitly supersedes the pip-supply state.

## Slice 41 — EXECUTION Chaquopy 16.1.0 plugin bump (16KB shim option 1) (2026-12-14)

On top of `6e72d311a0bd1828ff5b370b04ca7b9be02aed15` (slice
40). This slice **executes** slice-38 option (1) / slice-39
script-level GO: bump the Chaquopy Gradle plugin coordinate
16.0.0 -> 16.1.0 in `platform/android-voice/app/build.gradle.kts`
only, plus notices version references, docs and tests. No pip
block change (25 `install(...)` entries incl. the slice-40
companions stay exactly as-is under the preserved
`options("--no-deps")`), no AGP/Kotlin/compileSdk/Python change,
no runtime/Kotlin/fetch_deps/sherpa/EN change, no runner/weights.
Chaquopy is build/runtime infrastructure already shipped before
slice 4; the only library actually reused in Jumi remains
**smolagents 1.23.0**. Rankings are unchanged, including all
three runner KEEP-PINs (llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` slice 27, LiteRT-LM
`61c2248d536c4f7519490df43dae367baf0c38ef` slice 30, ONNX Runtime
GenAI `13c2f68d48ef6df293a54e16dee0622545dbfdd5` slice 31).
Coexistence is NOT proven by this slice. CapNumThreads ASR/KWS
threading remains device/log-owed and is not claimed here.
The slice-40 `libz` packaged-provider gap is unchanged
(system-library dependency only). On-device import remains
UNPROVEN until a Pixel log exists. English ASR remains excluded
(9-entry `ASSET_SHA256SUMS.txt`, gate intact).

### Step 0 re-verification (unchanged, else stop)

- chaquo/chaquopy tag 16.1.0 = commit
  `0500374981298fb3a8e5879b56afd64f4b9bc9e0` unchanged (direct
  lightweight-tag commit, 2025-05-07). Recursive tree at that
  commit: 3453 entries, not truncated.
- `target/package-target.sh` (blob
  `eded972427edcd24820275f684233bcd27ca6e36`) line 102 at 16.1.0:
  `"$CC" $LDFLAGS -shared ...` — versus 16.0.0 `"$CC" -shared`
  without `$LDFLAGS`. `target/android-env.sh` (blob
  `f8a4d912a14ffebe6b899b323ddcd9d58ab503fa`) exports
  `LDFLAGS="-Wl,--build-id=sha1 -Wl,--no-rosegment -Wl,-z,max-page-size=16384"`,
  so `-Wl,-z,max-page-size=16384` now reaches the stub link.
  Changelog 16.1.0: "The `_chaquopy` stub libraries for OpenSSL
  and SQLite are now linked in 16 KB mode. (#1324)". The same
  changelog notes Android Gradle plugin 8.9 support — NOT
  adopted here; slice 41 does not change AGP.
- `LICENSE.txt` at 16.1.0: 1076 bytes, sha256
  `338d9a4f0a43079c18d24e374443cc6f1065234668f488b4c559650eb7b60f17`,
  blob `d1d406923181acdce84d3d98939ad30d5e3865fa` — byte-identical
  to the 16.0.0 LICENSE.txt verified by direct byte comparison,
  so the bundled MIT text is unchanged; only version references
  repointed. No NOTICE file exists at tag 16.1.0 or at the commit
  (raw URL HTTP 404, re-probed in slice 41).
- CPython micro re-check: `Common.java` at 16.1.0 has
  `PYTHON_VERSIONS.put("3.11.10", "1")` versus 16.0.0 `"0"`; all
  micros identical (3.8.20, 3.9.20, 3.10.15, 3.11.10, 3.12.7,
  3.13.0), only the Chaquopy target build tag changed, so the
  bundled CPython 3.11.10 PSF-2.0 text remains correct.
Step-0 temps in own temp (`/dev/shm/s41`, `/dev/shm/s41b`) were
deleted after inspection; nothing was cloned or committed from
upstream.

### Implementation

- Gradle: `id("com.chaquo.python") version "16.0.0"` ->
  `version "16.1.0"` (plugin-coordinate-only change).
- Notices root + bundled asset byte-identical (cmp clean):
  Chaquopy references repointed to 16.1.0 (commit
  `0500374981298fb3a8e5879b56afd64f4b9bc9e0`), license texts
  unchanged (Chaquopy LICENSE.txt byte-identical; CPython
  3.11.10 unchanged). NEW notices 289859 bytes, sha256
  `2f1ba1c7edfbd0a318a88126559e50a220b762c1c00eb5983a079595958921d0`,
  superseding 288564 bytes / sha256
  `ef9388d0b2bcee17d6ea4f785b8e81270f645afbea03f01c54e6306d2fdea9f7`.
  Historical slice records stay as written.
- CI re-proof of the shim LOAD aligns is recorded in the
  evidence update below (merged lite APK inspection). If the
  shims still align 0x1000, the verdict is option-(1) NOT proven
  by build and the fallback is option (2) relink else (4)
  documented acceptance at targetSdk 34 — neither implemented
  here. Option (3) exclusion remains REJECTED
  (`AndroidPlatform.loadNativeLibs()` loadLibrary at startup,
  slice 38).
- Guarded by `test_beast_slice41.py`. Not a device claim.

### Sampling limits and explicit non-goals of slice 41

- Read/verified: chaquo/chaquopy tag/commit metadata and
  recursive tree at 16.1.0; `package-target.sh`,
  `android-env.sh`, changelog.rst, `LICENSE.txt` and
  `Common.java` (16.1.0 vs 16.0.0) at the exact commit. NOT read:
  Chaquopy native/runtime bodies beyond the files named,
  17.x tags' bodies, model/runner files.
- Upstream texts went to own temp and were deleted after
  inspection; no upstream binary tracked or committed.
- No pip-block/runtime/Kotlin/fetch_deps/sherpa/EN change, no
  runner/weights/training, no pin move beyond the Chaquopy
  plugin coordinate, no main/merge, no Pixel/device claim.
  Frozen wire, empty slot (`loaded=False`,
  `filesDir/models/jumi-1.gguf`) and all prior slice verdicts
  remain intact except where this execution explicitly
  supersedes the Chaquopy plugin version state.

### Evidence update (commit-2): merged lite-APK shim inspection

CI run `49194928684` (commit `4151809bfba40dbdbc0095907944cf6f516fddc3`,
4/4 attempt 1, lite artifact 98402179 bytes id 16710425188, debug
117617136 bytes id 16708834727, artifact-store sizes). The lite
APK (extracted `app-debug.apk` 147617945 bytes, sha256
`21ef23ee332dc0c406d1ea0e1a0ebdb4f9251d478604361d5ae2c140399c325d`)
was inspected from own temp `/dev/shm/s41apk` (deleted after;
debug artifact NOT downloaded):

- `lib/arm64-v8a/libcrypto_chaquopy.so` (3784 bytes, was 3688):
  LOAD align 0x4000 (both LOAD segments), SONAME
  `libcrypto_chaquopy.so`, DT_NEEDED libm / `libcrypto_python.so`
  / libdl / libc.
- `libssl_chaquopy.so` (3768 bytes): LOAD align 0x4000, SONAME
  `libssl_chaquopy.so`, DT_NEEDED libm / `libssl_python.so` /
  libdl / libc.
- `libsqlite3_chaquopy.so` (3784 bytes): LOAD align 0x4000,
  SONAME `libsqlite3_chaquopy.so`, DT_NEEDED libm /
  `libsqlite3_python.so` / libdl / libc.
- Across all 82 `.so` files (outer APK + imy layers), 81/82 have
  LOAD align >= 0x4000; the single exception is
  `chaquopy/lib/libfreetype.so` at 0x1000 (the slice-40 companion
  wheel, unchanged by this slice), so the merged APK remains NOT
  every-.so-16KB solely on that wheel.
- Notices asset inside the APK is 289859 bytes, `asr/en` has 0
  entries, and the binary manifest contains no INTERNET string.

Verdict: slice-38 option (1) is PROVEN by the CI build — the
16.1.0 bump fixed all three shim aligns with SONAME/DT_NEEDED
unchanged. Option (2) relink and option (4) acceptance are NOT
needed for the shims and were not implemented; the remaining
`libfreetype.so` 0x1000 exception is wheel-inherent and would
need its own explicit later decision. On-device operation
remains UNPROVEN until a Pixel log.

## Slice 42 — freetype build-1 exact-URL pin EXECUTED + libz system-supply verdict

On top of slice-41 head `56241738a47916422fc4547c90daf67722dfa600` (Chaquopy 16.1.0 shims proven
0x4000 by CI; sole lite-APK 16KB exception `libfreetype.so`
@0x1000). Bounded scope only: the two remaining merged-APK gaps
from slices 40-41 — (1) `libfreetype.so` @0x1000 from the Pillow
freetype 2.9.1 build-2 companion wheel, (2) `libz.so` DT_NEEDED
with no packaged provider found in slice 40. No runtime, Kotlin,
fetch_deps or sherpa change; plugin stays 16.1.0
(`0500374981298fb3a8e5879b56afd64f4b9bc9e0`); runner KEEP-PINs unchanged: llama.cpp rank 1
`261cd49cda06bcecb74380acc9c6565a22fd0a79`, LiteRT-LM rank 2
`61c2248d536c4f7519490df43dae367baf0c38ef`, ONNX Runtime GenAI
rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` (all KEEP-PIN).
Coexistence is NOT proven. CapNumThreads ASR/KWS threading
remains device/log-owed and is not claimed. Shipped slot still
honestly empty (`loaded=False`, `filesDir/models/jumi-1.gguf`).
Only smolagents 1.23.0 actually reused as a library (Chaquopy
pre-existing build/runtime infrastructure). On-device import
remains UNPROVEN until a Pixel log exists. English ASR remains
excluded (9-entry `ASSET_SHA256SUMS.txt`, gate intact).

### Step-0 verification of the freetype candidates (exact hashes, else stop)

Index `https://chaquo.com/pypi-13.1/` (the index Chaquopy
16.1.0 uses by default): `chaquopy-freetype` exists only as
2.9.1 builds 1 and 2 per ABI; `pillow` exists only as 11.0.0.
No newer freetype or Pillow companion pin exists on this index.

- Build 1 arm64 wheel
  `chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl`:
  668735 bytes, sha256 `c2261797b0162e4015f1f26d6a667df890c07e86ea0ddfc93c852cc0d54dda2f`; its `libfreetype.so` is
  1122992 bytes, sha256 `3103254a90125d454eb8820a4dd677529523405a9b849907f5902a5790306a58`, LOAD align 0x10000 (both
  segments), SONAME `libfreetype.so`, DT_NEEDED
  libm/libz/libdl/libc.
- Build 2 arm64 wheel (current slice-40 resolution):
  533849 bytes, sha256 `7a8262dc69d1bbf7209b3b7576744743670bd5a8cba48c7d8f08c151943ccbc7`; `libfreetype.so` 834864
  bytes, sha256 `8301778e995a698b9273cd0a95d4e884fd30be6802b55a246cbf60ae09216172`, LOAD align 0x1000.
- Equivalence: METADATA identical between builds; WHEEL differs
  only in the Build tag; FTL.TXT identical (6743 bytes, sha256
  `08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1`) in both; exported FUNC symbol sets identical
  (199 each, zero in either-only). The only header diff is
  `ftoption.h`: build 1 defines `FT_CONFIG_OPTION_USE_BZIP2`,
  build 2 undefines it (feature superset; build 1 still has no
  libbz2 DT_NEEDED). Build 2's extra `libfreetype.la`/`pkgconfig`
  files are excluded at packaging anyway.
- armeabi-v7a: build 1 wheel 542631 bytes sha256
  `edc153571ec1441890b2779dcbd94c7bde71a6aee9cddaac042f40aa6187bdc0`
  (`libfreetype.so` 636140 bytes, LOAD 0x1000); build 2 wheel
  508434 bytes sha256
  `f5966d17b2e1ac48491c52d87d548451aa2eebf78c748290330d2123d05d2f26`
  (`libfreetype.so` 569864 bytes, LOAD 0x1000). No wheel choice
  fixes v7a alignment.
- Pillow consumer: `pillow-11.0.0-0-cp311-cp311-android_24_arm64_v8a.whl`
  582690 bytes, sha256 `c40b2d55a04720f60792769717c54442924dfb776d73a4312e9c2e7ae6aee3dc`. Its METADATA Android
  companions are only `chaquopy-freetype (>=2.9.1)` and
  `chaquopy-libjpeg (>=1.5.3)` — no libz companion declared.
  `PIL/_imagingft.so` DT_NEEDED includes `libfreetype.so` (not
  libz directly) and has 27 undefined `FT_*` symbols; missing in
  neither build (both builds provide all 27). `PIL/_imaging.so`
  DT_NEEDED includes `libz.so` (pre-existing).
- Resolver behaviour (host pip with Chaquopy-equivalent flags
  `--platform android_21_arm64_v8a --implementation cp
  --python-version 3.11 --abi cp311 --index-url
  https://chaquo.com/pypi-13.1/`): `chaquopy-freetype==2.9.1`
  resolves build 2; `==2.9.1-1` and `==2.9.1+1` find no matching
  version, so a simple version spec cannot pin build 1. The
  direct-URL spec `chaquopy-freetype @ https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl`
  downloaded build 1 exactly (668735 bytes, hash above).
- Chaquopy mechanism at 16.1.0 (commit `0500374981298fb3a8e5879b56afd64f4b9bc9e0`): bundled pip
  20.1 (`pip_install.py`) parses direct-URL requirements;
  `PythonDsl.install(singleString)` appends the spec verbatim;
  the first ABI gets the Gradle reqs verbatim, later ABIs get
  reconstructed `name==version` reqs (build tag lost) with
  `--no-deps`. `PythonPlugin.kt` orders ABIs with a TreeSet, so
  `arm64-v8a` sorts before `armeabi-v7a` and arm64 is
  `android_abis[0]`. EXCLUDE_PATTERNS drops `.la`/`pkgconfig`
  payloads, so the only shipped difference is the
  `libfreetype.so` bytes.

### libz verdict (no packaged provider, no code change)

Android's NDK stable-APIs documentation lists `libz.so` as a
system library for dynamic linking available since API level 3
(the device supplies it; Jumi minSdk 26 is covered). The
Chaquopy index has no `chaquopy-libz`, `zlib` or `chaquopy-zlib`
package (404 on both the Chaquopy index and PyPI), Pillow
declares no libz companion (above), and Chaquopy's own shipped
libraries already DT_NEEDED `libz.so` pre-existing (slice-37
evidence: CPython bootstrap `zlib.so` ships in the APK and
`libsqlite3_python.so` DT_NEEDED includes `libz.so`). Verdict:
`libz.so` is system-library supply by design; no packaged zlib
provider is added and no zlib license text is added by this
slice because no zlib code is packaged here. Device supply
still settles only on the Pixel log — UNPROVEN until then.

### Implementation (GO, pending CI merged-APK re-proof)

- Gradle: `install("chaquopy-freetype==2.9.1")` ->
  `install("chaquopy-freetype @ https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl")`
  (25 installs kept, `--no-deps` preserved, all other entries
  unchanged). The build-file comment records the build-2 float,
  build-1 alignment, second-ABI `name==version` reconstruction
  and the arm64-first TreeSet order.
- Scoped honest claim: the 16KB result is scoped to the lite
  (arm64) APK. In the full APK, armeabi-v7a still resolves
  build 2 by reconstruction and v7a build 1 is also 0x1000, so
  the full-debug merged APK keeps a v7a freetype exception
  (wheel-level evidence only; the full-debug artifact is not
  downloaded for this slice, by prior pattern).
- Risks recorded: build 1 enables BZIP2 in freetype config (no
  new DT_NEEDED, exported symbols unchanged); the URL pin
  removes build-tag float but adds index-removal risk if
  Chaquo prunes build 1. Relink/rebuild-from-source and a
  vendored wheel were considered and rejected for this slice
  (heavy; vendoring would violate the no-tracked-binaries
  gate) and remain recorded fallbacks.
- Notices root + bundled asset byte-identical: freetype entries
  repointed to the build-1 URL pin (FTL text unchanged), limit 2
  now reads 24 version-pinned + 1 exact-URL pinned. NEW notices
  291104 bytes, sha256 `8af00233b40c39a36994618da82e415adcafd33b37c6a2f036b4720bec82e1b2`, superseding 289859
  bytes / sha256 `2f1ba1c7edfbd0a318a88126559e50a220b762c1c00eb5983a079595958921d0` (historical records unchanged).
- If CI proves the bundled pip-20.1 URL mechanism fails, the
  verdict becomes NOT proven by build: revert the pin and keep
  this audit as the record rather than forcing it. CI
  merged-APK re-proof is recorded in the evidence update below.
- Guarded by `test_beast_slice42.py`. Not a device claim.

### Sampling limits and explicit non-goals of slice 42

- Read/verified: both freetype builds (arm64 + v7a) and the
  Pillow wheel from the Chaquopy index (exact hashes above),
  host-pip resolver tests, Chaquopy 16.1.0 pip/ABI mechanism
  texts at the exact commit, NDK stable-API libz listing.
  NOT read: Chaquopy native/runtime bodies beyond the files
  named, freetype/Pillow sources beyond the named headers and
  METADATA, model/runner files.
- Upstream wheels/texts went to own temp (`/dev/shm/s42*`) and
  were deleted after inspection; no upstream binary tracked or
  committed.
- No pip-block change beyond the one freetype spec; no
  runtime/Kotlin/fetch_deps/sherpa/EN change, no
  runner/weights/training, no main/merge, no Pixel/device
  claim. Frozen wire, empty slot (`loaded=False`,
  `filesDir/models/jumi-1.gguf`) and all prior slice verdicts
  remain intact except where this execution explicitly
  supersedes the freetype build-2 resolution state.

### Evidence update (commit-2): merged lite-APK freetype inspection

CI run `49197860446` (commit `385a0710352c1ab4c4f081655a418e9dd7fd5c51`,
4/4 attempt 1, lite artifact 98539851 bytes id 16710782877, debug
117756846 bytes id 16711675926, artifact-store sizes). The lite
APK (extracted `app-debug.apk` 147754789 bytes, sha256
`a05a7bb35f5935a61f35a30ebdbbb402e1796f936f877a8a3b990acbec15b85d`) was inspected from own temp `/dev/shm/s42apk`
(deleted after; debug artifact NOT downloaded):

- `chaquopy/lib/libfreetype.so` in
  `assets/chaquopy/requirements-common.imy` (1122992 bytes,
  sha256 `3103254a90125d454eb8820a4dd677529523405a9b849907f5902a5790306a58`
  — byte-identical to the verified build-1 wheel `.so`): LOAD
  align 0x10000, SONAME `libfreetype.so`, DT_NEEDED
  libm.so / libz.so / libdl.so / libc.so (unchanged).
- Across all 82 `.so` files (outer APK + imy layers), 82/82 have
  LOAD align >= 0x4000 — no exception remains in the lite APK.
- Notices asset inside the APK is 291104 bytes (sha256
  `8af00233b40c39a36994618da82e415adcafd33b37c6a2f036b4720bec82e1b2`),
  `asr/en` has 0 entries, and the binary manifest contains no
  INTERNET string.

Verdict: the exact build-1 URL pin is PROVEN by the CI build —
the bundled pip 20.1 direct-URL mechanism works in the real
Gradle build and the merged lite APK ships build 1's
`libfreetype.so` byte-identical. The recorded revert fallback
is not needed. The armeabi-v7a exception in the full-debug APK
remains wheel-level evidence only (later-ABI reconstruction to
build 2 at 0x1000; the debug artifact was not downloaded).
`libz` remains system-library supply by design. On-device
operation remains UNPROVEN until a Pixel log.

## Slice 43 — AUDIT-ONLY execution-ready plan for the later llama.cpp rank-1 text-only runner integration slice (2026-12-14)

Audit only. No integration, no vendoring, nothing downloaded beyond
small texts already evidenced in repo docs, no candidate built or
cloned, and no Gradle/CMake/Kotlin/runtime/fetch_deps/notices edit
in this slice. The pin is NOT moved and fresh upstream HEAD is NOT
adopted (slice-27 KEEP-PIN stands). This slice writes the
execution-ready plan for a later explicit integration slice from
slices 16-42 evidence already in this repo; it does not re-audit
llama.cpp internals already covered, and it re-read no upstream
bodies. On top of slice-42 head
`b34e20c5a2b32a817a2a18e75f7940f9566dc4d7` (freetype build-1
exact-URL pin commits `385a0710352c1ab4c4f081655a418e9dd7fd5c51`
+ `b34e20c5a2b32a817a2a18e75f7940f9566dc4d7`, feat branch only,
main untouched at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`).
Slice-42 final close-out CI run `49198337697` (at `b34e20c`)
completed success attempt 1 (live-verified by Main: lite artifact
98539886 bytes id 16711242863, debug 117756745 bytes id
16710489339, metadata only, nothing downloaded); merged lite
82/82 `.so` align >= 0x4000, notices 291104 bytes sha256
`8af00233b40c39a36994618da82e415adcafd33b37c6a2f036b4720bec82e1b2`
root==asset. Own leftover `/dev/shm/s42` temps from slice 42 were
deleted at slice-43 start; baseline exact-CI-list re-confirmed
468 passed pre-edit. Rankings unchanged: llama.cpp rank 1
GO-WITH-CONDITIONS at exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` (KEEP-PIN, slice 27),
LiteRT-LM rank 2 GO-WITH-CONDITIONS .litertlm-only at
`61c2248d536c4f7519490df43dae367baf0c38ef` (KEEP-PIN, slice 30),
ONNX Runtime GenAI rank 3 GO-WITH-CONDITIONS ONNX-only at
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` (KEEP-PIN, slice 31),
MediaPipe/sherpa-as-runner NO-GO. Coexistence is NOT proven.
Shipped slot still honestly empty (`loaded=False`,
`filesDir/models/jumi-1.gguf`). Only smolagents 1.23.0 actually
reused as a library (sherpa-onnx is the ASR/KWS runtime via
`fetch_deps.sh` at 2.0.4 since slice 35; Chaquopy is pre-existing
build/runtime infrastructure at 16.1.0 since slice 41). Not a
device claim. English ASR remains excluded; its licensed
conversion still needs Rizvi's explicit ~339MB acceptance
(slice 36) and is not part of the integration plan below. Pixel
proof waits until Rizvi says the architecture has ended (his
2026-12-14 09:28 instruction) and is not a next step of this
slice or listed as one in the integration plan's own gates
beyond the carried condition-(8) wording where noted.

### 1. Exact integration file surface (for the later slice)

Pin and license (slices 21-27, unchanged): ggml-org/llama.cpp
exact pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`,
LICENSE MIT blob `e7dca554bcb802f98408383a864404e3aa4eacca`,
1078 bytes. The integration slice re-checks this exact pin then
and never floats master/HEAD (slice 27: fresh HEAD recorded as
delta only, KEEP-PIN verdict).

Vendoring decision the integration slice must implement and
record (plan recommendation, NOT decided or executed here):
tracked source subtree at a new root
`platform/android-voice/app/src/main/cpp/third_party/llama.cpp`
(the app has no `cpp/` tree today — verified in this slice;
`app/src/main` currently holds only assets/java/python/res),
vendored at the exact pin with the no-tracked-binaries gate
intact (source only, no `.so`/`.gguf`/archives tracked).
Scope the vendored set to the minimal buildable text-only
surface — root `LICENSE`, `include/llama.h` (+ ggml headers),
`src/` llama core, `ggml/` (include/src incl. ggml-cpu),
and the CMake lists that build them — NOT the full 5675-entry
upstream tree (slice 21), NOT tools/server/tests/examples
shipped code, NOT model files. The example
`examples/llama.android` CMake/`ai_chat.cpp` (565 lines,
slices 21/24) is a pattern reference only. A build-time
source-fetch alternative (fetch_deps-style tarball pin+hash)
remains a recorded fallback decision for that slice, not the
plan default, because it puts a new network fetch in CI on top
of the KleidiAI fetch below. Exact vendored file list + any
trim patches are owed from the real integration build
(condition (c) below); this plan does not invent that list
beyond the evidenced surfaces named here.

Bridge decision the integration slice must implement and
record (plan recommendation): a Jumi-owned thin JNI bridge at
`platform/android-voice/app/src/main/cpp/jumi_llama_jni.cpp`
(proposed path; the integration slice owns the final name,
including the shipped bridge `.so` name, recorded then) with
a text-only synchronous surface — load GGUF by direct file
path, generate one bounded answer, unload — derived from the
`ai_chat.cpp` flow patterns evidenced in slices 21-24
(`llama_model_load_from_file` direct path, template init,
sampler chain, `llama_process` DECODE) but owned by Jumi, not
a copy of the example's Kotlin/UI-coupled token loop.

- Route A (recommended): bridge on llama+ggml only, NO
  llama-common compiled at all. Evidenced llama.h surfaces
  the bridge needs exist without common (slice 22):
  `llama_model_chat_template(model, nullptr)` /
  `(model, "tool_use")` lookup with the CHATML fallback
  decision owned by Jumi (condition (b): real-artifact
  template still unproven), `llama_chat_apply_template`
  legacy/pre-defined-template path with `use_jinja=false`
  (no jinja parser compiled), explicit `llama_sampler_*`
  chain construction (grammar inits
  `llama_sampler_init_grammar*` exist in the header and MUST
  stay unwired), `llama_process` DECODE (return 2 =
  abandonment, slice 24), and the abort-callback setter
  (Part 2). Route A makes the slices 23-24 download/http
  trim moot by construction: no common, no cpp-httplib, no
  download symbols to trim. It is NOT built or proven here:
  the integration slice must prove its bridge replicates
  template/sampling semantics to the slice-22 evidence.
- Route B (fallback): trimmed llama-common, only if the
  integration slice evidences a bridge need for common
  helpers. Then the slice-23/24 trim list is mandatory:
  exclude `download.cpp`, `hf-cache.cpp`, `http.h` and
  `file-lock.cpp`/`file-lock.h` (file-lock GOES WITH the
  download trim, slice 24 — every evidenced caller is a
  trimmed/OFF surface), remove/stub the `arg.cpp`
  models-handler/download sections and the `preset.cpp`
  cached-listing call, decide `jinja/`, parsers and
  `subproc.cpp` from the real bridge need, unlink
  cpp-httplib, and prove zero download/http/hf/file-lock
  symbols in the built `.so`. Tools/server/app/tests stay
  OFF (LLAMA_STANDALONE-gated defaults in the example
  sub-build, slice 22); `LLAMA_LLGUIDANCE` stays OFF
  (slice 23 build-time network surface).

ggml CPU backend surface (slices 21-22): `GGML_BACKEND_DL`
with `BUILD_SHARED_LIBS=ON` ships backend MODULE `.so`
files loaded at runtime; the 7 evidenced Android CPU
variants are `android_armv8.0_1`, `android_armv8.2_1`,
`android_armv8.2_2`, `android_armv8.6_1`, `android_armv9.0_1`,
`android_armv9.2_1`, `android_armv9.2_2`. The integration
build must count the `.so` files it actually ships (the
candidate set on top of libllama/libggml/libggml-base and
the bridge) instead of assuming this list. Example-route
flags evidenced in slice 21 (`ANDROID_ABI=arm64-v8a`,
`ANDROID_PLATFORM=android-28`, `GGML_NATIVE=OFF`,
`GGML_LLAMAFILE=OFF`, arm64 `GGML_SYSTEM_ARCH=ARM` +
`GGML_CPU_KLEIDIAI ON` + `GGML_OPENMP ON`; x86_64 both OFF;
any other ABI CMake FATAL_ERROR) must be reconciled in the
integration slice against Jumi's own `build.gradle.kts`
(compileSdk 34 / minSdk 26 / targetSdk 34; lite
`-PjumiLite=true` = arm64-v8a only, full = arm64-v8a +
armeabi-v7a) — that SDK/NDK alignment is owed there, not
assumed here.

KleidiAI build-time fetch (slices 22-23): when
`GGML_CPU_KLEIDIAI` is ON (arm64 example route), ggml-cpu
FetchContent-downloads the KleidiAI v1.32.0 tarball from
ARM-software/kleidiai releases at configure time
(`URL_HASH MD5 05f1953428ffe8e8c7f585dc6d508887`).
Integration-slice handling to decide explicitly and record
in its CI log: (i) KleidiAI ON with the CI fetch allowed
AND the MD5 verified at fetch time (evidenced integrity
gate, slice 23; breaks offline/reproducible builds unless
the tarball is cached — a tracked tarball would breach the
no-tracked-binaries gate as it stands and needs an explicit
recorded exception if ever chosen); or (ii) the
`GGML_CPU_KLEIDIAI OFF` fallback (the ggml default; skips
fetch and link entirely at an unproven performance cost,
slice 23). This plan recommends: default to (ii) OFF unless
the integration slice affirmatively chooses (i) with MD5
verification evidenced in the build log; either way the
choice is recorded, never silent. License capture under
either arm64 choice is condition (c) (Part 2): both
KleidiAI LICENSES texts as shipped (Apache-2.0.txt and
BSD-3-Clause.txt, per-file SPDX, BSD un-filled-template
caveat resolved from the shipped files, slice 23).

ABI matrix (slices 21/25/26, carried open): lite arm64-v8a
is the integration build's first and only required target.
The full-flavor armeabi-v7a question stays an explicit
integration-slice decision with the slice-26 option matrix
unchanged (keep v7a without llama / drop v7a from full /
arm64-only llama / port ggml to v7a as the largest-cost
option; slice-26 audit recommendation was to decide between
the first two options without starting a port) — this audit
does not silently decide it. x86_64 is emulator-only
evidence (slice 21), not a Jumi shipping ABI.

### 2. Jumi contract wiring (integration-slice obligations)

Contract (unchanged): instruction -> typed plan ->
allowlisted permission -> local execution ->
postcondition verification -> JSONL log. The runner sits
only at the front: text-only runner -> answer-only
`Proposal` (the `on_device_llm.py` `propose()` shape:
`Proposal(kind="answer", ...)`), and everything after the
`Proposal` is Jumi's existing typed-plan/permission/
execution/verification/logging path. The native bridge
proposes nothing, calls no tools, and runs no grammar:
grammar/tool/server surfaces stay unwired (slices 21-23).

Slot semantics (slice 17, frozen): GGUF path
`filesDir/models/jumi-1.gguf`; manifest fields frozen as
`model_id`/`path`/`quant`/`backend`; `loaded=True` only
when a runner callable is handed in AND the manifest
validates AND the model file is present — otherwise
`loaded=False` and the slot proposes nothing. The
integration slice must preserve this exactly (no runner
installed => honest empty slot, as today) and must define
the manifest/backend mapping for a CPU ggml backend against
Jumi's `BACKENDS` labels (slice-21 condition (6); the
android label is `NNAPI` in `on_device_llm.py`, so the
mapping decision is owed there, not assumed here).

Generation bounds, all chosen and recorded in the
integration slice, never inherited from the example:
context size clamped to the trained size (the slice-21
bridge bug — logs enforcing trained ctx but assigns
unclamped `n_ctx` — must not be copied); thread count
recorded (example clamps 2..4, slice 21); FULL sampling
parameters set explicitly including seed (common defaults
top_k=40 / top_p=0.95 / min_p=0.05 / temp=0.80 /
penalty_last_n=64 + the default chain are silently
inherited via `common_sampler_init` if common is reused,
slice 22 — under Route A the bridge builds its chain
explicitly instead); max tokens (`predictLength`, example
default 1024) as the primary bound.

Condition (a) TIMEOUT/ABORT (slice 24 design, proof owed):
install the ggml abort callback + Jumi-owned atomic
deadline data BEFORE decode (context params preferred —
both setters are plain stores and the in-flight cplan
snapshots the pair at compute start, so installing
mid-flight races and does not reliably take effect); flip
only the atomic bool/deadline inside that data
mid-flight; the callback stays cheap, lock-free and free
of llama API calls (it runs on compute thread ith==0,
polled per computed graph node in the CPU backend,
slice 24). Return 2 from decode means abandonment
(timeout), never a fatal error and never the fatal
`ggml_abort` path; there is no mid-op interruption (the
promptness bound is the longest single op/fused group)
and no native timeout API (the deadline logic is Jumi's
own callback code). The header surface is CPU-only
(slice 22 comment). This must be proven in the
integration slice's Android CPU build + tests (prompt
processing included); if a single decode cannot be
bounded there, that is a no-go at that point (slices
22-24 wording carried exact).

Condition (b) CHAT TEMPLATE (artifact proof owed): a
usable chat template and tokenizer must be evidenced
inside the real Jumi-1 GGUF artifact itself
(`llama_model_chat_template` path, slice 22) with the
artifact's recorded SHA-256/size/quant/tokenizer+chat-
template/license and an evidenced arm64 load (slice-21
condition (2)). No such artifact exists yet (the shipped
slot is honestly empty; weights/training are later gates
outside this plan), so the integration wiring may land
with the slot still `loaded=False`, and the load/template
proof obligation transfers to the slice that first
supplies a real GGUF. The CHATML fallback (slice 22) is
implementation evidence only, not artifact proof.

Condition (c) APPENDIX 2 (from the real build only):
`THIRD_PARTY_NOTICES.md` (root + bundled asset together,
byte-identical) gains the llama.cpp MIT text plus exactly
the subtree licenses the real trimmed build ships —
KleidiAI both LICENSES texts as shipped in the fetched
tarball with per-file SPDX (slice 23), and
nlohmann (MIT) / sheredom (public domain) / cpp-httplib
(MIT) only if a Route-B build still ships them (slice 22
candidates); under Route A the common vendor set is not
compiled and not listed. hash/wuffs/miniaudio ride only
via mtmd under tools-OFF and are included only if the real
build links them (slice 22). No notices edit happens in
slice 43 (notices stay at the slice-42 state: 291104
bytes, sha256 `8af00233...`, root==asset).

Coexistence proof owed in the integration build (slices
25-26 conditions, restated as checks): list every merged
`.so` side by side for all stacks — sherpa
(`libsherpa-onnx-jni.so`, `libonnxruntime.so` evidenced at
the slice-25 pin; the shipped sherpa is 2.0.4 since slice
35, so the integration build must list the actual shipped
names, not the slice-25 names), Chaquopy
(`libpython3.11.so`, `libchaquopy_java.so`, and the
libcrypto/libssl/libsqlite3 `_chaquopy`/`_python` pairs,
evidence-updated by slices 40-42 merged inspections), and
llama/ggml/bridge (libllama.so, libggml.so,
libggml-base.so, the counted backend-DL variant MODULEs,
and the bridge `.so` under its integration-chosen name;
slices 25-26 evidenced no name overlap among the sets they
read). Then prove: zero duplicate defined symbols
(readelf/nm), DT_NEEDED listed for every `.so` including
the one-sided OpenMP question (llama arm64 links OpenMP,
slice 21; sherpa build chain zero OpenMP hits, slice 26;
the slice-37 merged lite inspection found no
libomp/libgomp DT_NEEDED anywhere — but the prebuilt
libonnxruntime internal linkage still gets its readelf
check in the new build), every `.so` LOAD align >= 0x4000
(16KB; NDK link flags incl. `-Wl,-z,max-page-size=16384`
evidenced in the integration build log, by the slice-41
Chaquopy precedent), thread contention bounded by the
Jumi one-shot contract (sequential ASR then generate,
never simultaneous ASR+generate, every pool's thread
count recorded, slice 25), and `libz.so` remains
system-library supply by design (slice 42: NDK system
library since API level 3, no packaged provider) with
device supply still settling only on a Pixel log.

### 3. CI/build proof plan (for the integration slice)

- Local pre-push: baseline exact-CI-list count at that
  slice's start (468 + slice-43 additions as of this
  plan), targeted new tests, full exact-CI-list green,
  secret scan 0 over intended files, `git diff --check`
  clean, no tracked binaries.
- CI (feat branch only): Python runtime tests + Kotlin
  unit tests + lite assemble + debug assemble, each
  reported per-attempt honestly (the standing one
  transient Chaquopy-plugin-resolution rerun rule from
  slices 6/12/26 applies; a persistent failure is reported
  as-is). NDK/CMake native build runs in CI (this sandbox
  does not build APKs — workflow header, unchanged); the
  KleidiAI MD5 verification (if ON) must appear in the
  build log.
- Merged lite-APK checks (own-temp inspection deleted
  after, slices 37/40-42 pattern; debug artifact not
  downloaded): the slice-42 baseline of 82/82 `.so`
  LOAD >= 0x4000 must not regress — every newly added
  `.so` is listed with align/SONAME/DT_NEEDED; zero
  INTERNET in the binary manifest; `asr/en` 0 entries;
  notices asset byte-identical size/hash to the new
  root file; backend-DL variant `.so` set counted;
  APK size delta reported metadata-only against the
  slice-42 final lite artifact (98539886 bytes, CI run
  49198337697) — artifact-store sizes, no local APK
  download assumed (disk is tight; own-temp only if it
  fits).
- Rollback: feat-only commits with the bridge/wiring
  commit separable from the notices commit (slice-42
  two-commit pattern); revert path is `git revert` of the
  integration commits on the feature branch; main
  (`5b5c83bf4427126755d8756a6f1edcd2cde2b079`) untouched
  throughout, no merge without explicit approval. If
  condition (a) cannot be proven in that build, the
  verdict recorded there is no-go and the bridge does not
  advance — the plan does not override that gate.

### 4. Risks and blockers (honest unknowns carried)

- armeabi-v7a: unsupported by the example CMake as-is
  (FATAL_ERROR, slice 21); the full-flavor decision is
  open (slice 26 matrix) and blocks any full-flavor llama
  claim, not the lite arm64 build.
- KleidiAI: CI network fetch breaks offline/
  reproducibility unless cached; OFF fallback's
  performance cost is unproven (slice 23). BSD
  un-filled-template caveat resolved only from shipped
  files in the real build.
- Sampler defaults: silently inherited common defaults
  (top_k=40 etc., slice 22) if Route B reuses
  `common_sampler_init` uncritically; Route A must still
  evidence its explicit chain.
- Ctx-clamp bug: copying the example `init_context`
  assignment re-imports the unclamped-`n_ctx` bug
  (slice 21).
- 16KB alignment of every newly added `.so` is unproven
  until the integration build lists them (the lite
  baseline is 82/82 clean only as of slice 42, without
  any llama `.so`).
- libz: system supply since API 3 (slice 42) is
  documentation/design evidence; on-device supply still
  settles only on a Pixel log.
- Real Jumi-1 GGUF: no artifact exists; arm64 load,
  tokenizer and in-GGUF chat template (condition (b))
  are unproven until Jumi-owned training/conversion
  supplies one (later gate, not this plan).
- Condition (a) Android promptness: implementation
  polled per computed node on CPU (slice 24), but
  Android-CPU proof in a real build+test is still owed;
  failure there is a no-go.
- Coexistence: duplicate symbols, DT_NEEDED/OpenMP
  (prebuilt libonnxruntime internals) and thread-pool
  contention are build-proven only in the integration
  slice (slices 25-26); sherpa 2.0.4 shipped `.so` names
  vs slice-25 (v1.12.14-pin) evidence must be re-listed
  from the actual AAR/build.
- SDK alignment: example minSdk-33/`android-28` route
  vs Jumi minSdk 26 / compile+target 34 (slice 21) is
  owed in the integration build configuration.
- Pixel proof: deferred by Rizvi's instruction until he
  says the architecture has ended; nothing in this plan
  is device-verified or claimed working on-device.

### Verdict: READY-FOR-LATER-EXPLICIT-INTEGRATION-SLICE

The plan is execution-ready: pin, vendoring surface,
bridge routes, trim list, KleidiAI handling, contract
wiring, conditions (a)/(b)/(c), coexistence checks, CI
proof and rollback are all settled above from slices
16-42 evidence, with every remaining unknown named as an
integration-slice gate rather than papered over.
READINESS HERE MEANS THE PLAN, NOT THE INTEGRATION: no
llama.cpp code, dependency or binary entered this repo in
slice 43, no pin moved, and execution remains a later
explicit integration slice under the standing
authorizations (feat branch only, main untouched).
Inside that later slice the exit gates stay exact:
condition (a) proven else no-go; condition (b) proven
from the real GGUF when one exists (slot may stay
honestly empty until then); condition (c) captured from
the real build; armeabi-v7a and KleidiAI choices recorded
explicitly; coexistence symbol/manifest/alignment proof
in the merged lite APK. Rankings unchanged (llama.cpp
rank 1 `261cd49cda06bcecb74380acc9c6565a22fd0a79`
KEEP-PIN; LiteRT-LM rank 2 `61c2248d...` KEEP-PIN;
ORT GenAI rank 3 `13c2f68d...` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO). Coexistence is NOT
proven. CapNumThreads observation remains device/
log-owed and is not claimed. Shipped slot still honestly
empty (`loaded=False`, `filesDir/models/jumi-1.gguf`);
frozen wire unchanged; EN excluded (9-entry
`ASSET_SHA256SUMS.txt`, gate intact); sherpa 2.0.4 fetch
pin/hash unchanged; Chaquopy 16.1.0 with the 25-entry pip
block (24 version-pinned + 1 exact-URL pinned) unchanged;
notices unchanged at the slice-42 state (291104 bytes,
sha256 `8af00233b40c39a36994618da82e415adcafd33b37c6a2f036b4720bec82e1b2`, root==asset). Sampling limits of
slice 43: repo docs/local files only (slices 16-27
verdicts, slice-37/40-42 merged-APK evidence, current
`build.gradle.kts`/`fetch_deps.sh`/`on_device_llm.py`
surfaces read in-repo); no upstream body re-reads, no
clone, no downloads beyond small texts already evidenced,
no builds. Guarded by `test_beast_slice43.py`. Not a
device claim: no Pixel install/screenshot/log exists for
any of this; phone operation remains unproven.

## Slice 44 — EXECUTION llama.cpp rank-1 text-only runner integration (Route A) (2026-12-14)

Execution of the slice-43 plan under Rizvi's 2026-12-14 authorization
("ok done hole push koro ar baki kaj start Kore dao open source
architecture use koro and jumi k beast banao"), feat branch only, main
untouched at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`, no merge. On
top of slice-43 head
`94a798d75acc423597b1901c907d7b5a06fc945a`
(`audit(beast-slice43): llama.cpp integration plan`), baseline
exact-CI-list 476 passed (48 files) re-confirmed pre-edit. Step 0
re-verified unchanged (else stop): ggml-org/llama.cpp exact pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79`, LICENSE MIT blob
`e7dca554bcb802f98408383a864404e3aa4eacca` 1078 bytes (LICENSE sha256
`94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d`);
pin NOT moved, HEAD never floated. The pin codeload tarball was
fetched into own `/dev/shm` temp only (40M, 5676 entries), only the
minimal vendored surface was extracted/copied, the tarball was
deleted immediately, and the extracted tree temp is deleted before
this slice closes. Disk stayed tight throughout; no GGUF/weights
download, no training, no EN conversion.

### What landed (recorded decisions, none silent)

- Vendoring: tracked SOURCE-ONLY subtree at
  `platform/android-voice/app/src/main/cpp/third_party/llama.cpp` at
  the exact pin — 403 files, ~12M: root LICENSE + CMakeLists.txt,
  `cmake/` whole, `include/` (llama.h, llama-cpp.h), `src/` llama
  core whole (incl. `src/models/`), `ggml/CMakeLists.txt`,
  `ggml/cmake/` whole, `ggml/include/` whole, `ggml/src/` top-level
  files + `ggml/src/ggml-cpu/` whole. NOT the full 5676-entry tree,
  NOT tools/server/tests/examples/common shipped code, NO tracked
  `.so`/`.gguf`/archives/binaries. `vendor/CMakeLists.txt` is a
  Jumi-recorded trim patch (slice-44 comment header): only the
  cpp-httplib subdir under `LLAMA_BUILD_COMMON`; hash/miniaudio/
  nlohmann/sheredom/wuffs are NOT vendored because Route A builds no
  llama-common and no mtmd (grep-verified: no `vendor::` references
  in the shipped llama/ggml CMake surface with common OFF).
- Bridge Route A (chosen; Route B not needed, no evidenced bridge
  need): Jumi-owned thin JNI bridge
  `platform/android-voice/app/src/main/cpp/jumi_llama_jni.cpp`
  (338 lines, shipped `.so` name `libjumi_llama_jni.so`), text-only
  sync load-by-path / generate-one-bounded-answer / unload, derived
  from the ai_chat patterns of slices 21-24 but llama+ggml ONLY —
  NO llama-common compiled, so the download/http/hf/file-lock trim
  surface is not shipped at all, and no grammar sampler is wired
  (the `llama_sampler_init_grammar*` surfaces stay unused). The
  bridge proposes nothing and calls no tools; text returns only on
  the Python `propose()` answer-only shape. `llama_process`
  DECODE is the process API (the deprecated `llama_decode` is not
  used). Explicit sampler chain with Jumi-recorded parameters
  (never silently inherited common defaults, slice 22): top_k=40,
  top_p=0.95 with min_keep=1, min_p=0.05 with min_keep=1, temp=0.80,
  then dist(seed) with the Kotlin-supplied seed 42. Context is
  clamped DOWN to `llama_model_n_ctx_train` (requested 2048; the
  slice-21 example unclamped-assignment bug is NOT copied). Thread
  count is clamped 2..4 in Kotlin (`availableProcessors - 2`) and
  again 1..8 natively, recorded here. Chat template comes from
  `llama_model_chat_template(model, nullptr)` via the legacy
  `llama_chat_apply_template` path (no jinja parser compiled,
  use_jinja=false semantics); when the GGUF carries no template the
  bridge falls back to a Jumi-owned CHATML rendering
  (`<|im_start|>user` ... `<|im_end|>`, `<|im_start|>assistant`) —
  recorded slice-44 decision. Tokenize uses add_special=true,
  parse_special=false. `n_gpu_layers=0` (CPU-only runner).
- KleidiAI: OFF (plan default ii). `GGML_CPU_KLEIDIAI=OFF` in both
  the top CMakeLists and the Gradle arguments, so the v1.32.0
  FetchContent tarball (MD5 `05f1953428ffe8e8c7f585dc6d508887`,
  slice 23) is never fetched in CI and no MD5 gate is needed; no
  KleidiAI license texts ship in this build. Recorded either way,
  per plan: the choice is OFF, not silent.
- ABI: slice-26 option (1) implemented — lite arm64-v8a is the only
  llama target; armeabi-v7a stays in the full flavor WITHOUT llama
  (top CMakeLists else-branch STATUS only, Kotlin `supportedAbi()`
  arm64 check, no v7a llama claim, slot honestly loaded=False on
  that ABI). Flavor ABI filters unchanged. x86_64 remains
  emulator-only, not shipping.
- Build route: `BUILD_SHARED_LIBS=ON` + `GGML_BACKEND_DL=ON` +
  `GGML_CPU_ALL_VARIANTS=ON` (the evidenced example route; the
  Android CPU backend-DL variants, e.g. `android_armv8.0_1` ..
  `android_armv9.2_2`, are counted in the merged lite APK below),
  `GGML_OPENMP=ON`, `GGML_NATIVE=OFF`, `GGML_LLAMAFILE=OFF`,
  `LLAMA_OPENSSL=OFF`, `LLAMA_LLGUIDANCE=OFF`; 16KB alignment via
  directory-wide and bridge-target `-Wl,-z,max-page-size=16384`.
  Toolchain pinned: NDK 27.0.12077973 + CMake 3.22.1 (AGP 8.5.2-era
  pairing), installed in CI with `cmake;3.22.1` / `ndk;27.0.12077973`.
- SDK alignment (recorded, not assumed): the example's
  android-28/minSdk-33/NDK-29/CMake-3.31.6 route is NOT copied.
  Jumi stays compileSdk/targetSdk 34, minSdk 26, so AGP passes
  `ANDROID_PLATFORM=android-26`; the bridge uses only android/log +
  the C++ STL, both fine at API 26. Recorded in `build.gradle.kts`.
- Wiring / backend mapping (recorded): Kotlin
  `JumiLlamaNative` owns the library (loads `libjumi_llama_jni`
  only on arm64-v8a; constants REQUESTED_CTX=2048, MAX_TOKENS=256,
  TIMEOUT_MS=30000, SEED=42). `ChaquopyVoiceTransport` hands the
  runner to Python ONLY when init + model load both succeed.
  Python `make_native_runner` wraps it as `prompt -> str`
  (exceptions degrade to ""), and `install_on_device_slot` gained a
  `platform` parameter (default "android", existing callers/tests
  unchanged). Backend mapping decision: `BACKENDS` is UNCHANGED
  (`android` still labels `NNAPI` for the generic manifest
  defaults); the native CPU path passes platform `android-cpu`,
  which `BACKENDS.get(., "CPU")` resolves to the `CPU` manifest
  label — recorded here and in `android_bridge.py`. Slot semantics
  frozen: `filesDir/models/jumi-1.gguf`, manifest
  model_id/path/quant/backend, loaded=True ONLY when runner handed
  in AND manifest validates AND file present, otherwise
  loaded=False honestly.

### Conditions — verdict each separately

(a) TIMEOUT/ABORT: WIRING PROVEN IN SOURCE + BUILD, RUNTIME PROOF
OWED WITH A REAL GGUF. The bridge installs `abort_callback` +
`abort_callback_data` pointing at Jumi-owned atomic state in the
context params BEFORE `llama_init_from_model`/any decode (slice-24
design); mid-flight only the atomic is flipped, by a watchdog
thread at the deadline that exits promptly on finish; the callback
is a single lock-free atomic load with no llama API inside;
`llama_process` return 2 is treated as abandonment (partial answer
returned), never `ggml_abort`. What CI proves: the Android CPU
native build compiles/links this wiring and the guards assert the
install-before-decode order in source. What remains owed: a native
runtime abort test against a real GGUF (prompt processing bounded
by the deadline), which cannot exist until weights land; no
single-op interruption is claimed (promptness is bounded by the
longest single op, slice 24). If that runtime proof fails at the
weights slice, the verdict there is NO-GO and the bridge does not
advance — this slice does not override that gate.
(b) CHAT TEMPLATE: NOT PROVEN — transfers to the weights slice. No
Jumi-1 GGUF artifact exists (weights are a later gate), so the
wiring lands with the slot loaded=False and no template/load claim
is made; the in-GGUF template + tokenizer proof is owed from the
real artifact.
(c) APPENDIX 2: LANDED from the shipped Route A surface —
`THIRD_PARTY_NOTICES.md` root+asset byte-identical gained the
llama.cpp MIT text in Appendix 2 plus the platform-components row,
NEW notices 293735 bytes sha256
`3721072bf418b64471101164a05b7514fb0dd2defb850f1737f7849714d41a43`,
superseding 291104 bytes sha256
`8af00233b40c39a36994618da82e415adcafd33b37c6a2f036b4720bec82e1b2`.
Exactly-shipped-subtree rule applied: KleidiAI OFF so no KleidiAI
texts; Route A common vendor (nlohmann/sheredom/cpp-httplib) NOT
compiled and NOT listed. Final confirmation of the shipped `.so`
set vs this list is in the merged-lite evidence update below.

### CI / merged-APK proof

Local: baseline 476 pre-edit, targeted slice-44 tests, full
regenerated exact-CI-list, secret scan 0, `git diff --check` clean,
no tracked binaries. Commits are separable feat-only (bridge/
wiring commit separate from the notices commit; this docs/tests
commit rides with the wiring commit pattern of slice 43 — see git
log for exact hashes). CI run for this push (Python + Kotlin +
lite + debug, per-attempt honesty; one transient Chaquopy-plugin
rerun rule stands, native build errors are in-scope fixes) and the
merged lite inspection are recorded in the evidence update appended
to this section after the run: every `.so` listed side-by-side
(sherpa 2.0.4 actual names, Chaquopy, llama/ggml/bridge), zero
duplicate defined symbols, DT_NEEDED incl. OpenMP + prebuilt
libonnxruntime check, every `.so` LOAD >=0x4000, backend-DL
variants counted, sequential ASR-then-generate thread contract,
libz system-only unchanged, zero INTERNET in the binary manifest,
asr/en 0, notices asset matches root, APK delta vs slice-42 lite
98539886 bytes metadata-only. Until that update lands, coexistence
is NOT proven by this section alone.

### Verdict: INTEGRATION LANDED (feat-only, not device-verified)

Route A llama.cpp text-only runner is integrated and wired at the
exact pin (pin NOT moved), slot honestly empty until real weights
exist (`loaded=False`, `filesDir/models/jumi-1.gguf`); condition
(a) wiring proven, runtime proof owed with a GGUF; condition (b)
transfers to the weights slice; condition (c) texts landed from
the shipped surface. Rankings unchanged (llama.cpp rank 1
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT
GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO). Coexistence is NOT proven until
the merged-lite evidence update below. CapNumThreads observation
remains device/log-owed and is not claimed. Frozen wire unchanged;
EN excluded (9-entry `ASSET_SHA256SUMS.txt`, gate intact, licensed
conversion still needs Rizvi's ~339MB acceptance); sherpa 2.0.4
fetch pin/hash unchanged; Chaquopy 16.1.0 pip block unchanged (25
entries: 24 version-pinned + 1 exact-URL pinned). llama.cpp is now
the first native runner integrated beyond smolagents 1.23.0 (still
the only reused Python library; sherpa-onnx remains the ASR/KWS
runtime via fetch_deps, Chaquopy remains build/runtime
infrastructure). Guarded by `test_beast_slice44.py`. Not a device
claim: no Pixel install/screenshot/log exists for any of this;
phone operation remains unproven, and Pixel proof waits until
Rizvi says the architecture has ended.

### Evidence update: merged lite-APK llama/ggml inspection (CI run 49232155624)

CI run `49232155624` (commit
`3fe71078585fdaed8684d9b9497727be03c941f1`, 4/4 jobs success
attempt 1: Python runtime tests, Kotlin unit tests, Assemble lite
APK, Assemble debug APK; created 2026-12-14T07:04:31Z, updated
2026-12-14T07:10:11Z). Artifact-store sizes, metadata only (debug
artifact NOT downloaded): lite `jumi-voice-debug-apk-lite`
104494302 bytes id 16726011603, debug `jumi-voice-debug-apk`
123699357 bytes id 16724489485. Lite artifact delta vs slice-42
lite 98539886 bytes is +5954416 bytes. The lite APK (extracted
`app-debug.apk` 162436622 bytes, sha256
`3fb80bb9c53b029e5a8b9b11a4f12fc2373ae9d708ef56cb4371788c62352779`)
was inspected from own temp `/dev/shm/s44dl` (deleted after, with
the extracted `.so` temps):

- Every `.so` side-by-side (94 total = 82 slice-42 baseline + 12
  new native llama-family `.so`; 24 outer `lib/arm64-v8a/` + 70 in
  `.imy`/bootstrap layers): sherpa-onnx 2.0.4 runtime unchanged
  (`libsherpa-onnx-c-api.so` 6535656B SONAME same, DT_NEEDED
  libonnxruntime; `libsherpa-onnx-cxx-api.so` 1490296B;
  `libsherpa-onnx-jni.so` 6957408B), prebuilt `libonnxruntime.so`
  22249552B LOAD align 0x4000, Chaquopy/python layer unchanged
  (incl. `libpython3.11.so`, crypto/ssl/sqlite shims at 0x4000,
  freetype build-1 in the imy layer), and the new Route A chain:
  `libjumi_llama_jni.so` 41328B (DT_NEEDED libllama/libggml/
  libggml-base/libandroid/liblog), `libllama.so` 5262256B (SONAME
  `libllama.so`, DT_NEEDED libggml + libggml-base),
  `libggml.so` 123384B, `libggml-base.so` 1204936B, `libomp.so`
  961440B, plus 7 backend-DL CPU variants
  `libggml-cpu-android_armv8.0_1.so` .. `android_armv9.2_2.so`
  (963504B..1020312B, no SONAME, DT_NEEDED libggml-base + libomp).
- LOAD align: 94/94 `.so` files have every LOAD segment
  >= 0x4000 (16KB) in the lite APK, no exceptions; all 12 new
  llama-family `.so` files are at 0x4000. No regression of the
  slice-42 82/82 result.
- Duplicate defined symbols (HONEST CORRECTION of the "zero
  duplicate" expectation above): NOT zero in raw `nm -D` terms.
  1533 strong defined symbols appear in more than one `.so`,
  classified as 430 ggml-cpu variant-vs-variant symbols (the same
  symbols in each of the 7 backend-DL variant `.so` files, by
  design alternative backends selected at runtime) and 1103
  C++ STL/ABI symbols (statically linked libc++/libc++abi copies
  in `libggml-base.so`/`libllama.so` and `libsherpa-onnx-cxx-api.so`,
  incl. 551 strong symbols shared by the ggml-base/sherpa-cxx pair,
  all STL/ABI, among them the 29 `__cxa_*`/`__dynamic_cast`/
  `__gxx_personality_v0` runtime symbols), plus 1102 weak-symbol
  duplicates (STL inline/vtable weak symbols). There are ZERO
  ggml_/llama_/sherpa API symbol collisions, and
  `libonnxruntime.so` shares 0 strong defined symbols with
  `libggml-base.so`/`libllama.so`. Coexistence is therefore proven
  only to this extent: every packaged DT_NEEDED resolves to a
  packaged SONAME provider or an Android system library, no API
  collisions exist, and the only cross-family duplicates are
  identical STL/ABI runtime symbols; any interposition effect of
  those STL copies at runtime remains device/log-owed, NOT proven
  here. This supersedes the zero-duplicate expectation wording in
  the CI-proof paragraph above.
- OpenMP (one-sided evidence): exactly one `libomp.so` provider
  ships (961440B, SONAME `libomp.so`, LOAD 0x4000, the NDK-clang
  OpenMP runtime packaged by the toolchain build; no separate
  Appendix-2 text was added for this toolchain runtime in slice
  44). It is DT_NEEDED only by `libggml-base.so` and the 7 CPU
  variants; sherpa-onnx and libonnxruntime do not DT_NEEDED
  libomp, so there is no competing OpenMP provider in the APK.
- Backend-DL variant handling: all 7 `android_armv*` variants are
  packaged (counted above), each LOAD 0x4000 and DT_NEEDED
  libggml-base + libomp + system libs; runtime variant selection
  is unproven without a device/GGUF run.
- Notices asset inside the APK is 293735 bytes sha256
  `3721072bf418b64471101164a05b7514fb0dd2defb850f1737f7849714d41a43`,
  root==asset byte-identical; `asr/en` has 0 entries; the binary
  manifest (aapt2 dump permissions) contains no INTERNET
  permission (RECORD_AUDIO / FOREGROUND_SERVICE* /
  POST_NOTIFICATIONS / MANAGE_VOICE_KEYPHRASES only). `libz`
  remains Android system-supplied (slice-42 verdict unchanged).

Condition verdicts, each separately:

(a) ABORT-BEFORE-DECODE: wiring PROVEN in source + CI build/test
(abort_callback + atomic installed before init/decode, guarded by
`test_beast_slice44.py` order assertions, and the native Android
build in run 49232155624 compiled/linked it); RUNTIME NOT PROVEN —
no GGUF exists, no decode ran, in CI or anywhere. Per the plan,
advancing to decode use remains NO-GO until a runtime abort test
against a real GGUF passes at the weights slice.
(b) REAL-GGUF CHAT TEMPLATE: NOT PROVEN. No GGUF artifact exists;
slot `filesDir/models/jumi-1.gguf` stays `loaded=False` by design;
proof transfers to the weights slice.
(c) APPENDIX 2 FROM THE REAL BUILD: PROVEN for the shipped
vendored surface — the shipped `.so` set above matches the
Route A surface the notices describe (llama.cpp MIT text in
Appendix 2 at pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`),
KleidiAI is OFF (recorded in CMake/Gradle/notices and confirmed
in the merged APK: 0 KleidiAI strings in a packaged CPU-variant
`.so`), and no llama-common vendor texts (nlohmann/sheredom/
cpp-httplib) ship because none of that code is compiled. Residual
note from this inspection: the toolchain `libomp.so` runtime and
the statically-linked STL/ABI copies inside the native `.so`
files carry no separate Appendix-2 entry added in slice 44.

Not device-verified: no Pixel install/screenshot/log exists for
any of this, and no Pixel step is due until Rizvi says the
architecture has ended. Rankings/KEEP-PINs unchanged (llama
261cd49c, LiteRT-LM 61c2248d, ORT GenAI 13c2f68d); EN excluded;
sherpa 2.0.4; Chaquopy 16.1.0; smolagents 1.23.0 remains the only
reused Python library, with llama.cpp now vendored and built as
the first native runner per the Route A wiring above.

## Slice 45 — AUDIT-ONLY execution-ready plan for the later weights/runtime-proof slice (2026-12-14)

Audit only. No GGUF/weights download or generation into the repo,
no training, no runtime decode advancement, no
Gradle/CMake/Kotlin/runtime/fetch_deps/notices edit in this slice,
no pin moves, and no tracked `.gguf`/`.so`/binary added. This
slice settles the execution-ready plan for the later
weights/runtime-proof slice that inherits slice-44 conditions
(a)-runtime and (b) (condition (c) is already PROVEN for the
shipped Route A surface, with the libomp residual decided in §5
below). On top of slice-44 head
`328dce97dae429a250352f4972481f7307219d36` (wiring commit
`7bae7c15b240f88737ab9b897a519c0110c3f2e3`, notices commit
`3fe71078585fdaed8684d9b9497727be03c941f1`, evidence commit
`328dce97dae429a250352f4972481f7307219d36`, feat branch only, main
untouched at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`). Final
slice-44 evidence CI run `49254770406` (at `328dce9`) completed
success attempt 1, 4/4 (live-verified by Main; artifact sizes
metadata only, nothing downloaded). Baseline exact-CI-list
re-confirmed pre-edit this slice: 485 passed, 49 files.

Slice-44 verdicts carried exactly (do not re-litigate here):
merged lite 94 `.so` = 82 baseline + 12 llama-family, LOAD align
94/94 >= 0x4000 with zero exceptions, DT_NEEDED resolves to
packaged SONAME/system providers; duplicate symbols are NOT zero
— 1533 strong defined duplicates = 430 ggml-cpu
variant-vs-variant + 1103 STL/ABI statically-linked copies
(incl. 551 strong symbols shared by the ggml-base/sherpa-cxx
pair, all STL/ABI, among them 29 `__cxa_*` runtime symbols),
1102 weak duplicates, ZERO ggml_/llama_/sherpa API symbol
collisions, and 0 strong shared with `libonnxruntime.so`
(22249552 bytes); OpenMP is one-sided (exactly one `libomp.so`
961440 bytes provider, needed only by ggml-base/variants);
notices 293735 bytes sha256
`3721072bf418b64471101164a05b7514fb0dd2defb850f1737f7849714d41a43`
root==asset; `asr/en` 0; no INTERNET in the binary manifest;
lite delta vs slice-42 lite 98539886 bytes = +5954416 bytes.
Condition (a): wiring PROVEN in source + CI build/test, RUNTIME
NOT PROVEN (no GGUF existed, no decode ran) — decode advancement
NO-GO until the weights-slice runtime abort proof. Condition
(b): real-GGUF chat template NOT PROVEN; slot
`filesDir/models/jumi-1.gguf` stays `loaded=False` by design and
the proof transfers to the weights slice. Condition (c):
Appendix-2 PROVEN for the shipped vendored Route A surface at
pin `261cd49cda06bcecb74380acc9c6565a22fd0a79`, KleidiAI OFF
recorded with 0 KleidiAI strings in the merged `.so`; residual:
the toolchain `libomp.so` runtime has no separate Appendix-2
entry added in slice 44. Rankings/KEEP-PINs unchanged (llama.cpp
rank 1 `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN;
LiteRT-LM rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef`
KEEP-PIN; ORT GenAI rank 3
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO). smolagents 1.23.0 remains the
only reused Python library (llama.cpp is vendored as the first
native runner; sherpa-onnx 2.0.4 is the ASR/KWS runtime via
fetch_deps; Chaquopy 16.1.0 is build/runtime infrastructure).
EN excluded (licensed conversion still needs Rizvi's explicit
~339MB acceptance). Not device-verified: no Pixel
install/screenshot/log exists, and no Pixel step is due until
Rizvi says the architecture has ended.

### 1. Test-GGUF selection for the later proof slice

Sampling honesty: this slice downloaded NO binary. Evidence is
the Hugging Face API JSON metadata (file size + LFS sha256 +
card license) and the bartowski README small text, fetched into
own temp `/dev/shm/s45/` (deleted at close; values recorded
here). The default computer's disk is critically tight
(~321MB free observed this slice), which is itself a selection
input below. Template presence inside the actual GGUF metadata
is NOT proven by this audit — the later slice must read it via
`llama_model_chat_template` at runtime (§4). Candidates:

- PRIMARY: `bartowski/SmolLM2-135M-Instruct-GGUF`,
  file `SmolLM2-135M-Instruct-Q4_K_M.gguf`, 105454432 bytes,
  sha256
  `2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d`
  (HF LFS oid), quant Q4_K_M, license apache-2.0 (repo card and
  README `license: apache-2.0` line 5; `base_model:
  HuggingFaceTB/SmolLM2-135M-Instruct`, `quantized_by:
  bartowski`). README "Prompt format" shows the ChatML pattern
  `<|im_start|>system` / `<|im_start|>user` /
  `<|im_start|>assistant`, matching the bridge fallback string
  shape. Provenance caveat recorded honestly: this is a
  community imatrix quant of an Apache-2.0 base model, not an
  official HuggingFaceTB quant; the hash pin above is what makes
  the later download verifiable regardless of provenance.
- ALTERNATE SOURCE (same model/quant, different bytes):
  `unsloth/SmolLM2-135M-Instruct-GGUF`,
  `SmolLM2-135M-Instruct-Q4_K_M.gguf`, 105454144 bytes, sha256
  `ed5fa30c487b282ec156c29062f1222e5c20875a944ac98289dbd242e947f747`,
  apache-2.0 card. Use only if the primary source is unavailable;
  never mix the two hashes.
- OFFICIAL, CI-ONLY FALLBACK:
  `HuggingFaceTB/SmolLM2-360M-Instruct-GGUF`,
  `smollm2-360m-instruct-q8_0.gguf`, 386404992 bytes, sha256
  `48ab3034d0dd401fbc721eb1df3217902fee7dab9078992d66431f09b7750201`,
  apache-2.0 card. Strongest provenance, but 386404992 bytes
  exceeds this computer's ~321MB free disk tonight, so it fits
  only a CI runner temp, not the local host venue.
- REJECTED on size for the host venue:
  `Qwen/Qwen2.5-0.5B-Instruct-GGUF` smallest quant
  `qwen2.5-0.5b-instruct-q2_k.gguf` 415182688 bytes sha256
  `9ee36184e616dfc76df4f5dd66f908dbde6979524ae36e6cefb67f532f798cb8`
  (apache-2.0) — larger than the official 360M option with no
  advantage for a plumbing proof.
- NOT RELIED ON: the official
  `HuggingFaceTB/SmolLM2-135M-Instruct-GGUF` repo returned
  401/"Invalid username or password" to this unauthenticated
  check; its readable file list is unproven here, so the plan
  does not depend on it.
- Smaller bartowski quants exist (IQ3/Q2_K family at 88202080
  bytes and up, Q3_K_M 93510496 bytes, Q4_K_S 102039904 bytes,
  all same apache-2.0 repo); Q4_K_M (105454432 bytes) is still
  preferred — it is the README's default-size recommendation and
  a ~23MB saving buys nothing the (a)/(b) proofs need.
  ARM-specialised Q4_0 variants (`_4_4`/`_4_8`/`_8_8`) are
  avoided: they require SVE/i8mm features and do not run on a
  plain x86_64 host.

Later-slice handling rules (binding on that slice): download
the primary file to temp only (CI runner temp preferred;
`/dev/shm` locally), verify exact size 105454432 and sha256
`2e8040ce...` BEFORE any run, never commit/track/copy it into
the repo (no tracked `.gguf`), delete the temp copy after the
proof, and keep the shipped slot `filesDir/models/jumi-1.gguf`
at `loaded=False` until that slice explicitly wires a real
weights load. A hash/size mismatch is a stop, not a fallback to
another file.

### 2. Synthetic tiny GGUF alternative (evaluated, fallback only)

The vendored pin tree contains NO gguf-py tooling (verified
this slice: `find` for `gguf-py`/`gguf*.py` under
`cpp/third_party/llama.cpp` is empty; top level is
CMakeLists.txt, LICENSE, cmake, ggml, include, src, vendor).
What the pin does ship is the format definition itself:
`ggml/include/gguf.h` (`GGUF_MAGIC "GGUF"`, `GGUF_VERSION 3`,
`gguf_type` enum, `gguf_set_*` writers) and `ggml/src/gguf.cpp`,
plus `llama_model_chat_template` declared in `include/llama.h`.
A hand-written GGUF writer against those headers is therefore
possible in principle, but a loadable tiny model still needs
consistent architecture hyperparameters, tensor shapes, and a
complete-enough tokenizer vocabulary/metadata for
`llama_model_load` + tokenize + decode to succeed — that is
fiddly, error-prone, and proves strictly less than a real
quantized chat model (no real template provenance). Decision:
synthetic tiny GGUF = FALLBACK ONLY, e.g. if the network is
unavailable in the later venue, or to build the
template-absent variant in §4 cheaply.

Template-absent variant need: condition (b)'s fallback half
(the bridge's Jumi CHATML fallback when the model carries no
template) can only be proven against a real GGUF whose
`chat_template` metadata is absent. The later slice therefore
creates, in temp only, a copy of the primary test GGUF with the
chat-template KV stripped (GGUF rewrite in temp; ~105MB extra
temp on CI is fine, tight-but-possible locally), or generates
the synthetic tiny GGUF without a template. The stripped copy
is never tracked and is deleted with the primary temp.

### 3. Proof venue + method for condition (a) — runtime abort

Venue decision: HOST, not emulator/device, for this proof. The
shipped bridge `jumi_llama_jni.cpp` (338 lines) is JNI/Android
only (`jni.h`, Android log, `Java_dev_jumi_voice_JumiLlamaNative_nativeGenerate`),
so the later slice must first extract the abort/decode core
into a shared, host-compilable unit with NO `jni.h`/`android/log.h`
includes, used by both the JNI bridge and a small host harness —
that extraction is later-slice work, recorded here, not done in
this audit. Primary venue = CI ubuntu runner (disk ample for
the 105454432-byte temp GGUF + stripped copy + host build);
secondary = this Linux computer only if disk is freed first
(~321MB free tonight cannot hold GGUF + stripped copy + build
outputs comfortably). An Android emulator is NOT required to
prove the abort logic and is not on the critical path; what host
proof does NOT settle is stated in §§5–6.

Method (a), assertions that count as runtime proof (all logged
with counters, not eyeballed):
1. Abort-before-decode order at runtime: the harness sets the
   deadline, the watchdog flips only the atomic (`g_abort`,
   bridge lines 66/258–265 today), the abort callback
   (installed before `llama_init_from_model`, lines 211–213)
   fires with a callback counter > 0, and `llama_process(...,
   LLAMA_PROCESS_TYPE_DECODE, ...)` (line 126) returns 2 =
   abandonment within a bounded elapsed time around the
   deadline — never a hang, never `ggml_abort`.
2. Non-abort control: with the deadline effectively disabled,
   the same prompt generates >= 1 token (cap the control at 8
   tokens) and detokenizes to non-empty text, proving the
   harness can decode at all (a return-2-only result without
   the control proves nothing).
3. Timeout-path repeat: the abort case runs at least twice
   (fresh atomic each run) and both runs abandon; a single pass
   is a race, not proof.
Until these pass, condition (a) runtime stays NOT PROVEN and
decode advancement stays NO-GO, exactly as slice 44 left it.
Reproducibility: the host build uses the vendored pin sources
only (no network fetch beyond the one hash-verified GGUF temp;
KleidiAI stays OFF so no FetchContent occurs), fixed seed 42 in
the existing sampler defaults where the harness exercises
sampling, and the log records pin, GGUF sha256, elapsed bounds,
callback count, and tokens produced.

### 4. Proof method for condition (b) — real-GGUF chat template

The bridge today reads the template via
`llama_model_chat_template(g_model, nullptr)` and renders with
`llama_chat_apply_template(..., use_jinja=false)`, falling back
to the Jumi CHATML string
`<|im_start|>user\n...<|im_end|>\n<|im_start|>assistant\n`
(bridge lines 135–153). Later-slice proof, in order:
1. Present-template half: load the primary test GGUF in the
   host harness; assert `llama_model_chat_template(model,
   nullptr)` is non-null; render one user message with
   `llama_chat_apply_template` and assert the output carries
   the ChatML markers (`<|im_start|>user`, `<|im_end|>`,
   `<|im_start|>assistant`) matching the README prompt format;
   tokenize the rendered prompt (special tokens handled per
   the existing `add_special=true`/`parse_special=false`
   contract) and detokenize one generated token successfully.
2. Absent-template half: load the §2 stripped temp copy (or
   synthetic no-template GGUF); assert the template pointer is
   null/absent AND the bridge fallback path produces the same
   ChatML-shaped prompt string — the fallback is proven only
   when both halves run.
3. Failure modes recorded, not hidden: a template the legacy
   (non-jinja) applier cannot handle, a tokenizer missing the
   `<|im_start|>` special tokens, or BOS/special-token
   duplication each fail the assertions above and keep (b) NOT
   PROVEN for that file; the slice must not paper over a
   mismatch by editing expectations.
Scope honesty: passing (b) on SmolLM2-135M proves the template
READ+RENDER+FALLBACK plumbing on a real GGUF. It does NOT prove
the template inside future real Jumi^2 weights — that re-proves
when those weights exist. Slot semantics unchanged until then:
`filesDir/models/jumi-1.gguf`, `loaded=False`.

### 5. libomp Appendix-2 residual — decision

Verified this slice against the shipped notices
(`THIRD_PARTY_NOTICES.md`, 293735 bytes, sha256
`3721072b...`): the platform table contains CPython, Chaquopy,
AndroidX, Kotlin, sherpa-onnx, ONNX Runtime and the slice-44
llama.cpp row, and a grep for libomp/OpenMP/LLVM/toolchain/NDK
finds only the libz system-library note and incidental mentions
— there is NO libomp or NDK-runtime row. Recommendation: ADD
THE ENTRY in the later weights slice; do NOT record an
exclusion rationale. Reason: slice-44 merged-lite evidence
shows `libomp.so` (961440 bytes) is actually packaged in the
APK and DT_NEEDED by ggml-base/the CPU variants, so an
"excluded because not shipped" rationale would be false.
Later-slice action: add an NDK-runtime platform row (libomp
from the pinned NDK 27.0.12077973 toolchain, and consider the
statically-linked libc++ STL/ABI copies residual noted in
slice 44) with license texts captured THEN from the pinned
LLVM/NDK source, notices root==asset rechecked. This audit
edits no notices and no APK.

### 6. Coexistence residual plan

Slice-44 truth carried unchanged: duplicates NOT zero (1533
strong = 430 variant-vs-variant + 1103 STL/ABI copies, 1102
weak), zero API collisions, 0 strong shared with
libonnxruntime, one-sided OpenMP. What each later venue can
settle: the HOST proof (§3) settles host-side library load and
API behaviour only — it cannot observe Android linker
interposition of the statically-linked STL/ABI copies. An
emulator run (arm64 image, init+load+abort harness via the JNI
bridge) would settle linker resolution and the abort path under
Android's loader. The STL interposition runtime effect on a
real device remains device/log-owed and is NOT claimed here;
no Pixel step is listed or due until Rizvi says the
architecture has ended. The host proof must therefore report
"coexistence runtime effect: still device/log-owed" even when
(a)/(b) pass on host.

### 7. CI/build proof + rollback plan for the later slice

- Test expectations grow from the 485-passed/49-file baseline by
  the later slice's own additions (exact-CI-list, per-attempt
  honesty; one transient Chaquopy-plugin rerun rule as before).
  The proof harness itself is a CI job/step or a scripted temp
  run whose log (pin, GGUF sha256/size, callback counter,
  tokens, elapsed) is quoted in that slice's evidence update —
  the GGUF binary never becomes a tracked fixture.
- Merged-APK checks must not regress: 94/94 `.so` LOAD align
  >= 0x4000, no INTERNET in the binary manifest, `asr/en` 0,
  notices root==asset (with the §5 libomp row added, new size/
  hash recorded), sherpa 2.0.4 + Chaquopy 16.1.0 unchanged.
  Artifact sizes reported metadata-only (never re-downloaded
  to check), delta vs slice-44 lite stated.
- Disk/time budget: CI temp holds primary GGUF (105454432B) +
  stripped copy (~105MB) + host build outputs, deleted after
  the run; locally this needs disk freed first (321MB free
  observed this slice is insufficient headroom). Offline
  behaviour: after the single hash-verified download, the
  build+proof runs with no further network (vendored sources,
  KleidiAI OFF, no FetchContent).
- Rollback: feat-branch-only commits; any failing half of
  (a)/(b) reverts that slice's wiring/shared-core extraction
  by `git revert` on the feat branch, main
  (`5b5c83bf4427126755d8756a6f1edcd2cde2b079`) untouched
  throughout; a failed runtime proof leaves decode NO-GO and
  conditions (a)-runtime/(b) open — it never gets edited into
  a pass.

### Verdict: READY-FOR-LATER-WEIGHTS-RUNTIME-PROOF-SLICE

The later slice is executable as planned: a primary
license-clean test GGUF is pinned by exact size+sha256
(105454432 bytes,
`2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d`,
apache-2.0) that fits the CI venue, the synthetic fallback and
template-absent variant routes are defined, the host-harness
method with counted assertions settles (a)-runtime and (b) on
host, and the libomp Appendix-2 entry is scheduled into that
same slice. Nothing in this audit downloads weights, advances
decode, or touches runtime surfaces; rankings/KEEP-PINs,
`loaded=False` slot semantics, frozen wire, EN exclusion,
sherpa 2.0.4 and Chaquopy 16.1.0 all stand as slice 44 left
them. Guarded by `test_beast_slice45.py`. Not a device claim:
no Pixel install/screenshot/log exists for any of this; phone
operation remains unproven, and Pixel proof waits until Rizvi
says the architecture has ended.

## Slice 46 — EXECUTION of the weights/runtime-proof slice: conditions (a)-runtime and (b) on host, libomp Appendix-2 residual (2026-12-14)

Execution of the slice-45 plan (audit commit
`b722cd2d7c6c26d22d7fdbec2cae161a5c47124f`, "audit(beast-slice45):
weights runtime-proof plan", on slice-44 evidence head `328dce9`,
feat branch only, main untouched at
`5b5c83bf4427126755d8756a6f1edcd2cde2b079`). Slice-45 final CI run
`49257586383` (at `b722cd2`) completed success attempt 1, 4/4.
Baseline exact-CI-list re-confirmed pre-edit this slice: 494 passed,
50 files. The test GGUF is NOT Jumi's model: it was downloaded to
own temp / CI runner temp ONLY, hash-verified before use, never
tracked, never shipped, never slotted; the slot
`filesDir/models/jumi-1.gguf` stays `loaded=False` by design. No
Jumi^2 weights, no training, no pin moves, no EN conversion, no
Pixel/device step.

### 1. Shared core extraction (slice-45 method, unchanged semantics)

The slice-44 JNI-only bridge logic was extracted into a shared core
that compiles without `jni.h` / `android/log.h`:
`app/src/main/cpp/jumi_llama_core.h` / `jumi_llama_core.cpp`
(counted abort callback + `std::atomic` state, loader with the
callback installed BEFORE `llama_init_from_model`, ctx clamped
DOWN to `llama_model_n_ctx_train`, `llama_process` decode returning
raw codes with rc == 2 abandonment, explicit sampler chain
top_k/top_p/min_p/temp/dist(seed), chat-template rendering plus
the Jumi CHATML fallback, tokenize with
add_special=true/parse_special=false). `jumi_llama_jni.cpp` is now
a thin JNI wrapper (android log callback, backend load, exports
nativeInit/nativeLoad/nativeGenerate/nativeUnload delegating to
the core); Android behaviour is unchanged from slice 44. Android
CMake now builds `jumi_llama_jni.cpp jumi_llama_core.cpp` into the
same `libjumi_llama_jni.so`. Honest maintenance recorded: the
slice-44 and slice-45 bridge guards were minimally updated to
read bridge+core combined (ordering asserted inside the core,
`&g_abort` superseded by `&engine.abort`), one CMake-line assertion
updated, and the slice-45 token-absence surface list dropped the
workflow (slice 46 intentionally puts the pinned download in the
CI workflow host-proof step; app surfaces incl. the core stay
token-free). Slice-13–45 notices/header constants were bumped to
the slice-46 notices state (see §4), same pattern as slice 45.

### 2. Host runtime proof — exact local numbers

Venue: host (local own-temp primary run; the same step runs in CI
on the ubuntu runner). The pinned primary test GGUF per slice 45
— `https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/resolve/main/SmolLM2-135M-Instruct-Q4_K_M.gguf`,
105454432 bytes, sha256
`2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d`,
apache-2.0 — was downloaded to own temp `/dev/shm/s46/` only and
size+sha256 verified BEFORE any run (exact match). The host
harness (`cpp/host_test/`: standalone CMake project, KleidiAI OFF,
no FetchContent, `jumi_host_proof` linking the vendored pin +
the shared core) built clean (exit 0). Local proof log, verbatim
HEAD numbers:

```
PROOF rendered_tokens=33
PROOF control_tokens=8 control_text_len=35 control_rc=0 control_callbacks=4635 control_elapsed_ms=81698
PROOF abort_prompt_tokens=2081
PROOF abort_run=1 rc=2 callbacks=3 elapsed_ms=97 deadline_ms=50
PROOF abort_run=2 rc=2 callbacks=3 elapsed_ms=101 deadline_ms=50
PROOF fallback_exact=1
HOSTPROOF_OK
```

(all 25 PROOF assertions =1; exit 0. The long control elapsed is
the throttled local VM wall time for the first decode; abort
elapsed is bounded around the 50ms deadline in both runs.)
Counter honesty (recorded in slice 45, confirmed here): the
counted callback increments on EVERY poll — the non-abort control
already accrued 4635 callbacks — so counter > 0 alone is weak
evidence; the abandonment evidence is `llama_process` returning
rc == 2 within bounded elapsed, twice, never a hang and never
`ggml_abort`. The control generated 8 tokens (cap 8, seed 42) and
detokenized 35 chars, proving decode itself works.

### 3. CI wiring

In the existing `python-test` job (4-job shape preserved): step
"Host runtime proof (beast slice 46)" downloads the pinned GGUF
to `$RUNNER_TEMP` via the exact resolve URL above, asserts size
105454432 and `sha256sum -c` for
`2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d`,
builds the host harness Release, creates the stripped copy with
the stdlib script, runs `jumi_host_proof`, and uploads
`host-runtime-proof-log` (retention 7). Unauthenticated public
download only; no HF_TOKEN, no Authorization header, no secrets.
Runner temp (GGUF + stripped copy + build) is deleted with the
runner. `test_beast_slice46.py` is wired into the exact CI list.

### 4. Condition verdicts (separate, per slice-45 criteria)

- (a): HOST-RUNTIME PROVEN on host (local + CI harness over the
  shared core): counted callback fires, `llama_process` returns 2
  abandonment within bounded elapsed around the 50ms watchdog
  deadline, twice (`abort_run=1 rc=2 callbacks=3 elapsed_ms=97`,
  `abort_run=2 rc=2 callbacks=3 elapsed_ms=101`), plus the
  non-abort control. Per the slice-45 gate this lifts the
  decode-advancement NO-GO at host level only. Android/device
  runtime still NOT PROVEN: no Android run of this core with a
  GGUF exists, and the slice-44 STL-interposition caveat (duplicates
  NOT zero: 1533 strong = 430 variant-vs-variant + 1103 STL/ABI,
  1102 weak, zero ggml_/llama_/sherpa API collisions; 94/94 LOAD
  align >= 0x4000 in the slice-44 merged lite) remains
  device/log-owed. The host binary settles host load/API only.
- (b): TEMPLATE PLUMBING PROVEN on the test GGUF only:
  `llama_model_chat_template` non-null on the primary,
  `llama_chat_apply_template` (legacy non-jinja path) renders
  `<|im_start|>user` / `<|im_end|>` / `<|im_start|>assistant`
  markers, rendered prompt tokenizes (rendered_tokens=33), core
  format agrees. Absent half: the temp stripped copy was made by
  the stdlib script renaming the chat_template KV key in place
  (STRIPPED keys=1; tensors untouched, file otherwise identical),
  llama reports null template on the copy, and the core fallback
  produces the exact `<|im_start|>user\nHello<|im_end|>\n<|im_start|>assistant\n`
  string. This proves plumbing on a real GGUF, NOT the future
  Jumi^2 weights template, which re-proves when those weights
  exist; slot `loaded=False` unchanged.
- (c): libomp Appendix-2 entry ADDED (slice-44/45 residual closed
  at source level). New notices state: 315037 bytes, sha256
  `c27b789e220fbf401aadfbfd1a4addefb158d1fb491148036ac37ebb4b796df5`,
  root==asset (supersedes pre-slice-46 293735 bytes sha256
  `3721072bf418b64471101164a05b7514fb0dd2defb850f1737f7849714d41a43`).
  The entry attributes the shipped `libomp.so` (961440 bytes,
  slice-44 merged lite, single OpenMP provider) from pinned NDK
  27.0.12077973: llvm/llvm-project `openmp/LICENSE.TXT` at tag
  `llvmorg-18.1.8`, blob `9907566382922012bef0c339f7b2b757c0f43e92`,
  19741 bytes, sha256
  `fdad1758a9e1f9d5a81e18879b3406772115edc92c24bfa36b70c654f325e8e4`
  (byte-identical on `release/18.x`; NDK r27 ships the LLVM 18
  toolchain line — the text is captured from the exact upstream
  release file, NOT copied out of an NDK zip, and no local NDK is
  installed). The entry covers libomp ONLY; the statically-linked
  libc++ STL/ABI copies remain a separate residual. No merged-APK
  notices inspection was run in this slice: the root==asset claim
  is source-level (the asset is the bundled file); slice-44 (c)
  PROVEN for the Route A surface stands unchanged.

Rankings/KEEP-PINs unchanged: llama.cpp rank 1
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT
GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains the
only reused Python library (llama.cpp vendored native runner as
wired; sherpa-onnx 2.0.4 ASR/KWS runtime; Chaquopy 16.1.0
infrastructure, 25 pip entries). EN excluded (needs Rizvi's
explicit ~339MB acceptance). Guarded by `test_beast_slice46.py`.
Not a device claim: no Pixel install/screenshot/log exists; phone
operation remains unproven, and Pixel proof waits until Rizvi
says the architecture has ended.

## Slice 47 — merged-lite notices proof + slice-46 artifact-variance evidence record (2026-12-14)

Evidence/docs only. NO runtime/code/notices-content change in this
slice (the Step-1 inspection evidenced no defect in shipped
content, so nothing shipped was edited). On top of slice-46 head
`cbff13b257848e59accbf081b7158772eae54aba` (feat branch only, main
untouched at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`; CI run
`49262083491` at `cbff13b` completed success attempt 1). Baseline
exact-CI-list re-confirmed 504 passed / 51 files pre-edit. Own
`/dev/shm/s47` temp only, deleted after inspection and verified
absent.

### 1. Slice-46 artifact variance — decision record (Main decision)

Decision (recorded here, not re-litigated): the slice-46
artifact-vs-local timing/callback variance is ACCEPTED as
nondeterministic venue variance; exact equality is NOT required.
Both venues independently pass the slice-45 gate criteria:
callbacks > 0, `llama_process` rc==2 abandonment bounded around
the 50ms watchdog deadline (twice), non-abort control >= 1 token
(cap 8), repeat abort. Exact numbers, BOTH preserved — the
committed slice-46 local numbers stay quoted as local, the CI
artifact numbers are added beside them, nothing is overwritten:

- Local host run (committed in slice 46): HOSTPROOF_OK,
  rendered_tokens=33, control_tokens=8 control_text_len=35
  control_rc=0 control_callbacks=4635 control_elapsed_ms=81698
  (throttled local-VM wall time), abort_prompt_tokens=2081,
  abort_run=1 rc=2 callbacks=3 elapsed_ms=97,
  abort_run=2 rc=2 callbacks=3 elapsed_ms=101 (deadline_ms=50).
- CI artifact `host-runtime-proof-log` (id 16737963361) from run
  `49262083491`: HOSTPROOF_OK, rendered_tokens=33,
  control_tokens=8 control_text_len=35 control_rc=0
  control_callbacks=4635 control_elapsed_ms=135,
  abort_prompt_tokens=2081,
  abort_run=1 rc=2 callbacks=20 elapsed_ms=54,
  abort_run=2 rc=2 callbacks=20 elapsed_ms=50 (deadline_ms=50);
  template present/render/tokenize all =1; load_stripped=1,
  stripped_template_absent=1, fallback_exact=1,
  fallback_chatml_exact=1; all return2/counter_pos/bounded
  flags =1.
- The CI artifact log additionally carries, once per abort run,
  the stderr lines `graph_compute:
  ggml_backend_sched_graph_compute_async failed with error 1`
  and `process_ubatch: failed to compute graph, compute status: 1`,
  absent in the local log. Recorded as observed accompanying
  lines of the rc=2 abandonment runs (all bounded flags still
  1); no proven cause beyond that accompaniment is claimed.

So (a) HOST-RUNTIME PROVEN on host stands per venue: local-host
numbers as committed in slice 46, CI-ubuntu numbers as above.
Android/device runtime still NOT PROVEN (unchanged).

### 2. Merged-lite notices proof — PROVEN (merged, run 49262083491 lite)

MERGED NOTICES PROVEN: the slice-46 (c) claim is upgraded from
source-level to merged proof. Method: ONLY the lite artifact
`jumi-voice-debug-apk-lite` (id 16739900270, 104503209 bytes)
from CI run `49262083491` was downloaded via `gh` into own
`/dev/shm/s47` temp (debug artifact NOT downloaded), inspected,
and the temp deleted after (verified absent).

- Bundled asset `assets/third_party_notices.md` inside the lite
  APK: 315037 bytes, sha256
  `c27b789e220fbf401aadfbfd1a4addefb158d1fb491148036ac37ebb4b796df5`
  — byte-identical size and hash to the repo root
  `THIRD_PARTY_NOTICES.md` at `cbff13b` (315037 bytes, same
  sha256; root==asset in the downloaded lite, not only at
  source level).
- The libomp Appendix-2 entry text is present in the merged
  asset (`Android NDK 27.0.12077973 OpenMP runtime`, `libomp.so`
  961440 bytes, `Apache-2.0 WITH LLVM-exception`).
- Sanity re-list from the same lite only (no regression vs the
  slice-44 merged baseline): 94 `.so` total (36 top-level
  `lib/arm64-v8a/` + 58 nested under the Chaquopy `.imy`
  archives), 94/94 LOAD align >= 0x4000 (92 at 0x4000, 2 at
  0x10000: `libfreetype.so`, `libjpeg_chaquopy.so`), `libomp.so`
  present (961440 bytes, LOAD 0x4000), `asr/en` 0 entries, no
  INTERNET permission string in the binary
  `AndroidManifest.xml`.
- This merged proof remains cited to run `49262083491` lite
  (id 16739900270): notices content is unchanged in slice 47,
  so no re-download of the new head's lite was needed (new-run
  artifact sizes are recorded metadata-only in the slice-47
  report). Slice-46 (c) wording ("No merged-APK notices
  inspection was run in this slice") remains true for slice 46
  and is superseded going forward by this section; the slice-44
  (c) PROVEN Route A verdict stands unchanged.

### 3. Residuals carried unchanged

- Android/device runtime still NOT PROVEN: no Android run of
  the shared core with a GGUF; the slice-44 STL-interposition
  caveat remains device/log-owed — duplicates NOT zero (1533
  strong = 430 variant-vs-variant + 1103 STL/ABI, 1102 weak,
  zero ggml_/llama_/sherpa API collisions, 94/94 LOAD
  >= 0x4000).
- Real Jumi^2 weights chat-template re-proof still owed when
  those weights exist; slot `filesDir/models/jumi-1.gguf` stays
  `loaded=False` (test GGUF never shipped/slotted).
- Statically-linked libc++ STL/ABI copies remain a separate
  residual (the libomp Appendix-2 entry covers libomp only).
- EN ASR still excluded (needs Rizvi's explicit ~339MB
  acceptance).
- Pixel proof waits until Rizvi says the architecture has
  ended; nothing here is device-verified and no Pixel step is
  proposed.

Rankings/KEEP-PINs unchanged: llama.cpp rank 1
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
rank 2 `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT
GenAI rank 3 `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains the
only reused Python library (llama.cpp vendored native runner as
wired; sherpa-onnx 2.0.4 ASR/KWS runtime; Chaquopy 16.1.0
infrastructure, 25 pip entries). No remaining un-gated code
slice is assumed: the real-weights template proof and the
Android/Pixel proofs stay gated (weights later; Pixel only
when Rizvi says the architecture ended) — proposed next scope
is reported to Main per these residuals only, not started here.
Guarded by `test_beast_slice47.py`. Not a device claim: no
Pixel install/screenshot/log exists; phone operation remains
unproven.

## Slice 48 — v1-lock audit + scoped memory & Jumi Network permission book

FOUNDATION slice on top of slice-47 head
`c86793617ebadd8b3fb8558b844a85b4014a7849` (feat branch only, main
untouched at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`; baseline
exact-CI-list re-confirmed 509 passed / 52 files pre-edit). Trigger:
Rizvi's 14 Dec order to finish the remaining work, with the identity
direction Jumi = "AI You Own" / Personal AI Sovereignty (moat = trust,
ownership, privacy, permission-scoped collaboration, not benchmark).
This slice supersedes slice 47's "no remaining un-gated code slice is
assumed" ONLY where the lock audit below found foundations missing as
code rather than gated by weights/device/EN acceptance. It approves
nothing gated: no Pixel testing, no model training, no EN ASR, no
merge, no main change, no new dependency.

### 1. Lock-layer audit at `c867936` (present / partial / missing)

| Lock layer | Verdict at `c867936` | Evidence |
|---|---|---|
| 1 Device | PRESENT (code) / runtime NOT PROVEN | Kotlin voice stack (`JumiAsr.kt`, `KwsEngine.kt`, `JumiTts.kt`, `JumiMicForegroundService.kt`, `MicGate.kt`, `JumiVoiceInteractionService.kt`), Chaquopy bridge (`JumiRuntime.kt`, `ChaquopyVoiceTransport.kt`), `LocalKnowledgeVault` in `knowledge_vault.py`, gated local tools in `tools.py`/`security.py`. Always-running/offline/battery behaviour is device-owed, not proven here. |
| 2 Router | PARTIAL | `micro_agents.py` keyword-routes file/photo/chat/browser/voice one at a time; `orchestrator.py` uses the label as a read-only hint. No Nano/Core/Reasoner/Network routing exists (single model slot, no tiers). |
| 3 Model stack | PARTIAL | `on_device_llm.py` is one honest slot (`loaded=False` without runner+manifest+file); `MODEL_FAMILY` names a test family incl. `jumi-1`. Nano/Core/Reasoner tiers and real Jumi^2 weights are missing/gated. |
| 4 Memory | PARTIAL at `c867936`; foundation landed in slice 48 | `memory.py` owner-scoped RAM/SQLite stores + `WorkingMemory` scratch + `knowledge_vault.py` collections. No Personal/Project/Shared/Temporary scope, ACL or expiry existed. Slice 48 adds `ScopedMemoryStore` (below). |
| 5 Jumi Network | MISSING as transport; permission-book skeleton landed in slice 48 | At `c867936` there was no network/shared-project code at all (`security.py`/`tools.py` state no network). Slice 48 adds the local permission book only (below): no pairing, transport or sync. |
| 6 Agent system | PRESENT core / PARTIAL specialists | `orchestrator.py` + `agent.py` share the one gate in `security.py` (allowlist, approval ledger, verifier); `workflow.py` is the LangGraph-pattern state machine with no framework dependency. Research/Developer/Project/Personal-Assistant executors do not exist; micro-agent labels only select hints. |
| Principles | PRESENT in core | Privacy/local-first/voice-first shapes exist in code; Permission Before Action is structural (model proposes, gate disposes). Benchmark-chasing is absent by design. |

Actually installed today (unchanged by this slice): smolagents 1.23.0
(the only reused Python library), llama.cpp pin
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN, LiteRT-LM
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN, ORT GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN, sherpa-onnx 2.0.4,
Chaquopy 16.1.0 (25 pip entries). Hermes/OpenClaw/LangGraph remain
pattern/concept sources only - no code copied, no LangGraph package
added (`workflow.py` already expresses the flow pattern in stdlib).

### 2. Scoped memory foundation (Layer 4, code)

`memory.py` gains `MemoryScope` (personal/project/shared/temporary),
`ScopedMemoryEntry` and RAM-only `ScopedMemoryStore`: same validation
and redaction as `LongTermMemory`, scope checked on every recall.
Personal is owner-only (any smuggled ACL/project/TTL fails closed);
Project requires a project id plus participants including the owner;
Shared requires named grantees (owner excluded); Temporary requires a
positive TTL and is purged at expiry. `revoke_access` removes a
grantee/participant (owner-only, never self-revoke); `forget` stays
owner-only. Audit records are content-free (ids/scope/project only).
The store is `build_context`-compatible by duck typing but is NOT yet
wired into the orchestrator/Android bridge, and has no SQLite backend:
both are later slices, said plainly. No disk surface.

### 3. Jumi Network permission book (Layer 5 skeleton, code)

New `network.py` (stdlib only): `ResourceKind` (project/file/calendar),
`NetworkGrant`, `NetworkAuditEvent`, `SharedProject` and
`NetworkPermissionLedger`. Default = No Access: `can_access` is False
until an explicit grant matches grantee+resource+action; grants are
narrow (one grantor, one grantee Jumi, one resource, read/write,
optional TTL), revocable by their grantor alone, and every
grant/revoke/access/project event is auditable in a content-free audit
log. Shared-project lifecycle is invite -> peer approve/decline ->
owner revoke; approval by itself grants nothing, and
`can_collaborate` requires BOTH an active project with the caller as
participant AND a matching explicit project grant. Revoking a project
revokes the owner's project grants for it. No transport: no sockets,
no pairing handshake, no identity verification, no sync and no disk -
this is the local permission book a future transport must consult,
nothing more. The model cannot reach it, exactly like the tool
approval ledger.

### 4. Residuals carried unchanged

- Android/device runtime still NOT PROVEN: no Pixel install,
  screenshot or log exists in this slice. Slice-44 STL/ABI caveat
  unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
  collisions, 94/94 LOAD >= 0x4000 in the slice-47 merged proof).
- Real Jumi^2 weights chat-template re-proof still owed when weights
  exist; slot `filesDir/models/jumi-1.gguf` stays `loaded=False`.
- Router tiers (Nano/Core/Reasoner/Network routing), orchestrator
  wiring of the scoped store and permission book, SQLite scoped
  persistence, and any Network transport/pairing/identity/sync remain
  later slices - none is claimed here.
- EN ASR still excluded (~339MB acceptance still needed).
- Pixel proof waits until Rizvi says the architecture has ended;
  no Pixel step is proposed or requested here.

Rankings/KEEP-PINs unchanged (llama.cpp / LiteRT-LM / ORT GenAI above;
MediaPipe/sherpa-as-runner NO-GO). Guarded by
`test_beast_slice48.py`. Not a device claim: phone operation remains
unproven.

## Slice 49 — Router tier labels + shared-project flow state machine

FOUNDATION slice on top of slice-48 head
`b3f6e9ca1cd59f2d448c86abed20c6de9373e651` (feat branch only, main
untouched at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`; baseline
exact-CI-list re-confirmed 521 passed / 53 files at `b3f6e9c` in the
slice-48 CI python job). Trigger: Rizvi's order to keep finishing the
remaining work using what Copilot advised, as concept/pattern only -
smolagents brain + Hermes-style memory + LangGraph-style flow +
OpenClaw-style skills + llama.cpp runtime. This slice lands the two
audit-partial layers slice 48 left open (Layer 2 Router tiers, Layer 5
flow over the permission book). It approves nothing gated: no Pixel
testing, no model training, no EN ASR, no merge, no main change, no new
dependency, no new weights.

### 1. Router tiers (Layer 2, labels only)

New `router.py` (stdlib only): `RouteIntent` (simple_task /
phone_control / knowledge_query / shared_project), `RouteDecision`,
`JumiRouter` and `route_request`. Classification is keyword order from
the lock - shared project first, then phone control, then knowledge,
else simple task - plus the preserved micro-agent hint from
`micro_agents.py`. Mapping to tier/specialist labels: simple task and
phone control route to `Jumi Nano` (specialists `nano` / `action`),
knowledge query to `Jumi Core` (specialist `reasoning`), shared project
to `Jumi Reasoner` (specialist `network`). These are labels only over
the one existing slot `on_device_llm:jumi-1`: no per-tier weights exist,
no model is loaded by routing, and the slot stays `loaded=False` at
`filesDir/models/jumi-1.gguf`. Every decision carries
`permission_gate_required=True`: execution still passes the permission
gate downstream in the orchestrator/security layer, and when a caller
names a tool the decision consults the `policy.py` per-tool table where
an undeclared tool fails closed as deny/blocked. The router executes
nothing and grants nothing; a shared-project label in particular creates
no access without the permission book below.

### 2. Shared-project flow (Layer 5, LangGraph-style pattern)

New `network_flow.py` (stdlib only): `FlowState`, `SharedProjectFlowRun`
and `SharedProjectFlow`, an explicit state machine built on slice 48's
`NetworkPermissionLedger` and `ScopedMemoryStore`:

    invite -> permission check -> approve? -> create shared space -> sync

Branches: peer decline (from invited/permission-checked), flow TTL
expiry (lazy, closes the ledger invite by owner revoke), and owner
revoke from any non-terminal state. The permission check records
whether an explicit project grant exists today and grants nothing;
approval (peer only, after the check) still grants nothing in the
ledger. Creating the shared space (owner only) writes the PROJECT
entry for exactly owner + peer; each sync writes a PROJECT entry only
when `can_collaborate(write)` holds - active project, participant
actor, explicit write grant. Revoke closes the ledger project (taking
the owner's project grants with it) and removes the peer from the
owner's flow entries in the scoped store; peer-owned sync entries stay
in the RAM store until their owner forgets them, while every later
sync fails closed. Flow transitions append content-free audit records
(ids, actors, states) alongside the ledger audit. Wrong-actor,
out-of-order, expired and ungranted calls are no-ops returning
failure. No transport: no sockets, pairing, identity verification,
remote sync or disk surface - the same local-only bound as slice 48.

### 3. OpenClaw-style skill manifest: deferred, not forced

`skills.py` already carries the declarative skill registry pattern
(allowlist-refused registration, enable grants no permission) and
`policy.py` already scopes tools fail-closed. A separate skill manifest
layer did not fit cleanly inside this one bounded slice on top of the
router plus flow without scope creep, so it is recorded here as the
proposed next portion for Main - not started, not claimed.

### 4. Residuals carried unchanged

- Android/device runtime still NOT PROVEN: no Pixel install,
  screenshot or log exists in this slice. Slice-44 STL/ABI caveat
  unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
  collisions, 94/94 LOAD >= 0x4000 in the slice-47 merged proof).
- Real Jumi^2 weights chat-template re-proof still owed when weights
  exist; slot `filesDir/models/jumi-1.gguf` stays `loaded=False`. The
  Nano/Core/Reasoner names are routing labels until real per-tier
  weights exist - no weight, training or download in this slice.
- Orchestrator/Android-bridge wiring of the router, the flow and the
  slice-48 scoped store is still a later slice: slice 49 lands the
  library-level decision and flow books and does not rewire the shipped
  turn path. Network transport/pairing/identity/sync likewise remain
  later work, with the ledger + flow as the local books they must use.
- EN ASR still excluded (~339MB acceptance still needed).
- Pixel proof waits until Rizvi says the architecture has ended;
  no Pixel step is proposed or requested here.

Rankings/KEEP-PINs unchanged: llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains the only
reused Python library (llama.cpp vendored native runner as wired;
sherpa-onnx 2.0.4 ASR/KWS runtime; Chaquopy 16.1.0 infrastructure,
25 pip entries). Hermes/OpenClaw/LangGraph remain pattern/concept
sources only - no code copied, no LangGraph package added.
Guarded by `test_beast_slice49.py`. Not a device claim: no
Pixel install/screenshot/log exists; phone operation remains
unproven.

## Slice 50 — Skill manifest / permission scoping over registry + policy

FOUNDATION slice on top of slice-49 head
`0db70db1544f099a11be3488b1e8fc9cd0967625` (feat branch only, main
untouched at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`; baseline
exact-CI-list re-confirmed 534 passed / 54 files at `0db70db` in the
slice-49 CI python job). Trigger: Rizvi's order to keep finishing the
remaining work using what Copilot advised, as concept/pattern only -
smolagents brain + Hermes-style memory + LangGraph-style flow +
OpenClaw-style skills + llama.cpp runtime. Slice 49 recorded the
OpenClaw-style skill manifest as its deferred proposed next portion;
this slice lands it. It approves nothing gated: no Pixel testing, no
model training, no EN ASR, no merge, no main change, no new dependency,
no new weights.

### 1. Visible manifest data in `skills.py`

`Skill` gains a `permissions` field (default empty, so every existing
`Skill(...)` call site keeps working) declaring the exact data accesses
its tools need, next to the tool list it already declared. `manifest()`
and the `manifest`/`permissions` keys of `as_dict()` emit that visible
manifest. The vocabulary is closed and reviewable: `KNOWN_PERMISSIONS`
(`notes.read`, `notes.write`, `calendar.read`, `calendar.write`,
`project_folder.read`, `project_folder.write`). Registration refuses
an unknown permission string exactly as it already refused a
non-allowlisted tool, and refuses the sensitive-by-default set
(`SENSITIVE_PERMISSIONS`: `contacts.read`, `photos.read`,
`location.precise`, `private_files.read`, `private_files.write`) -
sensitive access is
denied by default because no shipped tool maps to it and no policy
entry allows it; a future slice may allow it only together with the
tool and the explicit policy entry. Shipped defaults declare exactly
what they need: `text_stats` declares no permission (pure `word_count`
over caller-supplied text) and `notes` declares `notes.write`.
Enable/disable preserve the manifest. Declaring a permission grants
nothing - `SkillRegistry` lifecycle semantics are unchanged.

### 2. Manifest gate over the policy table (`skill_manifest.py`)

New `skill_manifest.py` (stdlib only): `SkillManifestGate`,
`SkillDecision`, `SkillAuditEvent` and `required_permission_for`,
built on the existing `SkillRegistry` and the `policy.py` per-tool
table. The gate maps each canonical tool to the one permission it
needs (`word_count`/`calculate`/`forbidden_action` need none;
`send_note`/`create_note`/`reminder_create` need `notes.write`;
note reads need `notes.read`; `file_list`/`file_read` need
`project_folder.read`), with registry-spelling names reaching the
same rows through the policy table's canonical mapping. Fail-closed
rules, in order: unknown skill, disabled skill, tool not in the
skill's manifest, and tool with no permission mapping all deny. The
declared permissions must be exactly the union of what the skill's
declared tools require - a missing need (`missing_permission`) or an
extra declaration its tools do not need (`over_privileged_manifest`)
denies, so a skill may never exceed its manifest and a manifest may
never claim more than its tools need. A requested permission other
than the required one denies as `exceeds_manifest`; a sensitive
permission required or requested denies as `sensitive_permission`.
Only then does the policy table decide, merged with
`most_restrictive`: policy deny (including the fail-closed deny for
an undeclared tool) denies as `policy_deny`, confirm passes through
as `confirm_required`, allow as `ok`. Every decision appends a
content-free audit record (identifier-shaped skill/tool names, the
required permission, decision and reason code - never call arguments
or content). The gate executes nothing and grants nothing beyond
that merged decision; the shipped `GatedExecutor` downstream is
unchanged. No transport: no sockets, pairing, sync or disk surface.

### 3. Residuals carried unchanged

- Tier names are labels, not weights: Nano/Core/Reasoner remain
  routing labels over the one existing slot (slice 49), unchanged.
- Orchestrator/Android-bridge wiring of the router, the flow, the
  slice-48 scoped store and this manifest gate into the shipped turn
  path is still a later slice: slice 50 lands the library-level
  checker and does not rewire the shipped turn path. Network
  transport/pairing/identity/sync likewise remain later work.
- After revoke, peer-owned sync entries remain in the RAM store until
  their owner forgets them (slice-49 residual), while the ledger
  revoke closes future collaboration.
- Android/device runtime still NOT PROVEN: no Pixel install,
  screenshot or log exists in this slice. Slice-44 STL/ABI caveat
  unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
  collisions, 94/94 LOAD >= 0x4000 in the slice-47 merged proof).
- Real Jumi^2 weights chat-template re-proof still owed when weights
  exist; slot `filesDir/models/jumi-1.gguf` stays `loaded=False`.
- EN ASR still excluded (~339MB acceptance still needed).
- Pixel proof waits until Rizvi says the architecture has ended;
  no Pixel step is proposed or requested here.

Rankings/KEEP-PINs unchanged: llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains the only
reused Python library (llama.cpp vendored native runner as wired;
sherpa-onnx 2.0.4 ASR/KWS runtime; Chaquopy 16.1.0 infrastructure,
25 pip entries). Hermes/OpenClaw/LangGraph remain pattern/concept
sources only - no code copied, no LangGraph or skill-framework
package added.
Guarded by `test_beast_slice50.py`. Not a device claim: no
Pixel install/screenshot/log exists; phone operation remains
unproven.

## Slice 51 — Shipped-turn-path wiring: router, skill gate, scoped memory, shared-project check

Slice 51 wires the already-built pieces into the shipped turn path
(`orchestrator.py`, driven by `android_bridge.py`), on top of slice 50
(`9ae2608e66a38dcf1e9205457d1243b9e11d4477`, parent
`0db70db1544f099a11be3488b1e8fc9cd0967625`), feat branch only; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. Baseline re-confirmed
at slice-50 head before edits: 548 passed / 55 files (exact CI list).
Hermes/OpenClaw/LangGraph remain concept/pattern sources only - no code
copied, stdlib only, no new dependency, no pin moved.

### 1. Router consulted every turn (`router.py` via `JumiRouter`)

`Orchestrator._run()` now calls `router.decide(text)` on every turn and
records `last_route` (intent, tier label, specialist, model slot
`on_device_llm:jumi-1`). `permission_gate_required=True` is preserved on
every decision; the route is a label and context signal only - it never
executes, never grants, and cannot widen the gate below. Tier names are
labels, not weights: Nano/Core/Reasoner still route to the one existing
slot, unchanged from slice 49.

### 2. Skill manifest gate before claimed-tool execution (`skill_manifest.py`)

`Orchestrator` builds one `SkillManifestGate` over its own
`SkillRegistry` (the same object, so later register/enable/disable
mutations are judged) and consults it in `execute_verified()` before any
claimed tool approaches a handler. Claim matching is canonical-aware
(either tool vocabulary). The most restrictive result across all
claiming skills wins: deny beats confirm beats allow. Deny (unknown or
disabled skill, tool not in manifest, unmapped tool, missing or
over-privileged manifest, sensitive permission, policy deny) returns
BLOCKED `skill_manifest_denied:<code>` with no handler run; confirm
returns NEEDS_CONFIRMATION without spending a ledger grant, and
`confirm()` re-checks the manifest (via `DeferredApprovals.peek`) before
minting the grant, so a skill disabled after deferral cannot be
confirmed back to life. Sensitive permissions (`contacts.read`,
`photos.read`, `location.precise`, `private_files.read`,
`private_files.write`) remain denied by default with no tool mapping or
policy pathway, exactly as slice 50. Tools no registered skill claims
are not skill executions: platform adapters and the always-refusing
`forbidden_action` stay under the unchanged allowlist/risky/policy
`GatedExecutor` + `Verifier`, preserving shipped behaviour. Every gate
decision stays content-free and auditable (`audit_events()`).

### 3. Scoped memory beside the legacy pool (`memory.py`)

The orchestrator now holds a `ScopedMemoryStore` (Personal / Project /
Shared / Temporary). Verified personal facts mirror into it while the
legacy owner-scoped store (RAM `LongTermMemory` or host-supplied SQLite
via `configure_storage`) stays the persistence/context authority, so
host persistence behaves exactly as before. Project, shared and
temporary entries written through `remember_scoped()` live ONLY in the
scoped store - never in the one legacy pool - and owner-visible
project/shared/temporary entries are injected into turn context by
scope (`Scoped memory:` block, bounded). `recall_scoped()` is
visibility-checked per scope; cross-owner and cross-participant recall
returns nothing.

### 4. Shared-project engagement is check-only on the route (`network_flow.py`)

`Orchestrator` holds a slice-48 `NetworkPermissionLedger` and a
slice-49 `SharedProjectFlow` over the ledger + scoped store. A
`shared_project` route engages the flow ONLY when the host already
started one on this invocation (`start_shared_project()`), and then
only `check_permission()`: it records whether an explicit grant exists
(`last_shared_check`) and grants nothing. No peer or project is ever
invented from transcript text. The explicit host/peer-side delegates
(`approve_shared_project`, `create_shared_space`,
`sync_shared_project`, `revoke_shared_project`) all defer to the flow:
check records presence without granting, approve alone grants nothing,
and sync still requires `can_collaborate(write)` in the ledger.
`android_bridge.beast_status()` surfaces `last_route`,
`last_skill_decision` and `last_shared_check` as diagnostics only; the
frozen three-key wire dict (`spoken`, `status`, `pending_token`) is
unchanged. No transport: no sockets, pairing, sync-over-network or
disk surface entered any wired module.

### 5. Residuals carried unchanged

- Tier names are labels, not weights (slice 49), unchanged.
- Sensitive permissions still have no tool mapping/policy pathway;
  the manifest gate denies them by default (slice 50), unchanged.
- Peer-owned sync entries remain in the RAM store after revoke until
  their owner forgets them (slice-49 residual), while the ledger
  revoke closes future collaboration.
- The bridge still builds a FRESH orchestrator per `handle()` call
  (fresh working state and approvals by design); the scoped store,
  ledger and flow books are therefore per-invocation RAM books in the
  shipped path unless a host supplies shared ones. Durable network
  books remain later work.
- Android/device runtime still NOT PROVEN: no Pixel install,
  screenshot or log exists in this slice. Slice-44 STL/ABI caveat
  unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
  collisions, 94/94 LOAD >= 0x4000 in the slice-47 merged proof).
- Real Jumi^2 weights chat-template re-proof still owed when weights
  exist; slot `filesDir/models/jumi-1.gguf` stays `loaded=False`.
- EN ASR still excluded (~339MB acceptance still needed).
- Pixel proof waits until Rizvi says the architecture has ended;
  no Pixel step is proposed or requested here.

Rankings/KEEP-PINs unchanged: llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains the only
reused Python library (llama.cpp vendored native runner as wired;
sherpa-onnx 2.0.4 ASR/KWS runtime; Chaquopy 16.1.0 infrastructure,
25 pip entries).
Guarded by `test_beast_slice51.py`. Not a device claim: no
Pixel install/screenshot/log exists; phone operation remains
unproven.
## Slice 52 — Durable shared books across bridge invocations (host-supplied seam + SQLite snapshot)

Slice 52 closes the slice-51 residual "Durable network books remain
later work" with one bounded seam, on top of slice 51
(`b008fd2f4e7acee63f6b623af47ea0c4c9eb5bb1`, parent
`9ae2608e66a38dcf1e9205457d1243b9e11d4477`), feat branch only; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. Baseline
re-confirmed at slice-51 head before edits: 568 passed / 56 files
(exact CI list). Hermes/OpenClaw/LangGraph remain concept/pattern
sources only - no code copied, stdlib only, no new dependency, no
pin moved, MODEL_SLOT unchanged, no new weights, no transport.

Audit finding (the gap): `android_bridge.handle()` builds a FRESH
`Orchestrator` per invocation (fresh working state and approvals by
design, unchanged). The legacy owner-scoped memory already survived
that via host-supplied `SqliteLongTermMemory` (`configure_storage`,
slice 2), but the slice-48/49 books did not: `ScopedMemoryStore`,
`NetworkPermissionLedger` and `SharedProjectFlow` were constructed
per invocation inside `Orchestrator.__init__`, so scoped
project/shared entries, ledger grants/projects and flow state died
with each invocation. `Orchestrator` already honoured supplied
books (`scoped_memory`/`network_ledger`/`shared_project_flow`
parameters) - the shipped bridge simply never supplied any.

### 1. Host seam (`android_bridge.configure_shared_books` / `configure_storage`)

`configure_shared_books(scoped_memory, network_ledger,
shared_project_flow, sqlite_path=..., clock=...)` installs shared
books for every future invocation; `configure_storage(...)` gains
`shared_books_path` (positional arg 5, which both Kotlin hosts -
`JumiRuntime.configure` and `ChaquopyVoiceTransport.configure` - now
pass as `$filesDir/jumi-shared-books.db` beside the legacy files)
plus keyword object supply. Two host shapes, never mixed: supplied
book objects (missing pieces built fresh and wrapped correctly; a
supplied flow must wrap the supplied ledger/store, its own books
adopted when only the flow is given) or a host-chosen SQLite path.
Installation is atomic: mismatch, corrupt snapshot or bad path
installs nothing and returns False, leaving any previously installed
books untouched. With no host supply at all the default is exactly
the slice-51 behaviour - per-invocation RAM, nothing written, no
persistence path invented. `close_storage()` flushes the snapshot
best-effort before dropping; `persist_shared_books()` flushes on
demand and best-effort after `handle()`/`confirm()` turns.

### 2. Snapshot store (`shared_books.py`, stdlib SQLite)

New `shared_books.py`: `make_shared_books()` (one correctly wrapped
RAM triple), `export_shared_books()`/`import_shared_books()`
(fail-closed snapshot/restore), and `SqliteSharedBookStore` - one
snapshot row in a host-chosen SQLite file via stdlib `sqlite3` with
the same lock + `check_same_thread=False` custody pattern as
`SqliteLongTermMemory`, writing only to the host-supplied path.
`ScopedMemoryStore`, `NetworkPermissionLedger` and
`SharedProjectFlow` each gained strict `export_state()`/
`import_state()` (ValueError on malformed state: entries, grants,
projects, runs, entry ownership, audit and sequence counters
verbatim). The books themselves stay RAM
(`has_disk_surface()`/`has_network_surface()`/`has_transport_surface()`
still False) - persistence lives only in the host's snapshot file.
Timestamps are the books' existing monotonic clocks (survive process
restart on one device; not wall-clock promises across reboots).

### 3. Cross-invocation flow resume (`Orchestrator._resolve_flow_id`)

Per-instance `_active_flow_id` still tracks flows started on that
instance. When a fresh invocation sharing the host's flow book has
no default flow id, `SharedProjectFlow.latest_active_flow_id()`
resolves the most recently started non-terminal run (lazy expiry
applied exactly as in `get_run`), so the check-only `shared_project`
route resumes the host's flow instead of silently finding nothing.
Explicit flow ids always win and an explicitly blank/wrong id stays
fail-closed - the fallback fills only the default. Supplied books
are now honoured with `is not None` (never truthiness).

### 4. Semantics preserved across invocations

Scope isolation (Personal/Project/Shared/Temporary), default deny,
check records grant presence without granting, approve alone grants
nothing, sync requires `can_collaborate(write)`, revoke/expiry/TTL
still close future collaboration (persisted too: a revoke saved to
the snapshot is still revoked after restart), and peer-owned sync
entries after revoke are still cleared only by their owner's
forget. The legacy store remains the persistence/context authority
(`SqliteLongTermMemory` behaviour unchanged; personal scoped entries
only mirror it). The frozen three-key wire dict (`spoken`, `status`,
`pending_token`) is unchanged; `storage_status()`/`beast_status()`
gain content-free `shared_books` diagnostics (presence, persistence,
scoped-entry/grant/flow-run counts, latest active flow id). No
transport: no sockets, pairing or sync-over-network entered any
module; the model still cannot reach the books from transcript text.

### 5. Residuals carried unchanged

- Tier names are labels, not weights (slice 49), unchanged.
- Sensitive permissions still have no tool mapping/policy pathway;
  the manifest gate keeps them denied by default (slice 50), unchanged.
- Peer-owned sync entries remain in the RAM store after revoke until
  their owner forgets them (slice-49 residual; with a host snapshot
  the same scoped-store entries persist, still owner-forget only),
  while the ledger revoke closes future collaboration.
- Kotlin host wiring passes the snapshot path at startup; starting,
  approving or syncing a flow still happens only through host-side
  book calls, never from transcript text. No pairing/transport.
- Android/device runtime still NOT PROVEN: no Pixel install,
  screenshot or log exists in this slice. Slice-44 STL/ABI caveat
  unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
  collisions, 94/94 LOAD >= 0x4000 in the slice-47 merged proof).
- Real Jumi^2 weights chat-template re-proof still owed when weights
  exist; slot `filesDir/models/jumi-1.gguf` stays `loaded=False`.
- EN ASR still excluded (~339MB acceptance still needed).
- Pixel proof waits until Rizvi says the architecture has ended;
  no Pixel step is proposed or requested here.

Rankings/KEEP-PINs unchanged: llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains the only
reused Python library (llama.cpp vendored native runner as wired;
sherpa-onnx 2.0.4 ASR/KWS runtime; Chaquopy 16.1.0 infrastructure,
25 pip entries).
Guarded by `test_beast_slice52.py`. Not a device claim: no
Pixel install/screenshot/log exists; phone operation remains
unproven.

## Slice 53

Slice 53 (on top of slice 52,
see the slice-52 section above) exposes the shared-project
lifecycle as a host-invoked bridge API. Baseline exact-CI-list
before this slice: 588 passed / 57 files at
`f57c664d7bda3ee57031b34ca99a2c806f5df5fc`; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.

### 1. What was added (bridge host lifecycle API)

`android_bridge` gains `start_shared_project`,
`check_shared_project`, `approve_shared_project`,
`create_shared_space`, `grant_shared_project`,
`sync_shared_project`, `revoke_shared_project` and
`shared_project_status` - host-invoked functions in the same
callAttr-by-name pattern as `handle()`/`confirm()`, operating on
the slice-52 installed durable shared books through a fresh
`Orchestrator` per call. They are NEVER reached from transcript
text: `handle()` stays check-only for shared-project routes and
invents no peer or project from user speech (guarded by a source
test asserting no lifecycle verb call inside `handle()`). With no
shared books installed every call fails closed with
`no_shared_books` instead of inventing per-call RAM books. Flow
resolution reuses `Orchestrator._resolve_flow_id` semantics
(explicit id > instance > latest active; an explicitly blank or
wrong id stays fail-closed as `no_active_flow`), and
`approve_shared_project` on the orchestrator now resolves its
flow id exactly like the other verbs (slice-51/52 positional
callers unchanged). Every return is content-free (flow/project
ids, flow state, live grant presence, entry/grant ids - never
synced entry text or other private data), and every mutation is
flushed via `persist_shared_books()` so a host-chosen snapshot
carries it across bridge invocations. `Kotlin` hosts need no
change for parity: startup already passes
`$filesDir/jumi-shared-books.db` via `configure_storage`, and the
new functions are reachable by the same reflection pattern; no
new UI was added.

### 2. Gates preserved

Default deny; `check_shared_project` records grant presence
without granting; `approve_shared_project` (peer `by` explicit,
owner cannot approve) alone grants nothing; space creation and
revoke are owner-only (flow-enforced); `grant_shared_project`
creates explicit grants only between the flow's two participants
(defaults owner -> peer, either direction host-nameable, both
validated) - it is the only way the sync gate opens; sync still
requires `can_collaborate(write)` in the ledger, so a read-only
grant does not open it and a denied sync records only a
content-free audit event; revoke/expiry close future
collaboration, persisted too. The frozen three-key wire dict
(`spoken`, `status`, `pending_token`) is unchanged - lifecycle
dicts are a separate host surface. The legacy
`SqliteLongTermMemory` remains the persistence/context authority;
scoped/project entries still live only in the scoped book beside
it. No transport: no sockets, pairing or sync-over-network
entered any module; the model still cannot reach the books.

### 3. Residuals carried unchanged

- Tier names are labels, not weights (slice 49), unchanged.
- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) still have no
  tool mapping/policy pathway; the manifest gate keeps them
  denied by default (slice 50), unchanged.
- Peer-owned sync entries remain in the scoped store after
  revoke until their owner forgets them (slice-49 residual),
  while the ledger revoke closes future collaboration.
- Snapshot timestamps are still the books' existing monotonic
  clocks, not wall-clock promises across reboots (slice 52).
- Lifecycle calls are host-side book calls only; there is still
  no pairing/transport, and transcript text alone starts nothing.
- Android/device runtime still NOT PROVEN: no Pixel install,
  screenshot or log exists in this slice. Slice-44 STL/ABI caveat
  unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
  collisions, 94/94 LOAD >= 0x4000 in the slice-47 merged proof).
- Real Jumi^2 weights chat-template re-proof still owed when
  weights exist; slot `filesDir/models/jumi-1.gguf` stays
  `loaded=False`.
- EN ASR still excluded (~339MB acceptance still needed).
- Pixel proof waits until Rizvi says the architecture has ended;
  no Pixel step is proposed or requested here.

Rankings/KEEP-PINs unchanged: llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains the
only reused Python library (llama.cpp vendored native runner as
wired; sherpa-onnx 2.0.4 ASR/KWS runtime; Chaquopy 16.1.0
infrastructure, 25 pip entries).
Guarded by `test_beast_slice53.py`. Not a device claim: no
Pixel install/screenshot/log exists; phone operation remains
unproven.

## Slice 54

Slice 54 (on top of slice 53,
see the slice-53 section above) adds Kotlin host parity wrappers
for the slice-53 lifecycle API. Baseline exact-CI-list before
this slice: 605 passed / 58 files at
`f8571db0d03cf32d5a39b7cba7841f9eacbb7435`; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.

### 1. What was added (Kotlin host parity wrappers)

Both Kotlin hosts gain typed passthrough wrappers for every
slice-53 bridge lifecycle function, following each host's existing
callAttr-by-name pattern exactly: `ChaquopyVoiceTransport`
(direct `mod.callAttr(fn, *args)`) and
`JumiRuntime.EmbeddedPythonTransport` (reflective `callAttr`
invoke with the same Object[] packing as its `call()` helper).
The wrappers are `startSharedProject` / `checkSharedProject` /
`approveSharedProject` / `createSharedSpace` /
`grantSharedProject` / `syncSharedProject` /
`revokeSharedProject` / `sharedProjectStatus`, delegating by name
to `start_shared_project`, `check_shared_project`,
`approve_shared_project`, `create_shared_space`,
`grant_shared_project`, `sync_shared_project`,
`revoke_shared_project` and `shared_project_status` with the
exact Python parameter order. Returns surface the Python
content-free dict unchanged through `JumiCoreBridge.SharedProjectReply`
(the `TransportReply`-pattern shared wire type: `ok`, `reason`,
`flow_id`, `project_id`, `state`, `grant_present`, plus
`entry_id` on sync and `grant_id` on grant - never synced entry
text, never other private data). The wrappers are host-invoked
passthroughs only: nothing triggers them from transcript text,
they invent no peer/project/flow id (every id is a host-supplied
parameter, None defaults stay Python-side), and the reflective
host file stays free of compile-time Chaquopy types so the
no-plugin build still compiles it. No new UI, no transport, no
pairing/network, no Python behaviour change, and no
single-grant revoke surface was added in this slice.

### 2. Gates preserved

Every downstream Python gate from slices 48-53 is unchanged:
fail-closed `no_shared_books` with no books installed, default
deny, `check_shared_project` records presence without granting,
`approve_shared_project` alone grants nothing, sync still
requires `can_collaborate(write)`, revoke/expiry close future
collaboration, `persist_shared_books()` still runs after every
mutation, and explicit blank/wrong flow ids stay fail-closed
while the None default resolves the latest active flow. A host
failure (module absent, null/non-dict result, Python exception)
returns an `ok=false` SharedProjectReply and never throws into
the host session, mirroring each transport's existing failure
handling. The frozen three-key wire dict (`spoken`, `status`,
`pending_token`) is unchanged - lifecycle replies are a separate
host surface. The legacy `SqliteLongTermMemory` remains the
persistence/context authority. No transport: no sockets, pairing
or sync-over-network entered any module; the model still cannot
reach the books.

### 3. Residuals carried unchanged

- Tier names are labels, not weights (slice 49), unchanged.
- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) still have no
  tool mapping/policy pathway; the manifest gate keeps them
  denied by default (slice 50), unchanged.
- Peer-owned sync entries remain in the scoped store after
  revoke until their owner forgets them (slice-49 residual),
  while the ledger revoke closes future collaboration.
- Snapshot timestamps are still the books' existing monotonic
  clocks, not wall-clock promises across reboots (slice 52).
- Lifecycle calls are host-side book calls only; there is still
  no pairing/transport, and transcript text alone starts nothing.
- Android/device runtime still NOT PROVEN: no Pixel install,
  screenshot or log exists in this slice. Slice-44 STL/ABI caveat
  unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
  collisions, 94/94 LOAD >= 0x4000 in the slice-47 merged proof).
- Real Jumi^2 weights chat-template re-proof still owed when
  weights exist; slot `filesDir/models/jumi-1.gguf` stays
  `loaded=False`.
- EN ASR still excluded (~339MB acceptance still needed).
- Pixel proof waits until Rizvi says the architecture has ended;
  no Pixel step is proposed or requested here.

Rankings/KEEP-PINs unchanged: llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains the
only reused Python library (llama.cpp vendored native runner as
wired; sherpa-onnx 2.0.4 ASR/KWS runtime; Chaquopy 16.1.0
infrastructure, 25 pip entries).
Guarded by `test_beast_slice54.py`. Not a device claim: no
Pixel install/screenshot/log exists; phone operation remains
unproven.

## Slice 55

Slice 55 (on top of slice 54,
see the slice-54 section above) adds the bridge single-grant
revoke surface slice 54 explicitly left out. Baseline
exact-CI-list before this slice: 616 passed / 59 files at
`ccc5f9a94d17063c4cd2be8c28757c2a838dc0f6`; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.

### 1. What was added (single-grant revoke)

One host-invoked bridge function, `revoke_shared_grant(grant_id,
by, flow_id)`, over the installed durable shared books (fresh
Orchestrator per call, exactly like slice 53), plus the typed
Kotlin parity wrapper `revokeSharedGrant` in both hosts
(`ChaquopyVoiceTransport` direct `mod.callAttr` and
`JumiRuntime.EmbeddedPythonTransport` reflective `callAttr`
invoke, each delegating by the quoted name
`revoke_shared_grant` once) returning the content-free
`SharedProjectReply`. Audit basis: ledger grant ids are
`grant-<seq>`, `NetworkPermissionLedger.revoke(grant_id, by)`
already revokes exactly one grant and only when `by` is its
grantor, and sync reads grants through
`can_collaborate(write)` - so the bridge adds no new authority:
the grant must be a project grant of the resolved/matched flow
with grantor and grantee as that flow's participants, and only
the grantor may revoke (default `by` is the configured owner,
so a peer-made grant needs the peer named explicitly).
Fail-closed reasons: `no_shared_books` with no books installed,
`grant_id_required` for a blank/non-string id, `unknown_grant`,
`foreign_grant` for a non-project, wrong-project or
non-participant grant, `revoke_denied` for a wrong actor or an
already-revoked grant, and `no_active_flow` for an explicit
blank/wrong flow id. A successful revoke marks that one grant
revoked in the ledger, closes the write path for it, leaves
every other grant and the flow state untouched, and is flushed
with `persist_shared_books()`; the flow-level
`revoke_shared_project` is unchanged. Returns are content-free
(ok/reason/ids/state/grant_present only - never synced entry
text), never reached from transcript/handle() text, no new
UI, no transport/network/pairing, stdlib/existing patterns
only, no new dependency.

### 2. Gates preserved

Fail-closed `no_shared_books`, default deny, check records
presence without granting, approve alone grants nothing, sync
still requires `can_collaborate(write)` (a read-only grant
still opens nothing, and a revoked write grant closes sync
again, persisted across a bridge reopen), revoke/expiry close
future collaboration, and explicit blank/wrong ids stay
fail-closed. The frozen three-key wire dict (`spoken`,
`status`, `pending_token`) is unchanged - lifecycle replies
are a separate host surface. The legacy
`SqliteLongTermMemory` remains the persistence/context
authority. No transport: no sockets, pairing or
sync-over-network entered any module; the model still cannot
reach the books.

### 3. Residuals carried unchanged

- Tier names are labels, not weights (slice 49), unchanged.
- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) still have no
  tool mapping/policy pathway; the manifest gate keeps them
  denied by default (slice 50), unchanged.
- Peer-owned sync entries remain in the scoped store after
  revoke until their owner forgets them (slice-49 residual),
  while the ledger revoke closes future collaboration.
- Snapshot timestamps are still the books' existing monotonic
  clocks, not wall-clock promises across reboots (slice 52).
- Lifecycle calls are host-side book calls only; there is still
  no pairing/transport, and transcript text alone starts or
  revokes nothing.
- Android/device runtime still NOT PROVEN: no Pixel install,
  screenshot or log exists in this slice. Slice-44 STL/ABI caveat
  unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak, zero API
  collisions, 94/94 LOAD >= 0x4000 in the slice-47 merged proof).
- Real Jumi^2 weights chat-template re-proof still owed when
  weights exist; slot `filesDir/models/jumi-1.gguf` stays
  `loaded=False`.
- EN ASR still excluded (~339MB acceptance still needed).
- Pixel proof waits until Rizvi says the architecture has ended;
  no Pixel step is proposed or requested here.

Rankings/KEEP-PINs unchanged: llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains the
only reused Python library (llama.cpp vendored native runner as
wired; sherpa-onnx 2.0.4 ASR/KWS runtime; Chaquopy 16.1.0
infrastructure, 25 pip entries).
Guarded by `test_beast_slice55.py`. Not a device claim: no
Pixel install/screenshot/log exists; phone operation remains
unproven.

## Slice 56

Slice 56 (on top of slice 55,
see the slice-55 section above) adds the owner-forget bridge
surface for peer-owned sync entries. Baseline
exact-CI-list before this slice: 629 passed / 60 files at
`8300d46cd3b5fd2c7b0909129034339578ce3d9c`; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.

### 1. What was added (owner-forget)

One host-invoked bridge function,
`forget_shared_project_entry(entry_id, by, flow_id)`, over the
installed durable shared books (fresh Orchestrator per call,
exactly like slice 53/55), plus the typed Kotlin parity wrapper
`forgetSharedProjectEntry` in both hosts
(`ChaquopyVoiceTransport` direct `mod.callAttr` and
`JumiRuntime.EmbeddedPythonTransport` reflective `callAttr`
invoke, each delegating by the quoted name
`forget_shared_project_entry` once) returning the content-free
`SharedProjectReply`. Audit basis:
`ScopedMemoryStore.forget(owner, entry_id)` deletes an entry
only for its recorded author, and `SharedProjectFlow` registers
every sync entry with its author in its entry book - so the
bridge adds no new store authority: it gates *who may ask*
(the configured owner, who must also be the flow's
`owner_jumi`; the peer themselves cannot use this surface) and
*which entry* (that flow's registered peer PROJECT sync entry,
re-checked against the stored entry's author/scope/project via
the new read-only `entry_by_id` lookup, and deleted through the
flow's `forget_peer_entry` which reuses the existing
author-keyed store `forget` primitive). `entry_by_id` changes
no visibility rule - `recall()` stays the visibility-checked
read. Fail-closed reasons: `no_shared_books` with no books
installed, `entry_id_required` for a blank/non-string/non-int
or non-positive id, `actor_required` for an explicit blank
actor, `unknown_entry`, `foreign_entry` for owner-authored
(including the shared-space entry), personal/shared/temporary,
other-project or unregistered entries, `forget_denied` for a
non-owner actor, and `no_active_flow` for an explicit
blank/wrong flow id. With no explicit flow id the entry's
registered flow is inferred from the entry book, so a terminal
(revoked) flow still resolves; forget is allowed in any flow
state, leaves grants, flow state and every other entry
untouched, removes the forgotten id from the flow's entry
lists, and is flushed with `persist_shared_books()`. Returns
are content-free (ok/reason/ids/state/grant_present/entry_id
only - never entry text), never reached from
transcript/handle() text, no new UI, no
transport/network/pairing, stdlib/existing patterns only, no
new dependency. Flow-level `revoke_shared_project` and
single-grant `revoke_shared_grant` are unchanged.

### 2. Gates preserved

Fail-closed `no_shared_books`, default deny, check records
presence without granting, approve alone grants nothing, sync
still requires `can_collaborate(write)`, revoke/expiry close
future collaboration, a peer-owned entry stays forgettable by
its author at the library level exactly as before, and
explicit blank/wrong ids stay fail-closed. The frozen
three-key wire dict (`spoken`, `status`, `pending_token`) is
unchanged - lifecycle replies are a separate host surface.
The legacy `SqliteLongTermMemory` remains the
persistence/context authority. No transport: no sockets,
pairing or sync-over-network entered any module; the model
still cannot reach the books.

### 3. Residuals carried unchanged

- Tier names are labels, not weights (slice 49), unchanged.
- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) still have no
  tool mapping/policy pathway; the manifest gate keeps them
  denied by default (slice 50), unchanged.
- Peer-owned sync entries remain in the scoped store after
  revoke until their author forgets them at the library level,
  or the flow owner forgets that one registered peer entry
  through this slice-56 surface; the ledger revoke still
  closes future collaboration.
- Snapshot timestamps are still the books' existing monotonic
  clocks, not wall-clock promises across reboots (slice 52).
- Lifecycle calls are host-side book calls only; there is still
  no pairing/transport, and transcript text alone starts,
  revokes or forgets nothing.
- Android/device runtime still NOT PROVEN: no Pixel install,
  screenshot or log exists in this slice. Slice-44 STL/ABI
  caveat unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak,
  zero API collisions, 94/94 LOAD >= 0x4000 in the slice-47
  merged proof).
- Real Jumi^2 weights chat-template re-proof still owed when
  weights exist; slot `filesDir/models/jumi-1.gguf` stays
  `loaded=False`.
- EN ASR still excluded (~339MB acceptance still needed).
- Pixel proof waits until Rizvi says the architecture has
  ended; no Pixel step is proposed or requested here.

Rankings/KEEP-PINs unchanged: llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN; LiteRT-LM
`61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains the
only reused Python library (llama.cpp vendored native runner
as wired; sherpa-onnx 2.0.4 ASR/KWS runtime; Chaquopy 16.1.0
infrastructure, 25 pip entries).
Guarded by `test_beast_slice56.py`. Not a device claim: no
Pixel install/screenshot/log exists; phone operation remains
unproven.

## Slice 57

Slice 57 (on top of slice 56,
see the slice-56 section above) adds the pairing/transport MVP
DESIGN only: audit and design, no network code, no new
dependency, no new UI, no runtime behaviour change. Baseline
exact-CI-list before this slice: 644 passed / 61 files at
`b8e0562c90279be5374e4d30bc05e0c547292676`; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.

### 1. What was added (pairing/transport MVP design, no code)

**Recommended MVP channel: manual QR/code handoff of signed
envelopes** - the user carries each envelope between the two
phones as a QR code (or, for a long sync entry, the same
envelope as copied/file text). One channel family, offline,
no server, no account. The rest of this section is the audit
basis, the channel evaluation, the design invariants, and the
execution-ready implementation plan for the next slice.

#### 1a. Audit basis: the shipped single-device lifecycle

- Scoped memory (slice 48, `memory.py`): entry fields
  `id`/`owner`/`text`/`source`/`seq`/`scope`/`project_id`/
  `shared_with`/`participants`/`expires_at`; scopes PERSONAL
  (owner-only), PROJECT (project + participants incl. owner),
  SHARED (explicit grantees), TEMPORARY (positive TTL,
  owner-only); slice-56 read-only `entry_by_id`; export keys
  `cap`/`next_id`/`seq`/`rows`/`audit`; the store itself is
  RAM (`has_disk_surface` False).
- Ledger (slice 48, `network.py`): resource kinds
  PROJECT/FILE/CALENDAR, actions read/write only; grant
  fields `grant_id`/`grantor`/`grantee`/`kind`/`resource_id`/
  `actions`/`created_at`/`expires_at`/`revoked`, ids
  `grant-<seq>`; single-grant revoke only
  by the grantor; ledger audit kinds `grant`, `revoke`,
  `access_allowed`, `access_denied`, `project_invite`,
  `project_approve`, `project_decline`, `project_revoke`;
  flow-level `revoke_project` revokes only the caller's own
  project grants (peer-made grants survive - slice-48
  semantics, transport must not silently widen it).
- Flow (slice 49, `network_flow.py`): states `invited`,
  `permission_checked`, `approved`, `shared_space_created`,
  `synced`, plus terminal `declined`/`expired`/`revoked`;
  run fields `flow_id`/`project_id`/`owner_jumi`/
  `peer_jumi`/`state`/`created_at`/`expires_at`/
  `updated_at`/`grant_present`/`space_entry_id`/
  `entry_ids`; methods `start` -> `check_permission` ->
  `approve`/`decline` -> `create_shared_space` -> `sync`,
  plus `revoke` and slice-56 `forget_peer_entry`; flow audit
  kinds `invite_sent`, `permission_checked`, `approved`,
  `declined`, `shared_space_created`,
  `create_space_failed`, `synced`, `sync_denied`,
  `sync_failed`, `revoked`, `expired`,
  `peer_entry_forgotten`; scoped-store audit kinds
  `remember`, `forget`, `revoke_access`;
  `has_transport_surface` False, ledger
  `has_network_surface` False.
- Durable books (slice 52, `shared_books.py`):
  SNAPSHOT_VERSION=1, top-level keys `version`,
  `scoped_memory`, `network_ledger`, `shared_project_flow`;
  one-row SQLite table `shared_books(id=1)` in a
  host-supplied path only; `:memory:` has
  `has_disk_surface` False; all book timestamps are
  monotonic clocks, not wall-clock across reboots.
- Bridge/orchestrator/Kotlin (slices 51-56): installed-book
  host functions `start_shared_project`,
  `check_shared_project`, `approve_shared_project`,
  `create_shared_space`, `grant_shared_project`,
  `sync_shared_project`, `revoke_shared_project`,
  `revoke_shared_grant`, `forget_shared_project_entry`,
  `shared_project_status` - fresh Orchestrator per call,
  content-free `_shared_result` returns, never reached from
  transcript/`handle()` text; flow-id resolution explicit >
  instance > latest active; `_OWNER` is one configured local
  string (default `local`); both Kotlin hosts expose typed
  wrappers delegating by quoted Python name once via
  `sharedCall`, returning `SharedProjectReply`; the frozen
  three-key wire dict (`spoken`, `status`, `pending_token`)
  is unchanged. Manifest permissions today: RECORD_AUDIO,
  FOREGROUND_SERVICE, FOREGROUND_SERVICE_MICROPHONE,
  POST_NOTIFICATIONS, MANAGE_VOICE_KEYPHRASES - no INTERNET,
  no CAMERA, no NEARBY_WIFI_DEVICES, no BLUETOOTH, no
  location permission.

#### 1b. Single-device/host assumptions the design must remove

1. Jumi ids are plain host-supplied strings with no identity
   verification: any caller can name any peer today.
2. Both participants' books live in one process/store; owner
   and peer are just ids in one ledger and one scoped store.
3. `flow_id`, `grant-<seq>` and entry ids are local
   sequential plain values, unique only inside one book set.
4. `_OWNER` is a single configured string; there is no
   per-device identity key and nothing proves a message came
   from the named peer.
5. Sync writes directly into the local scoped store: no
   message envelope, nonce, signature, sequence, replay or
   ordering protection exists.
6. TTL/expiry use `time.monotonic`, so expiry cannot be
   compared across two devices or across reboots.
7. Latest-active flow resolution assumes one host book.
8. The snapshot is one host-chosen SQLite path; nothing in
   it binds a book set to a physical device identity.
9. No transport surface exists anywhere
   (`has_transport_surface` False); `handle()` stays
   check-only and invents no peer/project from speech.

#### 1c. Candidate MVP channels, evaluated

| Channel | Offline | Permissions | Fit with shipped invariants | Cost/complexity |
|---|---|---|---|---|
| Manual QR/code handoff of signed envelopes (chosen) | Yes | None to display/copy text; CAMERA only if a later UI scans QR (deferred decision) | Both-sides approval is natural (scan/import is an explicit act); envelopes carry only PROJECT-scope bodies; replay/TTL checks are pure library logic, unit-testable in CI with two book sets | No server, no account; manual multi-step UX; long sync text travels as the same envelope in file/copied text |
| Same-LAN discovery + TCP sockets | Yes, same network | INTERNET (sockets), NSD/multicast and on Android 13+ NEARBY_WIFI_DEVICES decisions | Automatic connect fights the explicit-approval posture; discovery broadcasts presence; socket lifecycle + pairing crypto still needed on top | Medium-high: discovery, addressing, reconnect, device testing |
| Cloud/WebSocket relay | No | INTERNET, account/server trust | A relay sees metadata and, unless end-to-end encrypted with the pairing secret, sync text; breaks local-first/offline MVP rule | Server cost forever (conflicts with core-free local-first), account system, abuse surface |

Deferred deliberately: same-LAN auto-discovery/sockets,
cloud relay, QR scanning UI and its CAMERA permission, and
the peer-side bridge forget surface (non-transport symmetry
question from slice 56). None of these is needed to prove
two-Jumi collaboration logic.

#### 1d. Design invariants (binding on the implementation slice)

1. Default deny. Pairing requires explicit user approval on
   BOTH sides before any pairing exists; pairing establishes
   identity + permission scope only. Approval alone grants
   nothing: project/file/calendar grants stay separate
   ledger grants, sync still requires
   `can_collaborate(write)` on the receiving books too.
2. Pairing handshake (three envelopes, each side's human
   approves locally): `pair_invite` (initiator jumi id,
   nonce A, pairing id, expiry), `pair_accept` (responder
   jumi id, nonce B, echo of pairing id), `pair_confirm`
   (initiator confirms). The pairing secret is
   SHA-256(nonce A + nonce B + both jumi ids + pairing id);
   audits store only a SHA-256 fingerprint prefix - never a
   nonce, secret or body. A declined/expired/unknown pairing
   fails closed everywhere.
3. Every later message is one signed envelope: canonical
   JSON fields `v`, `msg_id`, `pairing_id`, `seq` (per-sender
   monotonic), `kind`, `sender_jumi`, `recipient_jumi`,
   `project_id`, `flow_id_hint`, `issued_at_epoch`,
   `expires_at_epoch`, `body`, `sig`. `sig` is HMAC-SHA256
   (stdlib `hmac`/`hashlib`, verified with
   `hmac.compare_digest`) over the canonical JSON without
   `sig`. Envelope expiry is host-supplied epoch seconds
   (existing monotonic flow TTLs stay local and untouched);
   expired, tampered, wrong-pairing, wrong-recipient or
   replayed (`msg_id` seen, or `seq` not exactly next)
   envelopes are rejected content-free. Out-of-order in the
   manual channel is fail-closed (`out_of_order`): the
   sender re-presents envelopes in order - no buffering
   state to abuse.
4. Kinds map onto shipped operations, and the receiver
   re-checks locally - importing an envelope never skips a
   gate: `invite` (receiver creates its mirror pending
   project + INVITED run), `check`/`check_result`
   (presence only, grants nothing), `approve`/`decline`
   (peer decision mirrored through the same state checks),
   `create` (owner space notice mirrored), `grant` (mirror
   grant row imported, PROJECT kind + flow participants
   only), `sync` (PROJECT-scope entry written only when the
   receiver's own `can_collaborate(write)` passes),
   `revoke` (flow terminal on the receiver), `revoke_grant`
   (that one mirror grant revoked, grantor-checked),
   `forget` (registered mirror entry removed).
5. Transport carries only those kinds for PROJECT-scope
   entries. Personal/Shared/Temporary memory and private
   data never traverse: the envelope maker refuses any
   scope other than the fixed create-notice and PROJECT
   sync text, and the importer re-checks the stored entry's
   author/scope/project before any delete. Every message
   and flow action is audited content-free (ids, kinds,
   state, counts - never entry text, nonces or secrets).
6. Each device keeps its own local `flow_id` and entry ids;
   envelopes resolve the local run by (pairing, project,
   owner, peer), using `flow_id_hint` only as a hint.
   Revoke/expiry/single-grant revoke/owner-forget semantics
   propagate as envelopes and close sync on the peer;
   a peer-made grant surviving a local `revoke_project`
   (slice-48 semantics) is mirrored honestly, not widened.

#### 1e. Execution-ready plan for slice 58 (next portion, not started here)

1. NEW `jumi_runtime/pairing.py` (stdlib only): `PairingBook`
   (pairing id, local/peer jumi ids, secret fingerprint,
   state pending/paired/declined/expired/revoked, epoch
   expiry, per-sender next-seq, seen `msg_id` cap) and
   envelope make/parse/verify (canonical JSON, HMAC-SHA256,
   `hmac.compare_digest`, epoch expiry, replay/sequence
   checks). Content-free audit, strict fail-closed import.
2. `network.py`: `import_grant` for mirror grants -
   PROJECT kind only, grantor/grantee must be the flow
   participants, pairing binding checked by the caller,
   content-free `grant_imported` audit; all shipped ledger
   semantics otherwise unchanged.
3. `network_flow.py`: receiver methods `receive_invite`,
   `receive_approve`, `receive_decline`,
   `receive_create_space`, `receive_grant`,
   `receive_sync`, `receive_revoke`,
   `receive_revoke_grant`, `receive_forget` - each
   re-runs the shipped state/participant/`can_collaborate`
   checks on local books and records content-free audit
   kinds; no existing method's semantics change.
4. `shared_books.py`: snapshot v2 adds the pairing book;
   the loader still reads snapshot v1 (empty pairing book);
   malformed v2 fails closed exactly like v1.
5. `orchestrator.py`: pairing/envelope delegation
   (create/accept/confirm pairing; make invite/check/
   approve/create/grant/sync/revoke/revoke_grant/forget
   envelopes; import envelope by kind). With no pairing
   book configured every import fails closed
   (`no_pairing_book`).
6. `android_bridge.py`: host-invoked
   `create_pairing_invite`, `accept_pairing_invite`,
   `confirm_pairing`, `export_shared_envelope`,
   `import_shared_envelope` over the installed books -
   fresh Orchestrator per call, persist only after a
   successful mutation, content-free returns (the envelope
   text itself is the host's payload for QR/file display;
   returns never echo secrets, nonces or entry text beyond
   ids), never reached from transcript/`handle()` text.
7. Kotlin: parity wrappers for the five new bridge
   functions in BOTH hosts returning `SharedProjectReply`
   (plus a `PairingReply` only if implementation proves it
   cleaner). Manifest unchanged in slice 58: no INTERNET;
   CAMERA is a later UI-slice decision, not smuggled in.
8. Tests required: two independent book sets A/B in one
   process passing envelope strings - full lifecycle
   (pair both approvals -> invite -> check -> approve ->
   create -> grant mirror -> sync both ways -> revoke
   closes peer sync), replay/tamper/expiry/wrong-pairing/
   out-of-order rejections, grant-less sync denied on the
   receiver, single-grant revoke and forget propagation,
   non-PROJECT scope refused at maker and importer, audits
   and returns free of entry text/secrets, persistence
   across reopen, v1-snapshot load, fail-closed with no
   pairing book. CI proof: targeted slice-58 tests plus
   the full exact-CI-list suite on the feature branch.
9. Rollback: the pairing book is additive (snapshot v2
   still loads v1 books; older code ignores pairs it
   cannot see because pairing functions fail closed
   without a configured book). Reverting the slice-58
   commit restores slice-57 behaviour exactly; no shipped
   gate depends on pairing existing.

**Verdict: READY** for the slice-58 implementation above,
on the same hard gates (stdlib only, no new dependency, no
permission change, no Pixel/device claim, main untouched).
No BLOCKED item: the manual channel needs no permission,
server or new library decision before implementation.

### 2. Gates preserved

This slice changes no runtime code, so every shipped gate
is preserved by construction: fail-closed `no_shared_books`
with no books installed, default deny, check records
presence without granting, approve alone grants nothing,
sync still requires `can_collaborate(write)`, revoke/
expiry close future collaboration, single-grant revoke
stays grantor-only, owner-forget stays registered-peer-
entry-only, explicit blank/wrong ids stay fail-closed, and
`handle()` stays check-only for shared-project routes.
The frozen three-key wire dict (`spoken`, `status`,
`pending_token`) is unchanged. The legacy
`SqliteLongTermMemory` remains the persistence/context
authority. No transport: no sockets, QR, pairing or
sync-over-network entered any module in this slice - the
design above is paper only, the model still cannot reach
the books, and the manifest still has no INTERNET or
CAMERA permission.

### 3. Residuals carried unchanged

- Tier names are labels, not weights (slice 49), unchanged.
- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) still
  have no tool mapping/policy pathway; the manifest gate
  keeps them denied by default (slice 50), unchanged.
- Peer-owned sync entries remain in the scoped store after
  revoke until their author forgets them at the library
  level, or the flow owner forgets that one registered
  peer entry through the slice-56 surface; the ledger
  revoke still closes future collaboration. Transport
  propagation of revoke/forget is designed above, not
  built in this slice.
- Snapshot timestamps are still the books' existing
  monotonic clocks, not wall-clock promises across
  reboots (slice 52). Cross-device envelope expiry is
  designed on host epoch seconds, untouched here.
- Lifecycle calls are host-side book calls only; there is
  still no pairing/transport, and transcript text alone
  starts, revokes or forgets nothing.
- Android/device runtime still NOT PROVEN: no Pixel
  install, screenshot or log exists in this slice.
  Slice-44 STL/ABI caveat unchanged (1533 strong incl.
  1103 STL/ABI, 1102 weak, zero API collisions, 94/94
  LOAD >= 0x4000 in the slice-47 merged proof).
- Real Jumi^2 weights chat-template re-proof still owed
  when weights exist; slot `filesDir/models/jumi-1.gguf`
  stays `loaded=False`.
- EN ASR still excluded (~339MB acceptance still needed).
- Pixel proof waits until Rizvi says the architecture has
  ended; no Pixel step is proposed or requested here.

Rankings/KEEP-PINs unchanged: llama.cpp
`261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN;
LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef`
KEEP-PIN; ORT GenAI
`13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains
the only reused Python library (llama.cpp vendored native
runner as wired; sherpa-onnx 2.0.4 ASR/KWS runtime;
Chaquopy 16.1.0 infrastructure, 25 pip entries).
Guarded by `test_beast_slice57.py`. Not a device claim: no
Pixel install/screenshot/log exists; phone operation
remains unproven.

## Slice 58

Slice 58 (on top of slice 57,
see the slice-57 section above) EXECUTES the signed-envelope
pairing/transport implementation recorded as the slice-57 plan:
**SIGNED-ENVELOPE-PAIRING** over the one approved channel,
manual QR/code handoff of signed envelopes (the same envelope
as file/copied text for long entries). No sockets, no LAN
discovery, no cloud relay, no manifest permission change, no
new dependency, no new UI and no transcript entry point.
Baseline exact-CI-list before this slice: 654 passed / 62 files
at `54697d0d1b24a4c1e5bdea4c39d82106a69b03bd`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.

### 1. What was added

- `pairing.py` (new, Jumi-owned, stdlib only): `PairingBook`
  with `begin_invite`/`accept_invite`/`confirm_local`/
  `mark_paired_by_confirm`/`decline_pairing`, envelope making
  (`make_handshake`/`make_confirm`/`make_envelope`,
  `envelope_to_text`/`parse_envelope`) and verification
  (`verify_signed_signature`/`verify_envelope`/
  `consume_envelope`). The pairing secret is derived from both
  nonces + both jumi ids + pairing id (HMAC-SHA256;
  verification with `hmac.compare_digest`); every envelope is
  one canonical JSON object with per-sender sequence, epoch
  expiry, replay and exact-next-sequence enforcement. Audits
  carry a fingerprint prefix only and stay content-free.
  `has_network_surface` is False.
- Flow receive surfaces (`network_flow.py`): `receive_invite`,
  `receive_check`, `receive_check_result`, `receive_approve`,
  `receive_decline`, `receive_create_space`, `receive_grant`,
  `receive_sync`, `receive_revoke`, `receive_revoke_grant`,
  `receive_forget` re-run every shipped single-device gate on
  the receiving books - importing an envelope never skips a
  gate, and only PROJECT-scope entries traverse. Ledger
  `import_grant` imports PROJECT-only mirror grants.
  `has_transport_surface` stays False.
- Snapshot v2: `SNAPSHOT_VERSION` is now 2 and the shared-book
  snapshot carries the pairing book; snapshot v2 still reads
  v1 (slice 52-57 shape) as an empty pairing book, malformed
  sub-books fail closed as `bad_shared_books_snapshot`, and
  the 3-tuple import/load APIs stay compatible. SQLite reopen
  through `load_with_pairing` carries pairing + flow + entries.
- Orchestrator surfaces (`create_pairing_invite`,
  `accept_pairing_invite`, `confirm_pairing`,
  `make_shared_envelope`, `import_shared_envelope`) fail
  closed with `no_pairing_book` when no pairing book is
  installed; bridge host functions (`create_pairing_invite`,
  `accept_pairing_invite`, `confirm_pairing`,
  `export_shared_envelope`, `import_shared_envelope`) return
  content-free replies (shared base keys plus pairing_id/
  kind/envelope only when set) and fail closed
  `no_pairing_book`/`no_shared_books`. Both Kotlin hosts add
  the five passthrough wrappers; `JumiCoreBridge` reply gains
  pairingId/kind/envelope fields. Host-invoked only: the
  frozen three-key transcript wire dict starts nothing, and
  `handle()` contains no pairing verb calls.
- Two-book simulation tests in `test_beast_slice58.py` play
  two devices through handshake, invite/check/approve/create,
  grants both ways, sync, revoke, revoke_grant and forget,
  plus replay/tamper/expiry/wrong-peer rejection. Slice-57's
  pairing.py-absence assertion was flipped honestly: the file
  now gets the same no-network token guard; guarding code
  itself is unchanged and no shipped guard was weakened.

### 2. Carried truths (unchanged)

- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) are denied
  by default with no tool mapping or policy pathway; no
  manifest permission was added.
- Tier names are labels, not weights; the real Jumi^2 slot
  `filesDir/models/jumi-1.gguf` stays `loaded=False`, no
  training, no weights download. EN ASR stays excluded
  (~339MB acceptance still needed).
- Android/device runtime still NOT PROVEN: slice-44 STL/ABI
  caveat unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak,
  zero API collisions). Snapshot timestamps remain monotonic
  clocks, not wall-clock promises across reboots.
- Rankings/KEEP-PINs unchanged: llama.cpp `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN;
  LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef` KEEP-PIN; ORT GenAI `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
  MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains
  the only reused Python library (sherpa-onnx 2.0.4 ASR/KWS
  runtime; Chaquopy 16.1.0 infrastructure). `THIRD_PARTY_NOTICES.md`
  byte-identical.
- Guarded by `test_beast_slice58.py`. Not a device claim: no
  Pixel install/screenshot/log exists; phone operation
  remains unproven, and no Pixel step is proposed or
  requested here.

## Slice 59

Slice 59 (on top of slice 58,
see the slice-58 section above) adds the minimal UI caller
surface only: **UI-CALLER-SURFACE** lets the existing app UI
invoke the already-built pairing/transport (signed-envelope
manual QR/code handoff, the same envelope as copied text) and
shared-project flow surfaces on both Kotlin hosts. Wiring
only - no new transport channel, no network code, no sockets,
no relay, no manifest permission change, no new dependency and
no Python behaviour change. Baseline exact-CI-list before this
slice: 672 passed / 63 files
at `97ab4d04af36b035e282fd74e0417a1007267f33`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.

### 1. What was added

- `SharedProjectsActivity` (new, Jumi-owned): programmatic
  screen in the MainActivity style with host-supplied text
  fields (peer, project, flow, grant, entry, kind, sync text and
  the handed-in envelope) and one button per already-built
  surface - start/check/approve/create/grant/sync/revoke/
  revoke-grant/forget/status plus createPairingInvite,
  acceptPairingInvite, confirmPairing, exportSharedEnvelope and
  importSharedEnvelope. `MainActivity` gains one button opening
  it (the notices-screen pattern); the activity is registered
  in the manifest with exported=false and opens no network
  surface.
- `JumiCoreBridge.SharedProjectTransport` (new interface):
  the 15 slice 53-58 wrappers declared once with their defaults;
  `ChaquopyVoiceTransport` and the reflective
  `EmbeddedPythonTransport` in `JumiRuntime` now implement it
  (override, defaults stripped from the implementations), so the
  UI caller reaches both hosts through `JumiRuntime.install`
  with parity and no compile-time runtime type. The python-side
  names (`create_pairing_invite`, `accept_pairing_invite`,
  `confirm_pairing`, `export_shared_envelope`,
  `import_shared_envelope`, `sync_shared_project`,
  `shared_project_status`) and the `sharedCall` mechanisms are
  unchanged.
- Caller behaviour is fail-closed by construction: blank fields
  pass null/blank and Python decides (`no_shared_books` /
  `no_pairing_book` / denied reasons pass through unchanged);
  with no embedded runtime the transport is null and the screen
  reports unavailable. Replies render content-free
  (ok/reason/flow/project/state/grant/entry/pairing/kind); the
  signed envelope is the one payload shown selectable for
  handoff (`reply.envelope`), never synced entry text. The
  frozen three-key transcript wire dict is unchanged and
  transcript text starts nothing: the caller is invoked from
  buttons only.
- Tests in `test_beast_slice59.py`: UI caller wiring on both
  hosts (interface parity, override wrappers, activity invokes
  every surface, MainActivity/manifest/strings entry points),
  fail-closed through the caller surface including the
  no-pairing-book case, a pairing handshake through the bridge
  surfaces the caller invokes, frozen-wire/model-slot/no-network
  guards, and audit/inventory/notices/CI guards. Honest
  maintenance: inventory scope-header assertions in earlier
  slice tests bumped (`54697d0` slice 57 to `97ab4d0` slice 58,
  `in slice 58 on` to `in slice 59 on`); no shipped guard was
  weakened and no implementation guard changed.

### 2. Carried truths (unchanged)

- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) are denied
  by default with no tool mapping or policy pathway; no
  manifest permission was added (no INTERNET, no CAMERA).
- Tier names are labels, not weights; the real Jumi^2 slot
  `filesDir/models/jumi-1.gguf` stays `loaded=False`, no
  training, no weights download. EN ASR stays excluded
  (~339MB acceptance still needed).
- Android/device runtime still NOT PROVEN: slice-44 STL/ABI
  caveat unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak,
  zero API collisions). Snapshot timestamps remain monotonic
  clocks, not wall-clock promises across reboots; snapshot v2
  still reads v1.
- Rankings/KEEP-PINs unchanged: llama.cpp
  `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN;
  LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef`
  KEEP-PIN; ORT GenAI
  `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
  MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains
  the only reused Python library (sherpa-onnx 2.0.4 ASR/KWS
  runtime; Chaquopy 16.1.0 infrastructure).
  `THIRD_PARTY_NOTICES.md` byte-identical.
- Guarded by `test_beast_slice59.py`. Not a device claim: no
  Pixel install/screenshot/log exists; phone operation
  remains unproven, and no Pixel step is proposed or
  requested here.

## Slice 60 - peer-side forget symmetry (PEER-FORGET-SYMMETRY)

On top of slice 59
`8e76c011db0dc27746823b15e842f326375b522f` (parent
`97ab4d04af36b035e282fd74e0417a1007267f33`), feat branch only;
main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
Baseline exact-CI-list before this slice: 682 passed / 64 files.
After this slice: 697 passed / 65 files.

### 1. What changed

- The forget path is now symmetric over the slice-58
  manual QR/code handoff - still the only channel,
  no sockets, no relay, no new manifest permission, no new
  dependency. Slice 56 built the local owner-forget, slice 57
  designed that peer entries remain until author/owner
  forget propagates, and slice 58 built the receiver half;
  slice 60 adds the sender half a peer author was missing.
- One host operation, `forget_and_export_shared_entry`
  (orchestrator `forget_and_export_shared_entry`, bridge
  `forget_and_export_shared_entry`, Kotlin
  `forgetAndExportSharedEntry` on both hosts through the
  slice-59 `SharedProjectTransport` seam, plus one
  SharedProjectsActivity button): as the configured owner a
  device forgets ONE registered PROJECT sync entry locally
  and returns the signed `forget` envelope for the peer in
  the same call - its own entry as author, or (as flow
  owner) one peer-authored entry. The envelope is signed
  first (the maker needs the stored entry), then the local
  entry is deleted through the flow's author/owner forget
  primitives; every denial before the delete touches nothing
  locally, and a signed-but-not-deleted outcome still
  persists the pairing sequence it consumed.
- Addressing is now honest on both sides: the envelope body
  always carries the AUTHOR-side entry id (the owner case
  translates the owner's local id through the sender's
  mirror map; per-book sequential ids are never trusted to
  coincide - the slice-58 owner case passed its local id,
  which only worked when the sequences happened to align),
  and the receiver resolves only through its mirror map -
  a remote id with no mirror row is `unknown_entry`, never
  a guessed local id. Forgotten ids leave the entry book,
  the run's entry list and the mirror map together on both
  sides.
- Fail-closed denials, all content-free: `forget_denied`
  (actor is not the configured owner / non-author),
  `foreign_entry` (space entry, other-project entry,
  unregistered entry, receiver-side non-author/non-owner),
  `bad_scope` (non-PROJECT entry), `unknown_entry`,
  `no_local_flow`, `entry_id_required`, `actor_required`,
  `no_shared_books`, `no_pairing_book`,
  `pairing_not_paired`, plus the slice-58 transport rules
  for replay (`replayed`, unconsumed) and duplicate forgets
  (fresh envelope, `unknown_entry`, consumed). Bridge
  denials ride the same content-free reply shape; the
  envelope is the one handoff payload.
- Slice-56 semantics kept, stated honestly: forget is
  allowed in any flow state. A revoked single grant or a
  revoked flow denies new sync, but forget cleanup still
  propagates - otherwise peer entries of a revoked peer
  would be stuck forever. Grants and flow state are
  untouched by a forget.
- Parity: the sixteenth `SharedProjectTransport` wrapper
  `forgetAndExportSharedEntry` (defaults declared once on
  the interface; both host implementations carry none),
  called by the Activity with the same blank-field
  fail-closed behaviour as every other button. Transcript
  text starts nothing: the frozen three-key wire dict is
  unchanged and `handle()` gained no new reachable surface.
- Honest maintenance (test-only): inventory scope-header
  assertions in the slice-50..59 tests minimally bumped
  (`97ab4d0` slice 58 -> `8e76c01` slice 59,
  `in slice 59 on 2026-12-14` -> `in slice 60 on
  2026-12-15`) for this header move. No shipped guard was
  weakened and no implementation guard changed beyond the
  slice-60 additions above. No other test-only fix was
  needed.

### 2. Carried truths (unchanged)

- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) are denied
  by default with no tool mapping or policy pathway; no
  manifest permission was added (no INTERNET, no CAMERA).
- Tier names are labels, not weights; the real Jumi^2 slot
  `filesDir/models/jumi-1.gguf` stays `loaded=False`, no
  training, no weights download. EN ASR stays excluded
  (~339MB acceptance still needed).
- Android/device runtime still NOT PROVEN: slice-44 STL/ABI
  caveat unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak,
  zero API collisions). Snapshot timestamps remain monotonic
  clocks, not wall-clock promises across reboots; snapshot v2
  still reads v1.
- Rankings/KEEP-PINs unchanged: llama.cpp
  `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN;
  LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef`
  KEEP-PIN; ORT GenAI
  `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
  MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains
  the only reused Python library (sherpa-onnx 2.0.4 ASR/KWS
  runtime; Chaquopy 16.1.0 infrastructure).
  `THIRD_PARTY_NOTICES.md` byte-identical.
- Guarded by `test_beast_slice60.py`. Not a device claim: no
  Pixel install/screenshot/log exists; phone operation
  remains unproven, and no Pixel step is proposed or
  requested here.
## Slice 61 - Midnight Ownership UI home (MIDNIGHT-OWNERSHIP-UI)

On top of slice 60
`29dbbb80352b362f9b448f374f13a6545ba5c87c` (parent
`8e76c011db0dc27746823b15e842f326375b522f`), feat branch only;
main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
Baseline exact-CI-list before this slice: 697 passed / 65 files.
After this slice: 710 passed / 66 files.

### 1. What changed

- Read-only audit first, screens found before any change:
  `MainActivity` (launcher settings/status screen with the
  transcript diagnostics below its controls), slice-59
  `SharedProjectsActivity`, slice-5 `ThirdPartyNoticesActivity`,
  `res/values/colors.xml` (only the old `#1F6FEB` primary),
  `themes.xml`, the single-vector `drawable/ic_launcher.xml`,
  and no Zozo or mascot assets anywhere in the repo. The
  brand-sheet attachment (Zozo Happy/Thinking/Cool/Working/
  Sleepy + Jumiqo J) was inspected as reference only: its
  purple/neon gradient was NOT copied as the app palette and
  the raster was not embedded, cropped or regenerated.
- Theme tokens are now single-source resources: Background
  `#0B1020`, Surface `#161B2E`, Primary `#0A84FF`, Accent
  `#38BDF8`, Success `#22C55E`, Warning `#F59E0B`, Danger
  `#EF4444`, Text `#F8FAFC` (plus muted text), mapped in
  `themes.xml` (windowBackground/textColorPrimary/colorSurface)
  and applied programmatically to Main, Shared Projects and
  Notices. 80% neutral / 15% blue / 5% accent; no
  purple-gradient/neon everywhere.
- Outcome-first home: `MainActivity` adds greeting, "What
  should we do today?", Today header+text, Projects and
  Jumi Network buttons (both opening the existing slice-59
  Shared Projects screen), a Memory refresh button, and
  Your Data / Permissions / Memory text blocks ABOVE the
  unchanged title, voice controls and transcript diagnostics.
  Today is an outcome line from the last turn (honest empty
  string when there is none) - conversation history is no
  longer the default view, and no files, shares or calendar
  items are fabricated.
- One host-only Python surface feeds it: `ui_home_status()`
  in `android_bridge.py`, a flat scalar dict built only from
  live `beast_status()` counts, the owner-scoped
  `LongTermMemory` recall (up to five newest own entries),
  `KNOWN_PERMISSIONS`/`SENSITIVE_PERMISSIONS` and the shipped
  `ToolPolicyTable`. Both Kotlin hosts implement the new
  `HomeStatusTransport.homeStatus()` seam returning the flat
  `UiHomeReply` (Chaquopy `callAttr` and reflective parity,
  no defaults on the implementations). Transcript text never
  reaches it; the frozen three-key wire dict is unchanged.
- Permission UX is honest derived text, not fake one-tap
  grants for personal scopes: known scopes print Read Only /
  Read & Write with "per-call gate, no stored expiry" (no
  expiry is invented), sensitive scopes print Denied -
  denied by default, no expiry, and `reminder_create` /
  `send_note` print Confirm required. Grant/revoke stays
  only through the existing slice-53..60 SharedProjects
  wrappers; approval alone still grants nothing.
- Your Data shows only real counts: stored-on-device basis
  (persistent vs this-session-only), personal memory entries,
  shared project entries, network grants and shared projects,
  plus "Cloud Usage: 0% (no INTERNET permission in this
  build)" - verifiable from this build's manifest, which
  carries no INTERNET permission. Copilot's example numbers
  (89 files etc.) were never hardcoded. Count and permission
  lines are content-free; memory lines show only the
  configured owner's own entries.
- Memory is view-only in this slice: owner-only count and
  recall lines. Edit/Delete/Export buttons are honestly
  deferred rather than shown dead - no host surface for them
  was added here. Jumi Network keeps the slice-59 screen
  (explicit participants and per-project grants through the
  existing wrappers, copied-text signed envelopes, no QR-scan
  invention, Private Notes/Personal Memory denied by default).
- Brand: the app-icon vector is now midnight `#0B1020`
  background, electric-blue `#0A84FF` J stroke and cyan
  `#38BDF8` connected nodes - the J + connected-node primary
  mark (no separate shield shape is drawn; privacy is carried
  by the denied-by-default surfaces above). Zozo remains
  SECONDARY and is honestly deferred: no Zozo assets exist in
  the repo to reuse, so no mascot imagery is claimed.
- Honest maintenance (test-only): inventory scope-header
  assertions in the slice-13..60 tests minimally bumped for
  this header move (slice 59 commit to slice 60 commit,
  slice-60 update wording to slice-61); the slice-59
  host-declaration assertion was likewise updated test-only
  (hosts now declare both `SharedProjectTransport` and
  `HomeStatusTransport`, so both are asserted instead of the
  old single-interface line). No shipped guard was
  weakened and no implementation guard changed beyond the
  slice-61 additions above.

### 2. Carried truths (unchanged)

- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) are denied
  by default with no tool mapping or policy pathway; no
  manifest permission was added (no INTERNET, no CAMERA).
- Tier names are labels, not weights; the real Jumi^2 slot
  `filesDir/models/jumi-1.gguf` stays `loaded=False`, no
  training, no weights download. EN ASR stays excluded
  (~339MB acceptance still needed).
- Android/device runtime still NOT PROVEN: slice-44 STL/ABI
  caveat unchanged (1533 strong incl. 1103 STL/ABI, 1102 weak,
  zero API collisions). Snapshot timestamps remain monotonic
  clocks, not wall-clock promises across reboots; snapshot v2
  still reads v1.
- Rankings/KEEP-PINs unchanged: llama.cpp
  `261cd49cda06bcecb74380acc9c6565a22fd0a79` KEEP-PIN;
  LiteRT-LM `61c2248d536c4f7519490df43dae367baf0c38ef`
  KEEP-PIN; ORT GenAI
  `13c2f68d48ef6df293a54e16dee0622545dbfdd5` KEEP-PIN;
  MediaPipe/sherpa-as-runner NO-GO. smolagents 1.23.0 remains
  the only reused Python library (sherpa-onnx 2.0.4 ASR/KWS
  runtime; Chaquopy 16.1.0 infrastructure).
  `THIRD_PARTY_NOTICES.md` byte-identical.
- Guarded by `test_beast_slice61.py`. Not a device claim: no
  Pixel install/screenshot/log exists; phone operation
  remains unproven, and no Pixel step is proposed or
  requested here.

## Slice 62 - Enforced Permission Gateway + isolated memory (PRIVACY-CONTROL-PLANE)

On top of slice 61
`e1e7f4e4ce5ac17e576f193ae2af2531fc890f26` (parent
`29dbbb80352b362f9b448f374f13a6545ba5c87c`), feat branch only;
main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
Baseline exact-CI-list before this slice: 710 passed / 66 files.
After this slice: 739 passed / 67 files.

### 1. What changed

- New `permission_gateway.py` (stdlib only, no new dependency):
  one enforced default-deny `PermissionGateway` every agent, tool
  and peer-Jumi action must pass at execution time, not only in
  UI. Resources: file, folder, memory, project, microphone,
  contacts, calendar. Capabilities: read, write, execute, share,
  delete. Subjects: local owner, a specific peer Jumi, a specific
  shared project (`local`/`peer`/`project`). Durations: once,
  session, timed (with TTL), persistent. Grant status is derived
  active/expired/revoked from the stored grant.
- Fail-closed rules: no matching active grant -> denied;
  unknown/malformed scopes deny and are audited as `""` with a
  reason code only, never the raw malformed value (the slice-48
  ledger `can_access` audit leak of the raw kind string is fixed
  the same way in `network.py`); microphone and contacts have no
  grant pathway at all (`no_grant_pathway`); peer/project subjects
  can never reach personal memory (`personal_memory_blocked`),
  at grant time and at check time; peer write/delete/share need
  a matching grant AND explicit confirmation at check time
  (`confirmation_required`); file/project/calendar checks for
  peer subjects also consult the live slice-48 ledger at
  execution time (`ledger_denied`), so a ledger revocation is
  immediate and grants are never cached as allows; revoking a
  gateway grant blocks the next check immediately (`revoked`);
  only the owner can grant or revoke; a gateway fault in a wired
  path fails closed as a denial. The local owner passes as
  `owner_local` and is still audited; approval alone still
  grants nothing.
- Local audit without private content: every grant/check/revoke
  decision records ids, enum scopes (or `""` when malformed) and
  a reason code only - no entry text, file content or private
  payload is written to the audit log or to exported gateway
  state. `permission_gateway_denied` denial wording was added
  to `execution.py` so a gateway denial reads as a plain refusal.
- Memory isolation enforced through the same gateway: the four
  scopes personal/project/shared/temporary stay separate stores;
  scoped recall groups and `entry_by_id` require a matching
  gateway decision for a non-owner requester, cross-project
  recall stays denied without a grant for that project, legacy
  `build_context` personal recall is gateway-checked, temporary
  entries expire by TTL and expiry purges the actual record,
  peer temporary writes are denied, and forget/delete removes
  the actual stored row (not a hide flag) after its gateway
  check. Personal memory never enters shared memory implicitly:
  shared writes accept only explicitly selected content through
  the flow surfaces below.
- Wiring (opt-in, host-supplied, so slices 1-61 behaviour is
  unchanged when no gateway is installed): `orchestrator.py`
  checks the gateway on claimed-tool execution and re-checks at
  confirm time, so a grant revoked after the proposal blocks
  confirmation; `memory.py` legacy/scoped recall, writes and
  forget pass the gateway when attached; `network_flow.py`
  sync, create-shared-space, receive and forget paths pass the
  gateway (`_gateway_checked` is set only by the trusted flow
  after its own actor-correct check); `android_bridge.py` gains
  host-invoked content-free surfaces `permission_gateway_status`,
  `grant_permission_gateway` and `revoke_permission_grant`
  (owner-only grant/revoke, no transcript-text trigger, frozen
  three-key wire dict unchanged). Kotlin parity for these new
  bridge surfaces is deferred with the frozen UI - no second
  host surface is claimed.
- Persistence: the gateway rides the shared-books snapshot as
  an optional `permission_gateway` section included only when a
  gateway is supplied (`import_shared_books_with_gateway` /
  `load_with_gateway`); snapshot stays v2 and v1 snapshots
  without the section still load readable; a malformed gateway
  section fails closed. The stored snapshot is plain JSON in a
  host-chosen SQLite file, so no encryption-at-rest is claimed:
  encryption at rest remains a remaining risk, not a shipped
  property. Audit/ledger/gateway state never mixes with durable
  memory entries (separate sections/books).
- Vertical proof (end-to-end test, in `test_beast_slice62.py`):
  owner grants a specific peer Jumi read-only access to one
  project file and one project-memory grant; the peer reads that
  file/scope only, other files and cross-project scopes deny,
  personal memory stays blocked (`personal_memory_blocked`, no
  sentinel content in recall, audit log or exported state);
  the owner revokes; the very next peer request fails with
  `revoked`; the local audit log shows the grant -> check ->
  revoke lifecycle. Restart proof rebuilds all books from the
  SQLite snapshot and the revoked/allowed state survives.

### 2. Carried truths (unchanged)

- UI polish stays frozen and Zozo stays deferred (no Zozo
  assets in repo); Allow once / session / timed / Deny / Revoke
  one-tap UI buttons are NOT added in this slice - the gateway
  surfaces above are host-invoked and content-free, and the
  existing SharedProjects wrappers remain the grant pathway.
  Memory inspect/edit/delete/export UI beyond the existing
  host surfaces is likewise not claimed.
- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) still denied
  by default with no tool mapping/policy pathway; no manifest
  permission was added (no INTERNET, no CAMERA), no sockets,
  relay or transport in `permission_gateway.py`.
- Tier names are labels, not weights; the real Jumi^2 slot
  `filesDir/models/jumi-1.gguf` stays `loaded=False`, no
  training, no weights download. EN ASR stays excluded
  (~339MB acceptance still needed).
- Android/device runtime still NOT PROVEN: slice-44 STL/ABI
  caveat unchanged. Snapshot timestamps remain monotonic
  clocks, not wall-clock promises across reboots; snapshot v2
  still reads v1. Not device-verified: no Pixel
  install/screenshot/log exists, and no Pixel step is proposed
  or requested here.
- `THIRD_PARTY_NOTICES.md` byte-identical. Guarded by
  `test_beast_slice62.py`. No new dependency, so no notice
  change.


## Slice 63 - always-on gateway + encryption seam + real permission/memory buttons (NON-PIXEL-COMPLETION)

On top of slice 62
`d7709f4d77c9bb7624d6ef405bcb9364aff1bb0c` (parent
`e1e7f4e4ce5ac17e576f193ae2af2531fc890f26`), feat branch only;
main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
Baseline exact-CI-list before this slice: 739 passed / 67 files.
Pixel test deferred by Rizvi order ("ata pore korbo") - NOT done,
NOT claimed; no device proof is offered for this slice.

### 1. What changed

- Always-on PermissionGateway wiring: `android_bridge.py` and
  `orchestrator.py` install a default-deny gateway by default in
  every shipped configuration. The single opt-out is the explicit
  `permission_gateway=False`, reported in the content-free status
  as `opt_out=True, installed=False`; `permission_gateway_grants()`
  lists grants as flat content-free rows (no memory/file content).
  `PermissionGateway.list_grants()` was added for that surface.
- Patch D (compatibility core, mirror mode): an auto-created
  orchestrator gateway and a bridge auto/restored/lazy gateway set
  `attach_to_books=False`. They are installed and reported, judge
  tool execution and confirm-time rechecks through the owner-local
  path, and mirror ledger grants for the UI - but they never attach
  into the scoped store or shared flow, so legacy ledger-only flows
  from slices 51-60 (peer sync/recall granted through the slice-48
  ledger alone) keep their shipped behaviour. A host-supplied or
  book-adopted attachable gateway still attaches and keeps full
  slice-62 enforcement (ledger write alone denied; gateway grant
  plus explicit confirmation required). This is why the 51 failures
  seen when Patch B/C first attached unconditionally are gone
  without weakening the supplied-gateway path.
- Bridge mirror + lazy ensure + owner bind: `_mirror_ledger_grants`
  ensures a memory/project gateway row for each active ledger
  PROJECT grant whose grantor is the gateway owner (capabilities =
  ledger actions, read inserted alongside write; tracked mirrors
  pruned when their ledger grant goes inactive). `_ensure_bridge_gateway`
  lazily creates the mirror-mode gateway only when books/ledger are
  installed (bare bridge stays installed=False).
  `_bind_gateway_owner` rebinds only an EMPTY gateway to the
  configured `_OWNER`, so hosts that set the owner after configure
  (slice-58 order) work, while restored grant-carrying state is
  never rewritten. Revoking a mirrored memory/project gateway grant
  cascades to the matching active ledger grants (grantee subject,
  grantor gateway owner, same project), so the next bridge sync is
  denied immediately - proven end-to-end in the slice-63 tests.
- Encryption-at-rest seam (CPython/CI only): `shared_books.py`
  encrypts the whole snapshot payload as an AES-256-GCM envelope
  under a host-held 32-byte key (raw/base64/hex key file, created
  0600 by the bridge loader), using `cryptography` 44.0.3
  (Apache-2.0 OR BSD-3-Clause as upstream states; lazy import only
  in `shared_books.py`, fail-closed `encryption_unavailable` /
  generic `bad_shared_books_snapshot`). Plain v1 and v2 payloads
  remain readable everywhere and migrate to encrypted on the next
  keyed save; wrong key, missing key, tampered or malformed
  envelopes fail closed with no partial import and no private
  content in errors. The package is pinned in CI only
  (`cryptography==44.0.3` in the python-test job) and is NOT in the
  APK pip closure. Boundary stated plainly: Chaquopy ships no
  Android wheel for `cryptography`, and both shipped Kotlin hosts
  pass NO key path today, so on device `snapshot_encrypted=False`
  and the snapshot stays plain JSON in the host SQLite file - the
  seam is ready for when a wheel lands, and no on-device encryption
  is claimed.
- Real permission/memory UI backing (functional wiring only; UI
  cosmetic polish remains frozen): both hosts
  (`ChaquopyVoiceTransport.kt`, reflective `JumiRuntime.kt`) implement
  `PermissionGatewayTransport` + `MemoryPanelTransport` over the
  same bridge names, and slice-61 `JumiCoreBridge` interfaces carry
  them. MainActivity permission buttons call the real surfaces:
  Allow once (`onAllowTemplate("once", null)`), Allow session,
  Allow timed 300s, Deny, Revoke first listed, Refresh. The template
  grant is disclosed in UI text: subject `peer-device`, kind peer,
  resource memory, capability read, scope project `home` only;
  personal memory stays always blocked for peers. Deny creates
  nothing (its handler calls no grant API; default-deny is already
  the state). Memory buttons Inspect / Delete-first / Export call
  owner-only bridge surfaces over the real legacy store
  (`memory_inspect` returns `id|source|text` lines for the
  configured owner only; `memory_export_text` returns the owner's
  own texts; `memory_forget` deletes one own entry by id, bad ids
  fail closed). No Memory edit button exists because the store has
  no edit API - no edit surface is faked in Python, Kotlin or
  strings.
- Test-only fixes (stated, no shipped guard weakened):
  `test_beast_slice57.py` and `test_beast_slice58.py` import-root
  allowlists now permit root `cryptography` only for
  `shared_books.py` (the slice-63 lazy import); every other new
  dependency root still fails those tests. `test_beast_slice61.py`
  MainActivity/strings forbidden tokens drop `memory_delete` /
  `memory_export` because those buttons are now real and backed;
  `memory_edit` (no API) and `"89"` (no fabricated counts) stay
  forbidden in MainActivity and in the bridge home-status segment.
  `test_beast_slice62.py` needed only the slice-63 status-key update
  (`opt_out` / `snapshot_encrypted` added to the exact key set).

### 2. Carried truths (unchanged)

- Sensitive permissions (`contacts.read`, `photos.read`,
  `location.precise`, `private_files.read/write`) still denied by
  default with no tool mapping/policy pathway; microphone/contacts
  still have no gateway grant pathway; no manifest permission added
  (no INTERNET, no CAMERA), no sockets, relay or transport.
- Tier names are labels, not weights; the real Jumi^2 slot
  `filesDir/models/jumi-1.gguf` stays `loaded=False`, no training,
  no weights download. EN ASR stays excluded (~339 MB acceptance
  still needed, not given by the Dec 15 order).
- Android/device runtime still NOT PROVEN: slice-44 STL/ABI caveat
  unchanged; CI compile green is not device proof. Snapshot v2
  still reads v1; snapshot clocks remain monotonic, not wall-clock
  promises. Pixel install/screenshot/log proof remains deferred to
  Rizvi's later step - no Pixel step is proposed or requested here.
- Zozo stays deferred (no approved original in-repo asset; no
  lookalike, no raster from the reference sheet). QR scan and
  LAN/cloud relay not built. Frozen three-key wire dict and
  MODEL_SLOT unchanged. `THIRD_PARTY_NOTICES.md` byte-identical -
  `cryptography` is not bundled in the APK, so no new bundled
  notice is owed; its license/attribution for the CI/CPython seam
  is recorded in the inventory. Guarded by
  `test_beast_slice63.py`.

## Slice 64

Slice 64 (2026-12-15) on top of slice 63 `347b80a572b14c2052c2c8fa2dd51f90f576e345` (parent `d7709f4d77c9bb7624d6ef405bcb9364aff1bb0c`; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched; baseline 751 passed / 68 files, CI run 49530239844
attempt 1 SUCCESS 4/4). Guarded by `test_beast_slice64.py`.

### 1. What was reused (all successful, production-proven, licensed)

- **pyca/cryptography 42.0.8** (Apache-2.0 OR BSD-3-Clause) via the
  Chaquopy Android cp311 wheel (direct URL, 1090096 bytes, sha256
  efca75f2ad2b0e29e2c6994316af98b59fc8f28161065e599a816678f061258e),
  plus **cffi 1.17.1** (MIT, 184596 bytes), **chaquopy-libffi 3.3**
  (MIT-style LICENSE in wheel; GPL build-tools file excluded, 35618
  bytes) and **pycparser 2.22** (BSD-3-Clause, PyPI wheel, 117552
  bytes) - the runtime closure cryptography needs on Android. This
  activates the shipped slice-63 AES-256-GCM seam on device:
  `snapshot_encrypted` becomes True when the wheel loads; the bridge
  probe `_aes_gcm_available()` degrades to plain honestly otherwise.
  ELF caveat measured: cryptography `_rust.so` LOAD align 0x1000
  (16KB-page claim does not extend; Pixel 6 4KB unaffected), cffi
  0x4000 and libffi 0x10000. CI CPython pin stays cryptography 44.0.3.
- **ZXing core 3.5.3** (Apache-2.0, Maven Central
  `com.google.zxing:core:3.5.3`, 607650-byte jar sha1
  ca1349214a356cd7958651b2d5a0e1f3811a9c4b) for QR encode/decode of
  pairing envelopes; Camera2 is platform API (no new camera library).
  Scan only fills the envelope field - gates still decide.
- **CPython stdlib http.server/http.client** (PSF-2.0) for the new
  `lan_pairing.py` LAN transport (POST /v1/invite, POST /v1/envelope,
  GET /v1/status on the local network). Deliberately no new HTTP
  server dependency: stdlib ThreadingHTTPServer is proven, and every
  request still flows through PairingBook + Permission Gateway
  re-checks downstream. Plain HTTP trusted-LAN only (HMAC integrity,
  no transport confidentiality) - stated, not hidden.

### 2. Blocked / not built (exact)

- Cloud relay NOT built: a relay needs account/server commitments
  beyond the local-first order in this slice; LAN + QR + manual
  handoff land instead. Reported as a decision/blocker, not claimed.
- English ASR stays gated: licensed-source sherpa-onnx whisper
  small.en fp32 tarball is 635693775 bytes compressed (distil
  453710017; tiny 118071777 / base 208576005 rejected on accuracy);
  the 358.1 MB int8 source still has no verifiable license at its
  exact origin. Bangla + wake-word untouched.
- Real Jumi^2 slot still empty, `loaded=False`: no weights fabricated
  or downloaded. Load path hardened opt-in (expected size/sha256/GGUF
  header) fail-closed; MODEL_SLOT `on_device_llm:jumi-1` and frozen
  three-key wire unchanged.

### 3. Carried truths (unchanged)

Gateway always-on by default with Patch D mirror, personal memory
blocked for peers over LAN/QR/manual alike, immediate revoke, audit
metadata-only, snapshot v2 still reads v1, sensitive permissions
denied by default. Android/device runtime still NOT PROVEN on Pixel
(deferred by Rizvi order; CI compile is not device proof). Zozo
deferred (no approved asset). `test_beast_slice64.py` inserted after
slice63 in the exact-CI list.

Test-only allowances in this slice (no shipped guard weakened): the
slice57/58/59/60/61 manifest guards now treat INTERNET (LAN) and CAMERA
(QR) as deliberate slice-64 permissions, and the slice57/58 stdlib
import guards also allow the android_bridge `cryptography` probe
import beside shared_books. One shipped one-line fix: bridge
`_lan_result` now defaults `reason` to `ok` when an ok LAN reply
carries no reason key (the /v1/status shape).

Current notices evidence after slice 64: `THIRD_PARTY_NOTICES.md` 324932 bytes,
sha256 `b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106`
(root == bundled asset). The same slice-64 test-only allowance pattern also
updates the slice48-56 manifest INTERNET guards, the slice9/11 pip-section
count (25 -> 29), the slice41-46 install counts/URL-pin lists (25 -> 29
gradle entries, five exact-URL pins), and narrows the slice28/29 bare
`1.17.1` token to `onnxruntime==1.17.1` (cffi 1.17.1 is a different,
legitimate dependency). No shipped guard was weakened by any of these.

## Slice 65

On top of slice 64 (`9e3e9b604c9dc2b3c48dd20468f4daaec801e3c4`, parent `b81a4d32bd183da43e7de357b9c1a2ed000d4df6`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079`
untouched). Baseline before this slice: 761 passed / 69 files.
No new bundled dependency: THIRD_PARTY_NOTICES.md unchanged
(324932 bytes, root == bundled asset).

Touch-feel pass only (UI polish unfrozen for touch by Rizvi's
order; no redesign, no new screens): new `TouchFeel.kt` applies
to both shipped Kotlin hosts - >=48dp targets, instant pressed
feedback with the state-list animator dropped (click delivery
untouched), smooth scrolling/over-scroll, haptics only when the
system animator scale is not 0 (reduced motion respected).
ThirdPartyNoticesActivity loads its bundled text off the UI
thread. Slice-63 real Permission/Memory buttons and the slice-61
outcome-first home order are unchanged; Midnight Ownership
tokens stay the single source.

Jumi Network flagship surface (outcome-first, Copilot direction):
SharedProjectsActivity now leads each reply with one plain-language
summary line, then the same content-free ids, plus a metadata-only
activity timeline. The bridge `shared_activity_timeline()` merges
the existing audit books (network ledger, shared flow, pairing
book, project/shared-scope memory only), whitelists id/state fields
(never entry text, envelopes, secrets or the pairing fingerprint),
excludes personal-scope events, fails closed on an explicit wrong
flow id, and caps at 40 rows newest-first. Both Kotlin hosts carry
the optional `timelineText` field with a default interface method;
LAN/QR/manual transport and every slice-62/63/64 gate underneath
are unchanged. The two-Jumi handshake/sync/revoke/personal-block
proof is kept end-to-end in tests (slice 64 LAN proof plus the
slice-65 timeline proof).

Honest residuals, unchanged and not claimed: English ASR gated
(sherpa small.en fp32 tarball 635693775 bytes compressed; int8
source license-unverified); Cloud relay NOT built (needs
account/server commitments outside local-first; exact deployment
blocker, no fake live relay); real Jumi^2 slot stays empty with
loaded=False (no fabricated weights); Zozo deferred (no approved
in-repo asset, no raster copy, no lookalike). test_beast_slice65.py
inserted after slice64 in the exact-CI list.

## Slice 66

On top of slice 65 (`9e48d29f8ffe1e6deec1946669bceb8117357ed1`, parent `9e3e9b604c9dc2b3c48dd20468f4daaec801e3c4`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline before this slice: 770 passed / 70 files.
No new bundled dependency: `THIRD_PARTY_NOTICES.md` is byte-identical
(324932 bytes, sha256 `b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106`, root == bundled asset).
This slice is first-party Kotlin/resources/tests/docs only.

Pure black, chat-first interface (Rizvi order, 15 Dec late): the
platform is pure black now. `colors.xml` carries background
`#FF000000`, surface `#FF111111`, raised surface `#FF1A1A1A`, border
`#33FFFFFF` (white alpha), user bubble `#FF262626`, primary/text
`#FFFFFFFF`, muted `#FFA3A3A3`, accent `#FFD4D4D4`; success, warning
and danger semantics are unchanged. The launcher icon is a white J
on black. No blue wash remains in the shipped Kotlin hosts or
resources. The MainActivity is now chat-first: a minimal header
with Jumi's own small dark J mark and "Local on this phone", one
scroll holding chat bubbles, four feature cards (Today,
Permissions, Memory, Jumi Network), then the unchanged slice-61/63
panel below, and a pinned pill composer with a round + button
(existing voice entry) plus a pill input and Send. Typed chat runs
through the real `JumiCoreBridge.handle(text, false)` seam;
`NeedsApproval` opens a Confirm/Deny card wired to
`bridge.confirm(token, false)` / `bridge.decline(token)` - no
Kotlin-side fake execution. Feature cards load the same real panel
state and Jumi Network opens the same SharedProjectsActivity.
SharedProjectsActivity fields/results/timeline use the raised
surface cards, and its section headers use `jumi_text`.
Reference interfaces were inspiration only: no Wabi/Grok/Muse
logos, assets, code or proprietary text were copied, and no
reference screenshot (including the media visible in it) was
embedded as an asset. TouchFeel is extended to the new dynamic
cards (approval card and whole screen root) in addition to the
existing panel.

Test-only allowance: `test_beast_slice61.py` token expectations
were updated from the rejected blue Midnight set to this slice's
instructed pure-black set, with an explanatory comment; its
addView-order and no-fake-count assertions were left unchanged and
the preserved panel satisfies them. The sliced61 frozen-wire guard
now scopes its `.handle(` ban to the one explicit slice-66 chat
send (SharedProjectsActivity still never calls handle).

Honest residuals, unchanged and not claimed: English ASR gated
(sherpa small.en fp32 tarball 635693775 bytes compressed; int8
source license-unverified); Cloud relay NOT built (LAN+QR+manual
only; distant invite code remains a pairing request only, no fake
live relay); real Jumi^2 slot stays empty with loaded=False (no
weights, training or download); Zozo deferred (no approved
in-repo asset, no raster copy, no lookalike). All slice-62-65
guards are unchanged: default-deny gateway always-on in shipped
config, peer personal-memory always denied, grant plus explicit
confirmation for peer write/delete/share, immediate revocation,
metadata-only audit/timeline, HMAC LAN integrity, QR via ZXing,
AES-GCM honest degradation, frozen three-key wire, MODEL_SLOT
`on_device_llm:jumi-1`, snapshot v2 still reads v1. Not a device claim:
this slice proves the interface wiring in tests and CI only.
`test_beast_slice66.py` is inserted after slice65 in the exact-CI list.

Logo refinement (same slice, Rizvi-selected): a tight crop of only
the right-side boxed winking Zozo from his owner-supplied brand
sheet (204x221, `drawable-nodpi/jumi_logo.png`, no sheet text, no
big left figure, no bottom pose row, no redrawn lookalike) ships
as the small UI logo/avatar in the MainActivity header (44dp,
"Jumi" text beside it) and at the top of SharedProjectsActivity
(56dp). Zozo deferred otherwise: no other Zozo asset, hero or
lookalike was added.

## Slice 67

On top of slice 66 (`e6f4b0210aef4596d23f79429218a203d62dc1ad`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline before this slice: 780 passed / 71 files.
No new bundled dependency: `THIRD_PARTY_NOTICES.md` is byte-identical
(324932 bytes, sha256 `b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106`, root == bundled asset).
This slice is first-party Kotlin/Python-template/resources/tests/docs only.

Working chat feel (Rizvi order, implemented not look-only): every
bubble carries its real local send time (HH:mm), an optional
reaction chip, a 48dp overflow button and long-press on the bubble;
the menu toggles/changes/removes reactions (same emoji removes),
sets a reply/quote chip above the composer, copies the bubble text
to the clipboard with brief feedback, and offers a two-step local
delete. A working bubble shows while typed chat or a
confirm/decline continuation is in flight on the real bridge and
is removed when the reply or approval card renders; auto-scroll
respects reduced motion. Jumi-initiated reactions are bounded and
deterministic: an Ok reply reacts on its own bubble and an approval
arrival reacts on the handled user bubble only; Refused,
Unavailable and the approval card body get none, and a user-chosen
reaction is never overwritten. Delete removes only the local chat
view on this phone (bubble, reaction, quote target and session
entry); it does not unsend a handled message, erase the audit log
or remove a peer copy, and it is blocked for the handled user
bubble while a permission decision is pending so an approval can
never be silently consumed, confirmed or denied. Pure black and
chat-first stay: witness tokens background `#FF000000` family from
slice 66 are unchanged and the composer, feature surfaces and
unchanged panel wiring below remain. Reference interfaces were
inspiration only - no copied logos, assets, code or proprietary
text; the supplied reference pics (A1648304, A1648305) were used as
behaviour patterns only and are not embedded in the repo.

Tone: a bounded casual layer (`tone.py`) now supplies short
declined / no-model / partial template lines in the existing
orchestrator/bridge reply templates, with light situational roast
in those casual lines only. Permission prompts, confirm/decline
cards and safety/error-first lines (locked, blocked, failure,
needs-confirmation, expired) stay plain, clear and unroasted.
This is template wording only and claims no personality for the
empty Jumi^2 slot.

Home section: an in-chat Home section sits at the top of the one
chat scroll (below the header, above the bubbles - no tab bar, no
separate Home screen, no Projects shell). It shows a local
time-of-day greeting, four real one-tap action cards over the
existing slice-61/63/66 surfaces (Today, Permissions, Memory,
Jumi Network), compact panels mirroring only values the existing
loaders supply, quick actions bound to the existing
allow/revoke/inspect/export functions (explicit permission
confirmation unchanged), and a hide/show toggle. Hide state is
session-view only; no persistence, sync or proactive suggestion
engine is faked.

Details surface: tapping the header/logo opens a details surface
over the same chat (back button / system back returns). It shows
the logo, the Jumi name, the real current month, grouped rows
(Goals and Widgets scroll to the same real Home panels/cards,
Chat theme reports the current Pure Black theme only, Chats lists
only this app's real surfaces), and Media | Files | Links segments
scanning only real bubbles in this session with honest empty
states. Not implemented, deliberately: chat search (no real
store backs it), a multi-chat list/store, fake media thumbnails,
fake colour themes, cross-device sync, forwarding to a peer Jumi,
editing or unsending handled messages, and pin-to-home. Pattern
sources for the functional behaviour only: hark.com/using-hark
(single chat core, working action cards, short-burst replies,
paced Today) with its cloud Handoff/computer, payments, account
connections, ambient live atmosphere, Projects tab and proactive
notification engine all omitted, plus the owner-supplied pics
A1648304/A1648305 patterns cited above. No Hark code, assets or
text entered the repo.

Logo fidelity: against the owner resend A1648195 (byte-identical
to A1633023) the slice-66 crop carried the neon box border/glow,
making Zozo look thin and hiding the hoodie dress. The slice-67
recrop sits just inside that border (176x194, 56902 bytes, sha256
`eb749efa26b22bd18e0de1d4951d791fd98a8b5795233e11d8378191d0e9cfcd`,
`jumi_logo.png`): both antenna balls unclipped, ears as drawn in
the sheet interior, wink/smile intact, and the dress visible in
this boxed crop - black hoodie shoulders with headphone rings -
now readable. No full body was invented beyond the box, no
lookalike was generated, and both hosts already render it
FIT_CENTER (44dp header, 56dp Shared Projects), so no scaling
change was needed. Zozo deferred beyond this logo crop.

Honest residuals, unchanged and not claimed: English ASR gated
(sherpa small.en fp32 tarball 635693775 bytes compressed; int8
source license-unverified); Cloud relay NOT built (LAN+QR+manual
only; distant invite code remains a pairing request only); real
Jumi^2 slot stays empty with loaded=False (no weights, training or
download); Zozo deferred beyond the logo crop (no rigged model or
lookalike). All slice-62-66 guards are unchanged: default-deny
gateway always-on in shipped config, peer personal-memory always
denied, explicit confirmation for destructive/external-sharing
actions, immediate revocation, metadata-only audit/timeline,
HMAC LAN integrity, QR via ZXing, frozen three-key wire,
MODEL_SLOT `on_device_llm:jumi-1`, snapshot v2 still reads v1,
exactly one bridge send seam in MainActivity, TouchFeel >=48dp
with reduced-motion respect on the new menus/cards. Not a device claim:
this slice proves wiring in tests and CI only.
`test_beast_slice67.py` is inserted after slice66 in the exact-CI list.

Addition 5 (owner order: pour Wabi's good *patterns* onto its
student Jumi) - bounded audit sweep inside this same slice.
Honest boundary: nothing here copies Wabi code, assets, names or
text, and no Wabi/cloud knowledge is transferred into Jumi^2 -
the model slot stays empty with loaded=False and MODEL_SLOT /
the frozen three-key wire are unchanged. Item-by-item audit of
the visible Wabi functional patterns:
- Already in Slice 67 scope (additions 1-4): single chat-first
  thread; in-chat Home section with action cards and panels;
  in-chat feature cards; details surface with Goals / Chat theme
  (Pure Black only) / Widgets rows; Media | Files | Links over
  real session entries; minimal header (logo + name);
  reactions including bounded assistant-initiated ones; reply /
  quote; copy; two-step local delete; HH:mm timestamps; working
  indicator; TouchFeel >=48dp with reduced-motion respect; pill
  composer with round + voice entry.
- Newly implemented now: local chat search in the details surface
  over this session's bubbles only (chatSessionEntries) - real
  case-insensitive filtering with HH:mm results, an honest
  type-to-search prompt and an honest no-matches state, targets
  covered by the whole-screen TouchFeel tree, and no effect on
  the approval/gateway path. The complete long-press menu
  (React / Reply / Copy / Delete) was verified already present
  from addition 1/3 and needed no change.
- Evaluated and omitted: a composer attach entry (MainActivity
  has no device picker or chat-media store wired to bubbles -
  only permission contracts there and QR scanning in Shared
  Projects - so a working attach would be a new subsystem, not
  faked here) and bubble pinning (no existing local pin store
  backs it; the reply/quote chip already references a bubble
  in-session, so no duplicate pin state was added).
- Omitted-unbacked (depend on Wabi cloud/account infrastructure
  rather than Jumi's local code): cloud/multi-device sync,
  shared multiplayer chats and calls, account connectors
  (mail/calendar/drive), payments/wallet, image/video
  generation, web research/browser/computer use, a multi-topic
  thread store, editing or forwarding an already-handled message
  as if unsent, and any proactive notification engine. Jumi's
  local/permission strengths from slices 62-66 remain the
  product identity.

## Slice 68

On top of slice 67 (`7765d50b85afaa15226ec61e6d2af94356df6db4`; main `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched). Baseline before this slice: 790 passed / 72 files.
No new bundled dependency: `THIRD_PARTY_NOTICES.md` is byte-identical
(324932 bytes, sha256 `b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106`, root == bundled asset).
This slice is first-party Kotlin/Python-template/resources/tests/docs only.

Trust-first UI pass (Rizvi review directive; current direction not
redesigned from scratch): semantic Midnight Ownership tokens are
locked - background `#FF050507`, surface `#FF111116`, raised
`#FF19191F`, border `#FF2A2A34`, purple `#8B5CF6` (brand/network),
cyan `#22D3EE` (active/local), green `#34D399` (safe/completed),
amber `#FBBF24` (needs attention), red `#FB7185` (denied/revoked),
white `#FFFFFFFF` primary only, text `#FFF8FAFC` / `#FFA7A7B3` /
`#737380`. Home is denser: the greeting is the time-of-day form plus
"Your Jumi is ready." with "Private. Local. Yours.", the first
shortcut row is Today / Privacy / Network and Memory sits in the
second row, over the same real panels and quick actions.

Signature moments, real values only: the header Privacy Pulse
(`● Local`) opens the live gateway status/grants text - no invented
counts and no network KB figure is shown. Permission prompts now
carry the exact action, resource, read/write scope, purpose (only
when the proposal supplies one) and duration, fetched through a
non-consuming peek; memory destination is its own "Save result to"
section reporting the proposal's own destination or "Not specified
by this action" (no fake selector). Buttons are scoped - Allow once,
Allow for session, Deny - and the session button appears only for a
genuinely mapped scope, creating a real owner-local session allow in
the gateway that `end_session()` expires and `revoke()` blocks;
DENY is never widened and unmapped tools never match. After a
verified success, a Permission Receipt card renders only from the
live invocation's own receipt (`Completed locally`, Used scope,
`Shared externally: Nothing` unless a share/sync tool ran), and
"View receipt" opens the metadata-only activity log.

Details hierarchy: Your Jumi (Identity & voice, Goals,
Personalization), Privacy & ownership (Permissions, Memory, Activity
log, Export my data, Delete my data behind an explicit confirmation
dialog), Jumi Network (Connected people, Shared projects, Active
access, Revoked access), Appearance (Theme, Widgets), then Chats and
Local activity - every row acts on an existing surface, nothing is a
fake settings page. Shared Projects gains the Jumi Network Access Ring list: live gateway grants, each with its own Revoke, and an
honest empty state.

Multi-agent correction recorded honestly: the owner ordered a
simple non-Zozo mascot family per specialist agent, user-selectable
mascot/name/tasks, in the architecture not UI-only. Audit blocker:
shipped specialist routing is label-only (`micro_agents.route` plus
the router labels over the one gated executor, observed through
shadow counters) - there is no roster store, no persisted per-agent
config and no per-agent execution path to assign tasks to, and
persistence is host-configured, so a genuine roster needs new
configure plumbing in both Kotlin hosts plus routing consultation
plus Kotlin selection UI. No selectable UI is faked in this slice;
the gated single-executor path is unchanged and no specialist
bypasses the permission gate.

Honest residuals, unchanged and not claimed: English ASR gated
(sherpa small.en fp32 tarball 635693775 bytes compressed); Cloud relay NOT built (LAN+QR+manual only); real Jumi^2 slot stays empty
with loaded=False; Zozo remains the main-Jumi companion only (header
small, big only for empty/onboarding, first-of-group in chat) and is
not used as a specialist-agent mark. All slice-62-67 guards are
unchanged: default-deny gateway always-on in shipped config, peer
personal-memory always denied, explicit confirmation for
destructive/external-sharing actions, immediate revocation,
metadata-only audit/timeline, exactly one bridge send seam in
MainActivity, TouchFeel >=48dp with reduced-motion respect. Not a device claim: this slice proves wiring in tests and CI only.
`test_beast_slice68.py` is inserted after slice67 in the exact-CI list.

Owner refinement folded in same slice (Wabi-like split, in Jumi
terms, no Wabi branding or cloud): session reuse now covers a
routine read already inside its exact granted scope only - the
gateway refuses any non-read session allow with
`consequential_prompt_required`, and write/share/delete/credential/
network-shaped scopes always prompt exactly once. Pending tokens
with an identical exact scope (resource, capability, resource_id,
memory_scope, project_id) are reported as one grouped count on the
single approval card (`group_count`, honest copy that approving one
does not approve the others); confirming a token still confirms
only that token, DENY is never widened, and expired/revoked/session-
ended scope prompts again. The session button in the card is shown
only for read capability. Neighbour guards slice 62-67 unchanged.

## Slice 72

Base `62aff318d0025c7e6fafe31477a9d3a5e32ae567` (Slice 71, parent
`a314fd26f870ee43684fe24ae1b1ebaf91a29369`), feat branch only; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched, 843 passed / 76 files
baseline. Owner motion preference recorded verbatim, not
expanded or guessed: "motion design thakbe gpy 6.3astra er moto" and
"tahole to valo repo lagbe jumir jonnnh". Accepted direction stands
(Midnight Ownership, Zozo companion, purple/cyan system); no redesign
from scratch and no decorative screens.

Motion repo audit (upstream GitHub/Maven evidence, 2026-12-16):
`airbnb/lottie-android` 6.6.7 - Apache-2.0, maintained (pushed
2026-02-15), AAR 427019 bytes; REJECTED for this slice: it renders
JSON asset animations, which is decorative playback with runtime
parse cost, while Jumi needs state/presentation transitions of
existing views. `facebook/rebound` - BSD-3-Clause per its LICENSE,
but archived with last push 2019-03-27; REJECTED: unmaintained.
`androidx.dynamicanimation` 1.0.0 (androidx/androidx) - Apache-2.0,
actively maintained, AAR only 32597 bytes and genuinely separable;
NOT ADOPTED: framework ViewPropertyAnimator already provides the
decelerating fade/settle shipped here at zero dependency and zero
APK-size cost, so adding the artifact would be cosmetic integration
with notices churn and no capability gain; revisit only if spring
physics is specifically wanted. `material-components` (already the
pinned 1.12.0 dependency, Apache-2.0, pushed 2026-12-14) - its motion
transitions are Fragment-oriented; Jumi is a single-Activity
classic-View host with custom pill backgrounds, so adopting them
would force a restructure; REJECTED for this slice, already in the
closure. No code, assets or artwork were copied from any candidate.

Shipped native motion (`MotionFeel.kt`, framework APIs only): chat
rows and Permission Receipt cards fade/settle in (180ms, at most 6dp
visual-only translation, always returning to exact rest), working
indicator, message menu, Home expansion and details panel fade in
(alpha only), reaction chips pop with a spoken "Reaction: ..." label,
and TouchFeel buttons get an instant 0.98 press scale returning to
rest on up/cancel. Reduced motion (system animator scale 0) disables
every animation and settles instantly; no looping animation exists.
Permission cards and the secure-entry sheet receive NO entrance
motion, so exact action/resource/scope/Deny stay instantly visible.
Token changes: none - the Slice 68 semantic tokens, radii and
spacing are untouched, and THIRD_PARTY_NOTICES.md is byte-identical
(324932 bytes, sha256
`b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106`).

Accessibility/320dp evidence produced here is source-contract level:
48dp targets preserved, weight-based shortcut/input rows with no
fixed width over 56dp, content descriptions on icon-only controls,
no text under 12sp. Before/after screenshots and rendered
small-device/screen-reader proof are still owed - no emulator or
device capture exists in this closure and none is claimed.
`test_beast_slice72.py` is inserted after slice71 in the exact-CI
list. Honest residuals unchanged: English ASR gated (635693775
bytes); Cloud relay NOT built (LAN+QR+manual only); Jumi^2 slot
loaded=False; peer E2E transport-only with local chat NOT E2E;
durable secrets refused no_secure_custody; Project/Shared import UI
omitted. Not a device claim: this slice proves wiring in tests and
CI only.

## Slice 73 — repo-grounded reuse inventory + OpenClaw/Hermes per-component audit (2026-12-16)

Base `a6845ad744806266dbc3233d5d6d106aaf7681b0` (Slice 72, parent
`62aff318d0025c7e6fafe31477a9d3a5e32ae567`), feat branch only; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched, 852 passed / 77 files
baseline. Owner orders answered here verbatim: "tumi nai na open source
theke amr ey jaygay kosto lagse", "but kno nao nai open claw Hermes ar
baki open source theke ata to kotha chilo neyear", "jumi hermes er moto
regular shikhbe daily shikhte thakbe hermes theke aro valo jinish nao
open ckaw thekeo valo jinsih nao jar jonnh famoous aro open source cide
theke nao", "ar onk gulo open source project ase oder theke nibe na?".
Scope of THIS slice is audit + inventory only: no Hermes learning loop,
no open-bot, no multi-agent roster ships here (queued next, in that
order). Nothing new is integrated; THIRD_PARTY_NOTICES.md stays
byte-identical (324932 bytes, sha256
`b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106`).

### 1. What is ACTUALLY in the repo at a6845ad (repo files only)

Installed/used code actually present:
- smolagents 1.23.0 (Apache-2.0): pinned `install("smolagents==1.23.0")`
  in app/build.gradle.kts (29-entry hand-listed --no-deps closure);
  used via jumi_runtime/smolagents_model.py, ToolCallingAgent ONLY
  (CodeAgent never constructed - hard rule in that file).
- Chaquopy Gradle plugin 16.1.0, CPython 3.11: gradle plugin pin +
  chaquopy defaultConfig version "3.11" in the same file.
- cryptography: Chaquopy Android wheel 42.0.8 by exact direct URL
  (+ cffi/chaquopy-libffi/pycparser closure, slice 64 comments with
  wheel sha256s in build.gradle.kts); CI CPython keeps 44.0.3
  (workflow pip line). Peer E2E (slice 69) uses this closure only.
- sherpa-onnx 2.0.4 (Apache-2.0): scripts/fetch_deps.sh pins
  SHERPA_VERSION="2.0.4" + exact SHERPA_SHA256, downloads the release
  AAR into app/libs (not tracked); gradle consumes
  implementation(files("libs/sherpa-onnx.aar")). Consumed ONNX Runtime
  1.28.2 (MIT upstream) is recorded in THIRD_PARTY_NOTICES.md.
- Android closure: androidx.core:core-ktx 1.13.1, appcompat 1.7.0,
  material 1.12.0, lifecycle-service 2.8.4, kotlinx-coroutines-android
  1.8.1, com.google.zxing:core 3.5.3 (QR pairing, slice 64) - all
  exact pins in build.gradle.kts dependencies.

Copied/adapted code with attribution:
- llama.cpp vendored subtree: 403 tracked files under
  app/src/main/cpp/third_party/llama.cpp at exact pin
  `261cd49cda06bcecb74380acc9c6565a22fd0a79` (MIT, Copyright (c)
  2023-2026 The ggml authors; vendored CMakeLists reports version
  base 1.1.1). Built arm64-v8a only via add_subdirectory in
  app/src/main/cpp/CMakeLists.txt (Route A, slice 44); the JNI bridge
  (jumi_llama_core/jumi_llama_jni) is Jumi-authored. Full MIT text in
  THIRD_PARTY_NOTICES.md Appendix 2 + LICENSE inside the subtree.
  The model slot stays loaded=False - vendored engine, no weights.
- License texts for the pip/platform closure are bundled in
  THIRD_PARTY_NOTICES.md + the APK asset copy (attribution without
  copying those projects' source into jumi_runtime).

Pattern-only reimplementations (no upstream code copied):
- Hermes procedural-skill record -> jumi_runtime/skills.py
  (declarative, already-allowlisted tools only, no dynamic load).
- OpenClaw session/event/plugin shape -> skill_manifest.py vocabulary;
  Jumi's own session/receipt machinery is independent code.
- LangGraph typed-state/checkpoint idea -> workflow.py +
  network_flow.py (headers state this explicitly).
- Goose tool/MCP shape: docs vocabulary only (ARCHITECTURE.md sec.5).

Still-owed / not found as code claims:
- Dec 14 stack claims reconciled against repo files: smolagents
  1.23.0 PROVEN (gradle pin + adapter); llama.cpp 261cd49c PROVEN
  (vendored pin in notices + subtree); sherpa-onnx 2.0.4 PROVEN
  (fetch_deps.sh pin); Chaquopy 16.1.0 PROVEN (gradle plugin).
- "hermes-2.5" in on_device_llm.py is a model-catalogue entry
  (params/footprint/quant) only - NOT Hermes Agent code; kept
  distinct from every Hermes verdict below.
- Open-bot (owner's GitHub pointer): still not identified/audited;
  grep finds no open-bot code in this repo. Queued exact audit.

### 2. Why earlier slices ended pattern-only (honest history)

The Dec 14 owner-pasted stack said in terms: do not copy OpenClaw,
Hermes or LangGraph code; take the concepts (smolagents brain +
Hermes memory + LangGraph flow + OpenClaw skills + llama.cpp/sherpa
runtimes). Slice 10 then audited exact commits and found the three
framework wholesales incompatible/pattern-only for recorded reasons
(gateway/daemon/terminal execution vs propose-only gate). Slices
12-14 did file-level Hermes approval/ and skills/ audits and again
rejected vendoring. After that, slices prioritised the privacy
control plane (default-deny gateway, isolated memory, revocation,
one shared-project proof) - importing a gateway/daemon agent loop
would have broken the very gates being proven. The admitted gap,
owned plainly: several later slices reimplemented patterns quickly
and kept deferring a component-wise integration attempt for the
small separable pieces (Hermes learning-mutation UX, OpenClaw
background-review flow). Slice 73 closes that audit gap below;
Slice 74 (next) implements the learning loop from these verdicts.
"Did not fit" was never a licence claim - licenses below are MIT/
Apache-2.0 throughout; the blockers are host/runtime/gate fit.

### 3. OpenClaw per-component audit (fresh upstream, 2026-12-16)

Canonical https://github.com/openclaw/openclaw @ main
`7a1a2a51b81401f59a5c612e04e4eca19551eec4` (2026-12-16T07:33:42Z),
MIT (LICENSE at pin: Copyright (c) 2026 OpenClaw Foundation).
Shape at pin: TypeScript-dominant (487MB language bytes), repo size
23,457,438 KB, tree truncated by API at 64,714 paths. README: "One
Gateway runs it", 20+ external channels, native apps per OS.
- Gateway + channels: REJECTED as code, pattern-only vocabulary.
  A long-lived gateway speaking to external messaging channels is
  a silent-network surface Jumi forbids; no channel code taken.
- Skills / skill-workshop + self-learning: PATTERN-ONLY (strong
  design input for Slice 74). Upstream docs/tools/self-learning.md
  at pin: background review saves lessons as learned skills, on by
  default, changes apply immediately, 30-day unused cleanup, skill
  diet. Verdict: the review-after-work loop is worth adapting as a
  pattern under Jumi approval rules; the TypeScript plugin code and
  auto-apply behaviour are rejected (Jumi Shared writes need exact
  approval; DENY must learn nothing).
- Active memory deep recall: PATTERN-ONLY. Upstream
  docs/concepts/active-memory/how-it-works.md at pin: a bounded
  sub-agent with only configured recall tools returns NONE when
  weak. Bounded-recall shape is a useful pattern; gateway-session
  coupled TS code is not separable into Chaquopy closure.
- Cron/automation: PATTERN-ONLY trigger vocabulary. Gateway cron
  assumes an always-on host process; Jumi must label its trigger
  honestly (session/idle), never fake a 24h background daemon.
- Security model: REJECTED. Upstream SECURITY.md at pin states a
  trusted-operator model where session ownership is not a security
  boundary. That conflicts directly with Jumi's per-resource
  default-deny grants and revocation; nothing taken.
- Wholesale: REJECTED (size + Node/TS core + daemon assumption),
  reaffirming slice 10 at a fresh pin.

### 4. Hermes Agent per-component audit (fresh upstream, 2026-12-16)

Canonical https://github.com/NousResearch/hermes-agent @ main
`b692dd169daf51821ea42d57d12e4f5aa5402f41` (2026-12-16T06:54:01Z),
MIT license-file text (Copyright (c) 2025 Nous Research) WITH the
Third-Party Credentials and Fork Notice appended - GitHub SPDX
reports NOASSERTION; any future vendoring must bundle the full file
and never reuse Nous OAuth client IDs. Shape at pin: Python 157MB /
TypeScript 66MB language bytes, repo size 1,804,116 KB.
- MemoryManager/providers (agent/memory_manager.py at pin fans
  hooks to providers, one external provider max): PATTERN-ONLY.
  Provider-interface idea noted; code is coupled to Hermes session
  rules/redaction/agent loop - not separable without its loop.
- Learning graph + mutations (agent/learning_mutations.py at pin:
  user-initiated edit/delete of learned skills + memories;
  MEMORY.md/USER.md cards with fingerprint node ids; deleting a
  skill archives it): STRONGEST PATTERN for Slice 74 - inspect/
  edit/delete learned items is exactly the UX Jumi needs. Code
  itself pattern-only: flat MEMORY.md/USER.md files conflict with
  Jumi's isolated Personal/Project/Shared/Temporary categories.
- Skills creation/refinement: PATTERN-ONLY, already adapted
  (slices 13-14: declarative record, no code load). Reaffirmed.
- Cron scheduler (cron/scheduler.py at pin: gateway tick every
  60s from a background thread, file lock under ~/.hermes/cron):
  REJECTED as code. It presumes an always-on gateway process;
  Jumi's Android closure has no such daemon claim. Design input
  only: honest end-of-session/idle consolidation labelling.
- Agent core / tool executor / gateway / terminal backends:
  REJECTED incompatible (reaffirms slice 10 at fresh pin): execution
  inside the model-driven loop breaks propose-only + allowlist.

### 5. Bounded wider OSS comparison (this slice only)

- langchain-ai/langgraph @ `e9711e6a0177877dde3ba2dfa08dbba69f678a7e`
  (2026-12-15), MIT, Python: PATTERN-ONLY already shipped
  (workflow.py). Integration REJECTED now: dependency tree vs
  Jumi's hand-listed --no-deps closure, and the typed-state need is
  already covered by Jumi code with tests.
- mem0ai/mem0 @ `0cb85aede67ed1f814ec3e243f6c02622c902208`
  (2026-12-16), Apache-2.0: REJECTED now. Production memory infra
  presumes external vector/store services; duplicates Jumi's
  isolated scopes; server-shaped fit on a phone closure.
- asg017/sqlite-vec @ `04d28bd21773981e2d266bbf6aa4efbd011eb4f6`,
  Apache-2.0, repo size 1,306 KB: ADAPTABLE-LATER, not integrated.
  A single-file SQLite vector extension is genuinely separable in
  shape, but Android loadable-extension proof inside the Chaquopy
  closure is owed and no retrieval feature needs it in this audit
  slice. Named blocker, revisit when memory search is scoped.
- ggml-org/llama.cpp + k2-fsa/sherpa-onnx + huggingface/smolagents:
  already in the closure (section 1) - not re-audited as candidates.

### 6. Integration verdict for Slice 73

NONE integrated. No component passed ALL gates simultaneously in
this slice (separable + licence-clean + tested in Jumi closure +
necessary now) without weakening the permission gate, the single
.handle( boundary, isolated memory, or local-first rules - so per
the strict rule this slice ships audit + provenance tests only,
with notices byte-identical. Slice 74 design inputs carried
forward: Hermes learning-mutation inspect/edit/delete pattern +
OpenClaw background-review loop pattern, reimplemented under
Jumi rules (isolated categories, separate Save-result-to, DENY
learns nothing, Shared needs grouped exact approval, metadata-only
audit, honest trigger). Residuals unchanged: EN ASR gated
635693775 bytes; cloud relay NOT built (LAN+QR+manual only);
Jumi^2 loaded=False; peer E2E transport-only, local chat NOT E2E;
durable secrets refused no_secure_custody; Project/Shared import
UI omitted; screenshots/rendered 320dp/device proof still owed.
Not a device claim.

## Slice 74 - Hermes-style learning loop, pattern-only adaptation

Baseline `55764ff0a78645e51ffeb354f17732f2c50d5a2b` (Slice 73, parent
`a6845ad744806266dbc3233d5d6d106aaf7681b0`); main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. Owner order
verbatim: "jumi hermes er moto regular shikhbe daily shikhte thakbe".
Owner motion words verbatim, carried unchanged (no motion pass in
this slice, Slice 72/73 native-MotionFeel verdict stands):
"valo motion graphics usr korio gpt level er".

What shipped: `daily_learning.py` (`DailyLearningService`), adapted
pattern-only from the Hermes learning-mutations inspect/edit/delete
journey and the OpenClaw self-learning review loop. No Hermes or
OpenClaw code is vendored, copied or imported (pattern-only; Slice
73 verdicts stand, auto-apply rejected); no new dependency and
THIRD_PARTY_NOTICES.md byte-identical.

Honest trigger: `session_time`. The Android closure has no
WorkManager/AlarmManager scheduler, so there is no end-of-day,
idle or charging background consolidation and no 24h claim; the
host calls consolidation during a session and results label it.

Learning rules: verified local completed activity only (task
outcomes, user corrections, confirmed preferences); unverified
teaches nothing; credential-like items never stored; explicit
separate "Save result to" destination (Personal/Project/Shared/
Temporary, isolated scopes, no undifferentiated pool, no silent
Shared); first use needs allow_once / allow_session / deny on a
preview, deny learns nothing and is never widened, session consent
is exact-destination only and revocable; deterministic idempotency
keys (re-runs store no duplicates, deleted items are not
resurrected in-session); inspect/edit/delete reuse the existing
scoped forget/clear/export surfaces; audit metadata-only (counts,
destination, outcome - never content or activity ids). Bridge/Kotlin
chat-turn wiring is NOT in this slice: the service is host-invoked
session-time API only, stated plainly. Residuals unchanged: EN ASR
gated 635693775 bytes; cloud relay NOT built (LAN+QR+manual only);
Jumi^2 loaded=False; peer E2E transport-only, local chat NOT E2E;
durable secrets refused no_secure_custody; Project/Shared import UI
omitted; screenshots/rendered 320dp/device proof still owed.
Not a device claim. Queued next: open-bot exact-repo audit +
multi-agent roster only if compatible.

## Slice 75 - open-bot exact-repo audit + multi-agent roster core (2026-12-16)

Starting point clean HEAD 5aa7602c58704d46a28e0c3c1caa8d225059ac57
(Slice 74), feat branch only, main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Owner orders:
build multi-agent and seat it in our architecture ("valo korr
amder architecture e boshaio"); take from open source ("open bot
namer akta github e ase oder theke pabe"); user himself chooses
mascot, agent name and tasks ("user k option dibe je kon mascot
selet korbe kon agent er nam ki ki kaj korbe o shob dibe");
architecture too, not UI/UX only ("ata just ui ux e dibe na
architecture eo dhukao jate real e kaj kore oke"); one simple
mascot family for all specialists, Grok-like only in simplicity
but NOT Zozo and no Grok name/logo/trademark/copy ("shob agent k
akta simple mascit tyoe kiau akta dao like grok bot er moto but
amder zozo na").

### Open-bot audit (upstream GitHub API inspected 2026-12-16)

Blocker first: the owner's "open bot" pointer names no owner/org,
and upstream search returns hundreds of exact-name repos, so NO
unique exact repo is identified. The identifiable leading
candidates were audited (URL, head, license, size/stack,
maintenance, phone-first fit, separability, runtime deps) and
NONE integrated:

- CopilotKit/OpenBot https://github.com/CopilotKit/OpenBot head
  159faa447fce9fb84ff295737c41990b9f2d2a43 MIT (license sha
  3b2206e4a39953e65bfde70f550573d343f5b510), 233683 KB,
  TypeScript/Rust/Python monorepo (Tauri desktop/app, mobile,
  many agent-* dirs, bun workspaces, docker-compose), pushed
  2026-12-16. REJECTED wholesale: server/desktop monorepo, no
  separable Chaquopy-phone component proven necessary now.
- openbot-hub/openbot https://github.com/openbot-hub/openbot head
  84963817cb7966794f3bb4801d80ba344b4c5395, license NOASSERTION
  Other (not clean MIT), 508836 KB TypeScript desktop workspace,
  pushed 2026-12-16. REJECTED: unclear license text plus huge
  desktop stack.
- openbotx/openbotx https://github.com/openbotx/openbotx head
  0aa69d58269095cd69a3bec3081d80890ab8197d MIT, 897 KB Python but a
  FastAPI/uvicorn/litellm/python-telegram-bot/Vue web-panel server
  platform (docker/heroku/render configs), pushed 2026-03-03.
  REJECTED wholesale: cloud/server runtime deps conflict with
  local-first phone closure; no separable necessary component.
- regnull/openbot https://github.com/regnull/openbot head
  c1743763394000afcaa43303fd8fc38a89913ac7 MIT, 31585 KB
  Python+TypeScript backend/frontend/Electron/docker platform,
  pushed 2026-11-18. REJECTED wholesale (server platform).
- tiagovilasboas/openbot https://github.com/tiagovilasboas/openbot
  head 104848fe5965569fe995b48ecbdba0a4cf2a4dfa MIT, 4891 KB
  TypeScript Next/React/playwright-core web app; its own listing
  says keys stay on your own server. REJECTED: server-dependent
  web stack, not Android/Python separable.
- meetopenbot/openbot https://github.com/meetopenbot/openbot head
  276c20ee2f171ddeb0622d349e59d71a77f086ad MIT, 4181 KB TypeScript
  "OS for Agents". REJECTED for this slice: no Android/phone-first
  separable component evidenced.

Integration rule held: code is integrated ONLY if separable +
license-compatible + tested in closure + necessary now without
weakening the permission gate / one .handle( / isolated memory /
local-first. No candidate passed, so THIRD_PARTY_NOTICES.md stays
byte-identical (324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106)
and NONE integrated is the honest verdict, recorded with the
ambiguity blocker above rather than a guessed repo.

### OpenClaw separable re-check (against Slice 73 verdicts only)

Re-inspected 2026-12-16: openclaw/openclaw head now
ae4756cb0904876734ed58011aa81b311c7e5c85, MIT text, size 23466942
KB (Node/TypeScript gateway monorepo, docker/fly/render configs).
Slice 73 verdicts stand unchanged: wholesale REJECTED; skills /
self-learning / active-memory / cron remain pattern-only
vocabulary (skills.py, Slice 74 learning). No new separable
phone-fit component was proven, so the Slice 75 OpenClaw verdict
is NONE integrated, no gate weakening. Hermes verdicts likewise
stand from Slices 73-74 (pattern-only, no code).

### Shipped: agent_roster.py multi-agent roster core (stdlib only)

Original stdlib module, no new dependency, no upstream code.
Persisted-by-host roster (export_state/import_state, validate-then-
swap) of user-chosen specialists: name, role
(voice/memory/file/photo/browser/chat), tasks from the fixed
per-role catalog, and ONE simple mascot family for all specialists
("sparklet": dot/ring/kite/wave text-labelled spark marks),
explicitly NOT Zozo and with zozo/grok mascot variants and names
rejected. Zozo remains the Jumi companion only. Safe defaults:
roster starts empty, new agents start disabled, enabling needs
explicit owner confirmation; disabled/unassigned specialists and
unassigned tasks never run. Accessible labels are text
(mascot + name + role + enabled/disabled word), never colour-only;
TOUCH_TARGET_DP = 48 is recorded for any future UI (no UI ships
here).

Gate honesty: main Jumi is the sole planning/permission gate.
request_execution preflights the existing PermissionGateway as the
local owner (fail-closed: no gateway = no_gateway, gateway fault =
gateway_error, microphone/contacts = no_grant_pathway) and only
then hands a descriptor to a host-supplied executor, which is main
Jumi's execution path. Specialists are role labels over the ONE
gated executor: per-agent independent execution is NOT backed and
never claimed, and with no executor wired the honest result is
executor_unavailable (nothing runs). Slot routing reuses the
existing micro-agent keyword hint. Audit is metadata-only
(action/outcome/reason/role), never names or user text.

Omitted, stated plainly: NO bridge/Kotlin chat wiring and NO UI
surface in this slice (host-invoked Python API only, same limit
class as Slice 74); no open-bot/Hermes/OpenClaw code integrated.
Motion carry-forward preserved verbatim from the owner: "valo
motion graphics usr korio gpt level er" and "motion design thakbe
gpy 6.3astra er moto" (the latter not guessed or expanded);
GPT-level means smooth premium quality only, lightweight native
MotionFeel unless a future licensed phone-fit audit proves
otherwise, reduced-motion gated, no motion on permission/secure
surfaces, Slice 72 lottie rejection stands. Slice 75 does not
expand into a motion pass.
Residuals unchanged: EN ASR gated 635693775 bytes; cloud relay NOT
built (LAN+QR+manual only); Jumi^2 loaded=False; peer E2E
transport-only with local chat NOT E2E; durable secrets refused
no_secure_custody; Project/Shared import UI omitted, native
ChatGPT/Claude import shapes unsupported; Slice 74 learning is
session_time host-invoked API only (no bridge/Kotlin wiring,
RAM-only keys); screenshots/rendered 320dp/device/a11y proof
still owed. Not a device claim. Queued next: motion-hardening
carry-forward, then still-owed Slice 68 rendered deliverables.

## Slice 76 - motion-hardening carry-forward, native MotionFeel only (2026-12-16)

Starting point clean HEAD 20925c75a1bdf292f0b7b9b5b97f99f265371e38
(Slice 75, parent 5aa7602c58704d46a28e0c3c1caa8d225059ac57), feat
branch only; main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched,
879 passed / 80 files baseline. Owner words verbatim, not guessed
or expanded: "valo motion graphics usr korio gpt level er";
earlier owner words also preserved: "motion design thakbe gpy 6.3astra er moto" and
"tahole to valo repo lagbe jumir jonnnh" ("gpy 6.3astra" was never
identified; no repo/product meaning invented). GPT-level means
smooth premium quality only: NO ChatGPT UI identity, layout,
assets or copy, NO heavy decorative graphics bloating the phone
or obscuring trust, no redesign from scratch, no decorative
screens/tabs/cloud/connector hub, no fake premium-complete claim.

Dependency verdict: NONE integrated. Slice 72 upstream verdicts
stand without new upstream evidence: lottie-android REJECTED
(decorative JSON playback plus runtime parse cost vs needed
view-state transitions); facebook/rebound REJECTED (archived,
unmaintained, last push 2019); androidx dynamicanimation viable
and separable but NOT adopted because framework
ViewPropertyAnimator already covers the shipped motion at zero
dependency/size cost; material-components Fragment transitions
REJECTED for this single-Activity classic-View host.
THIRD_PARTY_NOTICES.md byte-identical (324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106),
gradle implementation() set unchanged. Token changes: none -
locked Midnight Ownership tokens, radius 12/16/24dp and spacing
4/8/12/16/24/32dp are exactly as shipped in Slices 68/72.

Concrete defects hardened in MotionFeel/TouchFeel only (Slice 72
durations/easing preserved exactly - ENTER 180ms decelerate
alpha+6dp translation, FADE 120ms, PRESS 90ms scale 0.98, popIn
0.85 to 1, all reduced-motion gated via ANIMATOR_DURATION_SCALE):
(1) entry points never cancelled an animator already running on
the same view, so a reused panel/chip/button could fight a stale
animation - every entry point now calls cancelRunning(view)
first; (2) fadeIn settled alpha alone, leaving any leftover
translation/scale on reused panels - it now settles the full
resting state on both the reduced-motion branch and its end
action; (3) pressDown under reduced motion returned leaving a
stale press scale - it now settles; (4) TouchFeel captured the
reduced-motion haptic gate once at configure time - it is now
read fresh at touch time inside the listener (same expression,
moved); (5) a pressed button detached mid-touch kept its press
scale - TouchFeel now settles the view on detach. settle()
still resets alpha/translationY/scaleX/scaleY to exact rest.
No looping, physics or overshoot interpolator exists; only
DecelerateInterpolator is used, in the same 4 animated entry
points as Slice 72. HARD RULE held: permission card and
secure-entry sheet contain zero MotionFeel calls (tests assert),
so exact scope and Deny stay instantly visible, 48dp targets
preserved; chat smooth-scroll in MainActivity stays fresh-gated.
Zozo/avatar rules unchanged; the Slice 75 sparklet roster gets
NO UI or motion in this slice (no Kotlin sparklet reference).

Proof scope honest: source-contract tests in
test_beast_slice76.py - targeted slice76 8 passed, neighbours
slice58-76 233 passed, full exact-CI list 887 passed / 81 files
(local uv pytest==8.3.4 + cryptography==44.0.3; also kotlinc
compile of MotionFeel+TouchFeel vs android-34 android.jar exit
0) (gating, exclusions, cancel/settle, exact
durations/easing/tokens, dependency/notices guards) plus Kotlin
compile/CI below. No emulator capture is passed off as
Pixel/device proof, no rendered screenshot, no device
screen-reader run: still-owed Slice 68 deliverables (before/
after screenshots or clearly labelled concepts, token-change
report, rendered accessibility/permission-prototype/320dp proof)
remain owed and are next queued AFTER this checkpoint, not
expanded into here. Residuals unchanged: EN ASR gated 635693775
bytes; cloud relay NOT built (LAN+QR+manual only); Jumi^2
loaded=False; peer E2E transport-only with local chat NOT E2E
and plain sync NOT encrypted-labelled; durable secrets refused
no_secure_custody (Slice 70 sheet is one-time-code plumbing, not
in normal flow); Project/Shared import UI omitted and native
ChatGPT/Claude import shapes unsupported; Slice 74 learning is
session_time host-invoked API only (no bridge/Kotlin wiring,
RAM-only keys) and Slice 75 specialists are role labels over the
ONE gated executor (per-agent independent execution NOT backed,
open-bot integration still needs the owner to name the exact
owner/org repo). Not a device claim. Queued next: still-owed
Slice 68 rendered deliverables only.

## Slice 77 - OpenMausBot exact-repo audit + bounded roster advance (2026-12-16)

Starting point clean HEAD a3f7a46d352356785d799e4db90a70b4a11de60b
(Slice 76, parent 20925c75a1bdf292f0b7b9b5b97f99f265371e38), feat
branch only; main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched,
887 passed / 81 files baseline. Owner words verbatim, not guessed
or expanded: "kire vai tahole multi agent kotha theke? taole ki open maus bot akta ase repo oita theke nuba"; "kisu to akta koro"; exact link https://github.com/milind-soni/OpenMausBot (link-preview title "Open-source Grok Bot alternative with a virtual machine that bots can use"). This exact link resolves the Slice 75 ambiguity blocker for the owner's intended repo. Earlier motion words remain preserved unguessed in Slices 72/76 above ("valo motion graphics usr korio gpt level er", "motion design thakbe gpy 6.3astra er moto", "tahole to valo repo lagbe jumir jonnnh").

Upstream audit at then-current head 544f73148e58779895e8c99e1034a74c5c312fae
(2026-12-16T08:43:28Z, "refactor(server): extract internal memory
routes (#9816)"), audited via GitHub API + raw files, no clone
vendored. Repo facts: milind-soni/OpenMausBot, public, not
archived, default branch main, created 2026-08-11, pushed
2026-12-16, size 1015757 KB (about 1 GB), primary language
TypeScript. Languages by bytes: TypeScript 89112383, JavaScript
8791686, Python only 3755 bytes, plus Rust/Swift/Shell/HTML.
Root package openmausbot 0.1.208, private true, engines node
>=24, 62 dependencies + 24 devDependencies. README shape: an
Electron/React desktop chat app; each bot runs Claude or Codex
CLIs on the user's own desktop machine (or Grok Build shipped
with the app), a local harness server on 127.0.0.1 owns agent
processes, and bots can use a cloud Linux desktop, an isolated
Local VM, or host control on macOS/Windows. That is a desktop
harness with cloud computers, the opposite direction from
Jumi's local-first phone agent.

License verdict: core repo is Apache License 2.0 (LICENSE sha
d645695673349e3947e8e5ae42332d0ac3164cd7, SPDX Apache-2.0), and
relicensing from MIT is recorded in NOTICE with contributor
consent. License is NOT the blocker for core code, with two
hard limits recorded plainly: (1) enterprise/ is a carve-out
under the OpenMausBot Enterprise License - production use needs
a license key, no redistribution/hosting for third parties;
enterprise/ is EXCLUDED entirely, nothing from it was used;
(2) OpenMausBot/MausBot names and mascot are trademarks and
Apache-2.0 grants no trademark rights, so no name/logo/mascot
copy enters Jumi branding. Bundled third_party/ components keep
their own licenses/notices; none was integrated here.

Per-component verdicts (separable + license-compatible +
necessary-now + runs/tests inside the existing Chaquopy/Python
closure, without weakening the default-deny gate, exactly one
.handle(, isolated Personal/Project/Shared/Temporary memory, or
local-first operation):
- Wholesale repo / desktop app (Electron src/, server/ Node TS
  harness, server/harness/registry.ts + bus.ts agent process
  registry): REJECTED wholesale. Node >=24 desktop monorepo,
  Claude/Codex CLI process hosting, no Android/Chaquopy phone
  fit; vendoring would import a server/cloud/desktop stack.
- Bot VM / cloud computer parts (server/cloud-computer-*.ts,
  container-computer.ts, auto-vm-claims.ts, group-local-vm,
  boat/cloud desktop tools): REJECTED. Cloud/VM desktops and
  network tooling are not on-device Android execution; Jumi
  cloud relay remains not built by standing rule.
- packages/phone-protocol (@openmausbot/phone-protocol):
  REJECTED for integration, pattern-only vocabulary. It is a
  private TypeScript wire contract (frame/response types, cards,
  widgets, mascot and pairing) for a phone app talking TO a
  desktop harness, with croner/zod peer dependencies; Python/
  Chaquopy cannot consume it without a rewrite, and it carries
  bot/mascot body types tied to upstream branding. No code,
  types, names or assets copied.
- companion/ sidecar (@openmausbot/companion, Node >=24):
  REJECTED. A desktop sidecar letting a paired phone reach an
  unmodified desktop harness (proxy/mDNS/routes), again the
  reverse direction from Jumi and a network surface.
- relay/, connector/, cloudflare/control-plane, server/cloud-*
  team/sync machinery: REJECTED wholesale. Cloud relay/team
  hosting surfaces Jumi deliberately does not ship.
- enterprise/: EXCLUDED (non-Apache production license, see
  above). third_party/ subtrees: not separable phone-fit Python
  components for a now-need; NONE integrated.

INTEGRATION VERDICT Slice 77: NONE integrated. No component
passed separable + license-compatible + necessary-now +
tested-in-closure without weakening the gate/local-first rules.
THIRD_PARTY_NOTICES.md byte-identical (324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106).

Shipped bounded multi-agent advance (original stdlib code on the
Slice 75 sparklet base, pattern-inspired only by the idea that
each bot carries its own instructions; no upstream code copied):
agent_roster.py agents may carry one optional owner-chosen
instruction line (whitespace-collapsed, max 240 chars;
credential-like text and zozo/grok mascot words refused whole).
The instruction persists via export/import state (imports of
state without the field default to empty), is returned in the
public agent dict, and is carried only inside the descriptor
handed to the host-supplied main-Jumi executor AFTER the
existing default-deny gateway allows. It never widens
permission: disabled agents, unassigned tasks, gateway denials
and no-gateway still never reach any executor, and a denied
instruction never leaves the service. Audit stays metadata-only
and never records instruction text. Sparklet family unchanged
(dot/ring/kite/wave, text-labelled, explicitly NOT Zozo); no
Grok/OpenMausBot name, logo or copy in Jumi branding or code.
Per-agent independent execution is still NOT backed: specialists
remain role labels over the ONE gated main-Jumi executor, with
executor_unavailable honest when no host executor is wired, and
no bridge/Kotlin/UI phone wiring shipped.

Proof scope honest: source-contract/behaviour tests in
test_beast_slice77.py plus targeted/neighbours/full counts and
CI at the checkpoint commit. No device claim: no Pixel/device
run, no two-phone Network proof, no screenshot. Residuals
unchanged: EN ASR gated 635693775 bytes; cloud relay NOT built
(LAN+QR+manual only); Jumi^2 loaded=False; peer E2E
transport-only with local chat NOT E2E and plain sync NOT
encrypted-labelled; durable secrets refused no_secure_custody;
Project/Shared import UI omitted, native ChatGPT/Claude import
shapes unsupported; Slice 74 learning session_time host-invoked
API only (no bridge/Kotlin wiring, RAM-only keys); Slice 75/77
per-agent limits as above; still-owed Slice 68 rendered
deliverables (before/after screenshots or clearly labelled
concepts, token-change report, rendered accessibility/
permission-prototype/320dp proof) remain owed and are next
queued AFTER this checkpoint, not expanded into here.

## Slice 78 - still-owed Slice 68 rendered deliverables (labelled concepts + proof report) (2026-12-16)

Starting point clean HEAD 988853cbc8be94456938cefc43aaab1b36a4d066
(Slice 77, parent a3f7a46d352356785d799e4db90a70b4a11de60b), feat
branch only; main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched,
893 passed / 82 files baseline. Owner words preserved verbatim,
not guessed or expanded: "valo motion graphics usr korio gpt
level er"; "motion design thakbe gpy 6.3astra er moto" (gpy
6.3astra never identified, not expanded); "tahole to valo repo
lagbe jumir jonnnh"; "kire vai tahole multi agent kotha theke?
taole ki open maus bot akta ase repo oita theke nuba"; "kisu to
akta koro"; https://github.com/milind-soni/OpenMausBot

METHOD VERDICT (plain): genuine app screenshots were NOT produced.
No emulator binary/system image and no attached device exist in
this environment (`emulator` not found; local SDK holds
build-tools/platforms only) and only ~412 MB disk is free, so the
deliverable is clearly labelled concept renders (Pillow, 2px/dp,
banner "CONCEPT — NOT A SCREENSHOT · NOT DEVICE" on every image):
docs/slice78-proof/01-before-home-concept.png (720x1360),
02-after-home-concept.png (720x1360),
03-after-permission-concept.png (720x1680),
04-after-profile-concept.png (720x1800),
05-after-320dp-large-text-concept.png (640x1520 = 320dp wide),
generator docs/slice78-proof/render_concepts.py, and the full
checklist/token/contrast/flow/320dp report in
docs/SLICE78_PROOF_REPORT.md. These are rendered concepts, never
passed off as Pixel/device proof; no device claim is made.

What the concepts visibly check (source-checked in
test_beast_slice78.py against strings.xml/MainActivity.kt): Home
density reduced with header kept and separate Home card header
removed; greeting "Good morning. Your Jumi is ready." /
"Private. Local. Yours." (shipped form is time-of-day aware);
first shortcut row Today/Privacy/Jumi Network only, Memory second
row; Zozo small header avatar, chat avatar first-in-group only,
permission shield prominent with no mascot; exact permission
detail (Project Alpha read, Purpose "Create today's task
summary", Read only, No personal memory, Once); "Save result to"
separate from permission scope; scoped Allow once / Allow for
session / Deny (never bare Allow); Privacy Pulse ● Local with
"Processing: On device" and live-status grants only (no invented
KB/counts, matching shipped behaviour); Permission Receipt
("Completed locally", Used, "Shared externally: Nothing");
profile hierarchy Your Jumi / Privacy & ownership / Jumi Network
/ Appearance; semantic colours.

Design tokens: TOKEN CHANGES NONE. Locked Midnight Ownership
colours verified exact against colors.xml (Background #050507,
Surface #111116, Raised #19191F, Border #2A2A34, Purple #8B5CF6,
Cyan #22D3EE, Green #34D399, Amber #FBBF24, Red #FB7185, Text
#F8FAFC/#A7A7B3/#737380). Renders use only radius 12/16/24dp;
pre-existing shipped pill radii/intermediate dp values unchanged
and not claimed perfect. No redesign from scratch.

Accessibility (computed + rendered + source inventory; NO device
screen-reader run, NO Android font-scale run): WCAG contrast
computed from locked hex — Primary 19.46/17.99/16.72 and Secondary
8.55/7.91/7.35 pass AAA on Background/Surface/Raised; accents on
Background pass AA (purple 4.81 borderline); **Text Muted
4.36/4.03/3.74 FAILS AA normal text on all three surfaces** —
recorded plainly as a residual defect needing an owner token
decision, not hidden. 18 contentDescription assignments inventoried;
TouchFeel MIN_TARGET_DP=48 via configureTree gives permission-card
buttons 48dp minima; composer safe-area is source-evidenced
(systemWindowInsetBottom added to composer bottom padding).

Permission flow: behaviour evidence is Slice 68 tests + shipped
source (exact detail non-consuming peek, Allow once / Allow for
session only for mapped exact read with no active session, Deny
never widened, same-scope session reuse, microphone/no-grant
refused, session-end expiry); image 03 is concept only. Honest
limit: "Always allow" is NOT in the shipped exact-scope card
(separate template panel is a different surface); Slice 78 adds
none. 320dp image 05 is a rendered concept at exactly 320dp width
with Jumi Network measured fitting one line and 48dp stacked
buttons — rendered proof only, not device proof.

INTEGRATION VERDICT Slice 78: NONE integrated, no new dependency.
THIRD_PARTY_NOTICES.md byte-identical (324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106);
exactly one .handle( in MainActivity; zero MotionFeel calls in
the permission segment; default-deny gate and isolated memory
untouched; sparklet not Zozo, no Grok/OpenMausBot branding.

Residuals unchanged and gated: EN ASR gated 635693775 bytes;
cloud relay NOT built (LAN+QR+manual only); Jumi^2 loaded=False;
Zozo beyond logo deferred; Slice 69 peer E2E transport-only
(configured+pinned), local chat NOT E2E, plain NOT
encrypted-labelled; Slice 70 durable secrets no_secure_custody;
Slice 71 Project/Shared import UI omitted, native ChatGPT/Claude
shapes unsupported; Slice 74 learning session_time host-API only,
no phone wiring; Slice 75/77 per-agent execution NOT backed, no
phone wiring; muted contrast failure above; genuine
screenshot/device/Pixel proof still owed and unclaimed.

## Slice 79 - bounded multi-agent setup wired into the phone path (2026-12-16)

Starting point clean HEAD e53964728827a2ff6996bdbddd111385257c76cb
(Slice 78, parent 988853cbc8be94456938cefc43aaab1b36a4d066), feat
branch only; main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched,
901 passed / 83 files baseline.

Owner words preserved verbatim, not guessed or expanded: "mama
akn tahole ki korbe multi agent er jonnu"; "roster ki??  ata alada
feature na to"; "tarupor multi agent boshano hoi nai"; "harmes
open claw theke oder jinish dulo dekhe rakho then amder moto kore
inspiration niye architecture banao"; "taholei to hoi jodi copy ba
phoen e support na hoi"; "banaba bolte age code dekhe then ki
change kora lage kore then add korbe numi te"; "open bot theke
nio". Earlier unguessed words remain preserved incl. "gpy
6.3astra" (never identified, not expanded) and "valo motion
graphics usr korio gpt level er".

Process applied (owner orders above): age code dekhe -- the
Slice 73 per-component Hermes/OpenClaw audit and the Slice 77
exact-repo OpenMausBot audit (milind-soni/OpenMausBot head
544f73148e58779895e8c99e1034a74c5c312fae) were re-read as the
inspiration/evidence base; no new upstream code was inspected or
copied in this slice, and no guessing/name-resemblance copying
was done for any other candidate. Then ki change kora lage kore
-- the adaptation Jumi needs is phone wiring, not an upstream
component: bridge host functions, a host-snapshot persistence
section, both Kotlin transports, and the details-panel setup
surface, all under the existing default-deny gateway. Then Jumi
te add korbe only the original Jumi-native wiring below; upstream
code integration stays NONE (Slice 73/75/77 verdicts stand:
licenses were not the blocker; no separable license-clean
phone-fit component passed without weakening the
gate/one-.handle(/isolated-memory/local-first rules, and the
OpenMausBot enterprise/ carve-out and trademarks remain excluded).
A concrete open-bot integration beyond this wiring is queued as
the next bounded portion after this clean checkpoint, under the
same license-fit + phone-fit hard gates.

Framing correction honoured: the roster is NOT a standalone
Roster feature/screen/product. It ships as Jumi's own
multi-agent setup inside Jumi (details panel, Your Jumi
section): an agent list/settings surface where the owner chooses
each specialist's name, sparklet variant (dot/ring/kite/wave,
text-labelled, explicitly NOT Zozo), role, tasks, instruction
and on/off. The internal agent_roster.py filename may stay;
user-facing wording is plain "Multi-agent setup" labels, no
standalone Roster branding, no Grok/OpenMausBot branding.

Shipped bounded wiring (original stdlib/Kotlin code, pattern-
inspired only):
- shared_books.py: optional agent_roster snapshot section
  (export/import/load_with_roster/save passthrough), validated
  on import; absent in pre-79 snapshots (legacy loads with None);
  malformed sections fail the whole import closed. The existing
  5-tuple import forms are byte-compatible.
- android_bridge.py: one live AgentRosterService with dynamic
  gateway/owner getters and executor=None; flat host functions
  agent_roster_list/add/update/remove/set_enabled/execute/route
  returning counts, agents_text/agents_json and touch_target_dp
  48; mutations persist via persist_shared_books() after success;
  restore at configure_storage (sqlite + fresh-save paths);
  _drop_shared_books resets to a fresh empty roster. Enable
  reaches the service with confirmed_by_owner only from the
  Kotlin confirm dialog. handle() labels a succeeded/partial
  turn with the routed enabled specialist ("<name> (<role>
  specialist via main Jumi): ..."); disabled/unassigned and
  pending/blocked/failed turns are unlabelled; the frozen
  three-key wire dict is unchanged.
- Kotlin (JumiCoreBridge/ChaquopyVoiceTransport/JumiRuntime):
  AgentRosterReply + AgentRosterTransport defaults, implemented
  in both hosts (direct + reflective), flat scalar replies only.
- MainActivity details panel: Multi-agent setup under Your Jumi
  with name/role/sparklet-variant/tasks/instruction/agent-id
  inputs, Add/Update/Refresh, and dynamic per-agent stacked
  cards (word status, tasks, id, instruction; Enable via confirm
  dialog, Disable direct, Remove via confirm dialog, Check
  execution through the gate). All controls 48dp with
  contentDescriptions, full-width stacked for 320dp/large text;
  load wired to opening details. No new motion anywhere new:
  permission/secure surfaces untouched, MotionFeel count
  unchanged in MainActivity.

Honest execution limit (unchanged in substance): per-agent
independent execution is still NOT backed. The bridge installs
no specialist executor (executor=None), so a gateway-allowed
check returns allowed=true / executed=false /
executor_unavailable, microphone/no-grant and revoked/denied
paths never execute, and specialists remain role labels over the
ONE gated main-Jumi path. Audit stays metadata-only (never
names, task text or instructions); the execution descriptor
never crosses to Kotlin. Token changes NONE; exactly one
.handle( in MainActivity; notices byte-identical (324932 bytes,
sha256 b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106).

INTEGRATION VERDICT Slice 79: NONE integrated (no upstream
Hermes/OpenClaw/open-bot/OpenMausBot code vendored, copied or
imported; sparklet base and smolagents brain unchanged).

Proof scope honest: behaviour + source-contract tests in
test_beast_slice79.py plus targeted/neighbours/full counts and
CI at the checkpoint commit. No device claim: no Pixel/device
run, no screenshot, no device screen-reader run. Residuals
unchanged and queued one slice at a time after this checkpoint:
concrete open-bot integration only if a separable license-fit
phone-fit component is proven (else NONE/native); Slice 74
learning phone wiring (session_time host-API only); Slice 70
secure-sheet normal-flow consumer/durable custody limits
(durable refused no_secure_custody); Slice 69 Network two-phone
proof/cloud-relay absence (LAN/QR/manual only); Slice 71
Project/Shared import UI and native ChatGPT/Claude shapes
absence; muted-text contrast AA failure (token unchanged pending
owner decision); EN ASR gated 635693775 bytes; cloud relay NOT
built; Jumi^2 loaded=False; peer E2E transport-only with local
chat NOT E2E and plain sync NOT encrypted-labelled; genuine
screenshot/device/Pixel proof still owed and unclaimed.

## Slice 80 - OpenMausBot fresh-head re-audit / integration attempt (2026-12-16)

Starting point clean HEAD 2e7bdf951658e97fd1435b785636673bc89b1bb9
(Slice 79 fix, parent f3a7c9988655fc24627fc1c91705186e55a43ab6;
Slice 79 main parent e53964728827a2ff6996bdbddd111385257c76cb), feat
branch only; main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched.

Owner process and words preserved verbatim, not guessed or
expanded: "banaba bolte age code dekhe then ki change kora lage
kore then add korbe numi te"; "open bot theke nio". Earlier words
also remain preserved, including "harmes open claw theke oder
jinish dulo dekhe rakho then amder moto kore inspiration niye
architecture banao", "taholei to hoi jodi copy ba phoen e support
na hoi", "valo motion graphics usr korio gpt level er", and the
unguessed "gpy 6.3astra" (never identified, not expanded).

Fresh upstream recheck (age code dekhe): the exact repo
https://github.com/milind-soni/OpenMausBot was re-inspected via
GitHub API + raw files, no clone (repo is about 1 GB and the
worker disk is constrained). The recheck first encountered head
acc4e6fdde6584e928d2ab991c9342bd902598b5
(2026-12-16T09:07:20Z); upstream then moved during inspection to
f70dd3e07f1b08f5289cbcef8128b238b1cb0c72 (2026-12-16T09:39:45Z,
"fix(codex): cap npm release lookup response body and cancel
unread streams (#9810)"). The actual final head inspected for
this verdict is f70dd3e07f1b08f5289cbcef8128b238b1cb0c72. The
Slice 77 audited head was 544f73148e58779895e8c99e1034a74c5c312fae;
no guessing or name-resemblance substitution was made for any
other candidate.

Repo facts at that head: milind-soni/OpenMausBot, public, not
archived, default branch main, size 1024777 KB, primary language
TypeScript. Languages by bytes: TypeScript 89165356, JavaScript
8791686, Python only 3755 bytes. Recursive tree: 12435 entries,
truncated False. Root package openmausbot 0.1.208, private true,
engines node >=24, 62 dependencies + 24 devDependencies. The
stack remains an Electron/TypeScript desktop harness with
server/cloud machinery, the opposite direction from Jumi's
local-first Android phone operation.

License verdict unchanged in substance: core code is Apache
License 2.0, but enterprise/ is a carve-out under the
OpenMausBot Enterprise License and is EXCLUDED entirely.
OpenMausBot/Grok names, mascots and assets are trademarks and
stay excluded. A component could be added only if separable,
license-compatible, phone-fit, necessary now, and tested inside
the existing Chaquopy closure without weakening the sole
default-deny gateway, exactly one .handle(, isolated memory, or
local-first rules, with THIRD_PARTY_NOTICES deliberately updated
in the same checkpoint.

Component-wise verdicts at f70dd3e07f1b08f5289cbcef8128b238b1cb0c72:
- Wholesale repo / Electron desktop app and Node server harness
  (src/, electron/, server/; 12435 tree entries overall):
  REJECTED wholesale. Node >=24 desktop/cloud monorepo hosting
  external CLI/agent processes; no Android/Chaquopy phone fit.
- Bot VM / cloud computer machinery under server/cloud
  (220 entries, 3230390 bytes, plus cloud desktop/browser):
  REJECTED. Cloud Linux desktops and remote computers are not
  on-device Android execution, and Jumi's cloud relay remains
  not built by standing rule.
- packages/phone-protocol (@openmausbot/phone-protocol;
  150 entries, 1059829 bytes): REJECTED for integration,
  pattern-only vocabulary. It is a private TypeScript package
  (version 0.0.0, private true) of wire/type modules such as
  bot-body, bot-avatar, carved-bodies and cursor-face-data for a
  phone talking to a desktop harness. Chaquopy/Python cannot
  consume it as-is; porting would mean copying/rewriting
  upstream types and branding, and Slice 79 already ships
  Jumi's own flat scalar roster wire. No code, types, names or
  assets copied.
- companion/ (103 entries, 1036613 bytes): REJECTED. Node
  sidecar with mDNS/proxy/routes and E2E relay to a desktop
  harness; reverse direction from Jumi and an added network
  surface.
- relay/ (57 entries, 549331 bytes), connector/ (76 entries,
  717867 bytes), cloudflare/ (95 entries, 1157669 bytes) and
  the server/cloud team/sync machinery: REJECTED wholesale.
  Docker/Rust/TypeScript cloud relay, connector and control-
  plane services are not phone-local components.
- enterprise/ (12 entries, 78213 bytes): EXCLUDED entirely
  (non-Apache production license carve-out; nothing inspected
  for reuse and nothing used).
- third_party/ (60 entries, 1383427 bytes): NONE integrated.
  Bundled browser/cua-driver/fluidaudio/HPKE/model-metadata
  subtrees keep their own licenses and desktop purposes; none
  is a separable roster component necessary now on Android.
- Sole Python file in the whole tree: scripts/testing/
  firefox-sandbox.py (3755 bytes, the only Python in the repo).
  It drives desktop Firefox ESR headless via Marionette/socket/
  subprocess in a disposable container to read sandbox fields.
  REJECTED: unrelated desktop test script, external process and
  loopback socket, not an Android/Chaquopy phone component.

INTEGRATION VERDICT Slice 80: NONE integrated. No component
passed separable + license-clean + phone-fit +
tested-in-closure + necessary-now without weakening the
gate/local-first rules. Therefore THIRD_PARTY_NOTICES.md stays
byte-identical (324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106),
no upstream code/types/names/mascots/assets were copied, the
sparklet base and smolagents brain are unchanged, and any
"change needed" for Jumi is already covered by the original
Slice 79 phone wiring rather than an upstream component.

Honest execution limit unchanged: per-agent independent
execution is still NOT backed. The shipped roster core and
bridge remain under the sole default-deny gateway with no
specialist executor wired, so a gateway-allowed check honestly
returns executor_unavailable and disabled/unassigned/revoked/
denied and microphone/no-grant paths never execute. Audit
stays metadata-only. No motion was added to permission/secure
surfaces and no tokens were changed.

Proof scope honest: behaviour/source-contract tests in
test_beast_slice80.py plus targeted/neighbour/full counts and
CI at the checkpoint commit. No device claim: no Pixel/device
run, no two-phone Network proof, no screenshot. Residuals
unchanged and queued one slice at a time after this checkpoint:
Slice 74 learning phone wiring (still session_time host API
only); Slice 70 secure-sheet normal-flow consumer/durable
custody limits (durable still refused no_secure_custody);
Slice 69 Network two-phone proof/cloud-relay absence
(LAN/QR/manual only, plain sync never encrypted-labelled);
Slice 71 Project/Shared import UI and native ChatGPT/Claude
shapes absence; muted-text contrast AA failure (token
unchanged pending owner decision); EN ASR gated 635693775
bytes; cloud relay NOT built; Jumi^2 loaded=False; peer E2E
transport-only with local chat NOT E2E; genuine
screenshot/device/Pixel proof still owed and unclaimed.

## Slice 82 - Slice 70 secure-sheet re-audit: expiry + books-drop hardening, no consumer wired (2026-12-16)

Owner questions recorded verbatim during this slice:
- "kaj ki baki ase akhono kno hoi nai"
- "hermes open claw theke niso"

Re-audit findings (repo-grounded at parent HEAD
96cb4ad65f8ee094782fa8d7b50c24a5f925746e):

- No shipped active step registers a secure request.
  `SecureInputBox.begin` has no caller in shipped main code: the
  bridge instantiates the box exactly once and exposes only
  status/submit/cancel by design; the only registered consumers
  anywhere are the simulated ones in test_beast_slice70.py.
- No one-time-code step exists elsewhere to wire to. A search of
  shipped main code for otp / verification code / pairing code
  finds only the secure box itself. Pairing/Network steps hand
  over envelope texts through host-invoked functions
  (create/accept/confirm_pairing; the LAN server delegates to the
  same functions), never a typed short code, and there is no
  browser/external sign-in flow and no connector hub in Jumi
  (Slice 71 manual import is the only inbound path). Wiring the
  sheet into "normal flow" now would therefore mean inventing a
  fake active step or expanding into Slice 69 pairing UI. Both
  were refused per the slice gates. The sheet is still NOT in
  normal flow, and no UI mock was shipped.
- Durable custody still does not exist in Jumi. No
  AndroidKeyStore / EncryptedFile / MasterKey use exists in the
  shipped closure (the only mentions are comments in
  secure_input.py); JumiPrefs SharedPreferences holds voice
  preferences only and must never hold secrets. A Keystore-backed
  custody could not be genuinely built and device-tested in this
  slice (no emulator/device available), so durable secrets stay
  refused as `no_secure_custody`. Always-refused classes are
  unchanged: bank/brokerage sign-ins, non-Google email account
  passwords, SSN/ITIN/tax or social-insurance numbers, storing
  nothing. Google passwords belong only to the proper
  Wallet/Google-host flow outside this repo, never to Jumi code.
- Provenance (answer to the owner question above, Slice 73 basis,
  unchanged): Hermes Agent and OpenClaw are pattern-only /
  inspiration in Jumi - no code was copied from either. The
  installed/used open-source framework actually present is
  smolagents 1.23.0 Apache-2.0 (ToolCallingAgent only, never
  CodeAgent), plus the other already-noticed runtime pieces in
  THIRD_PARTY_NOTICES.md (unchanged). "hermes-2.5" in
  on_device_llm.py is a model-catalogue entry only, not Hermes
  Agent code. Slice 74/81 learning is original Jumi-native code
  inspired by Hermes learning patterns, not Hermes code; OpenClaw
  skills/self-learning patterns were inspiration only, wholesale
  code rejected and auto-apply rejected. Dec 14 rule stands:
  OpenClaw/Hermes/LangGraph code copy na, concepts only.

Shipped bounded plumbing advance (original Jumi-native code):

- secure_input.py: a pending request now expires after
  PENDING_TTL_SECONDS (300s). Expiry is checked lazily at every
  entry point (begin/status/submit/cancel/has_pending) against an
  injectable monotonic clock. An expired request is dropped
  through the same metadata-only audit path (outcome "expired"),
  its consumer is never called, the single slot is freed, and
  submit/cancel under the old id fail closed as
  `request_expired`. status_dict reports `expires_in_seconds`
  (metadata only, never a value). Previously a pending request
  could sit alive indefinitely.
- android_bridge.py: `_drop_shared_books()` now also resets the
  secure box. Previously only `reset()` dropped a pending
  request, so a consumer closure registered against the old books
  could survive `close_storage()` / reconfiguration through
  `_drop_shared_books()` - inconsistent with the manual-import,
  roster and learning services, which already reset there.

INTEGRATION VERDICT Slice 82: NONE integrated. No new dependency,
no upstream code copied, notices byte-identical (324932 bytes,
sha256 b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106).
No consumer was wired and no durable custody was built, for the
plain reasons above - never softened into "pass save works".

Limits plain: secure sheet still not in normal flow (no genuine
active step exists yet); box is one-time-code only; durable
passwords still refused `no_secure_custody`; no motion on the
secure surface; sole default-deny gateway and exactly one
`.handle(` unchanged; token changes none.

Proof scope honest: behaviour/source-contract tests in
test_beast_slice82.py plus targeted/neighbour/full counts and CI
at the checkpoint commit. No device claim: no Pixel/device run,
no two-phone Network proof, no screenshot. Remaining work stays
queued one bounded slice at a time (owner question "kaj ki baki
ase akhono kno hoi nai" answered by this order, no completion
time promised): Slice 69 Network two-phone proof / cloud-relay
absence (LAN/QR/manual only, plain sync never encrypted-labelled);
Slice 71 Project/Shared import UI and native ChatGPT/Claude
shapes; muted-text contrast AA failure (token unchanged pending
owner decision); genuine screenshot/Pixel/device proof. Carried
gated limits unchanged: per-agent independent execution NOT
backed (executor_unavailable); EN ASR gated 635693775 bytes;
Jumi^2 model slot later (loaded=False); cloud relay NOT built.

## Slice 83 - Slice 69 residual advance: durable public pins + host-held E2E identity (2026-12-16)

Audit first (age code dekhe): the shipped slice-69 transport was
re-read in peer_e2e.py, shared_books.py, android_bridge.py,
lan_pairing.py and orchestrator.py. Gaps found, plain:

- Durable SQLite mode REFUSED a PeerE2EBook outright (slice-69
  guard): identity and pins were RAM-only, so no pinned peer or
  identity survived a process restart, and the encrypted sync
  path could never run from the persisted books.
- No shipped host supplied a book at all: both Kotlin transports
  pass only file paths to configure_storage, so on a phone the
  bridge status is honestly `no_peer_e2e_book` and syncs stay on
  the legacy plaintext body (never labelled encrypted).
- Replay handling stayed as shipped and is unchanged: the signed
  envelope layer consumes msg_id/seq before decrypt is asked, a
  decrypt failure after consumption needs a fresh envelope, and
  LAN transport is still plain HTTP on a trusted LAN (the slice-69
  ciphertext packet inside the envelope is what protects text;
  pairing/invite bodies remain signed-but-visible on that LAN).
- Cloud relay remains NOT built (LAN/QR/manual only); no
  two-phone/Pixel proof exists (all loops below are simulated).
  Local user-Jumi chat remains NOT E2E.

Shipped bounded advance (original Jumi-native code; NONE upstream
integrated; no new dependency - existing cryptography closure):

- peer_e2e.py: `export_pins()` carries the local fingerprint +
  pinned peer PUBLIC keys only (never the private key, never
  audit/content). `validate_peer_pins_state()` fails closed on
  malformed sections (structure always; X25519 parse when the
  closure loads). `restore_pins()` is validate-then-swap: wrong
  local identity, a different bound fingerprint, or a silently
  changed already-pinned key all refuse with pins untouched.
- shared_books.py: optional `peer_e2e_pins` snapshot section,
  written ONLY when a book is supplied (pre-83 snapshots stay
  byte-identical and load with pins=None; v1/v2 unchanged). The
  shipped import forms keep their exact tuple shapes; a new
  `import_shared_books_with_peer_pins` / store `load_with_peer_pins`
  returns the validated section as a 7th item. Any malformed
  section fails the whole import closed under
  `bad_shared_books_snapshot`, like every other sub-book.
- android_bridge.py: durable mode now takes host-held private
  BYTES (`peer_e2e_private_key_bytes`, 32 bytes): the book is
  built over the restored/fresh ledger and the snapshot pins are
  restored into it. Fail-closed shapes install nothing and leave
  previous books untouched: a live book object in SQLite mode
  (slice-69 guard kept), bytes in object mode, bad byte shapes,
  wrong-identity bytes (fingerprint-bound pins), and pins present
  with no identity bytes (installing book-less would let the next
  persist silently drop the section). `persist_shared_books`
  passes the live book; register/revoke of a pin flush
  best-effort so pin changes are durable. `configure_storage`
  gains `shared_peer_e2e_key_path`: an app-private 0600 key file
  loaded/created by the bridge (shared loader with the slice-63
  snapshot key), used only together with the SQLite books path.
  The private bytes never enter the snapshot, chat, audit or
  error text - public pins ride the snapshot instead.

Deliberately NOT wired yet, honestly: neither Kotlin host passes
the key path. It must land together with the peer-pin/key-exchange
surface - a configured book with zero pinned peers fails every
sync closed (`peer_key_missing`) by design rather than downgrading
to plaintext, so flipping the key path on before a pin surface
exists would break working LAN sync for no benefit. Phone
behaviour is therefore unchanged this slice (no book -> legacy
plaintext sync, never described as encrypted). No UI mock shipped.

Custody distinction, plain: the 0600 E2E key file stores only the
bridge-generated X25519 identity key for peer sync. It is NOT the
slice-70 secure box and NOT general secret custody: durable
user passwords remain refused `no_secure_custody` exactly as
slice 82 left them (sheet still not in normal flow, no fake
consumer invented).

INTEGRATION VERDICT Slice 83: NONE integrated. No upstream code
copied (Hermes/OpenClaw/open-bot/OpenMausBot remain pattern-only
per slices 73/75/77/80/82; installed code present remains the
already-noticed closure incl. smolagents), notices byte-identical
(324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106),
token changes none, exactly one `.handle(` unchanged, sole
default-deny gateway unchanged.

Owner words preserved verbatim incl. "kaj ki baki ase akhono kno
hoi nai", "hermes open claw theke niso", "banaba bolte age code
dekhe then ki change kora lage kore then add korbe numi te",
"open bot theke nio", "valo motion graphics usr korio gpt level
er", "motion design thakbe gpy 6.3astra er moto" ("gpy 6.3astra"
kept unexpanded, never guessed).

Proof scope honest: test_beast_slice83.py 9 tests (simulated
two-book decrypt round-trip after a simulated restart included),
neighbours slices 58-83: 294 passed, full exact-CI list: 948
passed / 88 files, plus CI at the checkpoint commit. No device
claim: no Pixel/two-phone run, no screenshot; simulated loops are
labelled simulated. Carried limits unchanged: per-agent
independent execution NOT backed (executor_unavailable); manual
import Project/Shared UI + native ChatGPT/Claude shapes omitted;
learning trigger session_time only; muted-text contrast AA
failure (4.36/4.03/3.74) token unchanged pending owner decision;
EN ASR gated 635693775 bytes; Jumi^2 loaded=False; cloud relay
NOT built; plain sync never encrypted-labelled; local chat NOT
E2E. Next queued (one bounded slice at a time): Kotlin key-path +
peer-pin/key-exchange surface together, then Slice 71
Project/Shared UI/native shapes, then muted-contrast decision +
genuine device proof - no completion time promised.

## Slice 84 - Slice 83 queued (1): Kotlin key-path + peer-pin/key-exchange surface together (2026-12-16)

Base: parent 109781fcfe1b3b9799c63eaa1f4a6e5738ecd951 (Slice 83
durable public pins + host-held E2E identity) on
`feat/jumi-beast-architecture`; remote main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Baseline at
Slice 83: full exact-CI 948 passed / 88 files.

Shipped (original Jumi code, NONE upstream integrated):

- android_bridge.py: `_peer_e2e_panel_flat()` plus host-invoked
  `peer_e2e_panel_status()` / `peer_e2e_pin_key()` /
  `peer_e2e_revoke_peer_key()`. The flat panel shape carries only
  PUBLIC material: this Jumi's own public key (the one thing that
  may leave the phone for pinning), its fingerprint, and pinned
  peer id + fingerprint lines. Pin delegates to the slice-69/83
  register path (changed keys rejected until revoked; successful
  pins/revokes flush durable); the peer public key is never
  echoed back. With no book installed the panel honestly reports
  `no_peer_e2e_book`. The boundary never raises into Kotlin.
- JumiCoreBridge.kt: `PeerE2ePanelReply` (flat scalars, own
  PUBLIC key only, touchTargetDp 48) and `PeerE2ePanelTransport`.
- Both Kotlin hosts (direct Chaquopy + reflective JumiRuntime):
  implement the panel transport AND pass the 7th
  `jumi-peer-e2e.key` arg to `configure_storage` in the same
  slice - the slice-83 warning honoured: the key path lands
  together with the pin surface, never before it. Previously
  shipped arg order (memory/vault/owner/cap/books path/books
  key) is unchanged; the E2E key path is appended 7th.
- MainActivity.kt details panel, Jumi Network section (inside
  Jumi, not a standalone feature): own PUBLIC key shown
  selectable so the owner can share it for pinning, pinned-peer
  fingerprint lines (non-selectable), typed peer id + peer
  PUBLIC key inputs, Pin peer / Revoke peer / Refresh encrypted
  status buttons (48dp, content descriptions), and a word
  status line (pin-first when zero peers pinned; no-book and
  failure states honest). `loadPeerE2eStatus()` runs when the
  details panel shows. Zero new MotionFeelPanel / MotionFeel
  calls; no motion on permission or secure surfaces.
- strings.xml: 14 `peere2e_*` strings. The intro states plainly
  that with no peer pinned sync stays fail-closed and nothing
  is sent as encrypted, and that local chat on this phone is
  not E2E.
- test_beast_slice83.py: test-only supersede (rename + docstring
  + flipped asserts) recording that the key-path wiring landed
  in slice 84; no shipped guard weakened. Workflow gains the
  slice-84 test line.

Honest limits, unchanged in kind:

- A configured book with zero pinned peers fails syncs closed
  (`peer_key_missing`) by design rather than downgrading to
  plaintext; the panel says pin first. Plain sync is never
  labelled encrypted, and local user-Jumi chat is NOT E2E.
- Private key bytes never enter the snapshot, chat, audit,
  error text or the panel reply; public pins/fingerprints ride
  the snapshot instead (slice 83). A peer PUBLIC key is accepted
  for pinning but never echoed back by the panel functions.
- Cloud relay remains NOT built (LAN/QR/manual only). No
  two-phone, Pixel, device or screenshot proof: every loop in
  the tests is simulated and labelled simulated.
- Custody distinction, plain: the 0600 `jumi-peer-e2e.key` file
  stores only the bridge-generated X25519 identity key for peer
  sync. It is NOT the slice-70 secure box and NOT general
  secret custody: durable user passwords remain refused
  `no_secure_custody` exactly as slice 82 left them (sheet
  still not in normal flow, no fake consumer invented).

INTEGRATION VERDICT Slice 84: NONE integrated. No upstream code
copied (Hermes/OpenClaw/open-bot/OpenMausBot remain pattern-only
per slices 73/75/77/80/82; installed code present remains the
already-noticed closure incl. smolagents), notices byte-identical
(324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106),
token changes NONE (colors.xml hexes asserted unchanged in
tests), exactly one `.handle(` unchanged, sole default-deny
gateway unchanged.

Owner words preserved verbatim incl. "kaj ki baki ase akhono kno
hoi nai", "hermes open claw theke niso", "banaba bolte age code
dekhe then ki change kora lage kore then add korbe numi te",
"open bot theke nio", "valo motion graphics usr korio gpt level
er", "motion design thakbe gpy 6.3astra er moto" ("gpy 6.3astra"
kept unexpanded, never guessed), "harmes open claw theke oder
jinish dulo dekhe rakho then amder moto kore inspiration niye
architecture banao", "taholei to hoi jodi copy ba phoen e support
na hoi".

Proof scope honest: test_beast_slice84.py 10 tests (simulated
books/peers only; targeted slice84+83+69: 32 passed), neighbours
slices 58-84: 304 passed, full exact-CI list: 958 passed /
89 files, plus CI at the final HEAD (run recorded in G14). No device
claim: no Pixel/two-phone run, no screenshot, no screen-reader
run; Kotlin proof is source-contract tests plus CI APK compile
only, never a works-on-phone claim. Carried limits unchanged:
per-agent independent execution NOT backed (executor_unavailable);
manual import Project/Shared UI + native ChatGPT/Claude shapes
omitted; learning trigger session_time only; muted-text contrast
AA failure (4.36/4.03/3.74) token unchanged pending owner
decision; EN ASR gated 635693775 bytes; Jumi^2 loaded=False;
cloud relay NOT built; plain sync never encrypted-labelled;
local chat NOT E2E. Next queued (one bounded slice at a time):
Slice 71 Project/Shared import UI + native ChatGPT/Claude
shapes, then muted-contrast decision + genuine device proof -
no completion time promised.

## Slice 85 - Slice 71 residual: Project/Shared import picker + native ChatGPT/Claude live-branch shapes (2026-12-16)

Audit first (age code dekhe), from clean slice 84 HEAD
7fe2e4a53f92ff63c58e2756155a4a6063b0d831. Findings: the slice 71
Python core already validated all four destinations end to end
(project requires project id + participants incl. owner; shared
requires explicit non-owner grantees; temporary requires a TTL;
sole gateway check_memory write with confirmed=True; atomic
rollback) and the bridge host function already accepted
project_id / shared_with_text / participants_text / ttl_seconds
and persisted on success. The gaps were only in Kotlin: both
hosts passed empty strings for all four trailing params, the
panel offered Personal/Temporary buttons only, the destination
label fell through to Personal for any non-Temporary value, and
Temporary therefore always refused bad_temporary_destination from
the shipped UI because no TTL was ever sent.

Shipped (original Jumi code, NONE upstream integrated):
ManualImportTransport.manualImportApproveOnce gains projectId /
sharedWithText / participantsText / ttlSeconds (defaulted in the
interface, passed through by both the Chaquopy direct host and
the reflective JumiRuntime host to the existing bridge params).
The details-panel import section gains Project and Shared
buttons under the same separate "Save result to" label plus
three explicit inputs (project id; participants comma-separated
incl. yourself; share-with comma-separated), all 48dp with
content descriptions, stacked full-width in the existing panel
order for 320dp/large-text safety, zero new MotionFeel and no
motion on this surface. The Allow once handler sends only the
chosen destination's own params (Personal sends none, so it can
never widen to Project/Shared; Temporary now sends the 24h TTL
86400; Shared stays impossible without typed grantees) and
clears the param inputs after a successful store. Preview still
stores nothing, selection precedes storing, credential-like
items stay masked/ineligible per the slice 71 tested patterns
(detection limits unchanged and stated there), audit/status
stay metadata/counts-only, and handle() still cannot reach the
import path.

Native shapes: parse_manual_import now also recognizes the two
exported conversations.json shapes, strictly and fail-closed.
ChatGPT: a top-level list of conversations each with mapping +
current_node; items are the user-role text messages on the
parent chain to current_node only (abandoned edit/regenerate
branches, assistant/system/tool messages, visually hidden
messages and non-string multimodal parts excluded).
Claude: a top-level list each with chat_messages +
current_leaf_message_uuid; items are the human messages on the
parent chain to the leaf only, text from type=text content
blocks when present else the flattened text field
(thinking/tool blocks excluded). A missing/invalid live-branch
pointer, a malformed mapping/chat_messages, or a mixed list
refuses the whole file as malformed_json - no guessed shapes.
The ZIP the services email stays unsupported_format: the user
extracts conversations.json first and imports that file; the
path stays manual file/paste only, never labelled Connect,
with no cloud login/API/scraping/auto-sync/network. Format
labels chatgpt_json/claude_json flow into the metadata-only
audit. Shape evidence gathered in-slice: several independent
public export parsers agree on these field structures
(elebourcher/memini internal/importer/chatexport.go and
dspv/caprock internal/chatimport/parse.go read 2026-12-16 for
both shapes; kenn-io/agentsview parsers; ThierryAbalea
chatgpt-conversation-export docs/format.md on the mapping tree
and live branch). Those were read as shape evidence only - no
upstream code, types or text copied; the implementation here is
original Jumi code under the existing guards, so
THIRD_PARTY_NOTICES.md is unchanged (byte-identical, see below).

INTEGRATION VERDICT Slice 85: NONE integrated. No upstream code
copied (Hermes/OpenClaw/open-bot/OpenMausBot remain pattern-only
per slices 73/75/77/80/82/83/84; installed code present remains
the already-noticed closure incl. smolagents), notices
byte-identical (324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106),
token changes NONE (colors.xml hexes asserted unchanged in
tests), exactly one .handle( unchanged, sole default-deny
gateway unchanged.

Owner words preserved verbatim incl. "kaj ki baki ase akhono kno
hoi nai", "hermes open claw theke niso", "banaba bolte age code
dekhe then ki change kora lage kore then add korbe numi te",
"open bot theke nio", "valo motion graphics usr korio gpt level
er", "motion design thakbe gpy 6.3astra er moto" ("gpy 6.3astra"
kept unexpanded, never guessed), "harmes open claw theke oder
jinish dulo dekhe rakho then amder moto kore inspiration niye
architecture banao", "taholei to hoi jodi copy ba phoen e support
na hoi".

Proof scope honest: test_beast_slice85.py 12 tests (targeted
slice85+71: 27 passed), neighbours slices 58-85: 316 passed,
full exact-CI list: 970 passed / 90 files, plus CI at the final
HEAD (run recorded in G14). No device claim: no Pixel run, no
screenshot, no screen-reader run; Kotlin proof is source-contract
tests plus CI APK compile only, never a works-on-phone claim, and
no real user export file was tested (fixtures follow the public
shape evidence above; a changed vendor export refuses whole
instead of guessing). Carried limits unchanged: per-agent
independent execution NOT backed (executor_unavailable); peer E2E
configured+pinned only, plain never encrypted-labelled, local
chat NOT E2E, cloud relay NOT built, no two-phone/Pixel proof
(simulated only, labelled); durable custody refused
no_secure_custody (slice 82 TTL hardening only, sheet not in
normal flow); learning session_time only (its Project/Shared
picker remains absent - separate from this import picker);
muted-text contrast AA failure (4.36/4.03/3.74) token unchanged
pending owner decision; EN ASR gated 635693775 bytes; Jumi^2
loaded=False. Next queued (one bounded slice at a time):
muted-contrast decision + genuine device proof - no completion
time promised.

## Slice 86 - Muted-contrast decision preparation + device-proof availability audit (2026-12-16)

Audit first (age code dekhe), from clean slice 85 HEAD
7cdb548addc4ed95f2999242e4f0fd3e2c687bd3. Decision preparation
ONLY: no shipped token change in this slice; the owner decision
is still pending and Main presents the candidate below after
this checkpoint. Recomputed from the shipped hexes: locked
Text Muted #737380 on Background #050507 / Surface #111116 /
Raised Surface #19191F gives 4.36 / 4.03 / 3.74 - FAILS WCAG AA
for normal text on all three (passes the large-text 3.0 level),
exactly as recorded in slice 78.

CORRECTION to the slice 78 proof-report wording: shipped Kotlin
has ZERO R.color.jumi_text_muted references. All 32 live
muted-style references (28 setTextColor + 4 hints; MainActivity
29, SharedProjectsActivity 2, QrScanActivity 1; 31 with a nearby
textSize, every one 12-16sp = normal text, so the 4.5 bar is the
right one) use R.color.jumi_muted, whose shipped value #A7A7B3
equals Text Secondary. Live timestamps/hints/meta lines
therefore already render at 8.55 / 7.91 / 7.35 (AA-passing).
The real live defect is semantic collapse - muted and
secondary are the same rendered color, so the third hierarchy
level is lost - plus an unused locked token definition that
would fail AA if anything ever used it. No hardcoded muted hex
exists in Kotlin sources.

Candidates (computed, original channel offsets preserved;
Secondary #A7A7B3 luminance 0.3911, ratios 8.55/7.91/7.35):
minimal #81818E (+14 per channel from #737380) = 5.30 / 4.90 /
4.55 on the locked surfaces - passes, but the Raised margin is
0.05 and it fails on the user bubble surface #26262E (3.91).
RECOMMENDED #8D8D9A (+26 per channel) = 6.22 / 5.74 / 5.34 on
the locked surfaces and 4.58 on the user bubble, luminance
0.2705 - passes AA normal text on every actual surface with
margin while staying clearly subordinate to and distinct from
Secondary (lower luminance, lower ratio on every surface).
Owner options for the next slice: (A) RECOMMENDED hierarchy
restore - set jumi_text_muted to #8D8D9A and repoint the 32
jumi_muted usages to the true muted value; (B) minimal
definition-only fix to #81818E (live hierarchy stays collapsed,
thin Raised margin); (C) keep the alias as-is (live AA already
passes via the secondary value, but the muted token stays
unused and misleading - not recommended). Neither candidate
is shipped in slice 86: colors.xml is untouched.

Device-proof availability audit (Computer): an android-sdk
tree exists (build-tools 34.0.0, platforms android-34,
platform-tools with an adb binary), but there is NO emulator
package and NO system-images directory, `adb devices` lists no
attached device, and disk is 389 MB free of 23.9 GB (99% used)
- a system image cannot be fetched or run in scope, and no
large install was attempted. The blocker is recorded plainly:
no genuine screenshot/Pixel/device proof exists or is claimed;
slice 78 concept renders stay labelled concepts, never
screenshots. Proof here is computed ratios + usage inventory
in test_beast_slice86.py plus CI only.

INTEGRATION VERDICT Slice 86: NONE integrated. No upstream
code used; notices unchanged; token changes NONE shipped.
Carried limits unchanged: per-agent independent execution NOT
backed (executor_unavailable); peer E2E configured+pinned
only, plain never encrypted-labelled, local chat NOT E2E,
cloud relay NOT built, no two-phone/Pixel proof (simulated
only, labelled); durable custody refused no_secure_custody
(sheet not in normal flow); learning session_time only, its
Project/Shared picker still absent separate from the import
picker; EN ASR gated 635693775 bytes; Jumi^2 loaded=False.
Owner words verbatim preserved incl "kaj ki baki ase akhono
kno hoi nai", "hermes open claw theke niso", "banaba bolte age
code dekhe then ki change kora lage kore then add korbe numi
te", "open bot theke nio", "valo motion graphics usr korio
gpt level er", "motion design thakbe gpy 6.3astra er moto"
("gpy 6.3astra" kept unexpanded, never guessed), "harmes open
claw theke oder jinish dulo dekhe rakho then amder moto kore
inspiration niye architecture banao", "taholei to hoi jodi
copy ba phoen e support na hoi". Next queued after owner
decision on the muted candidate: apply the chosen option in
one bounded slice, then genuine screenshot/Pixel/device proof
when a device or emulator image is actually available.

## Slice 87 - Owner muted decision A applied: #8D8D9A hierarchy restore (2026-12-16)

Owner decision applied, verbatim (16 Dec 2026, Asia/Dhaka, reply
to the Slice 86 ask_question card): "A: #8D8D9A recommended
bosao". That is Option A recorded in Slice 86: set
jumi_text_muted=#8D8D9A and repoint the 32 live muted usages.
Options B (#81818E minimal) and C (keep alias) were NOT applied.
The Slice 86 section above stays as the historical candidate
record; this section supersedes only its "token unchanged /
decision pending" status.

Token applied in colors.xml: jumi_text_muted #737380 -> #8D8D9A
exactly (shipped as #FF8D8D9A). Text Secondary #A7A7B3, Text
Primary #F8FAFC, Background #050507, Surface #111116, Raised
Surface #19191F, user bubble #26262E and every other locked
token are unchanged. Recomputed ratios for #8D8D9A: 6.22 / 5.74 /
5.34 on Background / Surface / Raised Surface and 4.58 on the
user bubble - every actual surface passes WCAG AA normal text
(>= 4.5) with margin. Luminance 0.2705 vs Secondary 0.3911;
ratios strictly below Secondary (8.55 / 7.91 / 7.35, bubble 6.31)
and below Primary on every surface, and #8D8D9A != Secondary, so
the third hierarchy level is restored: subordinate to and
distinct from Secondary. The old #737380 ratios (4.36 / 4.03 /
3.74, bubble 3.21) remain the historical record only.

Repoint inventory (audited ref by ref in context before editing;
every one of the 32 is a setTextColor / setHintTextColor call,
including split-line continuations - no icon, border or
background usage, so none is retained as Secondary-semantic;
retained Secondary-semantic list: none). Before: 32 refs to
R.color.jumi_muted (MainActivity 29, SharedProjectsActivity 2,
QrScanActivity 1; the Slice 86 same-line inventory counted 4
hint lines, sized refs 12-16sp = normal text). After: 32 refs
to R.color.jumi_text_muted, same per-file counts - MainActivity
29, SharedProjectsActivity 2, QrScanActivity 1 - and zero
R.color.jumi_muted refs in shipped Kotlin. No hardcoded muted
hex was added to Kotlin, and no layout, size or typography
changed beyond the colour resource swap. Old #737380 is absent
from shipped colors.xml and shipped Kotlin (historical mentions
in this audit and in tests are excepted); #81818E is not shipped
anywhere.

jumi_muted fate: its definition is retained unchanged
(#FFA7A7B3, equal to Text Secondary) - not deleted and not
redefined. Grep evidence after the repoint: zero shipped Kotlin
refs and no res/ refs beyond the colors.xml definition itself.
It is kept because owner decision A specified only setting
jumi_text_muted and repointing usages, and the locked token
surface asserted by the slice 61/66/68 presence guards still
includes it; no shipped behaviour depends on it now. That is a
minimal-scope retention, recorded plainly, not a silent
redefinition.

Guard updates disclosed (test edits this slice, each only where
a guard asserted the pre-decision shipped state): slice 68, 72,
76 and 78 token-presence strings #FF737380 -> #FF8D8D9A; slice 78
contrast comment clarified as historical old-value math with its
assertions unchanged; slice 84 and 85 locked-hex presence lists
#FF737380 / 737380 -> #FF8D8D9A / 8d8d9a; slice 86 shipped-token,
usage-inventory, candidate-shipped and workflow guards bumped to
the applied state (including its docstring and the rename of
test_candidates_not_shipped_and_audit_records_decision to
test_recommended_candidate_now_shipped_and_audit_records_decision).
Every other slice 58-86 guard is preserved unchanged; no guard
was weakened to hide a failure. New test_beast_slice87.py (wired
into .github/workflows/android-build.yml directly after slice86)
proves the applied token, the per-surface AA ratios and hierarchy
below Secondary, the zero-jumi_muted / 32-ref inventory by file,
the retained jumi_muted definition, and the unchanged guards.

Device proof carried forward, rechecked cheaply only: adb
devices lists no attached device, there is NO emulator package
and NO system-images directory in the android-sdk tree, and disk
is about 380 MB free of 23.9 GB (99% used). No emulator or
system-image install was attempted, no concept render was made,
and no screenshot or Pixel/device proof is claimed. Proof here
is source-contract tests plus CI APK compile only, never a
works-on-phone claim.

INTEGRATION VERDICT Slice 87: NONE integrated. No upstream code
used; THIRD_PARTY_NOTICES.md byte-identical (324932 bytes,
sha256 b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106,
root == asset), exactly one .handle( in MainActivity and
MotionFeel. count 7 unchanged, no motion change at all (and
none on permission/secure surfaces), sole default-deny gateway
unchanged. Carried limits unchanged: per-agent independent
execution NOT backed (executor_unavailable); peer E2E
configured+pinned only, plain never encrypted-labelled, local
chat NOT E2E, cloud relay NOT built, no two-phone/Pixel proof
(simulated only, labelled); durable custody refused
no_secure_custody (sheet not in normal flow); learning
session_time only, its Project/Shared picker still absent
separate from the import picker; EN ASR gated 635693775 bytes;
Jumi^2 loaded=False. Owner words verbatim preserved incl
"A: #8D8D9A recommended bosao", "kaj ki baki ase akhono kno
hoi nai", "hermes open claw theke niso", "banaba bolte age code
dekhe then ki change kora lage kore then add korbe numi te",
"open bot theke nio", "valo motion graphics usr korio gpt level
er", "motion design thakbe gpy 6.3astra er moto" ("gpy 6.3astra"
kept unexpanded, never guessed), "harmes open claw theke oder
jinish dulo dekhe rakho then amder moto kore inspiration niye
architecture banao", "taholei to hoi jodi copy ba phoen e support
na hoi". Next queued: genuine screenshot/Pixel/device proof
when a device or emulator image is actually available - no
completion time promised.

## Slice 88 - Learning Project/Shared picker shipped: Branch A (core backed) (2026-12-16)

Audit-first verdict: Branch A. The learning core was already
genuinely backed end to end; only the shipped Kotlin panel was
incomplete. Mapped path (code dekhe, age audit): MainActivity
learning panel/handlers -> JumiCoreBridge DailyLearningTransport
-> both hosts (ChaquopyVoiceTransport direct and JumiRuntime
reflective) -> android_bridge daily_learning_preview_last /
daily_learning_consolidate_last / daily_learning_confirm ->
DailyLearningService (Slice 74) -> ScopedMemoryStore ->
default-deny PermissionGateway check on every write.

Pre-Slice-88 shipped state, verified in code: the learning
panel offered Personal and Temporary only (learningDestination
="personal"/"temporary") and both handlers passed empty
project/shared params (destination, "", "", "", ttl). The
destination label already had explicit project/shared branches
(learning_dest_project / learning_dest_shared; else Personal
only for personal/unknown), so there was no else-to-personal
mislabel for Project/Shared. Temporary learning already sent
TTL 86400 (learningTtlText) and the bridge _learning_ttl also
defaults Temporary to 86400, so the Slice 85 import Temporary
bug did NOT exist in the learning path; no Temporary fix was
needed or made.

Core evidence for Branch A (no core change needed):
DailyLearningService._DESTINATIONS=(personal, project, shared,
temporary); _valid_destination requires project_id plus
participants including the owner for project
(bad_project_destination), explicit non-owner grantees for
shared (bad_shared_destination), and a positive numeric TTL
for temporary (bad_temporary_destination). preview stores
nothing; confirm fails closed without confirmed_by_owner
(owner_confirmation_required) and Deny stores nothing and is
never widened; allow_session consents only the exact
destination key (project id + participants included); the
routine consolidate path executes only under that exact
session consent and otherwise returns approval_required with
a preview (Shared included, never silent); _execute
gateway-checks the write, rolls back created entries on store
refusal, and records a Permission Receipt; audit rows stay
metadata-only (trigger/destination/outcome/reason/counts, no
text, no activity ids); trigger is session_time only. Both
Kotlin transports and the bridge functions already carried
(destination, projectId, sharedWithText, participantsText,
ttlText) - the picker params had a real road home, so no mock
UI was shipped.

Shipped in Slice 88 (MainActivity only, plus a comment
correction in android_bridge.py): Project/Shared buttons and
typed project-id / participants / share-with inputs under
learning's OWN separate "Save result to" (learningSaveLabel,
stacked full-width rows after Temporary, 48dp targets,
contentDescriptions, hint inputs reusing the existing
import_*_hint strings and the jumi_text_muted hint token).
Handler routing reads only the chosen destination's params at
tap time: Personal sends no project/shared params, Project
sends projectId+participantsText only, Shared sends
sharedWithText only, Temporary sends TTL "86400" only; the old
empty-param calls are gone from both preview and consolidate.
Destination inputs clear only on a stored success in
renderLearning (denial/failure keeps what was typed). The
Slice 85 import panel, its buttons/inputs/state and its
counts are unchanged (asserted in test_beast_slice88.py); the
two panels share nothing. The stale android_bridge comment
("shipped Kotlin UI offers Personal and Temporary only") and
the MainActivity handler comment were corrected to the
Slice 88 state. Session-time wording is unchanged and honest:
learning_status_preview still says "(session time)", no
background/daily/end-of-day copy was added anywhere, and no
trigger change was made.

Guard updates disclosed (test edits this slice, each only
where a guard asserted the pre-Slice-88 shipped state):
slice 81 absence asserts for learningDestination
="project"/"shared" replaced with positive picker asserts
(plus two new input-name asserts and a docstring note);
slice 86 and slice 87 muted-ref inventory counts bumped
32 -> 35 total, MainActivity 29 -> 32, solely for the three
new learning hint inputs that reuse R.color.jumi_text_muted
(jumi_text_muted stays #FF8D8D9A, shipped #FF8D8D9A; no token
change in this slice). Every other slice 58-87 guard is
preserved unchanged; no guard was weakened. New
test_beast_slice88.py (14 tests, wired into
.github/workflows/android-build.yml directly after slice87)
proves Project/Shared/Temporary learning through the bridge
into isolated scopes only, bad-destination refusals,
no-confirmation/Deny writing nothing, Personal never widening
to Project/Shared, exact-session project consent, metadata-
only audit, both transport signatures, handler routing,
labels, clear-on-success-only, session-time wording, and the
unchanged token/notices. Local counts with the exact-CI
dependency set (uv pytest==8.3.4 + cryptography==44.0.3):
slice88 14 passed; changed-neighbour set (88+81+86+87+85+74)
71 passed; neighbours numeric slice58-88 350 passed / 31
files; full exact-CI workflow list 1004 passed / 93 files
(baseline pre-edit 990/92).

Device proof carried forward, rechecked cheaply only (see
Slice 87 section): no attached device, no emulator package,
no system-images, disk about 380 MB free. No install, no
concept render, no fake screenshot, and no device/Pixel/
works-on-phone claim. Proof here is source-contract and
bridge/core tests plus CI APK compile only.

INTEGRATION VERDICT Slice 88: NONE integrated. No upstream
code used and no new dependency; THIRD_PARTY_NOTICES.md
byte-identical (324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106,
root == asset), exactly one .handle( in MainActivity and
MotionFeel. count 7 unchanged, no motion on permission/secure
surfaces, sole default-deny gateway unchanged. Carried limits
unchanged: per-agent independent execution NOT backed
(executor_unavailable); peer E2E configured+pinned only,
plain never encrypted-labelled, local chat NOT E2E, cloud
relay NOT built, no two-phone/Pixel proof; durable custody
refused no_secure_custody (sheet not in normal flow);
learning session_time only (no background/daily claim); EN
ASR gated 635693775 bytes; Jumi^2 loaded=False. Owner words
verbatim preserved incl "A: #8D8D9A recommended bosao",
"kaj ki baki ase akhono kno hoi nai", "hermes open claw theke
niso", "banaba bolte age code dekhe then ki change kora lage
kore then add korbe numi te", "open bot theke nio", "valo
motion graphics usr korio gpt level er", "motion design
thakbe gpy 6.3astra er moto" ("gpy 6.3astra" kept unexpanded,
never guessed), "harmes open claw theke oder jinish dulo
dekhe rakho then amder moto kore inspiration niye architecture
banao", "taholei to hoi jodi copy ba phoen e support na hoi".
Next queued: genuine screenshot/Pixel/device proof when a
device or emulator image is actually available - no
completion time promised.

## Slice 89 - Remaining-gap classification audit: Branch B (audit-only) (2026-12-16)

Audit-first verdict: Branch B. An inventory of every
remaining carried limit across shipped code, this audit doc
and the test inventory found NO unblocked bounded code slice
genuinely backed by existing core/transports (category (a)
is empty), so no shipped behaviour changed in this slice.
Evidence for the empty (a) set: a TODO/FIXME scan of
first-party shipped sources (main/python .py, main/java .kt,
scripts .sh; the vendored llama.cpp tree is upstream code)
finds no actionable marker; a not-wired/not-backed scan finds only the honest
limit statements classified below; and the last bounded
panel/token gaps in this pattern were already shipped
(Slice 85 import Project/Shared picker, Slice 87 muted token
#FF8D8D9A, Slice 88 learning Project/Shared picker). No
guard was weakened and no guard edit was needed. New
test_beast_slice89.py (11 tests, wired into
.github/workflows/android-build.yml directly after slice88)
locks this classification and the honest limit strings.

Classification (one primary gate each; evidence in code):

1. Per-agent independent execution - (c) owner-decision gated.
   agent_roster.py:20-22 and :44-47 state per-agent
   independent execution is NOT backed and never claimed;
   the bridge installs executor=None (android_bridge.py:
   212-214, :230) so a gateway-allowed check honestly
   returns executor_unavailable (:513-517 of agent_roster).
   The core already accepts an optional host executor, so
   this becomes a bounded slice only after Rizvi decides
   whether specialist-originated execution may run through
   main Jumi's gated path, and under what limits.

2. Cloud relay - (c) owner-decision gated. lan_pairing.py:
   21-22: "Cloud relay intentionally not built: needs
   account/server commitments outside local-first." The
   shipped network.py is deliberately a local permission
   book only (no sockets/transport). Building a relay needs
   Rizvi's account/server/trust/hosting decision first.
   Peer E2E itself (peer_e2e.py, Slice 69/83) is shipped for
   configured+pinned peers only; plain sync is never
   labelled encrypted and local chat is not E2E
   (strings.xml peere2e_intro).

3. Pixel / two-phone / device proof - (b) device-gated.
   Cheap recheck this slice: adb devices empty (0 attached),
   the workspace android-sdk has build-tools/cmdline-tools/
   licenses/platform-tools/platforms but NO emulator package
   and NO system-images, disk 387 MB free of 24 GB (99%
   used). No install was attempted and no fake screenshot
   was made. Live two-device and on-device proof exist only
   as simulation/source-contract tests plus CI APK compile.

4. Durable secret custody - (c) owner-decision gated
   (primary), (b) device-gated for proof afterwards.
   secure_input.py:22 states durable secrets are REFUSED
   (no_secure_custody) because Jumi has no Android
   Keystore-backed custody and this box must not invent
   one; :239 returns that refusal. Designing real custody
   is a platform/security decision for Rizvi, and its
   behaviour would still need on-device proof.

5. English ASR - (c) owner-decision gated on a licensed
   exact source, (d) model/disk gated secondary.
   fetch_deps.sh:87-88: whisper-small.en is INTENTIONALLY
   NOT FETCHED because no license is stated at its exact
   download source; the licensed k2-fsa tarball is
   635693775 bytes compressed (fetch_deps.sh:99-107) and
   would grow the full APK by roughly 700 MB+, against
   387 MB free disk here. The bundled notices gate is
   intact (must not ship in a public APK until resolved).

6. Jumi^2 model slot and training - (d) model/disk gated.
   on_device_llm.py:3-6 is an HONEST slot and loaded=True
   only with a runner, a valid manifest and the model file
   present (:55, :108); ChaquopyVoiceTransport.kt:127,146
   keep the slot empty until runner + weights exist
   (loaded=False in shipped state). Rizvi already staged
   training/installation for later, after the architecture.

7. Background/daily learning scheduling - (c)
   owner-decision gated if ever wanted. Shipped state is
   honest session_time only: daily_learning.py:57
   TRIGGER = "session_time" with no WorkManager/
   AlarmManager scheduler (:14-15), and preview copy says
   "(session time)" (strings.xml learning_status_preview).
   No background/daily/24h claim exists or was added.

Local counts (uv pytest==8.3.4 + cryptography==44.0.3, from
platform/android-voice): slice89 11 passed; changed-neighbour
set (89+88+86+87+81+85+74) 82 passed; neighbours numeric
slice58-89 361 passed / 32 files; full exact-CI workflow
list 1015 passed / 94 files (baseline pre-edit 1004/93).

Device proof carried forward, rechecked cheaply only (see
classification item 3): no attached device, no emulator
package, no system-images, disk 387 MB free. No install, no
concept render, no fake screenshot, and no device/Pixel/
works-on-phone claim. Proof here is source-contract tests
plus CI APK compile only.

INTEGRATION VERDICT Slice 89: NONE integrated. No upstream
code used and no new dependency; THIRD_PARTY_NOTICES.md
byte-identical (324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106,
root == asset), exactly one .handle( in MainActivity and
MotionFeel. count 7 unchanged, jumi_text_muted stays
#FF8D8D9A and Secondary stays #A7A7B3, no motion on
permission/secure surfaces, sole default-deny gateway
unchanged. Carried limits unchanged: per-agent independent
execution NOT backed (executor_unavailable); peer E2E
configured+pinned only, plain never encrypted-labelled,
local chat NOT E2E, Cloud relay NOT built, no two-phone/
Pixel proof; durable custody refused no_secure_custody
(sheet not in normal flow); learning session_time only (no
background/daily claim); EN ASR gated 635693775 bytes;
Jumi^2 loaded=False.

Owner decisions still needed (for Main's eventual single
end-of-work message under the owner's no-small-updates
rule, not sent per-slice): (b) a real Pixel/device or an
emulator image for install + screenshot/log proof, two
devices for two-phone proof; (c) cloud-relay account/server/
trust model, specialist-executor scope for per-agent
execution, Keystore-backed durable-custody design, a
licensed exact EN ASR source/file, and background learning
scheduling only if ever wanted; (d) Jumi^2 training/install
later (already owner-staged) and disk/build room for the
635693775-byte EN ASR tarball if that gate opens. No
unblocked bounded slice remains after Slice 89: the next
bounded slice is whichever (c) decision Rizvi picks first,
or device proof when a device/emulator image is actually
available. No completion time promised.

Owner words verbatim preserved incl "A: #8D8D9A recommended
bosao", "amke choto khato update ar dite hbe na akbare kaj
end kore msg dio ar problem hole tmra solve kore nio ami
portesi", "kaj ki baki ase akhono kno hoi nai", "hermes open
claw theke niso", "banaba bolte age code dekhe then ki
change kora lage kore then add korbe numi te", "open bot
theke nio", "valo motion graphics usr korio gpt level er",
"motion design thakbe gpy 6.3astra er moto" ("gpy 6.3astra"
kept unexpanded, never guessed), "harmes open claw theke
oder jinish dulo dekhe rakho then amder moto kore
inspiration niye architecture banao", "taholei to hoi jodi
copy ba phoen e support na hoi", "jumi hermes er moto
regular shikhbe daily shikhte thakbe hermes theke aro valo
jinish nao open ckaw thekeo valo jinsih nao jar jonnh
famoous aro open source cide theke nao".

## Slice 90 - Explicit plain-sync marker: plain is labelled plain (2026-12-16)

On top of slice 89 (ff4f6648245a7c3e5f7d5fe03f0b67c9b517bdf2),
feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Built from
the CEO Network audit at the same HEAD (code inspected first,
then changed): gap (a) was that a book-less legacy plain sync
carried NO e2e field, so plain was distinguished on the wire
only by absence - a receiver-side downgrade ambiguity. This
slice closes exactly that gap and nothing wider: no custody,
cloud-relay, link-pairing, gate or device claim changes.

Shipped changes (jumi_runtime only):

- orchestrator.py maker, book-less plain branch: body now adds
  "e2e": 0 - an explicit plain-sync marker. The sync is
  labelled plain on the wire, never encrypted. The
  configured peer_e2e_book branch is unchanged: it encrypts
  (e2e 1) or returns the failure reason and sends NOTHING; it
  can never fall back to, or emit, e2e 0.
- orchestrator.py receiver (sync kind): exact int 1 keeps the
  Slice 69 decrypt-only path (now via a type check, so true
  and 1.0 no longer enter it); exact int 0 is explicit plain;
  an absent marker keeps the pre-90 legacy import; every
  other present marker (2, "1", 1.0, true/false, null, -1,
  "0") is bad_envelope with nothing stored - never a silent
  plaintext downgrade. Scope must still be "project":
  Personal never traverses at maker or receiver.
- android_bridge.py peer_e2e_status gains transport_mode:
  plain_legacy when no book is installed
  (_peer_e2e_no_book carries it), e2e_configured when a book
  is configured and available, unavailable when a configured
  book reports unavailable; the register_peer_e2e_key
  exception branch (configured override) forces unavailable
  instead of inheriting plain_legacy.
- Deliberately UNCHANGED, with reason: _peer_e2e_panel_flat /
  peer_e2e_panel_status (Slice 84 exact-shape test and the
  Kotlin PeerE2ePanelReply flat parser freeze that shape -
  transport_mode must not ride there), and _shared_result /
  the sync_shared_project reply (one helper serves every
  lifecycle kind, exact-shape neighbours exist). Per-envelope
  honesty for a sync is the body marker itself (1 encrypted /
  0 explicit plain); transport_mode is a status-only signal.
- test_beast_slice69.py legacy assertion updated from
  `"e2e" not in body` to the Slice 90 expectation
  (body e2e == 0, exact int).

AndroidManifest sub-check (audit gap (d) unverified sub-item,
closed locally at ff4f664): QrScanActivity is declared
android:exported="false"; the only intent-filters are
MainActivity MAIN/LAUNCHER, JumiVoiceInteractionService
VOICE_INTERACTION and JumiRecognitionService
SPEECH_RECOGNITION - no VIEW/BROWSABLE/scheme deep link
exists. Link pairing remains NOT built: "link" today is a
manually typed LAN URL or copied envelope text, and the QR
payload is raw envelope JSON, not a URL.

Tests (local, pinned pytest 8.3.4 + cryptography 44.0.3
via uv - the same pins as the workflow): slice90 13 passed;
changed neighbours slice58+64+69+83+84+89 = 71 passed (84
passed with slice90 in the same run); full exact-CI workflow
list 1028 passed / 95 files (baseline pre-edit 1015/94).
git diff --check clean; secret scan of the change clean;
THIRD_PARTY_NOTICES.md unchanged (no dependency changed).

INTEGRATION VERDICT Slice 90: NONE integrated. No upstream
code used and no new dependency; THIRD_PARTY_NOTICES.md
byte-identical (324932 bytes, sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106,
root == asset), exactly one .handle( in MainActivity and
MotionFeel. count 7 unchanged, jumi_text_muted stays
#FF8D8D9A and Secondary stays #A7A7B3, no motion on
permission/secure surfaces, sole default-deny gateway
unchanged. Carried limits unchanged: peer E2E
configured+pinned only, plain never encrypted-labelled (now
explicit e2e 0 on the wire), local chat is not E2E,
private-key custody still a 0600 app-private file NOT
Keystore-backed (owner-decision gated), Cloud relay NOT
built (owner decision), no link pairing, per-agent
execution still executor_unavailable, learning session_time
only, EN ASR gated, Jumi^2 loaded=False. Device proof: still
zero - no Pixel install, no camera scan loop, no two-phone
LAN/pin exchange, no screenshot/log evidence, so no
two-phone or works-on-phone claim. Simulated in-process and
loopback tests remain simulation only.

Owner decisions still needed before those gated items can
genuinely complete (not faked here): Keystore-backed custody
design; cloud-relay account/server/trust/hosting model;
tap-link pairing format; two real devices for two-phone
proof. Owner words for this slice preserved verbatim:
"ja ja hoi nai ta ta iron hand e complete korte hbe", "ar
kaje faki jeno na dey employees ra ata kheyal rakhio".

## Slice 91 - Learning recall + restart idempotency: proven bugs fixed (2026-12-16)

On top of slice 90 (ae8940af8fb5a210d7e2b1b56432ad00c667daf6,
tree c6aa7cc2ab7d89f1a2c5be90a28473f1b01251e1); main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Trigger for
this slice: CEO QA verification at ae8940af proved two learning
defects with runnable tests (learned Personal stored but never
recalled into prompt context; consolidation duplicated rows
after bridge reset / service recreate because candidate keys
lived only in a RAM set). This slice fixes exactly those two,
nothing else. Not a device claim: no Pixel/device proof, no
two-phone proof, Jumi^2 loaded=False, EN ASR still gated.

Fix 1 - Personal recall (orchestrator.py): learned Personal
items are written only to the scoped store, while prompt
context recalled Personal from the legacy store and
_scoped_context_block excluded Personal assuming legacy
carried it. _scoped_context_block now takes the turn query
and also admits PERSONAL rows under build_context's own
guards: gateway personal-read allowed (denied/faulting =
excluded, fail closed), deduplicated against the legacy
texts actually rendered this turn (same owner/query/limit=5).
Turn-mirrored Personal therefore still appears exactly once
via legacy (slice51 assertion holds), learned Personal
appears once via the scoped block, and delete/edit of a
learned Personal item removes it from recall immediately
(single source of truth, no legacy mirror to leak). The
mirror-at-consolidate alternative was rejected on inspection:
delete_learned/edit_learned have no legacy-side removal, so
mirroring would resurrect deleted text through legacy recall.
Project/Shared/Temporary recall unchanged; Personal never
widened (owner-only visibility unchanged).

Fix 2 - restart-safe idempotency (memory.py + daily_learning.py):
ScopedMemoryStore now carries learning candidate-key custody
(sha256 candidate key -> owner/scope/project/entry id; hashes
only, never entry text, bounded at 8192 keys oldest-first),
exported/imported with the snapshot (absent in pre-91 snapshots
= empty; strictly validated fail-closed when present).
DailyLearningService._execute dedups BEFORE writing via, in
order: the same-service RAM key set (unchanged), store custody
(survives bridge reset / service recreate over the same store;
deleted keys stay as detached tombstones, edited keys retarget
to the replacement row), and an existing-row fingerprint
backstop (sha256 over owner/scope/destination params/source/
text, compared as digests) that covers rows restored from a
pre-91 snapshot without custody. Matched rows are adopted into
_key_by_entry, so a recreated service can list/inspect its
existing learned items again. clear(owner) prunes custody with
the rows, and dropping the books (fresh store) drops custody
with them - re-storing after a genuine books drop is
acceptable by design and is tested as such.

Changed files: memory.py (custody + export/import + clear
prune), daily_learning.py (fingerprint + custody use in
_execute/delete/edit, honest docstring), orchestrator.py
(personal scoped-block admission), new
test_beast_slice91.py, workflow CI line after slice90, this
audit section. No bridge/Kotlin change (L1 surface still not
shipped, still owner-gated), no new dependency.

Tests (local, pinned pytest 8.3.4 + cryptography 44.0.3 via
uv - the same pins as the workflow): slice91 15 passed;
neighbours slice48+51+52+56+62+71+74+81+84+85+88+89+90 = 196
passed (incl. CEO minimum 51/74/81/84/88/89/90); full exact-CI
workflow list 1043 passed / 96 files (baseline pre-edit
1028/95). git diff --check clean; secret scan
of the change clean; THIRD_PARTY_NOTICES.md unchanged (no
dependency changed), byte-identical 324932 bytes sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106
(root == asset), exactly one .handle( in MainActivity.

INTEGRATION VERDICT Slice 91: NONE integrated. No Hermes or
OpenClaw code used (pattern-only verdicts from slice 73 stand);
no upstream code copied; this is original Jumi code fixing two
proven defects in shipped seams. Carried limits unchanged:
learning session_time only (no daily/background claim),
per-agent execution still executor_unavailable behind the main
gateway, peer E2E configured+pinned only with plain labelled
e2e 0, cloud relay NOT built, no link pairing, durable secure
custody still bounded one-time/no Keystore (owner-decision
gated), EN ASR gated, Jumi^2 loaded=False. Device proof: still
zero - no Pixel install or screenshot/log evidence, so no
works-on-phone, Grok-beat or two-phone claim. Grok-level
remains the target, not a proven result.

Owner decisions still needed before gated items can genuinely
complete (not faked here): Keystore custody design; cloud
relay + link-pairing format; per-agent execution scope;
opening L1/T1/T2 learning/tool candidates; real device(s) for
proof; licensed EN ASR source + disk; Jumi^2 staging later.
Owner words for this phase preserved verbatim: "ja ja hoi nai
ta ta iron hand e complete korte hbe", "ar kaje faki jeno na
dey employees ra ata kheyal rakhio".

## Slice 92 - Multiagent executor contract hardening: executed only on verified success (2026-12-16)

On top of slice 91 (872869c72a8625b8b9a8fcfe51ba2957df9648b6);
main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Trigger:
the Engineer 3 per-agent execution audit proved
request_execution returned executed=True / reason=ok for ANY
executor return value, including BLOCKED and
NEEDS_CONFIRMATION results - a fake-success risk the moment any
executor is wired. This slice hardens exactly that contract and
nothing wider: no new tool handler, no per-agent execution
claim, no instruction-to-model/prompt wiring, no visual
picker/UI work, no principal/grant redesign. Those remain
owner-decision gated as audited. Not a device claim: no
Pixel/device proof, Jumi^2 loaded=False.

Contract change (agent_roster.py): executed=True is now returned
ONLY on a verified success result - an Outcome/dict with status
succeeded/success/ok and no explicit verified=False or ok=False,
or a dict with both verified=True and ok=True and no failure
status. BLOCKED yields executor_blocked, NEEDS_CONFIRMATION
yields executor_needs_confirmation, failed/refused/denied yield
executor_failed / executor_refused / executor_denied, PARTIAL
yields executor_partial, tool_unmapped stays tool_unmapped, and
every other unverified shape (including the legacy
{"executed_by": ...} dict alone, None, non-dict returns, and
success-marked results contradicted by verified=False/ok=False)
yields executor_unverified, always with executed=False,
allowed=True (the gateway allowed it; nothing executed), the
descriptor, and the raw result. An executor that raises yields
executor_error with executed=False and no exception text in the
reason, result or audit. Reasons are fixed tokens from a small
status vocabulary; arbitrary executor text is never echoed.
Audit stays metadata-only (role/outcome/reason; never name,
instruction or task text) on success, failure and error paths.

Stub-vs-None decision: bridge keeps executor=None, deliberately.
Evidence inspected before deciding: AgentRosterService
.status_dict derives executor_wired from
``self._executor is not None`` (agent_roster.py);
android_bridge._agent_roster_flat copies it as executor_wired;
Kotlin (JumiRuntime / ChaquopyVoiceTransport) parses it into
executorWired; MainActivity prints it via agent_status_line
("Specialist executor wired: %3$s", default false in
JumiCoreBridge). Installing even an honest tool_unmapped stub
would flip executor_wired to true on every shipped surface and
falsely claim a wired specialist executor. The hardened
contract is therefore proven with spy executors in tests only;
no executor is installed in the bridge. If status honesty
cannot be preserved with a stub, keep executor=None - it cannot
(role above), so None stands.

Preserved fail-closed preflight: disabled specialist,
task_not_assigned, agent_not_found, no_gateway, gateway denial
(revoked stub) and microphone no_grant_pathway (real gateway)
never call the executor (spy call count 0, tested per path).

Existing-expectation updates (intentional, documented here):
test_beast_slice75.py and test_beast_slice77.py spy executors
now return the verified-success shape
{"status": "succeeded", "verified": true, "ok": true,
"executed_by": "main_jumi"} instead of the bare legacy shape.
Their assertions (allowed reaches only the main executor,
instruction only after gate allow) are unchanged. A new slice92
test pins that the legacy bare shape now yields
executed=false / executor_unverified.

Tests (local, pinned pytest 8.3.4 + cryptography 44.0.3 via
uv - the same pins as the workflow): slice92 13 passed;
neighbours slice62+75+77+79+80+89+91 = 88 passed; full
exact-CI workflow list 1056 passed / 97 files (baseline
pre-edit 1043/96, +13 tests/+1 file). git diff --check clean;
secret scan
of the change clean; THIRD_PARTY_NOTICES.md unchanged (no
dependency changed), byte-identical 324932 bytes sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106
(root == asset), exactly one .handle( in MainActivity.

INTEGRATION VERDICT Slice 92: NONE integrated. No upstream
code used and no new dependency; this is original Jumi code
hardening a shipped seam, with the Slice 75/73 pattern-only
verdicts standing. Carried limits unchanged: per-agent
execution still executor_unavailable on the shipped surface
(executor=None, executor_wired=false everywhere), specialists
remain role labels over the one gated main-Jumi path, learning
session_time only, peer E2E configured+pinned only with plain
labelled e2e 0, cloud relay NOT built, no link pairing, durable
secure custody still bounded one-time/no Keystore
(owner-decision gated), EN ASR gated, Jumi^2 loaded=False.
Device proof: still zero - no Pixel install or screenshot/log
evidence, so no works-on-phone, Grok-beat or two-phone claim.
Grok-level remains the target, not a proven result.

Owner decisions still needed before gated items can genuinely
complete (not faked here): per-agent execution scope (first
bounded task/resource/capability, principal model,
instruction-to-model, visual picker); Keystore custody design;
cloud relay + link-pairing format; opening L1/T1/T2
learning/tool candidates; real device(s) for proof; licensed
EN ASR source + disk; Jumi^2 staging later. Owner words for
this phase preserved verbatim: "ja ja hoi nai ta ta iron hand e
complete korte hbe", "ar kaje faki jeno na dey employees ra ata
kheyal rakhio".

## Slice 93 - Learned items manageable on the panel: inspect/list/edit/delete surfaced (2026-12-16)

On top of slice 92 (cdf3c17ee75319d9f7bb04331865a678c4e0db29);
main 5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Trigger:
the Engineer 4 learning audit (candidate L1) proved the shipped
core learned inspect/list/edit/delete surfaces existed only as
DailyLearningService methods with test callers - no bridge host
function and no Kotlin caller, so the owner could not see, fix
or remove what Jumi had learned about them on their own phone.
This slice surfaces exactly those core operations through
host-invoked bridge functions and the existing details-panel
learning section, and hardens the core qualification first so
the new surface cannot be a superficial wiring. No new trigger,
no auto-apply, no producer change (L2 stays gated): learning
remains session_time only, preview/confirm/deny unchanged.
Not a device claim: no Pixel/device proof, Jumi^2 loaded=False.

Core qualification hardening (daily_learning.py, memory.py):
pre-slice-93 list_learned filtered only by the RAM key map
(empty after a service recreate / bridge reset until a
re-learn adoption) and inspect/edit/delete accepted any
owner-visible entry. Now a row qualifies only if it is the
owner's own learned row: RAM-known, custody-linked for that
owner in the scoped store (Slice 91 hash-only custody bounds
8192), or a restored pre-slice-91 row carrying the learning:
source prefix. Custody-linked rows are adopted back into RAM
on first discovery, so a recreated service lists learned items
without any re-learn. Wrong-owner (including a peer-owned but
visible row), non-learned manual/chat rows and unknown ids
fail closed (not_found / False) and store nothing.

No-resurrection uniform rules: deleted and edited-away rows
record a hash-only row-fingerprint tombstone (sha256 over the
row fields, bound to owner/scope/project, bounded 8192
oldest-first, pruned by clear(owner), strictly exported and
imported - absent in older snapshots means empty). This closes
the custody-less legacy-row hole: a restored pre-slice-91 row
has no candidate key to tombstone or retarget, so its
fingerprint is the only stable identity. _execute now treats
a fingerprint-tombstone hit as a duplicate, exactly like a
custody hit. Slice 91 semantics otherwise stand, including
the honest limit: a genuine books-drop (clear / fresh store)
still allows a later re-store by design.

Bridge (android_bridge.py): daily_learned_list /
daily_learned_inspect / daily_learned_edit (deliberately no
destination argument - scope cannot be widened from the panel)
/ daily_learned_delete are host-only functions appended after
the slice 81 learning surfaces. Entry ids are validated at the
boundary (bool, negative, non-digit string, float and None are
bad_entry_id). Replies extend the slice 81 flat-scalar
DailyLearningReply shape with entry_id, previous_entry_id,
learned_items_count, text, source and items_text; every reply
value stays str/int/bool, handler exceptions become flat fail
dicts, and nothing raises into Kotlin. Successful edit/delete
call persist_shared_books() like confirm, so the shared book
never keeps a deleted or pre-edit row.

Kotlin (JumiCoreBridge.kt, ChaquopyVoiceTransport.kt,
JumiRuntime.kt, MainActivity.kt, strings.xml): DailyLearning
Reply gains the five fields with defaults; the transport seam
gains default-unavailable dailyLearned* methods implemented in
both transports with parser parity (the Python function names
live only in the transports, never in MainActivity). Panel
controls sit inside the existing learning section after
learningStatusText and before the activity log button, with a
separate non-selectable learningManagedText view; delete uses
an AlertDialog confirmation like delete-all; showDetails also
loads the learned list. 48dp targets, word status labels (not
colour-only), no motion added on this surface, exactly one
.handle( in MainActivity and MotionFeel. count 7 preserved.
The chat handle path is untouched and cannot reach
inspect/edit/delete (source-contract plus behavioural tests).

Existing-expectation updates (intentional,
documented here): the muted-token inventories in
test_beast_slice86.py, test_beast_slice87.py and
test_beast_slice88.py bumped 35 -> 38 total
(MainActivity 32 -> 35) with disclosed Slice 93
comments - the three new learned-manage panel text
colours reuse the same jumi_text_muted token, whose
value is unchanged (#FF8D8D9A). This mirrors the
Slice 88 disclosed bump (32 -> 35) recorded in those
same tests; no other assertion in them changes.

Privacy boundaries: learned text is shown only to the owner on
their own phone panel - that display is the feature. Audit
rows stay metadata-only (kind/trigger/destination/outcome/
counts; never learned text, credentials or activity ids,
tested). The credential-like refusal applies to edits exactly
as to consolidation, refused edits store nothing, destination
and scope are preserved exactly on edit (Personal never
widened, Shared never silent), and peer sync surfaces are
untouched by this slice. status_dict learned_count semantics
are unchanged (RAM learned keys; adoption adds keys when rows
are discovered); live panel counts ride on learned_items_count.

Tests (local, pinned pytest 8.3.4 + cryptography 44.0.3 via
uv - the same pins as the workflow): slice93 13 passed;
neighbours slice48+51+62+74+81+84+88+89+90+91+92 = 162
passed; full exact-CI workflow list 1069 passed / 98
files (baseline pre-edit 1056/97, +13 tests/+1 file).
The slice86/87/88 muted-inventory bumps above were
verified in the same full run.
git diff --check clean;
secret scan of the change clean (only the intentional
fake credential sentinel in the new tests, the same
pattern shipped in slice 74);
THIRD_PARTY_NOTICES.md unchanged (no dependency changed),
byte-identical 324932 bytes sha256
b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106
(root == asset), exactly one .handle( in MainActivity.

INTEGRATION VERDICT Slice 93: NONE integrated. No upstream
code used and no new dependency; this is original Jumi code
surfacing a shipped core seam inside Jumi's own session_time
preview/confirm rules, with the Slice 73/91 Hermes/OpenClaw
pattern-only verdicts standing. Carried limits unchanged:
per-agent execution still executor_unavailable on the shipped
surface (executor=None, executor_wired=false everywhere),
learning session_time only with no producer or background
mode, peer E2E configured+pinned only with plain labelled
e2e 0, cloud relay NOT built, no link pairing, durable secure
custody still bounded one-time/no Keystore (owner-decision
gated), EN ASR gated, Jumi^2 loaded=False. Device proof:
still zero - no Pixel install or screenshot/log evidence, so
no works-on-phone, Grok-beat or two-phone claim. Grok-level
remains the target, not a proven result.

Owner decisions still needed before gated items can genuinely
complete (not faked here): Keystore custody design; cloud
relay + link-pairing format; per-agent execution scope (first
bounded task/resource/capability, principal model,
instruction-to-model, visual picker); first real tool surface
(T2); L2 producer definitions (user_correction /
confirmed_preference) and T1 multi-arg recording seam;
real device(s) for proof; licensed EN ASR source + disk;
Jumi^2 staging later. Owner words for this phase preserved
verbatim: "ja ja hoi nai ta ta iron hand e complete korte
hbe", "ar kaje faki jeno na dey employees ra ata kheyal
rakhio".

CI correction to Slice 93 (2026-12-16): CI run 49835110411 at
2e2dc875f6620254a62a729b96c71ea99c4f4228 had Python runtime tests
and Kotlin unit tests pass, but both Assemble debug APK and
Assemble lite APK failed in compileDebugKotlin with exactly:
MainActivity.kt:1663:44 Unresolved reference: setText and
MainActivity.kt:1673:47 Unresolved reference: setText. The cause
was Slice 93 panel code calling setText on EditText.text
(Editable), which has no setText; this is a proven code defect,
not a transient fetch failure. Minimal fix in follow-up commit:
call setText on the EditText views themselves
(learningEditInput.setText(reply.text),
learningEntryIdInput.setText(...)), matching the shipped
SharedProjectsActivity pattern, and add source-contract asserts
for that form (and against ".text.setText(") in
test_beast_slice93.py. Local re-verification after the fix:
slice93 13 passed; expanded neighbours
48+51+62+70+74+81+84+86+87+88+89+90+91+92+93 = 207 passed;
full exact-CI workflow list 1069 passed / 98 files.
Local APK assemble was not launched: the work machine reports
only ~357 MB free disk (99% used) although JDK 17, the Android
SDK and a Gradle cache are present, so CI remains the APK proof
gate. THIRD_PARTY_NOTICES.md unchanged, exactly one .handle(
in MainActivity, MotionFeel. count 7, session_time only.
Not a device claim.

## Slice 94 - Explicit specialist-executor wiring over the one gated path (2026-12-17)

Base: slice 93 fix HEAD
7d7f2d69b0089bfb3b6357d8cca0ccbedfbd6710 (CI run 49865566461
attempt 1, 4/4; 1069 passed / 98 files), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Owner decision
verbatim (17 Dec 2026): "Explicit wiring Slice 94 banao". Owner
process preserved verbatim: "banaba bolte age code dekhe then ki
change kora lage kore then add korbe numi te" - code inspected
first, the required changes made for slice-92 semantics/license/
phone-fit, then added to Jumi.

External proposal review (read-only, rejected as-is): Teamily
patch slice90_proposal_ff4f664.patch, 39911 bytes, sha256
cb5463a78339212c1945cc4a06651dd7cea40177e6c5e3180450f5d20189406,
stale base ff4f6648245a7c3e5f7d5fe03f0b67c9b517bdf2, net 8 files
+458/-7. Verdict: core idea sound (existing
Orchestrator.execute_verified path, preflight untouched) but the
bytes regress slice 92 (partial mapped to executed=true, outcome
reason echoed verbatim, books-installed guard omitted, missing
executed key defaulting true), flip executor_wired globally via a
constructor auto-wire default, collide with accepted slice 90
network numbering (ae8940a), and conflict on current HEAD at the
workflow, agent_roster.py, and test_beast_slice90.py. No external
commit was pushed or applied; the external agent sandbox commits
stay outside this repo.

Adapted slice 94 (original Jumi-native code; upstream NONE
integrated; no new dependency; THIRD_PARTY_NOTICES.md unchanged):

- New specialist_executor.py: TASK_TOOL/ROLE_TOOLS allowlists
  (voice -> word_count; memory/chat -> word_count or send_note per
  task; file/photo/browser -> unmapped). Routing only through
  Orchestrator.execute_verified (manifest -> default-deny gateway
  -> allowlisted handler -> verifier). Fixes vs the proposal:
  PARTIAL maps to executor_partial with executed=false (never
  success); BLOCKED -> executor_blocked; NEEDS_CONFIRMATION ->
  executor_needs_confirmation; all reasons are fixed tokens with
  no verbatim outcome-reason echo; default_orchestrator carries the
  books-installed None-guard mirroring
  android_bridge._shared_lifecycle_orchestrator, so absent books
  fail closed instead of constructing a RAM-default Orchestrator.
  send_note CONFIRM stays needs_confirmation, never auto-confirmed.
  No shell/socket/filesystem/network surface.
- agent_roster.py: slice-92 _executor_verified_success semantics
  preserved in full (executed=true only on verified success;
  missing-key/legacy/None/non-dict/contradictory/failure results
  and executor exceptions all executed=false with fixed reasons;
  no executed-trust passthrough, no default-true). Fail-closed
  preflight untouched (disabled/unassigned/no-gateway/
  gateway-deny/mic-contacts no-grant never call the executor).
  Docstring gains the slice-94 explicit-wiring paragraph;
  per-agent independent execution (own principal) is still NOT
  backed.
- Explicit bridge wiring (the approved design, NOT auto-wire):
  android_bridge._new_roster_service supplies
  SpecialistExecutor(orchestrator_getter=_roster_orchestrator);
  _roster_orchestrator mirrors the shared-lifecycle books guard +
  ledger mirroring and builds via default_orchestrator with
  bridge-matching kwargs. AgentRosterService constructor default
  stays executor=None = nothing runs, so executor_wired is true
  only because this host wiring is real, and the full status chain
  (agent_roster status_dict -> bridge flat copy ->
  ChaquopyVoiceTransport/JumiRuntime executorWired -> MainActivity
  status line) stays honest: wired for the allowlisted gated
  tasks, while file/photo/browser tasks remain unavailable per
  task (tool_unmapped) and book-absent installs return unavailable.
  Auto-wire default inversion (None means runs, wired/Yes on every
  surface regardless of role) was explicitly NOT chosen.
- Renumbering: test_beast_slice94.py + workflow slice94 line after
  slice93 (accepted slice 90 network test untouched). Disclosed
  expectation updates where explicit wiring genuinely backs new
  values: slice79 bridge executor_wired/execute + bridge-source
  assertions, slice89 and slice92 bridge-source assertions. Slice
  92 spy/semantics tests and slice75/80 direct-service tests are
  unchanged in substance; constructor executor=None ->
  executor_unavailable/executor_wired=false is still proven.

Tests: test_beast_slice94.py (14 tests) proves verified-success-
only execution (fake + real Orchestrator), partial/blocked/
needs_confirmation/failure fixed tokens with no reason echo,
send_note CONFIRM, exception/missing-key fail-closed, preflight
spy==0 at the orchestrator, constructor-None default vs explicit
wiring, books-absent guard, bridge end-to-end over installed
books (voice executes; file role tool_unmapped), metadata-only
audit, and standing guards (notices byte-identical, one
.handle(, MotionFeel count 7). Neighbours slice75/77/79/80/89/90/
92/93 and the full exact-CI list were re-run for this slice; see
the slice report for exact counts.

Hard invariants unchanged: default-deny gateway sole authority;
metadata-only audit (no name/instruction/task text); DENY never
widened; Personal never widened to Project/Shared; Shared never
silent; learning session_time only; plain sync never labelled
encrypted; no new tool handler beyond allowlisted
word_count/send_note via execute_verified; no
instruction-to-model wiring, visual picker, or grant redesign.
No device/Pixel proof, no independent per-agent execution beyond
allowlisted gated tasks backed by these tests, no Grok-beat or
multi-agent-working claim. Remaining gated (owner decisions
unchanged): Keystore custody design, cloud relay + link pairing,
first real tool surface beyond the shipped allowlist, L2
producers, real device(s), licensed EN ASR + disk, Jumi^2 later.

## Slice 95 - Custody contract, pairing link, learning-schedule design (2026-12-17)

Base: feat/jumi-beast-architecture HEAD
`1b0016daa107dba27601d36e489a776ac26d0352` (Slice 94), parent
`7d7f2d69b0089bfb3b6357d8cca0ccbedfbd6710`. main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. Adapted
slice (owner-approved 17 Dec 2026: "Adapted Slice 95 banano - dui
vul thik kore feat-e push + CI"): feat branch only, main untouched,
remote CI is the proof gate - not a device claim.

External proposal review (rejected as-is, then adapted): Teamily
patch, 42182 bytes, sha256
2f8a59a0e6b1e6d303ee76792c15fa15fa13915f8d3b6e52193871e5e91ecb70,
external local commit
9fc8a62928417adc457fb92fbffac94ecb5390b5 on the exact Slice 94
base above. The patch applied cleanly, its 12-test / 1095-test
claims reproduced locally, and THIRD_PARTY_NOTICES.md stayed
byte-identical - but two findings blocked as-is acceptance:
(1) pairing decode accepted any JSON object (e.g. a plain
{"hello":"world"}) instead of requiring
PairingBook.parse_envelope; (2) the durable submit path handed the
value to its consumer once and never called custody.put, so a
durable secret would have been silently lost (never stored) once
owner decisions were closed. Both are fixed in this adapted slice
below; no external commit was pushed or applied as-is. Upstream
NONE integrated; THIRD_PARTY_NOTICES.md unchanged.


Owner process preserved: "banaba bolte age code dekhe then ki
change kora lage kore then add korbe numi te" - the existing
secure_input.py, pairing.py, daily_learning.py, skills.py,
tool_registry.py, agent_roster.py and specialist_executor.py were
read first, then the smallest honest additions were made.

### 1. Secure box / Keystore custody - contract + honest refusal

- `secure_custody.py` (new): `CustodyBackend` protocol,
  `CustodyRegistry` (at most one backend; refuses anything whose
  `keystore_backed` is not explicitly True with
  `not_keystore_backed`), `OWNER_DECISIONS` (three OPEN decisions:
  unlock_policy, backup_recovery, allowed_secret_types),
  `PROPOSED_DURABLE_TYPES` (site_bound_service_login, api_key -
  proposed only), `durable_allowed()` (False while any decision is
  OPEN), `SHIPPED_CUSTODY` (no backend registered).
- `secure_input.py`: `SecureInputBox` accepts an optional `custody`
  registry; a durable secret is allowed only when
  `durable_allowed(custody)` is True. The shipped box passes
  custody=None, so durable secrets stay refused with
  `no_secure_custody`. One-time codes unchanged. Adapted fix:
  `submit()` for a durable secret rechecks `durable_allowed`,
  requires a `keystore_backed is True` backend with a callable
  `put`, and stores via `backend.put(kind, destination, value)`
  BEFORE the consumer runs; a storage failure (or a missing /
  non-Keystore backend) fails closed with the fixed token
  `custody_store_failed` and the consumer is never called, and a
  consumer failure best-effort deletes the stored handle. This
  path is unreachable in shipped installs (decisions OPEN, no
  backend registered) and is proven only with an in-test fake
  Keystore backend while decisions are temporarily closed.
- `android_bridge.secure_custody_status()`: content-free status;
  shipped installs report available=False / no_secure_custody /
  keystore_backed=False. No fake custody claim: no Python-side
  "encrypted" store, no key in the same file, no hard-coded key.
- Owner decisions flagged, NOT chosen: per-use unlock/biometric vs
  session unlock; backup loss vs recovery passphrase; allowed secret
  types (proposed site-bound service login + API key only; bank,
  non-Google email password and SSN stay refused).

### 2. Jumi Network E2E + pairing - QR/link within the pinned/local model

- `pairing_link.py` (new): wraps one signed pairing envelope text in
  a `jumi://pair?e=<base64url>` link for QR/copy/file handoff.
  Strict decode (scheme, single `e` param, base64url, UTF-8 JSON
  that `PairingBook.parse_envelope` accepts - exact envelope
  fields, version, kind and typed fields; a plain JSON object is
  rejected `bad_envelope`, size cap 8192). No socket, no relay, no account, no
  server. The link is labelled `plain_handoff`, `encrypted=False`,
  `e2e=0` - never labelled encrypted. Peer E2E remains the separate
  configured+pinned path; plain sync stays `e2e:0` (Slice 90); local
  user-Jumi chat is never E2E.
- `android_bridge.pairing_link_encode/decode`: host-invoked,
  content-free descriptors.
- Cloud relay NOT built: account/server/trust/hosting model is an
  owner decision; options only, no code.

### 3. Multi-agent execution - unchanged from Slice 94

- No change to `specialist_executor.py` or `agent_roster.py` in this
  slice. Slice 94 explicit wiring and Slice 92 semantics stand:
  executed=True only on verified success; partial/blocked/
  needs_confirmation/failure/exception = executed=False with fixed
  tokens; preflight denials never call an executor; file/photo/
  browser stay tool_unmapped. No independent per-agent principal.

### 4. Hermes-style learning loop - bounded design, session_time only

- `learning_schedule.py` (new): `LearningSchedule` starts in
  `session_time`; `background_daily` is refused with
  `owner_approval_required` without explicit owner approval and,
  even with approval, returns `scheduler_not_shipped` (no scheduler
  is shipped). `BACKGROUND_DESIGN` records the bounded design
  (max_runs_per_day=1, writes require preview/confirm, Shared
  requires explicit destination, Personal scope unchanged, Deny
  stores nothing). `INVARIANTS` encodes shared_never_silent,
  personal_never_widened, deny_stores_nothing,
  preview_confirm_only_write_path.
- `android_bridge.learning_schedule_status()`: host-invoked status.
- No daily/background learning added silently.

### 5. OpenClaw / Hermes / LangGraph / Goose / OpenBot - NONE integrated

- No upstream code copied, no new dependency, THIRD_PARTY_NOTICES.md
  byte-identical (324932 bytes, sha256
  b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106).
- Prior audits stand (Slices 12/73/75/77/80): Hermes pattern-only
  (MIT, fork-notice caveat); OpenClaw incompatible (Node daemon,
  external channels); Goose incompatible (Rust desktop agent);
  LangGraph pattern-only (no package added); OpenMausBot rejected
  (enterprise license, trademark). This slice adds no new upstream
  component; all three new modules are original Jumi-native stdlib
  code. Rejected: unlimited host access, arbitrary shell,
  unrestricted paths, off-device screen/audio streaming.

### Tests

`test_beast_slice95.py` (15 tests): shipped custody honestly
unavailable; plaintext backend never registers; keystore backend
registers but OPEN decisions still block durable secrets; shipped
box refuses durable secret and allows one-time code; box with
keystore registry still refuses while decisions open; pairing link
round-trip and plain_handoff/encrypted=False/e2e=0 labels; bad-input
fail-closed; bridge link surface; learning schedule session_time
only and owner_approval_required/scheduler_not_shipped; invariants
and bridge status; guards (notices byte-identical, one `.handle(`,
MotionFeel count 7, workflow order, audit section); no
network/shell surface in the three new modules; plus the adapted
regressions - plain-JSON pairing decode rejected (`bad_envelope`,
direct and via bridge), durable submit stores through
`custody.put` before exactly one consumer call (decisions closed
only inside the test, fake backend), and a failing `put` yields
`custody_store_failed` with zero consumer calls. Local counts for
this slice are in the slice report; remote CI remains the gate.

Hard invariants unchanged: default-deny gateway sole authority;
metadata-only audit; DENY never widened; Personal never widened to
Project/Shared; Shared never silent; learning session_time only;
plain sync never labelled encrypted; no device/Pixel/two-phone
proof; no Grok-beat or works-on-phone claim. Remaining gated (owner
decisions): Keystore backend implementation + the three custody
decisions, cloud relay model, first real tool surface beyond the
allowlist, background learning approval, real device(s), licensed
EN ASR + disk, Jumi^2 later.

## Slice 96 - Pairing-link signature validation, custody fail-closed (2026-12-17)

Base: feat/jumi-beast-architecture HEAD
`bc9a1f83e149efb0e277056bd6d6757afc18e9e5` (Slice 95 adapted), parent
`1b0016daa107dba27601d36e489a776ac26d0352` (Slice 94). main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.

External chain rejected as-is: the pasted proposal commits
`9fc8a62928417adc457fb92fbffac94ecb5390b5` (Slice 95 proposal, on
`1b0016da`) and `47779a6d4f163294bc0a64b79d13c170c3a38` (Slice 96
proposal, on `9fc8a62`) were NOT applied. PATCH 1/2 on the current
base would regress both adapted Slice 95 review fixes and overwrite
the adapted 15-test suite with the 12-test proposal, so it must
never be applied on `bc9a1f8`. Most of PATCH 2/2 duplicates adapted
Slice 95 (pairing shape at decode, session_time lock). Only the two
genuinely new hardening bits below were adapted as original Jumi
code onto `bc9a1f8`; `secure_input.py` and its durable-put path from
adapted Slice 95 are untouched by this slice.

### What changed

- `pairing_link.py`: `validate_pairing_link(link, book=None)` builds
  on the adapted decoder (which already requires
  `PairingBook.parse_envelope`, so plain JSON objects fail
  `bad_envelope`), re-checks the envelope shape, and when a book is
  supplied checks the HMAC signature (`bad_signature`; a fault in
  the check fails closed). Honest caveat: without a book only the
  envelope shape is checked - signature-verified is never claimed
  then, and `PairingBook.verify_envelope` remains the full
  downstream check. Labels unchanged: plain_handoff,
  encrypted=False, e2e=0, no cloud relay, no socket, no account.
- `android_bridge.py`: `pairing_link_validate(link)` host surface
  using the installed pairing book when present (`_PAIRING_BOOK`).
  In the shipped Python-host state that book is None, so the bridge
  checks shape only there; this is stated in its docstring and
  regression-tested. Python host only - no Kotlin caller is built
  or claimed for this surface (same limit as Slice 95).
- `secure_custody.py`: `CustodyRegistry.register` reads
  `keystore_backed` inside try/except; a backend whose property
  raises is refused `not_keystore_backed` fail-closed and never
  registers (pre-fix it raised). All other register semantics,
  the shipped `no_secure_custody` refusal, the absence of any
  registered backend, and the three OPEN owner decisions are
  unchanged.
- Learning schedule unchanged: `session_time` only,
  `background_daily` refused `owner_approval_required` /
  `scheduler_not_shipped`, invariants unchanged. Slice 94/92
  multi-agent semantics unchanged.

### Tests

`test_beast_slice96.py` (11 tests: the 10 adapted from the external
proposal file plus one new bridge no-book shape-only honesty
regression): real envelope accepted with and without a book;
non-envelope JSON rejected `bad_envelope`; tampered signature
rejected `bad_signature` with a book and accepted shape-only
without one; bad links fail closed; bridge validate surface with
no installed book (shape-only, plain_handoff/encrypted=False/e2e=0,
and the tampered-link honesty regression); throwing
`keystore_backed` property refused `not_keystore_backed`; learning
schedule never leaves `session_time`; status surfaces never claim
encrypted; guards (notices byte-identical, one `.handle(`,
MotionFeel count 7, workflow order after slice95, audit section);
no network/shell surface in `pairing_link.py` / `secure_custody.py`.

### Integration verdict: NONE integrated

- No upstream code copied, no new dependency. THIRD_PARTY_NOTICES.md
  unchanged (324932 bytes, sha256
  b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106).
  Upstream OpenClaw / Hermes / LangGraph / Goose / OpenBot remain
  NONE integrated (prior pattern-only / rejected verdicts stand);
  the owner open-source install promise is therefore still
  outstanding and is not claimed fulfilled by this slice.
- Dispositions: pairing-link signature validation - integrated
  (original Jumi code); custody throwing-property fail-closed -
  integrated (original Jumi code); durable Keystore backend, cloud
  relay, background_daily scheduler - blocked-on-owner-decision,
  unchanged.

No device/Pixel/two-phone proof; no Grok-beat or works-on-phone
claim. Remaining gated (owner decisions): the three custody
decisions plus a real Keystore-backed backend, cloud relay model,
first real tool surface beyond the allowlist (file/photo/browser
stay tool_unmapped), background learning approval, Kotlin caller
wiring for the Slice 95/96 bridge surfaces, real device(s),
licensed EN ASR + disk, Jumi^2 later.

---

## Slice 97 — Hermes `agent/cache_bounds.py` integrated (MIT), design docs (adapted)

**Base:** `2aca17c75566dda3ea296ba2d2b3b3c2dc3a5d06` (Slice 96, parent `bc9a1f83e149efb0e277056bd6d6757afc18e9e5`).
**main:** `5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched.
**Branch:** `feat/jumi-beast-architecture` only (adapted Slice 97;
the external patch as received made no push and touched no remote ref).

**History correction in this adapted slice:** the historical sections
above keep their original notices evidence as of their own slices
(324932 bytes, sha256 `b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106`). The external patch's bulk
notices-hash repoint rewrote those historical statements
anachronistically; this adapted slice restores them. Current notices
after Slice 97 are 327308 bytes, sha256 `07ce95f8cdc747a2f200a3fa84b98fe399051c8ba6f9fdb8b9edc70638e50f48`
(root == bundled asset) — stated here, in the Slice 97 section only.
The NOTICES size/hash constants in slice15-96 tests are repointed to
the new values because those tests assert the current
`THIRD_PARTY_NOTICES.md` bytes; that repoint is expected and does not
rewrite history in this document.

### Integrated: Hermes Agent `agent/cache_bounds.py`

- **Upstream:** https://github.com/NousResearch/hermes-agent
- **Pinned commit:** `8638d83597e89a1f14c18b5059e7dafa42a9cc1b`
- **License:** MIT (LICENSE at that SHA, Copyright (c) 2025 Nous
  Research; the appended fork notice concerns Google Cloud OAuth client
  IDs only and does not apply — no OAuth client, credential or network
  code is carried).
- **Copied:** `drop_expired`, `evict_oldest`, `publish_lru` verbatim.
  `live_loop_table` was NOT copied (no asyncio loop table in Jumi).
- **Where:** `jumi_runtime/bounded_cache.py`; attribution in
  `THIRD_PARTY_NOTICES.md` Appendix 4 (Slice 97).
- **Phone-fit:** stdlib only (`typing`), ~40 lines, no I/O, no threads,
  no network, no new dependency.

**Wiring status (honest — must not be overstated): UNWIRED.**
`bounded_cache.py` is present in tree with attribution and tests, but
no runtime caller, no bridge caller and no Kotlin caller uses it
today. References are limited to `test_beast_slice97.py` and the
slice73 guard exemption for this one attributed file. It is dead
until a real Jumi cache is wired to it, and it is NOT functioning in
the shipped app flow. No Kotlin caller was added in this slice.

### Rejected for phone-fit (proven from code)

- Hermes `agent/bounded_response.py` — imports `httpx` + `threading`.
- Hermes `agent/auxiliary_error_policy.py` — imports Hermes runtime
  (`agent.error_classifier`, `agent.auxiliary_call_outcome`).
- Goose (`b87aff279222ebf269f228651120043023c749bf`, Apache-2.0) — Rust
  workspace (external-agent count: 657 `.rs` files, not independently
  recounted in the adapted review); pattern-only.
- OpenClaw (`1d87327f74b72c7d976b35a80071b09a7f3e9e18`, MIT) — Node/TS
  daemon (external-agent count: 51,372 `.ts` files, not independently
  recounted in the adapted review); pattern-only.

### Dispositions

- Secure box / Keystore custody — blocked-on-owner-decision (design only,
  `docs/SECURE_BOX_KEYSTORE_DESIGN.md`; three decisions OPEN,
  `no_secure_custody`).
- Multi-agent + tool calling — pattern-only (Slice 94 wiring unchanged;
  file/photo/browser stay `tool_unmapped`).
- Learning loop — pattern-only (gate unchanged; `background_daily` stays
  `owner_approval_required` / `scheduler_not_shipped`).
- Network pairing — blocked-on-owner-decision (relay options only; no
  relay built; `plain_handoff`, `encrypted=False`, `e2e=0`).
- Open-source component — **integrated** (Hermes `cache_bounds.py`,
  present-in-tree, unwired as stated above).

No device/Pixel/two-phone claim. No Kotlin caller added.

## Slice 99 — Hermes iteration_budget really integrated + Kotlin callers

Base: feat/jumi-beast-architecture HEAD
18dda8162898888d8252d7f62326fe8918d05cef (Slice 98 review-report tip;
code parent b7f420fc728e7a56529998bda32c9baa03ae9c38). main stays
5b5c83bf4427126755d8756a6f1edcd2cde2b079 (untouched). Owner order for
this slice: open-source reuse FIRST, read upstream code, then change,
then add to Jumi; where a direct copy is impossible, build the
Jumi-original equivalent of the studied pattern and label it original.

### Integrated for real (copied, pinned, attributed, wired, tested)

- Hermes Agent `agent/iteration_budget.py` — upstream
  https://github.com/NousResearch/hermes-agent at pinned commit
  `8638d83597e89a1f14c18b5059e7dafa42a9cc1b`, MIT (LICENSE read at
  that SHA). Copied verbatim into
  `platform/android-voice/app/src/main/python/jumi_runtime/iteration_budget.py`:
  `normalize_budget_warning_ratio` and `IterationBudget`
  (consume/refund/used/remaining). `allows_another_model_call` was
  deliberately NOT copied: it tests a Hermes AIAgent model-call loop
  (`agent.max_iterations` / `agent._budget_grace_call`) that Jumi does
  not have — Jumi budgets specialist executions, not model calls.
  Attribution: THIRD_PARTY_NOTICES.md Appendix 5 (Slice 99), root and
  APK asset byte-identical. WIRED: `AgentRosterService` consumes one
  iteration only after every preflight check and a gateway ALLOW,
  immediately before the executor call; exhaustion refuses with
  `iteration_budget_exhausted` and the executor is never called; an
  executor exception refunds (the iteration never ran). The bridge
  supplies `IterationBudget(64)` explicitly in `_new_roster_service`;
  the roster constructor default stays None = unbounded, preserving
  pre-Slice-99 behaviour exactly. This wiring code around the copied
  class is original Jumi code and is labelled as such; only the
  counter class/ratio helper are the upstream copy.
  Notices state after Appendix 5: 346030 bytes, sha256
  `7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3`
  (root == APK asset).

### Hermes candidates read and rejected for copy (evidence from code)

- `agent/tool_executor_deadline.py` — imports `tools.registry` (a
  Hermes-internal module) inside `declared_deadline_floor`; not a
  separable stdlib component. Pattern-only (deadline-floor idea); Jumi
  has no concurrent tool-batch deadline surface to wire it into.
- `agent/auxiliary_rate_limit_backoff.py` — imports
  `agent.retry_utils` plus the auxiliary-client ladder
  (`agent.auxiliary_client._LadderStep`/`_rung`); not separable
  stdlib without its ladder. Pattern-only; Jumi ships no auxiliary
  network call of its own to back off.
- `agent/async_utils.py` — asyncio loop bridging (`run_coroutine_threadsafe`);
  Jumi's Chaquopy runtime is synchronous with no loop table, so it has
  no caller (same reason Slice 97 omitted `live_loop_table`).
- `agent/battery.py` — imports `psutil`; a new dependency, rejected
  for phone-fit. (Android battery state belongs to Kotlin APIs later.)
- `agent/bounded_response.py` — already rejected in Slice 97
  (`httpx` + `threading` per read). Verdict stands.

### Settled verdicts respected without re-audit (Slice 98 pins stand)

- LangGraph (`4748a0f968a89d49985f1a5fdada93897e687afe`, MIT) —
  rejected for copy: langchain-core/checkpoint/sdk/prebuilt/xxhash/
  pydantic closure is server-sized, not Chaquopy phone-fit.
- OpenManus (`3309bf4e416fb1c74b008f3e86494439a31bad53`, MIT) —
  rejected for copy: playwright/docker/browser-use/fastapi server
  surface, not phone-fit and breaches the no-unlimited-host rule.
- OpenClaw (`1d87327f74b72c7d976b35a80071b09a7f3e9e18`, MIT) —
  pattern-only (Node/TS daemon; no separable stdlib phone-fit file).
- Goose (`b87aff279222ebf269f228651120043023c749bf`, Apache-2.0) —
  pattern-only (Rust workspace; no separable phone-fit part).
- Per the owner clarification, pattern-only means "no verbatim copy",
  not "skip building": the Jumi-original equivalents are already
  wired (Orchestrator.execute_verified flow, SpecialistExecutor,
  specialist_scope Slice 98) and labelled original where they stand.

### Kotlin caller wiring (this slice)

- `pairing_link_validate` now has Kotlin transport callers in both
  hosts (`pairingLinkValidate` in ChaquopyVoiceTransport and
  JumiRuntime, `PairingLinkReply` in JumiCoreBridge). Still
  plain_handoff / encrypted=False / e2e=0; the envelope crosses back
  only as a flat scalar reply for the owner's own pairing flow.
- `secure_custody_status` now has Kotlin callers in both hosts
  (`secureCustodyStatus`, `CustodyStatusReply`). Honest state only:
  available=False / no_secure_custody until a real backend registers.
- Roster budget counters (`iteration_budget_max/used/remaining`)
  flow Python status -> bridge flat reply -> `AgentRosterReply` in
  both transports; `agent_roster_reset_iteration_budget` is callable
  from Kotlin (`agentRosterResetIterationBudget`, owner act).
- `bounded_cache` memory paths were already wired Python-side
  (Slice 98); no Kotlin change needed there. `MainActivity` untouched:
  exactly one `.handle(`, MotionFeel count 7 preserved.

### Keystore, first tool, relay, daily learning (unchanged gates)

- Keystore: new Kotlin `KeystoreCustody` helper (AES-256-GCM key in
  AndroidKeyStore) behind the existing contract, deliberately NOT
  registered; durable secrets stay refused `no_secure_custody`. The
  3 owner decisions remain OPEN and are flagged, not chosen.
- First tool surface: proposal only (see docs/SLICE99_REVIEW_REPORT.md).
  Shipped allowlist unchanged; file/photo/browser stay tool_unmapped.
- Pairing relay + daily learning: design/options only, unchanged
  (no relay built; background_daily stays owner_approval_required /
  scheduler_not_shipped; pairing stays plain_handoff, e2e=0).

No device/Pixel/two-phone claim. No new dependency.


## Slice 100 — OpenBot / OpenMausBot code audit + Jumi-original equivalents (17 Dec 2026)

Owner order applied: inspect the exact upstream code, licence and
phone-fit first; copy only a separable compatible component with
attribution; otherwise read the pattern and build the Jumi-original
equivalent, labelled original — never present a pattern as copied.

| Source | Pin | Licence | Verdict |
|---|---|---|---|
| nightly-labs/openbot | `a92dade9041b1c0992a1c01ba7ab36c3d2eba02c` | PolyForm Noncommercial License 1.0.0 (SPDX NOASSERTION) | rejected for copy, pattern-only — the noncommercial licence bars this product use; TypeScript monorepo (13,288 blobs; no Python; Kotlin only inside React Native modules), so no separable Chaquopy/Android component exists to take |
| milind-soni/OpenMausBot | `5d8e98c0f381bda1dc0cf9cb76e965477f75d8d9` | Apache-2.0 (LICENSING.md carves out `enterprise/`) | pattern-only, original equivalents, no code copied — core is Apache-2.0 but TypeScript server/desktop/phone-protocol monorepo (12,144 blobs); no separable Python phone component |

Patterns read upstream (API/tree reads at the pins above, no clone):

- OpenBot `approval-request-scope-v1.ts`: an approval answer is
  scoped to its own request only. Already Jumi's rule (one-shot
  request ids, slice 82); no change needed, nothing copied.
- OpenBot `ipc-browser-secret.ts` / `browser-secret-v1.ts`: secret
  requests carry metadata only (method, https origin, digit
  bounds); the value never travels in metadata. Matches Jumi's
  secure-box metadata-only audit; nothing copied.
- OpenBot `locked-keychain.ts`: per-key serialized queue behind
  expo-secure-store. Jumi's durable-custody equivalent stays the
  unregistered Kotlin `KeystoreCustody` helper (Slice 99) — copying
  a React Native keychain wrapper into Chaquopy Python is not
  phone-fit, and the owner custody decisions remain OPEN.
- OpenMausBot `server/host/delegated-level.ts`: approval level
  flows down bounded hops, never widens, outside lineage inherits
  nothing. Implemented originally as `delegate_chain` +
  `MAX_DELEGATION_HOPS = 4` in `agent_roster.py`: every hop re-runs
  the full `request_execution` gate with the same
  resource/capability, so authority cannot widen across a hop.
- OpenMausBot `packages/phone-protocol/src/credential-request.ts`:
  a fixed credential-target catalog where the target id is the
  whole authority surface. Implemented originally as
  `ONE_TIME_CODE_TARGETS` in `secure_input.py` with the single
  `pairing_sas` target; unknown ids refuse `unknown_target`.
- OpenMausBot `packages/phone-protocol/src/subagents.ts` (types
  only) and `server/agent-tool-policy.ts` (read-only tool name
  set): consistent with Jumi's already-wired roster + allowlist;
  no new surface taken, allowlist unchanged
  (`word_count`/`send_note` only).

Jumi-original code added this slice (no upstream code copied, so
THIRD_PARTY_NOTICES.md is unchanged at 346030 bytes, sha256
`7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3`):

- `PairingBook.sas_code` / `sas_code_for_peer` (pairing.py): 6-digit
  HMAC SAS over the pairing id under the derived pairing secret;
  fail-closed "" before the secret exists or on terminal states.
- Bridge `pairing_sas_display`, `secure_input_request_pairing_sas`,
  `pairing_sas_verified` (android_bridge.py) over the existing
  one-time `SecureInputBox` — the first shipped active step that
  can actually raise the secure sheet, via
  `request_one_time_code("pairing_sas", ...)`. The expected code
  lives only in the pending consumer closure; request/verified
  replies never carry it. SAS-verified is RAM-only session
  metadata keyed by pairing id and does NOT gate
  `confirm_pairing` (owner choice, still open).
- `AgentRosterService.delegate_chain` (agent_roster.py) +
  bridge `agent_roster_delegate_chain` + both-host Kotlin callers
  (`agentRosterDelegateChain`): 1..4 sequential hops, stop at the
  first non-executed hop, executed only if every hop verified.
- Kotlin: `PairingSasReply` + `SecureInputTransport` SAS defaults
  in JumiCoreBridge; implementations in ChaquopyVoiceTransport and
  JumiRuntime; three SAS buttons on SharedProjectsActivity;
  MainActivity re-checks the secure sheet in `onResume`.

Guards held: durable Keystore custody NOT registered
(`no_secure_custody` still refused), tool allowlist unchanged,
no cloud relay, `background_daily` still not shipped, `main`
unchanged at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`, no
device/Pixel/two-phone claim. Settled verdicts stand: Hermes
`bounded_cache` (Slice 98) and `iteration_budget` (Slice 99)
really integrated; LangGraph/OpenManus rejected for copy;
OpenClaw/Goose pattern-only.


## Slice 101 — pairing-link phone wiring + gated proposals (18 Dec 2026)

Base: feat/jumi-beast-architecture HEAD
`69b43d8c424080178f41ea95b04bd410ec1f72d0` (Slice 100, CI
`50125400578` attempt 1, success at exact HEAD, live-re-verified
before editing); main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. No device /
Pixel / two-phone claim.

Audit before coding (127 public bridge functions enumerated;
bridge functions with no Kotlin mention were each classified
before any new surface was added): most are internal/host-init
helpers already reached through other surfaces (for example
`beast_status` and `storage_status` inside `ui_home_status`,
`register_peer_e2e_key` behind the wired `peer_e2e_pin_key`
delegate) or redundant aliases (`manual_import_cancel` returns
`manual_import_deny`, already wired) — those were deliberately
NOT duplicated. The genuine unwired pairing gap was the Slice 95
`pairing_link_encode` / `pairing_link_decode` bridge surfaces
(no Kotlin caller at all) plus Slice 99's `pairingLinkValidate`
transports, which had a caller in neither Activity. The phone
pairing-link flow was therefore impossible on-device even
though the Python was tested since Slice 95/96.

Built this slice (original Jumi code only — the pairing-link
logic itself is the existing Jumi-original Slice 95/96
`pairing_link.py`; no upstream code was read-copied or added,
so THIRD_PARTY_NOTICES.md is unchanged at 346030 bytes, sha256
`7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3`):

- `JumiCoreBridge.PairingLinkReply` gains the flat `link` scalar;
  `SharedProjectTransport` gains `pairingLinkEncode` /
  `pairingLinkDecode` defaults beside the Slice 99 validate
  default. Both hosts (Chaquopy reflective and Chaquopy-direct)
  implement all three against the existing bridge functions,
  never raising into Kotlin.
- `SharedProjectsActivity` gains two buttons on the existing
  envelope field: "Make pairing link from envelope" (encode;
  the `jumi://pair?...` link is shown in the selectable result
  for copy/QR handoff, envelope field untouched) and "Check
  pairing link" (validate; on success ONLY, the decoded envelope
  is filled back into the envelope field). Filling the field
  grants nothing — Accept, Confirm and Import still run their
  existing Python pairing/gateway gates on that envelope.
- The phone UI deliberately has no separate Decode button:
  validate is strict decode plus full envelope checks, so a
  second button would be a redundant alias surface (the same
  reason `manual_import_cancel` was not duplicated). The decode
  transport caller exists for host completeness.
- Honest labelling unchanged everywhere: kind=`plain_handoff`,
  encrypted=False, e2e=0. A signed envelope inside a link is
  never labelled encrypted; peer E2E stays the separate
  configured+pinned path.

SAS hard-gate analysis (no behaviour changed): hard-gating the
initiator's `confirm_pairing` on the SAS code is logically
impossible — the initiator has no SAS code before confirmation,
because `PairingBook.confirm_local` derives the pairing secret
(and therefore the SAS) inside `confirm_pairing` itself. Gating
is only possible responder-side, before importing the
initiator's `pair_confirm`. That is a policy/flow choice, so it
is recorded below as a gated proposal instead of being silently
shipped.

Gated proposals (new current section; recommended defaults are
recommendations only — none is implemented or chosen here):

- Keystore unlock policy — recommended default: per-use /
  biometric-bound unlock (a stored secret is usable only while
  the owner is present). Session unlock is the rejected-for-now
  alternative: more convenient, wider exposure window.
- Backup / recovery — recommended default: accept loss of
  durable secrets on device loss, with a loud warning at save
  time. A recovery passphrase is the alternative; it survives
  device loss but can be forgotten, phished or coerced, and is
  not recommended for v1.
- Allowed durable secret types — recommended default: the
  already-proposed list only, site-bound service login + API
  key (`PROPOSED_DURABLE_TYPES` in `secure_custody.py`). Bank
  logins, non-Google email passwords and SSN/ITIN/tax numbers
  stay refused permanently.
- SAS gating — recommended default: keep the Slice 100 status
  quo (SAS display/verify as session metadata, owner compares
  codes before confirming) until the owner explicitly chooses
  responder-side gating of `pair_confirm` import. If chosen
  later, it must be a separate slice with LAN/manual flow tests.
- First tool surface — recommended approval candidate (unchanged
  from Slice 99, still a proposal only, allowlist NOT widened):
  `local_file_note_write`, confined to the app-private notes
  directory, gateway resource `local_note` / capability
  `write`, postcondition = exact bytes and sha256 match, else
  executed=false. Shipped allowlist remains exactly
  `word_count` / `send_note`; file/photo/browser stay
  `tool_unmapped`.
- Cloud relay — options only, nothing built: (a) no relay
  (current LAN/manual `plain_handoff`), recommended until the
  owner picks a trust model; (b) owner-hosted relay carrying
  only signed envelopes (relay sees metadata, never plaintext
  pairing secrets); (c) third-party hosted relay (operator
  trust + account/server costs are the owner's decision).
- Daily/background learning — design only, unchanged:
  `background_daily` stays owner_approval_required with no
  scheduler shipped; recommended default is session_time only
  (preview / Allow once / allow session / Deny, Deny stores
  nothing) until the owner approves a bounded design.

Guards held: durable Keystore custody NOT registered
(`secure_custody_status` still `no_secure_custody` refused),
tool allowlist unchanged (`word_count`/`send_note` only), no
cloud relay, `background_daily` not shipped, MainActivity still
exactly one `.handle(` call and MotionFeel. count 7 (untouched
this slice), no motion added on any permission/secure surface,
main unchanged, no device/Pixel/two-phone claim. Settled
verdicts stand: Hermes `bounded_cache` (Slice 98) and
`iteration_budget` (Slice 99) really integrated; LangGraph /
OpenManus rejected for copy; OpenClaw / Goose pattern-only;
OpenBot rejected for copy and OpenMausBot pattern-only
(Slice 100). Remaining known unwired host surfaces
(`lan_pairing_peer_status`, `learning_schedule_status`,
delegate-chain/budget-reset/secure-custody Kotlin UI callers)
are separate bounded wiring slices, not owner decisions.

## Slice 102

Base HEAD `d2b576bdae4141f75a87129f7ac4852326805578` (Slice 101, CI
run `50202112456` attempt 2 success); main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. Original Jumi
code only - nothing copied from upstream in this slice; no new
dependency. This slice closes the remaining unwired host surfaces
named at the end of the Slice 101 section: `lan_pairing_peer_status`,
`learning_schedule_status`, and the delegate-chain / budget-reset /
secure-custody Kotlin UI callers. No device/Pixel/two-phone claim.

What was already wired (verified by reading the code first):

- `agent_roster_delegate_chain`, `agent_roster_reset_iteration_budget`
  and `secure_custody_status` already existed in `android_bridge.py`,
  in the Kotlin bridge interfaces, and in both Kotlin hosts
  (Slice 99/100). Only the owner-tap UI callers were missing.
- `lan_pairing_peer_status` and `learning_schedule_status` existed
  only in Python; no Kotlin caller existed at all.

What Slice 102 adds:

- `lan_pairing_peer_status`: `lanPairingPeerStatus(baseUrl)` on
  `SharedProjectTransport` (fail-closed `unavailable` default),
  overridden in both hosts over the existing `sharedCall` path, plus
  a "Check peer LAN status" button in SharedProjectsActivity using
  the existing peer-URL field and the same content-free reply
  rendering as every other LAN step. Plain LAN `GET /v1/status`
  only - never labelled encrypted or E2E.
- `learning_schedule_status`: the Python bridge now also returns
  flat scalars (`background_shipped`, `scheduler_shipped`,
  `background_requires_owner_approval`, `modes_text`,
  `invariants_text`) alongside the unchanged nested design dict, so
  both hosts parse scalars only. `DailyLearningReply` gained the
  matching flat fields and `DailyLearningTransport` gained
  `learningScheduleStatus()`, overridden in both hosts. MainActivity
  gained a "Check learning schedule" owner tap in the learning
  section rendering mode / background-available / background-approved
  / scheduler-shipped from the reply. Shipped behaviour is unchanged:
  `session_time` only, `background_daily` design-only with
  `owner_approval_required`, no scheduler shipped, Deny stores
  nothing.
- Delegate chain + budget reset UI: dedicated chain id/task inputs
  and owner taps in the existing multi-agent setup section. The
  chain check calls `agentRosterDelegateChain` with the same
  `file`/`read` resource as the single-agent Check; every hop still
  re-runs the Python gate with `confirmed=False`, and the status
  line reports allowed/executed from the flat reply (executed=yes
  only when every hop executed verified). Budget reset is an owner
  tap calling `agentRosterResetIterationBudget()`; success renders
  remaining/max from the reply, failure renders the reason.
- Secure custody UI caller: a "Check secure password storage"
  owner tap in the Privacy & ownership section calling the existing
  `secureCustodyStatus()` and rendering available/keystore-backed/
  reason only. Durable custody is still refused
  (`no_secure_custody`, available=false) - no backend registered,
  the three owner decisions stay open, and no secret is asked for
  or saved by this check.

Guards held: tool allowlist unchanged (`word_count`/`send_note`
only), durable custody NOT registered, no cloud relay,
`background_daily` not shipped, pairing still `plain_handoff`
(no encrypted/E2E claim added), MainActivity still exactly one
`.handle(` call and MotionFeel. count 7, no motion added on any
permission/secure/learning surface, all new buttons are 48dp
owner taps, main unchanged, no device/Pixel/two-phone claim.
Settled verdicts stand: Hermes `bounded_cache` (Slice 98) and
`iteration_budget` (Slice 99) really integrated; LangGraph /
OpenManus rejected for copy; OpenClaw / Goose pattern-only;
OpenBot rejected for copy and OpenMausBot pattern-only
(Slice 100); Slice 101 pairing-link wiring original Jumi code.

## Slice 103

Owner completion order (18 Dec 2026): finish the remaining bounded
code work today; where a compatible component cannot be copied,
read the code and build Jumi's own version, labelled original. No
new upstream copy was taken in this slice and no new dependency was
added; THIRD_PARTY_NOTICES.md is unchanged.

- Secure-box decisions: the three Keystore owner decisions are now
  CLOSED with the recommended package (per-use biometric-bound
  unlock; backup loss accepted with a loud warning, no recovery
  passphrase in v1; site-bound service login + API key only, with
  bank / non-Google email password / SSN still refused). Shipped
  durable custody remains refused `no_secure_custody` because no
  backend is registered - closing a decision is not custody, and
  `KeystoreCustody.kt` stays NOT registered pending the
  BiometricPrompt flow and a device proof.
- First file tool: `local_file_note_write` (original Jumi code,
  built from the Slice 99 proposal pattern) writes one small text
  note into a host-supplied app-private notes directory only.
  Bare `.txt` names, traversal/backslash/symlink refusal,
  re-read size+SHA-256 verification, metadata-only audit, risky
  confirmation through the existing gate. Registered only when a
  writer is supplied; the default registry is unchanged.
- Learning: `session_time` only, confirmed at the same closure;
  `background_daily` stays owner_approval_required /
  scheduler_not_shipped. No scheduler code was added.
- Pairing/relay: `plain_handoff` (`encrypted=False`, `e2e=0`)
  confirmed; no relay built.

Settled verdicts stand: Hermes `bounded_cache` (Slice 98) and
`iteration_budget` (Slice 99) really integrated; LangGraph /
OpenManus rejected for copy; OpenClaw / Goose pattern-only;
OpenBot rejected for copy and OpenMausBot pattern-only
(Slice 100); Slice 101 pairing-link wiring and Slice 103
local-note writer original Jumi code. MCP, rust-libp2p and
LiteRT-LM remain candidates only, not integrated.


## Slice 104

Owner order (18 Dec 2026): finish every remaining problem from the
Wabi side. The missing BiometricPrompt custody registration is now
built as original Jumi code on framework Android APIs only
(`BiometricPrompt`, `BiometricManager`, AndroidKeyStore) - no
upstream code copied and no new dependency added, so
THIRD_PARTY_NOTICES.md is unchanged. No AndroidX biometric library
was taken; the framework prompt keeps the APK closure identical.

- Python: `HostKeystoreCustodyBackend` adapts the Kotlin custody
  bridge fail-closed (registered only when Keystore-backed and a
  strong biometric is usable); `register_host_custody_backend` and
  `CustodyRegistry.clear()` complete the registry lifecycle.
- Kotlin: one-shot authenticated-cipher stash behind
  `BiometricPrompt` CryptoObject, app-private ciphertext store,
  `KeystoreCustodyHolder` singleton passed by both hosts as the
  9th `configure_storage` argument; MainActivity gates
  `durable_secret` submits behind `authenticateForEncrypt`.
- Honest limits stand: host installs without a bridge still refuse
  `no_secure_custody`; `backend.get()` fails closed without a
  host-authenticated decrypt; no retrieval UI step exists yet; no
  device/Pixel proof is claimed (later, by the owner).
- Learning stays `session_time` only; pairing stays
  `plain_handoff` (`encrypted=False`, `e2e=0`); MCP, rust-libp2p
  and LiteRT-LM remain candidates only, not integrated.

Settled verdicts stand: Hermes `bounded_cache` (Slice 98) and
`iteration_budget` (Slice 99) really integrated; LangGraph /
OpenManus rejected for copy; OpenClaw / Goose pattern-only;
OpenBot rejected for copy and OpenMausBot pattern-only
(Slice 100); Slice 101 pairing-link wiring, Slice 103 local-note
writer and Slice 104 Keystore custody original Jumi code.

## Slice 105

Owner order (18 Dec 2026): install everything not yet installed, in
safe recommended scope. No new upstream copy was taken in this slice
and no new dependency was added; THIRD_PARTY_NOTICES.md is unchanged
(346030 bytes, sha256
`7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3`).
Copilot's Sense/Flow/Vault/Network/Actions text (owner-pasted
18 Dec 2026) is reference only - no code copied from it, no Actions
SDK, marketplace or continuous-surveillance surface built. Grok-level
remains an ambition bar only, not a parity claim.

- Confined note read/list + validated https opener: original Jumi
  code (`LocalNoteWriter` read/list from Slice 103, `validate_https_url`
  and `make_browser_open` in `tools.py`, Kotlin `AndroidHttpsOpener`).
  Evidence-backed verifier checkers (`ToolRegistryImpl.verifiers()`)
  close the real UNKNOWN bug found in testing; caller checkers still
  override.
- Durable-secret product step: original Jumi code over the Slice 104
  framework-API Keystore custody - `DURABLE_SECRET_TARGETS`
  (site-bound service login + API key only), vault panel
  save/list/retrieve with a fresh biometric prompt before retrieve.
- Daily learning: original Jumi decision core (`LearningSchedule`)
  plus Kotlin `DailyLearningScheduler` (`AlarmManager`, framework
  API only). Owner-tap approval arms it; the receiver writes nothing.
- Relay: original Jumi transport code only (`relay_transport.py`,
  stdlib). It forwards already-encrypted PeerE2E packets to an
  owner-configured https endpoint; no server is provisioned and no
  deployed-relay claim is made. Pairing stays `plain_handoff` by
  default.
- Honest limits stand: no device/Pixel/two-phone proof (later, by
  the owner); photo/search-web tasks unmapped; Jumi^2 model, licensed
  EN ASR later; MCP, rust-libp2p and LiteRT-LM remain candidates
  only, not integrated.

Settled verdicts stand: Hermes `bounded_cache` (Slice 98) and
`iteration_budget` (Slice 99) really integrated; LangGraph /
OpenManus rejected for copy; OpenClaw / Goose pattern-only;
OpenBot rejected for copy and OpenMausBot pattern-only
(Slice 100); Slice 101 pairing-link wiring, Slice 103 local-note
writer, Slice 104 Keystore custody and all Slice 105 surfaces
original Jumi code.
