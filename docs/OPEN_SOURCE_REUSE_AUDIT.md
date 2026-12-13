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
