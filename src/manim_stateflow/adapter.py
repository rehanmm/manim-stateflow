"""Reactive adapter exposed as ``mobject.d``.

This module owns the small method surface and dynamic fallback that turn normal
Manim method calls into dependency-driven effects on existing mobjects.
"""

from __future__ import annotations

from typing import Any
import weakref

from ._compat import Mobject, RIGHT
from .effects import DApplyEffect, DFrameEffect, DMethodEffect
from .runtime import DRuntime


_ADAPTER_CACHE: dict[int, tuple[weakref.ReferenceType[Mobject], "ReactiveMobjectAdapter"]] = {}


def _forget_adapter(mob_id: int):
    def forget(_ref):
        _ADAPTER_CACHE.pop(mob_id, None)

    return forget


class ReactiveMobjectAdapter:
    """Dependency-effect adapter available as ``mobject.d``.

    The adapter does not animate or render by itself. It registers effects that
    call normal Manim methods when their reactive dependencies change.
    """

    def __init__(self, mob: Mobject, runtime: DRuntime | None = None) -> None:
        self.mob = mob
        self.runtime = runtime

    def _register_method_effect(self, method_name: str, *args, **kwargs):
        effect = DMethodEffect(self.mob, method_name, args, kwargs, runtime=self.runtime)
        setattr(self.mob, f"_dreactive_effect_{method_name}_{id(effect)}", effect)
        return self.mob

    def effects(self):
        """Yield reactive effects currently targeting this mobject."""

        runtime = self.runtime or DRuntime.current()
        seen: set[int] = set()
        if runtime is not None:
            for effect in tuple(runtime._effects_by_target.get(id(self.mob), ())):
                seen.add(id(effect))
                yield effect
        for value in vars(self.mob).values():
            if isinstance(value, (DApplyEffect, DMethodEffect, DFrameEffect)) and id(value) not in seen:
                seen.add(id(value))
                yield value

    def pause(self):
        """Pause reactive effects targeting this mobject.

        This only pauses Manim Stateflow effects. It does not pause Manim, clear
        user updaters, or change the mobject's geometry.
        """

        for effect in self.effects():
            effect.pause()
        return self.mob

    def resume(self, catch_up: bool = False):
        """Resume reactive effects targeting this mobject.

        By default, stale calls from the paused period are not replayed. Pass
        ``catch_up=True`` to immediately apply the latest dependency state.
        """

        for effect in self.effects():
            effect.resume(catch_up=catch_up)
        return self.mob

    def move_to(self, point: Any, *args, **kwargs):
        return self._register_method_effect("move_to", point, *args, **kwargs)

    def next_to(self, mob_or_point: Any, direction: Any = RIGHT, buff: float = 0.25, **kwargs):
        return self._register_method_effect("next_to", mob_or_point, direction, buff, **kwargs)

    def set_opacity(self, opacity: Any):
        return self._register_method_effect("set_opacity", opacity)

    def set_color(self, color: Any):
        return self._register_method_effect("set_color", color)

    def scale(self, scale_factor: Any, **kwargs):
        return self._register_method_effect("scale", scale_factor, **kwargs)

    def shift(self, vector: Any):
        return self._register_method_effect("shift", vector)

    def __getattr__(self, method_name: str):
        def wrapper(*args, **kwargs):
            return self._register_method_effect(method_name, *args, **kwargs)

        return wrapper

    def apply(self, fn, *deps, name=None):
        """Register a custom dependency effect.

        ``fn`` is called as ``fn(mobject, *resolved_deps)`` when one of ``deps``
        changes. This is dependency-driven, not frame-driven. It is different
        from a Manim updater, which runs every frame and receives ``dt``.
        """

        effect = DApplyEffect(self.mob, fn, *deps, runtime=self.runtime, name=name)
        setattr(self.mob, f"_dreactive_effect_apply_{id(effect)}", effect)
        return self.mob

    def on_frame(self, fn, *deps, name=None):
        """Register a lifecycle-managed frame effect.

        ``fn`` is called as ``fn(mobject, dt, *resolved_deps)`` every Manim
        frame. This is frame-driven, like a Manim updater, but Manim Stateflow
        owns pause/resume and cleanup.
        """

        effect = DFrameEffect(self.mob, fn, *deps, runtime=self.runtime, name=name)
        setattr(self.mob, f"_dreactive_effect_on_frame_{id(effect)}", effect)
        return self.mob


def install_mobject_adapter() -> None:
    if isinstance(getattr(Mobject, "d", None), property):
        return

    @property
    def d(self) -> ReactiveMobjectAdapter:
        mob_id = id(self)
        entry = _ADAPTER_CACHE.get(mob_id)
        cached = entry[1] if entry is not None and entry[0]() is self else None
        if cached is None:
            cached = ReactiveMobjectAdapter(self)
            _ADAPTER_CACHE[mob_id] = (weakref.ref(self, _forget_adapter(mob_id)), cached)
        return cached

    setattr(Mobject, "d", d)
