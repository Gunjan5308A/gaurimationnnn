"""LLM provider configuration.

Loads OpenAI-compatible providers from environment variables (API_KEY_A/B, BASE_URL_A/B,
MODEL_A/B plus legacy API_KEY/BASE_URL/MODEL).  Provider B is used as a fallback when
provider A rate-limits or fails.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class LLMProvider:
    name: str
    api_key: str
    base_url: str
    model: str


def _make_provider(
    name: str,
    setting_names: tuple[str, str, str],
    values: tuple[str | None, str | None, str | None],
) -> LLMProvider | None:
    api_key = values[0].strip() if values[0] else ""
    base_url = values[1].strip() if values[1] else ""
    model = values[2].strip() if values[2] else ""
    if not any((api_key, base_url, model)):
        return None

    missing = [
        setting
        for setting, value in zip(setting_names, (api_key, base_url, model))
        if not value
    ]
    if missing:
        raise ValueError(
            f"Provider {name} is incomplete; configure {', '.join(missing)}."
        )

    return LLMProvider(
        name=name,
        api_key=api_key,
        base_url=base_url,
        model=model,
    )


def get_llm_providers() -> tuple[LLMProvider, ...]:
    """Return configured providers in priority order, supporting legacy A settings."""
    provider_a_values = (
        os.getenv("API_KEY_A"),
        os.getenv("BASE_URL_A"),
        os.getenv("MODEL_A"),
    )
    provider_a_names = ("API_KEY_A", "BASE_URL_A", "MODEL_A")
    if not any(value and value.strip() for value in provider_a_values):
        provider_a_values = (
            os.getenv("API_KEY") or os.getenv("OPENAI_API_KEY"),
            os.getenv("BASE_URL"),
            os.getenv("MODEL"),
        )
        provider_a_names = ("API_KEY", "BASE_URL", "MODEL")

    provider_a = _make_provider("A", provider_a_names, provider_a_values)
    provider_b = _make_provider(
        "B",
        ("API_KEY_B", "BASE_URL_B", "MODEL_B"),
        (os.getenv("API_KEY_B"), os.getenv("BASE_URL_B"), os.getenv("MODEL_B")),
    )
    providers: list[LLMProvider] = []
    if provider_a is not None:
        providers.append(provider_a)
    if provider_b is not None:
        providers.append(provider_b)

    return tuple(providers)
