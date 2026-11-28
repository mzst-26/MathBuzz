#probability tree template, second[j].p[i] is the chance of outcome j after first outcome i
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()



class Main(manim.Scene):

    def construct(self):
        first = p["first"]
        second = p["second"]
        root = manim.Dot([-5.5, 0, 0])
        self.play(manim.FadeIn(root))
        lines = {}
        ends = []
        gap = 6.0 / len(first)
        for i in range(len(first)):
            y = 3 - gap * (i + 0.5)
            end = [-2, y, 0]
            line = manim.Line([-5.5, 0, 0], end)
            name = lamanim.label(first[i]["label"], 26).next_to(end, manim.UP, buff=0.1)
            chance = lamanim.label(f"{first[i]['p']:g}", 22, manim.YELLOW).move_to(line.get_center() + [0, 0.25, 0])
            self.play(manim.Create(line), manim.Write(name), manim.Write(chance), run_time=0.8)
            lines[(i, -1)] = line
            ends.append(end)
        for i in range(len(first)):
            small = gap / len(second)
            for j in range(len(second)):
                y = ends[i][1] + gap / 2 - small * (j + 0.5)
                end = [2.5, y, 0]
                line = manim.Line(ends[i], end)
                name = lamanim.label(second[j]["label"], 22).next_to(end, manim.RIGHT, buff=0.15)
                chance = lamanim.label(f"{second[j]['p'][i]:g}", 20, manim.YELLOW)
                chance.move_to(line.get_center() + [0, 0.2, 0])
                self.play(manim.Create(line), manim.FadeIn(name), manim.FadeIn(chance), run_time=0.5)
                lines[(i, j)] = line
        a = min(p["highlight"][0], len(first) - 1)
        b = min(p["highlight"][1], len(second) - 1)
        self.play(lines[(a, -1)].animate.set_color(manim.GREEN).set_stroke(width=8),
                  lines[(a, b)].animate.set_color(manim.GREEN).set_stroke(width=8), run_time=1.2)
        product = first[a]["p"] * second[b]["p"][a]
        event = f"P({first[a]['label']} and {second[b]['label']})"
        text = f"{event} = {first[a]['p']:g} × {second[b]['p'][a]:g} = {product:.4g}"
        result = lamanim.label(text, 26, manim.GREEN).to_edge(manim.DOWN)
        self.play(manim.Write(result), run_time=1.5)
        self.wait(1.5)
