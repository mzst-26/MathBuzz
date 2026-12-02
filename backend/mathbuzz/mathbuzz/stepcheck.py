#sympy check of a worked derivation: each step must follow from the one before, unparseable steps are skipped
import re

import sympy

from .grade import parse

#how long one comparison may grow before it is skipped, a check never blocks a lesson
maxOps = 200
#words that are maths, any other word of three letters or more means the step is prose
mathWords = {"sin", "cos", "tan", "sqrt", "log", "ln", "exp", "pi", "abs"}


#an equation as left minus right, an expression as itself, with its kind; None when it does not parse
def readStep(text):
    text = str(text or "").strip()
    for word in re.findall(r"[A-Za-z]{3,}", text):
        if word.lower() not in mathWords:
            return None, ""
    if text.count("=") > 1:
        return None, ""
    if "=" in text:
        left, right = text.split("=")
        a = parse(left)
        b = parse(right)
        if a is None or b is None:
            return None, ""
        return a - b, "equation"
    value = parse(text)
    if value is None:
        return None, ""
    return value, "expr"


#the solutions of an equation in its one variable, None when that is not simple to find
def roots(expr):
    free = list(expr.free_symbols)
    if len(free) != 1 or sympy.count_ops(expr) > maxOps:
        return None
    try:
        found = sympy.solveset(expr, free[0], domain=sympy.S.Reals)
    except BaseException:
        return None
    if not isinstance(found, sympy.FiniteSet):
        return None
    return found


#a sort key for a real root
def numeric(value):
    return float(sympy.re(sympy.N(value)))


#true, false, or None when sympy cannot tell
def follows(before, after, kind):
    try:
        if kind == "expr":
            if sympy.count_ops(before - after) > maxOps:
                return None
            return sympy.simplify(before - after) == 0
        #the same equation scaled by a non-zero number, or the same solution set
        if sympy.simplify(before - after) == 0:
            return True
        a = roots(before)
        b = roots(after)
        if a is None or b is None:
            return None
        if len(a) != len(b):
            return False
        for x, y in zip(sorted(a, key=numeric), sorted(b, key=numeric)):
            if abs(complex(sympy.N(x - y))) > 1e-9:
                return False
        return True
    except BaseException:
        return None


#problems with a list of plain steps, one message per step that does not follow from the one before
def stepProblems(steps):
    problems = []
    previous = None
    previousKind = ""
    for i in range(len(steps)):
        value, kind = readStep(steps[i])
        if value is not None and previous is not None and kind == previousKind:
            ok = follows(previous, value, kind)
            if ok is False:
                problems.append(f"step {i + 1} ({str(steps[i])[:40]}) does not follow from step {i} "
                                f"({str(steps[i - 1])[:40]}): check the algebra")
        if value is not None:
            previous = value
            previousKind = kind
        else:
            previous = None
    return problems
