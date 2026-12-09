import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from manimation_agent import pipeline


def test_parallel_scene_renders_are_unique_and_return_in_storyboard_order(monkeypatch, tmp_path):
    def fake_render(scene, index, seconds, quality, out_dir):
        time.sleep((4 - index) * 0.01)
        video = out_dir / f"scene_{index:02d}" / f"{scene.component}.mp4"
        video.parent.mkdir(parents=True, exist_ok=True)
        video.write_bytes(b"video")
        return video

    monkeypatch.setattr(pipeline, "_render_one", fake_render)
    scenes = [SimpleNamespace(component="callout") for _ in range(3)]

    videos = pipeline.render_scenes(scenes, 8, "low", tmp_path, workers=3)

    assert videos == [
        tmp_path / "scene_01" / "callout.mp4",
        tmp_path / "scene_02" / "callout.mp4",
        tmp_path / "scene_03" / "callout.mp4",
    ]


def test_parallel_scene_renders_accept_per_scene_durations(monkeypatch, tmp_path):
    durations = []

    def fake_render(scene, index, seconds, quality, out_dir):
        durations.append((index, seconds))
        video = out_dir / f"scene_{index:02d}" / f"{scene.component}.mp4"
        video.parent.mkdir(parents=True, exist_ok=True)
        video.write_bytes(b"video")
        return video

    monkeypatch.setattr(pipeline, "_render_one", fake_render)
    scenes = [SimpleNamespace(component=f"scene_{index}") for index in range(3)]

    pipeline.render_scenes(scenes, [4.0, 7.5, 6.0], "low", tmp_path, workers=1)

    assert durations == [(1, 4.0), (2, 7.5), (3, 6.0)]


def test_agent_pipeline_generates_voice_before_rendering(monkeypatch, tmp_path):
    events = []
    scene = SimpleNamespace(component="compare_two", params={})
    storyboard = SimpleNamespace(scenes=[scene])
    monkeypatch.setattr(pipeline, "generate_plan", lambda topic: events.append(("plan", topic)) or "Lesson plan")
    monkeypatch.setattr(
        pipeline,
        "generate_storyboard_response",
        lambda prompt, repair=False: events.append(("storyboard", prompt, repair))
        or '{"title":"Lesson plan"}',
    )
    monkeypatch.setattr(pipeline, "validate", lambda raw: (storyboard, []))

    def fake_synthesize(scenes, output_path, min_scene_seconds, on_progress):
        events.append(("voiceover", True))
        return output_path, [12.0]

    def fake_render(scenes, seconds, quality, out_dir, workers, on_complete):
        events.append(("render", seconds))
        return [tmp_path / "scene.mp4"]

    def fake_concat(videos, output):
        events.append(("concat", output.name))

    def fake_mux(video, audio, output):
        events.append(("mux", output.name))

    monkeypatch.setattr(pipeline, "synthesize_voiceover", fake_synthesize)
    monkeypatch.setattr(pipeline, "render_scenes", fake_render)
    monkeypatch.setattr(pipeline, "_concat_with_ffmpeg", fake_concat)
    monkeypatch.setattr(pipeline, "add_audio_track", fake_mux)

    result = pipeline.run_pipeline(
        "parallelogram theorem", out=str(tmp_path / "out"), voiceover=True
    )

    assert result == tmp_path / "out" / "final_vid.mp4"
    assert events[:2] == [
        ("plan", "parallelogram theorem"),
        ("storyboard", "Lesson plan", False),
    ]
    assert events[2] == ("voiceover", True)
    assert events[3] == ("render", [12.0])
    assert events[4][0] == "concat"
    assert events[5] == ("mux", "final_vid.mp4")


def test_pipeline_defaults_final_video_to_working_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pipeline, "generate_plan", lambda topic: "Lesson plan")
    monkeypatch.setattr(
        pipeline,
        "generate_storyboard_response",
        lambda prompt, repair=False: '{"title":"Lesson plan"}',
    )
    storyboard = SimpleNamespace(
        scenes=[SimpleNamespace(component="callout", params={})]
    )
    monkeypatch.setattr(pipeline, "validate", lambda raw: (storyboard, []))
    monkeypatch.setattr(pipeline, "render_scenes", lambda *args, **kwargs: [tmp_path / "scene.mp4"])
    monkeypatch.setattr(pipeline, "_concat_with_ffmpeg", lambda videos, output: None)

    result = pipeline.run_pipeline("topic")

    assert result == Path("final_vid.mp4")


def test_storyboard_generation_retries_with_validation_feedback(monkeypatch):
    requests = []
    storyboard = SimpleNamespace(scenes=[SimpleNamespace(component="callout")])
    responses = iter(['{"title":"broken"}', '{"title":"corrected"}'])

    def fake_generate(prompt, repair=False):
        requests.append((prompt, repair))
        return next(responses)

    monkeypatch.setattr(pipeline, "generate_storyboard_response", fake_generate)
    monkeypatch.setattr(
        pipeline,
        "validate",
        lambda value: (None, ["Unknown component: broken"])
        if value["title"] == "broken"
        else (storyboard, []),
    )

    assert pipeline.generate_valid_storyboard("lesson plan") is storyboard
    assert len(requests) == 2
    assert requests[0] == ("lesson plan", False)
    assert requests[1][1] is True
    assert '{"title":"broken"}' in requests[1][0]
    assert "Unknown component: broken" in requests[1][0]


def test_storyboard_generation_retries_unparseable_response(monkeypatch):
    requests = []
    storyboard = SimpleNamespace(scenes=[SimpleNamespace(component="callout")])
    responses = iter(["{broken", '{"title":"valid"}'])
    monkeypatch.setattr(
        pipeline,
        "generate_storyboard_response",
        lambda prompt, repair=False: requests.append((prompt, repair)) or next(responses),
    )
    monkeypatch.setattr(pipeline, "validate", lambda value: (storyboard, []))

    assert pipeline.generate_valid_storyboard("lesson plan") is storyboard
    assert requests[1][1] is True
    assert "{broken" in requests[1][0]
    assert "parseable storyboard JSON" in requests[1][0]


def test_storyboard_repair_attempts_are_bounded(monkeypatch):
    requests = []
    monkeypatch.setattr(
        pipeline,
        "generate_storyboard_response",
        lambda prompt, repair=False: requests.append((prompt, repair)) or "{broken",
    )

    with pytest.raises(pipeline.PipelineError, match="2 repair attempts"):
        pipeline.generate_valid_storyboard("lesson plan")

    assert len(requests) == 1 + pipeline.MAX_STORYBOARD_REPAIR_ATTEMPTS
    assert [repair for _, repair in requests] == [False, True, True]


def test_render_scenes_rejects_nonfinite_or_nonpositive_durations(tmp_path):
    scene = SimpleNamespace(component="callout")

    for duration in (float("nan"), float("inf"), 0):
        with pytest.raises(ValueError, match="finite, positive"):
            pipeline.render_scenes([scene], duration, "low", tmp_path)


def test_run_pipeline_rejects_invalid_duration_before_generation(monkeypatch):
    monkeypatch.setattr(
        pipeline,
        "generate_plan",
        lambda topic: pytest.fail("Generation must not start for invalid settings."),
    )

    with pytest.raises(ValueError, match="finite"):
        pipeline.run_pipeline("topic", seconds=float("nan"))


def test_concat_escapes_apostrophes_in_input_paths(monkeypatch, tmp_path):
    video = tmp_path / "teacher's demo.mp4"
    video.write_bytes(b"video")
    output = tmp_path / "final.mp4"
    concat_files = []

    def fake_run(command, capture_output, text):
        concat_list = Path(command[command.index("-i") + 1])
        concat_files.append(concat_list)
        assert "'\\''" in concat_list.read_text(encoding="utf-8")
        Path(command[-1]).write_bytes(b"joined video")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(pipeline.subprocess, "run", fake_run)
    pipeline._concat_with_ffmpeg([video], output)

    assert output.read_bytes() == b"joined video"
    assert not concat_files[0].exists()


def test_ffmpeg_failure_preserves_existing_output(monkeypatch, tmp_path):
    video = tmp_path / "silent.mp4"
    audio = tmp_path / "voice.wav"
    output = tmp_path / "final.mp4"
    video.write_bytes(b"video")
    audio.write_bytes(b"audio")
    output.write_bytes(b"previous final")

    monkeypatch.setattr(
        pipeline.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=1, stderr="intentional failure"),
    )

    with pytest.raises(RuntimeError, match="intentional failure"):
        pipeline.add_audio_track(video, audio, output)

    assert output.read_bytes() == b"previous final"
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "final.mp4",
        "silent.mp4",
        "voice.wav",
    ]


def test_ffmpeg_success_atomically_replaces_output(monkeypatch, tmp_path):
    video = tmp_path / "silent.mp4"
    audio = tmp_path / "voice.wav"
    output = tmp_path / "final.mp4"
    video.write_bytes(b"video")
    audio.write_bytes(b"audio")
    output.write_bytes(b"previous final")
    output_arguments = []

    def fake_run(command, capture_output, text):
        output_arguments.append(command[-1])
        Path(command[-1]).write_bytes(b"new final")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(pipeline.subprocess, "run", fake_run)
    pipeline.add_audio_track(video, audio, output)

    assert output.read_bytes() == b"new final"
    assert output_arguments[0] != str(output)
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "final.mp4",
        "silent.mp4",
        "voice.wav",
    ]


def test_pipeline_reports_planning_failure_without_exiting(monkeypatch):
    monkeypatch.setattr(pipeline, "generate_plan", lambda topic: None)

    with pytest.raises(pipeline.PipelineError, match="lesson plan"):
        pipeline.run_pipeline("topic")
