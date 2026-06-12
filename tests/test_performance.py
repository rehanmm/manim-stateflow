from manim_stateflow import DRuntime, DState, d, jump
from manim_stateflow._compat import Animation, Mobject


class CountingMobject(Mobject):
    copies = 0

    def copy(self):
        type(self).copies += 1
        return super().copy()


class SnapshotOnlyAnimation(Animation):
    def __init__(self, mobject, target_mobject, **kwargs):
        self.target_mobject = target_mobject
        super().__init__(mobject, **kwargs)


def test_d_call_mutate_reuses_builder_output_without_rebuilding():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    calls = {"build": 0, "update": 0}

    def build(value):
        calls["build"] += 1
        return Mobject().set_value(value)

    def update(mob, value):
        calls["update"] += 1
        mob.set_value(value)

    mob = d.call(build, state.x, updater=update, mode="mutate")
    state.x.set(1)
    state.x.set(2)

    assert mob.get_value() == 2
    assert calls == {"build": 1, "update": 2}
    runtime.close()


def test_d_call_rebuild_invokes_builder_for_each_refresh():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    calls = {"build": 0}

    def build(value):
        calls["build"] += 1
        return Mobject().set_value(value)

    mob = d.call(build, state.x)
    state.x.set(1)
    state.x.set(2)

    assert mob.get_value() == 2
    assert calls == {"build": 3}
    runtime.close()


def test_state_transform_snapshots_each_target_before_animation_begins():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    mob = CountingMobject().d.set_value(state.x)
    runtime.flush()

    CountingMobject.copies = 0
    state.animate.transform(
        x=jump(1),
    ).using({mob: SnapshotOnlyAnimation})

    assert CountingMobject.copies == 3
    assert mob.get_value() == 0
    assert state.x.get() == 0
    runtime.close()


def test_jump_transform_snapshots_each_target_once_per_stage():
    runtime = DRuntime().activate()
    state = DState(x=0).bind_runtime(runtime)
    mob = CountingMobject().d.set_value(state.x)
    runtime.flush()

    CountingMobject.copies = 0
    anim = state.animate.transform(
        x=jump(1, 2, 3),
    ).using({mob: SnapshotOnlyAnimation})

    assert len(anim.animations) == 3
    assert CountingMobject.copies <= (2 * len(anim.animations)) + 1
    assert mob.get_value() == 0
    assert state.x.get() == 0
    runtime.close()
