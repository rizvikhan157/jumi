# Jumi-1 Integration Guide

**Audience:** whoever wires the fine-tuned Jumi-1 model into the frozen
architecture. Written to be followed without re-reading the whole codebase.

**Precondition:** architecture frozen at `agent/jumi-architecture-15day`.
No model fine-tuning was performed in this milestone.

---

## 1. The seam you plug into

There is exactly one place a model enters the system:

```python
# jumi_runtime/contracts.py
class ModelProvider(Protocol):
    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Any:  # -> Proposal
        ...
```

That is the entire contract. **One method.** It receives the prompt and the
list of available tools, and returns a `Proposal`. It has no handle on a tool,
a permission decision, or a memory write — and that is deliberate.

---

## 2. What a `Proposal` is

```python
# jumi_runtime/model.py
@dataclass(frozen=True)
class Proposal:
    kind: str          # "tool" | "answer"
    tool: str = ""
    args: dict[str, Any] = field(default_factory=dict)
```

- `kind="answer"` means "answer in text, no tool call".
- `kind="tool"` with `tool="word_count"` means "I propose calling this tool with
  these `args`".
- **The proposal is untrusted.** The gate decides whether it runs.

---

## 3. Three ways to integrate, in order of preference

### Option A — `CallableProvider` (recommended)

If Jumi-1 runs in-process (llama.cpp, ONNX, a bundled runtime), wrap the
inference call in a plain function:

```python
from jumi_runtime.providers import CallableProvider
from jumi_runtime.model import Proposal

def jumi1_propose(prompt: str, tools: list[dict]) -> Proposal:
    raw = my_jumi1_inference(prompt, tools)   # your model call
    return Proposal(
        kind=raw.get("kind", "answer"),
        tool=raw.get("tool", ""),
        args=raw.get("args", {}),
    )

provider = CallableProvider(jumi1_propose)
runtime = AgentRuntime(model=provider)   # verified: this exact call runs
```

`AgentRuntime.__init__(model=None, notes=None, clock=None)` — the model is the
only argument you need to change. The gate, allowlist and verifier are built
inside it, so a provider cannot reach them.

`CallableProvider` adapts it to the seam. Nothing else in the runtime changes.

### Option B — a dedicated provider class

If Jumi-1 needs lifecycle (model load, warm-up, unload), write a class with a
`propose()` method and register it in `ProviderRegistry`. Same contract, more
control.

### Option C — `smolagents` `ToolCallingAgent`

`smolagents_model.py` already adapts a `ToolCallingAgent` to this seam. Use it
only if you want smolagents' prompting loop. **`ToolCallingAgent` only —
`CodeAgent` is permanently forbidden** and is never constructed.

---

## 4. What you must NOT do

| Forbidden | Why |
|---|---|
| Let the model call a tool directly | The gate is the security boundary |
| Let the model add a tool to the allowlist | `ToolRegistry.get()` is the only lookup |
| Let the model register a verifier | `Verifier` is constructed by the runtime |
| Let the model write memory | The orchestrator decides, after verified success |
| Use `CodeAgent` | Unrestricted generated Python — permanent ban |
| Add `eval` / `exec` / dynamic import | Verified absent; keep it that way |
| Add a network client to the runtime | No HTTP, no API keys, no retries |
| Persist to disk without approval | RAM-only is a founder decision |

---

## 5. Prompt contract

The model receives `tools` as a list of dicts:

```json
[{"name": "word_count", "risky": false, "description": "Count words..."},
 {"name": "send_note",  "risky": true,  "description": "Send a short note..."}]
```

Your prompt must instruct Jumi-1 to emit a structured proposal. Two rules that
matter for safety:

1. **Never instruct the model to ask for approval itself.** Approval is the
   runtime's job. A model that says "I have confirmed with the user" is lying,
   and the gate ignores it.
2. **Never let the model invent a tool name.** An unknown name is `BLOCKED`, so
   a hallucinated tool fails closed — but it wastes a turn.

---

## 6. Bangla / Banglish handling

`voice.py` already normalises the transcript and detects language before the
model sees it. Jumi-1 should receive the **normalised** text, and the reply
language is chosen by `reply_language()`, not by the model. This keeps language
behaviour deterministic and testable.

If Jumi-1 is trained on raw Banglish, you may pass the pre-normalisation text
instead — but then language detection must still run, or Jumi will answer in the
wrong language.

---

## 7. Verification after integration

Run the existing suite first — it must still pass:

```bash
cd platform/android-voice/app/src/main/python
PYTHONPATH=. python3 -m pytest ../test/python -q
# expect: 96 passed
```

Then add, at minimum:

1. A test that a Jumi-1 proposal for an unknown tool is `BLOCKED`.
2. A test that a Jumi-1 proposal for `send_note` without a grant is
   `NEEDS_CONFIRMATION`.
3. A test that a Jumi-1 proposal claiming success is still re-verified by
   `Verifier` — the model's claim must never be trusted.

**Do not report Jumi-1 as integrated until a real model produces a real
proposal in a test.** A `ScriptedProvider` replaying canned output is not
integration.

---

## 8. Cost and privacy review before shipping

Adding a real provider is an explicit decision with its own review:

- **On-device** (llama.cpp / ONNX): no data leaves the phone. Preferred.
- **Hosted HTTP**: every transcript leaves the device. Requires a privacy
  review, a data-retention policy, and a cost model. The runtime deliberately
  contains no HTTP client so this cannot happen by accident.

---

## 9. Checklist

- [ ] Provider implements `propose(prompt, tools) -> Proposal`
- [ ] Registered via `CallableProvider` or `ProviderRegistry`
- [ ] `UnconfiguredProvider` replaced only in the composition root
- [ ] 96 existing tests still pass
- [ ] 3 new tests added (§7)
- [ ] No `CodeAgent`, no `eval`, no network client added
- [ ] Language detection still runs before the model
- [ ] Cost/privacy review completed if hosted
