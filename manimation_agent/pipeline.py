"""Pipeline: prompt -> storyboard (N scenes) -> parallel scene render ->
ffmpeg concat -> final_vid.mp4"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import imageio_ffmpeg

from gen import generate_storyboard, scrape_json_from_response
from manimate.preview import render
from manimate.storyboard import validate

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def _render_one(scene, seconds: float, quality: float, out_dir: Path) -> Path:
    """Render a single scene to a numbered MP4 in out_dir."""
    return render(
        name=scene.component,
        params=scene.params,
        seconds=seconds,
        quality=quality,
        out=out_dir,
    )


def run_pipeline(
    topic: str,
    out: str = "previews",
    seconds: float = 8.0,
    quality: str = "low",
    workers: int = 4,
) -> Path:
    """
    Run the full generate -> scrape -> validate -> parallel render -> ffmpeg concat pipeline.

    Returns the path to final_vid.mp4.
    """
    # 1. Generate + scrape storyboard JSON from the LLM response.
    storyboard = generate_storyboard(topic)
    if storyboard is None:
        print("ERROR: No valid JSON could be scraped from the LLM response.")
        sys.exit(1)

    # 2. Validate the storyboard against the component registry.
    sb, errors = validate(storyboard)
    if errors:
        print("ERROR: Storyboard validation failed:")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)

    scenes = sb.scenes
    print(f"Storyboard: {len(scenes)} scene(s)")

    # 3. Render scenes in parallel.
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)

    rendered: list[tuple[int, Path]] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(
                _render_one, scene, seconds, quality, out_dir
            ): i
            for i, scene in enumerate(scenes, start=1)
        }
        for future in as_completed(futures):
            idx = futures[future]
            video = future.result()
            rendered.append((idx, video))
            print(f"  [{idx}/{len(scenes)}] -> {video.name}")

    # Order videos by scene index for correct concat sequence.
    rendered.sort(key=lambda item: item[0])
    videos = [v for _, v in rendered]

    # 4. Concatenate all scene videos into final_vid.mp4 using ffmpeg.
    final = out_dir / "final_vid.mp4"
    _concat_with_ffmpeg(videos, final)

    print(f"\nPipeline complete. Final video: {final}")
    return final


def _concat_with_ffmpeg(videos: list[Path], output: Path) -> None:
    """Concatenate a list of MP4 files into one output file via ffmpeg."""
    if not videos:
        raise SystemExit("No videos to concatenate.")

    with tempfile.NamedTemporaryFile(
        "w", suffix=".txt", delete=False, encoding="utf-8"
    ) as tf:
        for v in videos:
            # ffmpeg concat demuxer needs escaped paths, one per line.
            tf.write(f"file '{v.resolve()}'\n")
        concat_list = Path(tf.name)

    try:
        cmd = [
            FFMPEG,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c",
            "copy",
            str(output),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr[-3000:])
            raise SystemExit(f"ffmpeg concat failed: {output}")
    finally:
        concat_list.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print("Usage: python pipeline.py '<topic>' [out_dir] [seconds] [quality] [workers]")
        print("Example: python pipeline.py 'How a synchronous motor works' previews 8 low 4")
        return 1

    topic = argv[0]
    out = argv[1] if len(argv) > 1 else "previews"
    seconds = float(argv[2]) if len(argv) > 2 else 8.0
    quality = argv[3] if len(argv) > 3 else "low"
    workers = int(argv[4]) if len(argv) > 4 else 4

    run_pipeline(topic, out=out, seconds=seconds, quality=quality, workers=workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
