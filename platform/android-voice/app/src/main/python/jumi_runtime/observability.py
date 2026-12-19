"""Logging, observability and secret redaction.

Every event that leaves the runtime passes through `redact()` first. The
sink is pluggable so Android can forward to logcat and a Windows companion
can forward to a file, without either of them seeing an unredacted secret.

The ring buffer is bounded: a phone must not accumulate an unbounded log in
RAM, and nothing here writes to disk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .security import redact

LEVELS = ("debug", "info", "warn", "error")
MAX_EVENTS = 200


@dataclass(frozen=True)
class Event:
    seq: int
    level: str
    name: str
    fields: dict[str, Any]

    def render(self) -> str:
        body = " ".join(f"{k}={v}" for k, v in self.fields.items())
        return f"[{self.level}] {self.name} {body}".strip()


class RingBufferSink:
    """Bounded in-memory sink. Default for tests and for the phone."""

    def __init__(self, cap: int = MAX_EVENTS) -> None:
        self.cap = cap
        self._events: list[Event] = []
        self._seq = 0

    def emit(self, level: str, event: str, **fields: Any) -> None:
        if level not in LEVELS:
            level = "info"
        self._seq += 1
        clean = {k: redact(v) if isinstance(v, str) else v for k, v in fields.items()}
        self._events.append(Event(self._seq, level, event, clean))
        if len(self._events) > self.cap:
            del self._events[0]

    def events(self) -> list[Event]:
        return list(self._events)

    def lines(self) -> list[str]:
        return [e.render() for e in self._events]

    def clear(self) -> None:
        self._events.clear()

    def count(self) -> int:
        return len(self._events)


class HashChainSink:
    """Wraps an inner sink and mirrors each event into an AuditChainLog.

    Additive only (cloud-8 Item 3): RingBufferSink behaviour is
    unchanged. Metadata only - the chain refuses sensitive field
    names and non-scalar values, so private content cannot enter.
    A chain failure never crashes a turn (TeeSink discipline).
    """

    def __init__(self, inner=None, chain=None, timestamp=""):
        from .audit_chain import AuditChainLog
        self.inner = inner if inner is not None else RingBufferSink()
        self.chain = chain if chain is not None else AuditChainLog()
        self._timestamp = timestamp

    def emit(self, level, event, **fields):
        try:
            self.inner.emit(level, event, **fields)
        except Exception:
            pass
        try:
            safe = {k: v for k, v in fields.items() if isinstance(v, (str, int, float, bool)) or v is None}
            self.chain.append(str(event), safe, timestamp=self._timestamp)
        except Exception:
            pass

    def events(self):
        fn = getattr(self.inner, "events", None)
        return fn() if callable(fn) else []

    def chain_rows(self):
        return self.chain.rows()

    def verify_chain(self):
        return self.chain.verify()


class NullSink:
    """Discards everything. Used when observability is switched off."""

    def emit(self, level: str, event: str, **fields: Any) -> None:
        return None


class TeeSink:
    """Fan-out to several sinks. One failing sink must not break the others."""

    def __init__(self, *sinks: Any) -> None:
        self.sinks = list(sinks)

    def emit(self, level: str, event: str, **fields: Any) -> None:
        for sink in self.sinks:
            try:
                sink.emit(level, event, **fields)
            except Exception:  # noqa: BLE001 - observability must never crash a turn
                continue


@dataclass
class Tracer:
    """Convenience wrapper that stamps a run id onto every event."""

    sink: Any = field(default_factory=RingBufferSink)
    run_id: str = ""

    def debug(self, event: str, **fields: Any) -> None:
        self.sink.emit("debug", event, run=self.run_id, **fields)

    def info(self, event: str, **fields: Any) -> None:
        self.sink.emit("info", event, run=self.run_id, **fields)

    def warn(self, event: str, **fields: Any) -> None:
        self.sink.emit("warn", event, run=self.run_id, **fields)

    def error(self, event: str, **fields: Any) -> None:
        self.sink.emit("error", event, run=self.run_id, **fields)
