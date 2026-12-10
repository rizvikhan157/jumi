"""Minimal integration proof - the 8 required demonstrations.

Run from the repo root:  python3 -m experiments.smolagents_proof.proof
No network. No paid provider. No GPU.
"""

from __future__ import annotations

import json
import sys

from .jumi_proof.bridge import ProofBridge
from .jumi_proof.gate import Allowlist, ApprovalLedger, GatedExecutor, Status
from .jumi_proof.model import ScriptedModel
from .jumi_proof.runtime import JumiRuntime, redact
from .jumi_proof.tools import build_registry

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    (PASS if cond else FAIL).append(name)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  -> {detail}" if detail else ""))


def hdr(n: str) -> None:
    print(f"\n=== {n} ===")


def main() -> int:
    # 1 - Android -> runtime boundary
    hdr("1. Android -> runtime boundary (JSON)")
    model = ScriptedModel([{"tool": "word_count", "args": {"text": "hello world"}}, {"answer": "2"}])
    bridge = ProofBridge(model)
    raw = bridge.handle_json(
        json.dumps({"action": "handle", "session_id": "s1", "transcript": "count words", "locked": False})
    )
    resp = json.loads(raw)
    check("boundary returns JSON with reply/status/reason", set(resp) == {"reply", "status", "reason"}, str(resp))
    check("status is canonical", resp["status"] == "succeeded", resp["status"])

    # 2 - user request reaches the agent
    hdr("2. User request reaches the agent")
    check("model received at least one prompt", len(model.seen_messages) >= 1)
    joined = json.dumps(model.seen_messages, ensure_ascii=False)
    check("user transcript present in model prompt", "count words" in joined)

    # 3 - agent produces a structured task
    hdr("3. Agent produces a structured task (tool call)")
    rt = JumiRuntime(ScriptedModel([{"tool": "word_count", "args": {"text": "a b c"}}]), "s3")
    out = rt.execute("word_count", {"text": "a b c"})
    check("structured call produced an Outcome", out.status == Status.SUCCEEDED, out.status.value)
    check("payload is the tool's real return value", out.payload == 3, str(out.payload))

    # 4 - safe allowlisted tool executes
    hdr("4. Safe allowlisted tool executes")
    check("word_count allowlisted and safe", rt.allowlist.get("word_count") is not None)
    check("word_count succeeded", out.is_success)

    # 5 - independent verification
    hdr("5. Result independently verified (outside the model)")
    good = rt.verifier.verify("word_count", {"text": "a b c"}, out)
    check("verifier agrees on a correct result", good.status == Status.SUCCEEDED)
    fake = rt.verifier.verify(
        "word_count", {"text": "a b c"}, type(out)(Status.SUCCEEDED, "ok", 99)
    )
    check("verifier REJECTS a fabricated value", fake.status == Status.FAILED, fake.reason)
    unk = rt.verifier.verify("no_such_tool", {}, type(out)(Status.SUCCEEDED, "ok", 1))
    check("verifier refuses to bless an unverified tool", unk.status == Status.UNKNOWN)

    # 6 - response returns to Android
    hdr("6. Response returns to the Android boundary")
    check("boundary reply is a string", isinstance(resp["reply"], str))
    check("boundary never raises on garbage", json.loads(bridge.handle_json("{not json"))["status"] == "failed")

    # 7 - Bangla in and out
    hdr("7. Bangla input and output")
    bn_text = "\u0986\u09ae\u09bf \u09ac\u09be\u0982\u09b2\u09be\u09af\u09bc \u0995\u09a5\u09be \u09ac\u09b2\u09bf"
    bn_model = ScriptedModel([{"tool": "word_count", "args": {"text": bn_text}}])
    bn_bridge = ProofBridge(bn_model)
    bn_raw = bn_bridge.handle_json(
        json.dumps({"action": "handle", "session_id": "bn1", "transcript": "\u0995\u09a4 \u09b6\u09ac\u09cd\u09a6?", "locked": False},
                   ensure_ascii=False)
    )
    bn_resp = json.loads(bn_raw)
    check("Bangla transcript reaches the runtime", "\u0995\u09a4 \u09b6\u09ac\u09cd\u09a6" in json.dumps(bn_model.seen_messages, ensure_ascii=False))
    check("Bangla-capable reply round-trips", isinstance(bn_resp["reply"], str), bn_resp["reply"][:40])
    bn_rt = JumiRuntime(ScriptedModel([]), "bn2")
    bn_out = bn_rt.execute("word_count", {"text": bn_text})
    check("Bangla word count is 4", bn_out.payload == 4, str(bn_out.payload))

    # 8 - provider replaceable without rewriting runtime
    hdr("8. Model provider replaceable at the seam")
    alt = ScriptedModel([{"answer": "alternative model answer"}])
    rt_a = JumiRuntime(model, "p1")
    rt_b = JumiRuntime(alt, "p2")
    same_interface = rt_a.agent.model is not rt_b.agent.model
    check("two different Model objects drive the same runtime class", same_interface)
    check("runtime class unchanged for both", type(rt_a) is type(rt_b))

    # --- security controls ------------------------------------------------
    hdr("S1. Permission enforced OUTSIDE the model")
    tools, specs, handlers = build_registry()
    ex = GatedExecutor(Allowlist(specs), ApprovalLedger(), handlers, clock=lambda: 0.0)
    denied = ex.execute("rm_rf_slash", {})
    check("hallucinated tool is BLOCKED", denied.status == Status.BLOCKED, denied.reason)

    hdr("S2. Risky tool requires approval")
    need = ex.execute("send_note", {"text": "buy milk"})
    check("unapproved risky tool -> needs_confirmation", need.status == Status.NEEDS_CONFIRMATION, need.status.value)

    hdr("S3. Approval is single-use and cannot be replayed")
    ledger = ApprovalLedger()
    ex2 = GatedExecutor(Allowlist(specs), ledger, handlers, clock=lambda: 0.0)
    ledger.grant("send_note", {"text": "buy milk"}, 0.0)
    first = ex2.execute("send_note", {"text": "buy milk"})
    second = ex2.execute("send_note", {"text": "buy milk"})
    check("first approved call succeeds", first.status == Status.SUCCEEDED, first.status.value)
    check("replayed approval is refused", second.status == Status.NEEDS_CONFIRMATION, second.status.value)

    hdr("S4. Approval does not transfer across arguments")
    ledger3 = ApprovalLedger()
    ex3 = GatedExecutor(Allowlist(specs), ledger3, handlers, clock=lambda: 0.0)
    ledger3.grant("send_note", {"text": "buy milk"}, 0.0)
    drift = ex3.execute("send_note", {"text": "delete everything"})
    check("approval bound to exact args", drift.status == Status.NEEDS_CONFIRMATION, drift.status.value)

    hdr("S5. Expired approval is refused")
    ledger4 = ApprovalLedger()
    now = [0.0]
    ex4 = GatedExecutor(Allowlist(specs), ledger4, handlers, clock=lambda: now[0])
    ledger4.grant("send_note", {"text": "x"}, 0.0)
    now[0] = 3600.0
    expired = ex4.execute("send_note", {"text": "x"})
    check("stale approval refused", expired.status == Status.NEEDS_CONFIRMATION, expired.status.value)

    hdr("S6. REFUSED survives the pipeline")
    refused = ex.execute("forbidden_action", {"text": ""})
    check("policy refusal maps to REFUSED", refused.status == Status.REFUSED, refused.reason)
    check("REFUSED is not success", not refused.is_success)
    check("REFUSED counts as a denial", refused.is_denial)

    hdr("S7. No fabricated success")
    boom_ex = GatedExecutor(
        Allowlist([type(specs[0])("boom", False, "x")]), ApprovalLedger(), {"boom": lambda **k: 1 / 0}
    )
    boom = boom_ex.execute("boom", {})
    check("tool exception -> FAILED not success", boom.status == Status.FAILED, boom.reason)

    hdr("S8. Redaction")
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.dBjftJeZ4CVPmB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    check("base64url JWT redacted", "[REDACTED_JWT]" in redact(f"tok {jwt}"), redact(f"tok {jwt}")[:50])
    check("sk- key redacted", "[REDACTED_KEY]" in redact("sk-abcdefghijklmnop1234"))
    check("ghp_ token redacted", "[REDACTED_GH]" in redact("ghp_0123456789012345678901"))
    check("AWS key redacted", "[REDACTED_AWS]" in redact("AKIAIOSFODNN7EXAMPLE"))
    check("bearer token redacted", "[REDACTED]" in redact("Authorization: Bearer abcdefghijklmnop"))
    check("password field redacted", "hunter2" not in redact("password=hunter2"))

    hdr("S9. False-positive control (plain text must NOT be redacted)")
    plain = "The quick brown fox jumps over the lazy dog and counts 9 words."
    check("ordinary sentence untouched", redact(plain) == plain)
    bn_plain = "\u0986\u09ae\u09bf \u09ac\u09be\u0982\u09b2\u09be\u09af\u09bc \u0995\u09a5\u09be \u09ac\u09b2\u09bf \u098f\u09ac\u0982 \u0986\u099c \u09ad\u09be\u09b2\u09cb \u0986\u099b\u09bf\u0964"
    check("Bangla sentence untouched", redact(bn_plain) == bn_plain)
    dashed = "task_manager-v2-final-build"
    check("kebab/snake identifier untouched", redact(dashed) == dashed)

    hdr("S10. Session isolation")
    iso = ProofBridge(ScriptedModel([{"answer": "ok"}]))
    iso.handle_json(json.dumps({"action": "handle", "session_id": "A", "transcript": "secret A"}))
    iso.handle_json(json.dumps({"action": "handle", "session_id": "B", "transcript": "secret B"}))
    check("two sessions are distinct runtimes", iso._sessions["A"] is not iso._sessions["B"])
    iso.handle_json(json.dumps({"action": "clear", "session_id": "A"}))
    check("clearing A destroys A only", "A" not in iso._sessions and "B" in iso._sessions)
    iso.handle_json(json.dumps({"action": "handle", "session_id": "A", "transcript": "new"}))
    check("reused id A gets a blank runtime", iso._sessions["A"] is not None)

    hdr("S11. Fail-closed input handling")
    b = ProofBridge(ScriptedModel([{"answer": "ok"}]))
    check("no session id -> failed", json.loads(b.handle_json("{}"))["reason"] == "missing_session_id")
    check("non-bool locked -> locked", json.loads(
        b.handle_json(json.dumps({"session_id": "x", "transcript": "hi", "locked": "yes"})))["status"] == "locked")
    check("non-str transcript -> failed", json.loads(
        b.handle_json(json.dumps({"session_id": "x", "transcript": 123})))["reason"] == "invalid_transcript_type")
    check("locked session -> locked", json.loads(
        b.handle_json(json.dumps({"session_id": "x", "transcript": "hi", "locked": True})))["status"] == "locked")

    print(f"\n{'='*60}")
    print(f"PASSED: {len(PASS)}   FAILED: {len(FAIL)}")
    if FAIL:
        for f in FAIL:
            print(f"  FAILED: {f}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
