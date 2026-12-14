# Gaurimation

Turn a topic into a short animated explainer video using the Manimater component library.

Gaurimation takes a plain-text topic, plans a lesson with an LLM, converts it into a validated
storyboard of existing Manim components, renders the scenes, optionally adds narration, and
muxes everything into `final_vid.mp4`.

## The restructure

This version tackles three problems:

| Problem | Fix |
|---------|-----|
| **Slow inference** | Exact-hash render cache (skip re-renders), concurrent scene rendering, async LLM calls, per-stage model routing |
| **Rate limiting from inference provider** | Per-provider RPM token bucket, exponential backoff, circuit breaker, provider fallback (A → B), disk response cache |
| **Unstructured codebase** | Rendering under `core/`, inference under `llm/`, prompts under `agent/`, pluggable pipeline stages under `pipeline/stages/`, typed `PipelineContext` shared across stages |

## Repository layout

```
Gaurimation/
├── app.py                      # Streamlit UI (thin layer over the pipeline)
├── catalog.json                # Generated component catalog
├── config.py                   # Legacy LLM provider config (kept for compat)
├── pyproject.toml
├── requirements.txt
├── .env / .env.example         # LLM provider keys (API_KEY_A/B, BASE_URL_A/B, MODEL_A/B)
├── compose.yaml / Dockerfile
├── agent/                      # Agentic workflow: prompts (swap-able / versionable)
│   ├── __init__.py
│   └── prompts.py              # PLAN_PROMPT, SYSTEM_PROMPT, STORYBOARD_REPAIR_PROMPT
├── config/                     # Centralised, typed settings + LLM provider loading
│   ├── __init__.py
│   ├── settings.py             # Render quality, workers, cache, rate limits, circuit breaker
│   └── llm.py                  # LLMProvider dataclass + get_llm_providers()
├── core/                       # Rendering service (Manim wrapper) — separate dir
│   ├── __init__.py
│   ├── cache.py                # Render cache keyed by exact (component, params, seconds, quality) hash
│   ├── ffmpeg.py               # concat_with_ffmpeg, add_audio_track helpers
│   └── render.py               # render_scene / render_scenes (cached + concurrent)
├── llm/                        # Inference layer: asyncio, rate limiting, retries, cache
│   ├── __init__.py
│   ├── client.py               # LLMClient: AsyncOpenAI + backoff + circuit breaker + RPM + cache
│   ├── providers.py            # ProviderPool: healthy-aware rotation A→B with circuit breaker
│   ├── rate_limit.py           # TokenBucket per provider (requests-per-minute)
│   └── cache.py                # ResponseCache: disk cache keyed by SHA-256 of request
├── pipeline/                   # Modular agentic pipeline: pluggable stages
│   ├── __init__.py
│   ├── cli.py                  # python -m pipeline.cli '<topic>' ...
│   ├── context.py              # PipelineContext — shared state across stages
│   ├── errors.py               # PipelineError / StageError
│   ├── orchestrator.py         # run_pipeline() — threads context through stages
│   └── stages/
│       ├── __init__.py
│       ├── planner.py          # topic → lesson plan (LLM)
│       ├── storyboard.py       # plan → validated storyboard (LLM + bounded repair)
│       ├── renderer.py         # scenes → rendered videos (Manim, cached)
│       ├── voiceover.py        # scenes → narration WAV (gTTS)
│       └── muxer.py            # videos [+ narration] → final_vid.mp4 (ffmpeg)
├── manimate/                   # Manim component library (rendering target)
│   ├── components/             # All animation components (general, ml, physics, power, …)
│   ├── preview.py              # Single-component render entry
│   ├── registry.py / storyboard.py / catalog.py / ctx.py / theme.py / …
│   └── viz/                    # Domain-specific viz sub-packages
├── manimation_agent/           # Legacy agent code (kept for compatibility)
├── scripts/                    # Maintenance scripts (community checks, PR policy, …)
├── tests/
│   ├── unit/                   # Fast unit tests (rate limiter, cache, LLM resilience)
│   ├── community/              # Community component tests
│   └── viz/                    # Manim render tests (marked slow)
├── examples/                   # Example storyboard JSON + viz demos
├── media/                      # Rendered output media
└── docs/                       # Third-party notes
```

## Quick start

### 1. Install

```bash
pip install -r requirements.txt
```

Manim also needs system libraries (ffmpeg, Cairo, Pango). LaTeX is only needed for components
that use `MathTex`.

### 2. Configure LLM provider(s)

Copy `.env.example` to `.env` and fill in at least provider A:

```env
API_KEY_A=your-api-key
BASE_URL_A=https://api.openai.com/v1   # or any OpenAI-compatible base URL
MODEL_A=gpt-4o-mini

# Optional fallback provider B (used when A rate-limits or trips its circuit breaker)
API_KEY_B=...
BASE_URL_B=...
MODEL_B=...
```

The client rotates across healthy providers, skips circuit-open ones, throttles each to
`LLM_RPM` requests/minute, and caches repeated prompts to `.cache/llm/`.

### 3. Run

**CLI:**

```bash
python -m pipeline.cli "How a synchronous motor works" . 8 low 4 true
```

Arguments: `<topic> [out_dir] [seconds] [quality] [workers] [voiceover]`

**Streamlit UI:**

```bash
streamlit run app.py
```

The UI keeps the same look and feel — topic input, render settings, generate button, and
download of `final_vid.mp4`.

### 4. Run tests

```bash
# Fast unit tests only (no Manim, no network)
python -m pytest tests/unit -m "not slow"

# Full test suite (includes slow Manim render tests; needs ffmpeg/Cairo/Pango)
python -m pytest
```

## Pipeline stages (pluggable)

The orchestrator runs these stages in order over a shared `PipelineContext`:

1. **`planner`** (`pipeline/stages/planner.py`) — topic → lesson plan via LLM
2. **`storyboard`** (`pipeline/stages/storyboard.py`) → validated storyboard JSON (bounded repair)
3. **`renderer`** (`pipeline/stages/renderer.py`) → rendered scene MP4s (cached, concurrent)
4. **`voiceover`** (`pipeline/stages/voiceover.py`) → narration WAV via gTTS (optional)
5. **`muxer`** (`pipeline/stages/muxer.py`) → `final_vid.mp4` via ffmpeg

To add or swap a stage (e.g. a different TTS, a quality-check gate, captions), edit the stage
list in `pipeline/orchestrator.py` (`DEFAULT_STAGES`) or pass a custom list to `run_pipeline()`.

## Caching

- **Render cache** (`core/cache.py`): keyed by exact hash of `(component, params, seconds, quality)`.
  Stored in `.cache/renders/<hash>.mp4`. Identical scenes render from cache with zero Manim cost.
- **LLM response cache** (`llm/cache.py`): keyed by SHA-256 of `(provider, model, system, user)`.
  Stored in `.cache/llm/<hash>.json`. Repeated identical prompts cost zero API calls.

## Environment variables

| Variable | Purpose | Default |
|----------|---------|---------|
| `API_KEY_A/B`, `BASE_URL_A/B`, `MODEL_A/B` | LLM provider credentials | — |
| `RENDER_QUALITY` | low / medium / high | `low` |
| `RENDER_WORKERS` | parallel scene renders | `4` |
| `RENDER_SECONDS` | seconds per scene | `8.0` |
| `RENDER_CACHE_ENABLED` | render cache on/off | `1` |
| `LLM_TIMEOUT_SECONDS` | per-call timeout | `90.0` |
| `LLM_MAX_RETRIES` | retry attempts | `3` |
| `LLM_RPM` | requests per minute per provider | `60` |
| `LLM_CACHE_ENABLED` | LLM response cache on/off | `1` |
| `MAX_STORYBOARD_REPAIR_ATTEMPTS` | storyboard repair retries | `2` |
| `VOICEOVER_ENABLED` | gTTS narration on/off | `1` |

## Legacy compatibility

`manimation_agent/`, root `config.py`, root `pipeline.py`, and `gen.py` are kept for
backward compatibility. The canonical code lives in `agent/`, `config/`, `llm/`,
`pipeline/`, and `core/`. Remove the legacy files once you've validated the new path
end-to-end.

## Contributing

1. Add new components under `manimate/components/` and register them in the registry.
2. Add pipeline stages under `pipeline/stages/` and wire them into the orchestrator.
3. Add unit tests under `tests/unit/` (no Manim, no network).
4. Run `python -m pytest tests/unit -m "not slow"` before opening a PR.