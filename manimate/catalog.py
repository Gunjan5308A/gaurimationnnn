"""Export the component catalog: ``manimate-catalog > catalog.json``."""
from __future__ import annotations

import json

from . import registry
from .components import load_all

# The catalog the agent sees is maths-focused (grades 1-12): only these domains are offered. Everything else stays
# registered and renderable, it is simply not part of the LLM's context.
MATHS_DOMAINS = {"general", "geometry", "learn"}


def build_catalog() -> list[dict]:
    load_all()
    return [c.to_catalog() for c in registry.all_components() if c.domain in MATHS_DOMAINS]


def main() -> int:
    """Write the component catalog as JSON to standard output."""
    print(json.dumps(build_catalog(), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
