#a safe evaluator for plain arithmetic and a checker for plot expressions, nothing a model writes is ever run
import ast
import math
import re

#functions and constants a plot or readout may use, the same table as web/src/lib/expr.ts where log is ln
exprFunctions = ("sin", "cos", "tan", "exp", "log", "ln", "log10", "log2", "sqrt", "abs", "floor", "ceil", "round",
                 "pow", "min", "max", "tanh", "sigmoid")
exprConstants = ("pi", "e")
constants = {"pi": math.pi, "e": math.e}
binaryOps = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.FloorDiv)
#how many arguments a browser function takes, one when not listed
arity = {"pow": (2, 2), "min": (1, 16), "max": (1, 16)}
tokenPattern = re.compile(r"\s+|(?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)|(?P<id>[A-Za-z_][A-Za-z0-9_]*)|"
                          r"(?P<op>\*\*|[-+*/^(),%])")
symbols = (("×", "*"), ("·", "*"), ("−", "-"), ("÷", "/"), ("π", " pi "), (" ", " "))
disallowed = (ast.Attribute, ast.Subscript, ast.Lambda, ast.Compare, ast.BoolOp, ast.IfExp, ast.List, ast.Tuple,
              ast.Starred)


#an expression the evaluator refuses
class ExprError(ValueError):
    pass


#n factorial for whole numbers up to 170
def factorial(x):
    if x < 0 or x > 170 or x != int(x):
        raise ExprError("factorial needs a whole number between 0 and 170")
    return float(math.factorial(int(x)))


#the logistic function
def sigmoid(v):
    return 1.0 / (1.0 + math.exp(-v))


functions = {
    "sqrt": math.sqrt, "exp": math.exp, "log": math.log, "ln": math.log, "log10": math.log10, "log2": math.log2,
    "sin": math.sin, "cos": math.cos, "tan": math.tan, "tanh": math.tanh, "abs": abs, "min": min, "max": max,
    "round": round, "floor": math.floor, "ceil": math.ceil, "pow": math.pow, "factorial": factorial,
    "sigmoid": sigmoid,
}


#browser syntax as python, the hat becomes two stars and a number followed by a name or bracket is multiplied
def toPython(expr):
    s = expr or ""
    for old, new in symbols:
        s = s.replace(old, new)
    out = []
    pos = 0
    previous = None
    while pos < len(s):
        match = tokenPattern.match(s, pos)
        if not match or match.end() == pos:
            raise ExprError(f"unexpected character {s[pos]!r}")
        pos = match.end()
        if match.lastgroup is None:
            continue
        tok = match.group(match.lastgroup)
        if previous == "num" and (match.lastgroup == "id" or tok == "("):
            out.append("*")
        if tok in ("^", "**"):
            out.append("**")
        else:
            out.append(tok)
        previous = match.lastgroup
    return " ".join(out)


#strip dollars and thousands separators, then translate
def normalise(expr):
    s = (expr or "").strip().replace("$", "")
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    return toPython(s)


#one binary operation on two numbers
def binaryValue(op, a, b):
    try:
        if isinstance(op, ast.Add):
            return a + b
        if isinstance(op, ast.Sub):
            return a - b
        if isinstance(op, ast.Mult):
            return a * b
        if isinstance(op, ast.Div):
            return a / b
        if isinstance(op, ast.Mod):
            return a % b
        if isinstance(op, ast.FloorDiv):
            return a // b
        if abs(b) > 1000:
            raise ExprError("exponent too large")
        return math.pow(a, b)
    except (ZeroDivisionError, OverflowError, ValueError) as error:
        raise ExprError(str(error)) from error


#evaluate one node of the tree with the names given
def nodeValue(node, env):
    if isinstance(node, ast.Expression):
        return nodeValue(node.body, env)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = nodeValue(node.operand, env)
        if isinstance(node.op, ast.USub):
            return -v
        return v
    if isinstance(node, ast.BinOp) and isinstance(node.op, binaryOps):
        a = nodeValue(node.left, env)
        b = nodeValue(node.right, env)
        return binaryValue(node.op, a, b)
    if isinstance(node, ast.Name):
        if node.id in env:
            return float(env[node.id])
        raise ExprError(f"unknown name '{node.id}'")
    isCall = isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    if isCall and node.func.id in functions and not node.keywords:
        if len(node.args) > 12:
            raise ExprError("too many arguments")
        args = []
        for arg in node.args:
            args.append(nodeValue(arg, env))
        try:
            return float(functions[node.func.id](*args))
        except (TypeError, ValueError, OverflowError, ZeroDivisionError) as error:
            raise ExprError(str(error)) from error
    raise ExprError(f"'{type(node).__name__}' is not allowed")


#evaluate plain arithmetic, raises ExprError for anything else
def safeEval(expr, names=None):
    if not (expr or "").strip() or len(expr) > 400:
        raise ExprError("empty or too long")
    s = normalise(expr)
    try:
        tree = ast.parse(s, mode="eval")
    except SyntaxError as error:
        raise ExprError(f"not an expression: {error.msg}") from error
    env = dict(constants)
    if names:
        env.update(names)
    v = nodeValue(tree, env)
    if not math.isfinite(v):
        raise ExprError("result is not finite")
    return v


#a plot or readout expression the browser can evaluate, only x, the params, its functions and numbers
def plotExprOk(expr, params):
    s = (expr or "").strip()
    if not s or len(s) > 400 or "%" in s:
        return False
    try:
        tree = ast.parse(toPython(s), mode="eval")
    except (ExprError, SyntaxError):
        return False
    allowed = set(params)
    allowed.add("x")
    allowed.update(exprConstants)
    called = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            called.add(id(node.func))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if not (isinstance(node.func, ast.Name) and node.func.id in exprFunctions) or node.keywords:
                return False
            low, high = arity.get(node.func.id, (1, 1))
            if not low <= len(node.args) <= high:
                return False
        elif isinstance(node, ast.Name) and id(node) not in called and node.id not in allowed:
            return False
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mod, ast.FloorDiv)):
            return False
        if isinstance(node, disallowed):
            return False
    return True
