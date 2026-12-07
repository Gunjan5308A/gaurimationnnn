import json
import re
import sys
from pathlib import Path
from typing import Any, Optional

from openai import OpenAI

# Ensure the repo root (where config.py lives) is importable.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import API_KEY, BASE_URL, MODEL

from manimation_agent.system_prompt import PLAN_PROMPT, SYSTEM_PROMPT


def _generate(system_prompt: str, user: str):
    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
    return client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user},
        ],
    )


def generate_plan(topic: str) -> Optional[str]:
    """Make the first LLM call and return a plain-text lesson plan."""
    response = _generate(PLAN_PROMPT, topic)
    content = response.choices[0].message.content
    return content.strip() if isinstance(content, str) and content.strip() else None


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
    response = generate(plan)
    content = response.choices[0].message.content
    return scrape_json_from_response(content)


def scrape_json_from_response(response: str) -> Optional[Any]:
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

    # 2. Try to find a JSON object/array by locating the outermost braces/brackets.
    first_brace = response.find("{")
    first_bracket = response.find("[")
    start_candidates = [i for i in (first_brace, first_bracket) if i != -1]
    if not start_candidates:
        return None
    start = min(start_candidates)

    # Attempt to parse progressively larger slices starting from the first
    # brace/bracket to capture a complete JSON value.
    for end in range(len(response), start, -1):
        candidate = response[start:end].strip()
        if not candidate:
            continue
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue

    # 3. Fallback: try parsing the entire response as JSON.
    try:
        return json.loads(response.strip())
    except json.JSONDecodeError:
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
