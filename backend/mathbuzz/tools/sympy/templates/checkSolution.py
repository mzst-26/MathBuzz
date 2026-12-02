import sympy

import mathparse
import mathsteps


#check each value and compare with the full solution set
def run(p):
    equation, problem = mathparse.readMaths(p["equation"], [p["variable"]])
    if problem:
        return {"error": "equation: " + problem}
    zero = mathparse.asZero(equation)
    x = mathparse.mainSymbol(zero, p["variable"])
    results = []
    given = []
    for text in p["values"]:
        value, problem = mathparse.readMaths(text)
        if problem:
            return {"error": f"value {text}: " + problem}
        given.append(value)
        residual = sympy.simplify(zero.subs(x, value))
        ok = residual == 0
        if not ok and residual.is_number:
            ok = abs(complex(residual.evalf())) < 1e-9
        results.append({"value": mathsteps.tex(value), "satisfies": bool(ok), "residual": mathsteps.tex(residual)})
    found, inTime = mathparse.withinSeconds(realSolver(zero, x), 2.0)
    missing = []
    solutions = []
    if inTime and isinstance(found, sympy.FiniteSet):
        for solution in found:
            solutions.append(mathsteps.tex(solution))
            seen = False
            for value in given:
                if sympy.simplify(value - solution) == 0:
                    seen = True
            if not seen:
                missing.append(mathsteps.tex(solution))
    allCorrect = True
    for item in results:
        if not item["satisfies"]:
            allCorrect = False
    return {"equation": mathsteps.tex(equation), "results": results, "allCorrect": allCorrect,
            "solutions": solutions, "missing": missing}


#a solver bound to its arguments, for withinSeconds
def realSolver(zero, x):

    #solve over the reals
    def solveNow():
        return sympy.solveset(zero, x, domain=sympy.S.Reals)

    return solveNow
