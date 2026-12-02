import sympy

import mathparse
import mathsteps



#the limit with the substitution form first
def run(p):
    expr, problem = mathparse.readMaths(p["expression"], [p["variable"]])
    if problem:
        return {"error": problem}
    point, problem = mathparse.readMaths(p["point"])
    if problem:
        return {"error": "point: " + problem}
    x = mathparse.mainSymbol(expr, p["variable"])
    steps = []
    direct = expr.subs(x, point)
    if direct.has(sympy.nan) or direct == sympy.zoo or not direct.is_finite:
        steps.append({"text": "Direct substitution gives an undefined or indeterminate form.", "latex": ""})
        numer, denom = sympy.fraction(sympy.together(expr))
        if numer.subs(x, point) == 0 and denom.subs(x, point) == 0:
            top = mathsteps.tex(sympy.diff(numer, x))
            bottom = mathsteps.tex(sympy.diff(denom, x))
            text = "The form is 0/0, so L'Hopital's rule applies: differentiate top and bottom."
            steps.append({"text": text, "latex": "\\frac{" + top + "}{" + bottom + "}"})
    else:
        steps.append({"text": "Direct substitution works.", "latex": mathsteps.tex(sympy.simplify(direct))})

    #the limit, it may take too long
    def work():
        if p["direction"] == "both":
            return sympy.limit(expr, x, point)
        return sympy.limit(expr, x, point, p["direction"])

    value, inTime = mathparse.withinSeconds(work, 3.0)
    if not inTime:
        return {"error": "the limit could not be found in time"}
    return {"expression": mathsteps.tex(expr), "point": mathsteps.tex(point), "steps": steps,
            "value": mathsteps.tex(value)}
