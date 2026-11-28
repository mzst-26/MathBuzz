import sympy

import mathparse
import mathsteps


#true false or none when two equations have the same solutions, one may be a non zero multiple of the other
def sameEquation(a, b):
    da = mathparse.asZero(a)
    db = mathparse.asZero(b)
    if sympy.simplify(da - db) == 0:
        return True
    ratio = sympy.simplify(da / db)
    if not ratio.free_symbols and ratio != 0 and ratio.is_finite:
        return True
    return None


#two equations in one unknown are the same when their real solution sets match
def compareSolutions(before, after, result, inTime):
    x = mathparse.mainSymbol(mathparse.asZero(before))

    #both solution sets
    def solveBoth():
        first = sympy.solveset(mathparse.asZero(before), x, domain=sympy.S.Reals)
        second = sympy.solveset(mathparse.asZero(after), x, domain=sympy.S.Reals)
        return first, second

    found, solved = mathparse.withinSeconds(solveBoth, 1.5)
    if solved and isinstance(found[0], sympy.FiniteSet) and isinstance(found[1], sympy.FiniteSet):
        same = found[0] == found[1]
        result["equal"] = same
        result["method"] = "compared the solutions of both equations"
        if not same:
            result["counterexample"] = {"solutionsBefore": mathsteps.tex(found[0]),
                                        "solutionsAfter": mathsteps.tex(found[1])}
        return result
    result["method"] = "could not decide"
    if not inTime or not solved:
        result["method"] = "could not decide in time"
    return result


#compare two expressions or two equations
def run(p):
    before, problem = mathparse.readMaths(p["before"], p["variables"])
    if problem:
        return {"error": "before: " + problem}
    after, problem = mathparse.readMaths(p["after"], p["variables"])
    if problem:
        return {"error": "after: " + problem}
    result = {"before": mathsteps.tex(before), "after": mathsteps.tex(after), "equal": None, "method": "",
              "counterexample": None}
    equations = isinstance(before, sympy.Equality) and isinstance(after, sympy.Equality)
    if isinstance(before, sympy.Equality) != isinstance(after, sympy.Equality):
        result["equal"] = False
        result["method"] = "one is an equation and the other is not"
        return result

    #the symbolic test, it may take too long on hard inputs
    def symbolic():
        if equations:
            return sameEquation(before, after)
        if sympy.simplify(before - after) == 0:
            return True
        return None

    verdict, inTime = mathparse.withinSeconds(symbolic, 1.2)
    if verdict:
        result["equal"] = True
        result["method"] = "simplified the difference to 0"
        return result
    if equations:
        return compareSolutions(before, after, result, inTime)
    differs, point, compared = mathparse.numericProbe(before, after)
    if differs:
        result["equal"] = False
        result["method"] = "the two sides give different numbers"
        result["counterexample"] = point
        return result
    if compared >= 6:
        result["equal"] = True
        result["method"] = f"equal at {compared} random points (not a proof)"
        return result
    result["method"] = "could not decide"
    if not inTime:
        result["method"] = "could not decide in time"
    return result
