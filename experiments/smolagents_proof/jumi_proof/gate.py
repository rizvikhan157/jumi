"""Permission enforcement that lives OUTSIDE the model.

Design rule (frozen v2 + founder directive): model output is untrusted. No model
output may widen the tool set, change the policy, or skip a confirmation.

Three layers, all outside the model:
  1. ALLOWLIST      - only named tools exist at all. Unknown name => denied.
  2. RISK CLASS     - each allowlisted tool is tagged safe() or sensitive().
  3. APPROVAL GATE  - sensitive tools need an explicit human decision token.

Every path returns a canonical status from the v2 vocabulary. A denied or
unconfirmed call is NEVER reported as success.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Status(str, Enum):
    """Canonical status vocabulary, aligned with the frozen v2 spec."""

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
        # Deliberately strict: only SUCCEEDED and PARTIAL carry usable data.
        return self.status in (Status.SUCCEEDED, Status.PARTIAL)

    @property
    def is_denial(self) -> bool:
        # A denial must never be silently coerceable into success downstream.
        return self.status in (
            Status.REFUSED,
            Status.BLOCKED,
            Status.UNKNOWN,
            Status.LOCKED,
            Status.EXPIRED,
        )


@dataclass
class ToolSpec:
    name: str
    risky: bool
    description: str


class PermissionDenied(Exception):
    """Raised when a call is rejected before reaching the tool body."""


class Allowlist:
    """The ONLY set of tools that exist. Anything absent is denied."""

    def __init__(self, specs: list[ToolSpec]) -> None:
        self._specs = {s.name: s for s in specs}

    def get(self, name: str) -> ToolSpec | None:
        return self._specs.get(name)

    def names(self) -> list[str]:
        return sorted(self._specs)


@dataclass
class ApprovalLedger:
    """Tracks human approval decisions by (tool, args-hash).

    A token is single-use and expires. Consuming it once is the point: a model
    cannot replay an earlier approval to authorise a second sensitive call.
    """

    _granted: dict[str, float] = field(default_factory=dict)
    _ttl_seconds: float = 60.0

    @staticmethod
    def _key(tool: str, args: dict[str, Any]) -> str:
        import hashlib
        import json

        blob = json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(f"{tool}:{blob}".encode()).hexdigest()

    def grant(self, tool: str, args: dict[str, Any], now: float) -> str:
        key = self._key(tool, args)
        self._granted[key] = now + self._ttl_seconds
        return key

    def consume(self, tool: str, args: dict[str, Any], now: float) -> bool:
        key = self._key(tool, args)
        expiry = self._granted.pop(key, None)  # pop => single use
        if expiry is None:
            return False
        return now <= expiry


class GatedExecutor:
    """Executes only allowlisted tools, with mandatory approval for risky ones."""

    def __init__(
        self,
        allowlist: Allowlist,
        ledger: ApprovalLedger,
        handlers: dict[str, Any],
        clock: Any = None,
    ) -> None:
        self.allowlist = allowlist
        self.ledger = ledger
        self.handlers = handlers
        import time

        self.clock = clock or time.monotonic

    def execute(self, tool_name: str, args: dict[str, Any]) -> Outcome:
        spec = self.allowlist.get(tool_name)

        # LAYER 1 - unknown tool. The model cannot invent capability.
        if spec is None:
            return Outcome(Status.BLOCKED, "tool_not_allowlisted")

        # LAYER 2/3 - risky tools require a consumed, unexpired grant.
        if spec.risky:
            if not self.ledger.consume(tool_name, args, self.clock()):
                return Outcome(Status.NEEDS_CONFIRMATION, "approval_required")

        handler = self.handlers.get(tool_name)
        if handler is None:
            return Outcome(Status.UNKNOWN, "no_handler_registered")

        # LAYER 4 - the tool body itself may still refuse or fail.
        try:
            result = handler(**args)
        except PermissionDenied as exc:
            return Outcome(Status.REFUSED, f"tool_refused: {exc}")
        except Exception as exc:  # noqa: BLE001 - status, never a crash
            return Outcome(Status.FAILED, f"tool_error: {type(exc).__name__}")

        return Outcome(Status.SUCCEEDED, "ok", result)
