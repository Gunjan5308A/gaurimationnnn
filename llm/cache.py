"""Disk-backed response cache keyed by a hash of the full LLM request.

Identical prompts (same provider, model, system + user text) are served from disk
with zero API calls.  Cache files are named by a SHA-256 of the request so there are
no collision or filename-safety issues.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any


def _request_hash(provider: str, model: str, system_prompt: str, user_prompt: str) -> str:
    payload = {
        "provider": provider,
        "model": model,
        "system": system_prompt,
        "user": user_prompt,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class ResponseCache:
    def __init__(self, cache_dir: str | Path | None = None, ttl_seconds: float | None = None):
        self.cache_dir = Path(cache_dir) if cache_dir else Path(".cache/llm")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl_seconds = ttl_seconds

    def _path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def get(
        self, provider: str, model: str, system_prompt: str, user_prompt: str
    ) -> str | None:
        if not self.cache_dir.exists():
            return None
        key = _request_hash(provider, model, system_prompt, user_prompt)
        path = self._path(key)
        if not path.is_file():
            return None
        if self.ttl_seconds is not None:
            age = time.time() - path.stat().st_mtime
            if age > self.ttl_seconds:
                try:
                    path.unlink()
                except OSError:
                    pass
                return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data.get("content")
        except (OSError, json.JSONDecodeError):
            return None

    def set(
        self,
        provider: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        content: str,
    ) -> None:
        key = _request_hash(provider, model, system_prompt, user_prompt)
        path = self._path(key)
        data = {
            "provider": provider,
            "model": model,
            "content": content,
            "cached_at": time.time(),
        }
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(path)

    def clear(self) -> int:
        removed = 0
        for path in self.cache_dir.glob("*.json"):
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
        return removed
