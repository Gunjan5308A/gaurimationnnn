"""Rough demo: render a storyboard JSON to a video.

Writes a sample storyboard to examples/rough_demo.json, validates it,
renders each scene, and concatenates into examples/final_vid.mp4.

Usage:
    uv run python rough.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import imageio_ffmpeg

from manimate.preview import render
from manimate.storyboard import validate

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

EXAMPLES_DIR = Path("examples")
STORYBOARD_PATH = EXAMPLES_DIR / "rough_demo.json"
FINAL_VIDEO = EXAMPLES_DIR / "final_vid.mp4"

STORYBOARD = {
    "title": "Rough demo: power basics",
    "scenes": [
        {
            "component": "title_card",
            "params": {"title": "Power Basics", "subtitle": "A quick Manim demo"},
            "narration": "Welcome to a quick look at power basics.",
        },
        {
            "component": "transformer",
            "params": {"turns_ratio": 0.5, "primary_volts": 11000, "title": "Step-down transformer"},
            "narration": "A transformer steps voltage down by the turns ratio.",
        },
        {
            "component": "power_triangle",
            "params": {"real_power_kw": 4, "power_factor": 0.8, "lagging": True, "title": "Power triangle"},
            "narration": "Real and reactive power combine into apparent power.",
        },
        {
            "component": "callout",
            "params": {"text": "Power basics in motion.", "kind": "takeaway"},
            "narration": "That is power basics in a nutshell.",
        },
    ],
}


def main() -> int:
    EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Write the storyboard JSON under examples/.
    STORYBOARD_PATH.write_text(json.dumps(STORYBOARD, indent=2), encoding="utf-8")
    print(f"Wrote storyboard -> {STORYBOARD_PATH}")

    # 2. Validate against the component registry.
    sb, errors = validate(STORYBOARD)
    if errors:
        print("Validation failed:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"Valid storyboard: {len(sb.scenes)} scene(s)")

    # 3. Render each scene into examples/.
    rendered: list[Path] = []
    for i, scene in enumerate(sb.scenes, start=1):
        print(f"[{i}/{len(sb.scenes)}] Rendering {scene.component} ...")
        video = render(
            name=scene.component,
            params=scene.params,
            seconds=6.0,
            quality="low",
            out=EXAMPLES_DIR,
        )
        rendered.append(video)
        print(f"      -> {video}")

    # 4. Concatenate into final_vid.mp4 via ffmpeg.
    _concat(rendered, FINAL_VIDEO)
    print(f"\nDone. Final video: {FINAL_VIDEO}")
    return 0


def _concat(videos: list[Path], output: Path) -> None:
    if not videos:
        print("No videos to concatenate.")
        return
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
        for v in videos:
            tf.write(f"file '{v.resolve()}'\n")
        list_file = Path(tf.name)
    try:
        cmd = [
            FFMPEG, "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file), "-c", "copy", str(output),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr[-3000:])
            print("ffmpeg concat failed (is ffmpeg installed?). Scene videos are still in examples/.")
        else:
            print(f"Concatenated -> {output}")
    finally:
        list_file.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
