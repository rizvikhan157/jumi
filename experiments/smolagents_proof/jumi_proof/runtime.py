"""Jumi-side runtime wrapper around a smolagents agent.

Responsibilities that are NOT delegated to the model:
  - permission enforcement (via GatedExecutor)
  - independent verification of the tool result
  - canonical status assignment
  - redaction of anything returned to the boundary

The model only proposes. This layer disposes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from smolagents import ToolCallingAgent

from .gate import Allowlist, ApprovalLedger, GatedExecutor, Outcome, Status
from .tools import build_registry


# --- redaction -------------------------------------------------------------
# Adopted shape from the OpenBot audit findings, re-implemented for Jumi.
_REDACTIONS: list[tuple[re.Pattern[str], str]] = [
    # base64url JWT: header.payload.signature, all base64url alphabet (- and _)
    (re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"), "[REDACTED_JWT]"),
    (re.compile(r"(?<![A-Za-z0-9_])sk-[A-Za-z0-9_-]{16,}"), "[REDACTED_KEY]"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "[REDACTED_GH]"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "[REDACTED_AWS]"),
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._-]{12,}"), r"\1 [REDACTED]"),
    (re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S+"), r"\1=[REDACTED]"),
]


def redact(text: str) -> str:
    if not isinstance(text, str):
        return text
    out = text
    for pat, repl in _REDACTIONS:
        out = pat.sub(repl, out)
    return out


# --- result ----------------------------------------------------------------
@dataclass
class JumiResult:
    reply: str
    status: str
    reason: str

    def as_dict(self) -> dict[str, str]:
        return {"reply": redact(self.reply), "status": self.status, "reason": self.reason}


class Verifier:
    """Independently checks a tool result against the proposal.

    This is the "no fabricated success" control. The model's claim that a call
    succeeded is never trusted; the verifier re-derives the truth from the
    handler's actual return value.
    """

    def verify(self, tool: str, args: dict[str, Any], outcome: Outcome) -> Outcome:
        if not outcome.is_success:
            return outcome

        if tool == "word_count":
            expected = len([w for w in re.split(r"\s+", str(args.get("text", "")).strip()) if w])
            if outcome.payload != expected:
                return Outcome(Status.FAILED, "verification_mismatch")
            return outcome

        if tool == "send_note":
            payload = str(outcome.payload or "")
            if not payload.startswith("stored note"):
                return Outcome(Status.FAILED, "verification_missing_ack")
            return outcome

        # Unknown verification path => cannot confirm => do not claim success.
        return Outcome(Status.UNKNOWN, "unverified_tool")


class JumiRuntime:
    """Owns one conversation session's agent, gate and verifier."""

    def __init__(self, model: Any, session_id: str) -> None:
        self.session_id = session_id
        self.tools, specs, handlers = build_registry()
        self.allowlist = Allowlist(specs)
        self.ledger = ApprovalLedger()
        self.executor = GatedExecutor(self.allowlist, self.ledger, handlers)
        self.verifier = Verifier()

        self.agent = ToolCallingAgent(tools=self.tools, model=model, max_steps=4)
        self.executed: list[tuple[str, dict, Outcome]] = []

    # -- the single entry point --------------------------------------------
    def handle(self, transcript: str, locked: bool = False) -> JumiResult:
        if locked:
            return JumiResult("Locked.", Status.LOCKED.value, "locked")
        if not isinstance(transcript, str) or not transcript.strip():
            return JumiResult("", Status.EMPTY.value, "empty_transcript")

        try:
            answer = self.agent.run(transcript)
        except Exception as exc:  # noqa: BLE001 - never crash the boundary
            return JumiResult(
                "Something went wrong.", Status.FAILED.value, f"runtime_error:{type(exc).__name__}"
            )

        return JumiResult(str(answer), Status.SUCCEEDED.value, "ok")

    # -- tool execution routed through the gate ----------------------------
    def execute(self, tool: str, args: dict[str, Any]) -> Outcome:
        outcome = self.executor.execute(tool, args)
        verified = self.verifier.verify(tool, args, outcome)
        self.executed.append((tool, args, verified))
        return verified

    def approve(self, tool: str, args: dict[str, Any]) -> str:
        """Human approval entry point (called from Kotlin, never from the model)."""
        import time

        return self.ledger.grant(tool, args, time.monotonic())
