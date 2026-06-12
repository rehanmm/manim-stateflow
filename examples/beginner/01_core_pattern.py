"""Core pattern: state -> lift -> d.Object / d.call -> mobject.d.<method>.

Run with:
    manim -pql examples/beginner/01_core_pattern.py CorePattern

This is the main mental model for Stateflow. Define source state, derive
values with lift(...), build reactive visuals, then wire ordinary Manim
objects to those visuals.
"""

from math import cos, sin

from manim import *
import numpy as np

from manim_stateflow import ReactiveScene, d, lift


class CorePattern(ReactiveScene):
    def construct(self):
        center = ORIGIN

        # state: multiple independent source values in one object
        state = self.state(angle=0.25, radius=1.15)

        # lift: computed values derived from state
        point = lift(
            lambda angle, radius: center
            + radius * np.array([cos(angle), sin(angle), 0.0]),
            state.angle,
            state.radius,
        )

        # d.<ManimMobject>: normal Manim constructors with reactive inputs
        dot = d.Dot(point, radius=0.1, color=YELLOW).set_z_index(5)

        # d.call: custom Manim builders from reactive inputs
        orbit = d.call(
            lambda radius: Circle(radius=radius, color=BLUE)
            .move_to(center)
            .set_stroke(width=4, opacity=0.35),
            state.radius,
        )
        radius_line = d.Line(center, point, color=BLUE, stroke_width=6)

        # mobject.d.<method>: existing objects follow reactive objects
        label = MathTex("p").scale(0.8)
        label.d.next_to(dot, UR, buff=0.12)

        title = MathTex(r"\text{state}\rightarrow\text{lift}\rightarrow\text{object}")
        title.scale(0.68).to_edge(UP, buff=0.45)

        self.play(Write(title), FadeIn(orbit), FadeIn(radius_line), FadeIn(dot), FadeIn(label), run_time=1.4)
        self.play(state.animate_to(angle=TAU * 0.82), run_time=4)
        self.play(state.animate_to(radius=1.75), run_time=2)
        self.wait()
