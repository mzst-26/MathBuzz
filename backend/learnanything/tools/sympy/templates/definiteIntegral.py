import sympy

import mathparse
import mathsteps


#evaluate between the limits
def run(p):
    expr, problem = mathparse.readMaths(p["expression"], [p["variable"]])
    if problem:
        return {"error": problem}
    lower, problem = mathparse.readMaths(p["lower"])
    if problem:
        return {"error": "lower: " + problem}
    upper, problem = mathparse.readMaths(p["upper"])
    if problem:
        return {"error": "upper: " + problem}
    x = mathparse.mainSymbol(expr, p["variable"])

    #the antiderivative and the value
    def work():
        anti = sympy.integrate(expr, x)
        return anti, sympy.simplify(sympy.integrate(expr, (x, lower, upper)))

    found, inTime = mathparse.withinSeconds(work, 3.0)
    if not inTime:
        return {"error": "the integral could not be found in time"}
    anti, value = found
    steps = [{"text": "Find an antiderivative F.", "latex": "F(x) = " + mathsteps.tex(anti)},
             {"text": "Subtract F at the lower limit from F at the upper limit.",
              "latex": "F(" + mathsteps.tex(upper) + ") - F(" + mathsteps.tex(lower) + ") = " + mathsteps.tex(value)}]
    numeric = None
    if value.is_number and value.is_finite:
        numeric = float(value.evalf())
    return {"expression": mathsteps.tex(expr), "steps": steps, "value": mathsteps.tex(value), "numeric": numeric}
