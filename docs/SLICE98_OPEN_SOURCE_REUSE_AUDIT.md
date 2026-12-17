# OPEN_SOURCE_REUSE_AUDIT — Slice 98 appendix

Appended as a separate appendix file because the main audit file (780 KB)
is larger than a single in-full API write; no statement in the main file
was altered. Base: feat/jumi-beast-architecture HEAD
6bf4dc22272661b019fb7fe4d0d34bfe3e9dcd36 (Slice 97). main stays
5b5c83bf4427126755d8756a6f1edcd2cde2b079 (untouched).

## Slice 98 — multi-agent execution hardening + real cache wiring

### What already worked (not rebuilt)

- Typed plan -> Permission Checker -> allowlisted execution ->
  postcondition verification -> log, with executed=True only on verified
  success (Slice 92 semantics, unchanged).
- Slice 94 explicit wiring: the bridge supplies the SpecialistExecutor;
  executor is None means no run. Unchanged.
- Session-time learning gate with preview / allow_once / allow_session /
  Deny, Deny stores nothing (Slice 74/91/93). Unchanged.
- bounded_cache.py (adapted Hermes agent/cache_bounds.py, MIT, pinned
  8638d83597e89a1f14c18b5059e7dafa42a9cc1b) was present-in-tree but
  UNWIRED as stated in the Slice 97 section.

### What was missing, and what changed

1. bounded_cache was unwired. Now a REAL caller: the scoped memory
   store's learning-custody and tombstone caches evict through
   bounded_cache.evict_oldest (memory.py, learning_custody_record and
   learning_tombstone_record), replacing the two inline
   pop(next(iter(...))) loops. The helper runs BEFORE the insert (it
   no-ops for a key already present) and stamp_of is constant, so min
   returns the first item in iteration order - the oldest key, exactly
   the previous policy. No behaviour change; the module is now WIRED.
2. No per-specialist least-privilege scope. New specialist_scope.py
   (original Jumi-native, stdlib only) adds SpecialistScope /
   SpecialistScopeRegistry / SpecialistMemoryView. A scope can only
   NARROW reach: out-of-scope resource, capability, memory scope or
   project is refused BEFORE the gateway and BEFORE any executor. No
   scope registered = no opinion, so pre-Slice-98 gateway-only
   behaviour is preserved exactly.
3. No instant revoke. SpecialistScopeRegistry.revoke drops the scope
   record and marks the agent revoked; the next request is denied
   specialist_revoked. Re-grant is an explicit owner act.
4. No bounded concurrency. AgentRosterService now takes max_concurrent
   (default 1) and refuses a second in-flight specialist request with
   concurrency_limit - never queued, never run in parallel.
5. No specialist memory isolation. SpecialistMemoryView writes and
   reads ONLY under specialist:<agent_id> (store PROJECT scope, owner
   as sole participant), so two specialists never see each other's
   entries. The namespace is derived, never caller-supplied.

### Upstream audit (this slice)

- LangGraph (langchain-ai/langgraph, commit
  4748a0f968a89d49985f1a5fdada93897e687afe, MIT - LICENSE read at that
  ref) - rejected for copy, pattern-only. libs/langgraph/pyproject.toml
  requires langchain-core>=1.4.7,<2, langgraph-checkpoint, langgraph-sdk,
  langgraph-prebuilt, xxhash, pydantic>=2.7.4 and Python >=3.11. That is
  a server-sized dependency closure, not phone-fit for Chaquopy.
- OpenManus (FoundationAgents/OpenManus, commit
  3309bf4e416fb1c74b008f3e86494439a31bad53, MIT - LICENSE read at that
  ref) - rejected for copy, pattern-only. requirements.txt pulls
  playwright~=1.51.0, docker~=7.1.0, browser-use~=0.13.3, crawl4ai~=0.6.3,
  huggingface-hub~=0.29.2, fastapi~=0.115.11, uvicorn, boto3, pillow,
  numpy, datasets. Browser automation, Docker and a web server are not
  phone-fit and would breach the no-unlimited-host-access rule.
- Hermes (8638d83597e89a1f14c18b5059e7dafa42a9cc1b, MIT) - cache_bounds
  copy from Slice 97 is now WIRED. No new Hermes copy.
- OpenClaw (1d87327f74b72c7d976b35a80071b09a7f3e9e18, MIT) - pattern-only
  (Node/TS daemon; no separable stdlib-only phone-fit file).
- Goose (b87aff279222ebf269f228651120043023c749bf, Apache-2.0) -
  pattern-only (Rust workspace; no separable phone-fit part).

### Dispositions

- Multi-agent + tool calling - pattern-only (scope/revoke/concurrency
  added in Jumi-native code; file/photo/browser stay tool_unmapped).
- Learning loop - pattern-only (gate unchanged; background_daily stays
  owner_approval_required / scheduler_not_shipped).
- Open-source component - integrated (Hermes cache_bounds.py, now WIRED).
- LangGraph / OpenManus - rejected for copy, pattern-only.

No device/Pixel/two-phone claim. No Kotlin caller added. No new
dependency.
