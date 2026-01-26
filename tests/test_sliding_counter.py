from __future__ import annotations

import pytest

from pyratelimit import (
    FakeClock,
    SlidingWindowCounterLimiter,
    SlidingWindowLogLimiter,
)


def test_limit_within_window() -> None:
    clock = FakeClock()
    limiter = SlidingWindowCounterLimiter(limit=3, window=1.0, clock=clock)
    assert sum(limiter.try_acquire("k") for _ in range(3)) == 3
    assert not limiter.try_acquire("k")


def test_previous_window_weighting() -> None:
    clock = FakeClock()
    limiter = SlidingWindowCounterLimiter(limit=10, window=1.0, clock=clock)
    for _ in range(10):
        limiter.try_acquire("k")
    clock.advance(1.5)
    assert sum(limiter.try_acquire("k") for _ in range(5)) == 5
    assert not limiter.try_acquire("k")


def test_full_window_gap_resets() -> None:
    clock = FakeClock()
    limiter = SlidingWindowCounterLimiter(limit=2, window=1.0, clock=clock)
    limiter.try_acquire("k")
    limiter.try_acquire("k")
    clock.advance(2.0)
    assert limiter.try_acquire("k")
    assert limiter.try_acquire("k")
    assert not limiter.try_acquire("k")


def test_counter_never_exceeds_log_in_steady_state() -> None:
    log_clock = FakeClock()
    cnt_clock = FakeClock()
    log = SlidingWindowLogLimiter(limit=10, window=1.0, clock=log_clock)
    cnt = SlidingWindowCounterLimiter(limit=10, window=1.0, clock=cnt_clock)
    log_allowed = 0
    cnt_allowed = 0
    for _ in range(200):
        if log.try_acquire("k"):
            log_allowed += 1
        if cnt.try_acquire("k"):
            cnt_allowed += 1
        log_clock.advance(0.05)
        cnt_clock.advance(0.05)
    assert cnt_allowed <= log_allowed


def test_retry_after_reports_window_reset() -> None:
    clock = FakeClock()
    limiter = SlidingWindowCounterLimiter(limit=1, window=1.0, clock=clock)
    assert limiter.try_acquire("k")
    clock.advance(0.3)
    res = limiter.check("k")
    assert not res.allowed
    assert res.retry_after == pytest.approx(0.7)
