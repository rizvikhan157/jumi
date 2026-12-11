"""Stateful workflows, checkpointing and error recovery.

The LangGraph *pattern* - a typed state object, explicit nodes, a checkpoint
after each node, and resumption from the last good checkpoint - implemented
in ~200 lines with no framework dependency.

Why not LangGraph itself: it pulls a large dependency tree (pydantic, orjson,
langchain-core) that would add tens of MB to an APK for a state machine this
small. The pattern is what saves development time; the package is not.

Recovery contract:
  * Every node is idempotent or explicitly marked non-idempotent.
  * A checkpoint is written BEFORE a node runs, so a crash mid-node resumes
    at that node rather than skipping it.
  * A node that raises is recorded as failed and the run stops - it is never
    silently retried into a success.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .security import redact

MAX_STEPS = 12


class WorkflowError(RuntimeError):
    """A workflow could not proceed. Never swallowed into a success."""


@dataclass
class WorkflowState:
    run_id: str
    goal: str
    step: int = 0
    done: list[str] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    failed: str | None = None
    finished: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "goal": redact(self.goal),
            "step": self.step,
            "done": list(self.done),
            "data": {k: redact(v) if isinstance(v, str) else v for k, v in self.data.items()},
            "failed": self.failed,
            "finished": self.finished,
        }


class InMemoryCheckpoints:
    """Default checkpoint store. RAM only, capped, no disk surface."""

    def __init__(self, cap: int = 32) -> None:
        self.cap = cap
        self._runs: dict[str, dict[str, Any]] = {}
        self._order: list[str] = []

    def save(self, run_id: str, state: dict[str, Any]) -> None:
        if run_id not in self._runs:
            self._order.append(run_id)
        self._runs[run_id] = dict(state)
        while len(self._order) > self.cap:
            oldest = self._order.pop(0)
            self._runs.pop(oldest, None)

    def load(self, run_id: str) -> dict[str, Any] | None:
        found = self._runs.get(run_id)
        return dict(found) if found is not None else None

    def drop(self, run_id: str) -> None:
        self._runs.pop(run_id, None)
        if run_id in self._order:
            self._order.remove(run_id)

    def count(self) -> int:
        return len(self._runs)


@dataclass
class Node:
    name: str
    run: Callable[[WorkflowState], WorkflowState]
    idempotent: bool = True


class WorkflowEngine:
    """Runs nodes in order, checkpointing before each one."""

    def __init__(self, checkpoints: InMemoryCheckpoints | None = None) -> None:
        self.checkpoints = checkpoints or InMemoryCheckpoints()

    def run(
        self,
        state: WorkflowState,
        nodes: list[Node],
        resume: bool = True,
    ) -> WorkflowState:
        if len(nodes) > MAX_STEPS:
            raise WorkflowError(f"workflow exceeds {MAX_STEPS} steps")

        if resume:
            saved = self.checkpoints.load(state.run_id)
            if saved is not None:
                state = WorkflowState(
                    run_id=saved["run_id"],
                    goal=saved["goal"],
                    step=saved["step"],
                    done=list(saved["done"]),
                    data=dict(saved["data"]),
                    failed=saved.get("failed"),
                    finished=saved.get("finished", False),
                )

        # A finished run is only truly finished when every node it was given
        # has run. If the caller supplies MORE nodes, the run continues from
        # the checkpoint instead of silently returning a stale result.
        if state.finished and state.step >= len(nodes):
            return state

        for index, node in enumerate(nodes):
            if index < state.step:
                continue  # already done in a previous attempt
            # Checkpoint BEFORE running, so a crash resumes here.
            state.step = index
            self.checkpoints.save(state.run_id, state.as_dict())
            try:
                state = node.run(state)
            except Exception as exc:  # noqa: BLE001 - recorded, never hidden
                state.failed = f"{node.name}: {type(exc).__name__}"
                self.checkpoints.save(state.run_id, state.as_dict())
                raise WorkflowError(state.failed) from exc
            state.done.append(node.name)
            state.step = index + 1
            self.checkpoints.save(state.run_id, state.as_dict())

        state.finished = True
        self.checkpoints.save(state.run_id, state.as_dict())
        return state

    def recover(self, run_id: str) -> WorkflowState | None:
        saved = self.checkpoints.load(run_id)
        if saved is None:
            return None
        return WorkflowState(
            run_id=saved["run_id"],
            goal=saved["goal"],
            step=saved["step"],
            done=list(saved["done"]),
            data=dict(saved["data"]),
            failed=saved.get("failed"),
            finished=saved.get("finished", False),
        )
