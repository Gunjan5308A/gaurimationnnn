"""Modular agentic pipeline: plan -> storyboard -> render -> voiceover -> mux.

Stages are pluggable; the orchestrator runs them in order over a shared
:class:`PipelineContext`.  This keeps the agentic workflow separable from rendering
and inference so either can be modified independently.
"""

from .context import PipelineContext
from .errors import PipelineError
from .orchestrator import run_pipeline

__all__ = ["PipelineContext", "PipelineError", "run_pipeline"]
