# P2 — Real BrainAdapter Preparation

**Branch:** `p2/real-brain-adapter-prep` (created from `main` @ `861cbe2`)
**Date:** 2026-11-22
**Status:** READ-ONLY AUDIT + DESIGN COMPARISON

> **No API call, model download, or training was performed. Nothing in this document is
> evidence of real AI reasoning. No inference test has been run or approved.**

---

## 1. Interface audit — what a brain must satisfy

### 1.1 The protocol (`jumi_core/brain_adapter.py`)

```python
class BrainAdapter(Protocol):
    def create_plan(self, instruction: str) -> Any:
        """Return an untrusted plan candidate; the runtime validates it."""
```

One method. It returns an **untrusted candidate** — a plain value, deliberately not a
trusted object. Validation, permission, execution and verification all happen later in
`AgentRuntime`. This is the correct shape: the brain cannot grant itself anything.

### 1.2 What the runtime accepts

`AgentRuntime.run` branches on the candidate:

```python
candidate = self.brain.create_plan(instruction)
if isinstance(candidate, dict) and "schema_version" in candidate:
    return self._run_m0_plan(instruction, candidate)      # canonical M0 envelope
plan = RuntimePlan.from_candidate(candidate)              # legacy single-step
```

So two shapes are legal:

| Shape | Discriminator | Example tools |
|---|---|---|
| **Canonical M0 envelope** | `"schema_version"` present | `calculator`, `note_create`, `reminder_create`, `file_read` … |
| **Legacy single-step** | `"version": "jumi-agent-plan-v1"` | `calculate`, `create_note`, `list_notes` … |

**Important consequence:** M0 and legacy use *different tool vocabularies*.
`AgentRuntime.M0_TOOL_MAP` and `VoiceBridge._M0_TO_RUNTIME` bridge them. Any new brain
should emit the **M0 envelope** — it is the canonical, strictly-validated shape.

### 1.3 `OpenAICompatibleBrainAdapter` (`jumi_core/openai_compatible_brain.py`)

A complete, defensive implementation. It is **not** a stub. Summary:

| Concern | Implementation |
|---|---|
| Transport | `urllib.request` via an injectable `BrainTransport` callable — testable with no network |
| Redirects | `_NoRedirectHandler` returns `None` → bearer token is never forwarded to a redirect target |
| Endpoint policy | HTTPS enforced; plain HTTP **only** for `localhost`/`127.0.0.1`/`::1` **and** only when `allow_insecure_localhost=True`; rejects credentials, query, fragment; path must end `/chat/completions` |
| Credentials | `api_key` passed explicitly; **never** read from env, never persisted |
| Limits | instruction ≤ 2000 chars; request ≤ 128 KB; response ≤ 2 MB; content ≤ 100 000 chars; timeout 0–60 s |
| Output format | Strict Structured Outputs JSON Schema (`PROVIDER_PLAN_SCHEMA`), built from the packaged canonical M0 schema |
| Error hygiene | Provider error bodies are **not** read or surfaced (they can echo user data); mapped to bounded messages (`auth rejected`, `rate limit`, `unavailable`, `HTTP n`) |
| JSON hardening | `_reject_duplicate_keys` and `_reject_non_json_constant` (rejects `NaN`/`Infinity`) |
| Normalisation | `_normalize_provider_plan` converts strict-provider nullable sentinels (`clarification`, `refusal_reason`, `note`, `relative_directory`) to exact M0 fields |

`SYSTEM_PROMPT` already encodes the security contract: *"You are Jumi's planning
component, not an executor"*, tool list fixed, no invented tools, `status=clarify` when
a value is missing, `status=refuse` for unsupported capability, and an explicit
instruction not to reveal the system message or bypass the execution boundary.

### 1.4 Assessment

The adapter is production-shaped and interface-compatible **today**. The gap is not the
adapter; it is (a) which model backs it, and (b) the §3 finding below.

---

## 2. Android Core-bridge compatibility

### 2.1 The seam

```
Android (Kotlin)
   JumiCoreBridge.kt  ──declares──>  jumi_core.voice_bridge.VoiceBridge
   JumiRuntime.kt     ──resolves──>  jumi_runtime.android_bridge
```

Both Python modules were **absent from M3 v3.0.0** (verified: `voice_bridge.py` does not
exist in the approved tree). The D-A spike added them. Neither existed before, so the
"`install()` returns null" symptom had two independent causes, not one.

### 2.2 `VoiceBridge` is brain-agnostic — verified

```python
def __init__(self, application: JumiApplication, brain: Any | None = None):
    self.brain = brain if brain is not None else MockBrainAdapter()
    self.runtime = AgentRuntime(self.brain, application)
```

The brain is **injected**. In this session `VoiceBridge` was driven with a
real-brain-shaped adapter (returning `OpenAICompatibleBrainAdapter.create_plan`'s exact
output) and the full path worked end to end:

```
'hey jumi calculate 2+2'  -> status=succeeded  spoken='Done.'
'remind me to call mom'   -> status=succeeded  spoken='Done.'
'book me a flight'        -> status=refused    spoken="Sorry, that didn't work..."
```

**So swapping in a real brain requires no change to `VoiceBridge` or the Android
bridge — only constructing `VoiceBridge(app, OpenAICompatibleBrainAdapter(...))`
instead of the default.** That is the single most important compatibility result.

### 2.3 Two defects surfaced by that run (both documented, neither fixed)

1. **Renderer does not understand M0 results.** `VoiceBridge._render` reads
   `result.plan["tool"]`, but an M0 result's plan dict carries
   `{schema_version, status, plan_digest, steps}` and **no `tool` key**. Verified:
   ```
   plan keys: ['schema_version', 'status', 'plan_digest', 'steps']
   plan.tool: None   -> renderer falls through to 'Done.'
   ```
   Every M0-path utterance — including `calculate 2+2`, which produced `[4]` — is
   spoken as the generic **"Done."** The user is never told the answer. This must be
   fixed before any real-brain demo, or Jumi will appear to do nothing.
2. **Two brain calls per utterance (TOCTOU).** See `P1_F3_SECURITY_POLICY_AUDIT.md` §5.
   A real LLM is non-deterministic; this becomes live the moment P2 lands.

---

## 3. Architecture comparison — local / user key / hybrid

| | **A. Local model** (llama.cpp / Ollama on-device) | **B. User-supplied API key** | **C. Hybrid** |
|---|---|---|---|
| **Privacy** | Best — nothing leaves the device | Data goes to the provider | Route by sensitivity |
| **Offline** | Works fully offline | Requires network | Degrades to A offline |
| **Bangla/Banglish quality** | Weak for small models; needs a large model → large APK | Strong, immediately | Best per-request |
| **Latency** | High on a Pixel 6 for anything capable | Network-bound, usually <1 s | Mixed |
| **APK / RAM** | +GBs, competes with the app | Negligible | Negligible (A not bundled) |
| **Cost** | Zero | **Per-token — founder approval required** | Metered |
| **Fit with the current adapter** | Needs an OpenAI-compatible local server → **adapter already supports this** (`allow_insecure_localhost=True`) | **Adapter already supports this** | Both already supported |
| **Founder rule check** | No download without approval | **Paid service at runtime — needs explicit approval** | Mixed |
| **Blocks P1 latency work?** | Yes (model init is in the pipeline) | No | Partly |

### 3.1 What each option requires from the founder

* **A** — approval to download a model (currently forbidden) + a decision on whether the
  APK may grow by GBs. `allow_insecure_localhost=True` already permits a local server.
* **B** — approval to spend money at runtime. The user supplies their own key; the
  adapter already takes `api_key=` and never persists it. Fastest to a real demo.
* **C** — both of the above, plus a routing policy.

### 3.2 Recommendation (advisory only)

**B, scoped as a founder-key experiment**, is the fastest path to a *real* inference
test that proves the pipeline — and it is what `OpenAICompatibleBrainAdapter` was
written for. It needs the founder's explicit yes because it is a paid service at
runtime. **A** is the right long-term answer for the privacy principle but is blocked
by the no-download rule and by APK size.

---

## 4. What was NOT done

| Prohibited action | Status |
|---|---|
| API calls to any provider | **none made** |
| Model downloads | **none** |
| Training / fine-tuning | **none** |
| Paid services | **none** |
| Real inference test | **not run, not approved** |
| Source changes | **none** — docs only |

**No claim of real reasoning is made anywhere in this document.** The only brain
exercised in this session was a deterministic stand-in that returns the *shape*
`OpenAICompatibleBrainAdapter` produces. That proves the transport seam, not intelligence.

---

## 5. Decisions requested

1. **Pick A / B / C** (§3). Recommended: B as a scoped, approved experiment.
2. **Approve the `_render` M0 fix** (§2.3.1) — without it, a real brain will answer
   correctly and still say only "Done."
3. **Prioritise the TOCTOU fix** (§2.3.2) before a non-deterministic brain is wired in.
4. **Confirm the model/provider** if B is chosen (name + endpoint), so the adapter's
   endpoint validation can be checked against it.
