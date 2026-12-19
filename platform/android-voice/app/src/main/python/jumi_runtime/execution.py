"""The single execution core shared by both runtime paths (M5.1).

Before this module there were two copies of the security-critical path:

  * ``agent.py``        -- ``AgentRuntime``, the minimal S2 boundary
  * ``orchestrator.py`` -- ``Orchestrator``, the fuller architecture

Both had their own ``_defer``, ``confirm``, ``decline``, ``execute_verified``
and ``_say_denial``. Two copies of an approval path is a security defect in
waiting: a fix applied to one silently leaves the other wrong. This module is
the one implementation both now delegate to.

What is unified here is ONLY the controlled execution flow:

    gate -> verify -> record        (VerifiedExecutor)
    mint / pop / discard a token    (DeferredApprovals)
    map an Outcome to spoken text   (denial_wording)

What is deliberately NOT unified, because the two runtimes genuinely differ:

  * the loop shape (the orchestrator adds memory, voice and multi-step
    feedback; the S2 runtime is a single pass)
  * the reply type (``Turn`` vs ``Reply``)
  * the tool registry (typed vs the S2 set)

The safety boundary is unchanged and still independent of any agent framework:
this module imports nothing from smolagents, and neither does ``security.py``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .security import GatedExecutor, Outcome, Status, Verifier


@dataclass
class DeferredApprovals:
    """Tokens for calls awaiting a human decision.

    A token is minted once, popped on use, and cannot be replayed. The stored
    pair is the exact ``(tool, args)`` that was proposed, so an approval can
    only ever authorise the call the user was actually shown.
    """

    _deferred: dict[str, tuple[str, dict[str, Any]]] = field(default_factory=dict)
    _seq: int = 0

    def mint(self, tool: str, args: dict[str, Any]) -> str:
        self._seq += 1
        token = f"ap_{self._seq:04d}"
        self._deferred[token] = (tool, dict(args))
        return token

    def take(self, token: Any) -> tuple[str, dict[str, Any]] | None:
        """Pop and return the deferred call, or None if the token is unknown.

        Popping is what makes the approval single-use: a second call with the
        same token finds nothing.
        """
        if not isinstance(token, str):
            return None
        return self._deferred.pop(token, None)

    def peek(self, token: Any) -> tuple[str, dict[str, Any]] | None:
        """Look at a deferred call without consuming it (slice 51).

        The orchestrator peeks at confirm time to re-run the skill
        manifest gate before the grant is minted; the token is popped
        only by `take` (or discarded on a gate denial).
        """
        if not isinstance(token, str):
            return None
        taken = self._deferred.get(token)
        if taken is None:
            return None
        return taken[0], dict(taken[1])

    def pending(self) -> list[tuple[str, str, dict[str, Any]]]:
        """Non-consuming snapshot in mint order (slice 68).

        Used only to count pending tokens with an identical exact
        scope for one grouped approval card. Peeking never consumes:
        confirming one token still confirms only that token.
        """
        return [
            (token, tool, dict(args))
            for token, (tool, args) in self._deferred.items()
        ]

    def discard(self, token: Any) -> None:
        if isinstance(token, str):
            self._deferred.pop(token, None)

    def __len__(self) -> int:
        return len(self._deferred)


class VerifiedExecutor:
    """The one path to a handler: gate, then independent verification.

    Both runtimes hold one of these. There is deliberately no other way to
    reach a handler, so the allowlist, the approval ledger, the typed validator
    and the verifier cannot be bypassed by either path.
    """

    def __init__(self, executor: GatedExecutor, verifier: Verifier) -> None:
        self.executor = executor
        self.verifier = verifier
        self.executed: list[tuple[str, dict[str, Any], Outcome]] = []

    def run(
        self,
        tool: str,
        args: dict[str, Any],
        *,
        task_scope: str | None = None,
    ) -> Outcome:
        outcome = self.executor.execute(tool, args, task_scope=task_scope)
        verified = self.verifier.verify(tool, args, outcome)
        self.executed.append((tool, args, verified))
        return verified


def denial_wording(outcome: Outcome) -> str:
    """Map a non-success Outcome to the sentence the user hears.

    One implementation, so the two runtimes cannot drift into telling the user
    different things about the same denial.
    """
    reason = outcome.reason
    if reason in ("tool_not_allowlisted", "tool_denied_by_policy"):
        return "I'm not allowed to do that."
    if reason.startswith("skill_manifest_denied"):
        return "I'm not allowed to do that."
    if reason == "rule_instruction_override" or reason == "rule_schema_not_described":
        return "I'm not allowed to do that."
    if reason.startswith("rule_"):
        return "That didn't work. Nothing was changed."
    if reason.startswith("permission_gateway_denied"):
        return "I'm not allowed to do that."
    if reason.startswith("invalid_arguments"):
        return "That didn't work. Nothing was changed."
    if reason == "approval_required":
        return "That needs your confirmation first."
    if reason.startswith("tool_refused"):
        return "I can't do that."
    if reason.startswith("verification_"):
        return "I couldn't confirm that result, so I didn't report it."
    if reason == "unverified_tool":
        return "I can't verify that result, so I won't claim it worked."
    return "That didn't work. Nothing was changed."


def confirm_outcome(
    approvals: DeferredApprovals,
    executor: VerifiedExecutor,
    ledger: Any,
    token: Any,
    *,
    task_scope: str | None = None,
) -> Outcome | None:
    """Consume a token, grant the exact stored call, and execute it.

    Returns None when the token is unknown (the caller reports EXPIRED). The
    grant is minted from the STORED pair, never from anything the caller
    supplies now, so an approval cannot be redirected to different arguments.
    """
    taken = approvals.take(token)
    if taken is None:
        return None
    tool, args = taken
    ledger.grant(tool, args)
    return executor.run(tool, args, task_scope=task_scope)
