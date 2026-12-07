import time
from pathlib import Path
from types import SimpleNamespace

from manimation_agent import pipeline


def test_parallel_scene_renders_are_unique_and_return_in_storyboard_order(monkeypatch, tmp_path):
    def fake_render(scene, index, seconds, quality, out_dir):
        time.sleep((4 - index) * 0.01)
        return out_dir / f"scene_{index:02d}" / f"{scene.component}.mp4"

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
        return out_dir / f"scene_{index:02d}" / f"{scene.component}.mp4"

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
        "generate_storyboard",
        lambda plan: events.append(("storyboard", plan)) or {"title": plan},
    )
    monkeypatch.setattr(pipeline, "validate", lambda raw: (storyboard, []))

    def fake_synthesize(scenes, output_path, min_scene_seconds, voice, on_progress):
        events.append(("voice", voice))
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

    result = pipeline.run_pipeline("parallelogram theorem", out=str(tmp_path / "out"), voice="af_heart")

    assert result == tmp_path / "out" / "final_vid.mp4"
    assert events[:2] == [
        ("plan", "parallelogram theorem"),
        ("storyboard", "Lesson plan"),
    ]
    assert events[2] == ("voice", "af_heart")
    assert events[3] == ("render", [12.0])
    assert events[4][0] == "concat"
    assert events[5] == ("mux", "final_vid.mp4")


def test_pipeline_defaults_final_video_to_working_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pipeline, "generate_plan", lambda topic: "Lesson plan")
    monkeypatch.setattr(pipeline, "generate_storyboard", lambda plan: {"title": plan})
    monkeypatch.setattr(pipeline, "validate", lambda raw: (SimpleNamespace(scenes=[]), []))
    monkeypatch.setattr(pipeline, "_concat_with_ffmpeg", lambda videos, output: None)

    result = pipeline.run_pipeline("topic")

    assert result == Path("final_vid.mp4")
