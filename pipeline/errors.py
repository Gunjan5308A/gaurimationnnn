"""Pipeline errors."""

from __future__ import annotations


class PipelineError(RuntimeError):
    """A pipeline stage failed with an actionable message."""


class StageError(PipelineError):
    """A single stage failed; carries the stage name for reporting."""

    def __init__(self, stage: str, message: str):
        super().__init__(f"[{stage}] {message}")
        self.stage = stage
        self.message = message
