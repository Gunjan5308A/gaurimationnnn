"""Pluggable pipeline stages.  Each stage is an async callable

    stage(context: PipelineContext) -> PipelineContext

Stages can be reordered, replaced, or disabled by editing the orchestrator's stage list.
"""

from .planner import PlannerStage
from .storyboard import StoryboardStage
from .renderer import RendererStage
from .voiceover import VoiceoverStage
from .muxer import MuxerStage

__all__ = [
    "PlannerStage",
    "StoryboardStage",
    "RendererStage",
    "VoiceoverStage",
    "MuxerStage",
]
