from __future__ import annotations

import pytest

from pyratelimit import FakeClock, SlidingWindowLogLimiter


def test_limit_within_window() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLogLimiter(limit=3, window=1.0, clock=clock)
    assert sum(limiter.try_acquire("k") for _ in range(3)) == 3
    assert not limiter.try_acquire("k")


def test_window_slides() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLogLimiter(limit=2, window=1.0, clock=clock)
    assert limiter.try_acquire("k")
    clock.advance(0.5)
    assert limiter.try_acquire("k")
    assert not limiter.try_acquire("k")
    clock.advance(0.5)
    assert limiter.try_acquire("k")


def test_boundary_exclusive() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLogLimiter(limit=1, window=1.0, clock=clock)
    assert limiter.try_acquire("k")
    clock.advance(1.0)
    assert limiter.try_acquire("k")


def test_retry_after() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLogLimiter(limit=1, window=2.0, clock=clock)
    assert limiter.try_acquire("k")
    clock.advance(0.5)
    res = limiter.check("k")
    assert not res.allowed
    assert res.retry_after == pytest.approx(1.5)


def test_cost() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLogLimiter(limit=5, window=1.0, clock=clock)
    assert limiter.try_acquire("k", cost=3)
    assert not limiter.try_acquire("k", cost=3)
    assert limiter.try_acquire("k", cost=2)
