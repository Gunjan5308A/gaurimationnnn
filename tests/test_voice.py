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
