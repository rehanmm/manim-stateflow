"""Multiple named state fields: change sine parameters one at a time.

Run with:
    manim -pql examples/beginner/05_multiple_state_values_and_types.py MultipleStateValuesAndTypes

The fields live in one ergonomic state object, but each field is still an
independent reactive source.
"""

from manim import *
import numpy as np

from manim_stateflow import ReactiveScene, d, lift


class MultipleStateValuesAndTypes(ReactiveScene):
    def construct(self):
        # Different field types can sit together in one state object.
        state = self.state(
            amplitude=0.65,
            frequency=1.0,
            phase=0.0,
            color="#ffd166",
        )

        axes = Axes(
            x_range=[-4, 4, 1],
            y_range=[-2, 2, 1],
            x_length=8,
            y_length=4,
            tips=False,
        )

        # The wave depends on all four fields.
        wave = d.call(
            lambda amplitude, frequency, phase, color: axes.plot(
                lambda x: amplitude * np.sin(frequency * x + phase),
                x_range=[-4, 4],
                color=color,
                stroke_width=5,
            ),
            state.amplitude,
            state.frequency,
            state.phase,
            state.color,
        )

        # Lift creates a computed string; d.call turns that string into MathTex.
        readout_text = lift(
            lambda amplitude, frequency, phase: (
                rf"A={amplitude:.2f}\quad f={frequency:.2f}\quad \phi={phase:.2f}"
            ),
            state.amplitude,
            state.frequency,
            state.phase,
        )
        readout = d.call(lambda text: MathTex(text, font_size=34).to_edge(UP), readout_text)

        self.play(FadeIn(axes), FadeIn(wave), FadeIn(readout), run_time=0.9)

        # Each play changes one idea so the independence is visible.
        self.play(state.animate_to(amplitude=1.25), run_time=2.2)
        self.play(state.animate_to(frequency=1.8), run_time=2.2)
        self.play(state.animate_to(phase=PI, color="#7dd3fc"), run_time=2.2)
        self.wait()
