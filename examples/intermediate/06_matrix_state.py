"""Matrix state: a NumPy matrix drives a linear transformation.

Run with:
    manim -pql examples/intermediate/06_matrix_state.py MatrixState

Stateflow can animate structured numeric state. Here one 2x2 matrix controls
the transformed grid, unit square, and basis arrows.
"""

from manim import *
import numpy as np

from manim_stateflow import ReactiveScene, d


class MatrixState(ReactiveScene):
    def construct(self):
        # Same-shaped NumPy arrays interpolate smoothly with animate_to(...).
        start = np.array([[1.0, 0.0], [0.0, 1.0]])
        target = np.array([[1.1, 0.45], [-0.35, 0.95]], dtype=float)
        state = self.state(matrix=start)

        basis_i = np.array([1, 0, 0], dtype=float)
        basis_j = np.array([0, 1, 0], dtype=float)
        x_values = np.linspace(-2.5, 2.5, 6)
        y_values = np.linspace(-1.5, 1.5, 4)

        def apply_matrix(matrix, point):
            matrix = np.asarray(matrix, dtype=float)
            x, y = matrix @ np.array(point[:2], dtype=float)
            return np.array([x, y, 0.0])

        def build_grid(matrix, color, opacity, stroke_width):
            matrix = np.asarray(matrix, dtype=float)
            lines = VGroup()
            for x in x_values:
                lines.add(
                    Line(
                        apply_matrix(matrix, [x, y_values[0], 0]),
                        apply_matrix(matrix, [x, y_values[-1], 0]),
                    )
                )
            for y in y_values:
                lines.add(
                    Line(
                        apply_matrix(matrix, [x_values[0], y, 0]),
                        apply_matrix(matrix, [x_values[-1], y, 0]),
                    )
                )
            lines.set_stroke(color, width=stroke_width, opacity=opacity)
            return lines

        def build_linear_image(matrix):
            # d.call rebuilds this whole geometric image from the matrix.
            grid = build_grid(matrix, BLUE_B, 0.72, 2.4)
            square = Polygon(
                apply_matrix(matrix, [-1, -1, 0]),
                apply_matrix(matrix, [1, -1, 0]),
                apply_matrix(matrix, [1, 1, 0]),
                apply_matrix(matrix, [-1, 1, 0]),
                color=YELLOW,
                fill_color=YELLOW,
                fill_opacity=0.08,
            )
            square.set_stroke(YELLOW, width=4)
            i_arrow = Arrow(
                ORIGIN,
                apply_matrix(matrix, 1.35 * basis_i),
                buff=0,
                color=RED_C,
                stroke_width=5,
                max_tip_length_to_length_ratio=0.15,
            )
            j_arrow = Arrow(
                ORIGIN,
                apply_matrix(matrix, 1.35 * basis_j),
                buff=0,
                color=GREEN_C,
                stroke_width=5,
                max_tip_length_to_length_ratio=0.15,
            )
            return VGroup(grid, square, i_arrow, j_arrow)

        original_grid = build_grid(start, GREY_B, 0.22, 1.2)
        transformed = d.call(build_linear_image, state.matrix)
        formula = MathTex(
            r"A=\begin{pmatrix}1.1&0.45\\-0.35&0.95\end{pmatrix}"
        )
        formula.scale(0.68).to_corner(UL, buff=0.45)

        self.play(Write(formula), FadeIn(original_grid), run_time=1.2)
        self.play(FadeIn(transformed), run_time=0.7)
        self.play(state.animate_to(matrix=target), run_time=4)
        self.wait()
