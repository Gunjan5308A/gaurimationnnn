"""Renderer stage: storyboard scenes -> rendered scene videos (via Manim, cached)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from core.render import render_scenes, RenderCache
from pipeline.context import PipelineContext
from pipeline.errors import StageError


class RendererStage:
    name = "renderer"

    def __init__(
        self,
        cache: RenderCache | None = None,
        quality: str | None = None,
        workers: int | None = None,
        seconds: float | None = None,
    ):
        self._cache = cache or RenderCache()
        self._quality = quality
        self._workers = workers
        self._seconds = seconds

    async def __call__(self, ctx: PipelineContext) -> PipelineContext:
        if not ctx.scenes:
            raise StageError(self.name, "No scenes to render.")

        quality = self._quality or ctx.quality
        workers = self._workers or ctx.workers
        seconds = self._seconds if self._seconds is not None else ctx.seconds

        out_dir = Path(ctx.out_dir) / "scenes"

        loop = asyncio.get_running_loop()
        try:
            videos = await loop.run_in_executor(
                None,
                lambda: render_scenes(
                    scenes=ctx.scenes,
                    seconds=seconds,
                    quality=quality,
                    out_dir=out_dir,
                    workers=workers,
                    cache=self._cache,
                    on_complete=lambda index, video: None,
                ),
            )
        except Exception as error:  # noqa: BLE001
            raise StageError(self.name, f"Rendering failed: {error}") from error

        ctx.scene_videos = list(videos)
        return ctx
