"""Muxer stage: scene videos [+ narration] -> final_vid.mp4 (via ffmpeg)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from core.ffmpeg import add_audio_track, concat_with_ffmpeg
from pipeline.context import PipelineContext
from pipeline.errors import StageError


class MuxerStage:
    name = "muxer"

    async def __call__(self, ctx: PipelineContext) -> PipelineContext:
        if not ctx.scene_videos:
            raise StageError(self.name, "No rendered videos to mux.")

        final = ctx.final_path
        final.parent.mkdir(parents=True, exist_ok=True)

        loop = asyncio.get_running_loop()
        try:
            if ctx.narration_path is None:
                await loop.run_in_executor(
                    None, lambda: concat_with_ffmpeg(ctx.scene_videos, final)
                )
            else:
                silent = Path(ctx.out_dir) / "silent_video.mp4"
                await loop.run_in_executor(
                    None, lambda: concat_with_ffmpeg(ctx.scene_videos, silent)
                )
                await loop.run_in_executor(
                    None,
                    lambda: add_audio_track(silent, ctx.narration_path, final),
                )
        except Exception as error:  # noqa: BLE001
            raise StageError(self.name, f"Muxing failed: {error}") from error

        ctx.final_video = final
        return ctx
