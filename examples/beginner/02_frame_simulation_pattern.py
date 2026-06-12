"""Frame simulation pattern: use .d.on_frame(...) when dt matters.

Run with:
    manim -pql examples/beginner/02_frame_simulation_pattern.py FrameSimulationPattern

Dependency wiring is best for direct relationships. Frame simulation is the
second pattern: a small per-frame function updates state from elapsed time.
"""

from manim import *
from math import cos, sin
import numpy as np

from manim_stateflow import ReactiveScene, d, lift


class FrameSimulationPattern(ReactiveScene):
    def construct(self):
        # theta and omega are simulation state; damping is animated later.
        state = self.state(theta=0.95, omega=0.0, damping=0.04)

        pivot = 1.9 * UP
        length = 2.45
        gravity = 9.8
        # The driver is invisible; it only owns the on_frame callback.
        driver = Point()

        # Convert pendulum angle into the bob position.
        bob = lift(
            lambda theta: pivot + length * np.array([sin(theta), -cos(theta), 0]),
            state.theta,
        )

        # These are ordinary Manim objects. Stateflow mutates their geometry
        # from the reactive bob point, so the pivot remains exactly fixed.
        rod = Line(pivot, bob.get(), color=BLUE_B, stroke_width=6)
        rod.d.apply(lambda line, bob_point: line.put_start_and_end_on(pivot, bob_point), bob)
        pivot_dot = Dot(pivot, radius=0.055, color=WHITE)
        bob_dot = Dot(bob.get(), radius=0.16, color=YELLOW)
        bob_dot.d.move_to(bob)
        tracer = Dot(bob.get(), radius=0.04, color=YELLOW)
        tracer.d.move_to(bob)
        trail = TracedPath(tracer.get_center, dissipating_time=2.2, stroke_color=YELLOW, stroke_width=2)

        title = MathTex(r"\text{frame simulation}")
        title.scale(0.72)
        subtitle = MathTex(r"\Delta t\ \text{updates state each frame}")
        subtitle.scale(0.48).set_color(GREY_B)
        label = VGroup(title, subtitle).arrange(DOWN, aligned_edge=LEFT, buff=0.08)
        label.to_corner(UL, buff=0.45)

        def step(_mob, dt, damping):
            # Clamp large dt spikes so the simple Euler integration stays stable.
            dt = min(dt, 1 / 30)
            theta = state.theta.get()
            omega = state.omega.get()
            acceleration = -(gravity / length) * sin(theta) - damping * omega
            omega = omega + acceleration * dt
            theta = theta + omega * dt
            state.set(theta=theta, omega=omega)

        driver.d.on_frame(step, state.damping)
        driver.d.pause()

        self.add(driver, trail)
        self.play(Write(label), FadeIn(rod), FadeIn(pivot_dot), FadeIn(bob_dot), FadeIn(tracer), run_time=1.2)
        driver.d.resume()
        self.play(state.animate_to(damping=0.18), run_time=3)
        self.wait(4)
