from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Any, overload

from ._compat import Mobject, Scene, ThreeDScene
from .core import DNode, DState, DValue


def dispose_reactive_tree(target: Mobject) -> None: ...


class ReactiveMixin:
    auto_dispose_reactive_on_remove: bool

    @overload
    def state(self, value: Any, /) -> DValue:
        """Create one reactive source value.

        Values returned by ``self.state(...)`` are tracked by Manim Stateflow.
        Pass them into ``d.<ManimClass>(...)`` arguments to make objects reactive.

        Example:
            x = self.state(0)
            dot = d.Dot([x, 0, 0])
        """
        ...

    @overload
    def state(self, value1: Any, value2: Any, /, *values: Any) -> tuple[DValue, ...]:
        """Create multiple positional reactive source values.

        Example:
            x, phase = self.state(-3, 0)
        """
        ...

    @overload
    def state(self, **named_values: Any) -> DState:
        """Create named reactive source values.

        Example:
            s = self.state(x=0, y=1)
            dot = d.Dot([s.x, s.y, 0])
        """
        ...

    def value(self, value: Any, name: str | None = ..., tol: float = ..., compare: str = ...) -> DValue: ...
    def flush(self) -> None: ...
    def dispose_state(self, *objects: DState | DValue | DNode) -> None: ...
    def suspend_reactive(self, *mobjects: Mobject, catch_up: bool = ...) -> AbstractContextManager[None]: ...
    def dispose_reactive(self, *mobjects: Mobject, remove: bool = ...) -> None: ...


class ReactiveScene(ReactiveMixin, Scene): ...


class ReactiveThreeDScene(ReactiveMixin, ThreeDScene): ...
