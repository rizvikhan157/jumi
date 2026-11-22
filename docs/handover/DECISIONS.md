# Jumi — Decisions Requiring Founder Approval

**Snapshot:** 2026-11-22

Each item below is a decision this agent must not take unilaterally.

## D1 — Where is `jumi_core`?

**Blocking.** The M1/M2/M3 Python core (AgentRuntime, plan schema, tool
allowlist, JSONL audit log, notes/calculator tools) is **not** in
`rizvikhan157/jumi` and **not** in Google Drive. Searches for `jumi_core`,
`agent_runtime`, `AgentRuntime` and `application/x-python` returned nothing.

Options:
- (a) It exists in another repository/account — founder supplies the location.
- (b) It exists only in a previous agent's sandbox and is lost — must be
  rebuilt from the M1/M2/M3 specifications.
- (c) It was never committed.

**This must be answered before Priority 3 (Core integration) can start.**

## D2 — Stable release keystore

Every CI build is signed with a fresh debug key, so every APK requires an
uninstall, which wipes app data and the assistant assignment. A stable
release keystore would end this cycle.

Requires founder approval because it changes signing and the keystore must be
stored as a CI secret (never in Git).

## D3 — Which build is the protected "known-good"?

This agent's reading: **dev37b-vc6** (versionCode 6, 111,406,545 bytes,
SHA-256 `e2d1270…1a01ec`) is the current candidate, because it is the only
build with versionCode 6 and it is the one the founder reports as hearing
speech.

Confirm before any new build replaces it.

## D4 — English ASR in the shipping build

The lite build removes `assets/asr/en/` (375 MB). If English recognition is a
product requirement, the build strategy must change (Play Asset Delivery,
first-run download, or a smaller English model). This is a product decision.

## D5 — `jumi_core` embedding mechanism

Chaquopy + NDK is the documented path, but it is a build-environment change
with licence and APK-size implications. Alternatives: a local HTTP service on
the device, or a Termux-style sidecar. Needs a decision before implementation.

## D6 — Scope of the next development phase

The founder's instruction is: do not start large feature development yet.
This agent proposes the voice-speed profiling and Core-integration plans in
`ENGINEERING_ROADMAP.md` and awaits approval before writing code.
