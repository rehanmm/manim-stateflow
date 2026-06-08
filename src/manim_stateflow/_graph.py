"""Dependency graph helpers shared by renderers and effects."""

from __future__ import annotations

from typing import Any


def bind_runtime(runtime: Any, *nodes: Any) -> None:
    seen: set[int] = set()

    def walk(node: Any) -> None:
        if id(node) in seen:
            return
        seen.add(id(node))
        if hasattr(node, "bind_runtime"):
            node.bind_runtime(runtime)
        for dep in getattr(node, "deps", ()):
            walk(dep)

    for node in nodes:
        walk(node)
