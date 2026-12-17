"""Streamlit interface for generating and rendering an explainer video."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import streamlit as st

from pipeline.key_word_handaler import handle_keywords
from pipeline.orchestrator import run_pipeline


def run_pipeline_sync(topic: str, **kwargs):
    """Blocking wrapper so the Streamlit app can call the async orchestrator."""
    return asyncio.run(run_pipeline(topic, **kwargs))


st.set_page_config(page_title="Gaurimation", page_icon="logo.png", layout="wide")
st.title("Gaurimation")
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

        key_words = [
            "Projection", "Limit", "Between", "Slope",
            "Equal", "Half", "**",
            "Circle", "Square", "Rectangle", "Triangle", "Parallelogram",
        ]
        keyword_handaling = False
        for word in topic.split():
            if word in key_words:
                key_words = word
                keyword_handaling = True
                break
        if keyword_handaling:
            with st.status("Generating your explainer...", expanded=True) as status:
                st.write("Writing storyboard")
                path, json_data = handle_keywords(word)
                storyboard_data = json.loads(json_data)
                video_title = storyboard_data.get("title", word)

                with st.expander("View generated storyboard"):
                    st.json(storyboard_data)
                st.write("Rendering video")
                video_path = path

        else:
            with st.status("Generating your explainer...", expanded=True) as status:
                st.write("Planning the lesson...")

                def on_complete(index: int, video: Path) -> None:
                    st.write(f"  [{index}] -> {video.name}")

                ctx = run_pipeline_sync(
                    topic.strip(),
                    out=".",
                    seconds=float(seconds),
                    quality=quality,
                    workers=workers,
                    voiceover=voiceover,
                )

                if ctx.plan:
                    st.write("Lesson plan:")
                    st.write(ctx.plan)

                if ctx.storyboard is not None:
                    st.write(f"Validated {len(ctx.storyboard.scenes)} scene(s).")
                    with st.expander("View generated storyboard"):
                        st.json(ctx.storyboard.model_dump())

            video_title = getattr(ctx.storyboard, "title", "Your explainer")
            video_path = ctx.final_video

        if video_path is not None and video_path.is_file():
            video_bytes = video_path.read_bytes()
            st.subheader(video_title)
            st.video(video_bytes)
            st.download_button(
                "Download video",
                data=video_bytes,
                file_name="final_vid.mp4",
                mime="video/mp4",
            )
        status.update(label="Your explainer is ready.", state="complete", expanded=False)
    except Exception as error:  # noqa: BLE001
        st.error(f"Video generation failed: {error}")
