"""Custom builder with d.call(...): rebuild a composed Manim visual from state.

Run with:
    manim -pql examples/intermediate/08_d_call_custom_builder.py DCallCustomBuilder

d.call(...) is useful when one reactive value should rebuild a whole group,
not just one constructor argument.
"""

from manim import *
import numpy as np

from manim_stateflow import ReactiveScene, d


class DCallCustomBuilder(ReactiveScene):
    def construct(self):
        state = self.state(series=np.array([0.5, 1.1, 0.75, 1.45, 0.9], dtype=float))
        baseline_y = -1.05

        def build_chart(series):
            # This builder returns the moving part of the visual from one state array.
            values = np.asarray(series, dtype=float)
            width = 0.42
            gap = 0.28
            left = -((len(values) - 1) * (width + gap)) / 2
            bars = VGroup()
            top_points = []

            for index, value in enumerate(values):
                x = left + index * (width + gap)
                bar = Rectangle(
                    width=width,
                    height=max(value, 0.05),
                    stroke_color=BLUE_B,
                    stroke_width=2,
                    fill_color=BLUE_C,
                    fill_opacity=0.45,
                )
                bar.move_to([x, baseline_y + value / 2, 0])
                bars.add(bar)
                top_points.append([x, baseline_y + value, 0])

            trend = VMobject(color=YELLOW, stroke_width=3)
            trend.set_points_as_corners(top_points)
            return VGroup(bars, trend)

        # Stateflow calls build_chart whenever the array changes.
        chart = d.call(build_chart, state.series)
        baseline = Line(
            [-1.85, baseline_y, 0],
            [1.85, baseline_y, 0],
            color=GREY_B,
            stroke_width=2,
        )

        title = MathTex(r"\texttt{d.call}(\text{builder},\ \text{state})")
        title.scale(0.78).to_edge(UP)
        subtitle = MathTex(r"\text{one value rebuilds one composed mobject}")
        subtitle.scale(0.46).next_to(title, DOWN, buff=0.12)

        self.play(Write(title), FadeIn(subtitle, shift=0.12 * UP), run_time=1.4)
        self.play(Create(baseline), FadeIn(chart, shift=0.18 * UP), run_time=0.8)
        self.play(
            state.animate_to(series=np.array([1.35, 0.7, 1.6, 0.85, 1.2], dtype=float)),
            run_time=3,
        )
        self.play(
            state.animate_to(series=np.array([0.75, 1.45, 1.0, 1.65, 0.62], dtype=float)),
            run_time=2.5,
        )
        self.wait()
