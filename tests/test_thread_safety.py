from __future__ import annotations

import threading

import pytest

from pyratelimit import GCRALimiter, MonotonicClock, TokenBucketLimiter
from pyratelimit.base import Limiter


def _hammer(
    limiter: Limiter,
    key: str = "k",
    threads: int = 32,
    attempts: int = 200,
) -> int:
    allowed = 0
    lock = threading.Lock()
    barrier = threading.Barrier(threads)

    def worker() -> None:
        nonlocal allowed
        barrier.wait()
        local = sum(limiter.try_acquire(key) for _ in range(attempts))
        with lock:
            allowed += local

    workers = [threading.Thread(target=worker) for _ in range(threads)]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    return allowed


def test_token_bucket_never_exceeds_capacity() -> None:
    clock = MonotonicClock()
    limiter = TokenBucketLimiter(capacity=100, refill_rate=0.0001, clock=clock)
    allowed = _hammer(limiter)
    assert allowed <= 100


def test_gcra_never_exceeds_burst() -> None:
    clock = MonotonicClock()
    limiter = GCRALimiter(rate=1, period=10_000.0, burst=50, clock=clock)
    allowed = _hammer(limiter)
    assert allowed <= 50


def test_sharded_keys_consistent() -> None:
    clock = MonotonicClock()
    limiter = TokenBucketLimiter(capacity=10, refill_rate=0.0001, clock=clock)
    results: dict[str, int] = {}
    lock = threading.Lock()

    def worker(key: str) -> None:
        local = sum(limiter.try_acquire(key) for _ in range(100))
        with lock:
            results[key] = results.get(key, 0) + local

    threads = [
        threading.Thread(target=worker, args=(f"key-{i % 4}",)) for i in range(16)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for total in results.values():
        assert total <= 10


@pytest.mark.parametrize("limiter_factory", ["tb", "gcra"])
def test_no_overcommit_repeated(limiter_factory: str) -> None:
    for _ in range(10):
        clock = MonotonicClock()
        limiter: Limiter
        if limiter_factory == "tb":
            limiter = TokenBucketLimiter(capacity=20, refill_rate=0.0001, clock=clock)
        else:
            limiter = GCRALimiter(rate=1, period=10_000.0, burst=20, clock=clock)
        allowed = _hammer(limiter, threads=16, attempts=50)
        assert allowed <= 20
