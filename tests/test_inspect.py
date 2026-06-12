import numpy as np

from manim_stateflow import DRuntime, DState, d, lift, runtime_snapshot
from manim_stateflow._compat import Mobject, Text


def test_runtime_snapshot_reports_values_nodes_renderers_and_effects():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    point = lift(lambda x: np.array([x, 0, 0]), state.x, name="point")
    dot = d.Dot(point)
    label = Text("dot")
    label.d.next_to(dot)

    snapshot = runtime_snapshot(runtime)

    labels = {node["label"] for node in snapshot["nodes"]}
    kinds = {node["kind"] for node in snapshot["nodes"]}
    edge_kinds = {edge["kind"] for edge in snapshot["edges"]}

    assert "state.x" in labels
    assert "point" in labels
    assert "Dot" in labels
    assert "Text" in labels
    assert "next_to" in labels
    assert {"value", "node", "renderer", "effect", "mobject"} <= kinds
    assert {"pure", "render", "build", "anchor", "effect"} <= edge_kinds
    runtime.close()


def test_runtime_snapshot_is_plain_data_not_live_objects():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    d.DecimalNumber(state.x)

    snapshot = runtime_snapshot(runtime)

    assert all(set(node) == {"id", "kind", "label"} for node in snapshot["nodes"])
    assert all("source" in edge and "target" in edge and "kind" in edge for edge in snapshot["edges"])
    runtime.close()


def test_dependency_graph_helper_builds_mobject_from_snapshot():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    d.DecimalNumber(state.x)

    graph = d.DependencyGraph(runtime_snapshot(runtime))

    assert isinstance(graph, Mobject)
    assert len(graph.submobjects) > 0
    runtime.close()


def test_runtime_snapshot_reports_on_frame_effects():
    runtime = DRuntime().activate()
    state = DState(speed=1).bind_runtime(runtime)
    mob = Mobject().d.on_frame(lambda target, dt, speed: None, state.speed)

    snapshot = runtime_snapshot(runtime)

    labels = {node["label"] for node in snapshot["nodes"]}
    edge_kinds = {edge["kind"] for edge in snapshot["edges"]}
    assert "on_frame" in labels
    assert "Mobject" in labels
    assert "effect" in edge_kinds
    assert mob is not None
    runtime.close()
