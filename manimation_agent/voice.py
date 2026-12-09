"""Online gTTS narration generation for storyboard scenes."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from collections.abc import Callable, Sequence
from tempfile import TemporaryDirectory
from typing import Any

import imageio_ffmpeg
import numpy as np

from manimate.storyboard import Scene, spoken_text

PAUSE_AFTER_SCENE_S = 0.5
ProgressCallback = Callable[[str, float], None]


def _write_wav(path: Path, samples: np.ndarray, sample_rate: int) -> None:
    try:
        import soundfile
    except ImportError as error:
        raise RuntimeError(
            "Saving narration needs SoundFile. Install dependencies with "
            "`pip install -r requirements.txt`."
        ) from error
    soundfile.write(path, samples, sample_rate, subtype="PCM_16")


def synthesize_voiceover(
    scenes: Sequence[Scene],
    output_path: Path,
    min_scene_seconds: float = 8.0,
    on_progress: ProgressCallback | None = None,
) -> tuple[Path, list[float]]:
    """Create narration with the online gTTS service."""
    if not math.isfinite(min_scene_seconds) or min_scene_seconds <= 0:
        raise ValueError("min_scene_seconds must be finite and greater than zero")

    narration = [spoken_text(scene) for scene in scenes]
    for index, text in enumerate(narration, start=1):
        if not text:
            raise ValueError(f"Scene {index} has no narration for the voiceover.")
    if not scenes:
        raise ValueError("Cannot create narration for an empty storyboard.")

    return _synthesize_gtts_voiceover(
        narration,
        output_path,
        min_scene_seconds,
        on_progress,
    )


def _load_gtts() -> Any:
    try:
        from gtts import gTTS
    except ImportError as error:
        raise RuntimeError(
            "Narration needs gTTS. Install it with "
            "`pip install -r requirements.txt`."
        ) from error
    return gTTS


def _synthesize_gtts_voiceover(
    narration: list[str],
    output_path: Path,
    min_scene_seconds: float,
    on_progress: ProgressCallback | None,
) -> tuple[Path, list[float]]:
    """Create one padded WAV using gTTS speech and silence between scenes."""
    gtts = _load_gtts()
    sample_rate = 24_000
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    audio_chunks: list[np.ndarray] = []
    scene_seconds: list[float] = []

    with TemporaryDirectory(prefix="manimater-gtts-") as temp_dir:
        for index, text in enumerate(narration, start=1):
            mp3_path = Path(temp_dir) / f"scene_{index:02d}.mp3"
            gtts(text=text, lang="en").save(str(mp3_path))
            decoded = subprocess.run(
                [
                    ffmpeg,
                    "-v",
                    "error",
                    "-i",
                    str(mp3_path),
                    "-f",
                    "s16le",
                    "-acodec",
                    "pcm_s16le",
                    "-ac",
                    "1",
                    "-ar",
                    str(sample_rate),
                    "pipe:1",
                ],
                check=True,
                capture_output=True,
            )
            samples = np.frombuffer(decoded.stdout, dtype=np.int16).astype(np.float32) / 32768
            if samples.size == 0:
                raise RuntimeError(f"gTTS returned empty audio for scene {index}.")

            duration = samples.size / sample_rate + PAUSE_AFTER_SCENE_S
            seconds = max(min_scene_seconds, duration)
            padded_samples = np.zeros(int(np.ceil(seconds * sample_rate)), dtype=np.float32)
            padded_samples[: samples.size] = samples
            audio_chunks.append(padded_samples)
            scene_seconds.append(padded_samples.size / sample_rate)
            if on_progress:
                on_progress(
                    f"Creating gTTS narration for scene {index} of {len(narration)}",
                    index / len(narration),
                )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    _write_wav(output_path, np.concatenate(audio_chunks), sample_rate)
    return output_path, scene_seconds
