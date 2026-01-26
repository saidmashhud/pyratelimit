from __future__ import annotations

import threading
from collections import deque

from .clock import Clock, MonotonicClock
from .result import RateLimitResult


class SlidingWindowLogLimiter:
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
        self._logs: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, cost: int = 1) -> RateLimitResult:
        if cost <= 0:
            raise ValueError("cost must be > 0")
        now = self._clock.now()
        boundary = now - self._window

        with self._lock:
            log = self._logs.get(key)
            if log is None:
                log = deque()
            while log and log[0] <= boundary:
                log.popleft()

            allowed = len(log) + cost <= self._limit
            if allowed:
                log.extend([now] * cost)

            self._logs[key] = log
            used = len(log)
            oldest = log[0] if log else now

        remaining = float(self._limit - used)
        reset_at = oldest + self._window
        retry_after = 0.0 if allowed else max(0.0, oldest + self._window - now)
        return RateLimitResult(allowed, remaining, retry_after, reset_at)

    def try_acquire(self, key: str, cost: int = 1) -> bool:
        return self.check(key, cost).allowed
