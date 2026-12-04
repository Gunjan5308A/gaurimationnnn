import json
import re
import sys
from pathlib import Path
from typing import Any, Optional

from openai import OpenAI

# Ensure the repo root (where config.py lives) is importable.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import API_KEY, BASE_URL, MODEL

from system_prompt import SYSTEM_PROMPT

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)


def generate(user: str):
    """
    Generate a storyboard JSON response from the LLM.

    Returns the raw OpenAI completion response. Call scrape_json_from_response()
    on response.choices[0].message.content to extract the JSON.
    """
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ],
    )
    return response


def generate_storyboard(user: str) -> Optional[Any]:
    """
    Generate a storyboard and scrape the JSON from the LLM response.

    Returns the parsed storyboard dict/list, or None if no valid JSON is found.
    """
    response = generate(user)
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
