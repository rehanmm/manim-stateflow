"""Discrete changes: use jump(...) when smooth interpolation is the wrong idea.

Run with:
    manim -pql examples/beginner/04_jump_is_necessary.py JumpIsNecessary

Rectangle count and text modes should switch through exact states. They should
not interpolate through fractional counts or half-formed strings.
"""

from manim import *

from manim_stateflow import ReactiveScene, d, jump


class JumpIsNecessary(ReactiveScene):
    def construct(self):
        axes = Axes(x_range=[-3, 3, 1], y_range=[0, 4, 1])
        f = lambda x: 0.35 * x * x + 0.4
        graph = axes.plot(f, x_range=[-3, 3], color=BLUE)

        state = self.state(count=5, mode="coarse")
        left, right = -2.2, 2.2

        def build_rectangles(count):
            # count is discrete, so the builder receives exact jump states.
            count = max(1, int(count))
            width = (right - left) / count
            pieces = VGroup()
            for index in range(count):
                x0 = left + index * width
                x1 = x0 + width
                xm = 0.5 * (x0 + x1)
                rect = Polygon(
                    axes.c2p(x0, 0),
                    axes.c2p(x1, 0),
                    axes.c2p(x1, f(xm)),
                    axes.c2p(x0, f(xm)),
                    color=YELLOW,
                    fill_opacity=0.35,
                )
                rect.set_stroke(YELLOW, width=1)
                pieces.add(rect)
            return pieces

        rectangles = d.call(build_rectangles, state.count)
        mode_label = d.call(
            lambda mode: MathTex(rf"\mathrm{{{mode}}}", font_size=34).to_corner(UR),
            state.mode,
        )
        title = MathTex(r"\text{discrete states use }\mathrm{jump}").scale(0.68)
        title.to_edge(UP, buff=0.35)

        self.play(Write(title), Create(axes), Create(graph), run_time=1.2)
        self.play(FadeIn(rectangles), FadeIn(mode_label), run_time=1)
        self.play(
            state.animate.transform(
                count=jump(5, 9, 16, 28),
                mode=jump("coarse", "better", "fine", "final"),
            ).using({
                # The rectangle set changes shape, so replacement is clearer.
                rectangles: ReplacementTransform,
                mode_label: Transform,
            }),
            run_time=5,
        )
        self.wait()
