from __future__ import annotations

import pytest

from pyratelimit import FakeClock, TokenBucketLimiter


def test_burst_up_to_capacity() -> None:
    clock = FakeClock()
    limiter = TokenBucketLimiter(capacity=5, refill_rate=1, clock=clock)
    assert sum(limiter.try_acquire("k") for _ in range(5)) == 5
    assert not limiter.try_acquire("k")


def test_refill_over_time() -> None:
    clock = FakeClock()
    limiter = TokenBucketLimiter(capacity=5, refill_rate=2, clock=clock)
    for _ in range(5):
        limiter.try_acquire("k")
    assert not limiter.try_acquire("k")
    clock.advance(1.0)
    assert limiter.try_acquire("k")
    assert limiter.try_acquire("k")
    assert not limiter.try_acquire("k")


def test_refill_capped_at_capacity() -> None:
    clock = FakeClock()
    limiter = TokenBucketLimiter(capacity=3, refill_rate=10, clock=clock)
    limiter.try_acquire("k")
    clock.advance(100.0)
    assert sum(limiter.try_acquire("k") for _ in range(10)) == 3


def test_fractional_refill() -> None:
    clock = FakeClock()
    limiter = TokenBucketLimiter(capacity=1, refill_rate=2, clock=clock)
    assert limiter.try_acquire("k")
    assert not limiter.try_acquire("k")
    clock.advance(0.4)
    assert not limiter.try_acquire("k")
    clock.advance(0.1)
    assert limiter.try_acquire("k")


def test_cost_greater_than_one() -> None:
    clock = FakeClock()
    limiter = TokenBucketLimiter(capacity=10, refill_rate=1, clock=clock)
    assert limiter.try_acquire("k", cost=7)
    assert not limiter.try_acquire("k", cost=4)
    assert limiter.try_acquire("k", cost=3)


def test_retry_after() -> None:
    clock = FakeClock()
    limiter = TokenBucketLimiter(capacity=2, refill_rate=2, clock=clock)
    limiter.try_acquire("k", cost=2)
    res = limiter.check("k", cost=1)
    assert not res.allowed
    assert res.retry_after == pytest.approx(0.5)
    clock.advance(res.retry_after)
    assert limiter.try_acquire("k")


def test_keys_isolated() -> None:
    clock = FakeClock()
    limiter = TokenBucketLimiter(capacity=1, refill_rate=1, clock=clock)
    assert limiter.try_acquire("a")
    assert limiter.try_acquire("b")
    assert not limiter.try_acquire("a")


@pytest.mark.parametrize("bad", [0, -1])
def test_invalid_capacity(bad: int) -> None:
    with pytest.raises(ValueError, match="capacity"):
        TokenBucketLimiter(capacity=bad, refill_rate=1)
