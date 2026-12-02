import sympy

import mathparse
import mathsteps


#differentiate with steps for the first derivative
def run(p):
    expr, problem = mathparse.readMaths(p["expression"], [p["variable"]])
    if problem:
        return {"error": problem}
    if isinstance(expr, sympy.Equality):
        return {"error": "give an expression, not an equation"}
    x = mathparse.mainSymbol(expr, p["variable"])
    steps = []
    mathsteps.derivativeSteps(expr, x, steps)
    result = sympy.diff(expr, x, p["order"])
    simple, inTime = mathparse.withinSeconds(simplifier(result), 1.0)
    if inTime:
        result = simple
    return {"expression": mathsteps.tex(expr), "order": p["order"], "steps": steps,
            "result": mathsteps.tex(result)}


#a simplify bound to its argument, for withinSeconds
def simplifier(expr):

    #simplify now
    def simplifyNow():
        return sympy.simplify(expr)

    return simplifyNow
