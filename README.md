# pyratelimit

Ограничение частоты запросов для Python. Чистый in-memory, без зависимостей.

```python
from pyratelimit import TokenBucketLimiter

limiter = TokenBucketLimiter(capacity=10, refill_rate=5)  # 10 за раз, +5/сек

if not limiter.try_acquire("user:42"):
    res = limiter.check("user:42")
    retry_after(res.retry_after)
```

`try_acquire` отдаёт `bool`, `check` — `RateLimitResult` с `allowed`, `remaining`, `retry_after`, `reset_at`.

Алгоритм под задачу:

- `TokenBucketLimiter` — всплески до ёмкости плюс ровный долив, дефолтный выбор;
- `SlidingWindowLogLimiter` — точный, помнит таймстемпы каждого запроса;
- `SlidingWindowCounterLimiter` — тот же эффект, но константная память;
- `GCRALimiter` — как `CL.THROTTLE` в redis-cell.

Все потокобезопасны; у bucket и GCRA есть async-версии — `AsyncTokenBucketLimiter`, `AsyncGCRALimiter`. Часы инъектируются (`Clock`), так что тесты не спят по-настоящему.

```
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```
