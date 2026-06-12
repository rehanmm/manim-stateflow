"""d.call(...) vs .d.apply(...): rebuild a mobject or mutate an existing one.

Run with:
    manim -pql examples/intermediate/10_call_vs_apply.py CallVsApply

Use d.call(...) when the output object is naturally rebuilt from state. Use
.d.apply(...) when you already own a Manim object and want to update it.
"""

from manim import *

from manim_stateflow import ReactiveScene, d, jump


def build_bars(count, *, color=BLUE):
    count = max(1, int(count))
    bars = VGroup()
    for index in range(count):
        height = 0.35 + 0.08 * (index % 5)
        bar = Rectangle(width=0.24, height=height)
        bar.set_fill(color, opacity=0.45)
        bar.set_stroke(color, width=1.5)
        bars.add(bar)
    bars.arrange(RIGHT, buff=0.07, aligned_edge=DOWN)
    return bars


class CallVsApply(ReactiveScene):
    def construct(self):
        state = self.state(count=4)

        top_anchor = 1.15 * UP
        bottom_anchor = 1.25 * DOWN

        call_label = MathTex(r"\texttt{d.call}\ \text{rebuilds}", font_size=32)
        call_label.to_edge(LEFT).shift(top_anchor)
        apply_label = MathTex(r"\texttt{.d.apply}\ \text{mutates}", font_size=32)
        apply_label.to_edge(LEFT).shift(bottom_anchor)

        rebuilt = d.call(
            lambda count: build_bars(count, color=BLUE).move_to(top_anchor),
            state.count,
        )

        # This group is created once and then mutated by the callback below.
        mutated = VGroup()

        def redraw(group, count):
            group.become(build_bars(count, color=YELLOW).move_to(bottom_anchor))

        mutated.d.apply(redraw, state.count)

        # Apply effects run during flush; calling once gives mutated an initial shape.
        self.flush()

        title = MathTex(r"\text{rebuild vs mutate}").scale(0.76).to_edge(UP, buff=0.35)
        self.play(Write(title), FadeIn(call_label), FadeIn(apply_label), run_time=1.1)
        self.play(Create(rebuilt), Create(mutated), run_time=1)
        self.play(
            state.animate.transform(count=jump(4, 7, 11, 16)).using({
                # Count changes are discrete, so replacement makes the change explicit.
                (rebuilt, mutated): ReplacementTransform,
            }),
            run_time=4,
        )
        self.wait()
