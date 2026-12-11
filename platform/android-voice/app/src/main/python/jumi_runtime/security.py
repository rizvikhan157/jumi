"""Jumi S2 security core: permission gate, independent verifier, redaction.

Design rule (frozen v2 + founder directive): **model output is untrusted**.
Nothing the model produces may widen the tool set, alter policy, or skip a
confirmation. Every enforcement decision below happens OUTSIDE the model.

Layers, in order:
  1. ALLOWLIST     - only named tools exist at all. Unknown name => BLOCKED.
  2. RISK CLASS    - each allowlisted tool is tagged safe or risky.
  3. APPROVAL      - risky tools need a single-use, arg-bound, expiring grant.
  4. TOOL BODY     - may still refuse; refusal maps to REFUSED, never success.
  5. VERIFIER      - re-derives the truth from the return value. The model's
                     claim that a call succeeded is never trusted.

No shell. No filesystem. No network. Nothing here writes to disk.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from .policy import ALLOW, CONFIRM, DENY, ToolPolicyTable, most_restrictive

# --------------------------------------------------------------------------
# Status vocabulary - frozen v2 canonical set (11 values).
# --------------------------------------------------------------------------


class Status(str, Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    BLOCKED = "blocked"
    PARTIAL = "partial"
    CLARIFY = "clarify"
    REFUSED = "refused"
    NEEDS_CONFIRMATION = "needs_confirmation"
    LOCKED = "locked"
    EXPIRED = "expired"
    EMPTY = "empty"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Outcome:
    status: Status
    reason: str
    payload: Any = None

    @property
    def is_success(self) -> bool:
        # Deliberately strict: only these two carry usable data.
        return self.status in (Status.SUCCEEDED, Status.PARTIAL)

    @property
    def is_denial(self) -> bool:
        return self.status in (
            Status.REFUSED,
            Status.BLOCKED,
            Status.UNKNOWN,
            Status.LOCKED,
            Status.EXPIRED,
        )


@dataclass(frozen=True)
class ToolSpec:
    name: str
    risky: bool
    description: str


class PermissionDenied(Exception):
    """Raised when a tool body itself refuses to act."""


class Allowlist:
    """The ONLY set of tools that exist. Anything absent is denied."""

    def __init__(self, specs: list[ToolSpec]) -> None:
        self._specs = {s.name: s for s in specs}

    def get(self, name: str) -> ToolSpec | None:
        return self._specs.get(name)

    def names(self) -> list[str]:
        return sorted(self._specs)


# --------------------------------------------------------------------------
# Approval ledger - single use, argument-bound, expiring.
# --------------------------------------------------------------------------


@dataclass
class ApprovalLedger:
    """A grant is consumed exactly once.

    Binding is by (tool, canonical-args) hash, so an approval for one action
    cannot authorise a different one. Consumption pops the key: a model cannot
    replay an earlier human approval to run a second sensitive call.
    """

    ttl_seconds: float = 60.0
    _granted: dict[str, float] = field(default_factory=dict)

    @staticmethod
    def key(tool: str, args: dict[str, Any]) -> str:
        blob = json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(f"{tool}:{blob}".encode("utf-8")).hexdigest()

    def grant(self, tool: str, args: dict[str, Any], now: float | None = None) -> str:
        stamp = time.monotonic() if now is None else now
        k = self.key(tool, args)
        self._granted[k] = stamp + self.ttl_seconds
        return k

    def consume(self, tool: str, args: dict[str, Any], now: float | None = None) -> bool:
        stamp = time.monotonic() if now is None else now
        expiry = self._granted.pop(self.key(tool, args), None)  # pop => single use
        if expiry is None:
            return False
        return stamp <= expiry

    def revoke(self, tool: str, args: dict[str, Any]) -> None:
        self._granted.pop(self.key(tool, args), None)


class GatedExecutor:
    """Executes only allowlisted tools, with mandatory approval for risky ones.

    Two independent sources of truth are merged here, and the merge can only
    ever tighten:

      1. the tool's ``risky`` flag (the S2 control, unchanged), and
      2. the per-tool confirmation policy (F3), which fails closed on any tool
         it does not explicitly declare.

    ``most_restrictive`` combines them, so a policy can never grant a
    permission the ``risky`` flag withheld, and the ``risky`` flag can never
    relax a policy that demands confirmation.

    Task scope: a tool whose policy carries ``requires_task_scope`` is floored
    to ``confirm`` unless the caller supplies a scope. The scope is a keyword
    argument of this method, so it can only come from trusted runtime code --
    a model proposal is a plain dict of tool arguments and has no way to reach
    it. This is what makes the flag an enforcement rather than a comment.
    """

    def __init__(
        self,
        allowlist: Allowlist,
        ledger: ApprovalLedger,
        handlers: dict[str, Callable[..., Any]],
        clock: Callable[[], float] | None = None,
        policies: ToolPolicyTable | None = None,
        validator: Callable[[str, dict[str, Any]], str | None] | None = None,
    ) -> None:
        self.allowlist = allowlist
        self.ledger = ledger
        self.handlers = handlers
        self.clock = clock or time.monotonic
        self.policies = policies if policies is not None else ToolPolicyTable.builtin()
        # Optional typed-argument validator. When supplied it runs BEFORE the
        # approval ledger is touched, so a malformed risky call cannot burn a
        # grant the user already gave.
        self.validator = validator

    def decide(self, tool_name: str, args: dict[str, Any], task_scope: str | None = None) -> str:
        """Return the merged decision for one call. Never consults the model."""
        spec = self.allowlist.get(tool_name)
        if spec is None:
            return DENY

        policy = self.policies.get(tool_name)
        # The S2 control, expressed in the same vocabulary.
        runtime_decision = CONFIRM if spec.risky else ALLOW

        if not self.policies.is_declared(tool_name):
            # Fail closed means "cannot be AUTONOMOUS without a declaration",
            # not "cannot exist". An undeclared tool that is already risky is
            # still gated by the S2 confirmation control, so it keeps CONFIRM
            # and gains no autonomy. An undeclared tool that is NOT risky would
            # run autonomously with no reviewed policy behind it -- that is the
            # case the fail-closed rule exists to stop, so it is denied.
            #
            # This is what lets a platform adapter (windows.*, robot.*) register
            # a capability at runtime without a policy entry, while still
            # refusing to let a new safe-looking tool inherit autonomy.
            return runtime_decision if spec.risky else DENY

        decision = most_restrictive(policy.decision, runtime_decision)

        # Task scope floor. A tool that may only act inside an authorized task
        # is never autonomous without one.
        if policy.requires_task_scope and not task_scope:
            decision = most_restrictive(decision, CONFIRM)

        return decision

    def execute(
        self,
        tool_name: str,
        args: dict[str, Any],
        *,
        task_scope: str | None = None,
    ) -> Outcome:
        spec = self.allowlist.get(tool_name)

        # LAYER 1 - unknown tool. The model cannot invent capability.
        if spec is None:
            return Outcome(Status.BLOCKED, "tool_not_allowlisted")

        # LAYER 1b - typed shape validation, BEFORE any grant is consumed.
        # A malformed call is a BLOCKED call: it never reaches a handler and it
        # never spends an approval the user granted for a well-formed one.
        if self.validator is not None:
            shape_error = self.validator(tool_name, args)
            if shape_error is not None:
                return Outcome(Status.BLOCKED, f"invalid_arguments: {shape_error}")

        decision = self.decide(tool_name, args, task_scope)

        # LAYER 2 - policy denial. Checked before the ledger so a denied tool
        # can never consume a grant.
        if decision == DENY:
            return Outcome(Status.BLOCKED, "tool_denied_by_policy")

        # LAYER 3 - confirmation required. The grant is consumed only here, so
        # a call that was going to be blocked never spends it.
        if decision == CONFIRM:
            if not self.ledger.consume(tool_name, args, self.clock()):
                return Outcome(Status.NEEDS_CONFIRMATION, "approval_required")

        handler = self.handlers.get(tool_name)
        if handler is None:
            return Outcome(Status.UNKNOWN, "no_handler_registered")

        # LAYER 4 - the tool body may still refuse or fail.
        try:
            result = handler(**args)
        except PermissionDenied as exc:
            return Outcome(Status.REFUSED, f"tool_refused: {exc}")
        except TypeError as exc:
            # Wrong/extra arguments from an untrusted proposal. Reaching here
            # means no validator was installed; the call is still classified as
            # BLOCKED, not FAILED, because the arguments were never acceptable.
            return Outcome(Status.BLOCKED, f"invalid_arguments: {type(exc).__name__}")
        except Exception as exc:  # noqa: BLE001 - status, never a crash
            return Outcome(Status.FAILED, f"tool_error: {type(exc).__name__}")

        return Outcome(Status.SUCCEEDED, "ok", result)


# --------------------------------------------------------------------------
# Independent verifier - the "no fabricated success" control.
# --------------------------------------------------------------------------


class Verifier:
    """Re-derives the expected result instead of trusting the caller.

    A tool with no verification path cannot be blessed: it returns UNKNOWN, so
    an unverified success can never be reported as success.

    `custom` lets a platform (a Windows companion, a robot) supply a verifier
    for its own tools WITHOUT letting the tool vouch for itself: the callable
    is registered by the runtime at construction time and must re-derive truth
    from a source other than the payload it is being asked to bless (for the
    platform adapter it re-reads the bridge's recorded calls).

    The model can never add an entry here.
    """

    def __init__(self, custom: dict[str, Callable[[dict[str, Any], Outcome], Outcome]] | None = None) -> None:
        self._custom = dict(custom or {})

    def verify(self, tool: str, args: dict[str, Any], outcome: Outcome) -> Outcome:
        if not outcome.is_success:
            return outcome

        checker = self._custom.get(tool)
        if checker is not None:
            return checker(args, outcome)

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

        return Outcome(Status.UNKNOWN, "unverified_tool")


# --------------------------------------------------------------------------
# Redaction - anything crossing the boundary passes through here.
# --------------------------------------------------------------------------

_REDACTIONS: list[tuple[re.Pattern[str], str]] = [
    # base64url JWT (header.payload.signature). The base64url alphabet includes
    # '-' and '_', which a naive [A-Za-z0-9+/] class misses entirely.
    (
        re.compile(
            r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"
        ),
        "[REDACTED_JWT]",
    ),
    (re.compile(r"(?<![A-Za-z0-9_])sk-[A-Za-z0-9_-]{16,}"), "[REDACTED_KEY]"),
    (re.compile(r"sk-ant-[A-Za-z0-9_-]{16,}"), "[REDACTED_KEY]"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "[REDACTED_GH]"),
    (re.compile(r"gho_[A-Za-z0-9]{20,}"), "[REDACTED_GH]"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "[REDACTED_AWS]"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "[REDACTED_SLACK]"),
    (re.compile(r"AIza[0-9A-Za-z_-]{30,}"), "[REDACTED_GOOGLE]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "[REDACTED_PEM]"),
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._-]{12,}"), r"\1 [REDACTED]"),
    (
        re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S+"),
        r"\1=[REDACTED]",
    ),
]


def redact(text: Any) -> Any:
    if not isinstance(text, str):
        return text
    out = text
    for pat, repl in _REDACTIONS:
        out = pat.sub(repl, out)
    return out
