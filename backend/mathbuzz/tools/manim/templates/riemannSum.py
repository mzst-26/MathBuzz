#riemann sum template, rectangle sums for growing n, then the exact area
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()


#the riemann sum with n rectangles
def riemann(fn, a, b, n, method):
    dx = (b - a) / n
    total = 0.0
    for i in range(n):
        x = a + i * dx
        if method == "right":
            x = a + (i + 1) * dx
        if method == "center":
            x = a + (i + 0.5) * dx
        total += fn(x) * dx
    return total


class Main(manim.Scene):

    def construct(self):
        fn, name = lamanim.chosenFunction(p)
        a = min(p["a"], p["b"])
        b = max(p["a"], p["b"])
        span = b - a
        xRange = [a - span * 0.2, b + span * 0.2]
        ylow, yhigh = lamanim.yRangeOf(fn, xRange[0], xRange[1], limit=30)
        ylow = min(ylow, 0)
        axes = lamanim.makeAxes(xRange, [ylow, yhigh])
        graph = lamanim.plotOn(axes, fn, xRange, [ylow, yhigh], manim.BLUE)
        title = lamanim.label(f"Area under y = {name} from {a:g} to {b:g}", 30).to_edge(manim.UP)
        self.play(manim.Create(axes), manim.Write(title), run_time=1.5)
        if graph is None:
            self.wait(1)
            return
        self.play(manim.Create(graph), run_time=1.5)
        rects = None
        info = None
        for n in p["nList"]:
            new = axes.get_riemann_rectangles(graph, x_range=[a, b], dx=span / n, input_sample_type=p["method"],
                                              fill_opacity=0.6, stroke_width=1)
            total = riemann(fn, a, b, n, p["method"])
            text = lamanim.label(f"n = {n}   sum ≈ {total:.4f}", 28, manim.YELLOW).to_corner(manim.DR)
            if rects is None:
                self.play(manim.Create(new), manim.FadeIn(text), run_time=1.5)
            else:
                self.play(manim.ReplacementTransform(rects, new), manim.ReplacementTransform(info, text), run_time=1.5)
            rects = new
            info = text
            self.wait(0.6)
        exact = riemann(fn, a, b, 4000, "center")
        area = axes.get_area(graph, x_range=[a, b], color=manim.GREEN, opacity=0.6)
        final = lamanim.label(f"exact area ≈ {exact:.4f}", 28, manim.GREEN).to_corner(manim.DR)
        self.play(manim.ReplacementTransform(rects, area), manim.ReplacementTransform(info, final), run_time=2)
        self.wait(1.5)
