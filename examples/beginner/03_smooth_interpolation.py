"""Smooth interpolation: numeric values, arrays, and colors animate naturally.

Run with:
    manim -pql examples/beginner/03_smooth_interpolation.py SmoothInterpolation

Use animate_to(...) for values that have a meaningful in-between state.
"""

from manim import *
import numpy as np

from manim_stateflow import ReactiveScene, d


class SmoothInterpolation(ReactiveScene):
    def construct(self):
        # A named state can hold multiple independent fields.
        state = self.state(
            point=np.array([-2.4, -0.7, 0.0]),
            radius=0.05,
            color="#ff6b6b",
        )

        plane = NumberPlane(x_range=[-3, 3, 1], y_range=[-2, 2, 1])

        # Dot and arrow both read from the same state, so they update together.
        dot = d.Dot(state.point, radius=state.radius, color=state.color).set_z_index(5)
        vector = d.Arrow(ORIGIN, state.point, buff=0, color=state.color)

        title = MathTex(r"\text{smooth interpolation}").scale(0.72).to_edge(UP, buff=0.35)

        self.play(Write(title), FadeIn(plane), FadeIn(vector), FadeIn(dot), run_time=1.2)
        self.play(
            state.animate_to(
                point=np.array([2.2, 1.1, 0.0]),
                radius=0.10,
                color="#4cc9f0",
            ),
            run_time=4,
        )
        self.wait()
