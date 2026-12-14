"""Shared context carried through every pipeline stage."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class PipelineContext:
    """All data needed by, and produced by, the pipeline stages.

    Stages read what they need and write results here.  The orchestrator threads
    this single object through every stage.
    """

    # ---- inputs ---
    topic: str
    out_dir: Path = Path(".")
    seconds: float = 8.0
    quality: str = "low"
    workers: int = 4
    voiceover: bool = True

    # ---- outputs (populated by stages) ---
    plan: str | None = None
    storyboard: Any = None
    scenes: list[Any] = field(default_factory=list)
    scene_videos: list[Path] = field(default_factory=list)
    narration_path: Path | None = None
    scene_seconds: list[float] = field(default_factory=list)
    final_video: Path | None = None

    # ---- control ---
    error: str | None = None

    @property
    def final_path(self) -> Path:
        return self.out_dir / "final_vid.mp4"
