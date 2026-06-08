"""User-facing reactive constructor namespace.

This module backs ``manim_stateflow.d`` with reactive wrappers for Manim classes
plus convenience helpers such as ``d.call``, ``d.Graph``, ``d.Surface``, and
``d.Trace``.
"""

from __future__ import annotations

import importlib
import inspect
import numpy as np

from . import _compat
from ._compat import Axes, Mobject
from .core import NodeLike, lift
from .render import drender, reactive

_REACTIVE_CONSTRUCTOR_CACHE = {}


def _lookup_manim_name(name: str):
    try:
        manim = importlib.import_module("manim")
    except ModuleNotFoundError:
        manim = None

    if manim is not None and hasattr(manim, name):
        return getattr(manim, name)
    if hasattr(_compat, name):
        return getattr(_compat, name)
    raise AttributeError(f"manim_stateflow.d has no Manim Mobject named {name!r}")


def __getattr__(name: str):
    if name.startswith("_"):
        raise AttributeError(name)
    if name in _REACTIVE_CONSTRUCTOR_CACHE:
        return _REACTIVE_CONSTRUCTOR_CACHE[name]

    candidate = _lookup_manim_name(name)
    if not isinstance(candidate, type) or not issubclass(candidate, Mobject):
        raise AttributeError(f"manim_stateflow.d has no Manim Mobject named {name!r}")

    wrapper = reactive(candidate)
    wrapper.__name__ = name
    wrapper.__qualname__ = name
    wrapper.__doc__ = getattr(candidate, "__doc__", None)
    try:
        wrapper.__signature__ = inspect.signature(candidate)
    except (TypeError, ValueError):
        pass
    _REACTIVE_CONSTRUCTOR_CACHE[name] = wrapper
    globals()[name] = wrapper
    return wrapper


def __dir__():
    names = set(globals())
    names.update(_REACTIVE_CONSTRUCTOR_CACHE)
    for source in (_compat,):
        for name in dir(source):
            value = getattr(source, name)
            if isinstance(value, type) and issubclass(value, Mobject):
                names.add(name)
    try:
        manim = importlib.import_module("manim")
    except ModuleNotFoundError:
        manim = None
    if manim is not None:
        for name in dir(manim):
            value = getattr(manim, name)
            if isinstance(value, type) and issubclass(value, Mobject):
                names.add(name)
    return sorted(names)


def apply(fn, *deps: NodeLike, name=None):
    return lift(fn, *deps, name=name)


def call(fn, *deps: NodeLike, updater=None, runtime=None, mode: str = "rebuild", name=None):
    return drender(fn, *deps, updater=updater, mode=mode, name=name or "dCall", runtime=runtime)


def Graph(axes: Axes, fn_builder, *deps: NodeLike, x_range=None, runtime=None, **kwargs):
    """Reactive graph helper for functions that depend on state.

    This is a convenience wrapper over ``d.call`` for the common
    ``axes.plot(lambda x: ...)`` case. Prefer ``d.call`` when you need custom
    graph construction, layout fitting inside the builder, or a nonstandard
    Manim object.
    """

    def build(*values):
        fn = lambda x: fn_builder(x, *values)
        if hasattr(axes, "plot"):
            return axes.plot(fn, x_range=x_range, **kwargs)
        return axes.get_graph(fn, x_range=x_range, **kwargs)

    return drender(build, *deps, mode="rebuild", name="dGraph", runtime=runtime)


def Surface(axes, fn_builder, *deps: NodeLike, u_range=None, v_range=None, runtime=None, **kwargs):
    """Reactive surface helper for 3D axes.

    This is a convenience wrapper over ``d.call`` for
    ``axes.plot_surface(lambda u, v: ...)``. Prefer ``d.call`` for custom
    geometry, extra fitting, or any surface-like object that is not exactly a
    Manim ``plot_surface`` call.
    """

    def build(*values):
        fn = lambda u, v: fn_builder(u, v, *values)
        if not hasattr(axes, "plot_surface"):
            raise TypeError("d.Surface requires axes with plot_surface(...), such as ThreeDAxes.")
        surface = axes.plot_surface(fn, u_range=u_range or [-1, 1], v_range=v_range or [-1, 1], **kwargs)
        surface.underlying_function = fn
        return surface

    return drender(build, *deps, mode="rebuild", name="dSurface", runtime=runtime)


def Trace(point: NodeLike, *, runtime=None, **kwargs):
    """Trace a reactive point with Manim's native ``TracedPath``.

    ``point`` can be a state value or ``lift(...)`` result. All keyword
    arguments are passed to Manim's ``TracedPath``.
    """

    traced_path_class = _lookup_manim_name("TracedPath")
    point_class = _lookup_manim_name("Point")
    if "color" in kwargs and "stroke_color" not in kwargs:
        kwargs["stroke_color"] = kwargs.pop("color")

    tracker = drender(
        lambda value: point_class(np.array(value, dtype=float)),
        point,
        mode="rebuild",
        name="dTracePoint",
        runtime=runtime,
    )
    trace = traced_path_class(tracker.get_center, **kwargs)
    trace._dreactive_trace_tracker = tracker
    return trace


def DependencyGraph(snapshot: dict, *, width: float = 10.5, height: float = 5.2, runtime=None):
    group_class = getattr(_compat, "Group", _compat.VGroup)
    text_class = _lookup_manim_name("Text")
    try:
        rect_class = _lookup_manim_name("RoundedRectangle")
    except AttributeError:
        rect_class = _lookup_manim_name("Rectangle")
    line_class = _lookup_manim_name("Line")

    kind_order = ["value", "node", "renderer", "effect", "mobject"]
    colors = {
        "value": getattr(_compat, "BLUE", "BLUE"),
        "node": getattr(_compat, "TEAL", getattr(_compat, "GREEN", "GREEN")),
        "renderer": getattr(_compat, "PURPLE", getattr(_compat, "BLUE", "BLUE")),
        "effect": getattr(_compat, "YELLOW", "YELLOW"),
        "mobject": getattr(_compat, "GREY_BROWN", getattr(_compat, "GREY_B", "GREY")),
    }
    default_color = getattr(_compat, "GREY_B", "GREY")

    def build():
        root = group_class()
        nodes_by_kind = {kind: [] for kind in kind_order}
        for item in snapshot["nodes"]:
            nodes_by_kind.setdefault(item["kind"], []).append(item)

        positions = {}
        node_mobjects = {}
        x_positions = np.linspace(-width / 2, width / 2, len(kind_order))
        for x, kind in zip(x_positions, kind_order):
            items = nodes_by_kind.get(kind, [])
            if not items:
                continue
            y_positions = np.linspace(min(height / 2, 1.0 * (len(items) - 1)), -min(height / 2, 1.0 * (len(items) - 1)), len(items))
            for y, item in zip(y_positions, items):
                label = str(item["label"])
                text = text_class(label[:22], font_size=18)
                try:
                    box = rect_class(width=max(1.15, min(2.2, 0.14 * len(label) + 0.5)), height=0.42, corner_radius=0.08)
                except TypeError:
                    box = rect_class(width=max(1.15, min(2.2, 0.14 * len(label) + 0.5)), height=0.42)
                box.set_fill(colors.get(kind, default_color), opacity=0.18)
                box.set_stroke(colors.get(kind, default_color), width=1.5)
                mob = group_class(box, text)
                mob.move_to(np.array([x, y, 0.0]))
                positions[item["id"]] = mob.get_center()
                node_mobjects[item["id"]] = mob
                root.add(mob)

        edge_group = group_class()
        for edge in snapshot["edges"]:
            start = positions.get(edge["source"])
            end = positions.get(edge["target"])
            if start is None or end is None:
                continue
            line = line_class(start, end)
            line.set_stroke(default_color, width=1, opacity=0.55)
            edge_group.add(line)
        if hasattr(root, "add_to_back"):
            root.add_to_back(edge_group)
        else:
            root.add(edge_group)
        return root

    return build()
