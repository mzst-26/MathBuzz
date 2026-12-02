#matrix transformation template, the plane and i hat and j hat move under the matrix
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()

import numpy


class Main(manim.Scene):

    def construct(self):
        matrix = numpy.array(p["matrix"], dtype=float)
        plane = manim.NumberPlane(x_range=[-8, 8, 1], y_range=[-5, 5, 1],
                                  background_line_style={"stroke_opacity": 0.5})
        iHat = manim.Vector([1, 0], color=manim.GREEN)
        jHat = manim.Vector([0, 1], color=manim.RED)
        moving = manim.VGroup(plane, iHat, jHat)
        rows = matrix.tolist()
        det = numpy.linalg.det(matrix)
        text = f"[[{rows[0][0]:g}, {rows[0][1]:g}], [{rows[1][0]:g}, {rows[1][1]:g}]]   det = {det:.2f}"
        title = lamanim.label(text, 28).to_corner(manim.UL)
        title.add_background_rectangle()
        self.play(manim.Create(plane), manim.GrowArrow(iHat), manim.GrowArrow(jHat), run_time=1.5)
        if p["showEigen"]:
            values, vectors = numpy.linalg.eig(matrix)
            for i in range(len(values)):
                if abs(values[i].imag) > 1e-9:
                    continue
                direction = vectors[:, i].real
                line = manim.Line([-8 * direction[0], -8 * direction[1], 0], [8 * direction[0], 8 * direction[1], 0],
                                  color=manim.YELLOW, stroke_width=3)
                moving.add(line)
                self.play(manim.Create(line), run_time=0.8)
        self.play(manim.Write(title))
        self.play(manim.ApplyMatrix(matrix, moving), run_time=3)
        self.wait(1.5)
