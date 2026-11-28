import sympy

import mathparse
import mathsteps



#apply one rewrite
def run(p):
    expr, problem = mathparse.readMaths(p["expression"], p["variables"])
    if problem:
        return {"error": problem}
    if isinstance(expr, sympy.Equality):
        return {"error": "give an expression, not an equation"}
    form = p["form"]

    #the rewrite, it may take too long
    def work():
        if form == "expand":
            return sympy.expand(expr)
        if form == "factor":
            return sympy.factor(expr)
        if form == "partialFractions":
            return sympy.apart(expr)
        if form == "cancel":
            return sympy.cancel(expr)
        if form == "trigSimplify":
            return sympy.trigsimp(expr)
        return sympy.simplify(expr)

    result, inTime = mathparse.withinSeconds(work, 3.0)
    if not inTime:
        return {"error": "the rewrite took too long"}
    return {"expression": mathsteps.tex(expr), "form": form, "result": mathsteps.tex(result),
            "changed": result != expr}
