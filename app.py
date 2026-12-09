"""Streamlit interface for generating and rendering an explainer video."""
from __future__ import annotations

import tempfile
from pathlib import Path

import streamlit as st

from manimation_agent.gen import generate_plan
from manimation_agent.pipeline import (
    PipelineError,
    add_audio_track,
    _concat_with_ffmpeg,
    generate_valid_storyboard,
    render_scenes,
)
from manimation_agent.voice import synthesize_voiceover


st.set_page_config(page_title="Manimater Video Generator", page_icon="🎞️")
st.title("Manimater Video Generator")
st.write("Turn a topic into a short animated explainer using the Manimater component library.")

with st.sidebar:
    st.header("Render settings")
    seconds = st.slider("Seconds per scene", min_value=4, max_value=18, value=8)
    quality = st.selectbox("Quality", options=["low", "medium", "high"], index=0)
    workers = st.slider("Parallel scene renders", min_value=1, max_value=8, value=4)
    voiceover = st.checkbox(
        "Add English voiceover (gTTS)",
        value=True,
        help="Uses Google's online text-to-speech service and requires internet access.",
    )

topic = st.text_area(
    "What would you like to explain?",
    placeholder="How does a synchronous motor work?",
    height=100,
)

if st.button("Generate video", type="primary", disabled=not topic.strip()):
    try:
        with st.status("Planning your explainer...", expanded=True) as status:
            st.write("Planning the lesson...")
            plan = generate_plan(topic.strip())
            if plan is None:
                status.update(label="Could not create a lesson plan.", state="error")
                st.error("The model did not return a lesson plan.")
                st.stop()

            st.write("Lesson plan:")
            st.write(plan)
            st.write("Generating storyboard components and parameters...")
            try:
                storyboard = generate_valid_storyboard(plan)
            except PipelineError as error:
                status.update(label="The generated storyboard needs correction.", state="error")
                st.error(str(error))
                st.stop()

            st.write(f"Validated {len(storyboard.scenes)} scene(s).")
            if voiceover:
                st.write("Preparing narration...")
            with tempfile.TemporaryDirectory(prefix="manimater-") as temp_dir:
                output_dir = Path(temp_dir)
                narration_path = None
                scene_seconds = seconds
                if voiceover:
                    voice_progress = st.progress(0, text="Preparing gTTS narration...")
                    narration_path, scene_seconds = synthesize_voiceover(
                        storyboard.scenes,
                        output_dir / "narration.wav",
                        min_scene_seconds=seconds,
                        on_progress=lambda label, fraction: voice_progress.progress(
                            fraction, text=label
                        ),
                    )
                    st.write("Narration ready. Rendering scenes in parallel...")
                else:
                    st.write("Rendering scenes in parallel...")
                progress = st.progress(0, text="Rendering scenes...")
                completed = [0]

                def report_progress(index: int, video: Path) -> None:
                    completed[0] += 1
                    progress.progress(
                        completed[0] / len(storyboard.scenes),
                        text=f"Rendered scene {index} of {len(storyboard.scenes)}: {video.name}",
                    )

                videos = render_scenes(
                    storyboard.scenes,
                    seconds=scene_seconds,
                    quality=quality,
                    out_dir=output_dir,
                    workers=workers,
                    on_complete=report_progress,
                )
                final_video = Path("final_vid.mp4")
                if narration_path is None:
                    _concat_with_ffmpeg(videos, final_video)
                else:
                    silent_video = output_dir / "silent_video.mp4"
                    _concat_with_ffmpeg(videos, silent_video)
                    add_audio_track(silent_video, narration_path, final_video)
                video_bytes = final_video.read_bytes()

            status.update(label="Your explainer is ready.", state="complete", expanded=False)

        st.subheader(storyboard.title)
        st.video(video_bytes)
        st.download_button(
            "Download video",
            data=video_bytes,
            file_name="final_vid.mp4",
            mime="video/mp4",
        )
        with st.expander("View generated storyboard"):
            st.json(storyboard.model_dump())
    except Exception as error:
        st.error(f"Video generation failed: {error}")
