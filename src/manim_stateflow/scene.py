"""Reactive scene mixins for Manim scenes.

This module owns ``ReactiveScene`` lifecycle integration, scene-scoped state
creation, batching helpers, and cleanup of reactive objects attached to scenes.
"""

from __future__ import annotations

from contextlib import contextmanager

from ._compat import Mobject, Scene, ThreeDScene
from .core import DNode, DState, DValue
from .runtime import DRuntime


def dispose_reactive_tree(target: Mobject) -> None:
    runtime = DRuntime.current()
    seen: set[int] = set()

    def walk(mob: Mobject) -> None:
        if id(mob) in seen:
            return
        seen.add(id(mob))
        for submob in list(getattr(mob, "submobjects", [])):
            walk(submob)
        if runtime is not None:
            runtime.dispose_mobject(mob)

    walk(target)


class ReactiveMixin:
    auto_dispose_reactive_on_remove = True

    def setup(self) -> None:
        super().setup()
        self.runtime = DRuntime().activate()
        self.runtime.attach(self)

    def tear_down(self) -> None:
        if hasattr(self, "runtime"):
            self.runtime.close(scene=self)
        super().tear_down()

    def remove(self, *mobjects):
        if getattr(self, "auto_dispose_reactive_on_remove", True):
            for mob in mobjects:
                dispose_reactive_tree(mob)
        return super().remove(*mobjects)

    def dispose_reactive(self, *mobjects: Mobject, remove: bool = True) -> None:
        for mob in mobjects:
            dispose_reactive_tree(mob)
        if remove:
            super().remove(*mobjects)

    def dispose_state(self, *objects):
        for obj in objects:
            if isinstance(obj, DState):
                obj.dispose()
            elif isinstance(obj, (DValue, DNode)):
                obj.dispose()

    @contextmanager
    def suspend_reactive(self, *mobjects: Mobject, catch_up: bool = False):
        effects_snapshot = {}
        for mob in mobjects:
            effects = list(self.runtime._effects_by_target.get(id(mob), ()))
            if not effects:
                effects = list(mob.d.effects())
            effects_snapshot[id(mob)] = effects
            for effect in effects:
                effect.pause()
        try:
            yield
        finally:
            for mob in reversed(mobjects):
                for effect in effects_snapshot.get(id(mob), ()):
                    effect.resume(catch_up=catch_up)

    def state(self, *values, **named_values):
        """Create one or more reactive source values for a scene.

        Use `self.state(...)` for values that should drive reactive objects.
        State can hold numbers, arrays, strings, booleans, functions, lists,
        dicts, or custom objects.
        Treat state values as immutable: create a new value and call `.set(...)`
        rather than mutating values returned by `.get()` in place. Reactive
        Manim defensively snapshots common mutable values such as arrays,
        lists, tuples, and dicts at the state boundary.
        Only values returned by `self.state(...)` or `lift(...)` are tracked by
        Manim Stateflow.

        One positional value returns one reactive value:

        ```python
        x = self.state(0)
        self.play(x.animate_to(3))
        ```

        Multiple positional values return a tuple:

        ```python
        x, phase = self.state(-3, 0)
        ```

        Each positional value is its own reactive source. For example,
        `self.state(1, 2)` creates two independent `DValue` objects, so work
        that depends only on the first value does not refresh when only the
        second value changes.

        Named values return a state object with attributes and can animate
        together with ``s.animate_to(...)``:

        ```python
        s = self.state(x=0, y=1, mode="graph")
        dot = d.Dot([s.x, s.y, 0])
        s.set(x=2, y=3)
        self.play(s.animate_to(x=4, mode=jump("wave")))
        ```

        Named state is also field-independent. `DState` is a convenience wrapper
        around separate `DValue` objects, so `s.x` and `s.y` participate in the
        dependency graph independently. `DState` groups related controls for
        ergonomics and multi-field animation, not for shared invalidation.

        The broad-invalidation case is storing one custom object in one source:

        ```python
        config = self.state(MyState(...))
        ```

        That creates one `DValue`, so replacing `config` invalidates everything
        that depends on that object, even if only one field inside it changed.

        Do not mix positional and named values in the same call.
        """
        if values and named_values:
            raise TypeError("state accepts either positional or named values, not both.")
        if named_values:
            return DState(**named_values).bind_runtime(self.runtime)
        if len(values) == 1:
            return self.value(values[0])
        if values:
            return tuple(self.value(value) for value in values)
        raise TypeError("state requires at least one positional or named value.")

    def value(self, value, name=None, tol: float = 1e-12, compare: str = "deep") -> DValue:
        return DValue(value, name=name, tol=tol, compare=compare).bind_runtime(self.runtime)

    def flush(self) -> None:
        self.runtime.flush()


class ReactiveScene(ReactiveMixin, Scene):
    pass


class ReactiveThreeDScene(ReactiveMixin, ThreeDScene):
    pass
