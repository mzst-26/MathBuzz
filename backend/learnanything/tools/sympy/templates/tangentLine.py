import sympy

import mathparse
import mathsteps

import svgplot


#the tangent line and a plot of the curve and the line
def run(p):
    expr, problem = mathparse.readMaths(p["expression"], [p["variable"]])
    if problem:
        return {"error": problem}
    if p["xMin"] >= p["xMax"]:
        return {"error": "xMin must be smaller than xMax"}
    x = mathparse.mainSymbol(expr, p["variable"])
    at = sympy.nsimplify(p["at"])
    y0 = sympy.simplify(expr.subs(x, at))
    slope = sympy.simplify(sympy.diff(expr, x).subs(x, at))
    if not y0.is_real or not slope.is_real:
        return {"error": "the function is not defined there"}
    line = sympy.expand(slope * (x - at) + y0)
    curve = sympy.lambdify(x, expr, modules="math")
    tangent = sympy.lambdify(x, line, modules="math")
    curvePoints = svgplot.samplePoints(curve, p["xMin"], p["xMax"], 200)
    series = [{"name": "f(x) = " + p["expression"][:30], "points": curvePoints},
              {"name": "tangent", "points": svgplot.samplePoints(tangent, p["xMin"], p["xMax"], 2)}]
    svg = svgplot.plotSvg(series, p["xMin"], p["xMax"], "Tangent at x = " + str(p["at"]))
    return {"expression": mathsteps.tex(expr), "point": [mathsteps.tex(at), mathsteps.tex(y0)],
            "slope": mathsteps.tex(slope), "line": "y = " + mathsteps.tex(line), "svg": svg}
