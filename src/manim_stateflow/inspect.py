"""Debug snapshots of a reactive runtime.

This module converts runtime values, nodes, renderers, effects, and mobject
relationships into serializable structures for inspection and visualization.
"""

from __future__ import annotations

from typing import Any

from .core import DNode, DValue


def _node_id(prefix: str, obj: Any) -> str:
    return f"{prefix}:{id(obj)}"


def _mobject_label(mob: Any) -> str:
    return type(mob).__name__


def _value_label(value: Any) -> str:
    name = getattr(value, "name", None)
    if name:
        return f"state.{name}"
    return type(value).__name__


def runtime_snapshot(runtime) -> dict[str, list[dict[str, Any]]]:
    """Return a plain-data snapshot of a reactive runtime dependency graph.

    The snapshot is intended for debugging, docs, and visual review scenes. It
    does not mutate the runtime and does not expose live graph objects.
    """
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []

    def add_node(node_id: str, kind: str, label: str) -> None:
        nodes.setdefault(node_id, {"id": node_id, "kind": kind, "label": label})

    def add_edge(source: str, target: str, kind: str, label: str | None = None) -> None:
        edge = {"source": source, "target": target, "kind": kind}
        if label is not None:
            edge["label"] = label
        edges.append(edge)

    for source in tuple(runtime._sources):
        add_node(_node_id("value", source), "value", _value_label(source))

    for node in tuple(runtime._nodes):
        node_id = _node_id("node", node)
        add_node(node_id, "node", getattr(node, "name", None) or "lift")
        for dep in getattr(node, "deps", ()):
            dep_id = _node_id("node" if isinstance(dep, DNode) else "value" if isinstance(dep, DValue) else "const", dep)
            add_node(dep_id, "node" if isinstance(dep, DNode) else "value", _value_label(dep))
            add_edge(dep_id, node_id, "pure")

    for renderer in tuple(runtime._renderers):
        renderer_id = _node_id("render", renderer)
        mob = renderer.mob
        add_node(renderer_id, "renderer", getattr(renderer, "name", None) or "render")
        if mob is not None:
            mob_id = _node_id("mobject", mob)
            add_node(mob_id, "mobject", _mobject_label(mob))
            add_edge(renderer_id, mob_id, "build")
        for dep in getattr(renderer, "deps", ()):
            dep_id = _node_id("node" if isinstance(dep, DNode) else "value" if isinstance(dep, DValue) else "const", dep)
            add_node(dep_id, "node" if isinstance(dep, DNode) else "value", _value_label(dep))
            add_edge(dep_id, renderer_id, "render")

    for effect in tuple(runtime._effects):
        effect_id = _node_id("effect", effect)
        add_node(effect_id, "effect", getattr(effect, "name", None) or getattr(effect, "method_name", "effect"))
        target = effect.target
        if target is not None:
            target_id = _node_id("mobject", target)
            add_node(target_id, "mobject", _mobject_label(target))
            add_edge(effect_id, target_id, "effect")
        for dep in getattr(effect, "deps", ()):
            dep_id = _node_id("node" if isinstance(dep, DNode) else "value" if isinstance(dep, DValue) else "const", dep)
            add_node(dep_id, "node" if isinstance(dep, DNode) else "value", _value_label(dep))
            add_edge(dep_id, effect_id, "effect")
        for anchor in getattr(effect, "anchors", ()):
            anchor_id = _node_id("mobject", anchor)
            add_node(anchor_id, "mobject", _mobject_label(anchor))
            add_edge(anchor_id, effect_id, "anchor")

    return {"nodes": list(nodes.values()), "edges": edges}
