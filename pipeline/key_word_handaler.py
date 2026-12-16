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