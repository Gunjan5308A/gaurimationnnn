from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from manimate.storyboard import Scene
from manimation_agent import voice


def test_synthesize_voiceover_pads_audio_and_uses_narration(monkeypatch, tmp_path):
    received_text = []
    saved_audio = {}

    class FakeKokoro:
        def create(self, text, voice, speed, lang):
            received_text.append((text, voice, speed, lang))
            return np.ones(12_000, dtype=np.float32), 24_000

    monkeypatch.setattr(voice, "download_model_files", lambda model_dir, on_progress: (tmp_path / "model", tmp_path / "voices"))
    monkeypatch.setattr(voice, "_load_kokoro", lambda model_path, voices_path: FakeKokoro())
    monkeypatch.setattr(
        voice,
        "_write_wav",
        lambda path, samples, sample_rate: saved_audio.update(
            path=path, samples=samples, sample_rate=sample_rate
        ),
    )

    scene = Scene(component="title_card", params={"title": "Title"}, narration="A narrated opening.")
    audio_path, scene_seconds = voice.synthesize_voiceover(
        [scene],
        tmp_path / "narration.wav",
        min_scene_seconds=1,
        voice="af_heart",
        model_dir=tmp_path,
    )

    assert audio_path == tmp_path / "narration.wav"
    assert scene_seconds == [1.0]
    assert received_text == [("A narrated opening.", "af_heart", 1.0, "en-us")]
    assert saved_audio["sample_rate"] == 24_000
    assert saved_audio["samples"].size == 24_000
    assert np.all(saved_audio["samples"][:12_000] == 1)
    assert np.all(saved_audio["samples"][12_000:] == 0)


def test_synthesize_voiceover_rejects_missing_narration_before_model_download(monkeypatch, tmp_path):
    def fail_download(*args, **kwargs):
        pytest.fail("Model files should not be downloaded for an empty narration.")

    monkeypatch.setattr(voice, "download_model_files", fail_download)
    scene = Scene(component="bullet_points", params={}, narration="")

    with pytest.raises(ValueError, match="no narration"):
        voice.synthesize_voiceover([scene], tmp_path / "narration.wav", model_dir=tmp_path)


def test_synthesize_voiceover_falls_back_to_gtts_when_kokoro_fails(monkeypatch, tmp_path):
    scene = Scene(component="title_card", params={"title": "Title"}, narration="Narration.")
    progress = []
    expected = (tmp_path / "narration.wav", [8.0])

    def fail_kokoro(*args, **kwargs):
        raise RuntimeError("model download failed")

    def fake_gtts(narration, output_path, min_scene_seconds, on_progress):
        assert narration == ["Narration."]
        assert output_path == expected[0]
        assert min_scene_seconds == 8
        return expected

    monkeypatch.setattr(voice, "_synthesize_kokoro_voiceover", fail_kokoro)
    monkeypatch.setattr(voice, "_synthesize_gtts_voiceover", fake_gtts)

    assert voice.synthesize_voiceover(
        [scene],
        expected[0],
        on_progress=lambda label, fraction: progress.append((label, fraction)),
    ) == expected
    assert "switching to online gTTS fallback" in progress[0][0]


def test_synthesize_voiceover_surfaces_both_backend_failures(monkeypatch, tmp_path):
    scene = Scene(component="title_card", params={"title": "Title"}, narration="Narration.")

    def fail_kokoro(*args, **kwargs):
        raise RuntimeError("Kokoro failed")

    def fail_gtts(*args, **kwargs):
        raise RuntimeError("network unavailable")

    monkeypatch.setattr(voice, "_synthesize_kokoro_voiceover", fail_kokoro)
    monkeypatch.setattr(voice, "_synthesize_gtts_voiceover", fail_gtts)

    with pytest.raises(RuntimeError, match="Kokoro failed.*network unavailable"):
        voice.synthesize_voiceover([scene], tmp_path / "narration.wav")


def test_synthesize_voiceover_rejects_nonfinite_duration_before_fallback(monkeypatch, tmp_path):
    scene = Scene(component="title_card", params={"title": "Title"}, narration="Narration.")
    monkeypatch.setattr(
        voice,
        "_synthesize_kokoro_voiceover",
        lambda *args, **kwargs: pytest.fail("Invalid durations must not start Kokoro."),
    )
    monkeypatch.setattr(
        voice,
        "_synthesize_gtts_voiceover",
        lambda *args, **kwargs: pytest.fail("Invalid durations must not start gTTS."),
    )

    with pytest.raises(ValueError, match="finite"):
        voice.synthesize_voiceover(
            [scene], tmp_path / "narration.wav", min_scene_seconds=float("nan")
        )


def test_gtts_fallback_pads_each_scene_and_writes_combined_wav(monkeypatch, tmp_path):
    calls = []
    saved_audio = {}

    class FakeGTTS:
        def __init__(self, text, lang):
            calls.append((text, lang))

        def save(self, path):
            Path(path).write_bytes(b"mp3")

    monkeypatch.setattr(voice, "_load_gtts", lambda: FakeGTTS)
    monkeypatch.setattr(voice.imageio_ffmpeg, "get_ffmpeg_exe", lambda: "ffmpeg")
    monkeypatch.setattr(
        voice.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            stdout=np.ones(24_000, dtype=np.int16).tobytes()
        ),
    )
    monkeypatch.setattr(
        voice,
        "_write_wav",
        lambda path, samples, sample_rate: saved_audio.update(
            path=path, samples=samples, sample_rate=sample_rate
        ),
    )

    output, scene_seconds = voice._synthesize_gtts_voiceover(
        ["First scene.", "Second scene."],
        tmp_path / "narration.wav",
        min_scene_seconds=2,
        on_progress=None,
    )

    assert output == tmp_path / "narration.wav"
    assert calls == [("First scene.", "en"), ("Second scene.", "en")]
    assert scene_seconds == [2.0, 2.0]
    assert saved_audio["sample_rate"] == 24_000
    assert saved_audio["samples"].size == 96_000
    assert np.all(saved_audio["samples"][:24_000] != 0)
    assert np.all(saved_audio["samples"][24_000:48_000] == 0)
    assert np.all(saved_audio["samples"][48_000:72_000] != 0)
    assert np.all(saved_audio["samples"][72_000:] == 0)
