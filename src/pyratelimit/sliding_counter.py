from __future__ import annotations

import threading
from dataclasses import dataclass

from .clock import Clock, MonotonicClock
from .result import RateLimitResult


@dataclass(slots=True)
class _Window:
    index: int
    current: int
    previous: int


class SlidingWindowCounterLimiter:
    def __init__(
        self,
        limit: int,
        window: float,
        *,
        clock: Clock | None = None,
    ) -> None:
        if limit < 1:
            raise ValueError("limit must be >= 1")
        if window <= 0:
            raise ValueError("window must be > 0")
        self._limit = limit
        self._window = window
        self._clock = clock or MonotonicClock()
        self._windows: dict[str, _Window] = {}
        self._lock = threading.Lock()

    def _roll(self, state: _Window, index: int) -> None:
        if index == state.index:
            return
        if index == state.index + 1:
            state.previous = state.current
        else:
            state.previous = 0
        state.current = 0
        state.index = index

    def check(self, key: str, cost: int = 1) -> RateLimitResult:
        if cost <= 0:
            raise ValueError("cost must be > 0")
        now = self._clock.now()
        index = int(now // self._window)
        elapsed = (now - index * self._window) / self._window
        weight = 1.0 - elapsed

        with self._lock:
            state = self._windows.get(key)
            if state is None:
                state = _Window(index=index, current=0, previous=0)
            self._roll(state, index)

            estimate = state.current + state.previous * weight
            allowed = estimate + cost <= self._limit
            if allowed:
                state.current += cost

            self._windows[key] = state
            estimate = state.current + state.previous * weight

        remaining = max(0.0, self._limit - estimate)
        reset_at = (index + 1) * self._window
        retry_after = 0.0 if allowed else max(0.0, reset_at - now)
        return RateLimitResult(allowed, remaining, retry_after, reset_at)

    def try_acquire(self, key: str, cost: int = 1) -> bool:
        return self.check(key, cost).allowed
