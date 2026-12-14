"""Render cache keyed by an exact hash of the render request.

Skips re-rendering a scene when ``(component, params, seconds, quality)`` has already
been rendered to an MP4.  This is the main lever for cutting inference/render cost on
repeated or similar videos.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any


def render_key(component: str, params: dict[str, Any], seconds: float, quality: str) -> str:
    """Stable hash of a render request."""
    payload = {
        "component": component,
        "params": params,
        "seconds": seconds,
        "quality": quality,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class RenderCache:
    def __init__(self, cache_dir: str | Path | None = None, enabled: bool = True):
        self.enabled = enabled
        self.cache_dir = Path(cache_dir) if cache_dir else Path(".cache/renders")
        if self.enabled:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get(
        self, component: str, params: dict[str, Any], seconds: float, quality: str
    ) -> Path | None:
        if not self.enabled:
            return None
        key = render_key(component, params, seconds, quality)
        path = self.cache_dir / f"{key}.mp4"
        if path.is_file() and path.stat().st_size > 0:
            return path
        return None

    def put(
        self,
        component: str,
        params: dict[str, Any],
        seconds: float,
        quality: str,
        video_path: Path,
    ) -> Path:
        """Store a rendered video under its request hash and return the cache path."""
        if not self.enabled:
            return video_path
        key = render_key(component, params, seconds, quality)
        target = self.cache_dir / f"{key}.mp4"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(video_path, target)
        return target

    def clear(self) -> int:
        removed = 0
        if self.cache_dir.exists():
            for path in self.cache_dir.glob("*.mp4"):
                try:
                    path.unlink()
                    removed += 1
                except OSError:
                    pass
        return removed
