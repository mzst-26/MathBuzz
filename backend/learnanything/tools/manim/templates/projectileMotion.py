#projectile template, no air resistance, height y = x tan a - g x^2 / (2 v^2 cos^2 a)
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()

gravities = {"earth": 9.81, "moon": 1.62, "mars": 3.71}


#the height of the ball at horizontal distance x
class Path:

    def __init__(self, speed, angle, g):
        self.speed = speed
        self.angle = angle
        self.g = g

    def __call__(self, x):
        c = math.cos(self.angle)
        return x * math.tan(self.angle) - self.g * x * x / (2 * self.speed * self.speed * c * c)


class Main(manim.Scene):

    def construct(self):
        g = gravities[p["gravity"]]
        angle = math.radians(p["angle"])
        speed = p["speed"]
        reach = speed * speed * math.sin(2 * angle) / g
        top = (speed * math.sin(angle)) ** 2 / (2 * g)
        path = Path(speed, angle, g)
        axes = lamanim.makeAxes([0, reach * 1.1], [0, max(top * 1.3, 0.5)], 11, 5.5)
        graph = axes.plot(path, x_range=[0, reach], color=manim.YELLOW)
        ball = manim.Dot(axes.c2p(0, 0), color=manim.RED, radius=0.12)
        title = lamanim.label(f"v = {speed:g} m/s at {p['angle']:g}° on {p['gravity']}", 30).to_edge(manim.UP)
        self.play(manim.Create(axes), manim.Write(title), manim.FadeIn(ball), run_time=1.5)
        flight = 2 * speed * math.sin(angle) / g
        self.play(manim.MoveAlongPath(ball, graph), manim.Create(graph), run_time=max(2.0, min(6.0, flight)),
                  rate_func=manim.linear)
        text = f"range = {reach:.2f} m   max height = {top:.2f} m   time = {flight:.2f} s"
        info = lamanim.label(text, 26, manim.GREEN).to_edge(manim.DOWN)
        self.play(manim.Write(info))
        self.wait(1.5)
