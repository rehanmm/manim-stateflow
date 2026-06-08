"""Reactive value graph and state animation primitives.

This module owns source values, derived nodes, grouped state, and the helpers
for building dependency graphs. Animation machinery lives in
``manim_stateflow.animations`` and is imported here for API compatibility.
"""

from __future__ import annotations

from typing import Any, Callable, Optional, Tuple, Union as TypingUnion
import weakref

import numpy as np

from .animations import DStateAnimation, DValueAnimation, Jump, _DStateAnimateProxy, _DValueAnimateProxy, jump
from ._values import (
    is_numeric_scalar as _is_numeric_scalar,
    shallow_values_equal as _shallow_values_equal,
    snapshot_value as _snapshot_value,
    values_equal as _values_equal,
)
from .utils import IdentityWeakSet

NodeLike = TypingUnion["DBase", int, float, str, bool, np.ndarray, Callable[..., Any], list, tuple, dict]


class DBase:
    __hash__ = object.__hash__

    def __init__(self) -> None:
        self._version = 0
        self._dependents = IdentityWeakSet()
        self._render_dependents = IdentityWeakSet()
        self._runtime_ref: Optional[weakref.ReferenceType[Any]] = None

    @property
    def version(self) -> int:
        return self._version

    @property
    def runtime(self):
        return self._runtime_ref() if self._runtime_ref is not None else None

    def _set_runtime(self, runtime) -> None:
        self._runtime_ref = weakref.ref(runtime) if runtime is not None else None

    def _register_dependent(self, node: "DNode") -> None:
        self._dependents.add(node)

    def _register_render_dependent(self, renderer: Any) -> None:
        self._render_dependents.add(renderer)

    def _notify_render_dependents(self) -> None:
        for renderer in tuple(self._render_dependents):
            renderer.mark_dirty()

    def _invalidate_dependents(self) -> None:
        for dep in tuple(self._dependents):
            dep._mark_dirty()

    def _bump_version(self) -> None:
        self._version += 1
        self._invalidate_dependents()
        self._notify_render_dependents()

    def get(self) -> Any:
        raise NotImplementedError

    def _peek(self) -> Any:
        return self.get()

    def dispose(self) -> None:
        self._dependents.clear()
        self._render_dependents.clear()
        self._set_runtime(None)

    def __call__(self) -> Any:
        return self.get()

    def __bool__(self) -> bool:
        raise TypeError("Reactive nodes cannot be used as booleans. Use .get() or build a derived boolean.")

    def map(self, fn: Callable[[Any], Any], name: Optional[str] = None) -> "DNode":
        return DNode(lambda x: fn(x), self, name=name)

    def eq(self, other: NodeLike, name: Optional[str] = None) -> "DNode":
        return deq(self, other, name=name)

    def ne(self, other: NodeLike, name: Optional[str] = None) -> "DNode":
        return dne(self, other, name=name)

    def _binop(self, other: NodeLike, fn: Callable[[Any, Any], Any], name: str) -> "DNode":
        return DNode(fn, self, ensure_node(other), name=name)

    def _rbinop(self, other: NodeLike, fn: Callable[[Any, Any], Any], name: str) -> "DNode":
        return DNode(fn, ensure_node(other), self, name=name)

    def __add__(self, other: NodeLike) -> "DNode": return self._binop(other, lambda a, b: a + b, "add")
    def __radd__(self, other: NodeLike) -> "DNode": return self._rbinop(other, lambda a, b: a + b, "radd")
    def __sub__(self, other: NodeLike) -> "DNode": return self._binop(other, lambda a, b: a - b, "sub")
    def __rsub__(self, other: NodeLike) -> "DNode": return self._rbinop(other, lambda a, b: a - b, "rsub")
    def __mul__(self, other: NodeLike) -> "DNode": return self._binop(other, lambda a, b: a * b, "mul")
    def __rmul__(self, other: NodeLike) -> "DNode": return self._rbinop(other, lambda a, b: a * b, "rmul")
    def __truediv__(self, other: NodeLike) -> "DNode": return self._binop(other, lambda a, b: a / b, "div")
    def __rtruediv__(self, other: NodeLike) -> "DNode": return self._rbinop(other, lambda a, b: a / b, "rdiv")
    def __lt__(self, other: NodeLike) -> "DNode": return self._binop(other, lambda a, b: a < b, "lt")
    def __le__(self, other: NodeLike) -> "DNode": return self._binop(other, lambda a, b: a <= b, "le")
    def __gt__(self, other: NodeLike) -> "DNode": return self._binop(other, lambda a, b: a > b, "gt")
    def __ge__(self, other: NodeLike) -> "DNode": return self._binop(other, lambda a, b: a >= b, "ge")
    def __neg__(self) -> "DNode": return DNode(lambda x: -x, self, name="neg")

    def __eq__(self, other: object) -> bool:  # type: ignore[override]
        raise TypeError("Use .eq() or deq() for reactive equality.")

    def __ne__(self, other: object) -> bool:  # type: ignore[override]
        raise TypeError("Use .ne() or dne() for reactive inequality.")


class DConst(DBase):
    def __init__(self, value: Any) -> None:
        super().__init__()
        self._value = value

    def get(self) -> Any:
        return self._value

    def _peek(self) -> Any:
        return self._value


class DValue(DBase):
    def __init__(self, value: Any, name: Optional[str] = None, tol: float = 1e-12, compare: str = "deep"):
        super().__init__()
        if compare not in {"deep", "identity", "shallow", "scalar", "always", "auto"}:
            raise ValueError("compare must be 'deep', 'identity', 'shallow', 'scalar', 'always', or 'auto'")
        self._value = _snapshot_value(value)
        self.name = name
        self.tol = tol
        self.compare = compare

    def bind_runtime(self, runtime) -> "DValue":
        self._set_runtime(runtime)
        runtime.register_source(self)
        return self

    def get(self) -> Any:
        return _snapshot_value(self._value)

    def _peek(self) -> Any:
        return self._value

    def sync(self) -> bool:
        return False

    def _changed(self, value: Any) -> bool:
        compare = self.compare
        if compare == "auto":
            compare = "scalar" if _is_numeric_scalar(self._value) and _is_numeric_scalar(value) else "identity"
        if compare == "always":
            return True
        if compare == "identity":
            return self._value is not value
        if compare == "shallow":
            return not _shallow_values_equal(self._value, value)
        if compare == "scalar":
            if not (_is_numeric_scalar(self._value) and _is_numeric_scalar(value)):
                raise TypeError("compare='scalar' requires numeric scalar values.")
            return abs(float(value) - float(self._value)) > self.tol
        if _is_numeric_scalar(self._value) and _is_numeric_scalar(value):
            return abs(float(value) - float(self._value)) > self.tol
        return not _values_equal(self._value, value)

    def set(self, value: Any) -> "DValue":
        if self._changed(value):
            self._value = _snapshot_value(value)
            self._bump_version()
            runtime = self.runtime
            if runtime is not None:
                runtime.flush()
        else:
            self._value = _snapshot_value(value)
        return self

    def _set_fast(self, value: Any) -> "DValue":
        self._value = value
        self._bump_version()
        runtime = self.runtime
        if runtime is not None:
            runtime.flush()
        return self

    def animate_to(self, value: Any, **kwargs) -> DValueAnimation:
        return DValueAnimation(self, value, **kwargs)

    @property
    def animate(self) -> _DValueAnimateProxy:
        return _DValueAnimateProxy(self)

    def dispose(self) -> None:
        runtime = self.runtime
        if runtime is not None:
            runtime.unregister_source(self)
        super().dispose()


class DNode(DBase):
    def __init__(self, fn: Callable[..., Any], *deps: DBase, name: Optional[str] = None):
        super().__init__()
        self.fn = fn
        self.deps: Tuple[DBase, ...] = deps
        self.name = name
        self._dirty = True
        self._cached_value = None
        self._cached_versions = tuple(-1 for _ in deps)
        for dep in deps:
            dep._register_dependent(self)
        runtime = next((dep.runtime for dep in deps if dep.runtime is not None), None)
        if runtime is not None:
            self.bind_runtime(runtime)

    def bind_runtime(self, runtime) -> "DNode":
        self._set_runtime(runtime)
        runtime.register_node(self)
        return self

    def _mark_dirty(self) -> None:
        if self._dirty:
            return
        self._dirty = True
        self._version += 1
        runtime = self.runtime
        if runtime is not None:
            runtime.mark_node_dirty(self)
        self._invalidate_dependents()
        self._notify_render_dependents()

    def get(self) -> Any:
        versions = tuple(dep.version for dep in self.deps)
        if self._dirty or versions != self._cached_versions:
            self._cached_value = _snapshot_value(self.fn(*[dep.get() for dep in self.deps]))
            self._cached_versions = versions
            self._dirty = False
        return self._cached_value

    def _peek(self) -> Any:
        versions = tuple(dep.version for dep in self.deps)
        if self._dirty or versions != self._cached_versions:
            self._cached_value = _snapshot_value(self.fn(*[dep.get() for dep in self.deps]))
            self._cached_versions = versions
            self._dirty = False
        return self._cached_value

    def _recompute_if_needed(self) -> None:
        if self._dirty or tuple(dep.version for dep in self.deps) != self._cached_versions:
            self.get()

    def dispose(self) -> None:
        runtime = self.runtime
        if runtime is not None:
            runtime.unregister_node(self)
        for dep in self.deps:
            dep._dependents.discard(self)
        self.deps = tuple()
        self._dirty = False
        self._cached_value = None
        self._cached_versions = tuple()
        super().dispose()


class DState:
    def __init__(self, **values: Any):
        self._values = {key: DValue(value, name=key) for key, value in values.items()}

    def bind_runtime(self, runtime) -> "DState":
        for value in self._values.values():
            value.bind_runtime(runtime)
        return self

    def __getattr__(self, name: str) -> DValue:
        if name in self._values:
            return self._values[name]
        raise AttributeError(name)

    def value(self, name: str) -> DValue:
        return self._values[name]

    def set(self, **targets: Any) -> "DState":
        runtime = next((value.runtime for value in self._values.values() if value.runtime is not None), None)
        if runtime is None:
            for key, value in targets.items():
                self._values[key].set(value)
        else:
            with runtime.batch():
                for key, value in targets.items():
                    self._values[key].set(value)
        return self

    def _set_fast_many(self, targets: dict[str, Any]) -> "DState":
        for key, value in targets.items():
            self._values[key]._set_fast(value)
        return self

    @property
    def animate(self) -> _DStateAnimateProxy:
        return _DStateAnimateProxy(self)

    def animate_to(self, **targets: Any) -> DStateAnimation:
        return DStateAnimation(self, targets)

    def anim(self, **targets: Any):
        return [self._values[key].animate_to(value) for key, value in targets.items()]

    def keys(self):
        return self._values.keys()

    def values(self):
        return self._values.values()

    def items(self):
        return self._values.items()

    def dispose(self) -> None:
        for value in list(self._values.values()):
            value.dispose()
        self._values.clear()


def ensure_node(value: NodeLike) -> DBase:
    return value if isinstance(value, DBase) else DConst(value)


def lift(fn: Callable[..., Any], *deps: NodeLike, name: Optional[str] = None) -> DNode:
    """Create a derived reactive value from other values.

    `lift(...)` is the main way to compute a new reactive value from values
    created by `self.state(...)` or from other lifted values.

    The function is called with the current dependency values. The returned
    value is cached and recomputed when one of the dependencies changes.

    Examples
    --------
    ```python
    x = self.state(0)
    y = lift(lambda x_value: x_value * x_value, x)
    dot = d.Dot([x, y, 0])
    ```

    Normal Python values may be passed as dependencies too, but only reactive
    dependencies from `self.state(...)` or `lift(...)` can trigger recomputes.
    """
    return DNode(fn, *[ensure_node(dep) for dep in deps], name=name)


def deq(a: NodeLike, b: NodeLike, name: Optional[str] = None) -> DNode:
    return lift(lambda x, y: x == y, a, b, name=name or "eq")


def dne(a: NodeLike, b: NodeLike, name: Optional[str] = None) -> DNode:
    return lift(lambda x, y: x != y, a, b, name=name or "ne")
