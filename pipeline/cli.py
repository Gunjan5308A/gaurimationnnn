"""Command-line entry: python -m pipeline.cli '<topic>' [out] [seconds] [quality] [workers] [voiceover]"""

from __future__ import annotations

import asyncio
import sys

from pipeline.orchestrator import run_pipeline


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print("Usage: python -m pipeline.cli '<topic>' [out_dir] [seconds] [quality] [workers] [voiceover]")
        print("Example: python -m pipeline.cli 'How a synchronous motor works' . 8 low 4 true")
        return 1

    topic = argv[0]
    out = argv[1] if len(argv) > 1 else "."
    try:
        seconds = float(argv[2]) if len(argv) > 2 else 8.0
        workers = int(argv[4]) if len(argv) > 4 else 4
    except ValueError as error:
        print(f"ERROR: Invalid numeric argument: {error}", file=sys.stderr)
        return 2
    quality = argv[3] if len(argv) > 3 else "low"
    voiceover = argv[5].lower() == "true" if len(argv) > 5 else False
    if len(argv) > 5 and argv[5].lower() not in {"true", "false"}:
        print("ERROR: voiceover must be 'true' or 'false'.", file=sys.stderr)
        return 2

    try:
        ctx = asyncio.run(
            run_pipeline(
                topic,
                out=out,
                seconds=seconds,
                quality=quality,
                workers=workers,
                voiceover=voiceover,
            )
        )
    except Exception as error:  # noqa: BLE001
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(f"\nPipeline complete. Final video: {ctx.final_video}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
