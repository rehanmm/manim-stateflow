"""Dependency-driven effects for existing Manim mobjects.

Effects are the runtime objects created by ``mobject.d.<method>(...)``,
``mobject.d.apply(...)``, and frame-driven adapter hooks.
"""

from __future__ import annotations

from typing import Callable, Optional
import weakref

import numpy as np

from ._compat import Mobject
from .core import NodeLike, ensure_node
from ._graph import bind_runtime
from .runtime import DRuntime, require_runtime
from .templates import capture_args_kwargs, resolve_args_kwargs


def _center_of_mobject_or_point(value) -> np.ndarray:
    if isinstance(value, Mobject):
        return np.array(value.get_center(), dtype=float)
    return np.array(value, dtype=float)


class _DEffectBase:
    def __init__(self, target: Mobject, deps: list, anchors: list, runtime: Optional[DRuntime], name: str) -> None:
        self.name = name
        self.deps = deps
        self.anchors = anchors
        self.runtime = require_runtime(runtime)
        self._target_ref = weakref.ref(target)
        self._disposed = False
        self._dirty = True
        self._pause_depth = 0
        for dep in self.deps:
            dep._register_render_dependent(self)
        self.runtime.register_effect(self)
        bind_runtime(self.runtime, *self.deps)
        self.runtime.mark_effect_dirty(self)

    @property
    def target(self):
        return self._target_ref()

    def mark_dirty(self) -> None:
        if not self._disposed:
            self._dirty = True
            if not self.is_paused:
                self.runtime.mark_effect_dirty(self)

    @property
    def is_paused(self) -> bool:
        return self._pause_depth > 0

    def pause(self):
        if not self._disposed:
            self._pause_depth += 1
        return self

    def resume(self, catch_up: bool = False):
        if not self._disposed and self._pause_depth > 0:
            self._pause_depth -= 1
            if not self.is_paused:
                if catch_up and self._dirty:
                    self.runtime.mark_effect_dirty(self)
                elif not catch_up:
                    self._dirty = False
        return self

    def _call(self, target: Mobject, values: list):
        raise NotImplementedError

    def refresh(self) -> None:
        if self._disposed or self.is_paused:
            return
        target = self.target
        if target is None:
            self.dispose()
            return
        self._call(target, [dep.get() for dep in self.deps])
        self._dirty = False
        self.runtime.mark_object_changed(target)

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self.runtime.unregister_effect(self)
        target = self.target
        if target is not None:
            for key, value in list(vars(target).items()):
                if key.startswith("_dreactive_effect_") and value is self:
                    delattr(target, key)
        for dep in self.deps:
            dep._render_dependents.discard(self)
        self.deps = []
        self.anchors = []
        self._target_ref = lambda: None  # type: ignore[assignment]


def _call_mobject_method(target: Mobject, method_name: str, args: list, kwargs: dict) -> None:
    has_points = len(getattr(target, "points", [])) > 0
    has_submobjects = len(getattr(target, "submobjects", [])) > 0
    point_like = getattr(target, "_dreactive_point_like_effect_target", False) or (
        not has_points and not has_submobjects
    )
    if point_like and method_name == "move_to" and args:
        getattr(target, method_name)(*args, **kwargs)
        target._dreactive_point_like_effect_target = True
        target.points = np.array([_center_of_mobject_or_point(args[0])], dtype=float)
        return
    if point_like and method_name == "next_to" and args:
        getattr(target, method_name)(*args, **kwargs)
        target._dreactive_point_like_effect_target = True
        anchor = args[0]
        direction = np.array(args[1] if len(args) > 1 else np.array([1.0, 0.0, 0.0]), dtype=float)
        norm = np.linalg.norm(direction)
        if norm > 0:
            direction = direction / norm
        buff = kwargs.get("buff", args[2] if len(args) > 2 else 0.25)
        target.points = np.array([_center_of_mobject_or_point(anchor) + direction * buff], dtype=float)
        return
    getattr(target, method_name)(*args, **kwargs)


class DApplyEffect(_DEffectBase):
    def __init__(
        self,
        target: Mobject,
        fn: Callable,
        *deps: NodeLike,
        runtime: Optional[DRuntime] = None,
        name=None,
        _captured_deps: list | None = None,
        _anchors: list | None = None,
    ):
        self.method_name = "apply"
        self.apply_fn = fn
        self.arg_specs = []
        self.kw_specs = {}
        effect_deps = _captured_deps if _captured_deps is not None else [ensure_node(dep) for dep in deps]
        super().__init__(target, effect_deps, list(_anchors or []), runtime, name or "apply")

    def _call(self, target: Mobject, values: list):
        self.apply_fn(target, *values)


class DMethodEffect(DApplyEffect):
    def __init__(
        self,
        target: Mobject,
        method_name: str,
        args: tuple,
        kwargs: dict,
        runtime: Optional[DRuntime] = None,
        name: Optional[str] = None,
    ) -> None:
        self.method_name = method_name
        deps = []
        anchors = []
        arg_specs, kw_specs = capture_args_kwargs(args, kwargs, deps, anchors)

        def apply_method(effect_target: Mobject, *values) -> None:
            resolved_args, resolved_kwargs = resolve_args_kwargs(arg_specs, kw_specs, list(values))
            _call_mobject_method(effect_target, self.method_name, resolved_args, resolved_kwargs)

        super().__init__(
            target,
            apply_method,
            runtime=runtime,
            name=name or method_name,
            _captured_deps=deps,
            _anchors=anchors,
        )
        self.method_name = method_name
        self.arg_specs = arg_specs
        self.kw_specs = kw_specs


class DFrameEffect:
    def __init__(self, target: Mobject, fn: Callable, *deps: NodeLike, runtime: Optional[DRuntime] = None, name=None):
        self.name = name or "on_frame"
        self.method_name = "on_frame"
        self.frame_fn = fn
        self.deps = [ensure_node(dep) for dep in deps]
        self.anchors = []
        self.runtime = require_runtime(runtime)
        self._target_ref = weakref.ref(target)
        self._disposed = False
        self._pause_depth = 0

        bind_runtime(self.runtime, *self.deps)

        def updater(mob, dt=0):
            self.step(dt)

        self._updater = updater
        target.add_updater(self._updater)
        self.runtime.register_effect(self)

    @property
    def target(self):
        return self._target_ref()

    @property
    def is_paused(self) -> bool:
        return self._pause_depth > 0

    def mark_dirty(self) -> None:
        return None

    def pause(self) -> "DFrameEffect":
        if not self._disposed:
            self._pause_depth += 1
        return self

    def resume(self, catch_up: bool = False) -> "DFrameEffect":
        if not self._disposed and self._pause_depth > 0:
            self._pause_depth -= 1
        return self

    def refresh(self) -> None:
        return None

    def step(self, dt=0) -> None:
        if self._disposed or self.is_paused:
            return
        target = self.target
        if target is None:
            self.dispose()
            return
        self.frame_fn(target, dt, *[dep.get() for dep in self.deps])
        self.runtime.mark_object_changed(target)

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self.runtime.unregister_effect(self)
        target = self.target
        if target is not None:
            if hasattr(target, "remove_updater"):
                target.remove_updater(self._updater)
            elif self._updater in getattr(target, "updaters", []):
                target.updaters.remove(self._updater)
            for key, value in list(vars(target).items()):
                if key.startswith("_dreactive_effect_") and value is self:
                    delattr(target, key)
        self.deps = []
        self.anchors = []
        self._target_ref = lambda: None  # type: ignore[assignment]


def deffect(target: Mobject, *deps: NodeLike, update: Callable, runtime: Optional[DRuntime] = None, name=None) -> Mobject:
    effect = DApplyEffect(target, lambda mob, *values: update(mob, *values), *deps, runtime=runtime, name=name)
    setattr(target, f"_dreactive_effect_{name or id(effect)}", effect)
    return target
