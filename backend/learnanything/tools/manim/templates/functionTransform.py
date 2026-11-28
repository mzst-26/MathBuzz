#function transformation template, the base graph morphs into the transformed one
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()


#the transformed function a f(b(x - h)) + k
class Transformed:

    def __init__(self, base):
        self.base = base

    def __call__(self, x):
        return p["a"] * self.base(p["b"] * (x - p["h"])) + p["k"]


class Main(manim.Scene):

    def construct(self):
        base = lamanim.baseFunctions[p["function"]]
        moved = Transformed(base)
        xRange = sorted(p["xRange"])
        lowA, highA = lamanim.yRangeOf(base, xRange[0], xRange[1], limit=12)
        lowB, highB = lamanim.yRangeOf(moved, xRange[0], xRange[1], limit=12)
        yRange = [max(-12, min(lowA, lowB)), min(12, max(highA, highB))]
        axes = lamanim.makeAxes(xRange, yRange)
        name = lamanim.baseNames[p["function"]]
        first = lamanim.plotOn(axes, base, xRange, yRange, manim.BLUE)
        second = lamanim.plotOn(axes, moved, xRange, yRange, manim.YELLOW)
        title = lamanim.label("y = " + name, 34).to_edge(manim.UP)
        rule = f"y = {p['a']:g}·f({p['b']:g}(x − {p['h']:g})) + {p['k']:g}"
        after = lamanim.label(rule, 30, manim.YELLOW).to_edge(manim.UP)
        self.play(manim.Create(axes), manim.Write(title), run_time=1.5)
        if first is not None:
            self.play(manim.Create(first), run_time=1.5)
        self.wait(0.5)
        if first is not None and second is not None:
            self.play(manim.ReplacementTransform(first, second), manim.ReplacementTransform(title, after), run_time=2.5)
        elif second is not None:
            self.play(manim.Create(second), manim.ReplacementTransform(title, after), run_time=2)
        self.wait(1.5)
