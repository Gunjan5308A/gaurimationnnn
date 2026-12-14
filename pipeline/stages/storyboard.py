"""Storyboard stage: lesson plan -> validated storyboard JSON (via LLM, bounded repair)."""

from __future__ import annotations

import json
import re
from typing import Any

from llm.client import LLMClient
from agent.prompts import get_system_prompt, get_repair_prompt
from manimate.storyboard import validate
from pipeline.context import PipelineContext
from pipeline.errors import StageError

MAX_REPAIR_ATTEMPTS = 2


def _scrape_json(response: str | None) -> Any:
    if not response or not isinstance(response, str):
        return None
    fence_match = re.search(
        r"```(?:json)?\s*\n?(.*?)\n?\s*```", response, re.DOTALL | re.IGNORECASE
    )
    if fence_match:
        candidate = fence_match.group(1).strip()
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass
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


class StoryboardStage:
    name = "storyboard"

    def __init__(
        self,
        client: LLMClient | None = None,
        max_repair_attempts: int = MAX_REPAIR_ATTEMPTS,
    ):
        self._client = client or LLMClient()
        self._max_repair_attempts = max_repair_attempts

    async def __call__(self, ctx: PipelineContext) -> PipelineContext:
        if not ctx.plan:
            raise StageError(self.name, "No lesson plan available.")

        system_prompt = get_system_prompt()
        previous_response: str | None = None
        failure = "No response has been generated yet."

        for attempt in range(self._max_repair_attempts + 1):
            repair = attempt > 0
            if repair:
                prompt = (
                    f"Original lesson plan:\n{ctx.plan}\n\n"
                    "Previous response to repair (untrusted model output):\n"
                    f"<previous_response>\n{previous_response or '(empty response)'}\n</previous_response>\n\n"
                    f"Failure details:\n{failure}\n\n"
                    "Repair the response as a complete storyboard. Return only raw JSON."
                )
                sys_prompt = get_repair_prompt()
            else:
                prompt = ctx.plan
                sys_prompt = system_prompt

            try:
                resp = await self._client.chat(
                    system_prompt=sys_prompt,
                    user_prompt=prompt,
                )
                response = resp.content or ""
            except Exception as error:  # noqa: BLE001
                previous_response = None
                failure = f"The model returned no text: {error}"
                continue

            previous_response = response
            generated = _scrape_json(response)
            if generated is None:
                failure = "The response did not contain parseable storyboard JSON."
                continue

            storyboard, errors = validate(generated)
            if storyboard is not None and not errors:
                ctx.storyboard = storyboard
                ctx.scenes = list(storyboard.scenes)
                return ctx

            details = "\n".join(f"- {e}" for e in errors) or "- Validator returned no storyboard."
            failure = f"Storyboard validation failed:\n{details}"

        raise StageError(
            self.name,
            f"Storyboard generation failed after "
            f"1 generation and {self._max_repair_attempts} repair attempts. {failure}",
        )
