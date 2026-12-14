"""Centralised, typed application settings.

All settings are readable from environment variables (via ``python-dotenv``) so the
agentic workflow, rendering behaviour, and inference limits can be tweaked without
touching code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = REPO_ROOT / ".cache"
RENDER_CACHE_DIR = CACHE_DIR / "renders"
LLM_CACHE_DIR = CACHE_DIR / "llm"
MEDIA_DIR = REPO_ROOT / "media"


@dataclass(frozen=True)
class QualityTier:
    """Manim quality presets."""

    flag: str
    description: str


QUALITY_TIERS: dict[str, QualityTier] = {
    "low": QualityTier("-ql", "fast, low resolution"),
    "medium": QualityTier("-qm", "balanced"),
    "high": QualityTier("-qh", "slow, high resolution"),
}


@dataclass(frozen=True)
class Settings:
    """Runtime configuration for the whole pipeline."""

    # --- rendering ---
    default_quality: str = "low"
    default_workers: int = 4
    default_seconds: float = 8.0
    render_cache_enabled: bool = True

    # --- inference ---
    llm_timeout_seconds: float = 90.0
    llm_max_retries: int = 3
    llm_backoff_base_seconds: float = 1.0
    llm_backoff_max_seconds: float = 30.0
    llm_circuit_breaker_failures: int = 3
    llm_circuit_breaker_cooldown_seconds: float = 60.0
    llm_cache_enabled: bool = True

    # --- rate limiting (requests per minute per provider) ---
    llm_rpm: int = 60

    # --- pipeline ---
    max_storyboard_repair_attempts: int = 2
    voiceover_enabled: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            default_quality=os.getenv("RENDER_QUALITY", "low"),
            default_workers=int(os.getenv("RENDER_WORKERS", "4")),
            default_seconds=float(os.getenv("RENDER_SECONDS", "8.0")),
            render_cache_enabled=os.getenv("RENDER_CACHE_ENABLED", "1") != "0",
            llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "90.0")),
            llm_max_retries=int(os.getenv("LLM_MAX_RETRIES", "3")),
            llm_backoff_base_seconds=float(os.getenv("LLM_BACKOFF_BASE_SECONDS", "1.0")),
            llm_backoff_max_seconds=float(os.getenv("LLM_BACKOFF_MAX_SECONDS", "30.0")),
            llm_circuit_breaker_failures=int(os.getenv("LLM_CIRCUIT_BREAKER_FAILURES", "3")),
            llm_circuit_breaker_cooldown_seconds=float(
                os.getenv("LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS", "60.0")
            ),
            llm_cache_enabled=os.getenv("LLM_CACHE_ENABLED", "1") != "0",
            llm_rpm=int(os.getenv("LLM_RPM", "60")),
            max_storyboard_repair_attempts=int(os.getenv("MAX_STORYBOARD_REPAIR_ATTEMPTS", "2")),
            voiceover_enabled=os.getenv("VOICEOVER_ENABLED", "1") != "0",
        )


_settings: Settings | None = None


def get_settings() -> Settings:
    """Return the cached application settings, loading from env on first call."""
    global _settings
    if _settings is None:
        _settings = Settings.from_env()
    return _settings


def reset_settings() -> None:
    """Clear the cached settings (mainly for tests)."""
    global _settings
    _settings = None
