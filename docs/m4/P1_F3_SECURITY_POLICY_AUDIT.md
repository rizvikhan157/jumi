# P1 — F3 Security Policy Audit

**Branch:** `p1/f3-security-policy-audit` (created from `main` @ `861cbe2`)
**Date:** 2026-11-22
**Status:** READ-ONLY AUDIT — **no confirmation behaviour has been changed**
**Founder approval required before any change described here is implemented.**

---

## 0. Scope and method

Every claim below was produced by executing the code in this sandbox, not by reading it.
Two trees were exercised:

| Tree | Path | Why |
|---|---|---|
| Spike | `spike/chaquopy/python/jumi_core` | The D-A Chaquopy spike tree |
| M3 approved | `recovery/verify/m3/src/jumi_core` | Founder-approved baseline, tag `m3-skills-foundation-v3.0.0-approved` |

M3 baseline suite re-run in this session: **192 passed, 70 subtests passed** (1.54s) — matches the
founder-acceptance record exactly. Nothing in this audit modified either tree.

---

## 1. Skill / permission audit

The registry is `jumi_core/skills/registry.py`. It is static and immutable
(`MappingProxyType`, frozen dataclass, no dynamic loading). Four skills ship:

| skill_id | tools | permission_scope | risk | read_only | requires_confirmation |
|---|---|---|---|---|---|
| `jumi.calculator` | `calculator` | `calculation.evaluate` | low | true | **false** |
| `jumi.notes` | `note_create`, `note_read`, `note_list`, `note_search` | `notes.read_write` | low | **false** | **false** |
| `jumi.workspace_files` | `file_list`, `file_read` | `workspace.read` | low | true | **false** |
| `jumi.reminders` | `reminder_create` | `reminders.create` | low | **false** | **false** |

Two durable-state-changing tools exist — `note_create` (writes a note file) and
`reminder_create` (writes a reminder record) — and **neither requires confirmation**.

### 1.1 The registry enforces the invariant it does not satisfy

`SkillDefinition.__post_init__` contains:

```python
if self.risk != "low" and not self.requires_confirmation:
    raise ValueError("medium- and high-risk skills must require explicit confirmation")
```

The registry therefore *forbids* a medium/high-risk skill from skipping confirmation.
The escape hatch used by all four built-ins is to declare `risk="low"` — which is
self-asserted metadata, not a measured property. The invariant is real and tested; it
is simply never triggered, because nothing is ever labelled above `low`.

### 1.2 The confirmation gate is correct but unreachable

`AgentRuntime._permission` computes:

```python
decision = "deny" if denied else ("confirm" if definition.requires_confirmation else "allow")
```

This is correct logic. `VoiceBridge.handle` also correctly turns a `confirm` decision
into a `needs_confirmation` reply carrying a single-use token. **Both layers work.**
But with `requires_confirmation=False` on every definition, the `confirm` branch can
never be selected for a shipped tool. Reproduced in this session:

```
F3: confirmation matrix (M3 approved + spike, identical)
  jumi.calculator        confirm=False
  jumi.notes             confirm=False   read_only=False
  jumi.reminders         confirm=False   read_only=False
  jumi.workspace_files   confirm=False
```

**Impact:** the brief requires "sensitive actions require explicit confirmation". As
shipped, no tool is classified sensitive, so the requirement is unmet — not because
the gate is broken, but because nothing reaches it.

---

## 2. Proposed policy matrix (FOR FOUNDER APPROVAL — NOT APPLIED)

Proposed classification. `risk` and `requires_confirmation` would change; no execution
logic would.

| skill_id | tool(s) | Class | Proposed risk | Proposed requires_confirmation | Rationale |
|---|---|---|---|---|---|
| `jumi.calculator` | `calculator` | read-only, pure | low | false | No durable state; result independently re-verified |
| `jumi.workspace_files` | `file_list`, `file_read` | read-only | low | false | No writes; bounded to one workspace; path checks in store |
| `jumi.notes` | `note_list`, `note_read`, `note_search` | read-only | low | false | No writes |
| `jumi.notes` | **`note_create`** | **write** | **medium** | **true** | Creates durable user content |
| `jumi.reminders` | **`reminder_create`** | **write** | **medium** | **true** | Creates a durable record the user will later rely on |

### 2.1 Structural obstacle — one flag per skill, not per tool

`requires_confirmation` sits on `SkillDefinition`, which is keyed by **skill**, and
`jumi.notes` owns both `note_create` (write) and `note_list` (read). Setting the flag
true for `jumi.notes` would force confirmation on *reads* as well.

The clean fix is to move `requires_confirmation` (and ideally `read_only`) to a
**per-tool** map inside `SkillDefinition`, so `note_create` can require confirmation
while `note_list` does not. That is a schema change to the registry and a change to
`AgentRuntime._permission` / `JumiApplication.run_skill`. **Recommendation: founder
decides the matrix first; the schema change is a separate, reviewed step.**

### 2.2 Verification of the proposed matrix (simulated, not applied)

With `jumi.reminders` forced to `requires_confirmation=True` in an in-memory copy
(production source untouched), the legacy single-step path behaved correctly:

```
legacy path status: needs_confirmation  | needs_confirmation? True
```

This confirms the gate works once the flag is set — **and exposes a second problem
(§4) on the multi-step path.**

---

## 3. F1 — Calculator bypasses the audit log

### Reproduction (both trees, identical result)

```
F1: calculate 2+2
  status: succeeded | result: 4
  audit file exists: False        <-- no audit record at all
--- now list notes ---
  audit exists now: True bytes: 1410
```

### Cause

`AgentRuntime._run_calculator` delegates to `self.calculator_contract`
(`LocalAgentContract`). It never touches `JumiApplication.logger` (`ActionLogger`).
By contrast `JumiApplication.run_skill` logs `run_started`, `plan_created`,
`permission_decision`, `execution_result`, `verification_result`, `run_finished`.

### Impact

The audit trail has a hole exactly where the simplest tool is. `calculate 2+2` — a
successful, reported-to-the-user action — leaves **zero** forensic trace. Any future
audit that reconstructs "what did Jumi do" from the JSONL log will silently omit every
calculator action. This weakens the non-negotiable "preserve redacted logs"
requirement, and it is a *correctness* problem for the log, not a security bypass.

### Note

The calculator path is *not* unprotected: it still passes permission checks and
independent result verification. Only logging is missing.

---

## 4. F2 — Unsupported intent reports `failed`, not `blocked`

### Reproduction (both trees)

```
F2: "please book me a flight to Tokyo"
  status: failed | error: plan validation failed: PlanValidationError
```

### Cause

`AgentRuntime.run` wraps the whole candidate in `RuntimePlan.from_candidate`. When the
brain returns a non-conforming candidate (here, `MockBrainAdapter`'s
`<unsupported-operation>` sentinel), validation raises and the catch-all
`self._failure(...)` sets `status="failed"` because no `permission` object exists to
imply `blocked`:

```python
status = "blocked" if permission and permission.decision != "allow" else "failed"
```

### Impact

`failed` and `blocked` mean different things and must not be conflated:

* `blocked` = *policy refused this; nothing was attempted.*
* `failed` = *we tried and it broke.*

Today an out-of-scope request is reported as a system malfunction rather than a
policy outcome. For M4 acceptance this matters: a reviewer cannot distinguish
"Jumi correctly declined" from "Jumi is broken".

---

## 5. F3-adjacent — TOCTOU between the pre-flight and the execution (NEW, HIGH)

### Finding

`VoiceBridge.handle` calls `self.brain.create_plan(instruction)` for its pre-flight
gate, and then `AgentRuntime.run` calls `self.brain.create_plan(instruction)` **again**
to get the plan it actually executes. **The brain is consulted twice per utterance,
and the two answers are not required to agree.**

Measured brain invocation counts per single utterance (real-brain-shaped adapter):

```
'hey jumi calculate 2+2'   -> status=succeeded  brain_calls=2
'remind me to call mom'    -> status=succeeded  brain_calls=2
'book me a flight'         -> status=refused    brain_calls=2
```

### Exploit — the locked-device gate is bypassable

With a brain that answers `note_list` (read-only) to the pre-flight call and
`note_create` (write) to the execution call, on a **locked** device:

```
=== A: M0 brain, flip on 3rd call ===
  status: succeeded | calls: 3 | note files: ['/tmp/.../notes/m0-s1-7227a51b4b56.json']

=== B: legacy-shaped brain, flip on 2nd call ===
  status: succeeded | calls: 2 | note files: ['/tmp/.../notes/n1.json']
```

**A write committed on a locked device, and the user was told it succeeded.** Both
plan shapes are affected.

### Why this is more than a locked-device bug

The same two-call structure is what any future `requires_confirmation=True` check
rides on. §2.2 showed the M0 multi-step path **never consults
`requires_confirmation` at all**: with reminders forced to `confirm=True`, the
multi-step path returned `blocked` (for an unrelated reason) while the legacy path
correctly returned `needs_confirmation`.

So the confirmation decision for the M0 path is made by `_preflight`, which inspects
`brain.create_plan(...)` — a value that is **not** the plan that executes. A
confirmation obtained against call #1 does not bind call #2.

### Severity

HIGH, conditional. It requires a brain that is non-deterministic between two
identical calls. `MockBrainAdapter` is deterministic (mapping is stable), so this is
**not** exploitable today. But:

* a real LLM **is** non-deterministic by default (`temperature > 0`);
* a network adapter can return different content on retry;
* the whole point of P2 is to put a real LLM behind this exact interface.

### Recommended direction (NOT implemented)

Bind the gate to the executed plan: have `VoiceBridge` obtain the candidate **once**
and pass that same object to `AgentRuntime` for execution, so the pre-flight and the
execution see one immutable candidate. Failing that, have `AgentRuntime` re-derive the
confirmation requirement from the plan it is about to run, rather than trusting a
gate computed earlier. **Founder decision required — this touches the security
boundary.**

---

## 6. Change log for this audit

| Item | Status |
|---|---|
| `requires_confirmation` values | **UNCHANGED** in both trees |
| `risk` values | **UNCHANGED** |
| Registry schema | **UNCHANGED** |
| `AgentRuntime` execution logic | **UNCHANGED** |
| `VoiceBridge` logic | **UNCHANGED** |
| Files added | `docs/m4/P1_F3_SECURITY_POLICY_AUDIT.md`, `docs/m4/M4_EVIDENCE_AND_PRESERVATION_REPORT.md` |

No source file was modified. No branch was merged. `main` remains at `861cbe2`.

---

## 7. Decisions requested from the founder

1. **Approve the policy matrix in §2** (or amend it).
2. **Approve the per-tool schema change in §2.1** so `note_create` can require
   confirmation without forcing it on `note_list`.
3. **Decide the F1 fix**: route the calculator through `ActionLogger`.
4. **Decide the F2 fix**: classify "tool not in allowlist" as `blocked`.
5. **Prioritise the §5 TOCTOU fix** — recommend fixing it *before* a real
   non-deterministic brain is wired in (P2), because P2 is what makes it live.
