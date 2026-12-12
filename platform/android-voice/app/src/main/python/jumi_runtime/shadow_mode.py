"""Local Shadow Mode (video roadmap): silent on-device routine learning.

Observes which apps the owner uses, which tasks repeat, which routines
follow - aggregated as counts on the device only. No data leaves the
phone: `export()` always refuses.
"""

from __future__ import annotations

from collections import Counter


class ShadowMode:
    def __init__(self) -> None:
        self._apps: Counter[str] = Counter()
        self._routines: Counter[str] = Counter()
        self._tasks: Counter[str] = Counter()

    def observe_app(self, app: str) -> None:
        self._apps[str(app)] += 1

    def observe_routine(self, routine: str) -> None:
        self._routines[str(routine)] += 1

    def observe_task(self, task: str) -> None:
        self._tasks[str(task)] += 1

    def top_apps(self, n: int = 5) -> list[tuple[str, int]]:
        return self._apps.most_common(n)

    def top_routines(self, n: int = 5) -> list[tuple[str, int]]:
        return self._routines.most_common(n)

    def counts(self) -> dict[str, dict[str, int]]:
        """Plain snapshot for bridge diagnostics. Counts only - never raw input."""
        return {
            "apps": dict(self._apps),
            "routines": dict(self._routines),
            "tasks": dict(self._tasks),
        }

    def automate_candidates(self, threshold: int = 3) -> list[str]:
        return [k for k, v in self._tasks.items() if v >= threshold]

    def export(self) -> dict:
        raise PermissionError("shadow_mode_never_leaves_device")

    def clear(self) -> None:
        self._apps.clear()
        self._routines.clear()
        self._tasks.clear()
