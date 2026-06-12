import numpy as np
import pytest

from manim_stateflow import DRuntime, DState, d, jump, lift
from manim_stateflow._compat import Axes, BLUE, Dot, Mobject, Rectangle, ThreeDAxes, Transform


class ReplacementLikeTransform(Transform):
    def __init__(self, mobject, target_mobject, **kwargs):
        super().__init__(mobject, target_mobject, **kwargs)
        self.replace_mobject_with_target_in_scene = True


def test_dot_updates_when_point_changes():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    point = lift(lambda x: np.array([x, 0, 0]), state.x)
    dot = d.Dot(point)
    state.x.set(2)
    assert np.allclose(dot.get_center(), [2, 0, 0])
    runtime.close()


def test_decimal_number_updates_when_value_changes():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    number = d.DecimalNumber(state.x)
    state.x.set(4)
    assert number.get_value() == 4
    runtime.close()


def test_line_updates_nested_reactive_arguments():
    runtime = DRuntime().activate()
    state = DState(x=0, y=1).bind_runtime(runtime)
    line = d.Line([state.x, 0, 0], [0, state.y, 0])

    assert np.allclose(line.start, [0, 0, 0])
    assert np.allclose(line.end, [0, 1, 0])
    state.set(x=2, y=3)
    assert np.allclose(line.start, [2, 0, 0])
    assert np.allclose(line.end, [0, 3, 0])
    runtime.close()


def test_constructor_reactive_kwargs_update():
    runtime = DRuntime().activate()
    state = DState(width=2).bind_runtime(runtime)
    dot = d.Dot([0, 0, 0], width=state.width)

    assert dot.width == 2
    state.width.set(5)
    assert dot.width == 5
    runtime.close()


def test_graph_rebuilds_when_dependency_changes():
    runtime = DRuntime().activate()
    state = DState(phase=0).bind_runtime(runtime)
    axes = Axes()
    graph = d.Graph(axes, lambda x, phase: x + phase, state.phase)
    assert graph.underlying_function(1) == 1
    state.phase.set(2)
    assert graph.underlying_function(1) == 3
    runtime.close()


def test_surface_rebuilds_when_dependency_changes():
    runtime = DRuntime().activate()
    state = DState(c=1).bind_runtime(runtime)
    axes = ThreeDAxes()
    surface = d.Surface(axes, lambda u, v, c: c * (u + v), state.c)
    assert surface.underlying_function(1, 2) == 3
    state.c.set(2)
    assert surface.underlying_function(1, 2) == 6
    runtime.close()


def test_trace_appends_points_when_dependency_changes():
    manim = pytest.importorskip("manim")
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    point = lift(lambda x: np.array([x, 0, 0]), state.x)
    trace = d.Trace(point)

    assert isinstance(trace, manim.TracedPath)
    trace.update(0)
    assert np.allclose(trace.get_points()[-1], [0, 0, 0])
    state.x.set(1)
    trace.update(0)
    assert np.allclose(trace.get_points()[-1], [1, 0, 0])
    runtime.close()


def test_trace_passes_kwargs_to_native_traced_path():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    point = lift(lambda x: np.array([x, 0, 0]), state.x)
    trace = d.Trace(point, dissipating_time=0.5, stroke_width=7, color=BLUE)

    assert trace.dissipating_time == 0.5
    assert trace.get_stroke_width() == 7
    assert trace.get_color() == BLUE
    runtime.close()


def test_trace_dispose_detaches_from_point_dependency():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    point = lift(lambda x: np.array([x, 0, 0]), state.x)
    trace = d.Trace(point)
    tracker = trace._dreactive_trace_tracker
    renderer = tracker._dreactive_renderer

    assert len(list(point._render_dependents)) == 1
    trace.update(0)
    renderer.dispose()
    assert len(list(point._render_dependents)) == 0
    state.x.set(1)
    trace.update(0)
    assert np.allclose(trace.get_points()[-1], [0, 0, 0])
    runtime.close()


def test_reactive_render_without_runtime_raises_clear_error():
    DRuntime.set_current(None)
    with pytest.raises(RuntimeError, match="active DRuntime"):
        d.Dot([0, 0, 0])


def test_dynamic_constructor_lookup_updates_dot():
    if "Dot" in vars(d):
        delattr(d, "Dot")
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    point = lift(lambda x: np.array([x, 0, 0]), state.x)

    dot = d.Dot(point)

    state.x.set(3)
    assert np.allclose(dot.get_center(), [3, 0, 0])
    runtime.close()


def test_dynamic_constructor_lookup_handles_nested_line_args():
    if "Line" in vars(d):
        delattr(d, "Line")
    runtime = DRuntime().activate()
    state = DState(x=0, y=1).bind_runtime(runtime)

    line = d.Line([state.x, 0, 0], [0, state.y, 0])

    state.set(x=2, y=4)
    assert np.allclose(line.start, [2, 0, 0])
    assert np.allclose(line.end, [0, 4, 0])
    runtime.close()


def test_dynamic_constructor_lookup_exposes_unlisted_mobject_classes():
    if "Rectangle" in vars(d):
        delattr(d, "Rectangle")
    runtime = DRuntime().activate()
    state = DState(width=2).bind_runtime(runtime)

    rectangle = d.Rectangle(width=state.width)

    state.width.set(5)
    assert rectangle.width == 5
    runtime.close()


def test_dynamic_text_constructor_rebuilds_from_dependency():
    if "Text" in vars(d):
        delattr(d, "Text")
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    text = d.Text(lift(lambda value: f"x = {value:.1f}", state.x))

    state.x.set(7)
    assert getattr(text, "text", getattr(text, "original_text", None)) == "x = 7.0"
    runtime.close()


def test_dynamic_constructor_lookup_is_cached():
    if "Dot" in vars(d):
        delattr(d, "Dot")

    first = d.Dot
    second = d.Dot

    assert first is second


def test_dynamic_constructor_unknown_name_raises_attribute_error():
    with pytest.raises(AttributeError, match="no Manim Mobject"):
        getattr(d, "DefinitelyNotAManimMobject")


def test_dynamic_constructor_does_not_expose_non_mobjects():
    with pytest.raises(AttributeError, match="no Manim Mobject"):
        getattr(d, "config")


def test_rebuild_preserves_external_move_to_center_without_hook():
    runtime = DRuntime().activate()
    state = DState(width=1.0).bind_runtime(runtime)
    rect = d.call(lambda width: Rectangle(width=width, height=0.5), state.width)

    rect.move_to([3.0, -1.25, 0.0])
    state.width.set(2.0)

    assert np.allclose(rect.get_center(), [3.0, -1.25, 0.0])
    assert rect.width == pytest.approx(2.0)
    runtime.close()


def test_rebuild_preserves_external_shifted_center_without_hook():
    runtime = DRuntime().activate()
    state = DState(width=1.0).bind_runtime(runtime)
    rect = d.call(lambda width: Rectangle(width=width, height=0.5), state.width)

    rect.shift(np.array([-2.0, 1.5, 0.0]))
    shifted_center = rect.get_center().copy()
    state.width.set(2.5)

    assert np.allclose(rect.get_center(), shifted_center)
    assert rect.width == pytest.approx(2.5)
    runtime.close()


def test_rebuild_preserves_external_z_index_without_hook():
    runtime = DRuntime().activate()
    state = DState(x=0.0).bind_runtime(runtime)
    dot = d.Dot([state.x, 0, 0], color="GREEN")

    dot.set_z_index(30)
    state.x.set(1.0)

    assert dot.z_index == 30
    runtime.close()


def test_jump_transform_rebuild_preserves_external_z_index():
    runtime = DRuntime().activate()
    state = DState(x=0.0).bind_runtime(runtime)
    dot = d.Dot([state.x, 0, 0], color="GREEN")

    dot.set_z_index(30)
    anim = state.animate.transform(x=jump(1.0, 2.0)).using({})
    anim.begin()
    anim.finish()

    assert dot.z_index == 30
    runtime.close()


def test_jump_transform_rebuild_preserves_user_updaters():
    runtime = DRuntime().activate()
    state = DState(width=1.0).bind_runtime(runtime)
    rect = d.call(lambda width: Rectangle(width=width, height=0.5), state.width)
    updater = lambda mob: mob.set_opacity(0.5)
    rect.add_updater(updater)

    anim = state.animate.transform(width=jump(1.5, 2.0, 2.5)).using(
        {rect: Transform}
    )
    anim.begin()
    anim.finish()

    assert updater in rect.updaters
    assert rect.width == pytest.approx(2.5)
    runtime.close()


def test_post_build_hook_owns_rebuild_placement():
    runtime = DRuntime().activate()
    state = DState(width=1.0).bind_runtime(runtime)
    rect = d.call(lambda width: Rectangle(width=width, height=0.5), state.width)
    renderer = rect._dreactive_renderer

    rect.move_to([3.0, 0.0, 0.0])
    renderer.set_post_build_hook(lambda mob: mob.move_to([-2.0, 1.0, 0.0]))
    state.width.set(1.5)

    assert np.allclose(rect.get_center(), [-2.0, 1.0, 0.0])
    runtime.close()


def test_jump_transform_post_build_hook_owns_rebuild_placement():
    runtime = DRuntime().activate()
    state = DState(width=1.0).bind_runtime(runtime)
    rect = d.call(lambda width: Rectangle(width=width, height=0.5), state.width)
    renderer = rect._dreactive_renderer

    renderer.set_post_build_hook(lambda mob: mob.move_to([-2.0, 1.0, 0.0]))
    anim = state.animate.transform(width=jump(1.5, 2.0)).using(
        {rect: Transform}
    )
    anim.begin()
    anim.finish()

    assert np.allclose(rect.get_center(), [-2.0, 1.0, 0.0])
    runtime.close()


def test_jump_transform_replacement_style_preserves_renderer_and_effects():
    runtime = DRuntime().activate()
    state = DState(width=1.0, opacity=1.0).bind_runtime(runtime)
    rect = d.call(lambda width: Rectangle(width=width, height=0.5), state.width)
    rect.d.set_opacity(state.opacity)

    anim = state.animate.transform(
        width=jump(1.5, 2.0),
        opacity=jump(0.75, 0.25),
    ).using(
        {rect: ReplacementLikeTransform}
    )
    anim.begin()
    anim.finish()

    assert getattr(rect, "_dreactive_renderer", None) is not None
    assert len(list(rect.d.effects())) == 1
    assert rect.width == pytest.approx(2.0)
    assert rect.get_fill_opacity() == pytest.approx(0.25)
    runtime.close()


class _SlotLayout:
    def __init__(self, slots):
        self.slots = slots

    def fit_to_slot(self, mobject: Mobject, slot: str, scale_factor: float = 0.8):
        panel = self.slots[slot]

        def apply_fitting(mob: Mobject):
            if mob.width > 0 and mob.height > 0:
                mob.scale(min(panel.width * scale_factor / mob.width, panel.height * scale_factor / mob.height, 1.0))
            mob.move_to(panel.get_center())

        apply_fitting(mobject)
        renderer = getattr(mobject, "_dreactive_renderer", None)
        if renderer is not None:
            renderer.set_post_build_hook(apply_fitting)
        return mobject


def test_reactive_object_stays_in_fit_slot_across_rebuilds():
    runtime = DRuntime().activate()
    state = DState(width=1.0, height=0.4).bind_runtime(runtime)
    layout = _SlotLayout({"primary": Rectangle(width=4.0, height=2.0).move_to([-3.0, 1.0, 0.0])})
    rect = d.call(lambda width, height: Rectangle(width=width, height=height), state.width, state.height)

    layout.fit_to_slot(rect, "primary")
    state.set(width=0.6, height=3.0)
    state.set(width=5.0, height=0.6)

    assert np.allclose(rect.get_center(), layout.slots["primary"].get_center())
    assert rect.width <= layout.slots["primary"].width * 0.8 + 1e-9
    assert rect.height <= layout.slots["primary"].height * 0.8 + 1e-9
    runtime.close()


def test_four_reactive_objects_stay_in_distinct_slots_after_rebuild():
    runtime = DRuntime().activate()
    state = DState(size=0.7).bind_runtime(runtime)
    slots = {
        "ul": Rectangle(width=2.2, height=1.5).move_to([-2.0, 1.25, 0.0]),
        "ur": Rectangle(width=2.2, height=1.5).move_to([2.0, 1.25, 0.0]),
        "dl": Rectangle(width=2.2, height=1.5).move_to([-2.0, -1.25, 0.0]),
        "dr": Rectangle(width=2.2, height=1.5).move_to([2.0, -1.25, 0.0]),
    }
    layout = _SlotLayout(slots)
    rects = []

    for index, slot in enumerate(slots):
        rect = d.call(
            lambda size, offset=index: Rectangle(width=size + 0.15 * offset, height=0.45 + size * 0.25),
            state.size,
        )
        layout.fit_to_slot(rect, slot)
        rects.append((slot, rect))

    state.size.set(1.6)
    state.size.set(0.45)

    for slot, rect in rects:
        assert np.allclose(rect.get_center(), slots[slot].get_center())
    assert len({tuple(np.round(rect.get_center(), 6)) for _slot, rect in rects}) == 4
    runtime.close()
