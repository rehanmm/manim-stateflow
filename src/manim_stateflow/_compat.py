"""Compatibility boundary for Manim imports.

When Manim is installed this module re-exports Manim objects. In lightweight
test environments it provides small stand-ins so core framework tests can run
without the full Manim dependency stack.
"""

from __future__ import annotations

import math
import copy
from typing import Callable, Iterable

import numpy as np

try:  # pragma: no cover - exercised in real Manim environments
    from manim import *  # type: ignore  # noqa: F401,F403
    HAS_MANIM = True
except ModuleNotFoundError:  # lightweight test doubles
    HAS_MANIM = False

    ORIGIN = np.array([0.0, 0.0, 0.0])
    UP = np.array([0.0, 1.0, 0.0])
    DOWN = np.array([0.0, -1.0, 0.0])
    LEFT = np.array([-1.0, 0.0, 0.0])
    RIGHT = np.array([1.0, 0.0, 0.0])
    IN = np.array([0.0, 0.0, -1.0])
    OUT = np.array([0.0, 0.0, 1.0])
    BLUE = "BLUE"
    WHITE = "WHITE"
    YELLOW = "YELLOW"
    RED = "RED"
    GREEN = "GREEN"
    TAU = 2 * math.pi

    class _AnimationProxy:
        def __init__(self, tracker: "ValueTracker") -> None:
            self.tracker = tracker

        def set_value(self, value: float):
            self.tracker.set_value(value)
            return self.tracker

    class ValueTracker:
        def __init__(self, value: float) -> None:
            self._value = float(value)

        def get_value(self) -> float:
            return self._value

        def set_value(self, value: float):
            self._value = float(value)
            return self

        @property
        def animate(self):
            return _AnimationProxy(self)

    class Mobject:
        def __init__(self, **kwargs) -> None:
            self.submobjects = []
            self.updaters = []
            self.center = np.array(kwargs.pop("point", ORIGIN), dtype=float)
            self.color = kwargs.pop("color", WHITE)
            self.opacity = kwargs.pop("opacity", 1.0)
            self.width = float(kwargs.pop("width", 1.0))
            self.height = float(kwargs.pop("height", 1.0))

        def add(self, *mobjects):
            self.submobjects.extend(mobjects)
            return self

        def add_to_back(self, *mobjects):
            self.submobjects = list(mobjects) + self.submobjects
            return self

        def remove(self, *mobjects):
            for mob in mobjects:
                if mob in self.submobjects:
                    self.submobjects.remove(mob)
            return self

        def add_updater(self, updater: Callable):
            self.updaters.append(updater)
            return self

        def remove_updater(self, updater: Callable):
            if updater in self.updaters:
                self.updaters.remove(updater)
            return self

        def clear_updaters(self):
            self.updaters.clear()
            return self

        def update(self, dt: float = 0):
            for updater in list(self.updaters):
                try:
                    updater(self, dt)
                except TypeError:
                    updater(self)
            for submob in list(self.submobjects):
                submob.update(dt)
            return self

        def move_to(self, point, *_, **__):
            if isinstance(point, Mobject):
                point = point.get_center()
            self.center = np.array(point, dtype=float)
            return self

        def shift(self, vector):
            self.center = self.center + np.array(vector, dtype=float)
            return self

        def next_to(self, mob_or_point, direction=RIGHT, buff=0.25, **__):
            if isinstance(mob_or_point, Mobject):
                point = mob_or_point.get_center()
            else:
                point = mob_or_point
            self.center = np.array(point, dtype=float) + np.array(direction, dtype=float) * float(buff)
            return self

        def set_value(self, value):
            self.value = value
            return self

        def get_value(self):
            return getattr(self, "value", 0)

        def set_color(self, color):
            self.color = color
            return self

        def set_opacity(self, opacity):
            self.opacity = opacity
            self.fill_opacity = opacity
            return self

        def get_fill_opacity(self):
            return getattr(self, "fill_opacity", self.opacity)

        def set_z_index(self, z_index, **__):
            self.z_index = z_index
            return self

        def set_width(self, width, **__):
            self.width = float(width)
            return self

        def set_height(self, height, **__):
            self.height = float(height)
            return self

        def scale(self, factor, **__):
            self.width *= float(factor)
            self.height *= float(factor)
            if hasattr(self, "radius"):
                self.radius *= float(factor)
            return self

        def set_fill(self, color=None, opacity=None, **__):
            if color is not None:
                self.color = color
            if opacity is not None:
                self.opacity = opacity
                self.fill_opacity = opacity
            return self

        def set_stroke(self, color=None, width=None, opacity=None, **__):
            if color is not None:
                self.stroke_color = color
            if width is not None:
                self.stroke_width = width
            if opacity is not None:
                self.stroke_opacity = opacity
            return self

        def get_stroke_width(self):
            return getattr(self, "stroke_width", 1)

        def get_color(self):
            return getattr(self, "stroke_color", self.color)

        def put_start_and_end_on(self, start, end):
            self.start = np.array(start, dtype=float)
            self.end = np.array(end, dtype=float)
            self.center = 0.5 * (self.start + self.end)
            return self

        def match_x(self, other):
            self.center[0] = other.get_center()[0] if isinstance(other, Mobject) else np.array(other)[0]
            return self

        def match_y(self, other):
            self.center[1] = other.get_center()[1] if isinstance(other, Mobject) else np.array(other)[1]
            return self

        def match_width(self, other):
            self.width = other.width if isinstance(other, Mobject) else float(other)
            return self

        def become(self, other):
            preserved_updaters = self.updaters
            self.__dict__.update({
                k: v
                for k, v in other.__dict__.items()
                if not k.startswith("_dreactive") and k != "updaters"
            })
            self.updaters = preserved_updaters
            return self

        def copy(self):
            new = self.__class__.__new__(self.__class__)
            new.__dict__ = {
                key: _copy_fallback_value(value)
                for key, value in self.__dict__.items()
            }
            new.submobjects = list(self.submobjects)
            new.updaters = list(self.updaters)
            return new

        def get_center(self):
            return np.array(self.center, dtype=float)

        def get_x(self):
            return float(self.center[0])

        def get_y(self):
            return float(self.center[1])

    class VMobject(Mobject):
        def __init__(self, **kwargs) -> None:
            super().__init__(**kwargs)
            self.points = []

        def start_new_path(self, point):
            self.points = [np.array(point, dtype=float)]
            self.center = self.points[-1].copy()
            return self

        def add_line_to(self, point):
            self.points.append(np.array(point, dtype=float))
            self.center = self.points[-1].copy()
            return self

        def set_points_as_corners(self, points):
            self.points = [np.array(point, dtype=float) for point in points]
            self.used_smoothing = False
            if self.points:
                self.center = self.points[-1].copy()
            return self

        def set_points_smoothly(self, points):
            self.points = [np.array(point, dtype=float) for point in points]
            self.used_smoothing = True
            if self.points:
                self.center = self.points[-1].copy()
            return self

        def get_points(self):
            return np.array(self.points, dtype=float)

    class VGroup(Mobject):
        def __init__(self, *mobjects, **kwargs) -> None:
            super().__init__(**kwargs)
            self.add(*mobjects)

        def __iter__(self):
            return iter(self.submobjects)

        def __len__(self):
            return len(self.submobjects)

        def __getitem__(self, item):
            return self.submobjects[item]

    Group = VGroup

    def _copy_fallback_value(value):
        if isinstance(value, np.ndarray):
            return value.copy()
        if isinstance(value, list):
            return [_copy_fallback_value(item) for item in value]
        if isinstance(value, tuple):
            return tuple(_copy_fallback_value(item) for item in value)
        if isinstance(value, dict):
            return {
                _copy_fallback_value(key): _copy_fallback_value(item)
                for key, item in value.items()
            }
        try:
            return copy.copy(value)
        except Exception:
            return value

    def _interpolate_fallback_value(start, end, alpha):
        if isinstance(start, np.ndarray) or isinstance(end, np.ndarray):
            start_arr = np.array(start, dtype=float)
            end_arr = np.array(end, dtype=float)
            if start_arr.shape == end_arr.shape:
                return start_arr + (end_arr - start_arr) * alpha
            return end_arr.copy()
        if isinstance(start, (int, float)) and isinstance(end, (int, float)):
            return start + (end - start) * alpha
        return end if alpha >= 1 else start

    def _interpolatable_attrs(start, end):
        attrs = []
        for name in ("center", "width", "height", "radius", "start", "end", "value", "opacity"):
            if hasattr(start, name) and hasattr(end, name):
                attrs.append(name)
        return attrs

    class Animation:
        def __init__(self, mobject=None, **kwargs) -> None:
            self.mobject = mobject
            self.run_time = kwargs.pop("run_time", 1)
            self.rate_func = kwargs.pop("rate_func", lambda alpha: alpha)

        def begin(self):
            return None

        def interpolate_mobject(self, alpha: float):
            return None

        def interpolate(self, alpha: float):
            return self.interpolate_mobject(self.rate_func(float(alpha)))

        def finish(self):
            self.interpolate(1.0)
            return None

    class Transform(Animation):
        replace_mobject_with_target_in_scene = False

        def __init__(self, mobject, target_mobject, **kwargs) -> None:
            super().__init__(mobject, **kwargs)
            self.target_mobject = target_mobject
            self.starting_mobject = None

        def begin(self):
            self.starting_mobject = self.mobject.copy()
            return None

        def interpolate_mobject(self, alpha: float):
            if self.starting_mobject is None:
                self.begin()
            alpha = float(alpha)
            if alpha >= 1:
                self.mobject.become(self.target_mobject)
                return None
            for name in _interpolatable_attrs(self.starting_mobject, self.target_mobject):
                setattr(
                    self.mobject,
                    name,
                    _interpolate_fallback_value(
                        getattr(self.starting_mobject, name),
                        getattr(self.target_mobject, name),
                        alpha,
                    ),
                )
            return None

    class ReplacementTransform(Transform):
        replace_mobject_with_target_in_scene = True

    class AnimationGroup(Animation):
        def __init__(self, *animations, lag_ratio=0, **kwargs) -> None:
            self.animations = list(animations)
            self.lag_ratio = lag_ratio
            super().__init__(VGroup(*[animation.mobject for animation in self.animations if hasattr(animation, "mobject")]), **kwargs)

        def begin(self):
            for animation in self.animations:
                animation.begin()
            return None

        def interpolate_mobject(self, alpha: float):
            for animation in self.animations:
                animation.interpolate(alpha)
            return None

        def interpolate(self, alpha: float):
            return self.interpolate_mobject(float(alpha))

        def finish(self):
            for animation in self.animations:
                animation.finish()
            return None

    class Succession(AnimationGroup):
        def begin(self):
            self._started = [False] * len(self.animations)
            self._finished = [False] * len(self.animations)
            return None

        def _start_child(self, index: int):
            if not getattr(self, "_started", []):
                self.begin()
            if not self._started[index]:
                self.animations[index].begin()
                self._started[index] = True

        def _finish_child(self, index: int):
            self._start_child(index)
            if not self._finished[index]:
                self.animations[index].finish()
                self._finished[index] = True

        def interpolate_mobject(self, alpha: float):
            return self.interpolate(alpha)

        def interpolate(self, alpha: float):
            count = len(self.animations)
            if count == 0:
                return None
            alpha = max(0.0, min(1.0, float(alpha)))
            scaled = alpha * count
            active = min(int(scaled), count - 1)
            local_alpha = 1.0 if alpha >= 1 else scaled - active
            for index in range(active):
                self._finish_child(index)
            self._start_child(active)
            self.animations[active].interpolate(local_alpha)
            return None

        def finish(self):
            for index in range(len(self.animations)):
                self._finish_child(index)
            return None

    class FadeIn(Animation):
        def begin(self):
            if self.mobject is not None:
                self.mobject.set_opacity(0)
            return None

        def interpolate_mobject(self, alpha: float):
            if self.mobject is not None:
                self.mobject.set_opacity(alpha)
            return None

    class FadeOut(Animation):
        def interpolate_mobject(self, alpha: float):
            if self.mobject is not None:
                self.mobject.set_opacity(1 - alpha)
            return None

    class Dot(Mobject):
        def __init__(self, point=ORIGIN, **kwargs) -> None:
            super().__init__(point=point, **kwargs)

    class Point(Mobject):
        def __init__(self, location=ORIGIN, **kwargs) -> None:
            super().__init__(point=location, **kwargs)

    class Line(Mobject):
        def __init__(self, start=LEFT, end=RIGHT, **kwargs) -> None:
            super().__init__(**kwargs)
            self.put_start_and_end_on(start, end)

        def set_length(self, length, **__):
            length = float(length)
            direction = self.end - self.start
            norm = float(np.linalg.norm(direction))
            if norm == 0:
                direction = RIGHT
                norm = 1.0
            unit = direction / norm
            center = self.get_center()
            self.start = center - unit * length / 2
            self.end = center + unit * length / 2
            self.width = length
            return self

    class Rectangle(Mobject):
        def __init__(self, width=2.0, height=1.0, **kwargs) -> None:
            super().__init__(width=width, height=height, **kwargs)

    class Circle(Mobject):
        def __init__(self, radius=1.0, **kwargs) -> None:
            super().__init__(width=2 * radius, height=2 * radius, **kwargs)
            self.radius = radius

    class Sphere(Mobject):
        def __init__(self, radius=1.0, **kwargs) -> None:
            super().__init__(width=2 * radius, height=2 * radius, **kwargs)
            self.radius = radius

    class Annulus(Mobject):
        def __init__(self, inner_radius=0.5, outer_radius=1.0, **kwargs) -> None:
            super().__init__(width=2 * outer_radius, height=2 * outer_radius, **kwargs)
            self.inner_radius = inner_radius
            self.outer_radius = outer_radius

    class Arrow(Line):
        pass

    class DecimalNumber(Mobject):
        def __init__(self, number=0, num_decimal_places=2, **kwargs) -> None:
            super().__init__(**kwargs)
            self.num_decimal_places = num_decimal_places
            self.value = number

    class Text(Mobject):
        def __init__(self, text="", **kwargs) -> None:
            super().__init__(**kwargs)
            self.text = str(text)

    class TracedPath(VMobject):
        def __init__(self, traced_point_func: Callable, dissipating_time=None, stroke_width=1, stroke_color=WHITE, **kwargs) -> None:
            super().__init__(**kwargs)
            self.traced_point_func = traced_point_func
            self.dissipating_time = dissipating_time
            self.stroke_width = stroke_width
            self.stroke_color = stroke_color

        def update(self, dt: float = 0):
            point = np.array(self.traced_point_func(), dtype=float)
            if len(self.points) == 0:
                self.start_new_path(point)
            else:
                self.add_line_to(point)
            return super().update(dt)

    class Scene:
        def __init__(self) -> None:
            self.mobjects = []

        def setup(self) -> None:
            pass

        def tear_down(self) -> None:
            pass

        def add(self, *mobjects):
            self.mobjects.extend(mobjects)
            return self

        def remove(self, *mobjects):
            for mob in mobjects:
                if mob in self.mobjects:
                    self.mobjects.remove(mob)
            return self

    class ThreeDScene(Scene):
        pass

    class Axes(Mobject):
        def c2p(self, x, y=0, z=0):
            return np.array([x, y, z], dtype=float)

        def get_graph(self, fn: Callable, x_range=None, **kwargs):
            return GraphMobject(self, fn, x_range=x_range, **kwargs)

        def plot(self, fn: Callable, x_range=None, **kwargs):
            return self.get_graph(fn, x_range=x_range, **kwargs)

    class ThreeDAxes(Axes):
        def plot_surface(self, fn: Callable, u_range=None, v_range=None, **kwargs):
            return SurfaceMobject(self, fn, u_range=u_range, v_range=v_range, **kwargs)

    class GraphMobject(VMobject):
        def __init__(self, axes: Axes, fn: Callable, x_range=None, **kwargs) -> None:
            super().__init__(**kwargs)
            self.axes = axes
            self.underlying_function = fn
            self.x_range = x_range or [0, 1]
            sample_x = self.x_range[0]
            self.move_to(axes.c2p(sample_x, fn(sample_x)))

    class SurfaceMobject(VMobject):
        def __init__(self, axes: ThreeDAxes, fn: Callable, u_range=None, v_range=None, **kwargs) -> None:
            super().__init__(**kwargs)
            self.axes = axes
            self.underlying_function = fn
            self.u_range = u_range or [0, 1]
            self.v_range = v_range or [0, 1]
            sample_u = self.u_range[0]
            sample_v = self.v_range[0]
            self.move_to(axes.c2p(sample_u, sample_v, fn(sample_u, sample_v)))
