"""Verify which community Manim plugins are installed by rendering test scenes.

Usage:
    python scripts/verify_plugins.py

Renders a short storyboard for each plugin-backed component and reports:
  ✅ plugin installed & render OK
  ⚠️  plugin missing -> fallback callout rendered instead
  ❌ render failed

Output videos land in ./plugin_verify/ and a summary is printed at the end.
"""

from __future__ import annotations

import importlib
import json
import shutil
import sys
from pathlib import Path

# Ensure the repo root (where manimate/ lives) is importable.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from manimate.catalog import build_catalog
from manimate.components import load_all
from manimate.preview import render as _render
from pipeline.context import PipelineContext
from pipeline.errors import StageError
from pipeline.stages.renderer import RendererStage
from pipeline.stages.storyboard import StoryboardStage
from pipeline.stages.planner import PlannerStage
from llm.client import LLMClient
from agent.prompts import PLAN_PROMPT, SYSTEM_PROMPT

# ---------------------------------------------------------------------------
# Plugin -> component mapping (component name -> (pip package, import module))
# ---------------------------------------------------------------------------
PLUGIN_TESTS = {
    "molecule_structure": ("manim-chemistry", "manim_chemistry"),
    "neural_network": ("manim-ml", "manim_ml"),
    # manim-extensions components would go here if any exist in the registry
}

OUT_DIR = Path("./plugin_verify")


def check_plugins() -> dict[str, bool]:
    """Return {plugin_name: installed?} for every community plugin."""
    results: dict[str, bool] = {}
    for comp_name, (pip_name, module_name) in PLUGIN_TESTS.items():
        try:
            importlib.import_module(module_name)
            results[comp_name] = True
        except Exception:
            results[comp_name] = False
    return results


def build_storyboard_for_component(component: str, params: dict) -> dict:
    """Build a minimal storyboard JSON for a single component."""
    return {
        "title": f"Plugin test: {component}",
        "scenes": [
            {
                "component": "title_card",
                "params": {"title": f"Testing {component}", "subtitle": "Plugin verification"},
                "narration": f"Testing the {component} component.",
            },
            {
                "component": component,
                "params": params,
                "narration": f"This scene uses {component}.",
            },
            {
                "component": "callout",
                "params": {"text": "Plugin test complete.", "kind": "takeaway"},
                "narration": "Done.",
            },
        ],
    }


def render_storyboard(storyboard: dict, label: str) -> bool:
    """Validate + render a storyboard. Returns True if all scenes rendered."""
    from manimate.storyboard import validate

    sb, errors = validate(storyboard)
    if errors:
        print(f"  [{label}] Validation errors: {errors}")
        return False

    ctx = PipelineContext(
        topic=f"verify {label}",
        out_dir=OUT_DIR / label,
        seconds=5.0,
        quality="low",
        workers=1,
        voiceover=False,
    )
    ctx.storyboard = sb
    ctx.scenes = list(sb.scenes)

    stage = RendererStage(cache=None, quality="low", workers=1, seconds=5.0)
    try:
        import asyncio
        asyncio.run(stage(ctx))
    except StageError as e:
        print(f"  [{label}] Render failed: {e.message}")
        return False

    print(f"  [{label}] Rendered {len(ctx.scene_videos)} scene(s) -> {OUT_DIR / label}")
    return True


def main() -> int:
    # Force UTF-8 output so special characters print on Windows consoles.
    sys.stdout.reconfigure(encoding="utf-8")
    load_all()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("PLUGIN VERIFICATION")
    print("=" * 60)

    # 1. Check which plugins are importable
    plugin_status = check_plugins()
    print("\n-- Plugin import check --")
    for comp, (pip_name, module_name) in PLUGIN_TESTS.items():
        ok = plugin_status[comp]
        status = "[OK] installed" if ok else "[MISSING] fallback will be used"
        print(f"  {comp:<24} {pip_name:<22} {status}")

    # 2. Render a test storyboard for each plugin-backed component
    print("\n-- Render test per component --")
    all_ok = True
    for comp_name in PLUGIN_TESTS:
        params = _default_params(comp_name)
        sb = build_storyboard_for_component(comp_name, params)
        ok = render_storyboard(sb, comp_name)
        all_ok = all_ok and ok

    # 3. Also render a plain component (no plugin) as a control
    print("\n-- Control: plain component (no plugin) --")
    sb = build_storyboard_for_component("title_card", {"title": "Control", "subtitle": "no plugin"})
    ok = render_storyboard(sb, "title_card")
    all_ok = all_ok and ok

    print("\n" + "=" * 60)
    if all_ok:
        print("RESULT: All renders completed (plugins may be missing but fallback works).")
    else:
        print("RESULT: Some renders failed. Check errors above.")
    print(f"Output videos: {OUT_DIR.resolve()}")
    print("=" * 60)
    return 0 if all_ok else 1


def _default_params(component: str) -> dict:
    """Sensible default params for each test component."""
    defaults = {
        "molecule_structure": {"molecule": "oxygen"},
        "neural_network": {"layers": [3, 4, 2], "forward_pass": False},
    }
    return defaults.get(component, {})


if __name__ == "__main__":
    raise SystemExit(main())
