"""Local Kokoro-82M narration generation for storyboard scenes."""
from __future__ import annotations

import hashlib
import math
import os
import subprocess
from functools import lru_cache
from pathlib import Path
from collections.abc import Callable, Sequence
from tempfile import TemporaryDirectory
from typing import Any
from urllib.request import Request, urlopen

import imageio_ffmpeg
import numpy as np

from manimate.storyboard import Scene, spoken_text

MODEL_FILES = (
    (
        "kokoro-v1.0.int8.onnx",
        "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.int8.onnx",
        114_119_327,
        "ae315a79b623f244700e4afb9246c46a26066782e049ba174bf3ba433970ee9c",
    ),
    (
        "voices-v1.0.bin",
        "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin",
        28_214_398,
        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
    ),
)
AVAILABLE_VOICES = {
    "af_heart": "Heart (US female)",
    "af_sarah": "Sarah (US female)",
    "am_adam": "Adam (US male)",
    "am_michael": "Michael (US male)",
}
DOWNLOAD_CHUNK_SIZE = 1024 * 1024
PAUSE_AFTER_SCENE_S = 0.5
ProgressCallback = Callable[[str, float], None]


def default_model_dir() -> Path:
    configured = os.environ.get("MANIMATER_TTS_MODEL_DIR")
    return Path(configured).expanduser() if configured else Path.home() / ".cache" / "manimater" / "kokoro"


def download_model_files(
    model_dir: Path | None = None,
    on_progress: ProgressCallback | None = None,
) -> tuple[Path, Path]:
    """Download and checksum the small, quantized Kokoro model and its voice pack."""
    directory = model_dir or default_model_dir()
    directory.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    total_bytes = sum(item[2] for item in MODEL_FILES)
    finished_bytes = 0

    for filename, url, expected_size, expected_hash in MODEL_FILES:
        target = directory / filename
        if _is_valid_model_file(target, expected_size, expected_hash):
            paths.append(target)
            finished_bytes += expected_size
            continue

        partial = target.with_name(target.name + ".part")
        digest = hashlib.sha256()
        downloaded = 0
        request = Request(url, headers={"User-Agent": "Manimater local TTS"})
        try:
            with urlopen(request, timeout=60) as response, partial.open("wb") as file:
                while chunk := response.read(DOWNLOAD_CHUNK_SIZE):
                    file.write(chunk)
                    digest.update(chunk)
                    downloaded += len(chunk)
                    if on_progress and downloaded % (4 * DOWNLOAD_CHUNK_SIZE) < len(chunk):
                        fraction = (finished_bytes + downloaded) / total_bytes
                        on_progress(f"Downloading {filename} ({downloaded // (1024 * 1024)} MB)", fraction)

            if downloaded != expected_size or digest.hexdigest() != expected_hash:
                raise RuntimeError(f"Downloaded TTS model file failed integrity validation: {filename}")
            partial.replace(target)
        finally:
            partial.unlink(missing_ok=True)

        paths.append(target)
        finished_bytes += expected_size
        if on_progress:
            on_progress(f"Downloaded {filename}", finished_bytes / total_bytes)

    return paths[0], paths[1]


def _is_valid_model_file(path: Path, expected_size: int, expected_hash: str) -> bool:
    if not path.is_file() or path.stat().st_size != expected_size:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(DOWNLOAD_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest() == expected_hash


@lru_cache(maxsize=1)
def _load_kokoro(model_path: str, voices_path: str) -> Any:
    try:
        from kokoro_onnx import Kokoro
    except ImportError as error:
        raise RuntimeError(
            "Local narration needs Kokoro. Install dependencies with "
            "`pip install -r requirements.txt`."
        ) from error
    return Kokoro(model_path, voices_path)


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
    voice: str = "af_heart",
    model_dir: Path | None = None,
    on_progress: ProgressCallback | None = None,
) -> tuple[Path, list[float]]:
    """Create narration with Kokoro, falling back to online gTTS if local TTS fails."""
    if not math.isfinite(min_scene_seconds) or min_scene_seconds <= 0:
        raise ValueError("min_scene_seconds must be finite and greater than zero")
    if voice not in AVAILABLE_VOICES:
        raise ValueError(f"Unsupported Kokoro voice: {voice}")

    narration = [spoken_text(scene) for scene in scenes]
    for index, text in enumerate(narration, start=1):
        if not text:
            raise ValueError(f"Scene {index} has no narration for the voiceover.")
    if not scenes:
        raise ValueError("Cannot create narration for an empty storyboard.")

    try:
        return _synthesize_kokoro_voiceover(
            scenes,
            narration,
            output_path,
            min_scene_seconds,
            voice,
            model_dir,
            on_progress,
        )
    except Exception as local_error:
        if on_progress:
            on_progress(
                f"Kokoro failed ({local_error}); switching to online gTTS fallback.",
                0.0,
            )
        try:
            return _synthesize_gtts_voiceover(
                narration,
                output_path,
                min_scene_seconds,
                on_progress,
            )
        except Exception as fallback_error:
            raise RuntimeError(
                "Local Kokoro narration failed and the online gTTS fallback also failed. "
                f"Kokoro error: {local_error}. gTTS error: {fallback_error}"
            ) from fallback_error


def _synthesize_kokoro_voiceover(
    scenes: Sequence[Scene],
    narration: list[str],
    output_path: Path,
    min_scene_seconds: float,
    voice: str,
    model_dir: Path | None,
    on_progress: ProgressCallback | None,
) -> tuple[Path, list[float]]:
    model_path, voices_path = download_model_files(model_dir, on_progress)
    kokoro = _load_kokoro(str(model_path), str(voices_path))
    audio_chunks: list[np.ndarray] = []
    scene_seconds: list[float] = []
    sample_rate: int | None = None

    for index, text in enumerate(narration, start=1):
        samples, current_sample_rate = kokoro.create(
            text,
            voice=voice,
            speed=1.0,
            lang="en-us",
        )
        samples = np.asarray(samples, dtype=np.float32)
        if samples.ndim != 1 or samples.size == 0:
            raise RuntimeError(f"Kokoro returned invalid audio for scene {index}.")
        if current_sample_rate <= 0:
            raise RuntimeError("Kokoro returned an invalid audio sample rate.")
        if sample_rate is not None and current_sample_rate != sample_rate:
            raise RuntimeError("Kokoro returned inconsistent sample rates between scenes.")
        sample_rate = current_sample_rate

        duration = samples.size / current_sample_rate + PAUSE_AFTER_SCENE_S
        seconds = max(min_scene_seconds, duration)
        padded_samples = np.zeros(int(np.ceil(seconds * current_sample_rate)), dtype=np.float32)
        padded_samples[: samples.size] = samples
        audio_chunks.append(padded_samples)
        scene_seconds.append(padded_samples.size / current_sample_rate)
        if on_progress:
            on_progress(
                f"Creating narration for scene {index} of {len(scenes)}",
                0.15 + 0.85 * index / len(scenes),
            )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    _write_wav(output_path, np.concatenate(audio_chunks), sample_rate)
    return output_path, scene_seconds


def _load_gtts() -> Any:
    try:
        from gtts import gTTS
    except ImportError as error:
        raise RuntimeError(
            "The online narration fallback needs gTTS. Install it with "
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


def main() -> int:
    model_path, voices_path = download_model_files(
        on_progress=lambda message, fraction: print(f"{fraction:5.1%} {message}")
    )
    print(f"Kokoro model: {model_path}")
    print(f"Voice pack: {voices_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
