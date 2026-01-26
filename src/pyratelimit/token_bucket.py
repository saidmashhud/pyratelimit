from __future__ import annotations

import threading
from dataclasses import dataclass

from .clock import Clock, MonotonicClock
from .result import RateLimitResult


@dataclass(slots=True)
class _Bucket:
    tokens: float
    updated_at: float


class TokenBucketLimiter:
    def __init__(
        self,
        capacity: float,
        refill_rate: float,
        *,
        clock: Clock | None = None,
    ) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be > 0")
        if refill_rate <= 0:
            raise ValueError("refill_rate must be > 0")
        self._capacity = capacity
        self._rate = refill_rate
        self._clock = clock or MonotonicClock()
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()

    def _refill(self, bucket: _Bucket, now: float) -> None:
        elapsed = now - bucket.updated_at
        if elapsed > 0:
            bucket.tokens = min(self._capacity, bucket.tokens + elapsed * self._rate)
            bucket.updated_at = now

    def check(self, key: str, cost: float = 1) -> RateLimitResult:
        if cost <= 0:
            raise ValueError("cost must be > 0")
        now = self._clock.now()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=self._capacity, updated_at=now)
            self._refill(bucket, now)

            allowed = bucket.tokens >= cost
            if allowed:
                bucket.tokens -= cost

            self._buckets[key] = bucket
            remaining = bucket.tokens
            missing = max(0.0, cost - bucket.tokens)

        retry_after = 0.0 if allowed else missing / self._rate
        deficit = self._capacity - remaining
        reset_at = now + (deficit / self._rate if deficit > 0 else 0.0)
        return RateLimitResult(allowed, remaining, retry_after, reset_at)

    def try_acquire(self, key: str, cost: float = 1) -> bool:
        return self.check(key, cost).allowed
