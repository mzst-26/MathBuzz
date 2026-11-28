#shared helpers for the manim templates, params, formulas without latex, functions and axes
import json
import math
import os

import manim

#the functions a template may draw, by the name the params use
def square(x):
    return x * x


def cube(x):
    return x * x * x


def naturalLog(x):
    return math.log(x)


def squareRoot(x):
    return math.sqrt(x)


def linear(x):
    return x


def reciprocal(x):
    return 1 / x


baseFunctions = {"x^2": square, "x^3": cube, "sin": math.sin, "cos": math.cos, "exp": math.exp, "ln": naturalLog,
                 "abs": abs, "sqrt": squareRoot, "x": linear, "1/x": reciprocal}
#the text shown for each function
baseNames = {"x^2": "x²", "x^3": "x³", "sin": "sin x", "cos": "cos x", "exp": "eˣ", "ln": "ln x", "abs": "|x|",
             "sqrt": "√x", "x": "x", "1/x": "1/x"}


#the params of this run, written by the runner and checked against the schema
def loadParams():
    with open(os.environ["LA_PARAMS"], encoding="utf-8") as f:
        return json.load(f)


#true when a latex install was found, else formulas are drawn as plain text
def hasLatex():
    return os.environ.get("LA_HAS_LATEX") == "1"


#a formula as MathTex when latex is there, else the plain text version
def formula(tex, plain, size=40):
    if hasLatex():
        return manim.MathTex(tex, font_size=size)
    return manim.Text(plain, font_size=int(size * 0.7))


#a plain text label, pango draws it so no latex is needed
def label(text, size=28, color=None):
    if color is None:
        color = manim.WHITE
    return manim.Text(str(text), font_size=size, color=color)


#a polynomial function from coefficients c0 c1 c2 and so on
class Polynomial:

    def __init__(self, coeffs):
        self.coeffs = list(coeffs)

    def __call__(self, x):
        total = 0.0
        for i in range(len(self.coeffs)):
            total += self.coeffs[i] * x ** i
        return total

    #the polynomial as text like 2x² - 3x + 1
    def text(self):
        powers = {0: "", 1: "x", 2: "x²", 3: "x³", 4: "x⁴"}
        parts = []
        for i in range(len(self.coeffs) - 1, -1, -1):
            c = self.coeffs[i]
            if c == 0:
                continue
            parts.append(f"{c:g}{powers[i]}")
        if not parts:
            return "0"
        return " + ".join(parts).replace("+ -", "- ")


#the function of params with either a function name or polynomial coefficients
def chosenFunction(p):
    if p.get("polynomial"):
        poly = Polynomial(p["polynomial"])
        return poly, poly.text()
    name = p.get("function", "x^2")
    return baseFunctions[name], baseNames[name]


#the value of fn at x or None when it is not defined there
def valueAt(fn, x):
    try:
        y = fn(x)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    if y != y or abs(y) > 1e6:
        return None
    return y


#a tick step that gives about six ticks
def niceStep(span):
    raw = span / 6.0
    step = 10 ** math.floor(math.log10(raw))
    for factor in (1, 2, 5, 10):
        if step * factor >= raw:
            return step * factor
    return step


#the y range a function needs on an x range, with a margin and limits
def yRangeOf(fn, low, high, minSpan=2.0, limit=50.0):
    values = []
    for i in range(201):
        y = valueAt(fn, low + (high - low) * i / 200.0)
        if y is not None:
            values.append(max(-limit, min(limit, y)))
    if not values:
        return -1.0, 1.0
    ylow = min(values)
    yhigh = max(values)
    if yhigh - ylow < minSpan:
        middle = (yhigh + ylow) / 2.0
        ylow = middle - minSpan / 2.0
        yhigh = middle + minSpan / 2.0
    pad = (yhigh - ylow) * 0.1
    return ylow - pad, yhigh + pad


#the longest x range where fn is defined and inside the y range, so a plot never leaves its axes
def visibleRange(fn, low, high, ylow, yhigh):
    best = None
    start = None
    count = 400
    previous = None
    for i in range(count + 1):
        x = low + (high - low) * i / count
        y = valueAt(fn, x)
        inside = y is not None and ylow <= y <= yhigh
        if inside and start is None:
            start = x
        if not inside and start is not None:
            if best is None or previous - start > best[1] - best[0]:
                best = (start, previous)
            start = None
        previous = x
    if start is not None:
        if best is None or high - start > best[1] - best[0]:
            best = (start, high)
    return best


#axes for an x and y range, numbers only when latex can draw them
def makeAxes(xRange, yRange, width=10.0, height=5.6):
    xStep = niceStep(xRange[1] - xRange[0])
    yStep = niceStep(yRange[1] - yRange[0])
    config = {"include_numbers": hasLatex(), "font_size": 22, "include_tip": False}
    return manim.Axes(x_range=[xRange[0], xRange[1], xStep], y_range=[yRange[0], yRange[1], yStep],
                      x_length=width, y_length=height, axis_config=config)


#a graph of fn on axes, cut to where it is visible, or None when it is never visible
def plotOn(axes, fn, xRange, yRange, color):
    found = visibleRange(fn, xRange[0], xRange[1], yRange[0], yRange[1])
    if found is None or found[1] - found[0] < 1e-6:
        return None
    return axes.plot(fn, x_range=[found[0], found[1]], color=color, use_smoothing=False)
