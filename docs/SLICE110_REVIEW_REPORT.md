# Slice 110 review report

Base: `e680550` (Slice 109 fix-forward 2, CI 50285670619). Branch
`feat/jumi-beast-architecture` only; main
`5b5c83bf4427126755d8756a6f1edcd2cde2b079` untouched. All new code in
this slice is original Jumi code; nothing is copied from any upstream
project, no new dependency is installed, and `THIRD_PARTY_NOTICES.md`
is unchanged.

## Bugs found at base HEAD

### 1. Specialist least-privilege scope was dead code in the shipped app

`SpecialistScopeRegistry` (Slice 98) existed and was unit-tested, but
`android_bridge._new_roster_service()` built the roster with
`scope_registry=None`. In `AgentRosterService.request_execution` the
scope check is skipped entirely when the registry is `None` ("no
opinion"), so on the phone a specialist could reach anything the
gateway allowed — the least-privilege scope and the instant revoke
never ran.

Fixed: one module-level `_SCOPE_REGISTRY` is passed to every roster
instance the bridge builds, and rebuilt on `_drop_shared_books()` with
it. `reset()` installs a fresh registry and re-points the live roster
at it (the roster's agent list is kept, so a restored roster never
loses its specialists - only stale grants die). Three flat-scalar bridge functions expose the owner acts:
`agent_scope_grant`, `agent_scope_revoke`, `agent_scope_status`. A
scope can only NARROW reach — it never widens the gateway — and an
out-of-scope or revoked specialist is refused BEFORE the gateway and
BEFORE any executor.

### 2. `set_agent()` accepted any object as an LLM

With smolagents installed, `set_agent(object())` returned `True` and
replaced an explicitly-set model with a broken adapter, so the bridge
then answered nothing. The pre-existing failing test
`test_m5_smolagents_seam.py::test_set_agent_does_not_override_an_explicit_model_on_failure`
was this bug, not a stale test.

Fixed: `smolagents_model.is_llm()` requires a real smolagents `Model`
(or at least a callable `generate`). The check lives in
`smolagents_model.py` so `android_bridge.py` gains no new import root
(the slice-58 guard forbids that).

## What this slice installs

- `_SCOPE_REGISTRY` wired into `_new_roster_service()` and rebuilt on
  `_drop_shared_books()`.
- `agent_scope_grant` / `agent_scope_revoke` / `agent_scope_status`
  bridge functions (flat scalars, never raising, content-free).
- `AgentRosterReply` gains flat scope scalars `scopeEnforced`,
  `scopeRevoked`, `scopeResources`, `scopeCapabilities`,
  `scopeMemoryScopes`, `scopeProjectId`; `AgentRosterTransport` gains
  `agentScopeGrant`, `agentScopeRevoke`, `agentScopeStatus`;
  implemented in BOTH hosts (direct Chaquopy and reflective).
- `MainActivity` specialist card gains three owner-tap buttons
  (Grant scope / Revoke scope / Scope status) wired to those
  transport calls; strings added in `res/values/strings.xml`.
- `smolagents_model.is_llm()` + `set_agent()` validation.
- `test_beast_slice110.py` (8 tests) added to the CI workflow list.

## Guards held

Default-deny permission gateway remains the sole authority;
allowlist-only registration; `executed`/verified success only on
checked postconditions; exactly one `.handle(` in MainActivity and
`MotionFeel.` count 7 unchanged; no motion on permission/secure
surfaces touched; notices unchanged.

## What stays gated (unchanged)

- Jumi2 training/install, Pixel/second-phone proof: owner stages later.
- Live search needs the owner's validated https template; live relay
  needs the owner's https endpoint; vision needs an owner-approved
  provider; licensed EN ASR needs a licensed asset with license text.
- Keystore custody owner decisions (per-use/biometric vs session
  unlock; backup loss vs recovery passphrase; allowed secret types),
  relay model, first tool surface approval, daily-learning approval.

No device/Pixel/two-phone claim is made or implied.
