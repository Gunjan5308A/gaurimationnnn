"""Planner stage: topic -> lesson plan (via LLM)."""

from __future__ import annotations

from llm.client import LLMClient
from agent.prompts import PLAN_PROMPT
from pipeline.context import PipelineContext
from pipeline.errors import StageError


class PlannerStage:
    name = "planner"

    def __init__(self, client: LLMClient | None = None, max_empty_attempts: int = 2):
        self._client = client or LLMClient()
        self._max_empty_attempts = max_empty_attempts

    async def __call__(self, ctx: PipelineContext) -> PipelineContext:
        if not ctx.topic.strip():
            raise StageError(self.name, "Topic must not be empty.")

        last_error = ""
        for attempt in range(self._max_empty_attempts):
            try:
                resp = await self._client.chat(
                    system_prompt=PLAN_PROMPT,
                    user_prompt=ctx.topic,
                )
                plan = resp.content.strip()
                if plan:
                    ctx.plan = plan
                    return ctx
                last_error = "The model returned an empty plan."
            except Exception as error:  # noqa: BLE001
                last_error = str(error)

        raise StageError(self.name, f"Failed to generate a lesson plan. {last_error}")
