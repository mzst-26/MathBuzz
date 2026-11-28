#safe reading of maths text for the sympy templates, only known names and plain operators reach the parser
import random
import re
import signal

import sympy
from sympy.parsing.sympy_parser import convert_xor
from sympy.parsing.sympy_parser import function_exponentiation
from sympy.parsing.sympy_parser import implicit_application
from sympy.parsing.sympy_parser import implicit_multiplication
from sympy.parsing.sympy_parser import parse_expr
from sympy.parsing.sympy_parser import standard_transformations

maxLength = 300
tokenPattern = re.compile(r"\s*(?:(\d+\.\d+|\d+|\.\d+)|([A-Za-z][A-Za-z0-9]*)|(\*\*|[-+*/^(),=!]))")
#function and constant names a student may write, mapped to sympy objects
functionNames = {
    "sin": sympy.sin, "cos": sympy.cos, "tan": sympy.tan, "sec": sympy.sec, "csc": sympy.csc, "cot": sympy.cot,
    "asin": sympy.asin, "acos": sympy.acos, "atan": sympy.atan, "arcsin": sympy.asin, "arccos": sympy.acos,
    "arctan": sympy.atan, "sinh": sympy.sinh, "cosh": sympy.cosh, "tanh": sympy.tanh, "exp": sympy.exp,
    "log": sympy.log, "ln": sympy.log, "sqrt": sympy.sqrt, "abs": sympy.Abs, "factorial": sympy.factorial,
}
constantNames = {"pi": sympy.pi, "e": sympy.E, "E": sympy.E, "oo": sympy.oo, "inf": sympy.oo, "infinity": sympy.oo}
greekNames = ("alpha", "beta", "gamma", "delta", "theta", "phi", "mu", "sigma", "omega", "tau", "rho", "lamda")
#latex pieces turned into plain text before tokenising
latexSwaps = [
    (r"\left", ""), (r"\right", ""), (r"\cdot", "*"), (r"\times", "*"), (r"\div", "/"), (r"\,", " "),
    (r"\;", " "), (r"\!", ""), (r"\infty", " oo "), (r"\pi", " pi "), (r"\lambda", " lamda "), (r"\ln", " ln "),
    (r"\log", " log "), (r"\exp", " exp "), (r"\le", "<="), (r"\ge", ">="),
]
fracPattern = re.compile(r"\\frac\{([^{}]*)\}\{([^{}]*)\}")
sqrtPattern = re.compile(r"\\sqrt\{([^{}]*)\}")
rootPattern = re.compile(r"\\sqrt\[([^\]]*)\]\{([^{}]*)\}")
macroPattern = re.compile(r"\\([A-Za-z]+)")


#raised by the alarm when a sympy step runs too long
class StepTimeout(Exception):
    pass


#the alarm handler
def onAlarm(signum, frame):
    #rule 0: a signal handler can only stop the running step by raising
    raise StepTimeout()


#run fn with a time budget in seconds, return its value and true, or None and false when it ran too long
def withinSeconds(fn, seconds):
    old = signal.signal(signal.SIGALRM, onAlarm)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        return fn(), True
    except StepTimeout:
        return None, False
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


#turn simple latex into plain maths text
def latexToPlain(text):
    for i in range(5):
        text = rootPattern.sub(r"((\2)**(1/(\1)))", text)
        text = fracPattern.sub(r"((\1)/(\2))", text)
        text = sqrtPattern.sub(r"sqrt(\1)", text)
    for old, new in latexSwaps:
        text = text.replace(old, new)
    text = macroPattern.sub(r" \1 ", text)
    text = text.replace("{", "(").replace("}", ")")
    return text


#the symbols a text may use, single letters, greek names and the declared variables
def symbolTable(variables):
    table = {}
    for name in variables:
        table[name] = sympy.Symbol(name, real=True)
    for name in greekNames:
        if name not in table:
            table[name] = sympy.Symbol(name, real=True)
    return table


#check every token, return a problem text or an empty text
def tokenProblem(text, table):
    pos = 0
    while pos < len(text):
        match = tokenPattern.match(text, pos)
        if match is None or match.end() == pos:
            rest = text[pos:].strip()
            if rest == "":
                return ""
            return f"the character {rest[0]} is not allowed"
        name = match.group(2)
        if name is not None:
            known = name in functionNames or name in constantNames or name in table
            if not known and len(name) > 1:
                return f"unknown name {name}, declare it in variables or use one letter"
        pos = match.end()
    return ""


#read one expression or equation, return a sympy object and a problem text
def readMaths(text, variables=()):
    if not isinstance(text, str) or text.strip() == "":
        return None, "the expression is empty"
    if len(text) > maxLength:
        return None, f"the expression is longer than {maxLength} characters"
    plain = latexToPlain(text)
    table = symbolTable(variables)
    problem = tokenProblem(plain, table)
    if problem:
        return None, problem
    for letter in re.findall(r"(?<![A-Za-z])([A-Za-z])(?![A-Za-z0-9])", plain):
        if letter not in table and letter not in constantNames:
            table[letter] = sympy.Symbol(letter, real=True)
    names = {"Integer": sympy.Integer, "Float": sympy.Float, "Rational": sympy.Rational, "Symbol": sympy.Symbol,
             "__builtins__": {}}
    for name in functionNames:
        names[name] = functionNames[name]
    for name in constantNames:
        names[name] = constantNames[name]
    steps = standard_transformations + (implicit_multiplication, implicit_application, function_exponentiation,
                                        convert_xor)
    sides = plain.split("=")
    if len(sides) > 2:
        return None, "use at most one = sign"
    parsed = []
    for side in sides:
        try:
            parsed.append(parse_expr(side, local_dict=table, global_dict=names, transformations=steps))
        except Exception as error:
            #rule 0: the sympy parser reports a bad expression only by raising
            return None, f"could not read {side.strip()[:60]} ({error.__class__.__name__})"
    if len(parsed) == 2:
        return sympy.Eq(parsed[0], parsed[1], evaluate=False), ""
    return parsed[0], ""


#the one symbol of an expression to work with, the named one when given
def mainSymbol(expr, name=""):
    if name:
        for found in expr.free_symbols:
            if found.name == name:
                return found
        return sympy.Symbol(name, real=True)
    names = sorted(expr.free_symbols, key=symbolName)
    for found in names:
        if found.name == "x":
            return found
    if names:
        return names[0]
    return sympy.Symbol("x", real=True)


#sort key for symbols
def symbolName(symbol):
    return symbol.name


#an equation as one expression that is zero
def asZero(expr):
    if isinstance(expr, sympy.Equality):
        return expr.lhs - expr.rhs
    return expr


#compare two expressions at random points, return differs, the point and how many points were compared
def numericProbe(a, b, seed=7, tries=12):
    rng = random.Random(seed)
    symbols = sorted(a.free_symbols | b.free_symbols, key=symbolName)
    compared = 0
    for i in range(tries):
        point = {}
        for symbol in symbols:
            point[symbol] = rng.uniform(-3, 3)
        try:
            va = complex(a.evalf(subs=point))
            vb = complex(b.evalf(subs=point))
        except (TypeError, ValueError, ZeroDivisionError):
            continue
        compared += 1
        scale = max(1.0, abs(va), abs(vb))
        if abs(va - vb) > 1e-7 * scale:
            shown = {}
            for symbol in point:
                shown[symbol.name] = round(point[symbol], 4)
            return True, shown, compared
    return False, None, compared
