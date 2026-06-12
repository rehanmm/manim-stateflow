"""Advanced 3D: rebuild a Surface from state with d.call(...).

Run with:
    manim -pql examples/advanced/11_reactive_surface_3d.py ReactiveSurface3D

The same 2D Stateflow pattern works in ReactiveThreeDScene: state drives a
custom builder, and normal Manim camera/rendering still owns the scene.
"""

from __future__ import annotations

import numpy as np
from manim import *

from manim_stateflow import ReactiveThreeDScene, d


class ReactiveSurface3D(ReactiveThreeDScene):
    def construct(self):
        axes = ThreeDAxes(
            x_range=[-2, 2, 1],
            y_range=[-2, 2, 1],
            z_range=[0, 1.5, 0.5],
            x_length=5,
            y_length=5,
            z_length=3,
        )

        state = self.state(c=-1.0)

        # c controls how sharply the Gaussian surface falls off.
        surface = d.call(
            lambda c: Surface(
                lambda u, v: axes.c2p(u, v, np.exp(c * (u * u + v * v))),
                u_range=[-2, 2],
                v_range=[-2, 2],
                resolution=(11, 11),
                fill_opacity=0.75,
                checkerboard_colors=[BLUE_D, BLUE_E],
            ),
            state.c,
        )

        label = MathTex("c =").to_corner(UL)
        value = DecimalNumber(num_decimal_places=2)
        intro = MathTex(r"\text{reactive surface}").scale(0.72).to_edge(UP)

        # Fixed-in-frame UI can still read reactive state.
        value.d.set_value(state.c).d.next_to(label, RIGHT)

        self.set_camera_orientation(phi=65 * DEGREES, theta=-35 * DEGREES)
        self.add_fixed_in_frame_mobjects(intro, label, value)
        self.add(axes, surface, label, value)
        self.play(Write(intro), run_time=1.0)
        self.play(state.animate_to(c=-0.25), run_time=3)
        self.play(state.animate_to(c=-1.5), run_time=3)
        self.wait()
