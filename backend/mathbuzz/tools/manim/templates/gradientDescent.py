#gradient descent template, the point moves by minus the learning rate times the slope
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()


#the loss curves
def bowl(x):
    return 0.5 * x * x


def wavy(x):
    return 0.3 * x * x + math.sin(2 * x)


def steep(x):
    return 2 * x * x


def flat(x):
    return 0.05 * x ** 4


curves = {"bowl": bowl, "wavy": wavy, "steep": steep, "flat": flat}


#the slope of fn at x by a small difference
def slope(fn, x):
    return (fn(x + 1e-5) - fn(x - 1e-5)) / 2e-5


class Main(manim.Scene):

    def construct(self):
        fn = curves[p["curve"]]
        xs = [p["start"]]
        for i in range(p["steps"]):
            nextX = xs[-1] - p["learningRate"] * slope(fn, xs[-1])
            nextX = max(-5.0, min(5.0, nextX))
            xs.append(nextX)
        ylow, yhigh = lamanim.yRangeOf(fn, -5, 5, limit=25)
        axes = lamanim.makeAxes([-5, 5], [ylow, yhigh])
        graph = lamanim.plotOn(axes, fn, [-5, 5], [ylow, yhigh], manim.BLUE)
        title = lamanim.label(f"learning rate = {p['learningRate']:g}", 32).to_edge(manim.UP)
        self.play(manim.Create(axes), manim.Write(title), run_time=1.5)
        if graph is not None:
            self.play(manim.Create(graph), run_time=1.5)
        dot = manim.Dot(axes.c2p(xs[0], fn(xs[0])), color=manim.YELLOW, radius=0.1)
        self.play(manim.FadeIn(dot))
        info = None
        each = max(0.2, min(0.8, 8.0 / len(xs)))
        for i in range(1, len(xs)):
            text = lamanim.label(f"step {i}: x = {xs[i]:.3f}  loss = {fn(xs[i]):.3f}", 26).to_corner(manim.DR)
            jump = manim.Line(axes.c2p(xs[i - 1], fn(xs[i - 1])), axes.c2p(xs[i], fn(xs[i])), color=manim.YELLOW,
                              stroke_width=2)
            animations = [dot.animate.move_to(axes.c2p(xs[i], fn(xs[i]))), manim.Create(jump)]
            if info is None:
                animations.append(manim.FadeIn(text))
            else:
                animations.append(manim.ReplacementTransform(info, text))
            self.play(*animations, run_time=each)
            info = text
        self.wait(1.5)
