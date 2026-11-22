# Cross-reference: P2 findings that affect P1

This file exists so the P1 security work can be picked up without re-reading the whole
P2 document.

1. **`VoiceBridge._render` does not understand M0 results.** It reads
   `result.plan["tool"]`, which does not exist on an M0 plan dict
   (`{schema_version, status, plan_digest, steps}`). Every M0 utterance is spoken as
   the generic `"Done."` — even `calculate 2+2`, whose result was `[4]`.
   *Affects:* user-visible correctness; also makes any security test that asserts on
   spoken text unreliable.

2. **Two brain calls per utterance (TOCTOU).** `VoiceBridge._preflight` calls
   `brain.create_plan`, then `AgentRuntime.run` calls it again. Reproduced: a brain that
   flips from `note_list` to `note_create` between calls commits a **write on a locked
   device** and reports success. Not exploitable with `MockBrainAdapter`; live with any
   non-deterministic LLM.
   *Affects:* P1 §5, and the locked-device gate.

3. **The M0 multi-step path never consults `requires_confirmation`.** With reminders
   forced to `confirm=True` in memory, the legacy path returned `needs_confirmation`
   while the M0 path did not.
   *Affects:* P1 §2.2 — the F3 fix alone is not sufficient for the M0 path.
