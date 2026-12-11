"""The Jumi S2 agent runtime.

This is the layer that sits between the Android app and any model. It owns the
loop, and it owns every security decision. The model only ever *proposes*.

Contract with the model (deliberately tiny and provider-neutral):

    propose(prompt, tools) -> Proposal(kind="tool", tool=..., args=...)
                            -> Proposal(kind="answer", answer=...)

Whatever a provider does behind that method is its business. Swapping a local
Jumi model for a hosted one means passing a different object to the
constructor; nothing in this file changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .model import Proposal, UnconfiguredModel
from .security import (
    Allowlist,
    ApprovalLedger,
    GatedExecutor,
    Outcome,
    Status,
    Verifier,
    redact,
)
from .tools import NoteStore, build_registry, describe_tools, validate_tool_args

MAX_STEPS = 4


@dataclass(frozen=True)
class Reply:
    """One wire reply. Field names match JumiCoreBridge.TransportReply."""

    spoken: str
    status: str
    pending_token: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "spoken": redact(self.spoken),
            "status": self.status,
            "pending_token": self.pending_token,
        }


class AgentRuntime:
    """Owns one invocation's gate, verifier and memoised approvals.

    Founder decisions enforced here:
      - fresh instance per wake-word invocation => no cross-invocation memory
      - nothing written to disk, no database, no transcript log
    """

    def __init__(
        self,
        model: Any | None = None,
        notes: NoteStore | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.notes = notes or NoteStore()
        self.model = model if model is not None else UnconfiguredModel()
        self.specs, self.handlers = build_registry(self.notes)
        self.allowlist = Allowlist(self.specs)
        self.ledger = ApprovalLedger()
        self.executor = GatedExecutor(
            self.allowlist,
            self.ledger,
            self.handlers,
            clock,
            # M5.0: typed validation runs inside the gate, before the ledger,
            # so a malformed risky call is BLOCKED and never spends a grant.
            validator=validate_tool_args,
        )
        self.verifier = Verifier()
        # Approvals granted for a deferred risky call, keyed by token.
        self._deferred: dict[str, tuple[str, dict[str, Any]]] = {}
        self.executed: list[tuple[str, dict[str, Any], Outcome]] = []
        self._token_seq = 0

    # -- public entry point -------------------------------------------------
    def handle(self, transcript: str, locked: bool = False) -> Reply:
        if locked:
            return Reply("The phone is locked, so I can't do that right now.", Status.LOCKED.value)
        if not isinstance(transcript, str) or not transcript.strip():
            return Reply("", Status.EMPTY.value)

        try:
            return self._run(transcript)
        except Exception as exc:  # noqa: BLE001 - never crash the boundary
            return Reply(
                "Sorry, something went wrong. Nothing was changed.",
                Status.FAILED.value,
            )

    # -- the loop -----------------------------------------------------------
    def _run(self, transcript: str) -> Reply:
        prompt = transcript
        tools = describe_tools(self.specs)

        for _ in range(MAX_STEPS):
            proposal = self.model.propose(prompt, tools)

            if proposal.kind != "tool":
                answer = redact(proposal.answer or "")
                if not answer.strip():
                    return Reply(
                        "I don't have a model configured yet, so I can't answer that.",
                        Status.UNKNOWN.value,
                    )
                return Reply(answer, Status.SUCCEEDED.value)

            outcome = self.execute_verified(proposal.tool, dict(proposal.args or {}))

            if outcome.status is Status.NEEDS_CONFIRMATION:
                token = self._defer(proposal.tool, dict(proposal.args or {}))
                return Reply(
                    f"This needs your confirmation: {proposal.tool}.",
                    Status.NEEDS_CONFIRMATION.value,
                    token,
                )

            if not outcome.is_success:
                # A denial is reported as a denial. It is never dressed up.
                return Reply(self._say_denial(outcome), outcome.status.value)

            # Feed the verified result back so the model can finish.
            prompt = (
                f"{transcript}\n\n"
                f"Tool {proposal.tool} returned: {outcome.payload!r}\n"
                "Give the user a short spoken answer."
            )

        return Reply("I couldn't finish that in time.", Status.PARTIAL.value)

    # -- execution ----------------------------------------------------------
    def execute_verified(self, tool: str, args: dict[str, Any]) -> Outcome:
        """Run one tool through the gate, then verify it independently.

        Public because it is the single path any caller (loop or test) must
        use; there is deliberately no way to reach a handler without passing
        the allowlist, the approval ledger and the verifier first.
        """
        outcome = self.executor.execute(tool, args)
        verified = self.verifier.verify(tool, args, outcome)
        self.executed.append((tool, args, verified))
        return verified

    def _defer(self, tool: str, args: dict[str, Any]) -> str:
        self._token_seq += 1
        token = f"ap_{self._token_seq:04d}"
        self._deferred[token] = (tool, args)
        return token

    # -- human approval, called from Kotlin only ----------------------------
    def confirm(self, token: str, locked: bool = False) -> Reply:
        if locked:
            return Reply("The phone is locked, so I can't confirm that.", Status.LOCKED.value)
        if not isinstance(token, str) or token not in self._deferred:
            return Reply("That confirmation has expired.", Status.EXPIRED.value)

        tool, args = self._deferred.pop(token)  # single use
        self.ledger.grant(tool, args)
        outcome = self.execute_verified(tool, args)

        if outcome.is_success:
            return Reply(f"Done. {outcome.payload}", Status.SUCCEEDED.value)
        return Reply(self._say_denial(outcome), outcome.status.value)

    def decline(self, token: str) -> Reply:
        if isinstance(token, str):
            self._deferred.pop(token, None)
        return Reply("Okay, I won't do that.", Status.SUCCEEDED.value)

    # -- wording ------------------------------------------------------------
    @staticmethod
    def _say_denial(outcome: Outcome) -> str:
        reason = outcome.reason
        if reason == "tool_not_allowlisted":
            return "I'm not allowed to do that."
        if reason == "tool_denied_by_policy":
            return "I'm not allowed to do that."
        if reason.startswith("invalid_arguments"):
            return "That didn't work. Nothing was changed."
        if reason == "approval_required":
            return "That needs your confirmation first."
        if reason.startswith("tool_refused"):
            return "I can't do that."
        if reason == "verification_mismatch" or reason.startswith("verification_"):
            return "I couldn't confirm that result, so I didn't report it."
        if reason == "unverified_tool":
            return "I can't verify that result, so I won't claim it worked."
        return "That didn't work. Nothing was changed."
