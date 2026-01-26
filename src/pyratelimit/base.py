from __future__ import annotations

from typing import Protocol, runtime_checkable

from .result import RateLimitResult


@runtime_checkable
class Limiter(Protocol):
    def try_acquire(self, key: str, cost: float = 1) -> bool: ...

    def check(self, key: str, cost: float = 1) -> RateLimitResult: ...


@runtime_checkable
class AsyncLimiter(Protocol):
    async def try_acquire(self, key: str, cost: float = 1) -> bool: ...

    async def check(self, key: str, cost: float = 1) -> RateLimitResult: ...
