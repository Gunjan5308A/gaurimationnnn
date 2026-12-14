"""FFmpeg helpers for concatenating and muxing rendered videos."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def _ffmpeg_concat_entry(path: Path) -> str:
    path_text = str(path.resolve())
    if "\n" in path_text or "\r" in path_text:
        raise ValueError("ffmpeg concat paths cannot contain newline characters.")
    escaped = path_text.replace("\\", "\\\\").replace("'", "'\\''")
    return f"file '{escaped}'\n"


def _validate_media_files(paths: list[Path]) -> None:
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
        proc = subprocess.run(
            [*command, str(temporary_output)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            detail = proc.stderr.strip()
            suffix = f": {detail[-3000:]}" if detail else ""
            raise RuntimeError(f"{failure_message}{suffix}")
        if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
            raise RuntimeError(f"{failure_message}: ffmpeg produced no output.")
        temporary_output.replace(output)
    finally:
        temporary_output.unlink(missing_ok=True)


def concat_with_ffmpeg(videos: list[Path], output: Path) -> None:
    """Concatenate a list of MP4 files into one output file via ffmpeg (stream copy)."""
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
