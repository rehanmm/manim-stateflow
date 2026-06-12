"""Custom Python object state: switch dataclass values with jump(...).

Run with:
    manim -pql examples/intermediate/09_custom_python_object_state.py CustomPythonObjectState

Arbitrary Python objects can be state. If they do not have a meaningful smooth
interpolation, use jump(...) to move through exact object states.
"""

from dataclasses import dataclass

from manim import *

from manim_stateflow import ReactiveScene, d, jump


@dataclass(frozen=True)
class CardState:
    title: str
    color: str
    level: int


class CustomPythonObjectState(ReactiveScene):
    def construct(self):
        # Each dataclass instance is one exact visual state.
        states = (
            CardState("draft", "#f97316", 1),
            CardState("review", "#38bdf8", 2),
            CardState("final", "#22c55e", 3),
        )
        state = self.state(card=states[0])

        def build_card(card):
            # d.call maps the current dataclass into a complete card mobject.
            box = RoundedRectangle(corner_radius=0.15, width=3.8, height=1.7, color=card.color)
            box.set_fill(card.color, opacity=0.22)
            title = MathTex(rf"\mathrm{{{card.title}}}", font_size=40)
            dots = VGroup(*[
                Dot(radius=0.07, color=card.color, fill_opacity=1.0 if index < card.level else 0.18)
                for index in range(3)
            ]).arrange(RIGHT, buff=0.16)
            dots.next_to(title, DOWN, buff=0.22)
            return VGroup(box, title, dots)

        card = d.call(build_card, state.card)

        self.play(FadeIn(card), run_time=0.8)
        self.play(
            state.animate.transform(card=jump(*states)).using({
                # Replacing the card keeps the discrete state changes readable.
                card: ReplacementTransform,
            }),
            run_time=4,
        )
        self.wait()
