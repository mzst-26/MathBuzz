#sympy grading of maths answers, safe parsing and equivalent forms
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
    text = re.sub(r"(\d),(\d{3})(?!\d)", r"\1\2", text)
    text = re.sub(r"(\d),(\d+)", r"\1.\2", text)
    return text


#parse one expression, None when it is not a safe valid expression
def parse(text):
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
        value = parse_expr(text, local_dict=dict(names), global_dict={"Integer": sympy.Integer, "Float": sympy.Float,
                           "Rational": sympy.Rational, "Symbol": sympy.Symbol},
                           transformations=transformations, evaluate=True)
        if isinstance(value, (bool, tuple, list, dict, set)) or not isinstance(value, sympy.Basic):
            return None
        return value
    except BaseException:
        return None


#an equation like x = 3 becomes its right side when one side is a lone variable
def sideOf(text, kind):
    text = clean(text)
    if text.count("=") != 1:
        return text
    left, right = [part.strip() for part in text.split("=")]
    if left == "" or right == "":
        return text
    if kind == "equation" and left in ("x", "y", "n", "a", "b"):
        return right
    if kind == "equation" and right in ("x", "y", "n", "a", "b"):
        return left
    if kind != "equation" and left in ("y", "f(x)", "f x"):
        return right
    return text


#true when the learner answer is equivalent to the expected one, never raises
def isCorrect(answer, expected, kind="expr"):
    try:
        given = parse(sideOf(answer, kind))
        want = parse(sideOf(expected, kind))
        if given is None or want is None:
            return False
        if given.free_symbols != want.free_symbols and not (given.free_symbols and want.free_symbols):
            #a number never matches an expression with letters unless it simplifies away
            if sympy.simplify(given - want) != 0:
                return False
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
