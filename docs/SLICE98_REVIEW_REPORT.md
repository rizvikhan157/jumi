# Slice 98 — review report (multi-agent execution hardening + real cache wiring)

Base HEAD used: `6bf4dc22272661b019fb7fe4d0d34bfe3e9dcd36` (feat/jumi-beast-architecture,
Slice 97), parent `2aca17c75566dda3ea296ba2d2b3b3c2dc3a5d06`.
`main` verified unchanged at `5b5c83bf4427126755d8756a6f1edcd2cde2b079`.

## What already worked (not rebuilt)

- Typed plan -> Permission Checker -> allowlisted execution -> postcondition
  verification -> log, with `executed=True` only on verified success (Slice 92).
- Slice 94 explicit wiring: the bridge supplies the SpecialistExecutor; executor
  None = no run.
- Session-time learning gate (preview / allow_once / allow_session / Deny, Deny
  stores nothing).
- `bounded_cache.py` (adapted Hermes `agent/cache_bounds.py`, MIT) present but
  UNWIRED, as the Slice 97 section stated.

## What was missing, and what changed

1. **`bounded_cache` was unwired.** Now a real caller: the scoped memory store's
   learning-custody and tombstone caches evict through
   `bounded_cache.evict_oldest` (`memory.py`). The helper runs before the insert
   (it no-ops for a key already present) and `stamp_of` is constant, so `min`
   returns the first item in iteration order — the oldest key, exactly the
   previous policy. No behaviour change; the module is now WIRED.
2. **No per-specialist least-privilege scope.** New `specialist_scope.py`
   (original Jumi-native, stdlib only): `SpecialistScope` /
   `SpecialistScopeRegistry` / `SpecialistMemoryView`. A scope can only NARROW
   reach — out-of-scope resource/capability/memory scope/project is refused
   BEFORE the gateway and BEFORE any executor. No scope registered = no opinion,
   so pre-Slice-98 gateway-only behaviour is preserved exactly.
3. **No instant revoke.** `revoke` drops the scope record and marks the agent
   revoked; the next request is denied `specialist_revoked`. Re-grant is an
   explicit owner act.
4. **No bounded concurrency.** `AgentRosterService` takes `max_concurrent`
   (default 1) and refuses a second in-flight request with `concurrency_limit` —
   never queued, never parallel.
5. **No specialist memory isolation.** `SpecialistMemoryView` writes and reads
   ONLY under `specialist:<agent_id>` (store PROJECT scope, owner as sole
   participant). The namespace is derived, never caller-supplied.

## Upstream audit (this slice)

| Project | Commit | License | Verdict |
|---|---|---|---|
| LangGraph | `4748a0f968a89d49985f1a5fdada93897e687afe` | MIT | rejected for copy, pattern-only |
| OpenManus | `3309bf4e416fb1c74b008f3e86494439a31bad53` | MIT | rejected for copy, pattern-only |
| Hermes | `8638d83597e89a1f14c18b5059e7dafa42a9cc1b` | MIT | cache_bounds copy (Slice 97) now WIRED |
| OpenClaw | `1d87327f74b72c7d976b35a80071b09a7f3e9e18` | MIT | pattern-only |
| Goose | `b87aff279222ebf269f228651120043023c749bf` | Apache-2.0 | pattern-only |

LangGraph's `libs/langgraph/pyproject.toml` requires langchain-core,
langgraph-checkpoint, langgraph-sdk, langgraph-prebuilt, xxhash, pydantic and
Python >=3.11 — a server-sized closure, not phone-fit for Chaquopy. OpenManus's
`requirements.txt` pulls playwright, docker, browser-use, crawl4ai,
huggingface-hub, fastapi, uvicorn, boto3, pillow, numpy, datasets — browser
automation, Docker and a web server, not phone-fit and a breach of the
no-unlimited-host-access rule.

## Tests

- New: `test_beast_slice98.py` — 17 tests.
- Full CI list (103 files, exactly the workflow's list): **1134 passed**.
- Baseline before this slice: 1117 passed. Delta +17.

## Honest statement

No push to any branch other than `feat/jumi-beast-architecture`; no force-push;
`main` untouched. No Kotlin caller added. No device / Pixel / two-phone proof;
no works-on-phone claim. `file`/`photo`/`browser` stay `tool_unmapped`. No new
dependency. Keystore custody and pairing relay remain owner decisions.
