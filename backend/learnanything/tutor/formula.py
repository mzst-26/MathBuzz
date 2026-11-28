#a safe formula parser for Draw it, numbers, x, + - * / ^, a few functions and pi and e, nothing is ever run
import math
import re

maxExpr = 200
maxTokens = 120
maxDepth = 40
functionNames = ("exp", "log", "ln", "sqrt", "sin", "cos", "tan", "tanh", "abs", "min", "max")
constants = {"pi": math.pi, "e": math.e}
numberPattern = re.compile(r"(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?")
namePattern = re.compile(r"[a-zA-Z]+")


#the formula could not be read, the message says why
#rule 0: the recursive parser stops from any depth with this error, parseExpr turns it into a message
class FormulaError(ValueError):
    pass


#split a formula into tokens, each a tuple of kind and value
def tokenize(source):
    if not isinstance(source, str):
        raise FormulaError("formula must be text")
    if len(source) > maxExpr:
        raise FormulaError("formula is too long")
    text = source.replace("**", "^")
    for old, new in (("×", "*"), ("·", "*"), ("−", "-"), ("–", "-"), ("÷", "/"), ("π", " pi ")):
        text = text.replace(old, new)
    tokens = []
    i = 0
    while i < len(text):
        c = text[i]
        if c in " \t":
            i += 1
            continue
        number = numberPattern.match(text, i)
        name = namePattern.match(text, i)
        if number:
            tokens.append(("n", float(number.group(0))))
            i = number.end()
        elif name:
            word = name.group(0).lower()
            if word == "x":
                tokens.append(("x", None))
            elif word in constants:
                tokens.append(("c", constants[word]))
            elif word in functionNames:
                tokens.append(("f", word))
            else:
                raise FormulaError(f'unknown name "{name.group(0)[:20]}"')
            i = name.end()
        elif c in "+-*/^(),":
            tokens.append((c, None))
            i += 1
        else:
            raise FormulaError(f'character "{c}" is not allowed')
        if len(tokens) > maxTokens:
            raise FormulaError("formula is too long")
    if not tokens:
        raise FormulaError("empty formula")
    return tokens


#a recursive descent parser, -x^2 is -(x^2), 2^-1 is 0.5 and 2x means 2*x
class FormulaParser:

    def __init__(self, tokens):
        self.tokens = tokens
        self.at = 0
        self.depth = 0

    def peek(self):
        if self.at < len(self.tokens):
            return self.tokens[self.at][0]
        return None

    def eat(self, kind):
        if self.peek() != kind:
            raise FormulaError(f'expected "{kind}"')
        self.at += 1

    def deeper(self):
        self.depth += 1
        if self.depth > maxDepth:
            raise FormulaError("formula is nested too deeply")

    #sum is term then plus or minus terms
    def sum(self):
        self.deeper()
        left = self.term()
        while self.peek() in ("+", "-"):
            op = self.tokens[self.at][0]
            self.at += 1
            left = ("bin", op, left, self.term())
        self.depth -= 1
        return left

    #term is unary then times, divide or an implicit product such as 2x or 3(x+1)
    def term(self):
        left = self.unary()
        while True:
            if self.peek() in ("*", "/"):
                op = self.tokens[self.at][0]
                self.at += 1
                left = ("bin", op, left, self.unary())
            elif self.peek() in ("x", "c", "f", "("):
                #2x, 2pi, 3(x+1) and 2sin(x), never two plain numbers in a row
                left = ("bin", "*", left, self.power())
            else:
                return left

    def unary(self):
        if self.peek() == "-":
            self.at += 1
            self.deeper()
            inner = self.unary()
            self.depth -= 1
            return ("neg", inner)
        if self.peek() == "+":
            self.at += 1
            self.deeper()
            inner = self.unary()
            self.depth -= 1
            return inner
        return self.power()

    def power(self):
        base = self.primary()
        if self.peek() == "^":
            self.at += 1
            self.deeper()
            exponent = self.unary()
            self.depth -= 1
            return ("bin", "^", base, exponent)
        return base

    def primary(self):
        if self.at >= len(self.tokens):
            raise FormulaError("formula ends too early")
        kind, value = self.tokens[self.at]
        if kind == "n" or kind == "c":
            self.at += 1
            return ("n", value)
        if kind == "x":
            self.at += 1
            return ("x",)
        if kind == "(":
            self.at += 1
            inner = self.sum()
            self.eat(")")
            return inner
        if kind == "f":
            self.at += 1
            self.eat("(")
            args = [self.sum()]
            while self.peek() == ",":
                self.at += 1
                args.append(self.sum())
            self.eat(")")
            if value in ("min", "max"):
                if len(args) < 2 or len(args) > 8:
                    raise FormulaError(f"{value} needs 2 to 8 values")
            elif len(args) != 1:
                raise FormulaError(f"{value} takes one value")
            return ("call", value, args)
        raise FormulaError(f'unexpected "{kind}"')


#a number written like javascript writes it, 3 not 3.0
def numberText(value):
    if float(value).is_integer() and abs(value) < 1e21:
        return str(int(value))
    return repr(value)


#parse a formula, returns the tree and an error text
def parseExpr(source):
    try:
        tokens = tokenize(source)
        parser = FormulaParser(tokens)
        tree = parser.sum()
        if parser.at != len(tokens):
            kind, value = tokens[parser.at]
            shown = kind
            if kind == "n" or kind == "c":
                shown = numberText(value)
            raise FormulaError(f'unexpected "{shown}"')
    except FormulaError as error:
        return None, str(error)
    return tree, ""


#a power like javascript Math.pow, errors become not a number
def power(base, exponent):
    try:
        return math.pow(base, exponent)
    except (ValueError, OverflowError):
        if exponent < 0 and base == 0:
            return math.inf
        return math.nan


#apply a named function to its values
def callFunction(name, values):
    if name == "min":
        return min(values)
    if name == "max":
        return max(values)
    value = values[0]
    if name == "exp":
        return math.exp(value)
    if name in ("log", "ln"):
        return math.log(value)
    if name == "sqrt":
        return math.sqrt(value)
    if name == "sin":
        return math.sin(value)
    if name == "cos":
        return math.cos(value)
    if name == "tan":
        return math.tan(value)
    if name == "tanh":
        return math.tanh(value)
    return abs(value)


#the value of a parsed formula at x
def evaluateNode(tree, x):
    kind = tree[0]
    if kind == "n":
        return tree[1]
    if kind == "x":
        return x
    if kind == "neg":
        return -evaluateNode(tree[1], x)
    if kind == "call":
        values = []
        for arg in tree[2]:
            values.append(evaluateNode(arg, x))
        return callFunction(tree[1], values)
    a = evaluateNode(tree[2], x)
    b = evaluateNode(tree[3], x)
    op = tree[1]
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if op == "/":
        return a / b
    return power(a, b)


#the value at x, not a number when the maths is undefined there
def evaluate(tree, x):
    try:
        return float(evaluateNode(tree, x))
    except (ValueError, OverflowError, ZeroDivisionError):
        return math.nan


#n points of a formula across a range, points that are not finite or too large are dropped
def sampleFunction(tree, a, b, n=200):
    points = []
    for i in range(n):
        x = a + (b - a) * i / (n - 1)
        y = evaluate(tree, x)
        if math.isfinite(y) and abs(y) <= 1e9:
            points.append([x, y])
    return points
