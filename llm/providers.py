"""Provider pool: healthy-aware rotation with circuit breaker and fallback."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Iterator

from config.llm import LLMProvider


@dataclass
class ProviderHealth:
    failures: int = 0
    last_failure_at: float | None = None
    circuit_open_until: float | None = None

    @property
    def is_circuit_open(self) -> bool:
        if self.circuit_open_until is None:
            return False
        return time.monotonic() < self.circuit_open_until

    def record_success(self) -> None:
        self.failures = 0
        self.circuit_open_until = None

    def record_failure(
        self, max_failures: int, cooldown_seconds: float
    ) -> bool:
        """Record a failure.  Returns True if the circuit just opened."""
        self.failures += 1
        self.last_failure_at = time.monotonic()
        if self.failures >= max_failures and self.circuit_open_until is None:
            self.circuit_open_until = time.monotonic() + cooldown_seconds
            return True
        return False


class ProviderPool:
    """Rotates through providers, skipping those with an open circuit breaker.

    On each ``next_healthy()`` call the starting index advances so load is spread
    across providers rather than always hammering provider A.
    """

    def __init__(self, providers: tuple[LLMProvider, ...], max_failures: int = 3,
                 cooldown_seconds: float = 60.0):
        self._providers = list(providers)
        self._health: dict[str, ProviderHealth] = {p.name: ProviderHealth() for p in providers}
        self._max_failures = max_failures
        self._cooldown_seconds = cooldown_seconds
        self._index = 0
        self._lock = threading.Lock()

    @property
    def providers(self) -> list[LLMProvider]:
        return list(self._providers)

    def health(self, name: str) -> ProviderHealth:
        return self._health[name]

    def all_unhealthy(self) -> bool:
        return all(h.is_circuit_open for h in self._health.values())

    def next_healthy(self) -> Iterator[LLMProvider]:
        """Yield providers in rotation order, skipping unhealthy ones.

        Each call starts at the next index so no single provider is always first.
        """
        if not self._providers:
            return
        n = len(self._providers)
        with self._lock:
            start = self._index % n
            self._index += 1
        ordered = self._providers[start:] + self._providers[:start]
        for provider in ordered:
            h = self._health[provider.name]
            if not h.is_circuit_open:
                yield provider

    def record_success(self, name: str) -> None:
        self._health[name].record_success()

    def record_failure(self, name: str) -> bool:
        h = self._health[name]
        return h.record_failure(self._max_failures, self._cooldown_seconds)
