"""Slice 99: bounded specialist-iteration budget (copied from Hermes Agent).

Provenance (exact, verified at the pinned commit):

  * Upstream: NousResearch/hermes-agent
    https://github.com/NousResearch/hermes-agent
  * Pinned commit: 8638d83597e89a1f14c18b5059e7dafa42a9cc1b
  * File: agent/iteration_budget.py
  * License: MIT (LICENSE at that SHA, Copyright (c) 2025 Nous Research;
    the file's appended "Third-Party Credentials and Fork Notice" concerns
    Google Cloud OAuth client IDs only and does not apply to this module -
    no OAuth client, no credential, no network code is carried here).
  * Attribution: recorded in THIRD_PARTY_NOTICES.md (Appendix 5, Slice 99).

What was copied and what was not:

  * ``normalize_budget_warning_ratio`` and ``IterationBudget``
    (``consume`` / ``refund`` / ``used`` / ``remaining``) are copied
    verbatim from the upstream file (stdlib only: ``math``, ``threading``).
  * ``allows_another_model_call`` is NOT copied: it tests a Hermes
    AIAgent model-call loop (``agent.max_iterations`` /
    ``agent._budget_grace_call``), and Jumi has no such loop - Jumi
    budgets specialist EXECUTIONS in agent_roster.request_execution,
    not model calls. Omitting it is deliberate, not an oversight
    (same treatment as ``live_loop_table`` in Slice 97).
  * ``__all__`` is Jumi-local (lists the two copied public names).

Why this is phone-fit: pure stdlib, ~65 lines, no I/O, no network, no
dependency; the only threading use is the upstream lock inside the
counter, which makes consume/refund safe across Chaquopy call threads.

Wiring status in Jumi (Slice 99): WIRED. AgentRosterService takes an
optional iteration_budget; the consume happens only after every
preflight check and a gateway ALLOW, immediately before the executor
call, and an executor exception refunds (the iteration never ran).
The bridge supplies the budget explicitly in _new_roster_service
(explicit-wiring rule, Slice 94); the roster constructor default
stays None = unbounded, preserving pre-Slice-99 behaviour exactly.
No device/Pixel claim is made or implied.
"""

from __future__ import annotations

import math
import threading


def normalize_budget_warning_ratio(value) -> float | None:
    """A finite ratio strictly between zero and one, or None (feature off)."""
    if value is None or isinstance(value, bool):
        return None
    try:
        ratio = float(value)
    except (TypeError, ValueError):
        return None
    return ratio if math.isfinite(ratio) and 0 < ratio < 1 else None


class IterationBudget:
    """Thread-safe iteration counter; ``execute_code`` (programmatic tool calling)
    iterations are refunded via :meth:`refund` so they don't eat into the budget."""

    def __init__(self, max_total: int):
        self.max_total = max_total
        self._used = 0
        self._lock = threading.Lock()

    def consume(self) -> bool:
        """Try to consume one iteration.  Returns True if allowed."""
        with self._lock:
            if self._used >= self.max_total:
                return False
            self._used += 1
            return True

    def refund(self) -> None:
        """Give back one iteration (e.g. for execute_code turns)."""
        with self._lock:
            if self._used > 0:
                self._used -= 1

    @property
    def used(self) -> int:
        with self._lock:
            return self._used

    @property
    def remaining(self) -> int:
        with self._lock:
            return max(0, self.max_total - self._used)

__all__ = ["IterationBudget", "normalize_budget_warning_ratio"]
