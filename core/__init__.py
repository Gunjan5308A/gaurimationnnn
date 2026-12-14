"""Rendering service layer: wraps the Manim component library (manimate) with caching."""

from .ffmpeg import add_audio_track, concat_with_ffmpeg
from .render import RenderRequest, RenderResult, render_scene, render_scenes

__all__ = [
    "RenderRequest",
    "RenderResult",
    "render_scene",
    "render_scenes",
    "concat_with_ffmpeg",
    "add_audio_track",
]
