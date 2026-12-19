# Slice 132–134 review — confined specialist search, synthetic eval, compatibility gates

**Base:** `07173197d6adec86c7b84470097693a5c54ff926` (`feat/jumi-beast-architecture`)

## 1. Specialist search routing

Added two explicit specialist tasks: `search-files` (file role) and `search-photos` (photo role). They map only to the already-registered `local_file_note_search` and `local_photo_search` tools. The executor rejects empty queries, wrong roles, and mismatched resource scopes before it approaches the orchestrator. The caller's query is carried as tool input, not as a gateway resource identifier; gateway metadata therefore does not contain the search text.

The route still uses `AgentRosterService`'s existing `SpecialistScopeRegistry` preflight and gateway check, then `SpecialistExecutor` calls only `Orchestrator.execute_verified`. The orchestrator now maps both search tools to the existing read-only gateway resources (`file/read` and `folder/read`). Existing registry handlers and fresh re-derive verifiers remain the only implementations. Results remain names-only; there is no library, MediaStore, or new phone-access surface.

## 2. Runtime compatibility audit

Inspected the actual Android Gradle/CMake configuration before deciding. Existing native runner remains the vendored llama.cpp integration, with `n_gpu_layers=0`, `GGML_CPU_KLEIDIAI=OFF`, and `LLAMA_LLGUIDANCE=OFF`; NDK is `27.0.12077973`, CMake `3.22.1`, minSdk 26, and the existing Chaquopy runtime is pinned at `16.1.0`. No new engine or Android runtime was added.

- **Cedar:** upstream source at `cedar-policy/cedar`, inspected commit `37a8eb46fb16d68e232997d693855960e0c42e1b`, Apache-2.0. Rejected for integration: no verified Android artifact/load path and Jumi gate-parity tests were established.
- **Tink Java:** upstream `tink-crypto/tink-java`, inspected commit `b9a8ac3e46aef202b332a4f68911e0ab56fa48b6`, Apache-2.0. Upstream commit describes Android support, but no exact Jumi dependency pin, Android build/load test, or migration proof was completed. Rejected for this slice; existing crypto and pairing code remain unchanged.
- **GPU/NPU:** rejected; no enabled phone-fit backend and device proof. Existing CPU path remains.
- **Speculative decoding:** not wired into Jumi's existing runner; no code copied or enabled.
- **llguidance:** remains OFF and explicitly disabled fail-closed.

The status is exposed by `runtime_compatibility_status()`; it is a status report, not another engine.

## 3. Bluetooth

No Bluetooth sync transport, Bluetooth permissions, or Android hardware/pairing evidence was added. Existing pairing and signed-envelope scopes remain the only sync-related security path. This is not device-proven and must not be described as Bluetooth sync.

## 4. Training/evaluation preparation — code only

Added `training_pipeline.py`: strict JSONL loader for explicitly synthetic examples only; exact-field and language/provenance validation; duplicate/bench ID collision rejection; bench/training path separation; deterministic metadata-only evaluation report generation. It calls the existing `bench_harness`; it contains no training loop, dataset download, model call, or model weights. Benchmark inputs are not returned in evaluation reports.

## 5. Existing reuse preserved

The existing Hermes Agent bounded-cache helpers (`bounded_cache.py`) and `IterationBudget` remain intact and are reused by their existing memory/roster call sites. Both are attributed to Hermes Agent commit `8638d83597e89a1f14c18b5059e7dafa42a9cc1b`, MIT. No duplicate copy or dependency was added. The existing smolagents `1.23.0` Apache-2.0 `ToolCallingAgent` integration and vendored llama.cpp MIT runner are unchanged.

## 6. LangGraph / Goose upstream review

- **LangGraph:** inspected `langchain-ai/langgraph` at `a17c5dc0f228aeec0306ff935080b1a8479b1ea2` (MIT), including the real `libs/langgraph/langgraph/pregel/` runtime sources and `libs/langgraph/pyproject.toml`. It is a Python graph/checkpoint runtime with dependencies including `langchain-core`, `langgraph-checkpoint`, `langgraph-sdk`, `langgraph-prebuilt`, `xxhash`, and `pydantic`; no Android/Chaquopy load or Jumi invariant test was done. Pattern-only; no code copied.
- **Goose:** inspected `aaif-goose/goose` at `d7dcf763dfddd8e2fe123320fcee593c555406e6` (Apache-2.0), including `crates/goose/src/agents/extension.rs` and `crates/goose/Cargo.toml`. The real code is a broad Rust workspace with Tokio, reqwest, RMCP/MCP transports and optional local-inference stacks; not a phone-fit component for this Android/Chaquopy runtime. Pattern-only; no code copied.

No dependency, NOTICE, or SDK surface was added from either project.

## 7. Local SDK / signed registry

The existing `mcp_tools_export` + `validate_mcp_export` remain the local, registry-derived schema subset; `mcp_export_status()` continues to say shape-only, no server, no transport. `signed_tool_registry_status()` and `sign_tool_registry()` explicitly fail closed: no signing key, signature proof, registry backend, or signing service is present. This is not a signed registry or public network SDK.

## Not proven / not done

- Pixel/device installation, performance, voice, and hardware proof.
- Model weights, training run, training data download, or measured model accuracy.
- Live relay, live search provider, or vision provider.
- Licensed ASR/wake/TTS asset expansion; existing asset/license boundaries unchanged.
- Bluetooth hardware/permission/transport proof.
- Signed tool-registry keys or signature verification.
- GPU/NPU acceleration or speculative decoding.
- Grok-level parity; no parity claim is made.
