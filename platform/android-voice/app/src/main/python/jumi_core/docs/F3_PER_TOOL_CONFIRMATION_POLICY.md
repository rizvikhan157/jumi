# F3 — Per-Tool Confirmation Policy Proposal

**Status: PROPOSAL ONLY. No policy value, schema or runtime behaviour has been changed.**
Awaiting founder approval.

Branch: `audit/m3-independent-security-audit` (base `86f75adc`)
Date: 2026-11-22

---

## 1. Why a skill-wide flag is the wrong shape

`requires_confirmation` currently lives on the **skill**, not the **tool**.
`jumi.notes` exposes four tools with opposite risk profiles:

| Tool | Effect |
|---|---|
| `create_note` | writes to disk |
| `read_note` | reads |
| `list_notes` | reads |
| `search_notes` | reads |

Setting `jumi.notes.requires_confirmation = True` would force a spoken
confirmation before *listing* notes. That is unusable, and it is why the flag
has never been turned on. **The flag must move to the tool.**

## 2. Complete tool inventory (verified from the running registry)

| Skill | Scope | Tool | Effect | Current | Proposed |
|---|---|---|---|---|---|
| `jumi.calculator` | `calculation.evaluate` | `calculate` | pure computation, no I/O | allow | **allow** |
| `jumi.notes` | `notes.read_write` | `create_note` | **writes** | allow | **confirm** |
| `jumi.notes` | `notes.read_write` | `read_note` | reads | allow | **allow** |
| `jumi.notes` | `notes.read_write` | `list_notes` | reads | allow | **allow** |
| `jumi.notes` | `notes.read_write` | `search_notes` | reads | allow | **allow** |
| `jumi.reminders` | `reminders.create` | `reminder_create` | **writes** | allow | **confirm** |
| `jumi.workspace_files` | `workspace.read` | `file_list` | reads | allow | **allow** |
| `jumi.workspace_files` | `workspace.read` | `file_read` | reads | allow | **allow** |

**No destructive tool exists today.** No delete, no overwrite, no external
communication, no network egress. The only two write tools are `create_note`
and `reminder_create` — which is exactly the `WRITE_TOOLS` set the runtime
already uses for the locked-device check.

## 3. Decision semantics

| Decision | Meaning | Locked device | Confirmation granted |
|---|---|---|---|
| `allow` | execute immediately | reads still allowed; writes refused | n/a |
| `confirm` | defer to the user | **refused** (locked wins) | becomes `allow` for that exact plan |
| `deny` | refuse permanently | refused | **never upgraded** |

Two invariants that must hold:

1. **`deny` is terminal.** A confirmation can never turn a `deny` into an
   `allow`. Verified by `test_d2_deny_is_never_upgraded_by_confirmation`.
2. **`confirm` is a deferral, not a denial.** It becomes executable only when
   the caller states the user granted confirmation *for that exact plan*.
   Verified by `test_d2_multi_step_and_single_step_agree_on_confirmation`.

## 4. Locked-device behaviour

Locked state is checked **at execution time**, not at gate time, and an
unreadable lock provider **fails closed**. Verified by
`test_d1_lock_provider_is_read_at_execution_time` and
`test_d1_unreadable_lock_provider_fails_closed`.

## 5. The structural blocker (D4)

`AgentRuntime._permission()` has a dedicated `NOTE_TOOLS` branch that
**hardcodes** `decision="allow"` and `required_confirmation=False`:

```python
if plan.tool in NOTE_TOOLS:
    ...
    decision = "deny" if denied else "allow"
    return PermissionDecision(decision, reason, False, plan.plan_id, ...)
    #                                          ^^^ hardcoded, never consults the skill
```

The skill branch below it *does* consult `definition.requires_confirmation`.
So today:

- `reminder_create` marked confirm → **correctly** returns `confirm`
- `create_note` marked confirm → **still returns `allow`**

**Any F3 policy that marks `create_note` as sensitive is silently ignored until
this branch is fixed.** Two failing tests prove it
(`test_d4_note_branch_honours_requires_confirmation`,
`test_d4_note_branch_reports_required_confirmation`).

## 6. Proposed minimal change (NOT IMPLEMENTED)

1. Add a per-tool `requires_confirmation` map alongside `NOTE_TOOLS` /
   `SKILL_TOOLS`, defaulting to `False` so nothing changes until a value is set.
2. In the `NOTE_TOOLS` branch, read that map instead of hardcoding `False`,
   and set `decision = "confirm"` when it is `True` (after the `deny` check, so
   `deny` still wins).
3. Leave every policy value at its current setting. The mechanism ships; the
   policy is a separate, founder-approved change.

This is a mechanism fix, not a policy change. It makes the flag *work*; it does
not decide which tools are sensitive.

## 7. Open questions for the founder

1. Should `create_note` require confirmation, or is a note low-stakes enough to
   allow? (A note is user-authored content, not a destructive act.)
2. Should `reminder_create` require confirmation? (It schedules a future
   notification — a commitment, but reversible.)
3. Should confirmation be required only for **multi-step** plans, or for every
   write regardless of plan shape?
4. When a real brain arrives, should an LLM-proposed write always confirm even
   if the tool is classified `allow`?

## 8. What is NOT proposed

- No change to `requires_confirmation`, `risk`, or any policy value.
- No schema change.
- No runtime behaviour change.
- No new tool, no destructive capability, no external communication.
