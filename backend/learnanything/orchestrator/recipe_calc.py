#the numbers a recipe computes from its slots, a port of the calc of each recipe in web/src/kit/recipes.js
import math
import re

placeholderPattern = re.compile(r"\{([A-Za-z][A-Za-z0-9]{0,8})\}")
exprChars = re.compile(r"(?:[\d.+\-*/^()%]|sqrt|exp|ln|log)+")
functionStart = re.compile(r"(sqrt|exp|ln|log)\(")
numberStart = re.compile(r"\d*\.?\d+(?:e[+-]?\d+)?%?")
mathFunctions = {"sqrt": math.sqrt, "exp": math.exp, "ln": math.log, "log": math.log}
#errors that make an expression not computable
mathErrors = (ValueError, OverflowError, ZeroDivisionError, TypeError)


#a recursive descent reader for the arithmetic the kit can compute
class ExprParser:

    def __init__(self, text):
        self.s = text
        self.i = 0
        self.failed = False

    def peek(self):
        if self.i < len(self.s):
            return self.s[self.i]
        return ""

    def number(self):
        m = numberStart.match(self.s[self.i:])
        if not m:
            self.failed = True
            return math.nan
        self.i += len(m.group(0))
        t = m.group(0)
        if t.endswith("%"):
            return float(t[:-1]) / 100
        return float(t)

    def atom(self):
        fm = functionStart.match(self.s[self.i:])
        if fm:
            self.i += len(fm.group(1))
            return mathFunctions[fm.group(1)](self.atom())
        if self.peek() == "(":
            self.i += 1
            v = self.add()
            if self.peek() != ")":
                self.failed = True
                return math.nan
            self.i += 1
            return v
        if self.peek() == "-":
            self.i += 1
            return -self.atom()
        return self.number()

    def power(self):
        b = self.atom()
        if self.peek() == "^":
            self.i += 1
            return float(b ** self.unary())
        return b

    def unary(self):
        if self.peek() == "-":
            self.i += 1
            return -self.power()
        return self.power()

    def divide(self, v, r):
        if r:
            return v / r
        if v:
            return math.copysign(math.inf, v)
        return math.nan

    def mul(self):
        v = self.unary()
        while self.peek() in ("*", "/") and not self.failed:
            o = self.s[self.i]
            self.i += 1
            r = self.unary()
            if o == "*":
                v = v * r
            else:
                v = self.divide(v, r)
        return v

    def add(self):
        v = self.mul()
        while self.peek() in ("+", "-") and not self.failed:
            o = self.s[self.i]
            self.i += 1
            r = self.mul()
            if o == "+":
                v = v + r
            else:
                v = v - r
        return v


#the kit evalExpr, numbers and + - × ÷ * / ^ ( ) % with sqrt exp ln log, nan when it is not valid
def evalExpr(src):
    t = str(src).replace("×", "*").replace("·", "*").replace("÷", "/").replace("−", "-").replace("–", "-")
    s = re.sub(r"\s+", "", t)
    if not exprChars.fullmatch(s) or len(s) > 120:
        return math.nan
    parser = ExprParser(s)
    try:
        v = parser.add()
    except mathErrors:
        return math.nan
    if parser.failed or parser.i != len(s) or not isinstance(v, float):
        return math.nan
    return v


#the javascript way to turn a slot string into a number, an empty string is 0
def toNumber(x):
    if x is None:
        x = ""
    t = str(x).replace("−", "-").strip()
    if t == "":
        return 0.0
    try:
        return float(t)
    except ValueError:
        return math.nan


#a number cut to 32 bits without sign
def unsigned32(x):
    return x & 0xFFFFFFFF


#a number cut to 32 bits with sign
def signed32(x):
    x &= 0xFFFFFFFF
    if x & 0x80000000:
        return x - (1 << 32)
    return x


#the xorshift32 random numbers of recipes.js, bit for bit
class Xorshift:

    def __init__(self, seed):
        self.state = unsigned32(seed) or 1

    def nextValue(self):
        x = self.state
        x = unsigned32(x ^ unsigned32(x << 13))
        x = unsigned32(x ^ (signed32(x) >> 17))
        x = unsigned32(x ^ unsigned32(x << 5))
        self.state = x
        return x / 4294967296


#one normal random number from two uniform ones
def gauss(rng):
    a = rng.nextValue()
    b = rng.nextValue()
    return math.sqrt(-2 * math.log(a + 1e-9)) * math.cos(2 * math.pi * b)


#javascript Math.round
def jsRound(x):
    return math.floor(x + 0.5)


#the nine points of the line fit picture, the kit makes them from a fixed seed
def linePoints(trend):
    rng = Xorshift(5)
    out = []
    for i in range(9):
        x = 1 + i
        if trend == "falling":
            y = 9 - 0.8 * x + gauss(rng) * 0.6
        else:
            y = 1 + 0.8 * x + gauss(rng) * 0.6
        out.append((x, jsRound(y * 10) / 10))
    return out


#the values of the nudge update recipe
def nudgeValues(s):
    gap = toNumber(s["target"]) - toNumber(s["old"])
    step = toNumber(s["rate"]) * gap
    return {"gap": gap, "step": step, "new": toNumber(s["old"]) + step}


#the running mean recipe, the mean after each value
def runningMeanValues(s):
    xs = []
    for x in s["values"]:
        xs.append(toNumber(x.get("v")))
    means = []
    for i in range(len(xs)):
        means.append(sum(xs[:i + 1]) / (i + 1))
    return {"first": xs[0], "final": means[-1], "n": float(len(xs)), "means": means}


#the discounted return recipe
def discountedValues(s):
    g = toNumber(s["gamma"])
    total = 0.0
    for k in range(len(s["rewards"])):
        total += toNumber(s["rewards"][k].get("r")) * g ** k
    return {"G": total}


#one line per expression in the worked calculation recipe
def workedValues(s):
    out = {}
    for i in range(len(s["lines"])):
        out[f"r{i + 1}"] = evalExpr(s["lines"][i].get("expr", ""))
    return out


#the weighted sum and its activation
def weightedValues(s):
    z = toNumber(s["bias"])
    total = 0.0
    for item in s["inputs"]:
        total += toNumber(item.get("x")) * toNumber(item.get("w"))
    z = total + z
    act = s.get("act")
    if act == "step":
        y = 0.0
        if z >= 0:
            y = 1.0
    elif act == "sigmoid":
        y = 0.0
        if z > -700:
            y = 1 / (1 + math.exp(-z))
    elif act == "relu":
        y = max(0.0, z)
    else:
        y = z
    return {"z": z, "y": y}


#the two hypotheses of the bayes update recipe
def bayesValues(s):
    u1 = toNumber(s["h"][0]["prior"]) * toNumber(s["h"][0]["like"])
    u2 = toNumber(s["h"][1]["prior"]) * toNumber(s["h"][1]["like"])
    t = (u1 + u2) or 1
    return {"u1": u1, "u2": u2, "total": u1 + u2, "p1": u1 / t, "p2": u2 / t}


#counts turned into probabilities
def countValues(s):
    t = 0.0
    for x in s["items"]:
        t += toNumber(x.get("count"))
    t = t or 1
    out = {"total": t}
    for i in range(len(s["items"])):
        out[f"p{i + 1}"] = toNumber(s["items"][i].get("count")) / t
    return out


#the best arm of the bandit recipe
def banditValues(s):
    best = 0
    for i in range(len(s["arms"])):
        if toNumber(s["arms"][i].get("q")) > toNumber(s["arms"][best].get("q")):
            best = i
    return {"best": toNumber(s["arms"][best].get("q")), "bi": float(best)}


#accuracy, precision and recall of the confusion matrix recipe
def confusionValues(s):
    tp = toNumber(s["tp"])
    fn = toNumber(s["fn"])
    fp = toNumber(s["fp"])
    tn = toNumber(s["tn"])
    t = (tp + fn + fp + tn) or 1
    return {"acc": (tp + tn) / t, "prec": tp / ((tp + fp) or 1), "rec": tp / ((tp + fn) or 1), "total": t}


#four gradient descent steps on x squared
def gradientValues(s):
    x = toNumber(s["start"])
    xs = [x]
    for i in range(4):
        x = x - toNumber(s["lr"]) * 2 * x
        xs.append(x)
    return {"x0": xs[0], "x1": xs[1], "x2": xs[2], "x3": xs[3], "xs": xs}


#the mean and one standard deviation either side
def bellValues(s):
    return {"mean": toNumber(s["mean"]), "lo": toNumber(s["mean"]) - toNumber(s["sd"]),
            "hi": toNumber(s["mean"]) + toNumber(s["sd"])}


#the least squares line through the fixed points of the line fit recipe
def lineFitValues(s):
    pts = linePoints(s.get("trend", ""))
    n = len(pts)
    mx = 0.0
    my = 0.0
    for p in pts:
        mx += p[0]
        my += p[1]
    mx = mx / n
    my = my / n
    top = 0.0
    bottom = 0.0
    for p in pts:
        top += (p[0] - mx) * (p[1] - my)
        bottom += (p[0] - mx) ** 2
    m = top / bottom
    flat = []
    for p in pts:
        flat.append(p[0])
        flat.append(p[1])
    return {"m": jsRound(m * 100) / 100, "c": jsRound((my - m * mx) * 100) / 100, "pts": flat}


#each recipe with the function that computes its values
valueFunctions = {
    "nudge-update": nudgeValues,
    "running-mean": runningMeanValues,
    "discounted-return": discountedValues,
    "worked-calc": workedValues,
    "weighted-sum": weightedValues,
    "bayes-update": bayesValues,
    "count-to-prob": countValues,
    "bandit-arms": banditValues,
    "confusion-matrix": confusionValues,
    "gradient-descent": gradientValues,
    "bell-curve": bellValues,
    "line-fit": lineFitValues,
}
#the errors a badly shaped slot object can cause while computing
slotErrors = (KeyError, IndexError, TypeError, AttributeError, ValueError, ZeroDivisionError, OverflowError)


#the numbers a recipe computes from its cleaned slots, these are what the placeholders become
def recipeValues(recipeId, slots):
    function = valueFunctions.get(recipeId)
    if function is None:
        return {}
    try:
        return function(slots)
    except slotErrors:
        return {}


#every finite number the recipe computes, except indices and illustrative data
def computedNumbers(recipeId, slots):
    out = []
    values = recipeValues(recipeId, slots)
    for k in values:
        if k in ("bi", "pts"):
            continue
        v = values[k]
        if not isinstance(v, list):
            v = [v]
        for x in v:
            if isinstance(x, (int, float)) and math.isfinite(x):
                out.append(float(x))
    return out


#javascript String(number) for the values the kit prints, whole numbers without a decimal point
def jsStr(x):
    if not math.isfinite(x):
        if math.isnan(x):
            return "NaN"
        if x > 0:
            return "Infinity"
        return "-Infinity"
    if x == int(x) and abs(x) < 1e21:
        return str(int(x))
    s = repr(float(x))
    m = re.fullmatch(r"(-?[\d.]+)e([+-])0*(\d+)", s)
    if m:
        return f"{m.group(1)}e{m.group(2)}{m.group(3)}"
    return s


#the kit f(x, d), rounded to d decimals and printed like javascript, empty when not finite
def fmt(x, d=3):
    if not math.isfinite(x):
        return ""
    return jsStr(jsRound(x * 10 ** d) / 10 ** d)


#how a computed value is written into a spoken line
def spokenNum(x):
    if not isinstance(x, (int, float)) or isinstance(x, bool):
        return str(x)
    x = float(x)
    if not math.isfinite(x):
        return jsStr(x)
    a = abs(x)
    if a == 0:
        return "0"
    if a < 1:
        return jsStr(float(f"{x:.3g}"))
    if a >= 100:
        return fmt(x, 0)
    if a >= 10:
        return fmt(x, 1)
    return fmt(x, 2)


#the placeholders a spoken line may use and their values
def placeholderValues(recipeId, slots):
    out = {}
    values = recipeValues(recipeId, slots)
    for k in values:
        v = values[k]
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[k] = float(v)
    return out


#reads placeholders in a text and remembers the unknown ones
class PlaceholderFiller:

    def __init__(self, values):
        self.values = values
        self.unknown = []

    def replace(self, match):
        name = match.group(1)
        if name in self.values:
            return spokenNum(self.values[name])
        self.unknown.append(name)
        return match.group(0)


#replace each placeholder with the computed value written as the kit writes it, return the text and unknown names
def fillPlaceholders(text, values):
    filler = PlaceholderFiller(values)
    out = placeholderPattern.sub(filler.replace, str(text or ""))
    return out, filler.unknown
