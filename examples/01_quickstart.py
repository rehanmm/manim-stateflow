"""Quickstart: one state value drives a small calculus scene.

Run with:
    manim -pql examples/01_quickstart.py Quickstart

This scene shows the everyday Stateflow pattern:
state -> lift -> d.Object / d.call -> mobject.d.<method>
"""

from manim import *
import numpy as np

from manim_stateflow import ReactiveScene, d, lift


class Quickstart(ReactiveScene):
    def construct(self):
        axes = Axes(
            x_range=[-4, 4, 1],
            y_range=[-2, 2, 1],
            x_length=8,
            y_length=4,
            tips=False,
        )
        curve = axes.plot(lambda t: np.sin(t), x_range=[-PI, PI], color=BLUE, stroke_width=5)

        # One source value. Everything else below depends on this.
        x = self.state(-PI)

        # Derived values update automatically when x changes during self.play(...).
        y = lift(lambda x_value: np.sin(x_value), x)
        slope = lift(lambda x_value: np.cos(x_value), x)
        point = lift(lambda x_value, y_value: axes.c2p(x_value, y_value), x, y)

        # Reactive constructors accept state or lifted values directly.
        dot = d.Dot(point, color=YELLOW, radius=0.1).set_z_index(10)

        # Use d.call when a visual needs custom Manim construction logic.
        tangent = d.call(
            lambda center, m: Line(LEFT, RIGHT, color=ORANGE, stroke_width=5)
            .set_length(2.0)
            .rotate(np.arctan(m))
            .move_to(center),
            point,
            slope,
        )
        guide = d.call(
            lambda x_value, center: DashedLine(
                axes.c2p(x_value, 0),
                center,
                color=GREY_B,
                stroke_width=2,
            ),
            x,
            point,
        )

        # Existing Manim objects can follow reactive objects without add_updater(...).
        value = DecimalNumber(num_decimal_places=2).scale(0.65).set_z_index(10)
        value.d.set_value(y).d.next_to(dot, UP, buff=0.2)

        title = MathTex(r"\text{reactive tangent}").scale(0.74).to_edge(UP, buff=0.35)

        self.play(Write(title), Create(axes), Create(curve), run_time=1.3)
        self.play(FadeIn(guide), FadeIn(tangent), FadeIn(dot), FadeIn(value), run_time=0.8)
        self.play(x.animate_to(PI), run_time=5)
        self.play(x.animate_to(-PI / 2), run_time=3)
        self.wait()
