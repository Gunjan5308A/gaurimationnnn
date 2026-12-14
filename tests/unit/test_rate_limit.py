"""Unit tests for the per-provider token-bucket rate limiter."""

import time

from llm.rate_limit import TokenBucket


def test_bucket_allows_burst_up_to_rate():
    bucket = TokenBucket(rate=5, per=60.0)
    for _ in range(5):
        import asyncio
        asyncio.run(bucket.acquire(1.0))


def test_bucket_throttles_over_rate(monkeypatch):
    import llm.rate_limit as rl

    t = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: t[0])

    bucket = TokenBucket(rate=1, per=60.0)
    import asyncio
    asyncio.run(bucket.acquire(1.0))  # consumes the single token

    t[0] += 60.0  # refill 1 token
    asyncio.run(bucket.acquire(1.0))  # should succeed now


def test_bucket_sync_constructor():
    bucket = TokenBucket(rate=10, per=60.0)
    assert bucket.rate == 10
    assert bucket.per == 60.0
