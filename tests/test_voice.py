from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from manimate.storyboard import Scene
from manimation_agent import voice


def test_synthesize_voiceover_uses_narration_and_gtts(monkeypatch, tmp_path):
    scene = Scene(component="title_card", params={"title": "Title"}, narration="Opening.")
    expected = (tmp_path / "narration.wav", [8.0])
    received = []

    def fake_gtts(narration, output_path, min_scene_seconds, on_progress):
        received.append((narration, output_path, min_scene_seconds, on_progress))
        return expected

    monkeypatch.setattr(voice, "_synthesize_gtts_voiceover", fake_gtts)

    assert voice.synthesize_voiceover([scene], expected[0]) == expected
    assert received == [(["Opening."], expected[0], 8.0, None)]


def test_synthesize_voiceover_rejects_missing_narration(monkeypatch, tmp_path):
    monkeypatch.setattr(
        voice,
        "_synthesize_gtts_voiceover",
        lambda *args, **kwargs: pytest.fail("gTTS should not run for empty narration."),
    )
    scene = Scene(component="bullet_points", params={}, narration="")

    with pytest.raises(ValueError, match="no narration"):
        voice.synthesize_voiceover([scene], tmp_path / "narration.wav")


def test_synthesize_voiceover_rejects_invalid_duration_before_gtts(monkeypatch, tmp_path):
    scene = Scene(component="title_card", params={"title": "Title"}, narration="Narration.")
    monkeypatch.setattr(
        voice,
        "_synthesize_gtts_voiceover",
        lambda *args, **kwargs: pytest.fail("Invalid durations must not start gTTS."),
    )

    with pytest.raises(ValueError, match="finite"):
        voice.synthesize_voiceover(
            [scene], tmp_path / "narration.wav", min_scene_seconds=float("nan")
        )


def test_gtts_synthesis_pads_each_scene_and_writes_combined_wav(monkeypatch, tmp_path):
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
