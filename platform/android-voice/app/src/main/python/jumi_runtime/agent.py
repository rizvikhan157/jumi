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
from .execution import (
    DeferredApprovals,
    VerifiedExecutor,
    confirm_outcome,
    denial_wording,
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
            # Same typed validation as the orchestrator, so both runtime paths
            # classify a malformed call identically: BLOCKED, before the ledger.
            validator=validate_tool_args,
        )
        self.verifier = Verifier()
        # M5.1: the controlled execution flow is the SHARED core, not a copy.
        # Both runtimes delegate here, so an approval-path fix cannot land in
        # one and miss the other.
        self._core = VerifiedExecutor(self.executor, self.verifier)
        self._approvals = DeferredApprovals()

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
    @property
    def executed(self) -> list[tuple[str, dict[str, Any], Outcome]]:
        """The shared core's record of every call this runtime made."""
        return self._core.executed

    def execute_verified(self, tool: str, args: dict[str, Any]) -> Outcome:
        """Run one tool through the gate, then verify it independently.

        Public because it is the single path any caller (loop or test) must
        use; there is deliberately no way to reach a handler without passing
        the allowlist, the approval ledger and the verifier first.
        """
        return self._core.run(tool, args)

    def _defer(self, tool: str, args: dict[str, Any]) -> str:
        return self._approvals.mint(tool, args)

    # -- human approval, called from Kotlin only ----------------------------
    def confirm(self, token: str, locked: bool = False) -> Reply:
        if locked:
            return Reply("The phone is locked, so I can't confirm that.", Status.LOCKED.value)

        outcome = confirm_outcome(self._approvals, self._core, self.ledger, token)
        if outcome is None:
            return Reply("That confirmation has expired.", Status.EXPIRED.value)

        if outcome.is_success:
            return Reply(f"Done. {outcome.payload}", Status.SUCCEEDED.value)
        return Reply(denial_wording(outcome), outcome.status.value)

    def decline(self, token: str) -> Reply:
        self._approvals.discard(token)
        return Reply("Okay, I won't do that.", Status.SUCCEEDED.value)

    # -- wording ------------------------------------------------------------
    @staticmethod
    def _say_denial(outcome: Outcome) -> str:
        return denial_wording(outcome)
