import numpy as np

from manim_stateflow import DRuntime, DState, lift, reactive
from manim_stateflow._compat import Dot, Mobject


class FakeDotCloud(Mobject):
    def __init__(self, points):
        super().__init__()
        self.points = np.array(points, dtype=float)

    def get_points(self):
        return self.points

    def set_points(self, points):
        self.points = np.array(points, dtype=float)
        return self

    def get_num_points(self):
        return len(self.points)


class FakeLightWaveSlice(Mobject):
    """Small stand-in for the shader-backed LightWaveSlice example.

    The real class owns shader uniforms, point-source syncing, and time
    updaters. Manim Stateflow should only decide when its constructor or setter
    methods are called.
    """

    def __init__(
        self,
        point_sources,
        shape=(8.0, 8.0),
        frequency=1.0,
        wave_number=1.0,
        decay_factor=0.5,
        show_intensity=False,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.point_sources = point_sources
        self.shape = shape
        self.uniforms = {
            "frequency": frequency,
            "wave_number": wave_number,
            "decay_factor": decay_factor,
            "show_intensity": float(show_intensity),
            "time": 0.0,
            "time_rate": 1.0,
        }
        self.synced_points = []
        self.add_updater(lambda mob, dt: mob.increment_time(dt))
        self.sync_points()

    def set_uniform(self, **kwargs):
        self.uniforms.update(kwargs)
        return self

    def set_wave_number(self, wave_number):
        return self.set_uniform(wave_number=wave_number)

    def set_frequency(self, frequency):
        return self.set_uniform(frequency=frequency)

    def set_decay_factor(self, decay_factor):
        return self.set_uniform(decay_factor=decay_factor)

    def set_sources(self, point_sources):
        self.point_sources = point_sources
        return self.sync_points()

    def sync_points(self):
        self.synced_points = list(map(tuple, self.point_sources.get_points()))
        self.uniforms["n_sources"] = self.point_sources.get_num_points()
        return self

    def increment_time(self, dt):
        self.uniforms["time"] += self.uniforms["time_rate"] * dt
        return self

    def pause(self):
        return self.set_uniform(time_rate=0.0)

    def unpause(self):
        return self.set_uniform(time_rate=1.0)


class FakeTextureLightField(FakeLightWaveSlice):
    """Stand-in for a smooth texture-backed interference field.

    The visual is represented by a revision counter instead of real pixels. The
    contract is that the object owns visual regeneration and time updates, while
    reactive effects only call its public setters.
    """

    def __init__(self, *args, **kwargs):
        self.texture_revision = 0
        super().__init__(*args, **kwargs)

    def render_texture(self):
        self.texture_revision += 1
        return self

    def sync_points(self):
        super().sync_points()
        return self.render_texture()

    def set_uniform(self, **kwargs):
        super().set_uniform(**kwargs)
        return self.render_texture()

    def increment_time(self, dt):
        super().increment_time(dt)
        return self.render_texture()


def test_custom_light_wave_constructor_can_receive_reactive_values():
    runtime = DRuntime().activate()
    state = DState(frequency=1.0, wave_number=4.0).bind_runtime(runtime)
    sources = FakeDotCloud([[0, 0, 0], [1, 0, 0]])
    ReactiveLightWaveSlice = reactive(FakeLightWaveSlice)

    wave = ReactiveLightWaveSlice(
        sources,
        frequency=state.frequency,
        wave_number=state.wave_number,
    )

    assert wave.uniforms["frequency"] == 1.0
    assert wave.uniforms["wave_number"] == 4.0
    state.set(frequency=2.5, wave_number=8.0)
    assert wave.uniforms["frequency"] == 2.5
    assert wave.uniforms["wave_number"] == 8.0
    runtime.close()


def test_custom_light_wave_method_effects_drive_uniform_setters():
    runtime = DRuntime().activate()
    state = DState(frequency=1.0, wave_number=4.0, decay=0.5).bind_runtime(runtime)
    sources = FakeDotCloud([[0, 0, 0], [1, 0, 0]])
    wave = FakeLightWaveSlice(sources)

    wave.d.set_frequency(state.frequency)
    wave.d.set_wave_number(state.wave_number)
    wave.d.set_decay_factor(state.decay)

    runtime.flush()
    assert wave.uniforms["frequency"] == 1.0
    assert wave.uniforms["wave_number"] == 4.0
    assert wave.uniforms["decay_factor"] == 0.5

    state.set(frequency=3.0, wave_number=9.0, decay=1.25)
    assert wave.uniforms["frequency"] == 3.0
    assert wave.uniforms["wave_number"] == 9.0
    assert wave.uniforms["decay_factor"] == 1.25
    runtime.close()


def test_custom_light_wave_keeps_its_own_updaters_under_reactive_effects():
    runtime = DRuntime().activate()
    state = DState(rate=0.0).bind_runtime(runtime)
    wave = FakeLightWaveSlice(FakeDotCloud([[0, 0, 0]]))

    wave.d.set_uniform(time_rate=state.rate)
    runtime.flush()
    wave.update(2.0)
    assert wave.uniforms["time"] == 0.0

    state.rate.set(2.0)
    wave.update(3.0)
    assert wave.uniforms["time"] == 6.0
    assert len(wave.updaters) == 1
    runtime.close()


def test_custom_light_wave_sources_can_come_from_lifted_dependency():
    runtime = DRuntime().activate()
    state = DState(x=0.0).bind_runtime(runtime)
    source_point = lift(lambda x: np.array([[x, 0, 0], [x + 1, 0, 0]]), state.x)
    sources = FakeDotCloud([[0, 0, 0], [1, 0, 0]])
    wave = FakeLightWaveSlice(sources)

    wave.d.apply(lambda mob, points: mob.set_sources(FakeDotCloud(points)), source_point)

    runtime.flush()
    assert wave.synced_points == [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)]
    state.x.set(2.0)
    assert wave.synced_points == [(2.0, 0.0, 0.0), (3.0, 0.0, 0.0)]
    runtime.close()


def test_texture_light_field_keeps_rendering_owned_by_custom_mobject():
    runtime = DRuntime().activate()
    state = DState(frequency=1.0, wave_number=0.75, decay=0.3, spacing=1.0).bind_runtime(runtime)
    sources = lift(lambda spacing: np.array([[-spacing, 0, 0], [spacing, 0, 0]]), state.spacing)
    field = FakeTextureLightField(FakeDotCloud(sources.get()))
    initial_updaters = list(field.updaters)

    field.d.set_frequency(state.frequency)
    field.d.set_wave_number(state.wave_number)
    field.d.set_decay_factor(state.decay)
    field.d.apply(lambda mob, points: mob.set_sources(FakeDotCloud(points)), sources)

    runtime.flush()
    first_revision = field.texture_revision
    assert field.uniforms["frequency"] == 1.0
    assert field.uniforms["wave_number"] == 0.75
    assert field.synced_points == [(-1.0, 0.0, 0.0), (1.0, 0.0, 0.0)]

    state.set(frequency=2.0, wave_number=1.7, decay=0.8, spacing=2.0)
    assert field.uniforms["frequency"] == 2.0
    assert field.uniforms["wave_number"] == 1.7
    assert field.uniforms["decay_factor"] == 0.8
    assert field.synced_points == [(-2.0, 0.0, 0.0), (2.0, 0.0, 0.0)]
    assert field.texture_revision > first_revision

    field.update(0.5)
    assert field.uniforms["time"] == 0.5
    assert field.updaters == initial_updaters
    runtime.close()


def test_many_slit_source_positions_update_from_spacing_dependency():
    runtime = DRuntime().activate()
    state = DState(spacing=0.5, wave_number=1.0).bind_runtime(runtime)
    n_sources = 5
    sources = lift(
        lambda spacing: np.array(
            [[(index - (n_sources - 1) / 2) * spacing, 0, 0] for index in range(n_sources)]
        ),
        state.spacing,
    )
    field = FakeTextureLightField(FakeDotCloud(sources.get()), wave_number=state.wave_number.get())

    field.d.set_wave_number(state.wave_number)
    field.d.apply(lambda mob, points: mob.set_sources(FakeDotCloud(points)), sources)
    runtime.flush()
    assert field.synced_points == [(-1.0, 0.0, 0.0), (-0.5, 0.0, 0.0), (0.0, 0.0, 0.0), (0.5, 0.0, 0.0), (1.0, 0.0, 0.0)]

    state.set(spacing=0.75, wave_number=1.6)
    assert field.uniforms["wave_number"] == 1.6
    assert field.synced_points == [(-1.5, 0.0, 0.0), (-0.75, 0.0, 0.0), (0.0, 0.0, 0.0), (0.75, 0.0, 0.0), (1.5, 0.0, 0.0)]
    runtime.close()
