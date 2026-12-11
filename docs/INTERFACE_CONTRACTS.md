# Jumi — Component & Interface Contracts

**Source of truth:** `jumi_runtime/contracts.py` (220 lines, structural types only).
Every layer talks to its neighbours through a `Protocol` defined there, never
through a concrete class. Swapping the model provider, the memory backend or the
tool registry changes one constructor argument and nothing else.

---

## 1. Why Protocols, not base classes

A `Protocol` is a structural type: any object with the right method satisfies it,
with no inheritance and no import of the layer that implements it. That is what
keeps `contracts.py` importable by every layer without a cycle — it imports
nothing from the runtime.

---

## 2. The nine seams

### `ModelProvider` — the untrusted seam

```python
class ModelProvider(Protocol):
    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Any:  # -> Proposal
        ...
```

**The most important contract in the system.** It returns a `Proposal` and
nothing else. It has no handle on a tool, a permission decision, or a memory
write. A provider that tries to act directly has no method to do it with.

Implementations: `UnconfiguredProvider` (honest default), `ScriptedProvider`
(test double), `CallableProvider` (adapts a plain function — how Jumi-1 plugs in).

### `ToolHandler`

```python
class ToolHandler(Protocol):
    def __call__(self, **kwargs: Any) -> Any: ...
```

A callable. It may raise `PermissionDenied` to refuse; the executor maps that to
`REFUSED`, never to success.

### `ToolRegistry`

```python
class ToolRegistry(Protocol):
    def get(self, name: str) -> Any | None:   # -> ToolSpec | None
    def names(self) -> list[str]: ...
    def describe(self) -> list[dict[str, Any]]: ...
```

**Absence is denial.** `get()` returning `None` is the only signal the gate needs
to block an unknown tool.

### `PermissionPolicy`

```python
class PermissionPolicy(Protocol):
    def check(self, tool: str, args: dict[str, Any]) -> Any:  # -> Outcome
        ...
```

Called **outside** the model. Returns an `Outcome` whose status is one of the
11-value vocabulary.

### `ResultVerifier`

```python
class ResultVerifier(Protocol):
    def verify(self, tool: str, args: dict[str, Any], outcome: Any) -> Any: ...
```

Re-derives truth. A tool with no verification path returns `UNKNOWN` — an
unverified success can never be reported as success.

### `MemoryStore`

```python
class MemoryStore(Protocol):
    def remember(self, owner: str, text: str, source: str = "chat") -> int: ...
    def recall(self, owner: str, query: str = "", limit: int = 20) -> list[Any]: ...
    def forget(self, owner: str, entry_id: int) -> bool: ...
    def clear(self, owner: str) -> None: ...
```

Owner-scoped by signature — there is no way to read another owner's memory
without passing their id, and the shipped implementation caps and redacts.

### `SkillRegistry`

```python
class SkillRegistry(Protocol):
    def register(self, skill: Any) -> None: ...
    def get(self, name: str) -> Any | None: ...
    def enable(self, name: str) -> bool: ...
    def disable(self, name: str) -> bool: ...
    def active(self) -> list[Any]: ...
```

**Enabling a skill does not grant permission.** It only makes the skill's tools
*eligible* to be proposed. The gate still checks every call.

### `CheckpointStore`

```python
class CheckpointStore(Protocol):
    def save(self, run_id: str, state: dict[str, Any]) -> None: ...
    def load(self, run_id: str) -> dict[str, Any] | None: ...
    def drop(self, run_id: str) -> None: ...
```

Shipped implementation is `InMemoryCheckpoints` — RAM only, per the no-disk rule.

### `EventSink`

```python
class EventSink(Protocol):
    def emit(self, level: str, event: str, **fields: Any) -> None: ...
```

Every event passes through `redact()` before it reaches a sink.

### `PlatformBridge` — Windows / robotics

```python
class PlatformBridge(Protocol):
    def name(self) -> str: ...
    def capabilities(self) -> list[str]: ...
    def invoke(self, capability: str, args: dict[str, Any]) -> Any: ...
```

A non-Android surface implements this and is driven by the **same** runtime, the
**same** gate and the **same** verifier. There is no privileged path.

---

## 3. The status vocabulary (frozen, 11 values)

| Status | Meaning |
|---|---|
| `SUCCEEDED` | Verified success with usable data |
| `PARTIAL` | Verified partial result |
| `FAILED` | Tool ran and failed |
| `BLOCKED` | Gate refused — unknown tool, denial |
| `CLARIFY` | Needs a clarifying question |
| `REFUSED` | Tool body refused |
| `NEEDS_CONFIRMATION` | Risky action awaiting approval |
| `LOCKED` | Device/session locked |
| `EXPIRED` | Grant expired |
| `EMPTY` | Valid call, no data |
| `UNKNOWN` | Cannot be verified |

`Outcome.is_success` is deliberately strict: only `SUCCEEDED` and `PARTIAL`.

---

## 4. Contract → implementation map

| Contract | Shipped implementation | File |
|---|---|---|
| `ModelProvider` | `UnconfiguredProvider`, `ScriptedProvider`, `CallableProvider` | `providers.py` |
| `ToolHandler` | `NoteStore.send`, `_word_count`, `_forbidden` | `tools.py` |
| `ToolRegistry` | `ToolRegistryImpl` | `tool_registry.py` |
| `PermissionPolicy` | `GatedExecutor` + `Allowlist` + `ApprovalLedger` | `security.py` |
| `ResultVerifier` | `Verifier` | `security.py` |
| `MemoryStore` | `LongTermMemory` | `memory.py` |
| `SkillRegistry` | `SkillRegistry` | `skills.py` |
| `CheckpointStore` | `InMemoryCheckpoints` | `workflow.py` |
| `EventSink` | `RingBufferSink` | `observability.py` |
| `PlatformBridge` | `InMemoryPlatformBridge` | `platform.py` |

---

## 5. Invariants the contracts enforce structurally

1. **The model cannot act.** `propose()` returns data; there is no execute method.
2. **The model cannot widen the tool set.** `ToolRegistry.get()` is the only
   lookup, and absence is denial.
3. **The model cannot bless its own result.** `ResultVerifier` is a separate
   object, registered at construction, never reachable from a `Proposal`.
4. **The model cannot write memory.** `remember()` is called by the orchestrator,
   only after a verified success.
5. **No layer writes to disk.** No contract has a persistence method; the
   checkpoint and memory stores are in-memory by design.
