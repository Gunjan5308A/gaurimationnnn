"""Pipeline orchestrator: runs the stages in order over a shared PipelineContext.

Stages are pluggable.  To add a stage (e.g. a quality-check or caption stage),
insert it into the ``STAGES`` list below or pass a custom list to ``run_pipeline``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from pipeline.context import PipelineContext
from pipeline.errors import PipelineError, StageError
from pipeline.stages import (
    MuxerStage,
    PlannerStage,
    RendererStage,
    StoryboardStage,
    VoiceoverStage,
)

DEFAULT_STAGES: Sequence = [
    PlannerStage(),
    StoryboardStage(),
    RendererStage(),
    VoiceoverStage(),
    MuxerStage(),
]


async def run_pipeline(
    topic: str,
    *,
    out: str = ".",
    seconds: float = 8.0,
    quality: str = "low",
    workers: int = 4,
    voiceover: bool = True,
    stages: Sequence | None = None,
) -> PipelineContext:
    """
    Run the full agentic pipeline and return the populated PipelineContext.

    ``ctx.final_video`` holds the path to final_vid.mp4 on success.
    """
    ctx = PipelineContext(
        topic=topic,
        out_dir=Path(out),
        seconds=seconds,
        quality=quality,
        workers=workers,
        voiceover=voiceover,
    )

    stage_list = list(stages) if stages is not None else list(DEFAULT_STAGES)

    for stage in stage_list:
        try:
            ctx = await stage(ctx)
        except StageError:
            raise
        except Exception as error:  # noqa: BLE001
            raise StageError(getattr(stage, "name", "unknown"), str(error)) from error

    return ctx
