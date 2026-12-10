# smolagents foundation proof (isolated)

**Status: EXPERIMENT. Not production code. Not imported by the Android app.**

This directory answers one question: can a smolagents-style agent runtime sit
behind Jumi's existing JSON boundary without weakening the safety contract?

## What this is NOT

- **Not intelligence.** `ScriptedModel` is a test double that replays canned
tool calls. It has no reasoning, no planning, no language understanding.
- **Not the Android app.** The boundary is a Python JSON function that mirrors
`android_bridge.py`. No Kotlin, no Chaquopy, no device.
- **Not a provider integration.** No network egress, no API key, no model call.

## Run

```bash
pip install smolagents==1.23.0
python3 -m experiments.smolagents_proof.proof
```

Expected: `PASSED: 44   FAILED: 0`

## What it demonstrates

| # | Requirement | How |
|---|---|---|
| 1 | Android can talk to the runtime | JSON in, JSON out |
| 2 | Request reaches the agent | transcript asserted in model prompt |
| 3 | Agent produces a structured task | `ChatMessageToolCall` |
| 4 | Safe allowlisted tool executes | `word_count` |
| 5 | Result independently verified | `Verifier` rejects a fabricated value |
| 6 | Response returns to Android | `{reply, status, reason}` |
| 7 | Bangla in and out | Bangla transcript + Bangla word count |
| 8 | Provider replaceable | two `Model` objects, same runtime class |

## Safety controls proven

- Unknown tool -> `BLOCKED` (allowlist lives outside the model)
- Risky tool without approval -> `needs_confirmation`
- Approval is single-use, arg-bound, and expires
- `REFUSED` survives and is never success
- Tool exception -> `FAILED`, never fabricated success
- base64url JWT / `sk-` / `ghp_` / `AKIA` / bearer / password redacted
- False-positive control: plain English, Bangla, kebab-case untouched
- Session isolation: distinct runtimes; clear destroys one only
- Fail-closed on malformed JSON, missing id, non-bool `locked`

## Upstream

`smolagents` 1.23.0 — Apache-2.0 — https://github.com/huggingface/smolagents

Only the public API is used (`Model`, `Tool`, `ToolCallingAgent`).
**No upstream source is copied into this repository.**

## Deliberate design choice

`ToolCallingAgent` only. **Never `CodeAgent`.** smolagents' local Python
executor defaults to `executor_type="local"` and its `DANGEROUS_MODULES` list is
documented as *"non-exhaustive"* — a denylist. Jumi must not execute
model-authored Python in-process.
