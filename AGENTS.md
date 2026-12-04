# manimater-components — agent instructions

This repo is a Manim component library: components are JSON-driven (a name plus parameters), no animation code. The core
library lives in `manimate/`; agent pipeline code lives in `manimation_agent/`.

## Setup

```bash
uv pip install -e ".[dev]"   # or: pip install -e ".[dev]"
```

Manim needs system packages: ffmpeg, Cairo, Pango (+ LaTeX for equation components). On Ubuntu:
`sudo apt-get install -y ffmpeg libcairo2-dev libpango1.0-dev pkg-config texlive-*`.

For video concatenation in `manimation_agent/pipeline.py` and `rough.py`, ffmpeg must be on PATH. `imageio-ffmpeg` is
installed (provides a bundled binary) but `rough.py` falls back to `ffmpeg` on PATH.

OpenAI-compatible API keys come from `config.py` → `OPENAI_API_KEY` / `MODEL` / `BASE_URL` env vars (loaded via `.env`).
`gen.py` initializes `OpenAI()` at import, so set `OPENAI_API_KEY` before importing `gen`.

## Commands

| Purpose | Command |
|---|---|
| List components | `python -m manimate.preview --list` |
| Render one component | `python -m manimate.preview <name> [--params '{"...": 1}]` |
| Regenerate catalog | `python -m manimate.catalog > catalog.json` |
| Regenerate docs | `python scripts/gen_docs.py` |
| Check community components | `python scripts/check_community.py` |
| Run tests (fast, no renders) | `python -m pytest` (skips `-m slow`) |
| Run slow renders | `python -m pytest -m slow` |
| Compile all Python | `python -m compileall -q manimate scripts tests` |

`manimate-preview` and `manimate-catalog` CLI scripts are also installed by the package.

## Agent pipeline (`manimation_agent/`)

- `gen.py` — `generate(user)` calls the LLM with `SYSTEM_PROMPT`; `scrape_json_from_response()` extracts JSON from the
  response (markdown fences, embedded prose, or raw JSON). `generate_storyboard()` does both.
- `system_prompt.py` — `SYSTEM_PROMPT` includes the full component catalog from `skills/.../references/catalog.md`.
- `pipeline.py` — `run_pipeline(topic)`: generate → scrape → validate (`manimate.storyboard.validate`) → render each scene
  in parallel (`ThreadPoolExecutor`) → ffmpeg concat → `<out>/final_vid.mp4`. CLI: `python pipeline.py '<topic>' [out] [seconds] [quality] [workers]`.
- `rough.py` — root demo: writes `examples/rough_demo.json`, validates, renders 4 scenes, concatenates to
  `examples/final_vid.mp4`.

## Component contribution workflow

- New component → `manimate/components/community/<name>.py` (snake_case, unique), one file each.
- Branch: `component/<name>`. One component per PR. Title: `feat(community): add <name>`.
- Never commit to `main`. `scripts/check_pr_policy.py` enforces this in CI.
- After changing components, **always** run:
  ```bash
  python -m manimate.catalog > catalog.json
  python scripts/gen_docs.py
  python scripts/check_community.py
  ```
  CI fails if `catalog.json` or generated docs are stale (regenerate job runs `git status --porcelain`).
- Max 5 parameters per component, each with description + default/`required=True` + validator. No network/files/subprocess/
  eval/exec/getattr/dunder. Imports limited to `manim`, `numpy`, stdlib, library modules. Use `manimate.theme` colours,
  never hex. `ctx.fit(...)` so nothing leaves the stage.
- Write `tests/community/test_<name>.py` for the plain-Python logic.

## Conventions that differ from defaults

- `pytest` addopts `-m 'not slow'`: slow render tests are skipped unless you pass `-m slow`.
- Components are validated by `manimate.storyboard.validate()`: max 12 scenes, strings ≤300 chars, lists ≤8 items,
  unknown params dropped, required params present, `choices` must match. Never invent component names or parameters.
- CI pins every GitHub Action to a full 40-char SHA (`actionlint` checks this).
- Several files are mirrored with the Manimater app by CI — see `docs/SYNC.md` before moving or renaming them.
- `manim-eng` source/docs/examples must not be used as AI training data (`docs/THIRD_PARTY.md`).
