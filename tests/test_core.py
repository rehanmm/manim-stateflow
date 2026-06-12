import numpy as np
import pytest

from manim_stateflow import DRuntime, DState, DValue, ReactiveScene, d, deq, dne, jump, lift
from manim_stateflow._compat import Mobject, Rectangle, Transform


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


def test_state_creates_one_named_value():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    assert state.x.get() == 0
    assert state.x.name == "x"
    runtime.close()


def test_state_creates_multiple_named_values():
    runtime = DRuntime().activate()
    state = DState(x=0, y=1).bind_runtime(runtime)
    assert set(state.keys()) == {"x", "y"}
    assert state.y.get() == 1
    runtime.close()


def test_scene_state_creates_single_positional_value():
    scene = ReactiveScene()
    scene.setup()
    x = scene.state(0)
    assert isinstance(x, DValue)
    assert x.get() == 0
    assert x.runtime is scene.runtime
    scene.tear_down()


def test_scene_state_creates_multiple_positional_values():
    scene = ReactiveScene()
    scene.setup()
    x, y = scene.state(0, 1)
    assert isinstance(x, DValue)
    assert isinstance(y, DValue)
    assert (x.get(), y.get()) == (0, 1)
    assert x.runtime is scene.runtime
    assert y.runtime is scene.runtime
    scene.tear_down()


def test_scene_state_rejects_mixed_positional_and_named_values():
    scene = ReactiveScene()
    scene.setup()
    with pytest.raises(TypeError, match="positional or named"):
        scene.state(0, x=1)
    scene.tear_down()


def test_scene_state_rejects_empty_call():
    scene = ReactiveScene()
    scene.setup()
    with pytest.raises(TypeError, match="requires"):
        scene.state()
    scene.tear_down()


def test_lift_recomputes_when_source_changes():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    y = lift(lambda x: x + 1, state.x)
    assert y.get() == 2
    state.x.set(3)
    assert y.get() == 4
    runtime.close()


def test_state_can_hold_generic_python_values():
    runtime = DRuntime().activate()
    sentinel = object()

    def fn(x):
        return x + 1

    state = DState(
        text="graph",
        flag=True,
        fn=fn,
        sequence=[1, 2],
        mapping={"a": 1},
        array=np.array([1.0, 2.0]),
        custom=sentinel,
    ).bind_runtime(runtime)

    assert state.text.get() == "graph"
    assert state.flag.get() is True
    assert state.fn.get()(2) == 3
    assert state.sequence.get() == [1, 2]
    assert state.mapping.get() == {"a": 1}
    assert np.array_equal(state.array.get(), np.array([1.0, 2.0]))
    assert state.custom.get() is sentinel
    runtime.close()


def test_state_snapshots_arrays_on_set_and_get():
    runtime = DRuntime().activate()
    source = np.array([1.0, 2.0])
    value = DValue(source).bind_runtime(runtime)

    source[0] = 99.0
    assert np.array_equal(value.get(), np.array([1.0, 2.0]))

    returned = value.get()
    returned[1] = 88.0
    assert np.array_equal(value.get(), np.array([1.0, 2.0]))

    replacement = np.array([3.0, 4.0])
    value.set(replacement)
    replacement[0] = 77.0
    assert np.array_equal(value.get(), np.array([3.0, 4.0]))
    runtime.close()


def test_peek_returns_internal_value_without_public_snapshot():
    runtime = DRuntime().activate()
    value = DValue(np.array([1.0, 2.0])).bind_runtime(runtime)

    public_value = value.get()
    public_value[0] = 99.0
    assert np.array_equal(value.get(), np.array([1.0, 2.0]))

    internal_value = value._peek()
    internal_value[0] = 42.0
    assert np.array_equal(value.get(), np.array([42.0, 2.0]))
    runtime.close()


def test_value_compare_identity_uses_object_identity():
    runtime = DRuntime().activate()
    sentinel = object()
    value = DValue(sentinel, compare="identity").bind_runtime(runtime)
    versions = []
    node = lift(lambda item: versions.append(value.version) or item, value)
    node.get()

    value.set(sentinel)
    node.get()
    assert versions == [0]

    value.set(object())
    node.get()
    assert versions == [0, 1]
    runtime.close()


def test_value_compare_always_invalidates_even_for_equal_values():
    runtime = DRuntime().activate()
    value = DValue(1, compare="always").bind_runtime(runtime)
    node = lift(lambda item: item, value)
    node.get()

    value.set(1)
    assert value.version == 1
    assert node.get() == 1
    runtime.close()


def test_value_compare_scalar_respects_tolerance():
    runtime = DRuntime().activate()
    value = DValue(1.0, tol=0.5, compare="scalar").bind_runtime(runtime)

    value.set(1.25)
    assert value.version == 0
    value.set(1.8)
    assert value.version == 1
    runtime.close()


def test_state_snapshots_nested_mutable_containers_on_set_and_get():
    runtime = DRuntime().activate()
    source = {
        "items": [1, {"point": np.array([2.0, 3.0])}],
    }
    value = DValue(source).bind_runtime(runtime)

    source["items"][1]["point"][0] = 99.0
    assert np.array_equal(value.get()["items"][1]["point"], np.array([2.0, 3.0]))

    returned = value.get()
    returned["items"][0] = 42
    returned["items"][1]["point"][1] = 88.0
    assert value.get()["items"][0] == 1
    assert np.array_equal(value.get()["items"][1]["point"], np.array([2.0, 3.0]))
    runtime.close()


def test_lift_snapshots_mutable_computed_values():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    computed = lift(lambda x: {"array": np.array([x, x + 1])}, state.x)

    returned = computed.get()
    returned["array"][0] = 99
    assert np.array_equal(computed.get()["array"], np.array([99, 2]))

    state.x.set(3)
    assert np.array_equal(computed.get()["array"], np.array([3, 4]))
    runtime.close()


def test_lift_returns_cached_snapshot_without_clean_copy():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    computed = lift(lambda x: np.array([x, x + 1]), state.x)

    first = computed.get()
    second = computed.get()

    assert first is second
    runtime.close()


def test_lift_recomputes_from_generic_state():
    runtime = DRuntime().activate()
    state = DState(mode="graph", fn=lambda x: x * x).bind_runtime(runtime)
    label = lift(lambda mode: f"mode: {mode}", state.mode)
    value = lift(lambda fn: fn(3), state.fn)

    assert label.get() == "mode: graph"
    assert value.get() == 9
    state.set(mode="wave", fn=lambda x: x + 2)
    assert label.get() == "mode: wave"
    assert value.get() == 5
    runtime.close()


def test_arithmetic_nodes_compose_with_constants():
    runtime = DRuntime().activate()
    state = DState(x=2).bind_runtime(runtime)
    node = (state.x + 3) * 2 - 1
    assert node.get() == 9
    state.x.set(4)
    assert node.get() == 13
    runtime.close()


def test_numeric_value_animation_interpolates_scalar():
    manim = pytest.importorskip("manim")
    runtime = DRuntime().activate()
    x = DValue(0).bind_runtime(runtime)
    anim = x.animate_to(10)
    anim.begin()
    anim.interpolate_mobject(0.25)
    assert x.get() == pytest.approx(10 * manim.smooth(0.25))
    anim.finish()
    assert x.get() == pytest.approx(10)
    runtime.close()


def test_value_animation_accepts_explicit_linear_rate_func():
    manim = pytest.importorskip("manim")
    runtime = DRuntime().activate()
    x = DValue(0).bind_runtime(runtime)
    anim = x.animate_to(10, rate_func=manim.linear)
    anim.begin()
    anim.interpolate_mobject(0.25)
    assert x.get() == pytest.approx(2.5)
    runtime.close()


def test_numeric_value_animation_interpolates_arrays_and_sequences():
    runtime = DRuntime().activate()
    array_value = DValue(np.array([0.0, 2.0])).bind_runtime(runtime)
    array_anim = array_value.animate_to(np.array([2.0, 6.0]))
    array_anim.begin()
    array_anim.interpolate_mobject(0.5)
    assert np.allclose(array_value.get(), np.array([1.0, 4.0]))

    list_value = DValue([0.0, 2.0]).bind_runtime(runtime)
    list_anim = list_value.animate_to([2.0, 6.0])
    list_anim.begin()
    list_anim.interpolate_mobject(0.5)
    assert list_value.get() == [1.0, 4.0]
    runtime.close()


def test_value_animation_interpolates_hex_colors():
    runtime = DRuntime().activate()
    color = DValue("#000000").bind_runtime(runtime)
    anim = color.animate_to("#ffffff")
    anim.begin()
    anim.interpolate_mobject(0.5)
    assert color.get() == "#808080"
    anim.finish()
    assert color.get() == "#ffffff"
    runtime.close()


def test_value_animation_accepts_per_value_rate_func():
    runtime = DRuntime().activate()
    value = DValue(0).bind_runtime(runtime)
    anim = value.animate_to(10, rate_func=lambda alpha: alpha * alpha)
    anim.begin()
    anim.interpolate_mobject(0.5)
    assert value.get() == pytest.approx(2.5)
    runtime.close()


def test_nonnumeric_animation_requires_jump():
    runtime = DRuntime().activate()
    mode = DValue("graph").bind_runtime(runtime)
    anim = mode.animate_to("wave")
    anim.begin()
    with pytest.raises(TypeError, match="jump"):
        anim.interpolate_mobject(0.5)
    runtime.close()


def test_jump_switches_discretely_at_end():
    runtime = DRuntime().activate()
    mode = DValue("graph").bind_runtime(runtime)
    anim = mode.animate_to(jump("wave"))
    anim.begin()
    anim.interpolate_mobject(0.5)
    assert mode.get() == "graph"
    anim.finish()
    assert mode.get() == "wave"
    runtime.close()


def test_jump_sequence_steps_through_values():
    runtime = DRuntime().activate()
    sides = DValue(0).bind_runtime(runtime)
    anim = sides.animate_to(jump(6, 26, 46, 66))
    anim.begin()
    anim.interpolate_mobject(0.0)
    assert sides.get() == 6
    anim.interpolate_mobject(0.26)
    assert sides.get() == 26
    anim.interpolate_mobject(0.51)
    assert sides.get() == 46
    anim.finish()
    assert sides.get() == 66
    runtime.close()


def test_jump_sequence_accepts_per_value_rate_func_override():
    runtime = DRuntime().activate()
    sides = DValue(0).bind_runtime(runtime)
    anim = sides.animate_to(jump(6, 26, 46, 66), rate_func=lambda alpha: alpha * alpha)
    anim.begin()
    anim.interpolate_mobject(0.5)
    assert sides.get() == 26
    anim.finish()
    assert sides.get() == 66
    runtime.close()


def test_named_state_animate_to_updates_multiple_values():
    manim = pytest.importorskip("manim")
    runtime = DRuntime().activate()
    state = DState(freq=1.0, phase=0.0, name="x^2").bind_runtime(runtime)
    anim = state.animate_to(freq=3.0, phase=np.pi, name=jump("sin(x)"))
    anim.begin()
    anim.interpolate_mobject(0.25)
    alpha = manim.smooth(0.25)
    assert state.freq.get() == pytest.approx(1.0 + (3.0 - 1.0) * alpha)
    assert state.phase.get() == pytest.approx(np.pi * alpha)
    assert state.name.get() == "x^2"
    anim.finish()
    assert state.freq.get() == pytest.approx(3.0)
    assert state.phase.get() == pytest.approx(np.pi)
    assert state.name.get() == "sin(x)"
    runtime.close()


def test_named_state_jump_uses_linear_timing_until_rate_func_is_overridden():
    runtime = DRuntime().activate()
    state = DState(x=0.0, mode="a").bind_runtime(runtime)
    anim = state.animate_to(x=4.0, mode=jump("a", "b", "c", "d"))
    anim.begin()
    anim.interpolate_mobject(0.5)
    assert state.x.get() == pytest.approx(4.0 * pytest.importorskip("manim").smooth(0.5))
    assert state.mode.get() == "c"

    state.set(x=0.0, mode="a")
    anim = state.animate_to(x=4.0, mode=jump("a", "b", "c", "d"))
    anim.rate_func = lambda alpha: alpha * alpha
    anim.begin()
    anim.interpolate_mobject(0.5)
    assert state.x.get() == pytest.approx(1.0)
    assert state.mode.get() == "b"
    runtime.close()


def test_named_state_animate_to_updates_multiple_values_without_manim_import():
    runtime = DRuntime().activate()
    state = DState(freq=1.0, phase=0.0, name="x^2").bind_runtime(runtime)
    anim = state.animate_to(freq=3.0, phase=np.pi, name=jump("sin(x)"))
    anim.begin()
    anim.interpolate_mobject(0.5)
    assert state.freq.get() == pytest.approx(2.0)
    assert state.phase.get() == pytest.approx(0.5 * np.pi)
    assert state.name.get() == "x^2"
    anim.finish()
    assert state.freq.get() == pytest.approx(3.0)
    assert state.phase.get() == pytest.approx(np.pi)
    assert state.name.get() == "sin(x)"
    runtime.close()


def test_state_animation_skips_duplicate_alpha_frames():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    seen = []
    node = lift(lambda x: seen.append(x) or x, state.x)
    node.get()

    anim = state.animate_to(x=10)
    anim.begin()
    anim.interpolate_mobject(0.5)
    anim.interpolate_mobject(0.5)
    node.get()

    assert state.x.get() == pytest.approx(5)
    assert seen == [0, 5]
    runtime.close()


def test_named_state_transform_uses_shared_transition_for_targets():
    runtime = DRuntime().activate()
    state = DState(n=4, label="4").bind_runtime(runtime)
    mob = Mobject()
    mob.d.set_value(state.n)
    runtime.flush()
    assert mob.get_value() == 4

    RecordingTransform.calls = []
    anim = state.animate.transform(
        n=jump(8, 16),
        label=jump("16"),
    ).using({mob: RecordingTransform})

    assert state.n.get() == 4
    assert state.label.get() == "4"
    assert mob.get_value() == 4
    assert len(RecordingTransform.calls) == 2

    anim.begin()
    anim.finish()
    assert state.n.get() == 16
    assert state.label.get() == "16"
    assert mob.get_value() == 16
    runtime.close()


def test_named_state_transform_using_fluent_api():
    runtime = DRuntime().activate()
    state = DState(n=4, label="4").bind_runtime(runtime)
    mob = Mobject()
    mob.d.set_value(state.n)
    runtime.flush()

    RecordingTransform.calls = []
    anim = state.animate.transform(
        n=jump(8),
        label=jump("8"),
    ).using({mob: RecordingTransform})

    assert state.n.get() == 4
    assert state.label.get() == "4"
    assert mob.get_value() == 4
    assert len(RecordingTransform.calls) == 1

    anim.begin()
    anim.finish()
    assert mob.get_value() == 8
    runtime.close()


def test_named_state_transform_rejects_legacy_using_styles():
    state = DState(x=0)
    mob = Mobject()

    with pytest.raises(TypeError, match="dictionary-only"):
        state.animate.transform(x=1, targets=[mob])

    with pytest.raises(TypeError, match="dictionary-only"):
        state.animate.transform(x=1, transition=Transform)

    with pytest.raises(TypeError, match="dictionary-only"):
        state.animate.transform(x=1).using(targets=[mob], transition=Transform)

    with pytest.raises(TypeError, match="expects a dictionary"):
        state.animate.transform(x=1).using([mob])


def test_named_state_transform_using_grouped_dictionary_targets():
    runtime = DRuntime().activate()
    state = DState(x=0, y=0).bind_runtime(runtime)
    mob1 = Mobject().d.set_value(state.x)
    mob2 = Mobject().d.set_value(state.y)
    runtime.flush()

    RecordingTransform.calls = []
    anim = state.animate.transform(x=jump(10), y=jump(5)).using({
        (mob1, mob2): RecordingTransform,
    })

    assert state.x.get() == 0
    assert state.y.get() == 0
    assert len(RecordingTransform.calls) == 2

    anim.begin()
    anim.finish()
    assert mob1.get_value() == 10
    assert mob2.get_value() == 5
    runtime.close()


def test_named_state_transform_allows_per_target_transitions():
    runtime = DRuntime().activate()
    state = DState(x=0, y=0).bind_runtime(runtime)
    mob1 = Mobject().d.set_value(state.x)
    mob2 = Mobject().d.set_value(state.y)
    runtime.flush()

    RecordingTransform.calls = []
    OtherRecordingTransform.calls = []
    anim = state.animate.transform(
        x=10,
        y=jump(5),
    ).using({
            mob1: RecordingTransform,
            mob2: OtherRecordingTransform,
        })

    assert state.x.get() == 0
    assert state.y.get() == 0
    assert mob1.get_value() == 0
    assert mob2.get_value() == 0
    assert len(RecordingTransform.calls) == 1
    assert len(OtherRecordingTransform.calls) == 1

    anim.begin()
    anim.finish()
    assert state.x.get() == 10
    assert state.y.get() == 5
    assert mob1.get_value() == 10
    assert mob2.get_value() == 5
    runtime.close()


def test_named_state_transform_preserves_reactive_target_for_replacement_transforms():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    mob = Mobject().d.set_value(state.x)
    runtime.flush()

    ReplacementLikeTransform.calls = []
    anim = state.animate.transform(
        x=jump(3),
    ).using({mob: ReplacementLikeTransform})

    child = anim.animations[0].animations[0]
    assert child.replace_mobject_with_target_in_scene is False
    anim.begin()
    anim.finish()
    assert mob.get_value() == 3
    assert len(list(mob.d.effects())) == 1
    runtime.close()


def test_named_state_transform_using_updates_d_call_rebuild_target_after_finish():
    runtime = DRuntime().activate()
    state = DState(width=1.0).bind_runtime(runtime)
    rect = d.call(lambda width: Rectangle(width=width, height=0.5), state.width)

    initial_width = rect.width
    anim = state.animate.transform(
        width=jump(2.5),
    ).using({rect: Transform})

    assert state.width.get() == 1.0
    assert rect.width == pytest.approx(initial_width)

    anim.begin()
    anim.finish()

    assert rect.width == pytest.approx(2.5)
    runtime.close()


def test_named_state_transform_using_with_jump_keeps_start_state_until_animation_runs():
    runtime = DRuntime().activate()
    state = DState(width=1.0).bind_runtime(runtime)
    rect = d.call(lambda width: Rectangle(width=width, height=0.5), state.width)

    anim = state.animate.transform(
        width=jump(1.5, 2.0, 2.5),
    ).using({rect: Transform})

    assert state.width.get() == 1.0
    assert rect.width == pytest.approx(1.0)

    anim.begin()
    anim.finish()

    assert rect.width == pytest.approx(2.5)
    runtime.close()


def test_named_state_transform_using_smooths_jump_targets_during_interpolation():
    runtime = DRuntime().activate()
    state = DState(width=1.0).bind_runtime(runtime)
    rect = d.call(lambda width: Rectangle(width=width, height=0.5), state.width)

    anim = state.animate.transform(
        width=jump(1.5, 2.0, 2.5),
    ).using({rect: Transform})

    anim.begin()
    anim.interpolate(0.4)

    assert state.width.get() == pytest.approx(1.0)
    assert 1.5 < rect.width < 2.0
    anim.finish()
    runtime.close()


def test_named_state_transform_using_keeps_auto_target_at_start_until_begin():
    runtime = DRuntime().activate()
    state = DState(x=0.0).bind_runtime(runtime)
    dot = d.Dot(lift(lambda x: np.array([x, 0.0, 0.0]), state.x))

    anim = state.animate.transform(x=jump(1.0, 2.0)).using({})

    assert state.x.get() == pytest.approx(0.0)
    assert np.allclose(dot.get_center(), [0.0, 0.0, 0.0])
    anim.begin()
    anim.finish()
    assert state.x.get() == pytest.approx(2.0)
    runtime.close()


def test_named_state_transform_using_allows_mixed_numeric_and_jump_updates():
    runtime = DRuntime().activate()
    state = DState(x=0.0, y=1.0).bind_runtime(runtime)
    point = d.Dot(lift(lambda x, y: np.array([x, y, 0.0]), state.x, state.y))

    anim = state.animate.transform(
        x=3.0,
        y=jump(2.0, 4.0),
    ).using({})

    anim.begin()
    anim.finish()

    assert state.x.get() == pytest.approx(3.0)
    assert state.y.get() == pytest.approx(4.0)
    assert np.allclose(point.get_center(), [3.0, 4.0, 0.0])
    runtime.close()


def test_named_state_transform_auto_target_walk_respects_field_independence():
    runtime = DRuntime().activate()
    state = DState(x=0.0, y=0.0).bind_runtime(runtime)
    x_dot = d.Dot(lift(lambda x: np.array([x, 0.0, 0.0]), state.x))
    y_dot = d.Dot(lift(lambda y: np.array([0.0, y, 0.0]), state.y))

    anim = state.animate.transform(y=2.0).using({})

    transformed = [animation.mobject for animation in anim.animations]
    assert y_dot in transformed
    assert x_dot not in transformed
    anim.begin()
    anim.finish()
    runtime.close()


def test_comparison_helpers_update():
    runtime = DRuntime().activate()
    state = DState(x=1, y=2).bind_runtime(runtime)
    less_than = state.x < state.y
    equal = deq(state.x, state.y)
    not_equal = dne(state.x, state.y)

    assert less_than.get() is True
    assert equal.get() is False
    assert not_equal.get() is True
    state.set(x=2)
    assert less_than.get() is False
    assert equal.get() is True
    assert not_equal.get() is False
    runtime.close()


def test_reactive_nodes_reject_python_boolean_context():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    with pytest.raises(TypeError, match="booleans"):
        bool(state.x)
    runtime.close()


def test_reactive_equality_operator_is_reserved():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    with pytest.raises(TypeError, match="deq"):
        state.x == 1
    runtime.close()


def test_derived_node_recomputes_once_per_flush():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    calls = {"count": 0}

    def compute(x):
        calls["count"] += 1
        return x + 1

    node = lift(compute, state.x)
    node.get()
    state.x.set(2)
    node.get()
    assert calls["count"] == 2
    runtime.close()


def test_batch_delays_render_refresh_until_exit():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    seen = []
    node = lift(lambda x: seen.append(x) or x, state.x)
    node.get()
    with runtime.batch():
        state.x.set(1)
        state.x.set(2)
        assert seen == [0]
    assert seen[-1] == 2
    runtime.close()


def test_dispose_node_removes_from_dependency_list():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    node = lift(lambda x: x + 1, state.x)
    assert len(list(state.x._dependents)) == 1
    node.dispose()
    assert len(list(state.x._dependents)) == 0
    runtime.close()


def test_dispose_state_unregisters_all_values():
    runtime = DRuntime().activate()
    state = DState(x=0, y=1).bind_runtime(runtime)
    assert len(list(runtime._sources)) == 2
    state.dispose()
    assert len(list(runtime._sources)) == 0
    assert list(state.items()) == []
    runtime.close()
