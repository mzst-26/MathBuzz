#neural network forward pass template, weights come from a seeded random generator
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()

import random


#the sigmoid activation
def sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


#activations of every layer for the inputs and seeded weights
def forward(layers, inputs, seed):
    rng = random.Random(seed)
    values = [list(inputs)]
    weights = []
    for i in range(1, len(layers)):
        layerWeights = []
        out = []
        for u in range(layers[i]):
            row = []
            total = rng.uniform(-0.5, 0.5)
            for v in range(layers[i - 1]):
                w = rng.uniform(-1.5, 1.5)
                row.append(w)
                total += w * values[-1][v]
            layerWeights.append(row)
            out.append(sigmoid(total))
        weights.append(layerWeights)
        values.append(out)
    return values, weights


class Main(manim.Scene):

    def construct(self):
        layers = list(p["layers"])
        layers[0] = len(p["inputs"])
        values, weights = forward(layers, p["inputs"], p["seed"])
        units = []
        for i in range(len(layers)):
            column = []
            x = -5 + 10.0 * i / (len(layers) - 1)
            for u in range(layers[i]):
                y = (layers[i] - 1) / 2.0 - u
                circle = manim.Circle(radius=0.35, color=manim.WHITE).move_to([x, y * 1.3, 0])
                column.append(circle)
            units.append(column)
        links = []
        for i in range(1, len(layers)):
            for u in range(layers[i]):
                for v in range(layers[i - 1]):
                    w = weights[i - 1][u][v]
                    colour = manim.BLUE
                    if w < 0:
                        colour = manim.RED
                    line = manim.Line(units[i - 1][v].get_center(), units[i][u].get_center(), color=colour,
                                      stroke_width=1 + 2 * abs(w), stroke_opacity=0.6)
                    links.append(line)
        everything = []
        for column in units:
            everything.extend(column)
        drawing = []
        for item in links + everything:
            drawing.append(manim.Create(item))
        self.play(*drawing, run_time=1.5)
        for i in range(len(layers)):
            animations = []
            for u in range(layers[i]):
                value = values[i][u]
                level = value
                if i == 0:
                    level = max(0.0, min(1.0, (value + 3) / 6.0))
                animations.append(units[i][u].animate.set_fill(manim.YELLOW, opacity=level))
                number = lamanim.label(f"{value:.2f}", 20).next_to(units[i][u], manim.DOWN, buff=0.05)
                animations.append(manim.FadeIn(number))
            self.play(*animations, run_time=1.2)
        self.wait(1.5)
