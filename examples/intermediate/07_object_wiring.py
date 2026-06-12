"""Object wiring: labels, braces, and values follow reactive geometry.

Run with:
    manim -pql examples/intermediate/07_object_wiring.py ObjectWiring

Use mobject.d.<method>(...) when an existing Manim object should stay attached
to another reactive object. This removes manual updater chains.
"""

from manim import *
import numpy as np

from manim_stateflow import ReactiveScene, d, lift


class ObjectWiring(ReactiveScene):
    def construct(self):
        axes = Axes(
            x_range=[0, 5, 1],
            y_range=[0, 4, 1],
            x_length=6,
            y_length=4,
            tips=False,
        )

        x = self.state(0.6)
        f = lambda value: 0.25 * value * value + 0.45

        # The graph point and its projection are computed from the same x state.
        point = lift(lambda value: axes.c2p(value, f(value)), x)
        x_axis_point = lift(lambda value: axes.c2p(value, 0), x)

        graph = axes.plot(f, x_range=[0, 4.5], color=BLUE, stroke_width=4.5)
        dot = d.Dot(point, color=YELLOW, radius=0.11).set_z_index(6)
        guide = d.call(
            lambda bottom, top: DashedLine(
                bottom,
                top,
                color=GREY_B,
                stroke_width=2,
                dash_length=0.08,
            ),
            x_axis_point,
            point,
        )

        label = MathTex(r"P=(x, f(x))", font_size=32).set_color(WHITE)
        value = DecimalNumber(num_decimal_places=2, font_size=26).set_color(YELLOW)

        # The brace geometry changes size, so it is rebuilt from endpoints.
        def build_brace(bottom, top):
            brace = Brace(Line(bottom, top), RIGHT, buff=0.08)
            brace.set_color(GREY_B)
            return brace

        brace = d.call(
            build_brace,
            x_axis_point,
            point,
        )

        # Existing objects follow reactive anchors and computed values.
        label.d.next_to(dot, UP + LEFT, buff=0.16)
        value.d.set_value(lift(f, x)).d.next_to(brace, RIGHT, buff=0.14)

        intro = MathTex(r"\text{objects follow objects}").scale(0.74).to_edge(UP, buff=0.35)
        self.play(Write(intro), Create(axes), Create(graph), run_time=1.2)
        self.play(FadeIn(guide), FadeIn(brace), FadeIn(value), FadeIn(dot), FadeIn(label), run_time=0.8)
        self.play(x.animate_to(4.2), run_time=4)
        self.wait()
