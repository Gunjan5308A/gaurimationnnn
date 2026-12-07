"""Pipeline: prompt -> lesson plan -> storyboard params -> voice/render -> final_vid.mp4."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from collections.abc import Callable, Sequence
from typing import Any

import imageio_ffmpeg

from manimate.preview import render
from manimate.storyboard import validate
from manimation_agent.gen import generate_plan, generate_storyboard
from manimation_agent.voice import synthesize_voiceover

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def _render_one(scene, index: int, seconds: float, quality: str, out_dir: Path) -> Path:
    """Render a single scene to a numbered MP4 in out_dir."""
    return render(
        name=scene.component,
        params=scene.params,
        seconds=seconds,
        quality=quality,
        out=out_dir / f"scene_{index:02d}",
    )


def render_scenes(
    scenes: Sequence[Any],
    seconds: float | Sequence[float],
    quality: str,
    out_dir: Path,
    workers: int = 4,
    on_complete: Callable[[int, Path], None] | None = None,
) -> list[Path]:
    """Render storyboard scenes concurrently and return videos in storyboard order."""
    if workers < 1:
        raise ValueError("workers must be at least 1")
    scene_seconds = [seconds] * len(scenes) if isinstance(seconds, (int, float)) else list(seconds)
    if len(scene_seconds) != len(scenes) or any(value <= 0 for value in scene_seconds):
        raise ValueError("seconds must be positive and provide one duration per scene")
    out_dir.mkdir(parents=True, exist_ok=True)
    rendered: list[Path | None] = [None] * len(scenes)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_render_one, scene, i, scene_seconds[i - 1], quality, out_dir): i
            for i, scene in enumerate(scenes, start=1)
        }
        for future in as_completed(futures):
            index = futures[future]
            video = future.result()
            rendered[index - 1] = video
            if on_complete is not None:
                on_complete(index, video)

    if any(video is None for video in rendered):
        raise RuntimeError("One or more scene renders did not produce a video.")
    return [video for video in rendered if video is not None]


def run_pipeline(
    topic: str,
    out: str = ".",
    seconds: float = 8.0,
    quality: str = "low",
    workers: int = 4,
    voice: str | None = None,
) -> Path:
    """
    Generate, validate, and render a storyboard; optionally synthesize and mux local narration.

    Returns the path to final_vid.mp4.
    """
    # 1. Plan the lesson, then generate component parameters from that plan.
    print("Planning the lesson...")
    plan = generate_plan(topic)
    if plan is None:
        print("ERROR: The model did not return a lesson plan.")
        sys.exit(1)

    print("Lesson plan:")
    print(plan)
    print("Generating storyboard parameters...")
    storyboard = generate_storyboard(plan)
    if storyboard is None:
        print("ERROR: No valid JSON could be scraped from the LLM response.")
        sys.exit(1)

    # 2. Validate the storyboard against the component registry.
    sb, errors = validate(storyboard)
    if errors:
        print("ERROR: Storyboard validation failed:")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)

    scenes = sb.scenes
    components = ", ".join(scene.component for scene in scenes)
    print(f"Storyboard: {len(scenes)} scene(s): {components}")

    # 3. Render scenes in parallel.
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)

    final = out_dir / "final_vid.mp4"
    with tempfile.TemporaryDirectory(prefix="manimater-pipeline-") as temp_dir:
        narration_path = None
        scene_seconds: float | Sequence[float] = seconds
        if voice is not None:
            print(f"Generating local voiceover with Kokoro-82M ({voice})...")
            narration_path, scene_seconds = synthesize_voiceover(
                scenes,
                Path(temp_dir) / "narration.wav",
                min_scene_seconds=seconds,
                voice=voice,
                on_progress=lambda label, fraction: print(f"  Voiceover {fraction:.0%}: {label}"),
            )

        videos = render_scenes(
            scenes,
            seconds=scene_seconds,
            quality=quality,
            out_dir=Path(temp_dir) / "scenes",
            workers=workers,
            on_complete=lambda index, video: print(f"  [{index}/{len(scenes)}] -> {video.name}"),
        )

        if narration_path is None:
            _concat_with_ffmpeg(videos, final)
        else:
            silent_video = Path(temp_dir) / "silent_video.mp4"
            _concat_with_ffmpeg(videos, silent_video)
            add_audio_track(silent_video, narration_path, final)

    print(f"\nPipeline complete. Final video: {final}")
    return final


def _concat_with_ffmpeg(videos: list[Path], output: Path) -> None:
    """Concatenate a list of MP4 files into one output file via ffmpeg."""
    if not videos:
        raise ValueError("No videos to concatenate.")

    with tempfile.NamedTemporaryFile(
        "w", suffix=".txt", delete=False, encoding="utf-8"
    ) as tf:
        for v in videos:
            # ffmpeg concat demuxer needs escaped paths, one per line.
            tf.write(f"file '{v.resolve()}'\n")
        concat_list = Path(tf.name)

    try:
        cmd = [
            FFMPEG,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c",
            "copy",
            str(output),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr[-3000:])
            raise RuntimeError(f"ffmpeg concat failed: {output}")
    finally:
        concat_list.unlink(missing_ok=True)


def add_audio_track(video: Path, audio: Path, output: Path) -> None:
    """Mux narration into a silent MP4, padding audio to the video duration."""
    cmd = [
        FFMPEG,
        "-y",
        "-i",
        str(video),
        "-i",
        str(audio),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-af",
        "apad",
        "-shortest",
        "-movflags",
        "+faststart",
        str(output),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg audio mux failed: {proc.stderr[-3000:]}")


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print("Usage: python -m manimation_agent.pipeline '<topic>' [out_dir] [seconds] [quality] [workers] [voice]")
        print("Example: python -m manimation_agent.pipeline 'How a synchronous motor works' . 8 low 4 af_heart")
        return 1

    topic = argv[0]
    out = argv[1] if len(argv) > 1 else "."
    seconds = float(argv[2]) if len(argv) > 2 else 8.0
    quality = argv[3] if len(argv) > 3 else "low"
    workers = int(argv[4]) if len(argv) > 4 else 4
    voice = argv[5] if len(argv) > 5 else None

    run_pipeline(topic, out=out, seconds=seconds, quality=quality, workers=workers, voice=voice)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
