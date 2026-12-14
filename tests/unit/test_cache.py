"""Unit tests for the disk response cache."""

import tempfile
from pathlib import Path

from llm.cache import ResponseCache


def test_cache_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        cache = ResponseCache(cache_dir=tmp)
        cache.set("provider-a", "model-1", "sys", "user", "cached-content")
        got = cache.get("provider-a", "model-1", "sys", "user")
        assert got == "cached-content"


def test_cache_miss_returns_none():
    with tempfile.TemporaryDirectory() as tmp:
        cache = ResponseCache(cache_dir=tmp)
        assert cache.get("provider-a", "model-1", "sys", "user") is None


def test_cache_keyed_by_full_request():
    with tempfile.TemporaryDirectory() as tmp:
        cache = ResponseCache(cache_dir=tmp)
        cache.set("p", "m", "sys-a", "user", "content-a")
        cache.set("p", "m", "sys-b", "user", "content-b")
        assert cache.get("p", "m", "sys-a", "user") == "content-a"
        assert cache.get("p", "m", "sys-b", "user") == "content-b"


def test_cache_clear():
    with tempfile.TemporaryDirectory() as tmp:
        cache = ResponseCache(cache_dir=tmp)
        cache.set("p", "m", "sys", "user", "x")
        assert cache.get("p", "m", "sys", "user") == "x"
        assert cache.clear() == 1
        assert cache.get("p", "m", "sys", "user") is None
