import json
import logging
import re
import sys
import threading
from pathlib import Path
from typing import Any, Optional

from openai import OpenAI, RateLimitError

# Ensure the repo root (where config.py lives) is importable.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import LLMProvider, get_llm_providers

from manimation_agent.system_prompt import PLAN_PROMPT, STORYBOARD_REPAIR_PROMPT, SYSTEM_PROMPT

LLM_TIMEOUT_SECONDS = 90.0
MAX_EMPTY_PLAN_ATTEMPTS = 2
logger = logging.getLogger(__name__)
_provider_index = 0
_provider_lock = threading.Lock()


def _provider_order(providers: tuple[LLMProvider, ...]) -> tuple[LLMProvider, ...]:
    global _provider_index
    with _provider_lock:
        start = _provider_index % len(providers)
        _provider_index += 1
    return providers[start:] + providers[:start]


def _generate(system_prompt: str, user: str):
    providers = get_llm_providers()
    if not providers:
        raise ValueError(
            "No LLM provider is configured. Set API_KEY_A, BASE_URL_A, and MODEL_A "
            "(and optionally the corresponding _B variables)."
        )

    ordered_providers = _provider_order(providers)
    for index, provider in enumerate(ordered_providers):
        client = OpenAI(
            api_key=provider.api_key,
            base_url=provider.base_url,
            timeout=LLM_TIMEOUT_SECONDS,
            max_retries=0,
        )
        try:
            return client.chat.completions.create(
                model=provider.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user},
                ],
            )
        except RateLimitError:
            if index == len(ordered_providers) - 1:
                raise
            logger.warning(
                "LLM provider %s rate-limited the request; trying provider %s.",
                provider.name,
                ordered_providers[index + 1].name,
            )


def generate_plan(topic: str) -> Optional[str]:
    """Make the first LLM call and return a plain-text lesson plan."""
    for _ in range(MAX_EMPTY_PLAN_ATTEMPTS):
        response = _generate(PLAN_PROMPT, topic)
        if not response.choices:
            continue
        content = response.choices[0].message.content
        if isinstance(content, str) and content.strip():
            return content.strip()
    return None


def generate(plan: str):
    """
    Generate a storyboard JSON response from a lesson plan.

    Returns the raw OpenAI completion response. Call scrape_json_from_response()
    on response.choices[0].message.content to extract the JSON.
    """
    return _generate(SYSTEM_PROMPT, plan)


def generate_storyboard(plan: str) -> Optional[Any]:
    """
    Make the second LLM call, then scrape storyboard JSON from the response.

    Returns the parsed storyboard dict/list, or None if no valid JSON is found.
    """
    return scrape_json_from_response(generate_storyboard_response(plan))


def generate_storyboard_response(plan: str, repair: bool = False) -> Optional[str]:
    """Return the raw storyboard response, optionally using the repair system prompt."""
    response = (
        _generate(STORYBOARD_REPAIR_PROMPT, plan)
        if repair
        else generate(plan)
    )
    if not response.choices:
        return None
    content = response.choices[0].message.content
    return content if isinstance(content, str) and content.strip() else None


def scrape_json_from_response(response: str | None) -> Optional[Any]:
    """
    Extract and parse JSON from a response variable.

    Handles responses that contain:
      - Raw JSON text
      - JSON wrapped in markdown code fences (e.g. ```json ... ```)
      - JSON embedded within surrounding prose

    Returns the parsed JSON object/list, or None if no valid JSON is found.
    """
    if not response or not isinstance(response, str):
        return None

    # 1. Try to extract JSON from markdown code fences first.
    fence_match = re.search(
        r"```(?:json)?\s*\n?(.*?)\n?\s*```", response, re.DOTALL | re.IGNORECASE
    )
    if fence_match:
        candidate = fence_match.group(1).strip()
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # 2. Decode the first complete JSON object/array embedded in surrounding text.
    decoder = json.JSONDecoder()
    for start, char in enumerate(response):
        if char not in "{[":
            continue
        try:
            value, _ = decoder.raw_decode(response[start:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, (dict, list)):
            return value
    return None


def scrape_json_file_from_response(response: str, key: str = "json_file") -> Optional[Any]:
    """
    Convenience wrapper: scrape JSON from a response and return the value
    stored under `key` (default "json_file"), useful when the response is an
    object that references a JSON file path or embedded JSON content.
    """
    data = scrape_json_from_response(response)
    if isinstance(data, dict) and key in data:
        return data[key]
    return data
