import sympy

import mathparse
import mathsteps

import svgplot


#plot one function
def run(p):
    expr, problem = mathparse.readMaths(p["expression"], [p["variable"]])
    if problem:
        return {"error": problem}
    if isinstance(expr, sympy.Equality):
        return {"error": "give the right hand side only, for y = x^2 write x^2"}
    if p["xMin"] >= p["xMax"]:
        return {"error": "xMin must be smaller than xMax"}
    x = mathparse.mainSymbol(expr, p["variable"])
    fn = sympy.lambdify(x, expr, modules="math")
    points = svgplot.samplePoints(fn, p["xMin"], p["xMax"], 240)
    series = [{"name": "y = " + p["expression"][:40], "points": points}]
    svg = svgplot.plotSvg(series, p["xMin"], p["xMax"], p.get("title", ""))
    return {"expression": mathsteps.tex(expr), "points": points, "svg": svg}
