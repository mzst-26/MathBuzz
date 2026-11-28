import sympy

import mathparse
import mathsteps

from sympy.integrals.manualintegrate import integral_steps


#the integral with its rule tree as steps
def run(p):
    expr, problem = mathparse.readMaths(p["expression"], [p["variable"]])
    if problem:
        return {"error": problem}
    x = mathparse.mainSymbol(expr, p["variable"])

    #rule tree and result, both may take too long
    def work():
        return integral_steps(expr, x), sympy.integrate(expr, x)

    found, inTime = mathparse.withinSeconds(work, 3.0)
    if not inTime:
        return {"error": "the integral could not be found in time"}
    rule, result = found
    steps = []
    mathsteps.integralSteps(rule, steps)
    if isinstance(result, sympy.Integral):
        return {"expression": mathsteps.tex(expr), "steps": steps, "result": "",
                "note": "no closed form was found"}
    return {"expression": mathsteps.tex(expr), "steps": steps, "result": mathsteps.tex(result) + " + C"}
