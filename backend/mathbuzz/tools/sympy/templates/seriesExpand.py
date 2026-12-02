import sympy

import mathparse
import mathsteps

import svgplot


#the series and a plot against the function
def run(p):
    expr, problem = mathparse.readMaths(p["expression"], [p["variable"]])
    if problem:
        return {"error": problem}
    x = mathparse.mainSymbol(expr, p["variable"])
    at = sympy.nsimplify(p["point"])

    #the series, it may take too long
    def work():
        return sympy.series(expr, x, at, p["order"] + 1).removeO()

    poly, inTime = mathparse.withinSeconds(work, 3.0)
    if not inTime:
        return {"error": "the series could not be found in time"}
    low = float(at) - 4
    high = float(at) + 4
    exact = sympy.lambdify(x, expr, modules="math")
    approx = sympy.lambdify(x, poly, modules="math")
    series = [{"name": "f(x)", "points": svgplot.samplePoints(exact, low, high, 200)},
              {"name": f"order {p['order']} polynomial", "points": svgplot.samplePoints(approx, low, high, 200)}]
    svg = svgplot.plotSvg(series, low, high, "Taylor polynomial")
    return {"expression": mathsteps.tex(expr), "series": mathsteps.tex(poly), "svg": svg}
