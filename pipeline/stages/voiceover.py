"""Voiceover stage: scenes -> narration WAV (via gTTS) + per-scene durations."""

from __future__ import annotations

import asyncio
from pathlib import Path

from manimation_agent.voice import synthesize_voiceover
from pipeline.context import PipelineContext
from pipeline.errors import StageError


class VoiceoverStage:
    name = "voiceover"

    def __init__(self, enabled: bool = True):
        self._enabled = enabled

    async def __call__(self, ctx: PipelineContext) -> PipelineContext:
        if not self._enabled or not ctx.voiceover:
            ctx.narration_path = None
            ctx.scene_seconds = [ctx.seconds] * len(ctx.scenes)
            return ctx

        if not ctx.scenes:
            raise StageError(self.name, "No scenes to narrate.")

        temp_dir = Path(ctx.out_dir) / "temp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        narration_path = temp_dir / "narration.wav"

        loop = asyncio.get_running_loop()
        try:
            narration_path, scene_seconds = await loop.run_in_executor(
                None,
                lambda: synthesize_voiceover(
                    ctx.scenes,
                    narration_path,
                    min_scene_seconds=ctx.seconds,
                    on_progress=lambda label, fraction: None,
                ),
            )
        except Exception as error:  # noqa: BLE001
            raise StageError(self.name, f"Voiceover synthesis failed: {error}") from error

        ctx.narration_path = narration_path
        ctx.scene_seconds = list(scene_seconds)
        return ctx
