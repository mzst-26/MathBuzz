#unit circle template, the angle runs from start to end and the projections follow it
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()



class Main(manim.Scene):

    def construct(self):
        radius = 2.5
        centre = [-2.5, 0, 0]
        circle = manim.Circle(radius=radius, color=manim.WHITE).move_to(centre)
        xAxis = manim.Line([centre[0] - 3, 0, 0], [centre[0] + 3, 0, 0], stroke_width=2)
        yAxis = manim.Line([centre[0], -3, 0], [centre[0], 3, 0], stroke_width=2)
        angle = manim.ValueTracker(p["angleStart"])

        #the point on the circle for the current angle
        def tip():
            a = math.radians(angle.get_value())
            return [centre[0] + radius * math.cos(a), radius * math.sin(a), 0]

        #the radius line
        def radiusLine():
            return manim.Line(centre, tip(), color=manim.YELLOW)

        #the height of the point, which is sin
        def sinLine():
            point = tip()
            return manim.Line([point[0], 0, 0], point, color=manim.RED, stroke_width=6)

        #the width of the point, which is cos
        def cosLine():
            point = tip()
            return manim.Line(centre, [point[0], 0, 0], color=manim.BLUE, stroke_width=6)

        #the values as text
        def readout():
            a = angle.get_value()
            r = math.radians(a)
            text = f"angle = {a:.0f}°   sin = {math.sin(r):.2f}   cos = {math.cos(r):.2f}"
            return lamanim.label(text, 26).to_corner(manim.UR)

        self.play(manim.Create(xAxis), manim.Create(yAxis), manim.Create(circle), run_time=1.5)
        parts = [manim.always_redraw(radiusLine)]
        if p["show"] in ("sin", "both"):
            parts.append(manim.always_redraw(sinLine))
        if p["show"] in ("cos", "both"):
            parts.append(manim.always_redraw(cosLine))
        parts.append(manim.always_redraw(readout))
        for part in parts:
            self.add(part)
        turn = abs(p["angleEnd"] - p["angleStart"])
        self.play(angle.animate.set_value(p["angleEnd"]), run_time=max(2.0, min(10.0, turn / 60.0)),
                  rate_func=manim.linear)
        self.wait(1.5)
