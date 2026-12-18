"""Learning schedule: session_time default + owner-approved daily mode.

Slice 95 shipped the bounded design only (fail-closed). Slice 105
installs the scheduler core in Python under the owner's standing
"shob koro" order, keeping every Slice 95 invariant:

  * ``LearningSchedule`` still starts in ``session_time``.
    ``background_daily`` still needs explicit owner approval
    (``owner_approval_required`` otherwise).
  * Once approved, the mode is available: next run is the next
    03:00 local, due at most once per calendar day
    (``due()`` / ``mark_checked()``). The actual alarm lives in
    Kotlin (DailyLearningScheduler, AlarmManager); this module is
    the decision core the bridge/host consult.
  * Due never writes anything and never guesses a destination:
    writes still go only through daily_learning preview/confirm
    with an explicit destination. Shared is never silent,
    Personal is never widened, Deny stores nothing.

No network, no disk, no new dependency, no timer thread. No device
claim: the alarm proving on a real phone is the owner's later proof.
"""

from __future__ import annotations

from datetime import datetime, time as dt_time, timedelta
from typing import Any, Callable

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

# The bounded background design, now shipped as a decision core
# (Slice 105). Host alarm wiring is Kotlin-side (AlarmManager daily
# 03:00); Python decides approval/due/next-run only.
BACKGROUND_DESIGN: dict[str, Any] = {
    "mode": MODE_BACKGROUND_DAILY,
    "shipped": True,
    "requires_owner_approval": True,
    "scheduler_shipped": True,
    "host_alarm_wiring": True,
    "daily_at": "03:00",
    "max_runs_per_day": 1,
    "writes_require_preview_confirm": True,
    "shared_requires_explicit_destination": True,
    "personal_scope_unchanged": True,
    "deny_stores_nothing": True,
}


def _next_daily_at(now: datetime) -> datetime:
    """Next 03:00 strictly after ``now`` (same tzinfo if present)."""
    base = now.replace(hour=3, minute=0, second=0, microsecond=0)
    if base <= now:
        base = base + timedelta(days=1)
    return base


class LearningSchedule:
    """Mode holder: session_time default, owner-approved daily mode.

    ``clock`` is injectable for tests (returns a datetime); default
    is naive local now - the host passes aware datetimes when its
    timezone is known. A broken clock fails closed (not due).
    """

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._mode = MODE_SESSION_TIME
        self._approved_background = False
        self._clock = clock or datetime.now
        self._next_run_at: datetime | None = None
        self._last_checked_date: str = ""

    @property
    def mode(self) -> str:
        return self._mode

    def request_mode(
        self, mode: Any, *, owner_approved: Any = False
    ) -> tuple[bool, str]:
        """Switch mode only within the bounded design.

        ``session_time`` is always allowed. ``background_daily`` is
        refused with ``owner_approval_required`` unless the owner
        explicitly approved it; once approved it returns ``ok`` and
        the next daily 03:00 run is computed (Slice 105).
        """
        if mode == MODE_SESSION_TIME:
            self._mode = MODE_SESSION_TIME
            self._next_run_at = None
            return True, "ok"
        if mode == MODE_BACKGROUND_DAILY:
            if owner_approved is not True:
                return False, "owner_approval_required"
            self._approved_background = True
            self._mode = MODE_BACKGROUND_DAILY
            try:
                self._next_run_at = _next_daily_at(self._now())
            except Exception:  # noqa: BLE001 - broken clock fails closed
                self._next_run_at = None
                return False, "clock_unavailable"
            return True, "ok"
        return False, "unknown_mode"

    def _now(self) -> datetime:
        return self._clock()

    def due(self, now: datetime | None = None) -> bool:
        """True iff approved daily mode is due at ``now`` (once/day)."""
        if self._mode != MODE_BACKGROUND_DAILY or not self._approved_background:
            return False
        try:
            current = now if now is not None else self._now()
        except Exception:  # noqa: BLE001 - broken clock is never due
            return False
        if self._last_checked_date == current.date().isoformat():
            return False
        nxt = self._next_run_at
        if nxt is None:
            try:
                nxt = _next_daily_at(current - timedelta(days=1))
            except Exception:  # noqa: BLE001
                return False
        return current >= nxt

    def mark_checked(self, now: datetime | None = None) -> str:
        """Record today's check; returns the following day's run ISO.

        Enforces max once per calendar day: a second check the same
        day returns the existing next run unchanged.
        """
        try:
            current = now if now is not None else self._now()
        except Exception:  # noqa: BLE001 - broken clock fails closed
            return ""
        today = current.date().isoformat()
        if self._last_checked_date != today:
            self._last_checked_date = today
            self._next_run_at = _next_daily_at(current)
        if self._next_run_at is None:
            self._next_run_at = _next_daily_at(current)
        return self._next_run_at.isoformat()

    def background_available(self) -> bool:
        """True only in approved background_daily mode (Slice 105)."""
        return (
            self._mode == MODE_BACKGROUND_DAILY and self._approved_background
        )

    def status(self) -> dict[str, Any]:
        return {
            "mode": self._mode,
            "modes": list(MODES),
            "background_available": self.background_available(),
            "background_approved": self._approved_background,
            "background_design": dict(BACKGROUND_DESIGN),
            "invariants": list(INVARIANTS),
            "next_run_at": (
                self._next_run_at.isoformat() if self._next_run_at else ""
            ),
            "last_checked_date": self._last_checked_date,
            "due": self.due(),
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
