"""Source scenes for README-only GIF previews.

These tiny scenes mirror the three short README snippets. They are not part of
the public example catalog; they only make the README previews reproducible.
"""

from manim import *
import numpy as np

from manim_stateflow import ReactiveScene, d, lift


class TinyMovingDot(ReactiveScene):
    def construct(self):
        x = self.state(-3)
        dot = d.Dot([x, 0, 0], color=YELLOW)

        self.add(NumberLine(x_range=[-4, 4, 1]), dot)
        self.play(x.animate_to(3), run_time=3)


class TinySinePoint(ReactiveScene):
    def construct(self):
        axes = Axes(x_range=[-4, 4, 1], y_range=[-2, 2, 1])
        x = self.state(-3.0)

        y = lift(lambda value: np.sin(value), x)
        point = lift(lambda x_value, y_value: axes.c2p(x_value, y_value), x, y)
        dot = d.Dot(point, color=YELLOW)

        self.add(axes, axes.plot(np.sin, x_range=[-4, 4]), dot)
        self.play(x.animate_to(3.0), run_time=4)


class TinyMixedState(ReactiveScene):
    def construct(self):
        state = self.state(x=-2.5, radius=0.07, color="#ffcc44")

        dot = d.Dot([state.x, 0, 0], radius=state.radius, color=state.color)
        label = MathTex(r"\text{state}").scale(0.45)
        label.d.next_to(dot, UP, buff=0.18)

        self.add(NumberLine(x_range=[-3, 3, 1]), dot, label)
        self.play(
            state.animate_to(x=2.5, radius=0.13, color="#66d9ef"),
            run_time=3,
        )
