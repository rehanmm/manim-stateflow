import numpy as np

from manim_stateflow import DRuntime, DState, ReactiveScene, d, jump, lift
from manim_stateflow._compat import Mobject, RIGHT, Transform, UP


def test_deep_dependency_chain_updates_to_latest_value():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    node = state.x
    for _ in range(50):
        node = lift(lambda value: value + 1, node)

    state.x.set(10)
    assert node.get() == 60
    runtime.close()


def test_batched_fanout_refreshes_each_renderer_once():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    renders = []

    for index in range(25):
        seen = []
        mob = d.DecimalNumber(lift(lambda value, offset=index: value + offset, state.x))
        renderer = mob._dreactive_renderer
        original_refresh = renderer.refresh

        def counted_refresh(original=original_refresh, calls=seen):
            calls.append(1)
            original()

        renderer.refresh = counted_refresh
        renders.append((mob, seen))

    with runtime.batch():
        for value in range(10):
            state.x.set(value)

    assert all(len(seen) == 1 for _mob, seen in renders)
    assert [mob.get_value() for mob, _seen in renders] == [9 + index for index in range(25)]
    runtime.close()


def test_long_object_dependency_chain_updates_in_order():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    dot = d.Dot(lift(lambda x: np.array([x, 0, 0]), state.x))
    chain = [dot]
    for _ in range(20):
        chain.append(Mobject().d.next_to(chain[-1], RIGHT, buff=1))

    state.x.set(2)
    assert np.allclose(chain[-1].get_center(), [22, 0, 0])
    runtime.close()


def test_anchored_effect_does_not_refresh_every_runtime_step():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    anchor = d.Dot(lift(lambda x: np.array([x, 0, 0]), state.x))
    label = Mobject()
    calls = []
    original_next_to = label.next_to

    def counted_next_to(*args, **kwargs):
        calls.append(1)
        return original_next_to(*args, **kwargs)

    label.next_to = counted_next_to
    label.d.next_to(anchor, UP, buff=1)
    runtime.flush()
    assert len(calls) == 1

    runtime.step()
    runtime.step()
    assert len(calls) == 1

    state.x.set(2)
    assert len(calls) == 2
    runtime.close()


def test_nested_suspend_requires_matching_resumes():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    dot = d.Dot(lift(lambda x: np.array([x, 0, 0]), state.x))
    label = Mobject().d.next_to(dot, UP, buff=1)
    runtime.flush()

    label.d.pause()
    label.d.pause()
    state.x.set(2)
    label.d.resume(catch_up=True)
    runtime.flush()
    assert np.allclose(label.get_center(), [0, 1, 0])

    label.d.resume(catch_up=True)
    runtime.flush()
    assert np.allclose(label.get_center(), [2, 1, 0])
    runtime.close()


def test_scene_remove_disposes_reactive_subtree_effects_and_renderers():
    scene = ReactiveScene()
    scene.setup()
    x = scene.state(0)
    dot = d.Dot(lift(lambda value: np.array([value, 0, 0]), x))
    label = Mobject().d.next_to(dot, UP)
    group = Mobject().add(dot, label)

    assert len(list(scene.runtime._renderers)) == 1
    assert len(list(scene.runtime._effects)) == 1
    scene.remove(group)
    assert len(list(scene.runtime._renderers)) == 0
    assert len(list(scene.runtime._effects)) == 0
    scene.tear_down()


def test_runtime_close_stops_future_flushes():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    dot = d.Dot(lift(lambda x: np.array([x, 0, 0]), state.x))
    runtime.close()

    state.x.set(3)
    assert np.allclose(dot.get_center(), [0, 0, 0])


def test_trace_handles_many_native_frame_updates():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    point = lift(lambda x: np.array([x, 0, 0]), state.x)
    trace = d.Trace(point)
    trace.update(0)

    for value in np.linspace(0, 10, 101):
        state.x.set(float(value))
        trace.update(1 / 60)

    points = trace.get_points()
    assert len(points) > 50
    assert np.allclose(points[-1], [10, 0, 0])
    runtime.close()


def test_runtime_stats_count_flush_work_and_render_strategy():
    runtime = DRuntime().activate()
    state = DState(x=0, y=0).bind_runtime(runtime)
    rebuilt = d.call(lambda x: Mobject().set_value(x), state.x)

    def update(mob, value):
        mob.set_value(value)

    patched = d.call(lambda y: Mobject().set_value(y), state.y, updater=update, mode="mutate")

    state.set(x=1, y=2)

    assert rebuilt.get_value() == 1
    assert patched.get_value() == 2
    assert runtime.stats["flushes"] >= 1
    assert runtime.stats["renderers"] >= 2
    assert runtime.stats["rebuilds"] >= 1
    assert runtime.stats["patches"] >= 1
    runtime.close()


def test_large_layered_dependency_graph_recomputes_each_node_once_after_batch():
    runtime = DRuntime().activate()
    state = DState(x=1).bind_runtime(runtime)
    width = 16
    layer1 = []
    layer2 = []
    layer3 = []
    counters = []

    for index in range(width):
        counter = {"count": 0}
        counters.append(counter)

        def compute(value, offset=index, counter=counter):
            counter["count"] += 1
            return value + offset

        layer1.append(lift(compute, state.x))

    for index in range(width):
        counter = {"count": 0}
        counters.append(counter)

        def compute(left, right, counter=counter):
            counter["count"] += 1
            return left + right

        layer2.append(lift(compute, layer1[index], layer1[(index + 1) % width]))

    for index in range(width):
        counter = {"count": 0}
        counters.append(counter)

        def compute(a, b, c, counter=counter):
            counter["count"] += 1
            return a + b + c

        layer3.append(
            lift(
                compute,
                layer2[index],
                layer2[(index + 3) % width],
                layer1[(index + 5) % width],
            )
        )

    def expected(value):
        l1 = [value + index for index in range(width)]
        l2 = [l1[index] + l1[(index + 1) % width] for index in range(width)]
        l3 = [l2[index] + l2[(index + 3) % width] + l1[(index + 5) % width] for index in range(width)]
        return l3

    assert [node.get() for node in layer3] == expected(1)
    assert all(counter["count"] == 1 for counter in counters)

    with runtime.batch():
        for value in (2, 3, 4):
            state.x.set(value)

    assert [node.get() for node in layer3] == expected(4)
    assert all(counter["count"] == 2 for counter in counters)
    runtime.close()


def test_large_independent_branches_refresh_only_touched_renderers():
    runtime = DRuntime().activate()
    state = DState(x=0.0, y=10.0).bind_runtime(runtime)
    x_seen = []
    y_seen = []
    x_dots = []
    y_dots = []

    for index in range(20):
        x_dot = d.Dot(lift(lambda x, offset=index: np.array([x + offset, offset, 0.0]), state.x))
        y_dot = d.Dot(lift(lambda y, offset=index: np.array([offset, y - offset, 0.0]), state.y))
        x_dots.append(x_dot)
        y_dots.append(y_dot)

        x_renderer = x_dot._dreactive_renderer
        y_renderer = y_dot._dreactive_renderer
        x_original = x_renderer.refresh
        y_original = y_renderer.refresh

        def counted_x_refresh(original=x_original, seen=x_seen):
            seen.append(1)
            original()

        def counted_y_refresh(original=y_original, seen=y_seen):
            seen.append(1)
            original()

        x_renderer.refresh = counted_x_refresh
        y_renderer.refresh = counted_y_refresh

    x_seen.clear()
    y_seen.clear()
    state.x.set(5.0)

    assert len(x_seen) == 20
    assert len(y_seen) == 0
    assert len(x_dots) == 20
    assert len(y_dots) == 20
    runtime.close()


def test_large_auto_target_jump_transform_updates_many_dependents_and_settles():
    runtime = DRuntime().activate()
    state = DState(x=0.0).bind_runtime(runtime)
    dots = []

    for index in range(18):
        node = lift(lambda value, offset=index: value + offset * 0.25, state.x)
        dots.append(d.Dot(lift(lambda value, row=index: np.array([value, row * 0.2, 0.0]), node)))

    anim = state.animate.transform(
        x=jump(1.0, 2.0, 3.5, 5.0),
    ).using({})

    anim.begin()
    anim.finish()

    for index, dot in enumerate(dots):
        assert np.allclose(dot.get_center(), [5.0 + index * 0.25, index * 0.2, 0.0])
        assert getattr(dot, "_dreactive_renderer", None) is not None
    assert not runtime._dirty_renderers
    assert not runtime._dirty_effects
    runtime.close()
