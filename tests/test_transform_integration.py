import numpy as np
import pytest

from manim_stateflow import DRuntime, DState, d, jump, lift
from manim_stateflow._compat import Dot, Line, Mobject, ReplacementTransform, Transform


class RecordingTransform(Transform):
    calls = []

    def __init__(self, mobject, target_mobject, **kwargs):
        type(self).calls.append((mobject, target_mobject))
        super().__init__(mobject, target_mobject, **kwargs)


class OtherRecordingTransform(RecordingTransform):
    calls = []


class ReplacementLikeTransform(RecordingTransform):
    calls = []

    def __init__(self, mobject, target_mobject, **kwargs):
        super().__init__(mobject, target_mobject, **kwargs)
        self.replace_mobject_with_target_in_scene = True


def _recorded_mobjects(transform_cls):
    return [mobject for mobject, _target in transform_cls.calls]


def _animation_mobjects(animation):
    if hasattr(animation, "animations"):
        result = []
        for child in animation.animations:
            result.extend(_animation_mobjects(child))
        return result
    if hasattr(animation, "mobject"):
        return [animation.mobject]
    return []


def test_transform_using_auto_targets_dependents_once_and_skips_unrelated():
    runtime = DRuntime().activate()
    state = DState(x=0.0, y=0.0).bind_runtime(runtime)
    x_dot = d.Dot(lift(lambda x: np.array([x, 0.0, 0.0]), state.x))
    y_dot = d.Dot(lift(lambda y: np.array([0.0, y, 0.0]), state.y))

    anim = state.animate.transform(x=2.0).using({})

    transformed = _animation_mobjects(anim)
    assert transformed.count(x_dot) == 1
    assert y_dot not in transformed

    anim.begin()
    anim.finish()

    assert np.allclose(x_dot.get_center(), [2.0, 0.0, 0.0])
    assert np.allclose(y_dot.get_center(), [0.0, 0.0, 0.0])
    runtime.close()


def test_transform_using_dedupes_multi_field_dependents_and_prefers_explicit_transition():
    runtime = DRuntime().activate()
    state = DState(x=0.0, y=0.0).bind_runtime(runtime)
    shared = d.Dot(lift(lambda x, y: np.array([x, y, 0.0]), state.x, state.y))
    x_only = d.Dot(lift(lambda x: np.array([x, 0.0, 0.0]), state.x))

    RecordingTransform.calls = []
    OtherRecordingTransform.calls = []
    anim = state.animate.transform(x=1.0, y=2.0).using(
        {shared: OtherRecordingTransform},
    )

    assert _recorded_mobjects(OtherRecordingTransform) == [shared]
    transformed = _animation_mobjects(anim)
    assert transformed.count(shared) == 1
    assert transformed.count(x_only) == 1

    anim.begin()
    anim.finish()

    assert np.allclose(shared.get_center(), [1.0, 2.0, 0.0])
    assert np.allclose(x_only.get_center(), [1.0, 0.0, 0.0])
    runtime.close()


def test_transform_using_jump_sequence_drops_duplicate_stages_and_latches_fields():
    runtime = DRuntime().activate()
    state = DState(x=0.0, y=0.0).bind_runtime(runtime)
    point = d.Dot(lift(lambda x, y: np.array([x, y, 0.0]), state.x, state.y))

    anim = state.animate.transform(
        x=jump(1.0, 1.0, 2.0, 2.0, 3.0),
        y=jump(10.0, 20.0),
    ).using({})

    assert len(anim.animations) == 4
    assert state.x.get() == 0.0
    assert state.y.get() == 0.0

    anim.begin()
    anim.finish()

    assert state.x.get() == pytest.approx(3.0)
    assert state.y.get() == pytest.approx(20.0)
    assert np.allclose(point.get_center(), [3.0, 20.0, 0.0])
    runtime.close()


def test_transform_using_secant_regression_keeps_fixed_point_and_live_dependents():
    runtime = DRuntime().activate()
    state = DState(x=1.0, dx=2.0).bind_runtime(runtime)

    fx = lift(lambda x: np.array([x, x * x, 0.0]), state.x)
    fxpdx = lift(lambda x, dx: np.array([x + dx, (x + dx) * (x + dx), 0.0]), state.x, state.dx)

    fixed_dot = d.call(lambda point: Dot(point, radius=0.08), fx)
    moving_dot = d.call(lambda point: Dot(point, radius=0.1), fxpdx)
    true_segment = d.call(lambda p1, p2: Line(p1, p2), fx, fxpdx)
    secant_line = d.call(lambda p1, p2: Line(p1, p2).set_length(8.0), fx, fxpdx)

    initial_fixed = fixed_dot.get_center().copy()
    initial_moving = moving_dot.get_center().copy()
    initial_renderers = len(list(runtime._renderers))
    initial_effects = len(list(runtime._effects))

    RecordingTransform.calls = []
    ReplacementLikeTransform.calls = []
    anim = state.animate.transform(dx=jump(2.0, 1.0, 0.5, 0.2, 0.01)).using(
        {
            true_segment: RecordingTransform,
            secant_line: ReplacementLikeTransform,
        }
    )

    anim.begin()
    anim.interpolate(0.4)

    assert np.allclose(fixed_dot.get_center(), initial_fixed)
    assert not np.allclose(moving_dot.get_center(), initial_moving)

    anim.finish()

    assert np.allclose(fixed_dot.get_center(), [1.0, 1.0, 0.0])
    assert np.allclose(moving_dot.get_center(), [1.01, 1.0201, 0.0], atol=1e-6)
    assert getattr(moving_dot, "_dreactive_renderer", None) is not None
    assert getattr(true_segment, "_dreactive_renderer", None) is not None
    assert getattr(secant_line, "_dreactive_renderer", None) is not None
    assert len(list(runtime._renderers)) == initial_renderers
    assert len(list(runtime._effects)) == initial_effects
    assert not runtime._dirty_renderers
    assert not runtime._dirty_effects
    runtime.close()
