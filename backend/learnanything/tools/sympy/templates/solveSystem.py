import sympy

import mathparse
import mathsteps


#solve the equations together
def run(p):
    zeros = []
    shown = []
    for text in p["equations"]:
        equation, problem = mathparse.readMaths(text, p["variables"])
        if problem:
            return {"error": f"{text[:40]}: " + problem}
        zeros.append(mathparse.asZero(equation))
        shown.append(mathsteps.tex(equation))
    table = mathparse.symbolTable(p["variables"])
    unknowns = []
    for name in p["variables"]:
        unknowns.append(table[name])

    #the solver, it may take too long
    def solveNow():
        return sympy.solve(zeros, unknowns, dict=True)

    found, inTime = mathparse.withinSeconds(solveNow, 3.0)
    if not inTime:
        return {"error": "the system could not be solved in time"}
    solutions = []
    for item in found:
        one = {}
        for symbol in item:
            one[symbol.name] = mathsteps.tex(item[symbol])
        solutions.append(one)
    steps = [{"text": "Write the system.", "latex": " \\\\ ".join(shown)}]
    if not solutions:
        steps.append({"text": "There is no solution (the equations contradict each other).", "latex": ""})
    return {"equations": shown, "solutions": solutions, "steps": steps}
