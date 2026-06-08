from __future__ import annotations

from typing import Any

def runtime_snapshot(runtime: Any) -> dict[str, list[dict[str, Any]]]:
    """Return plain nodes/edges describing a Manim Stateflow runtime graph."""
    ...
