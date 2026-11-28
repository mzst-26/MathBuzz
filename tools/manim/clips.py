"""Pre-rendered MathBuzz lesson clips. Re-render with tools/manim/render.sh."""
from manim import *

BG, INK, ACC, TEAL = "#FAF9F5", "#1F1E1D", "#C96442", "#2F6F6A"
config.background_color = BG


def T(s, size=30, color=INK):
    return Text(s, font_size=size, color=color)


def axes(xr, yr, w=7, h=4.4):
    a = Axes(x_range=xr, y_range=yr, x_length=w, y_length=h,
             axis_config={"color": INK, "stroke_width": 2, "include_ticks": True, "include_tip": False})
    labels = VGroup(T("x", 24).next_to(a.x_axis, RIGHT, buff=0.1), T("y", 24).next_to(a.y_axis, UP, buff=0.1))
    return a, labels


class StraightLines(Scene):
    def construct(self):
        a, lab = axes([-1, 7, 1], [-1, 8, 1])
        a.shift(LEFT * 1.6 + DOWN * 0.2)
        lab.shift(LEFT * 1.6 + DOWN * 0.2)
        m, c = ValueTracker(0.5), ValueTracker(1)
        line = always_redraw(lambda: a.plot(lambda x: m.get_value() * x + c.get_value(), x_range=[-1, 7], color=ACC, stroke_width=5)
                             .set_z_index(2))
        # clip to axes region
        def tri():
            mv, cv = m.get_value(), c.get_value()
            p0, p1, p2 = a.c2p(2, mv * 2 + cv), a.c2p(4, mv * 2 + cv), a.c2p(4, mv * 4 + cv)
            run = Line(p0, p1, color=TEAL, stroke_width=4)
            rise = Line(p1, p2, color=TEAL, stroke_width=4)
            return VGroup(run, rise, T("1", 22, TEAL).move_to((p0 + p1) / 2 + DOWN * 0.3),
                          T("m", 22, TEAL).move_to(p2 * 0 + (p1 + p2) / 2 + RIGHT * 0.3))
        tri_m = always_redraw(tri)
        # rise label shows run=2 so label "2" and rise "2m"
        def tri2():
            g = tri()
            g[2] = T("2", 22, TEAL).move_to(g[2])
            g[3] = T(f"{2 * m.get_value():.1f}", 22, TEAL).move_to(g[3])
            return g
        tri_m = always_redraw(tri2)
        yint = always_redraw(lambda: Dot(a.c2p(0, c.get_value()), color=TEAL, radius=0.1).set_z_index(3))
        formula = always_redraw(lambda: T(f"y = {m.get_value():.1f}x + {c.get_value():.1f}", 34)
                                .to_edge(RIGHT, buff=0.7).shift(UP * 1.2))
        mtxt = always_redraw(lambda: T(f"gradient m = {m.get_value():.1f}", 26, TEAL).next_to(formula, DOWN, aligned_edge=LEFT, buff=0.5))
        ctxt = always_redraw(lambda: T(f"y-intercept c = {c.get_value():.1f}", 26, TEAL).next_to(mtxt, DOWN, aligned_edge=LEFT, buff=0.3))
        self.add(a, lab)
        self.play(FadeIn(formula), FadeIn(mtxt), FadeIn(ctxt), Create(line), FadeIn(tri_m), FadeIn(yint), run_time=1.5)
        self.play(m.animate.set_value(3), run_time=4, rate_func=smooth)
        self.play(m.animate.set_value(1), run_time=1.5)
        self.play(c.animate.set_value(5), run_time=3, rate_func=smooth)
        self.play(c.animate.set_value(2), run_time=1.5)
        self.wait(1)


class Quadratics(Scene):
    def construct(self):
        a, lab = axes([-5, 5, 1], [-3, 7, 1])
        a.shift(LEFT * 1.6)
        lab.shift(LEFT * 1.6)
        A, H, K = ValueTracker(1), ValueTracker(0), ValueTracker(-2)
        def qrange():
            av, hv, kv = A.get_value(), H.get_value(), K.get_value()
            d = max((6.8 - kv) / av, 0.01) ** 0.5
            return [max(-5, hv - d), min(5, hv + d), 0.05]
        curve = always_redraw(lambda: a.plot(lambda x: A.get_value() * (x - H.get_value()) ** 2 + K.get_value(),
                                              x_range=qrange(), color=ACC, stroke_width=5, use_smoothing=False)
                              .set_z_index(2))
        vert = always_redraw(lambda: Dot(a.c2p(H.get_value(), K.get_value()), color=TEAL, radius=0.11).set_z_index(3))

        def roots():
            av, hv, kv = A.get_value(), H.get_value(), K.get_value()
            g = VGroup()
            if -kv / av >= 0:
                d = (-kv / av) ** 0.5
                for r in {hv - d, hv + d}:
                    g.add(Dot(a.c2p(r, 0), color=INK, radius=0.1).set_z_index(3))
            return g
        rts = always_redraw(roots)
        formula = T("y = a(x - h)² + k", 34).to_edge(RIGHT, buff=0.6).shift(UP * 1.5)
        vtxt = always_redraw(lambda: T(f"vertex ({H.get_value():.1f}, {K.get_value():.1f})", 26, TEAL).next_to(formula, DOWN, aligned_edge=LEFT, buff=0.5))
        atxt = always_redraw(lambda: T(f"a = {A.get_value():.1f}", 26, TEAL).next_to(vtxt, DOWN, aligned_edge=LEFT, buff=0.3))
        rtxt = always_redraw(lambda: T(f"{len(roots())} root{'s' if len(roots()) != 1 else ''}", 26, INK).next_to(atxt, DOWN, aligned_edge=LEFT, buff=0.3))
        self.add(a, lab)
        self.play(FadeIn(formula), FadeIn(vtxt), FadeIn(atxt), FadeIn(rtxt), Create(curve), FadeIn(vert), run_time=1.5)
        self.play(H.animate.set_value(2.5), run_time=2.2)
        self.play(K.animate.set_value(2), run_time=2.5)   # vertex above axis: roots vanish
        self.play(K.animate.set_value(-2), H.animate.set_value(-1), run_time=2.5)
        self.play(A.animate.set_value(2), run_time=2)
        self.wait(1)


class Fractions(Scene):
    def construct(self):
        W, Hh = 9.0, 1.4
        def bar(n, shaded):
            g = VGroup()
            for i in range(n):
                r = Rectangle(width=W / n, height=Hh, stroke_color=INK, stroke_width=3,
                              fill_color=ACC if i < shaded else BG, fill_opacity=1)
                g.add(r)
            return g.arrange(RIGHT, buff=0).move_to(UP * 0.6)
        b4 = bar(4, 3)
        f4 = T("3/4", 54, ACC).next_to(b4, DOWN, buff=0.7)
        self.play(Create(VGroup(*[Rectangle(width=W / 4, height=Hh, stroke_color=INK, stroke_width=3)
                                  .move_to(b4[i]) for i in range(4)])), run_time=1.5)
        self.play(*[FadeIn(b4[i]) for i in range(3)], run_time=1.5)
        self.add(b4)
        self.play(Write(f4), run_time=1)
        self.wait(1)
        b8 = bar(8, 6)
        f8 = T("6/8", 54, TEAL).next_to(b8, DOWN, buff=0.7)
        self.play(Transform(b4, b8), Transform(f4, f8), run_time=2.5)
        self.wait(0.8)
        eq = T("6/8 = 3/4", 54, INK).next_to(b8, DOWN, buff=0.7)
        self.play(Transform(f4, eq), run_time=1.2)
        self.wait(2)


class LinearEquations(Scene):
    def construct(self):
        a, lab = axes([0, 6, 1], [0, 9, 1])
        a.shift(LEFT * 1.8)
        lab.shift(LEFT * 1.8)
        S, C, R = ValueTracker(2), ValueTracker(1), ValueTracker(7)
        line = always_redraw(lambda: a.plot(lambda x: S.get_value() * x + C.get_value(), x_range=[0, 4, 0.05],
                                            color=ACC, stroke_width=5).set_z_index(2))
        hor = always_redraw(lambda: Line(a.c2p(0, R.get_value()), a.c2p(6, R.get_value()), color=TEAL, stroke_width=4).set_z_index(1))
        dot = always_redraw(lambda: Dot(a.c2p(3, R.get_value()), color=INK, radius=0.12).set_z_index(3))
        drop = always_redraw(lambda: DashedLine(a.c2p(3, R.get_value()), a.c2p(3, 0), color=INK, stroke_width=3).set_z_index(1))
        xl = T("x = 3", 24, INK).move_to(a.c2p(3, 0) + DOWN * 0.75)
        eq = T("2x + 1 = 7", 44).to_edge(RIGHT, buff=0.9).shift(UP * 1.2)
        self.add(a, lab)
        self.play(FadeIn(eq), Create(line), Create(hor), run_time=1.5)
        self.play(FadeIn(dot), Create(drop), FadeIn(xl), run_time=1)
        self.wait(1)
        n1 = T("subtract 1 each side", 24, TEAL).next_to(eq, DOWN, aligned_edge=LEFT, buff=0.5)
        e1 = T("2x = 6", 44).move_to(eq, aligned_edge=LEFT)
        self.play(FadeIn(n1), Transform(eq, e1), C.animate.set_value(0), R.animate.set_value(6), run_time=2.5)
        self.wait(0.8)
        n2 = T("divide each side by 2", 24, TEAL).move_to(n1, aligned_edge=LEFT)
        e2 = T("x = 3", 44).move_to(eq, aligned_edge=LEFT)
        self.play(Transform(n1, n2), Transform(eq, e2), S.animate.set_value(1), R.animate.set_value(3), run_time=2.5)
        self.wait(1.5)


class Transformations(Scene):
    def construct(self):
        a, lab = axes([-5, 5, 1], [-3, 7, 1])
        a.shift(LEFT * 1.6)
        lab.shift(LEFT * 1.6)
        H, K = ValueTracker(0), ValueTracker(0)
        ghost = a.plot(lambda x: x * x, x_range=[-2.6, 2.6, 0.05], color=INK, stroke_width=3, stroke_opacity=0.35)

        def qr():
            kv, hv = K.get_value(), H.get_value()
            d = max(6.8 - kv, 0.01) ** 0.5
            return [max(-5, hv - d), min(5, hv + d), 0.05]
        curve = always_redraw(lambda: a.plot(lambda x: (x - H.get_value()) ** 2 + K.get_value(), x_range=qr(),
                                             color=ACC, stroke_width=5).set_z_index(2))
        vert = always_redraw(lambda: Dot(a.c2p(H.get_value(), K.get_value()), color=TEAL, radius=0.11).set_z_index(3))
        f = always_redraw(lambda: T(f"y = (x - {H.get_value():.0f})² + {K.get_value():.0f}".replace("- -", "+ ").replace("+ -", "- "), 34)
                          .to_edge(RIGHT, buff=0.5).shift(UP * 1.2))
        ht = always_redraw(lambda: T(f"h = {H.get_value():.1f}  (left / right)", 24, TEAL).next_to(f, DOWN, aligned_edge=LEFT, buff=0.5))
        kt = always_redraw(lambda: T(f"k = {K.get_value():.1f}  (up / down)", 24, TEAL).next_to(ht, DOWN, aligned_edge=LEFT, buff=0.3))
        self.add(a, lab, ghost)
        self.play(FadeIn(f), FadeIn(ht), FadeIn(kt), Create(curve), FadeIn(vert), run_time=1.5)
        self.play(H.animate.set_value(2), run_time=2.2)
        self.play(K.animate.set_value(3), run_time=2.2)
        self.play(H.animate.set_value(-2), K.animate.set_value(-1), run_time=3)
        self.wait(1)


class Exponentials(Scene):
    def construct(self):
        a, lab = axes([0, 5, 1], [0, 35, 5], h=4.6)
        a.shift(LEFT * 1.6)
        lab.shift(LEFT * 1.6)
        B = ValueTracker(2)
        curve = always_redraw(lambda: a.plot(lambda x: B.get_value() ** x, x_range=[0, 5, 0.05], color=ACC, stroke_width=5).set_z_index(2))
        f = always_redraw(lambda: T(f"y = {B.get_value():.1f}ˣ", 40).to_edge(RIGHT, buff=0.9).shift(UP * 1.4))
        self.add(a, lab)
        self.play(FadeIn(f), Create(curve), run_time=2)
        dots, marks = VGroup(), VGroup()
        for i in range(6):
            d = Dot(a.c2p(i, 2 ** i), color=TEAL, radius=0.1).set_z_index(3)
            lbl = T(str(2 ** i), 22, TEAL).next_to(d, UP if i < 5 else LEFT, buff=0.12)
            dots.add(VGroup(d, lbl))
        for i in range(5):
            m = T("×2", 24, INK).move_to((a.c2p(i, 2 ** i) + a.c2p(i + 1, 2 ** (i + 1))) / 2 + RIGHT * 0.35 + DOWN * 0.35)
            marks.add(m)
        self.play(FadeIn(dots[0]), run_time=0.4)
        for i in range(5):
            self.play(FadeIn(dots[i + 1]), FadeIn(marks[i]), run_time=0.7)
        note = T("doubles each step", 26, TEAL).next_to(f, DOWN, aligned_edge=LEFT, buff=0.6)
        self.play(FadeIn(note))
        self.wait(0.8)
        self.play(FadeOut(dots), FadeOut(marks), B.animate.set_value(1.5), run_time=2)
        self.wait(1)


class Negatives(Scene):
    def construct(self):
        nl = NumberLine(x_range=[-6, 6, 1], length=11.4, color=INK, stroke_width=3, include_tip=False).shift(DOWN * 0.3)
        labs = VGroup(*[T(str(i).replace("-", "−"), 22).next_to(nl.n2p(i), DOWN, buff=0.25) for i in range(-6, 7)])
        zero = Line(nl.n2p(0) + UP * 0.25, nl.n2p(0) + DOWN * 0.25, color=ACC, stroke_width=5)
        self.play(Create(nl), FadeIn(labs), FadeIn(zero), run_time=1.5)
        dot = Dot(nl.n2p(0), color=ACC, radius=0.16).set_z_index(3)
        eq = T("3", 54).to_edge(UP, buff=0.9)
        self.play(FadeIn(dot), FadeIn(eq), run_time=0.6)
        j1 = CurvedArrow(nl.n2p(0) + UP * 0.2, nl.n2p(3) + UP * 0.2, angle=-TAU / 4, color=TEAL, stroke_width=5)
        self.play(Create(j1), dot.animate.move_to(nl.n2p(3)), run_time=1.6)
        t1 = T("+3", 28, TEAL).next_to(j1, UP, buff=0.15)
        self.play(FadeIn(t1))
        self.wait(0.5)
        e2 = T("3 + (−5)", 54).to_edge(UP, buff=0.9)
        self.play(Transform(eq, e2), run_time=0.8)
        j2 = CurvedArrow(nl.n2p(3) + UP * 0.2, nl.n2p(-2) + UP * 0.2, angle=TAU / 4, color=ACC, stroke_width=5)
        self.play(Create(j2), dot.animate.move_to(nl.n2p(-2)), run_time=2.2)
        t2 = T("−5 (left)", 28, ACC).next_to(j2, UP, buff=0.15)
        e3 = T("3 + (−5) = −2", 54, ACC).to_edge(UP, buff=0.9)
        self.play(FadeIn(t2), Transform(eq, e3), run_time=1)
        self.play(Indicate(dot, color=ACC, scale_factor=1.6), run_time=1)
        self.wait(1.5)
