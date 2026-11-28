#equation steps template, formulas use latex only when it is installed
import math
import os
import sys

sys.path.insert(0, os.environ["LA_TEMPLATES"])

import lamanim
import manim

p = lamanim.loadParams()



class Main(manim.Scene):

    def construct(self):
        steps = p["steps"]
        current = lamanim.formula(steps[0]["tex"], steps[0]["plain"], 48)
        self.play(manim.Write(current), run_time=1.5)
        self.wait(p["pause"])
        note = None
        for step in steps[1:]:
            new = lamanim.formula(step["tex"], step["plain"], 48)
            animations = [manim.ReplacementTransform(current, new)]
            reason = None
            if step.get("reason"):
                reason = lamanim.label(step["reason"], 28, manim.YELLOW).next_to(new, manim.DOWN, buff=0.6)
                animations.append(manim.FadeIn(reason))
            if note is not None:
                animations.append(manim.FadeOut(note))
            self.play(*animations, run_time=1.5)
            self.wait(p["pause"])
            current = new
            note = reason
        self.play(manim.Indicate(current), run_time=1.2)
        self.wait(1)
