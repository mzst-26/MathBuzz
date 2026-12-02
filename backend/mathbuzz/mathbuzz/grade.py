#sympy grading of maths answers, safe parsing and equivalent forms
import math
import re

import sympy
from sympy.parsing.sympy_parser import (convert_xor, implicit_multiplication_application, parse_expr,
                                        standard_transformations)

maxLength = 200
tolerance = 1e-6
transformations = standard_transformations + (implicit_multiplication_application, convert_xor)
names = {"x": sympy.Symbol("x"), "y": sympy.Symbol("y"), "a": sympy.Symbol("a"), "b": sympy.Symbol("b"),
         "n": sympy.Symbol("n"), "pi": sympy.pi, "e": sympy.E, "sqrt": sympy.sqrt, "abs": sympy.Abs,
         "Abs": sympy.Abs, "sin": sympy.sin, "cos": sympy.cos, "tan": sympy.tan, "log": sympy.log,
         "ln": sympy.log, "exp": sympy.exp, "Integer": sympy.Integer, "Rational": sympy.Rational}


#tidy unicode and latex-ish characters into plain sympy text
def clean(text):
    text = str(text).strip().replace("−", "-").replace("×", "*").replace("·", "*").replace("÷", "/")
    text = text.replace("²", "**2").replace("³", "**3").replace("^", "**").replace("$", "")
    text = text.replace("\u00a0", " ")
    #a decimal comma, but 1,234 with exactly three digits after a comma stays a thousands separator
    text = re.sub(r"(\d),(\d{3})(?![\d,])", r"\1\2", text) if re.search(r"\d,\d{3}(?![\d,])", text) and "." not in text else text
    text = re.sub(r"(\d),(\d+)", r"\1.\2", text)
    text = re.sub(r"^\+\s*", "", text)
    text = re.sub(r"(?<=\d)\.$", "", text)
    return text


#parse with the same safety checks, evaluate False keeps the typed form (2(x+3) stays a product)
def parseWith(text, evaluate):
    try:
        text = clean(text)
        if not text or len(text) > maxLength or "__" in text:
            return None
        #stacked or huge powers can make sympy run for ever
        if re.search(r"\*\*\s*\(?\s*-?\s*[\d.]{3,}", text) or re.search(r"\*\*\s*-?[\w.]+\s*\*\*", text):
            return None
        if re.search(r"[\[\]{};:'\"\\@#`]|lambda|import|eval|exec", text):
            return None
        #the caret was already turned into ** above, convert_xor stays as a second guard
        scope = {"Integer": sympy.Integer, "Float": sympy.Float, "Rational": sympy.Rational, "Symbol": sympy.Symbol}
        #an unevaluated tree is built with the sympy classes themselves, so they must be in scope
        if not evaluate:
            scope["Add"] = sympy.Add
            scope["Mul"] = sympy.Mul
            scope["Pow"] = sympy.Pow
        value = parse_expr(text, local_dict=dict(names), global_dict=scope, transformations=transformations,
                           evaluate=evaluate)
        if isinstance(value, (bool, tuple, list, dict, set)) or not isinstance(value, sympy.Basic):
            return None
        return value
    except BaseException:
        return None


#parse one expression, None when it is not a safe valid expression
def parse(text):
    return parseWith(text, True)


#parse one expression as typed, None when it is not a safe valid expression
def parseRaw(text):
    return parseWith(text, False)


#an equation like x = 3 becomes its right side when one side is a lone variable
def sideOf(text, kind):
    text = clean(text)
    if text.count("=") != 1:
        return text
    left, right = [part.strip() for part in text.split("=")]
    if left == "" or right == "":
        return text
    if kind in ("equation", "number") and left in ("x", "y", "n", "a", "b"):
        return right
    if kind in ("equation", "number") and right in ("x", "y", "n", "a", "b"):
        return left
    if kind != "equation" and left in ("y", "f(x)", "f x"):
        return right
    return text


#number of decimals when the learner typed a plain decimal, else None
def decimalPlaces(text):
    text = re.sub(r"\s+", "", clean(text))
    found = re.fullmatch(r"[+-]?\d*\.(\d+)", text)
    return len(found.group(1)) if found else None


#true when the learner answer has the same value as the expected one, never raises
def sameValue(answer, expected, kind):
    try:
        given = parse(sideOf(answer, kind))
        want = parse(sideOf(expected, kind))
        if given is None or want is None:
            return False
        if given.free_symbols != want.free_symbols and not (given.free_symbols and want.free_symbols):
            #a number never matches an expression with letters unless it simplifies away
            if sympy.simplify(given - want) != 0:
                return False
        typed = decimalPlaces(sideOf(answer, kind))
        if typed is not None and not want.free_symbols:
            places = max(2, typed)
            exact = sympy.N(want, 30)
            if abs(sympy.N(given - want)) < tolerance:
                return True
            # accept the value rounded or cut off at the decimals typed: students write 0.66 or 0.67 for 2/3
            rounded = round(float(exact), places)
            cut = math.trunc(float(exact) * 10**places) / 10**places
            return any(abs(sympy.N(sympy.Float(str(v), 30) - given)) < 1e-9 for v in (rounded, cut))
        if kind in ("number", "equation") or (not given.free_symbols and not want.free_symbols):
            diff = sympy.N(given - want)
            return bool(abs(diff) < tolerance)
        diff = sympy.simplify(sympy.expand(given - want))
        if diff == 0:
            return True
        #numeric spot checks catch forms simplify cannot reduce
        for point in (0.7, -1.3, 2.9):
            subs = {s: point for s in given.free_symbols | want.free_symbols}
            if abs(complex(sympy.N((given - want).subs(subs)))) > tolerance:
                return False
        return True
    except BaseException:
        return False


#true when one factor of a product is a sum
def hasSumFactor(node):
    for arg in node.args:
        #a sum inside a product means the brackets were not multiplied out
        if arg.is_Add:
            return True
    return False


#true when a product holds two powers with the same base, like x^3 times x^4
def hasSameBasePowers(node):
    bases = []
    for arg in node.args:
        if isinstance(arg, sympy.Pow):
            #the same base twice means the powers were not merged
            if arg.base in bases:
                return True
            bases.append(arg.base)
    return False


#expanded means no product has a sum in it and no power is taken of a sum
def isExpanded(raw):
    for node in sympy.preorder_traversal(raw):
        if isinstance(node, sympy.Mul) and hasSumFactor(node):
            return False
        if isinstance(node, sympy.Pow) and node.base.is_Add:
            return False
    return True


#factored means the whole answer is one product or power with a sum inside
#a leading minus is the factor -1 which is not a sum, so the same test skips it
def isFactored(raw):
    if isinstance(raw, sympy.Mul):
        return hasSumFactor(raw)
    if isinstance(raw, sympy.Pow):
        return raw.base.is_Add
    return False


#simplified means no more operations than the expected answer and no powers of one base left to merge
def isSimplified(raw, expected):
    want = parse(sideOf(expected, "expr"))
    #count_ops on the typed tree catches sums of like terms and unmerged products
    if want is not None and sympy.count_ops(raw) > sympy.count_ops(want):
        return False
    for node in sympy.preorder_traversal(raw):
        if isinstance(node, sympy.Mul) and hasSameBasePowers(node):
            return False
    return True


#checks the typed form of an answer that is already equivalent, unknown or None form always passes
def formOk(answer, form, expected=None):
    if form not in ("expanded", "factored", "simplified"):
        return True
    #the typed tree is read before sympy evaluates it
    raw = parseRaw(sideOf(answer, "expr"))
    if raw is None:
        return False
    if form == "expanded":
        return isExpanded(raw)
    if form == "factored":
        return isFactored(raw)
    return isSimplified(raw, expected)


#true when the learner answer is equivalent to the expected one and, when a form is asked, typed in that form
def isCorrect(answer, expected, kind="expr", form=None):
    try:
        if not sameValue(answer, expected, kind):
            return False
        if form is None:
            return True
        return formOk(answer, form, expected)
    except BaseException:
        return False
