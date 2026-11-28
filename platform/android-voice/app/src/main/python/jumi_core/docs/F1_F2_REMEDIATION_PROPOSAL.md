# F1 / F2 — Audit and Remediation Proposal

**Status: PROPOSAL ONLY. No implementation change. Awaiting founder approval.**

Branch: `audit/m3-independent-security-audit` (base `86f75adc`)
Date: 2026-11-22

Both defects reproduce **identically on the M3 approved baseline and on the
remediation branch** — they are inherited from M3, not introduced by the D-A
spike or the remediation.

Reproduction command (run from the tree root):

```
PYTHONPATH=src python3 -m pytest tests/test_f1_f2_audit.py -q
```

Result on both trees: **4 failed, 4 passed** (the 4 passes are the controls).

---

## F1 — the calculator path is never audited

### Evidence

```
F1 calculator: status=succeeded result=4
F1 audit file exists after calculator: False      <-- the hole
F1b list_notes: status=succeeded
F1b audit file exists: True
F1b audit lines: 6
F1b events: ['run_started','plan_created','permission_decision',
             'execution_result','verification_result','run_finished']
```

A successful `calculate 2+2` leaves **no audit file at all**. A subsequent
`list notes` creates the file with 6 events. The audit trail has a hole exactly
where the simplest tool is.

### Root cause

`AgentRuntime._run_calculator` calls the contract's `execute()` and `verify()`
**directly**:

```python
def _run_calculator(self, instruction, plan, permission):
    contract_plan = self._calculator_contract_plan(plan)
    execution = self.calculator_contract.execute(contract_plan, permission, "runtime-calculator-run")
    ...
    verification = self.calculator_contract.verify(contract_plan, execution)
```

All six `logger.record(...)` calls for the calculator path live in
`LocalAgentContract.run()` — which `_run_calculator` never calls. The runtime
re-implements the orchestration and drops the logging.

### Impact

- A user can run unlimited calculations with **zero audit trail**.
- Any future forensic reconstruction of a session is incomplete.
- The gap is silent: nothing reports that logging was skipped.

### Proposed minimal fix (NOT IMPLEMENTED)

Route the calculator through the contract's own `run()` so the existing logging
is used, **or** add the equivalent `logger.record(...)` calls to
`_run_calculator`. The first is smaller and reuses tested code; the second
avoids changing the contract's control flow.

Either way the fix must:

1. Log `run_started`, `plan_created`, `permission_decision`, `execution_result`,
   `verification_result`, `run_finished` for the calculator path.
2. Log **failed** and **blocked** calculator runs too, not only successes.
3. Never write the raw expression or instruction into the log — the existing
   `ActionLogger._safe_data` already redacts, and the fix must keep using it.
4. Not change any status value or any other tool's behaviour.

### Regression tests (already written, currently failing)

- `test_f1_calculator_success_is_audited`
- `test_f1_calculator_failure_is_audited`
- `test_f1_note_path_is_audited_for_contrast` (control, passes)
- `test_f1_audit_never_leaks_user_payload` (control, passes)

---

## F2 — an unsupported intent reports `failed`, not `blocked`

### Evidence

```
F2 unsupported: status='failed'   (expected 'blocked')
F2 error: 'plan validation failed: PlanValidationError'
F2b denied: status='blocked'      (control, correct)
```

### Root cause

`MockBrainAdapter.create_plan` answers an unrecognised instruction with a plan
whose tool is the literal string `"<unsupported-operation>"`:

```python
return {
    "tool": "<unsupported-operation>",
    "arguments": {},
    "rationale": "No deterministic mock mapping exists for this instruction.",
}
```

That string is not a valid tool name, so `RuntimePlan.from_candidate` raises
`PlanValidationError`, and `run()` returns `failed` via the generic
`_failure(...)` path. The refusal is therefore **indistinguishable from a
malfunction**.

### Impact

- "I don't understand that" and "something broke" produce the same status.
- A caller cannot tell a policy refusal from a crash, so it cannot choose the
  right spoken response.
- Any monitoring that counts `failed` as an error will over-report.

### Status vocabulary today

| Status | Count in source | Meaning |
|---|---|---|
| `failed` | 57 | something went wrong |
| `succeeded` | 29 | completed |
| `not_executed` | 20 | internal, not surfaced |
| `blocked` | 18 | refused by policy |
| `locked` | 3 | device locked |
| `needs_confirmation` | 2 | deferred to user |
| `expired` | 1 | token used |

There is **no** `unsupported` or `clarification_required` status.

### Proposed minimal fix (NOT IMPLEMENTED)

Two options, both small:

**Option A (preferred).** Have the brain signal "no plan" explicitly — return
`None` or a sentinel — and have `run()` map that to `blocked` with a clear
reason, before schema validation is attempted. This keeps the vocabulary
unchanged and fixes the semantics at the source.

**Option B.** Add an `unsupported` status distinct from `blocked`, and map the
`"<unsupported-operation>"` tool name to it. This is more expressive but adds a
new status value that every caller must learn.

**Recommendation: Option A.** It needs no new vocabulary, and "the brain could
not form a plan" is genuinely a refusal, not a distinct outcome.

The fix must:

1. Make an unsupported intent report `blocked` (or `unsupported`), never `failed`.
2. Keep `deny` → `blocked` unchanged.
3. Keep a genuine internal error → `failed` unchanged.
4. Not change the meaning of any existing status.

### Regression tests (already written, currently failing)

- `test_f2_unsupported_intent_reports_blocked_not_failed`
- `test_f2_status_vocabulary_is_distinguishable`
- `test_f2_unsupported_intent_has_no_side_effect` (control, passes)
- `test_f2_denied_tool_reports_blocked` (control, passes)

---

## Scope discipline

- No unrelated refactoring.
- No change to F3 policy values.
- No change to the D1/D2/D3 remediation.
- Both fixes are independent of each other and of F3.
