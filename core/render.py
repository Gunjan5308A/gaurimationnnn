"""Cached, concurrent rendering wrapper around Manim.

``render_scene`` renders a single storyboard component to an MP4, reusing a cached
result when the exact ``(component, params, seconds, quality)`` request was already
rendered.  ``render_scenes`` renders many scenes concurrently.

This keeps the heavy Manim subprocess logic in one place so the pipeline can swap
or batch the rendering strategy without touching agentic code.
"""

from __future__ import annotations

import math
import shutil
import sys
import tempfile
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manimate.preview import QUALITY_FLAGS, render as _manim_render
from core.cache import RenderCache, render_key


@dataclass(frozen=True)
class RenderRequest:
    component: str
    params: dict[str, Any]
    seconds: float
    quality: str


@dataclass
class RenderResult:
    index: int
    video: Path
    cached: bool


def _scene_seconds(seconds: float | Sequence[float], index: int) -> float:
    if isinstance(seconds, (int, float)):
        return float(seconds)
    return float(seconds[index])


def render_scene(
    component: str,
    params: dict[str, Any],
    seconds: float,
    quality: str,
    out: Path,
    cache: RenderCache | None = None,
) -> Path:
    """Render one component to ``out``.  Returns the path to the MP4.

    Uses the render cache when enabled: a cache hit copies the cached MP4 to ``out``
    with zero Manim subprocess cost.
    """
    if quality not in QUALITY_FLAGS:
        raise ValueError(f"Unsupported render quality: {quality}")
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("seconds must be finite and greater than zero.")

    cache = cache or RenderCache()

    # 1. Cache hit?
    cached = cache.get(component, params, seconds, quality)
    if cached is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cached, out)
        return out

    # 2. Cache miss: render via Manim subprocess into a temp dir, then cache + copy out.
    with tempfile.TemporaryDirectory(prefix="manimater-render-") as tmp:
        tmp_path = Path(tmp)
        rendered = _manim_render(
            name=component,
            params=params,
            seconds=seconds,
            quality=quality,
            out=tmp_path,
        )
        if not rendered.is_file() or rendered.stat().st_size == 0:
            raise RuntimeError(f"Render for {component} produced no video.")

        # Store in cache for future identical requests.
        cache.put(component, params, seconds, quality, rendered)

        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(rendered, out)
        return out


def render_scenes(
    scenes: Sequence[Any],
    seconds: float | Sequence[float],
    quality: str,
    out_dir: Path,
    workers: int = 4,
    cache: RenderCache | None = None,
    on_complete: Callable[[int, Path], None] | None = None,
) -> list[Path]:
    """Render storyboard scenes concurrently and return videos in storyboard order.

    Each scene is rendered via :func:`render_scene`, which uses the exact-request
    render cache.  Results are returned in storyboard order regardless of completion
    order.
    """
    if not scenes:
        raise ValueError("At least one scene is required.")
    if workers < 1:
        raise ValueError("workers must be at least 1")
    if quality not in QUALITY_FLAGS:
        raise ValueError(f"Unsupported render quality: {quality}")

    cache = cache or RenderCache()
    out_dir.mkdir(parents=True, exist_ok=True)

    scene_seconds = [_scene_seconds(seconds, i) for i in range(len(scenes))]
    durations_valid = all(math.isfinite(v) and v > 0 for v in scene_seconds)
    if not durations_valid:
        raise ValueError("seconds must be finite, positive, and provide one duration per scene")

    rendered: list[Path | None] = [None] * len(scenes)

    def _render_one(index: int, scene: Any) -> tuple[int, Path]:
        out = out_dir / f"scene_{index:02d}.mp4"
        video = render_scene(
            component=scene.component,
            params=scene.params,
            seconds=scene_seconds[index],
            quality=quality,
            out=out,
            cache=cache,
        )
        return index, video

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_render_one, i, scene): i
            for i, scene in enumerate(scenes)
        }
        for future in as_completed(futures):
            index, video = future.result()
            rendered[index] = video
            if on_complete is not None:
                on_complete(index + 1, video)

    if any(video is None for video in rendered):
        raise RuntimeError("One or more scene renders did not produce a video.")
    return [video for video in rendered if video is not None]


__all__ = ["RenderRequest", "RenderResult", "render_scene", "render_scenes"]
