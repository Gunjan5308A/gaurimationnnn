"""The keyword shortcuts: app.py offers them, and each one points at a storyboard that validates.

``pipeline.key_word_handaler`` is read as source instead of imported, because importing the ``pipeline`` package
builds the whole LLM pipeline at import time and needs API keys that a test runner does not have.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

from manimate.storyboard import validate

ROOT = Path(__file__).resolve().parents[1]


def _storyboards() -> dict[str, str]:
    """``{"Equal": "examples/equal.json", ...}``, read from the source without importing the pipeline."""
    tree = ast.parse((ROOT / "pipeline" / "key_word_handaler.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "STORYBOARDS" for t in node.targets):
            assert isinstance(node.value, ast.Dict), "STORYBOARDS must be a dict literal"
            storyboards: dict[str, str] = {}
            for key, value in zip(node.value.keys, node.value.values):
                if isinstance(value, ast.Call):  # Path("examples/x.json")
                    value = value.args[0] if value.args else value
                assert isinstance(key, ast.Constant) and isinstance(value, ast.Constant)
                storyboards[str(key.value)] = str(value.value)
            return storyboards
    raise AssertionError("STORYBOARDS was not found in pipeline/key_word_handaler.py")


def test_every_keyword_points_at_a_storyboard_that_validates():
    for keyword, path in _storyboards().items():
        raw = json.loads((ROOT / path).read_text(encoding="utf-8"))
        storyboard, errors = validate(raw)

        assert not errors, f"keyword {keyword!r} -> {path}: {errors}"
        assert storyboard is not None and storyboard.scenes, f"keyword {keyword!r} -> {path} has no scenes"


def test_app_offers_every_keyword():
    app = (ROOT / "app.py").read_text(encoding="utf-8")

    for keyword in _storyboards():
        assert f'"{keyword}"' in app, f"app.py does not offer the keyword {keyword!r}"
