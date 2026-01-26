from __future__ import annotations

import asyncio

from .clock import Clock, MonotonicClock
from .result import RateLimitResult
from .token_bucket import _Bucket


class AsyncTokenBucketLimiter:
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
        self._guard = asyncio.Lock()
        self._locks: dict[str, asyncio.Lock] = {}

    async def _lock_for(self, key: str) -> asyncio.Lock:
        async with self._guard:
            lock = self._locks.get(key)
            if lock is None:
                lock = asyncio.Lock()
                self._locks[key] = lock
            return lock

    def _refill(self, bucket: _Bucket, now: float) -> None:
        elapsed = now - bucket.updated_at
        if elapsed > 0:
            bucket.tokens = min(self._capacity, bucket.tokens + elapsed * self._rate)
            bucket.updated_at = now

    async def check(self, key: str, cost: float = 1) -> RateLimitResult:
        if cost <= 0:
            raise ValueError("cost must be > 0")
        now = self._clock.now()
        lock = await self._lock_for(key)
        async with lock:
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

    async def try_acquire(self, key: str, cost: float = 1) -> bool:
        return (await self.check(key, cost)).allowed


class AsyncGCRALimiter:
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
        self._guard = asyncio.Lock()
        self._locks: dict[str, asyncio.Lock] = {}

    async def _lock_for(self, key: str) -> asyncio.Lock:
        async with self._guard:
            lock = self._locks.get(key)
            if lock is None:
                lock = asyncio.Lock()
                self._locks[key] = lock
            return lock

    async def check(self, key: str, cost: float = 1) -> RateLimitResult:
        if cost <= 0:
            raise ValueError("cost must be > 0")
        now = self._clock.now()
        increment = self._emission * cost
        lock = await self._lock_for(key)
        async with lock:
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

    async def try_acquire(self, key: str, cost: float = 1) -> bool:
        return (await self.check(key, cost)).allowed
