#sorting template, the swaps are worked out first, then each swap is animated
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()


#the swaps of a sort as pairs of positions, the list is sorted in place
def swapsOf(values, algorithm):
    swaps = []
    n = len(values)
    if algorithm == "bubble":
        for i in range(n):
            for j in range(n - 1 - i):
                if values[j] > values[j + 1]:
                    values[j], values[j + 1] = values[j + 1], values[j]
                    swaps.append((j, j + 1))
    elif algorithm == "insertion":
        for i in range(1, n):
            j = i
            while j > 0 and values[j - 1] > values[j]:
                values[j - 1], values[j] = values[j], values[j - 1]
                swaps.append((j - 1, j))
                j -= 1
    else:
        for i in range(n):
            smallest = i
            for j in range(i + 1, n):
                if values[j] < values[smallest]:
                    smallest = j
            if smallest != i:
                values[i], values[smallest] = values[smallest], values[i]
                swaps.append((i, smallest))
    return swaps


class Main(manim.Scene):

    def construct(self):
        values = list(p["values"])
        swaps = swapsOf(list(values), p["algorithm"])
        n = len(values)
        width = 10.0 / n
        biggest = max(values)
        bars = []
        for i in range(n):
            height = 5.0 * values[i] / biggest
            bar = manim.Rectangle(width=width * 0.8, height=height, fill_color=manim.BLUE, fill_opacity=0.8,
                                  stroke_width=1)
            bar.move_to([-5 + width * (i + 0.5), -3 + height / 2, 0])
            number = lamanim.label(values[i], 24).next_to(bar, manim.DOWN, buff=0.1)
            bars.append(manim.VGroup(bar, number))
        title = lamanim.label(p["algorithm"].capitalize() + " sort", 34).to_edge(manim.UP)
        intro = [manim.Write(title)]
        for bar in bars:
            intro.append(manim.FadeIn(bar))
        self.play(*intro, run_time=1.5)
        step = 2.4 / max(1, len(swaps)) * 4
        step = max(0.25, min(0.8, step))
        for a, b in swaps:
            xa = bars[a].get_x()
            xb = bars[b].get_x()
            self.play(bars[a].animate.set_x(xb), bars[b].animate.set_x(xa), run_time=step)
            bars[a], bars[b] = bars[b], bars[a]
        done = lamanim.label(f"sorted with {len(swaps)} swaps", 28, manim.GREEN).next_to(title, manim.DOWN)
        self.play(manim.Write(done))
        self.wait(1.5)
