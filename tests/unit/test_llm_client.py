"""Unit tests for LLMClient resilience logic (no real API calls)."""

import asyncio
from unittest.mock import MagicMock

from openai import RateLimitError

from config.llm import LLMProvider
from llm.client import LLMClient
from llm.providers import ProviderPool


def _fake_provider(name, model):
    return LLMProvider(name=name, api_key="sk-test", base_url="http://x", model=model)


def test_circuit_breaker_opens_after_failures():
    providers = [_fake_provider("A", "m-1")]
    pool = ProviderPool(tuple(providers), max_failures=2, cooldown_seconds=60.0)

    assert pool.record_failure("A") is False
    assert pool.record_failure("A") is True  # circuit just opened
    assert pool.health("A").is_circuit_open

    pool.record_success("A")
    assert not pool.health("A").is_circuit_open


def test_provider_pool_skips_unhealthy():
    providers = [_fake_provider("A", "m-a"), _fake_provider("B", "m-b")]
    pool = ProviderPool(tuple(providers), max_failures=1, cooldown_seconds=60.0)
    pool.record_failure("A")  # A now circuit-open (max_failures=1)

    names = [p.name for p in pool.next_healthy()]
    assert "A" not in names
    assert "B" in names


def _make_client_with_mock_call_provider(providers, side_effects):
    """Build a client whose _call_provider is replaced by an async mock."""
    client = LLMClient(providers=tuple(providers))

    async def fake_call_provider(provider, system_prompt, user_prompt, *, model, temperature):
        eff = side_effects.pop(0)
        if isinstance(eff, Exception):
            raise eff
        return type(
            "Resp",
            (),
            {"content": eff, "provider": provider.name, "model": model, "cached": False},
        )()

    client._call_provider = fake_call_provider
    return client


def test_retries_on_rate_limit_then_succeeds():
    """Provider A rate-limits once, then succeeds."""
    providers = [_fake_provider("A", "m-a")]
    side_effects = [RateLimitError("rate limited", response=MagicMock(), body=None), "plan content"]
    client = _make_client_with_mock_call_provider(providers, side_effects)

    resp = asyncio.run(client.chat(system_prompt="sys", user_prompt="user", model="m-a"))
    assert resp.content == "plan content"
    assert len(side_effects) == 0  # both consumed


def test_falls_back_to_provider_b_when_a_fails():
    """Provider A fails non-retryably; provider B succeeds."""
    providers = [_fake_provider("A", "m-a"), _fake_provider("B", "m-b")]
    side_effects = [ValueError("boom"), "from-b"]
    client = _make_client_with_mock_call_provider(providers, side_effects)

    resp = asyncio.run(client.chat(system_prompt="sys", user_prompt="user", model="m-a"))
    assert resp.content == "from-b"
    assert resp.provider == "B"


def test_all_providers_failing_raises():
    """Every provider fails -> RuntimeError."""
    providers = [_fake_provider("A", "m-a"), _fake_provider("B", "m-b")]
    side_effects = [RateLimitError("rl", response=MagicMock(), body=None),
                    RateLimitError("rl", response=MagicMock(), body=None)]
    client = _make_client_with_mock_call_provider(providers, side_effects)

    try:
        asyncio.run(client.chat(system_prompt="sys", user_prompt="user", model="m-a"))
        assert False, "should have raised"
    except RuntimeError as e:
        assert "All LLM providers failed" in str(e)
