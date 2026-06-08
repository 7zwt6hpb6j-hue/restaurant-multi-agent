"""Execution trace collector for Agent workflow visualization."""

from contextvars import ContextVar
from time import perf_counter
from typing import Any

_trace_steps: ContextVar[list[dict[str, Any]]] = ContextVar("trace_steps", default=[])


def start_trace() -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    _trace_steps.set(steps)
    return steps


def get_trace_steps() -> list[dict[str, Any]]:
    return _trace_steps.get([])


def add_step(phase: str, detail: str, **extra: Any) -> None:
    steps = _trace_steps.get([])
    steps.append({"phase": phase, "detail": detail, **extra})
    _trace_steps.set(steps)


class StepTimer:
    def __init__(self, phase: str, detail: str, **extra: Any) -> None:
        self.phase = phase
        self.detail = detail
        self.extra = extra
        self.start = 0.0

    def __enter__(self):
        self.start = perf_counter()
        return self

    def __exit__(self, *args):
        latency = round((perf_counter() - self.start) * 1000, 1)
        add_step(self.phase, self.detail, latency_ms=latency, **self.extra)
