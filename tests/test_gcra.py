from __future__ import annotations

import pytest

from pyratelimit import FakeClock, GCRALimiter


def test_spacing_no_burst() -> None:
    clock = FakeClock()
    limiter = GCRALimiter(rate=10, period=1.0, burst=1, clock=clock)
    assert limiter.try_acquire("k")
    assert not limiter.try_acquire("k")
    clock.advance(0.1)
    assert limiter.try_acquire("k")
    clock.advance(0.05)
    assert not limiter.try_acquire("k")
    clock.advance(0.05)
    assert limiter.try_acquire("k")


def test_burst_tolerance() -> None:
    clock = FakeClock()
    limiter = GCRALimiter(rate=10, period=1.0, burst=3, clock=clock)
    assert sum(limiter.try_acquire("k") for _ in range(3)) == 3
    assert not limiter.try_acquire("k")
    clock.advance(0.1)
    assert limiter.try_acquire("k")
    assert not limiter.try_acquire("k")


def test_retry_after_correct() -> None:
    clock = FakeClock()
    limiter = GCRALimiter(rate=10, period=1.0, burst=1, clock=clock)
    assert limiter.try_acquire("k")
    res = limiter.check("k")
    assert not res.allowed
    assert res.retry_after == pytest.approx(0.1)
    clock.advance(res.retry_after)
    assert limiter.try_acquire("k")


def test_cost_consumes_multiple_intervals() -> None:
    clock = FakeClock()
    limiter = GCRALimiter(rate=10, period=1.0, burst=5, clock=clock)
    assert limiter.try_acquire("k", cost=5)
    assert not limiter.try_acquire("k")
    res = limiter.check("k", cost=1)
    assert res.retry_after == pytest.approx(0.1)


def test_remaining_reported() -> None:
    clock = FakeClock()
    limiter = GCRALimiter(rate=10, period=1.0, burst=4, clock=clock)
    res = limiter.check("k")
    assert res.allowed
    assert res.remaining == pytest.approx(3.0)


def test_steady_rate_sustained() -> None:
    clock = FakeClock()
    limiter = GCRALimiter(rate=5, period=1.0, burst=1, clock=clock)
    allowed = 0
    for _ in range(50):
        if limiter.try_acquire("k"):
            allowed += 1
        clock.advance(0.2)
    assert allowed == 50


@pytest.mark.parametrize("bad", [0, 0.5])
def test_invalid_burst(bad: float) -> None:
    with pytest.raises(ValueError, match="burst"):
        GCRALimiter(rate=10, burst=bad)
