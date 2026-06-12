import numpy as np
import pytest

from manim_stateflow import DRuntime, DState, ReactiveScene, d, lift
from manim_stateflow._compat import Dot, Mobject, UP, RIGHT
from manim_stateflow.effects import DApplyEffect, DMethodEffect
from manim_stateflow.scene import dispose_reactive_tree


def test_next_to_runs_after_anchor_render_updates():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    point = lift(lambda x: np.array([x, 0, 0]), state.x)
    dot = d.Dot(point)
    label = Mobject().d.next_to(dot, UP, buff=0.5)
    state.x.set(2)
    assert np.allclose(label.get_center(), [2, 0.5, 0])
    runtime.close()


def test_text_label_and_halo_follow_reactive_dot_geometry():
    manim = pytest.importorskip("manim")
    runtime = DRuntime().activate()
    state = DState(x=-3).bind_runtime(runtime)
    point = lift(lambda x: np.array([x, 0, 0]), state.x)
    dot = d.Dot(point, color=manim.YELLOW)
    label = manim.Text("follow", font_size=28).d.next_to(dot, manim.UP, buff=0.2)
    halo = manim.Circle(radius=0.3, color=manim.YELLOW).d.move_to(dot)

    runtime.flush()
    state.x.set(3)

    assert np.allclose(dot.get_center(), [3, 0, 0])
    assert np.isclose(label.get_center()[0], dot.get_center()[0])
    assert label.get_center()[1] > dot.get_center()[1]
    assert np.allclose(halo.get_center(), dot.get_center())
    runtime.close()


def test_text_label_next_to_keeps_stable_geometry_during_value_animation():
    manim = pytest.importorskip("manim")
    runtime = DRuntime().activate()
    state = DState(x=-3).bind_runtime(runtime)
    point = lift(lambda x: np.array([x, 0, 0]), state.x)
    dot = d.Dot(point, color=manim.YELLOW)
    label = manim.Text("follow", font_size=28)
    original_height = label.height
    label.d.next_to(dot, manim.UP)

    runtime.flush()
    assert np.isclose(label.height, original_height)

    animation = state.x.animate_to(3)
    animation.begin()
    for alpha in (0, 0.25, 0.5, 0.75, 1):
        animation.interpolate_mobject(alpha)
        runtime.step()
        assert np.isclose(label.height, original_height)
        assert np.isclose(label.get_center()[0], dot.get_center()[0])
        assert label.get_center()[1] > dot.get_center()[1]
    animation.finish()
    runtime.close()


def test_chained_object_relations_update_in_order():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    a = d.Dot(lift(lambda x: np.array([x, 0, 0]), state.x))
    b = Mobject().d.next_to(a, RIGHT, buff=1)
    c = Mobject().d.next_to(b, RIGHT, buff=1)
    state.x.set(3)
    assert np.allclose(b.get_center(), [4, 0, 0])
    assert np.allclose(c.get_center(), [5, 0, 0])
    runtime.close()


def test_method_effect_is_thin_apply_effect_wrapper():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    mob = Mobject().d.move_to([state.x, 0, 0])
    effect = next(mob.d.effects())

    assert isinstance(effect, DMethodEffect)
    assert isinstance(effect, DApplyEffect)
    state.x.set(2)
    assert np.allclose(mob.get_center(), [2, 0, 0])
    runtime.close()


def test_anchor_movement_marks_dependent_method_effect_dirty():
    runtime = DRuntime().activate()
    anchor = Dot()
    target = Mobject().d.next_to(anchor, UP, buff=0.5)
    effect = next(target.d.effects())

    runtime.flush()
    anchor.shift(np.array([2, 0, 0]))
    runtime.mark_object_changed(anchor)

    assert effect._dirty
    assert id(effect) in runtime._dirty_effects
    runtime.flush()
    assert np.allclose(target.get_center(), [2, 0.5, 0])
    runtime.close()


def test_object_effect_can_follow_normal_anchor_after_runtime_step():
    runtime = DRuntime().activate()
    anchor = Dot()
    label = Mobject().d.next_to(anchor, UP, buff=0.5)

    runtime.flush()
    anchor.shift(np.array([2, 0, 0]))
    runtime.mark_object_changed(anchor)
    runtime.step()

    assert np.allclose(label.get_center(), [2, 0.5, 0])
    runtime.close()


def test_reactive_kwargs_are_resolved():
    runtime = DRuntime().activate()
    state = DState(x=0, buff=2).bind_runtime(runtime)
    dot = d.Dot(lift(lambda x: np.array([x, 0, 0]), state.x))
    label = Mobject().d.next_to(dot, RIGHT, buff=state.buff)
    runtime.flush()
    assert np.allclose(label.get_center(), [2, 0, 0])
    state.buff.set(3)
    assert np.allclose(label.get_center(), [3, 0, 0])
    runtime.close()


def test_method_effect_resolves_nested_reactive_arguments():
    runtime = DRuntime().activate()
    state = DState(x=0, y=1).bind_runtime(runtime)
    mob = Mobject().d.move_to([state.x, state.y, 0])

    runtime.flush()
    assert np.allclose(mob.get_center(), [0, 1, 0])
    state.set(x=2, y=3)
    assert np.allclose(mob.get_center(), [2, 3, 0])
    runtime.close()


def test_method_effect_resolves_nested_reactive_kwargs():
    runtime = DRuntime().activate()
    state = DState(opacity=0.25).bind_runtime(runtime)
    seen = []

    def record(self, **kwargs):
        seen.append(kwargs)
        return self

    mob = Mobject()
    mob.record = record.__get__(mob, Mobject)
    mob.d.record(style={"opacity": state.opacity})

    runtime.flush()
    assert seen[-1] == {"style": {"opacity": 0.25}}
    state.opacity.set(0.75)
    assert seen[-1] == {"style": {"opacity": 0.75}}
    runtime.close()


def test_set_value_method_effect_updates():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    number = Mobject().d.set_value(state.x)
    state.x.set(7)
    assert number.get_value() == 7
    runtime.close()


def test_apply_effect_receives_latest_dependency_values_once_per_flush():
    runtime = DRuntime().activate()
    state = DState(x=0, y=0).bind_runtime(runtime)
    calls = []
    mob = Mobject().d.apply(lambda target, x, y: calls.append((x, y)), state.x, state.y)

    runtime.flush()
    calls.clear()
    state.set(x=2, y=3)
    assert calls == [(2, 3)]
    assert mob is not None
    runtime.close()


def test_apply_effect_registers_dependency_once():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    mob = Mobject().d.apply(lambda _target, _x: None, state.x)
    effect = next(mob.d.effects())

    dependents = list(state.x._render_dependents)
    assert dependents == [effect]
    runtime.close()


def test_on_frame_runs_every_mobject_update_with_latest_dependency_values():
    runtime = DRuntime().activate()
    state = DState(speed=2).bind_runtime(runtime)
    calls = []
    mob = Mobject().d.on_frame(lambda target, dt, speed: calls.append((dt, speed)), state.speed)

    mob.update(0.1)
    state.speed.set(3)
    mob.update(0.2)

    assert calls == [(0.1, 2), (0.2, 3)]
    runtime.close()


def test_on_frame_pause_resume_and_dispose_are_lifecycle_managed():
    runtime = DRuntime().activate()
    calls = []
    mob = Mobject().d.on_frame(lambda target, dt: calls.append(dt))
    user_updater = lambda target, dt: calls.append("user")
    mob.add_updater(user_updater)

    assert len(mob.updaters) == 2
    mob.update(0.1)
    mob.d.pause()
    mob.update(0.2)
    mob.d.resume()
    mob.update(0.3)

    runtime.dispose_mobject(mob)

    assert calls == [0.1, "user", "user", 0.3, "user"]
    assert mob.updaters == [user_updater]
    runtime.close()


def test_dispose_target_removes_target_effects():
    runtime = DRuntime().activate()
    anchor = Dot()
    target = Mobject().d.next_to(anchor, UP)
    assert len(list(runtime._effects)) == 1
    runtime.dispose_mobject(target)
    assert len(list(runtime._effects)) == 0
    runtime.close()


def test_dispose_anchor_removes_dependent_effect_not_dependent_mobject():
    runtime = DRuntime().activate()
    anchor = Dot()
    target = Mobject().d.next_to(anchor, UP)
    runtime.dispose_mobject(anchor)
    assert len(list(runtime._effects)) == 0
    assert target is not None
    runtime.close()


def test_reactive_disposal_preserves_user_updaters():
    runtime = DRuntime().activate()
    anchor = Dot()
    target = Mobject().d.next_to(anchor, UP)
    target.add_updater(lambda m: m.set_opacity(0.5))
    dispose_reactive_tree(target)
    assert len(target.updaters) == 1
    runtime.close()


def test_adapter_pause_resume_does_not_replay_stale_effect_by_default():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    dot = d.Dot(lift(lambda x: np.array([x, 0, 0]), state.x))
    label = Mobject().d.next_to(dot, UP, buff=0.5)
    runtime.flush()

    label.d.pause()
    state.x.set(2)
    assert np.allclose(label.get_center(), [0, 0.5, 0])

    label.d.resume()
    runtime.flush()
    assert np.allclose(label.get_center(), [0, 0.5, 0])
    runtime.close()


def test_adapter_resume_can_explicitly_catch_up():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    dot = d.Dot(lift(lambda x: np.array([x, 0, 0]), state.x))
    label = Mobject().d.next_to(dot, UP, buff=0.5)
    runtime.flush()

    label.d.pause()
    state.x.set(2)
    label.d.resume(catch_up=True)
    runtime.flush()
    assert np.allclose(label.get_center(), [2, 0.5, 0])
    runtime.close()


def test_suspend_reactive_context_does_not_replay_stale_effect_by_default():
    scene = ReactiveScene()
    scene.setup()
    state = scene.state(x=0)
    dot = d.Dot(lift(lambda x: np.array([x, 0, 0]), state.x))
    label = Mobject().d.next_to(dot, RIGHT, buff=1)
    scene.flush()

    with scene.suspend_reactive(label):
        state.x.set(3)
        assert np.allclose(label.get_center(), [1, 0, 0])

    scene.flush()
    assert np.allclose(label.get_center(), [1, 0, 0])
    scene.tear_down()
