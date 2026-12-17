"""Slice 95: bounded learning-schedule design (session_time only, no background).

Owner order (Slice 95): "Do not add daily/background learning silently
- prepare a bounded design + tests and flag it for owner approval,
keeping Shared never silent and Personal never widened to
Project/Shared."

This module is the *design* half. It ships NO scheduler, NO timer
thread, NO background job and NO daily trigger. It encodes the
bounded design as data plus a fail-closed gate so a later slice can
implement a background mode only after the owner approves it:

  * ``MODES`` lists the only two modes: ``session_time`` (shipped,
    the default) and ``background_daily`` (NOT shipped, requires
    explicit owner approval).
  * ``LearningSchedule`` starts in ``session_time``. ``request_mode``
    refuses ``background_daily`` with ``owner_approval_required``
    unless the caller passes ``owner_approved=True`` AND the approval
    record is present. Even then, ``background_available()`` is False
    in this slice because no scheduler is shipped - so the mode can
    be *recorded* as approved but never *runs*.
  * The invariants that must hold in any mode are encoded as
    ``INVARIANTS`` and asserted by tests: Shared is never silent,
    Personal is never widened to Project/Shared, Deny stores nothing,
    preview/confirm/Deny stays the only write path.

No network, no disk, no new dependency. No device claim.
"""

from __future__ import annotations

from typing import Any

MODE_SESSION_TIME = "session_time"
MODE_BACKGROUND_DAILY = "background_daily"
MODES = (MODE_SESSION_TIME, MODE_BACKGROUND_DAILY)

# The invariants any learning mode must preserve. Tests assert these
# strings are present and that the shipped service still enforces them.
INVARIANTS = (
    "shared_never_silent",
    "personal_never_widened",
    "deny_stores_nothing",
    "preview_confirm_only_write_path",
)

# The bounded design for a future background mode. Recorded, not run.
BACKGROUND_DESIGN: dict[str, Any] = {
    "mode": MODE_BACKGROUND_DAILY,
    "shipped": False,
    "requires_owner_approval": True,
    "scheduler_shipped": False,
    "max_runs_per_day": 1,
    "writes_require_preview_confirm": True,
    "shared_requires_explicit_destination": True,
    "personal_scope_unchanged": True,
    "deny_stores_nothing": True,
}


class LearningSchedule:
    """Fail-closed mode holder. Ships session_time only."""

    def __init__(self) -> None:
        self._mode = MODE_SESSION_TIME
        self._approved_background = False

    @property
    def mode(self) -> str:
        return self._mode

    def request_mode(
        self, mode: Any, *, owner_approved: Any = False
    ) -> tuple[bool, str]:
        """Switch mode only within the bounded design.

        ``session_time`` is always allowed. ``background_daily`` is
        refused with ``owner_approval_required`` unless the owner
        explicitly approved it; even when approved it is recorded but
        not run (``scheduler_not_shipped``), because no scheduler
        exists in this slice.
        """
        if mode == MODE_SESSION_TIME:
            self._mode = MODE_SESSION_TIME
            return True, "ok"
        if mode == MODE_BACKGROUND_DAILY:
            if owner_approved is not True:
                return False, "owner_approval_required"
            self._approved_background = True
            return False, "scheduler_not_shipped"
        return False, "unknown_mode"

    def background_available(self) -> bool:
        """Always False in this slice: no scheduler is shipped."""
        return False

    def status(self) -> dict[str, Any]:
        return {
            "mode": self._mode,
            "modes": list(MODES),
            "background_available": self.background_available(),
            "background_approved": self._approved_background,
            "background_design": dict(BACKGROUND_DESIGN),
            "invariants": list(INVARIANTS),
        }


SHIPPED_SCHEDULE = LearningSchedule()


def schedule_status() -> dict[str, Any]:
    return SHIPPED_SCHEDULE.status()


__all__ = [
    "BACKGROUND_DESIGN",
    "INVARIANTS",
    "LearningSchedule",
    "MODE_BACKGROUND_DAILY",
    "MODE_SESSION_TIME",
    "MODES",
    "SHIPPED_SCHEDULE",
    "schedule_status",
]
