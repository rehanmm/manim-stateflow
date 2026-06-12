import numpy as np
import pytest

from manim_stateflow import DRuntime, DState, ReactiveScene, d, lift
from manim_stateflow._compat import Dot, Mobject, RIGHT, UP
from manim_stateflow.render import drender


def test_renderer_rebuild_preserves_user_updaters():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    dot = d.Dot(lift(lambda value: np.array([value, 0, 0]), state.x))
    updater = lambda mob: mob.set_opacity(0.5)
    dot.add_updater(updater)

    state.x.set(2)
    assert updater in dot.updaters
    assert np.allclose(dot.get_center(), [2, 0, 0])
    runtime.close()


def test_renderer_dispose_removes_dirty_queue_entry():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    dot = d.Dot(lift(lambda value: np.array([value, 0, 0]), state.x))
    renderer = dot._dreactive_renderer
    renderer.mark_dirty()
    assert id(renderer) in runtime._dirty_renderers

    renderer.dispose()
    assert id(renderer) not in runtime._dirty_renderers
    runtime.flush()
    runtime.close()


def test_effect_dispose_removes_dirty_queue_entry():
    runtime = DRuntime().activate()
    anchor = Dot()
    target = Mobject().d.next_to(anchor, UP)
    effect = next(iter(runtime._effects))
    effect.mark_dirty()
    assert id(effect) in runtime._dirty_effects

    effect.dispose()
    assert id(effect) not in runtime._dirty_effects
    runtime.flush()
    assert target is not None
    runtime.close()


def test_dispose_mobject_is_idempotent():
    runtime = DRuntime().activate()
    anchor = Dot()
    target = Mobject().d.next_to(anchor, UP)

    runtime.dispose_mobject(target)
    runtime.dispose_mobject(target)
    runtime.dispose_mobject(anchor)
    runtime.dispose_mobject(anchor)
    assert len(list(runtime._effects)) == 0
    runtime.close()


def test_runtime_close_clears_current_runtime():
    runtime = DRuntime().activate()
    assert DRuntime.current() is runtime
    runtime.close()
    assert DRuntime.current() is None


def test_scene_tear_down_closes_runtime_and_removes_probe():
    scene = ReactiveScene()
    scene.setup()
    runtime = scene.runtime
    probe = runtime._attached_probe

    assert probe in scene.mobjects
    scene.tear_down()
    assert runtime._closed is True
    assert runtime._attached_probe is None
    assert probe not in scene.mobjects
    assert DRuntime.current() is None


def test_reactive_creation_after_scene_teardown_requires_new_runtime():
    scene = ReactiveScene()
    scene.setup()
    scene.tear_down()

    with pytest.raises(RuntimeError, match="active DRuntime"):
        d.Dot([0, 0, 0])


def test_renderer_builder_must_return_mobject():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    with pytest.raises(TypeError, match="DRender builder"):
        drender(lambda value: 123, state.x)
    runtime.close()


def test_explicit_runtime_does_not_replace_current_runtime():
    current = DRuntime().activate()
    explicit = DRuntime()
    dot = d.Dot([0, 0, 0], runtime=explicit)

    assert DRuntime.current() is current
    assert dot._dreactive_renderer.runtime is explicit
    current.close()
    explicit.close()


def test_new_runtime_activation_replaces_current_runtime():
    first = DRuntime().activate()
    second = DRuntime().activate()

    assert DRuntime.current() is second
    first.close()
    assert DRuntime.current() is second
    second.close()
    assert DRuntime.current() is None


def test_effect_cycle_reports_clear_error():
    runtime = DRuntime().activate()
    a = Mobject()
    b = Mobject()
    a.d.next_to(b, RIGHT)
    b.d.next_to(a, RIGHT)

    with pytest.raises(RuntimeError, match="cycle"):
        runtime.mark_object_changed(a)
        runtime.flush()
    runtime.close()


def test_state_set_batches_multiple_named_values_once():
    runtime = DRuntime().activate()
    state = DState(x=0, y=0).bind_runtime(runtime)
    seen = []
    point = lift(lambda x, y: seen.append((x, y)) or np.array([x, y, 0]), state.x, state.y)
    dot = d.Dot(point)
    seen.clear()

    state.set(x=2, y=3)
    assert seen == [(2, 3)]
    assert np.allclose(dot.get_center(), [2, 3, 0])
    runtime.close()
