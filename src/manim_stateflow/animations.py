"""Reactive animation primitives and state transform orchestration.

This module owns ``jump(...)``, reactive value/state animation classes, and the
``state.animate.transform(...).using(...)`` machinery that coordinates Manim
transforms with reactive state updates.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional, Tuple

import numpy as np

from ._colors import make_hex_color_resolver
from ._compat import Animation, AnimationGroup, Mobject, Succession, Transform
from ._values import is_numeric_scalar as _is_numeric_scalar
from ._values import values_equal as _values_equal


@dataclass(frozen=True)
class Jump:
    values: Tuple[Any, ...]


def jump(*values: Any) -> Jump:
    """Mark animation targets as discrete values.

    Use ``jump(value)`` when a value should switch at the end of an animation,
    and ``jump(v1, v2, ...)`` when a value should step through a sequence.
    """

    if not values:
        raise TypeError("jump requires at least one value.")
    return Jump(tuple(values))


def _resolve_final_animation_value(target: Any) -> Any:
    if isinstance(target, Jump):
        return target.values[-1]
    return target


def _alpha_for_target(target: Any, raw_alpha: float, eased_alpha: float, *, ease_jump: bool = False) -> float:
    if isinstance(target, Jump) and not ease_jump:
        return raw_alpha
    return eased_alpha


def _make_animation_resolver(start: Any, target: Any) -> Callable[[float], Any]:
    if isinstance(target, Jump):
        if len(target.values) == 1:
            final_value = target.values[0]
            return lambda alpha: start if alpha < 1 else final_value

        values = target.values
        value_count = len(values)
        return lambda alpha: values[min(int(alpha * value_count), value_count - 1)]

    if _is_numeric_scalar(start) and _is_numeric_scalar(target):
        start_value = float(start)
        delta = float(target) - start_value
        return lambda alpha: start_value + delta * alpha

    color_resolver = make_hex_color_resolver(start, target)
    if color_resolver is not None:
        return color_resolver

    if isinstance(start, np.ndarray) or isinstance(target, np.ndarray):
        start_arr = np.array(start)
        end_arr = np.array(target)
        if start_arr.shape != end_arr.shape:
            raise TypeError("Cannot interpolate arrays with different shapes. Use jump(...) for discrete changes.")
        if not np.issubdtype(start_arr.dtype, np.number) or not np.issubdtype(end_arr.dtype, np.number):
            raise TypeError("Cannot interpolate nonnumeric arrays. Use jump(...) for discrete changes.")
        delta = end_arr - start_arr
        return lambda alpha: start_arr + delta * alpha

    if isinstance(start, (list, tuple)) and isinstance(target, (list, tuple)):
        start_arr = np.array(start)
        end_arr = np.array(target)
        if start_arr.shape != end_arr.shape:
            raise TypeError("Cannot interpolate sequences with different shapes. Use jump(...) for discrete changes.")
        if not np.issubdtype(start_arr.dtype, np.number) or not np.issubdtype(end_arr.dtype, np.number):
            raise TypeError("Cannot interpolate nonnumeric sequences. Use jump(...) for discrete changes.")
        delta = end_arr - start_arr
        if isinstance(start, tuple):
            return lambda alpha: tuple((start_arr + delta * alpha).tolist())
        return lambda alpha: (start_arr + delta * alpha).tolist()

    raise TypeError(
        f"Cannot interpolate {type(start).__name__} to {type(target).__name__}. "
        "Wrap the target in jump(...) for a discrete change."
    )


class _AnimationProbe(Mobject):
    pass


class _RateFuncOverrideMixin:
    def _init_rate_func_tracking(self) -> None:
        self._track_rate_func_overrides = False
        self._rate_func_overridden = False

    def _start_rate_func_tracking(self) -> None:
        self._track_rate_func_overrides = True

    @property
    def _has_rate_func_override(self) -> bool:
        return bool(getattr(self, "_rate_func_overridden", False))

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "rate_func" and getattr(self, "_track_rate_func_overrides", False):
            object.__setattr__(self, "_rate_func_overridden", True)
        super().__setattr__(name, value)


def _replace_animation_target_state(mob: Mobject, source: Mobject) -> None:
    preserved = {
        key: value
        for key, value in vars(mob).items()
        if key in {"_dreactive_renderer", "updaters"} or key.startswith("_dreactive_effect_")
    }
    try:
        mob.become(source)
        mob.__dict__.update(
            {
                key: value
                for key, value in vars(source).items()
                if key not in {"points", "submobjects", "updaters"}
            }
        )
    except NotImplementedError:
        mob.__dict__.update(vars(source))
    mob.__dict__.update(preserved)


class DValueAnimation(_RateFuncOverrideMixin, Animation):
    def __init__(self, value: Any, target: Any, rate_func: Optional[Callable[[float], float]] = None, **kwargs) -> None:
        self._init_rate_func_tracking()
        self.value = value
        self.target = target
        self._local_rate_func = rate_func
        self.start_value = value.get()
        self._resolver: Callable[[float], Any] = lambda _alpha: self.start_value
        self._last_alpha: Optional[float] = None
        if rate_func is not None and "rate_func" not in kwargs:
            kwargs["rate_func"] = lambda alpha: alpha
        super().__init__(_AnimationProbe(), **kwargs)
        self._start_rate_func_tracking()

    def begin(self):
        self.start_value = self.value.get()
        try:
            self._resolver = _make_animation_resolver(self.start_value, self.target)
        except TypeError as error:
            self._resolver = lambda _alpha, error=error: (_ for _ in ()).throw(error)
        self._last_alpha = None
        return None

    def interpolate_mobject(self, alpha: float) -> None:
        raw_alpha = float(alpha)
        if self._local_rate_func is not None:
            eased_alpha = float(self._local_rate_func(raw_alpha))
        else:
            eased_alpha = float(self.rate_func(raw_alpha))
        alpha = _alpha_for_target(
            self.target,
            raw_alpha,
            eased_alpha,
            ease_jump=self._local_rate_func is not None or self._has_rate_func_override,
        )
        if alpha == self._last_alpha:
            return
        self._last_alpha = alpha
        self.value._set_fast(self._resolver(alpha))

    def finish(self):
        self.interpolate_mobject(1.0)
        finish = getattr(super(), "finish", None)
        if finish is not None:
            try:
                return finish()
            except TypeError:
                return None
        return None


class DStateAnimation(_RateFuncOverrideMixin, Animation):
    def __init__(self, state: Any, targets: dict[str, Any], **kwargs) -> None:
        self._init_rate_func_tracking()
        self.state = state
        self.targets = targets
        self.start_values: dict[str, Any] = {}
        self._resolvers: dict[str, Callable[[float], Any]] = {}
        self._runtime = None
        self._last_alpha: Optional[float] = None
        super().__init__(_AnimationProbe(), **kwargs)
        self._start_rate_func_tracking()

    def begin(self):
        self.start_values = {key: self.state.value(key).get() for key in self.targets}
        self._resolvers = {}
        for key, target in self.targets.items():
            try:
                self._resolvers[key] = _make_animation_resolver(self.start_values[key], target)
            except TypeError as error:
                self._resolvers[key] = lambda _alpha, error=error: (_ for _ in ()).throw(error)
        self._runtime = next((value.runtime for value in self.state.values() if value.runtime is not None), None)
        self._last_alpha = None
        return None

    def interpolate_mobject(self, alpha: float) -> None:
        raw_alpha = float(alpha)
        eased_alpha = float(self.rate_func(raw_alpha))
        if eased_alpha == self._last_alpha:
            return
        self._last_alpha = eased_alpha
        updates = {
            key: resolver(_alpha_for_target(self.targets[key], raw_alpha, eased_alpha, ease_jump=self._has_rate_func_override))
            for key, resolver in self._resolvers.items()
        }
        if self._runtime is None:
            self.state._set_fast_many(updates)
        else:
            with self._runtime.batch():
                self.state._set_fast_many(updates)

    def finish(self):
        self.interpolate_mobject(1.0)
        finish = getattr(super(), "finish", None)
        if finish is not None:
            try:
                return finish()
            except TypeError:
                return None
        return None


class _DValueAnimateProxy:
    def __init__(self, value: Any) -> None:
        self.value = value

    def to(self, target: Any) -> DValueAnimation:
        return self.value.animate_to(target)


class _DStateAnimateProxy:
    def __init__(self, state: Any) -> None:
        self.state = state

    def to(self, **targets: Any) -> DStateAnimation:
        return DStateAnimation(self.state, targets)

    def transform(self, **updates: Any):
        targets = updates.pop("targets", None)
        transition = updates.pop("transition", Transform)
        plan = _DStateTransformPlan(self, updates)
        if targets is not None:
            return plan.using(targets=targets, transition=transition)
        return plan

    def _transform_using(self, *, targets, transition=Transform, **updates: Any):
        if any(isinstance(target, Jump) for target in updates.values()):
            return self._transform_using_jump_sequence(targets=targets, transition=transition, **updates)
        normalized_updates = {key: _resolve_final_animation_value(target) for key, target in updates.items()}
        return self._transform_using_single(targets=targets, transition=transition, **normalized_updates)

    def _transform_using_single(self, *, targets, transition=Transform, **updates: Any):
        target_map = self._expanded_target_transition_map(targets, transition, updates)
        start_copies = [(mob, mob.copy(), target_transition) for mob, target_transition in target_map.items()]
        runtime = next((value.runtime for value in self.state.values() if value.runtime is not None), None)
        final_updates = dict(updates)
        if runtime is None:
            self.state.set(**final_updates)
        else:
            with runtime.batch():
                self.state.set(**final_updates)
            runtime.flush()

        animations = []
        final_states = []
        for mob, start_copy, target_transition in start_copies:
            end_copy = mob.copy()
            _replace_animation_target_state(mob, start_copy)
            animation = target_transition(mob, end_copy)
            if hasattr(animation, "replace_mobject_with_target_in_scene"):
                animation.replace_mobject_with_target_in_scene = False
            animations.append(animation)
            final_states.append((mob, end_copy))
        return _DStateTransformAnimation(animations, final_states)

    def _transform_using_jump_sequence(self, *, targets, transition=Transform, **updates: Any):
        runtime = next((value.runtime for value in self.state.values() if value.runtime is not None), None)
        target_map = self._expanded_target_transition_map(targets, transition, updates)
        original_state = {key: self.state.value(key).get() for key in updates}
        original_mobs = {mob: mob.copy() for mob in target_map}
        stage_updates_list = self._jump_stage_updates(original_state, updates)

        stage_snapshots = []
        for stage_updates in stage_updates_list:
            if runtime is None:
                self.state.set(**stage_updates)
            else:
                with runtime.batch():
                    self.state.set(**stage_updates)
            stage_snapshots.append({mob: mob.copy() for mob in target_map})

        if runtime is None:
            self.state.set(**original_state)
        else:
            with runtime.batch():
                self.state.set(**original_state)
        for mob, snapshot in original_mobs.items():
            _replace_animation_target_state(mob, snapshot)

        segments = []
        for stage_snapshots_for_targets in stage_snapshots:
            segment_animations = []
            for mob, target_transition in target_map.items():
                animation = target_transition(mob, stage_snapshots_for_targets[mob].copy())
                if hasattr(animation, "replace_mobject_with_target_in_scene"):
                    animation.replace_mobject_with_target_in_scene = False
                segment_animations.append(animation)
            segments.append(AnimationGroup(*segment_animations))
        return _DStateJumpTransformSequence(
            segments,
            self.state,
            stage_updates_list[-1],
            runtime=runtime,
        )

    def _target_transition_pairs(self, targets, transition):
        if isinstance(targets, dict):
            pairs = []
            for target_or_group, target_transition in targets.items():
                resolved_transition = target_transition if target_transition is not None else transition
                if isinstance(target_or_group, tuple):
                    pairs.extend((mob, resolved_transition) for mob in target_or_group)
                else:
                    pairs.append((target_or_group, resolved_transition))
            return pairs
        return [(mob, transition) for mob in targets]

    def _expanded_target_transition_map(self, targets, transition, updates: dict[str, Any]) -> dict[Mobject, Any]:
        mapping = {
            mob: target_transition
            for mob, target_transition in self._target_transition_pairs(targets, transition)
        }
        for mob in self._auto_target_mobjects(updates):
            mapping.setdefault(mob, transition)
        return mapping

    def _auto_target_mobjects(self, updates: dict[str, Any]) -> list[Mobject]:
        seen_nodes: set[int] = set()
        seen_mobjects: set[int] = set()
        ordered: list[Mobject] = []

        def add_mobject(mob: Mobject | None):
            if mob is None or id(mob) in seen_mobjects:
                return
            seen_mobjects.add(id(mob))
            ordered.append(mob)

        def walk(node: Any):
            if id(node) in seen_nodes:
                return
            seen_nodes.add(id(node))
            for dependent in tuple(getattr(node, "_render_dependents", ())):
                mob = getattr(dependent, "mob", None)
                if mob is None:
                    target = getattr(dependent, "target", None)
                    if isinstance(target, Mobject):
                        mob = target
                if isinstance(mob, Mobject):
                    add_mobject(mob)
            for dep in tuple(getattr(node, "_dependents", ())):
                walk(dep)

        for key in updates:
            walk(self.state.value(key))
        return ordered

    def _jump_stage_updates(self, original_state: dict[str, Any], updates: dict[str, Any]) -> list[dict[str, Any]]:
        stage_lists: dict[str, list[Any]] = {}
        max_stages = 1
        for key, target in updates.items():
            if isinstance(target, Jump):
                values = list(target.values)
            else:
                values = [target]
            stage_lists[key] = values
            max_stages = max(max_stages, len(values))

        stages: list[dict[str, Any]] = []
        previous = dict(original_state)
        for index in range(max_stages):
            stage = {
                key: values[min(index, len(values) - 1)]
                for key, values in stage_lists.items()
            }
            if any(not _values_equal(stage[key], previous[key]) for key in stage):
                stages.append(stage)
                previous = dict(stage)
        return stages


class _DStateTransformPlan:
    def __init__(self, proxy: _DStateAnimateProxy, updates: dict[str, Any]) -> None:
        self._proxy = proxy
        self._updates = dict(updates)

    def using(self, targets, transition=Transform):
        return self._proxy._transform_using(targets=targets, transition=transition, **self._updates)


class _DStateTransformAnimation(_RateFuncOverrideMixin, AnimationGroup):
    def __init__(
        self,
        animations: list[Animation],
        final_states: list[tuple[Mobject, Mobject]],
        *,
        state: Any | None = None,
        updates: dict[str, Any] | None = None,
        runtime=None,
    ) -> None:
        self._init_rate_func_tracking()
        self._final_states = final_states
        self._state = state
        self._updates = dict(updates or {})
        self._runtime = runtime
        self._start_values: dict[str, Any] = {}
        self._resolvers: dict[str, Callable[[float], Any]] = {}
        self._last_alpha: Optional[float] = None
        super().__init__(*animations)
        self._start_rate_func_tracking()

    @classmethod
    def for_jump_updates(
        cls,
        state: Any,
        updates: dict[str, Any],
        *,
        animations: list[Animation] | None = None,
        runtime=None,
    ) -> "_DStateTransformAnimation":
        return cls(list(animations or []), [], state=state, updates=updates, runtime=runtime)

    def begin(self):
        if self._state is not None:
            self._start_values = {key: self._state.value(key).get() for key in self._updates}
            self._resolvers = {}
            for key, target in self._updates.items():
                try:
                    self._resolvers[key] = _make_animation_resolver(self._start_values[key], target)
                except TypeError as error:
                    self._resolvers[key] = lambda _alpha, error=error: (_ for _ in ()).throw(error)
            self._last_alpha = None
            return None
        begin = getattr(super(), "begin", None)
        if begin is not None:
            return begin()
        return None

    def interpolate_mobject(self, alpha: float) -> None:
        if self._state is not None:
            raw_alpha = float(alpha)
            eased_alpha = float(self.rate_func(raw_alpha))
            if eased_alpha == self._last_alpha:
                return
            self._last_alpha = eased_alpha
            resolved = {
                key: resolver(_alpha_for_target(self._updates[key], raw_alpha, eased_alpha, ease_jump=self._has_rate_func_override))
                for key, resolver in self._resolvers.items()
            }
            if self._runtime is None:
                self._state._set_fast_many(resolved)
            else:
                with self._runtime.batch():
                    self._state._set_fast_many(resolved)
            return None
        interpolate = getattr(super(), "interpolate_mobject", None)
        if interpolate is not None and self.animations:
            return interpolate(alpha)
        return None

    def interpolate(self, alpha: float) -> None:
        if self._state is not None:
            return self.interpolate_mobject(alpha)
        interpolate = getattr(super(), "interpolate", None)
        if interpolate is not None:
            return interpolate(alpha)
        return None

    def finish(self):
        if self._state is not None:
            self.interpolate_mobject(1.0)
            return None
        finish = getattr(super(), "finish", None)
        if finish is not None:
            try:
                finish()
            except TypeError:
                pass
        for mob, final_state in self._final_states:
            _replace_animation_target_state(mob, final_state)


class _DStateJumpTransformSequence(Succession):
    def __init__(self, animations: list[Animation], state: Any, final_updates: dict[str, Any], *, runtime=None) -> None:
        self._state = state
        self._final_updates = dict(final_updates)
        self._runtime = runtime
        self.scene = None
        super().__init__(*animations)

    def finish(self):
        finish = getattr(super(), "finish", None)
        if finish is not None:
            try:
                finish()
            except TypeError:
                pass
        if self._runtime is None:
            self._state.set(**self._final_updates)
        else:
            with self._runtime.batch():
                self._state.set(**self._final_updates)
