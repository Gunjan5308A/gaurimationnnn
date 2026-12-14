"""Resilient async LLM client for OpenAI-compatible providers.

Features:
- asyncio-native (uses ``openai.AsyncOpenAI``)
- per-provider token-bucket rate limiting (RPM)
- exponential backoff + jitter on retryable errors
- per-provider circuit breaker (trips after N failures, cooldown)
- provider fallback rotation (A -> B -> A ...)
- disk response cache (zero API calls for repeated prompts)
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from openai import APIError, APIStatusError, AsyncOpenAI, RateLimitError
from openai.types.chat import ChatCompletion

from config.llm import LLMProvider, get_llm_providers
from config.settings import get_settings
from llm.cache import ResponseCache
from llm.providers import ProviderPool
from llm.rate_limit import TokenBucket

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    content: str
    provider: str
    model: str
    cached: bool = False


class LLMClient:
    """Async, resilient chat-completions client.

    Usage::

        client = LLMClient()
        resp = await client.chat(
            system_prompt="...",
            user_prompt="...",
        )
        print(resp.content)
        await client.close()
    """

    def __init__(
        self,
        providers: Optional[tuple[LLMProvider, ...]] = None,
        settings=None,
        cache: Optional[ResponseCache] = None,
    ):
        self._settings = settings or get_settings()
        self._providers = providers or get_llm_providers()
        if not self._providers:
            raise ValueError(
                "No LLM provider is configured. Set API_KEY_A, BASE_URL_A, and MODEL_A "
                "(and optionally the corresponding _B variables)."
            )
        self._pool = ProviderPool(
            self._providers,
            max_failures=self._settings.llm_circuit_breaker_failures,
            cooldown_seconds=self._settings.llm_circuit_breaker_cooldown_seconds,
        )
        self._buckets: dict[str, TokenBucket] = {
            p.name: TokenBucket(rate=self._settings.llm_rpm, per=60.0)
            for p in self._providers
        }
        self._cache = cache or (
            ResponseCache(
                cache_dir=Path(".cache/llm"),
                ttl_seconds=None,
            )
            if self._settings.llm_cache_enabled
            else None
        )
        # One AsyncOpenAI client per provider, reused across calls.
        self._clients: dict[str, AsyncOpenAI] = {
            p.name: AsyncOpenAI(
                api_key=p.api_key,
                base_url=p.base_url,
                timeout=self._settings.llm_timeout_seconds,
                max_retries=0,  # we handle retries ourselves
            )
            for p in self._providers
        }

    async def close(self) -> None:
        """Close all provider HTTP clients.  Call at app shutdown."""
        for client in self._clients.values():
            try:
                await client.close()
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------ public

    async def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model: Optional[str] = None,
        temperature: float = 0.4,
        cache: bool = True,
    ) -> LLMResponse:
        """Complete a chat, trying healthy providers in rotation with retries.

        Raises ``RuntimeError`` if every healthy provider fails or is circuit-open.
        """
        # 1. Cache lookup (exact request hash -> zero API call)
        if cache and self._cache is not None:
            chosen_model = model or self._providers[0].model
            cached = self._cache.get(
                self._providers[0].name, chosen_model, system_prompt, user_prompt
            )
            if cached is not None:
                logger.debug("LLM cache hit")
                return LLMResponse(
                    content=cached,
                    provider=self._providers[0].name,
                    model=chosen_model,
                    cached=True,
                )

        last_error: Optional[Exception] = None

        # Try each healthy provider once; if all fail, retry the whole pool once.
        for attempt in range(2):
            for provider in self._pool.next_healthy():
                try:
                    return await self._call_provider(
                        provider,
                        system_prompt,
                        user_prompt,
                        model=model or provider.model,
                        temperature=temperature,
                    )
                except RateLimitError as error:
                    last_error = error
                    just_opened = self._pool.record_failure(provider.name)
                    logger.warning(
                        "Provider %s rate-limited (attempt %s; circuit %s).",
                        provider.name,
                        attempt + 1,
                        "opened" if just_opened else str(self._pool.health(provider.name).failures),
                    )
                    await asyncio.sleep(self._settings.llm_backoff_base_seconds)
                    continue
                except (APIError, APIStatusError) as error:
                    last_error = error
                    if not self._is_retryable(error):
                        # Non-retryable: don't burn the circuit, just move on.
                        logger.warning(
                            "Provider %s returned non-retryable error: %s",
                            provider.name,
                            error,
                        )
                        continue
                    just_opened = self._pool.record_failure(provider.name)
                    logger.warning(
                        "Provider %s errored (attempt %s; circuit %s): %s",
                        provider.name,
                        attempt + 1,
                        "opened" if just_opened else str(self._pool.health(provider.name).failures),
                        exc_info=error,
                    )
                    await asyncio.sleep(self._settings.llm_backoff_base_seconds)
                    continue
                except Exception as error:  # noqa: BLE001
                    last_error = error
                    logger.warning(
                        "Provider %s unexpected error: %s", provider.name, error
                    )
                    continue

            # All providers failed this round; cool down briefly before retrying.
            if attempt == 0:
                await asyncio.sleep(self._settings.llm_backoff_base_seconds)

        # If we get here, every provider is exhausted/circuit-open.
        detail = str(last_error) if last_error else "no providers available"
        raise RuntimeError(f"All LLM providers failed. Last error: {detail}")

    # ------------------------------------------------------------------ internals

    async def _call_provider(
        self,
        provider: LLMProvider,
        system_prompt: str,
        user_prompt: str,
        *,
        model: str,
        temperature: float,
    ) -> LLMResponse:
        # Rate limit before touching the network.
        await self._buckets[provider.name].acquire(1.0)

        client = self._clients[provider.name]
        try:
            response: ChatCompletion = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
            )
        except Exception:
            self._pool.record_failure(provider.name)
            raise

        self._pool.record_success(provider.name)

        if not response.choices:
            raise RuntimeError(f"Provider {provider.name} returned no choices.")

        content = response.choices[0].message.content
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(f"Provider {provider.name} returned empty content.")

        content = content.strip()

        # Cache the successful response.
        if self._cache is not None:
            self._cache.set(provider.name, model, system_prompt, user_prompt, content)

        return LLMResponse(
            content=content,
            provider=provider.name,
            model=model,
            cached=False,
        )

    @staticmethod
    def _is_retryable(error: Exception) -> bool:
        """True for transient HTTP errors worth retrying (429, 5xx, timeouts)."""
        if isinstance(error, RateLimitError):
            return True
        if isinstance(error, APIStatusError):
            return error.status_code in {429, 500, 502, 503, 504}
        if isinstance(error, (asyncio.TimeoutError, TimeoutError, OSError)):
            return True
        return False


# ---------------------------------------------------------------------------
# Convenience synchronous wrapper (for gradual migration of call sites)
# ---------------------------------------------------------------------------


def chat_sync(
    system_prompt: str,
    user_prompt: str,
    *,
    model: Optional[str] = None,
    temperature: float = 0.4,
    cache: bool = True,
) -> LLMResponse:
    """Blocking helper that runs one async chat.

    Prefer ``LLMClient.chat`` directly in async code; this exists so existing
    synchronous call sites can migrate one at a time.
    """
    client = LLMClient()
    try:
        return asyncio.run(
            client.chat(system_prompt, user_prompt, model=model, temperature=temperature, cache=cache)
        )
    finally:
        try:
            asyncio.run(client.close())
        except Exception:  # noqa: BLE001
            pass
