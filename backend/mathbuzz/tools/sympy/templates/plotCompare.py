import sympy

import mathparse
import mathsteps

import svgplot


#plot several functions together
def run(p):
    if p["xMin"] >= p["xMax"]:
        return {"error": "xMin must be smaller than xMax"}
    series = []
    shown = []
    for text in p["expressions"]:
        expr, problem = mathparse.readMaths(text, [p["variable"]])
        if problem:
            return {"error": f"{text[:40]}: " + problem}
        x = mathparse.mainSymbol(expr, p["variable"])
        fn = sympy.lambdify(x, expr, modules="math")
        series.append({"name": "y = " + text[:30], "points": svgplot.samplePoints(fn, p["xMin"], p["xMax"], 200)})
        shown.append(mathsteps.tex(expr))
    svg = svgplot.plotSvg(series, p["xMin"], p["xMax"], p.get("title", ""))
    return {"expressions": shown, "svg": svg}
