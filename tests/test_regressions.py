import gc
import weakref

import numpy as np
import pytest

from manim_stateflow import DRuntime, DState, d, lift, reactive
from manim_stateflow._compat import DecimalNumber, Dot, Mobject, VGroup
from manim_stateflow.render import DRender, drender
from manim_stateflow.utils import IdentityWeakSet


def test_sequence_builder_returns_vgroup_and_rebuilds_children():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    group = drender(
        lambda x: [
            Dot([x, 0, 0]),
            Dot([x + 1, 0, 0]),
        ],
        state.x,
    )

    assert isinstance(group, VGroup)
    assert len(group.submobjects) == 2
    state.x.set(2)
    assert len(group.submobjects) == 2
    assert np.allclose(group[0].get_center(), [2, 0, 0])
    assert np.allclose(group[1].get_center(), [3, 0, 0])
    runtime.close()


def test_render_invalid_mode_raises():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    with pytest.raises(ValueError, match="mode"):
        DRender(lambda x: Dot([x, 0, 0]), state.x, mode="sideways")
    runtime.close()


def test_mutate_mode_requires_updater():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    with pytest.raises(ValueError, match="mutate"):
        DRender(lambda x: Dot([x, 0, 0]), state.x, mode="mutate")
    runtime.close()


def test_reactive_mode_override_mutate_without_mutator_raises():
    runtime = DRuntime().activate()
    ReactiveDot = reactive(Dot)
    with pytest.raises(ValueError, match="mutate"):
        ReactiveDot([0, 0, 0], mode_override="mutate")
    runtime.close()


def test_register_mutator_path_updates_in_place():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)

    def update_number(mob, value):
        mob.set_value(value)

    ReactiveNumber = reactive(DecimalNumber, mutator=update_number)
    number = ReactiveNumber(state.x)
    renderer = number._dreactive_renderer
    assert renderer.mode == "mutate"
    original_id = id(number)

    state.x.set(5)
    assert id(number) == original_id
    assert number.get_value() == 5
    runtime.close()


def test_repeated_create_dispose_cycles_leave_runtime_registries_empty():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)

    for _ in range(25):
        dot = d.Dot(lift(lambda value: np.array([value, 0, 0]), state.x))
        label = Mobject().d.next_to(dot)
        runtime.dispose_mobject(label)
        runtime.dispose_mobject(dot)

    assert len(list(runtime._renderers)) == 0
    assert len(list(runtime._effects)) == 0
    runtime.close()


def test_identity_weak_set_drops_garbage_collected_items():
    items = IdentityWeakSet()
    mob = Mobject()
    ref = weakref.ref(mob)
    items.add(mob)
    assert len(items) == 1

    del mob
    gc.collect()
    assert ref() is None
    assert len(items) == 0


def test_state_set_unknown_key_raises_without_updating_known_values():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)

    with pytest.raises(KeyError):
        state.set(missing=1)
    assert state.x.get() == 0
    runtime.close()


def test_state_animate_to_unknown_key_raises_on_begin():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)

    with pytest.raises(KeyError):
        state.animate_to(missing=1).begin()
    runtime.close()
