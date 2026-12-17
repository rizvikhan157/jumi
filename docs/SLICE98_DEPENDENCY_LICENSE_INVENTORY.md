# DEPENDENCY_LICENSE_INVENTORY — Slice 98 appendix

Appended as a separate appendix file (the main inventory is 308 KB, larger
than a single in-full API write); no statement in the main file was altered.
Base: feat/jumi-beast-architecture HEAD
6bf4dc22272661b019fb7fe4d0d34bfe3e9dcd36 (Slice 97).

## Slice 98 — current section

### New / changed first-party files

- platform/android-voice/app/src/main/python/jumi_runtime/specialist_scope.py
  - NEW, original Jumi-native, stdlib only. No third-party code.
- platform/android-voice/app/src/main/python/jumi_runtime/agent_roster.py
  - scope registry hook, bounded concurrency, grant_scope / revoke_scope /
  scope_status. No new dependency.
- platform/android-voice/app/src/main/python/jumi_runtime/memory.py - the
  two learning caches now evict through the already-present bounded_cache.
- platform/android-voice/app/src/test/python/test_beast_slice98.py - NEW tests.

### Third-party components touched this slice

- Hermes agent/cache_bounds.py - MIT, pinned
  8638d83597e89a1f14c18b5059e7dafa42a9cc1b. Copied in Slice 97 and
  attributed in THIRD_PARTY_NOTICES.md Appendix 4; this slice only WIRES it
  to a real caller. No new copy, no new notice entry.
- LangGraph (4748a0f968a89d49985f1a5fdada93897e687afe, MIT) - rejected for
  copy; pattern-only. Deps: langchain-core, langgraph-checkpoint,
  langgraph-sdk, langgraph-prebuilt, xxhash, pydantic, Python >=3.11.
- OpenManus (3309bf4e416fb1c74b008f3e86494439a31bad53, MIT) - rejected for
  copy; pattern-only. Deps: playwright, docker, browser-use, crawl4ai,
  huggingface-hub, fastapi, uvicorn, boto3, pillow, numpy, datasets.
- OpenClaw (1d87327f74b72c7d976b35a80071b09a7f3e9e18, MIT) and Goose
  (b87aff279222ebf269f228651120043023c749bf, Apache-2.0) - pattern-only.

### Dependency count

Unchanged. No package added to the APK, the Chaquopy closure or the CI test
environment by this slice.
