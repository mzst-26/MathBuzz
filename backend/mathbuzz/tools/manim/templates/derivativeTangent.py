#derivative template, the secant through x0 and x0 + h turns into the tangent
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()


#the slope between x0 and x0 + h
def slopeOf(fn, x0, h):
    return (fn(x0 + h) - fn(x0)) / h


class Main(manim.Scene):

    def construct(self):
        fn, name = lamanim.chosenFunction(p)
        xRange = sorted(p["xRange"])
        x0 = p["x0"]
        if lamanim.valueAt(fn, x0) is None or lamanim.valueAt(fn, x0 + p["hStart"]) is None:
            x0 = (xRange[0] + xRange[1]) / 2.0
        ylow, yhigh = lamanim.yRangeOf(fn, xRange[0], xRange[1], limit=20)
        axes = lamanim.makeAxes(xRange, [ylow, yhigh])
        graph = lamanim.plotOn(axes, fn, xRange, [ylow, yhigh], manim.BLUE)
        title = lamanim.label("y = " + name, 32).to_edge(manim.UP)
        h = manim.ValueTracker(p["hStart"])

        #the secant line drawn long enough to cross the axes
        def secant():
            slope = slopeOf(fn, x0, h.get_value())
            y0 = fn(x0)
            left = xRange[0]
            right = xRange[1]
            start = axes.c2p(left, y0 + slope * (left - x0))
            end = axes.c2p(right, y0 + slope * (right - x0))
            return manim.Line(start, end, color=manim.YELLOW)

        #the moving point at x0 + h
        def movingDot():
            x = x0 + h.get_value()
            return manim.Dot(axes.c2p(x, fn(x)), color=manim.YELLOW)

        #the slope as text
        def slopeText():
            value = slopeOf(fn, x0, h.get_value())
            text = f"h = {h.get_value():.2f}   slope = {value:.3f}"
            return lamanim.label(text, 26, manim.YELLOW).to_corner(manim.DR)

        line = manim.always_redraw(secant)
        dot = manim.always_redraw(movingDot)
        info = manim.always_redraw(slopeText)
        fixed = manim.Dot(axes.c2p(x0, fn(x0)), color=manim.RED)
        self.play(manim.Create(axes), manim.Write(title), run_time=1.5)
        if graph is not None:
            self.play(manim.Create(graph), run_time=1.5)
        self.play(manim.FadeIn(fixed), manim.FadeIn(dot), manim.Create(line), manim.FadeIn(info))
        self.play(h.animate.set_value(0.001), run_time=5, rate_func=manim.smooth)
        tangent = lamanim.label("the secant became the tangent", 28).next_to(title, manim.DOWN)
        self.play(manim.Write(tangent))
        self.wait(1.5)
