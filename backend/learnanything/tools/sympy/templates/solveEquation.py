import sympy

import mathparse
import mathsteps

domains = {"real": sympy.S.Reals, "complex": sympy.S.Complexes, "integer": sympy.S.Reals}


#the steps for a polynomial equation
def polynomialSteps(zero, x, steps):
    poly = sympy.Poly(zero, x)
    degree = poly.degree()
    steps.append({"text": f"This is a polynomial equation of degree {degree}.", "latex": ""})
    if degree == 1:
        a, b = poly.all_coeffs()
        steps.append({"text": "Move the constant across and divide by the coefficient of the variable.",
                      "latex": mathsteps.tex(x) + " = " + mathsteps.tex(-b / a)})
        return
    if degree == 2:
        a, b, c = poly.all_coeffs()
        disc = sympy.simplify(b ** 2 - 4 * a * c)
        steps.append({"text": f"a = {a}, b = {b}, c = {c}. The discriminant b^2 - 4ac is {disc}.",
                      "latex": "b^2 - 4ac = " + mathsteps.tex(disc)})
    factored = sympy.factor(zero)
    if factored != zero and not factored.is_Add:
        steps.append({"text": "Factor, then set each factor to zero.", "latex": mathsteps.tex(factored) + " = 0"})


#solve with steps
def run(p):
    equation, problem = mathparse.readMaths(p["equation"], [p["variable"]])
    if problem:
        return {"error": "equation: " + problem}
    zero = sympy.expand(mathparse.asZero(equation))
    x = mathparse.mainSymbol(zero, p["variable"])
    if p["domain"] == "complex":
        x2 = sympy.Symbol(x.name)
        zero = zero.subs(x, x2)
        x = x2
    steps = [{"text": "Move every term to one side.", "latex": mathsteps.tex(zero) + " = 0"}]
    if zero.is_polynomial(x):
        polynomialSteps(zero, x, steps)

    #the solver, it may take too long
    def solveNow():
        return sympy.solveset(zero, x, domain=domains[p["domain"]])

    found, inTime = mathparse.withinSeconds(solveNow, 3.0)
    if not inTime:
        return {"error": "the equation could not be solved in time"}
    solutions = []
    if isinstance(found, sympy.FiniteSet):
        for solution in sorted(found, key=sympy.default_sort_key):
            if p["domain"] == "integer" and not solution.is_integer:
                continue
            solutions.append(mathsteps.tex(solution))
        steps.append({"text": f"{len(solutions)} solution(s).", "latex": ", ".join(solutions)})
        return {"equation": mathsteps.tex(equation), "steps": steps, "solutions": solutions, "set": ""}
    steps.append({"text": "The solutions form a set.", "latex": mathsteps.tex(found)})
    return {"equation": mathsteps.tex(equation), "steps": steps, "solutions": [], "set": mathsteps.tex(found)}
