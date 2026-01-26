from __future__ import annotations

import asyncio

import pytest

from pyratelimit import AsyncGCRALimiter, AsyncTokenBucketLimiter, FakeClock


def test_async_token_bucket_burst_and_refill() -> None:
    async def run() -> None:
        clock = FakeClock()
        limiter = AsyncTokenBucketLimiter(capacity=3, refill_rate=1, clock=clock)
        results = await asyncio.gather(*[limiter.try_acquire("k") for _ in range(5)])
        assert sum(results) == 3
        clock.advance(2.0)
        assert await limiter.try_acquire("k")
        assert await limiter.try_acquire("k")
        assert not await limiter.try_acquire("k")

    asyncio.run(run())


def test_async_gcra_spacing() -> None:
    async def run() -> None:
        clock = FakeClock()
        limiter = AsyncGCRALimiter(rate=10, period=1.0, burst=1, clock=clock)
        assert await limiter.try_acquire("k")
        assert not await limiter.try_acquire("k")
        clock.advance(0.1)
        assert await limiter.try_acquire("k")

    asyncio.run(run())


def test_async_concurrent_never_overcommits() -> None:
    async def run() -> None:
        clock = FakeClock()
        limiter = AsyncTokenBucketLimiter(capacity=50, refill_rate=0.0001, clock=clock)
        results = await asyncio.gather(
            *[limiter.try_acquire("k") for _ in range(500)]
        )
        assert sum(results) <= 50

    asyncio.run(run())


def test_async_gcra_retry_after() -> None:
    async def run() -> None:
        clock = FakeClock()
        limiter = AsyncGCRALimiter(rate=10, period=1.0, burst=1, clock=clock)
        await limiter.try_acquire("k")
        res = await limiter.check("k")
        assert not res.allowed
        assert res.retry_after == pytest.approx(0.1)

    asyncio.run(run())
