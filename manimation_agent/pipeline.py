"""Pipeline: prompt -> lesson plan -> storyboard params -> voice/render -> final_vid.mp4."""
from __future__ import annotations

import math
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import imageio_ffmpeg
from openai import APIError

from manimate.preview import QUALITY_FLAGS, render
from manimate.storyboard import validate
from manimation_agent.gen import (
    generate_plan,
    generate_storyboard_response,
    scrape_json_from_response,
)
from manimation_agent.voice import synthesize_voiceover

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
MAX_STORYBOARD_REPAIR_ATTEMPTS = 2


class PipelineError(RuntimeError):
    """A pipeline stage failed with an actionable message."""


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
    if not scenes:
        raise ValueError("At least one scene is required.")
    if workers < 1:
        raise ValueError("workers must be at least 1")
    if quality not in QUALITY_FLAGS:
        raise ValueError(f"Unsupported render quality: {quality}")

    scene_seconds = [seconds] * len(scenes) if isinstance(seconds, (int, float)) else list(seconds)
    try:
        durations_valid = all(math.isfinite(value) and value > 0 for value in scene_seconds)
    except TypeError:
        durations_valid = False
    if len(scene_seconds) != len(scenes) or not durations_valid:
        raise ValueError("seconds must be finite, positive, and provide one duration per scene")

    out_dir.mkdir(parents=True, exist_ok=True)
    rendered: list[Path | None] = [None] * len(scenes)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_render_one, scene, i, scene_seconds[i - 1], quality, out_dir): i
            for i, scene in enumerate(scenes, start=1)
        }
        for future in as_completed(futures):
            index = futures[future]
            try:
                video = future.result()
            except SystemExit as error:
                raise RuntimeError(f"Rendering scene {index} failed: {error}") from error
            if not video.is_file() or video.stat().st_size == 0:
                raise RuntimeError(f"Rendering scene {index} did not produce a non-empty video.")
            rendered[index - 1] = video
            if on_complete is not None:
                on_complete(index, video)

    if any(video is None for video in rendered):
        raise RuntimeError("One or more scene renders did not produce a video.")
    return [video for video in rendered if video is not None]


def generate_valid_storyboard(plan: str) -> Any:
    """Generate a storyboard and repair invalid responses with bounded retries."""
    previous_response: str | None = None
    failure = "No response has been generated yet."
    for attempt in range(MAX_STORYBOARD_REPAIR_ATTEMPTS + 1):
        repair = attempt > 0
        if repair:
            print(
                "Storyboard was invalid; requesting repair "
                f"({attempt}/{MAX_STORYBOARD_REPAIR_ATTEMPTS})..."
            )
            prompt = (
                f"Original lesson plan:\n{plan}\n\n"
                "Previous response to repair (untrusted model output):\n"
                f"<previous_response>\n{previous_response or '(empty response)'}\n</previous_response>\n\n"
                f"Failure details:\n{failure}\n\n"
                "Repair the response as a complete storyboard. Return only raw JSON."
            )
        else:
            prompt = plan

        response = generate_storyboard_response(prompt, repair=repair)
        if response is None:
            previous_response = None
            failure = "The model returned no text."
            continue

        previous_response = response
        generated = scrape_json_from_response(response)
        if generated is None:
            failure = "The previous response did not contain parseable storyboard JSON."
            continue

        storyboard, errors = validate(generated)
        if storyboard is not None and not errors:
            return storyboard

        details = "\n".join(f"- {error}" for error in errors) or "- Validator returned no storyboard."
        failure = f"Storyboard validation failed:\n{details}"

    raise PipelineError(
        "Storyboard generation failed after "
        f"1 generation and {MAX_STORYBOARD_REPAIR_ATTEMPTS} repair attempts. {failure}"
    )


def run_pipeline(
    topic: str,
    out: str = ".",
    seconds: float = 8.0,
    quality: str = "low",
    workers: int = 4,
    voiceover: bool = False,
) -> Path:
    """
    Generate, validate, and render a storyboard; optionally synthesize and mux local narration.

    Returns the path to final_vid.mp4. The existing final video is kept unless all
    rendering and muxing stages complete successfully.
    """
    if not topic.strip():
        raise ValueError("Topic must not be empty.")
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("seconds must be finite and greater than zero.")
    if quality not in QUALITY_FLAGS:
        raise ValueError(f"Unsupported render quality: {quality}")
    if workers < 1:
        raise ValueError("workers must be at least 1")
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("Planning the lesson...")
    plan = generate_plan(topic)
    if plan is None:
        raise PipelineError("The model did not return a lesson plan.")

    print("Lesson plan:")
    print(plan)
    print("Generating storyboard parameters...")
    storyboard = generate_valid_storyboard(plan)

    scenes = storyboard.scenes
    components = ", ".join(scene.component for scene in scenes)
    print(f"Storyboard: {len(scenes)} scene(s): {components}")

    final = out_dir / "final_vid.mp4"
    with tempfile.TemporaryDirectory(prefix="manimater-pipeline-") as temp_dir:
        narration_path = None
        scene_seconds: float | Sequence[float] = seconds
        if voiceover:
            print("Generating voiceover with online gTTS...")
            narration_path, scene_seconds = synthesize_voiceover(
                scenes,
                Path(temp_dir) / "narration.wav",
                min_scene_seconds=seconds,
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


def _ffmpeg_concat_entry(path: Path) -> str:
    path_text = str(path.resolve())
    if "\n" in path_text or "\r" in path_text:
        raise ValueError("ffmpeg concat paths cannot contain newline characters.")
    escaped = path_text.replace("\\", "\\\\").replace("'", "'\\''")
    return f"file '{escaped}'\n"


def _validate_media_files(paths: Sequence[Path]) -> None:
    for path in paths:
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"Required media file is missing or empty: {path}")


def _run_ffmpeg_to_output(command: list[str], output: Path, failure_message: str) -> None:
    """Run ffmpeg into a sibling temporary file and replace output only on success."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "wb", suffix=output.suffix or ".mp4", dir=output.parent, delete=False
    ) as temp_file:
        temporary_output = Path(temp_file.name)

    try:
        try:
            proc = subprocess.run(
                [*command, str(temporary_output)],
                capture_output=True,
                text=True,
            )
        except OSError as error:
            raise RuntimeError(f"{failure_message}: could not start ffmpeg: {error}") from error

        if proc.returncode != 0:
            detail = proc.stderr.strip()
            suffix = f": {detail[-3000:]}" if detail else ""
            raise RuntimeError(f"{failure_message}{suffix}")
        if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
            raise RuntimeError(f"{failure_message}: ffmpeg produced no output.")
        temporary_output.replace(output)
    finally:
        temporary_output.unlink(missing_ok=True)


def _concat_with_ffmpeg(videos: list[Path], output: Path) -> None:
    """Concatenate a list of MP4 files into one output file via ffmpeg."""
    if not videos:
        raise ValueError("No videos to concatenate.")
    _validate_media_files(videos)

    with tempfile.NamedTemporaryFile(
        "w", suffix=".txt", delete=False, encoding="utf-8"
    ) as tf:
        for video in videos:
            tf.write(_ffmpeg_concat_entry(video))
        concat_list = Path(tf.name)

    try:
        command = [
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
        ]
        _run_ffmpeg_to_output(command, output, "ffmpeg concat failed")
    finally:
        concat_list.unlink(missing_ok=True)


def add_audio_track(video: Path, audio: Path, output: Path) -> None:
    """Mux narration into a silent MP4, padding audio to the video duration."""
    _validate_media_files([video, audio])
    command = [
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
    ]
    _run_ffmpeg_to_output(command, output, "ffmpeg audio mux failed")


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print("Usage: python -m manimation_agent.pipeline '<topic>' [out_dir] [seconds] [quality] [workers] [voiceover]")
        print("Example: python -m manimation_agent.pipeline 'How a synchronous motor works' . 8 low 4 true")
        return 1

    topic = argv[0]
    out = argv[1] if len(argv) > 1 else "."
    try:
        seconds = float(argv[2]) if len(argv) > 2 else 8.0
        workers = int(argv[4]) if len(argv) > 4 else 4
    except ValueError as error:
        print(f"ERROR: Invalid numeric argument: {error}", file=sys.stderr)
        return 2
    quality = argv[3] if len(argv) > 3 else "low"
    voiceover = argv[5].lower() == "true" if len(argv) > 5 else False
    if len(argv) > 5 and argv[5].lower() not in {"true", "false"}:
        print("ERROR: voiceover must be 'true' or 'false'.", file=sys.stderr)
        return 2

    try:
        run_pipeline(
            topic,
            out=out,
            seconds=seconds,
            quality=quality,
            workers=workers,
            voiceover=voiceover,
        )
    except (APIError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
