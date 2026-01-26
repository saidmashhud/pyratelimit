from __future__ import annotations

import threading

from .clock import Clock, MonotonicClock
from .result import RateLimitResult


class GCRALimiter:
    def __init__(
        self,
        rate: float,
        period: float = 1.0,
        burst: float = 1.0,
        *,
        clock: Clock | None = None,
    ) -> None:
        if rate <= 0:
            raise ValueError("rate must be > 0")
        if period <= 0:
            raise ValueError("period must be > 0")
        if burst < 1:
            raise ValueError("burst must be >= 1")
        self._emission = period / rate
        self._tolerance = self._emission * burst
        self._eps = self._emission * 1e-9
        self._clock = clock or MonotonicClock()
        self._tats: dict[str, float] = {}
        self._lock = threading.Lock()

    def check(self, key: str, cost: float = 1) -> RateLimitResult:
        if cost <= 0:
            raise ValueError("cost must be > 0")
        now = self._clock.now()
        increment = self._emission * cost

        with self._lock:
            tat = self._tats.get(key, now)
            tat = max(tat, now)

            new_tat = tat + increment
            allowed = new_tat - now <= self._tolerance + self._eps
            if allowed:
                self._tats[key] = new_tat
                effective_tat = new_tat
            else:
                effective_tat = tat

        retry_after = 0.0 if allowed else (new_tat - now) - self._tolerance
        remaining = max(0.0, (self._tolerance - (effective_tat - now)) / self._emission)
        reset_at = now + (effective_tat - now)
        return RateLimitResult(allowed, remaining, retry_after, reset_at)

    def try_acquire(self, key: str, cost: float = 1) -> bool:
        return self.check(key, cost).allowed
