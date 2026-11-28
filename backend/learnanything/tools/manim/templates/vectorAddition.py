#vector addition template, u then v from the tip of u, then the resultant
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()



class Main(manim.Scene):

    def construct(self):
        u = p["u"]
        v = p["v"]
        total = [u[0] + v[0], u[1] + v[1]]
        plane = manim.NumberPlane(x_range=[-7, 7, 1], y_range=[-4, 4, 1],
                                  background_line_style={"stroke_opacity": 0.4})
        origin = plane.c2p(0, 0)
        uArrow = manim.Arrow(origin, plane.c2p(u[0], u[1]), buff=0, color=manim.BLUE)
        vArrow = manim.Arrow(origin, plane.c2p(v[0], v[1]), buff=0, color=manim.GREEN)
        uLabel = lamanim.label(p["uName"], 30, manim.BLUE).next_to(uArrow.get_center(), manim.DOWN)
        vLabel = lamanim.label(p["vName"], 30, manim.GREEN).next_to(vArrow.get_center(), manim.LEFT)
        self.play(manim.Create(plane), run_time=1.5)
        self.play(manim.GrowArrow(uArrow), manim.Write(uLabel))
        self.play(manim.GrowArrow(vArrow), manim.Write(vLabel))
        moved = manim.Arrow(plane.c2p(u[0], u[1]), plane.c2p(total[0], total[1]), buff=0, color=manim.GREEN)
        self.play(manim.ReplacementTransform(vArrow, moved), vLabel.animate.next_to(moved.get_center(), manim.RIGHT),
                  run_time=2)
        sumArrow = manim.Arrow(origin, plane.c2p(total[0], total[1]), buff=0, color=manim.YELLOW)
        text = f"{p['uName']} + {p['vName']} = ({total[0]:g}, {total[1]:g})"
        sumLabel = lamanim.label(text, 30, manim.YELLOW).to_corner(manim.UL)
        self.play(manim.GrowArrow(sumArrow), manim.Write(sumLabel), run_time=1.5)
        self.wait(1.5)
