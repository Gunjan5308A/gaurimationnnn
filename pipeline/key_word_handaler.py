import json
from pathlib import Path

from core.ffmpeg import concat_with_ffmpeg
from core.render import render_scenes
from manimate.storyboard import validate

STORYBOARDS = {
    "Projection": Path("examples/projection.json"),
    "Limit": Path("examples/limit.json"),
    "Between": Path("examples/between.json"),
    "Slope": Path("examples/slope.json"),

    # Math templates: theorem, half-area, the square of a sum, then one per shape
    "Equal": Path("examples/equal.json"),
    "Half": Path("examples/half.json"),
    "**": Path("examples/power_squared.json"),
    "Circle": Path("examples/circle.json"),
    "Square": Path("examples/square.json"),
    "Rectangle": Path("examples/rectangle.json"),
    "Triangle": Path("examples/triangle.json"),
    "Parallelogram": Path("examples/parallelogram.json"),
}

def handle_keywords(keyword: str) -> tuple[Path, str]:
    storyboard_path = STORYBOARDS.get(keyword)
    if storyboard_path is None:
        raise ValueError(f"No storyboard configured for keyword: {keyword}")

    raw = json.loads(storyboard_path.read_text(encoding="utf-8"))
    storyboard, errors = validate(raw)
    if errors or storyboard is None:
        raise ValueError("Invalid storyboard:\n" + "\n".join(errors))

    out_dir = Path("renders") / keyword.lower()
    videos = render_scenes(
        scenes=storyboard.scenes,
        seconds=8,
        quality="low",
        out_dir=out_dir / "scenes",
        workers=4,
    )


    final_video = out_dir / "final_vid.mp4"
    concat_with_ffmpeg(videos, final_video)
    return final_video, json.dumps(storyboard.model_dump(), indent=2, ensure_ascii=False)