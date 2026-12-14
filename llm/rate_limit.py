"""Per-provider token-bucket request throttler.

Keeps each provider under a configured requests-per-minute (RPM) limit so the
inference provider does not 422/429 us.  Safe for concurrent use via an asyncio
lock.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field


@dataclass
class TokenBucket:
    """Token bucket that refills ``rate`` tokens per ``per`` seconds."""

    rate: float
    per: float = 60.0
    _tokens: float = field(init=False)
    _last: float = field(init=False)
    _lock: asyncio.Lock = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._tokens = float(self.rate)
        self._last = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self, tokens: float = 1.0) -> None:
        """Wait until ``tokens`` are available, then consume them."""
        while True:
            async with self._lock:
                now = time.monotonic()
                elapsed = now - self._last
                self._last = now
                self._tokens = min(self.rate, self._tokens + elapsed * (self.rate / self.per))
                if self._tokens >= tokens:
                    self._tokens -= tokens
                    return
                deficit = tokens - self._tokens
                wait = deficit / (self.rate / self.per)
            await asyncio.sleep(min(wait, 1.0))
