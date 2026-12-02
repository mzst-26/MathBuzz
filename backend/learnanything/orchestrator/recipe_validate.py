#checks of the slots a model fills for a recipe, types, lengths, the recipe rules, formulas and spoken lines
import json
import math
import re

from .recipe_calc import evalExpr
from .recipe_calc import fillPlaceholders
from .recipe_calc import placeholderPattern
from .recipe_calc import placeholderValues
from .recipe_catalogue import catalogue
from .recipe_catalogue import findArt
from .recipe_catalogue import recipe
from .speak import speakIssues
from .speak import speakable
from .speak import tidySay

numberPattern = re.compile(r"^-?\d{1,6}(\.\d{1,4})?$")
#what the formula rules default to when the catalogue does not list them
defaultBadTex = r"\\(html\w*|href|url|def)\b"
sizePattern = re.compile(r"[-+\s]*[\d.]+\s*[A-Za-z]{2}(\s*(plus|minus)\s*[-+]?\s*[\d.]+\s*[A-Za-z]{2,4})*")
rulesCache = {}


#the formula rules of the kit, a pattern for forbidden commands, commands with sizes, the size limit and the units
def texRules():
    if "rules" not in rulesCache:
        t = catalogue().get("tex") or {}
        bad = re.compile(t.get("bad") or defaultBadTex)
        rulesCache["rules"] = (bad, dict(t.get("sized") or {}), float(t.get("max_em") or 20),
                               dict(t.get("units") or {"em": 1}))
    return rulesCache["rules"]


#the index after any white space
def skipSpaces(t, i):
    while i < len(t) and t[i].isspace():
        i += 1
    return i


#the text of one braced group starting at i and the index after it, or None when it never closes
def readGroup(t, i):
    depth = 0
    start = i
    while i < len(t):
        if t[i] == "{":
            depth += 1
        elif t[i] == "}":
            depth -= 1
            if depth == 0:
                return t[start + 1:i], i + 1
        i += 1
    return None, i


#the first problem of one size such as 1em or 2pt plus 3pt, or an empty text
def dimensionProblem(cmd, dim, units, maxEm):
    if re.search("[-\u2212]", dim):
        return f"\\{cmd}: negative sizes are not allowed"
    parts = re.findall(r"(\d*\.?\d+)\s*([A-Za-z]{2,4})", dim)
    if not parts:
        return f"\\{cmd}: needs a size like 1em"
    for value, unit in parts:
        if unit in ("plus", "minu"):
            continue
        if unit not in units:
            return f'\\{cmd}: unknown unit "{unit}"'
        if float(value) * float(units[unit]) > maxEm:
            return f"\\{cmd}: size too large (at most {maxEm:g}em)"
    return ""


#collect the sizes written after one command, return the list and a problem text
def readSizes(t, cmd, i, count):
    dims = []
    i = skipSpaces(t, i)
    if t[i:i + 1] == "*":
        i = skipSpaces(t, i + 1)
    if t[i:i + 1] == "[":
        j = t.find("]", i)
        if j < 0:
            return dims, f"\\{cmd}: unclosed ["
        dims.append(t[i + 1:j])
        i = skipSpaces(t, j + 1)
    if count:
        for n in range(count):
            i = skipSpaces(t, i)
            if t[i:i + 1] != "{":
                return dims, f"\\{cmd}: write its size in braces"
            group, i = readGroup(t, i)
            if group is None:
                return dims, f"\\{cmd}: unbalanced braces"
            dims.append(group)
    elif t[i:i + 1] == "{":
        group, i = readGroup(t, i)
        if group is None:
            return dims, f"\\{cmd}: unbalanced braces"
        dims.append(group)
    else:
        b = sizePattern.match(t[i:])
        if not b:
            return dims, f"\\{cmd}: needs a size like 1em"
        dims.append(b.group(0))
    return dims, ""


#the first problem with a size in the formula, or an empty text, negative and huge sizes are refused
def texSizeIssue(t):
    sized = texRules()[1]
    maxEm = texRules()[2]
    units = texRules()[3]
    names = []
    for name in sized:
        names.append(re.escape(name))
    for m in re.finditer(r"\\(" + "|".join(names) + r")(?![A-Za-z])", t):
        cmd = m.group(1)
        dims, problem = readSizes(t, cmd, m.end(), int(sized[cmd]))
        if problem:
            return problem
        for dim in dims:
            problem = dimensionProblem(cmd, dim, units, maxEm)
            if problem:
                return problem
    return ""


#why the kit would refuse this formula, a forbidden command, a bad size, unbalanced braces, or an empty text
def texIssue(tex):
    t = str(tex or "").strip()
    if len(t) > 200:
        return "the formula is too long"
    if texRules()[0].search(t):
        return "that LaTeX command is not allowed"
    depth = 0
    for ch in t:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                break
    if depth != 0:
        return "unbalanced braces in the formula"
    return texSizeIssue(t)


#a slot value as a number, nan when it is not one
def asNumber(x):
    try:
        return float(str(x).replace("−", "-"))
    except ValueError:
        return math.nan


#true when every row has one cell per column
def rowsFitColumns(s):
    for r in s["rows"]:
        if len(r["cells"]) != len(s["columns"]):
            return False
    return True


#true when the q table has one row per state and one value per action
def qTableFits(s):
    if len(s["values"]) != len(s["states"]):
        return False
    for r in s["values"]:
        if len(r["row"]) != len(s["actions"]):
            return False
    return True


#a worked line in the arithmetic code computes: 20% of 150 is 20 / 100 × 150, 3 x 4 is 3 × 4
def tidyExpr(expr):
    t = str(expr or "").strip()
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*of\s*", r"\1 / 100 × ", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1 / 100)", t)
    t = re.sub(r"(?<=[\d)])\s*[xX*]\s*(?=[\d(])", " × ", t)
    t = re.sub(r"\s*=.*\Z", "", t)
    return t.strip()


#the problems of each worked line that code cannot compute
def workedIssues(s):
    out = []
    results = {}
    for i in range(len(s["lines"])):
        expr = tidyExpr(s["lines"][i]["expr"])
        #a small model reuses an earlier answer as {r1}, code puts the value of that line in its place
        #replaces each {r1} style reference with the value of that earlier line
        def fillRef(m):
            return results.get(m.group(1), m.group(0))
        expr = re.sub(r"\{r(\d)\}", fillRef, expr)
        s["lines"][i]["expr"] = expr
        value = evalExpr(expr)
        if math.isfinite(value):
            results[str(i + 1)] = f"{value:g}"
        if not math.isfinite(value):
            out.append(f'line {i + 1}: "{expr}" is not arithmetic code can compute (use numbers and + − × ÷ ( ) ^ '
                       "sqrt( ) exp( ) ln( ))")
    return out


#true when every probability of the bayes recipe is between 0 and 1
def bayesFits(s):
    for x in s["h"]:
        if not (0 <= asNumber(x["prior"]) <= 1 and 0 <= asNumber(x["like"]) <= 1):
            return False
    return True


#the own rules of a recipe, the check of each recipe in recipes.js
def recipeChecks(rid, s):
    if rid == "nudge-update":
        if 0 < asNumber(s["rate"]) <= 1:
            return []
        return ["rate must be between 0 and 1"]
    if rid == "discounted-return":
        if 0 <= asNumber(s["gamma"]) <= 1:
            return []
        return ["gamma must be between 0 and 1"]
    if rid == "worked-calc":
        return workedIssues(s)
    if rid == "bayes-update":
        if bayesFits(s):
            return []
        return ["probabilities must be between 0 and 1"]
    if rid == "bandit-arms":
        e = asNumber(s["explore"])
        if e == int(e) and 1 <= e <= len(s["arms"]):
            return []
        return ["explore must be the number of one of the options (1, 2, …)"]
    if rid == "gradient-descent":
        if abs(asNumber(s["start"])) <= 3 and 0 < asNumber(s["lr"]) < 1:
            return []
        return ["start must be between -3 and 3 and the learning rate between 0 and 1"]
    if rid == "bell-curve":
        if asNumber(s["sd"]) > 0:
            return []
        return ["the standard deviation must be positive"]
    if rid == "table-read":
        if rowsFitColumns(s):
            return []
        return ["every row needs one cell per column"]
    if rid == "q-table":
        if qTableFits(s):
            return []
        return ["values must have one row per state and one value per action"]
    if rid == "equation-parts":
        spoken = 0
        for t in s["terms"]:
            if t.get("say"):
                spoken += 1
        if spoken >= 2:
            return []
        return ["at least two terms need a spoken line"]
    return []


#the placeholder names the spoken lines of a recipe may use
def placeholderNames(rid, s):
    r = recipe(rid) or {}
    names = list(r.get("placeholders") or [])
    if rid == "worked-calc":
        names = []
        for i in range(len(s.get("lines") or [])):
            names.append(f"r{i + 1}")
    if rid == "count-to-prob":
        names = ["total"]
        for i in range(len(s.get("items") or [])):
            names.append(f"p{i + 1}")
    return names


#a spoken line with placeholders as numbers, unknown ones are reported to the checker
class PlaceholderReader:

    def __init__(self, names, issues, where):
        self.names = names
        self.issues = issues
        self.where = where

    def replace(self, match):
        name = match.group(1)
        if name in self.names:
            return "1"
        hint = ""
        if self.names:
            listed = []
            for x in self.names:
                listed.append("{" + x + "}")
            hint = " (use " + ", ".join(listed) + ")"
        self.issues.append(f"{self.where}: {{{name}}} is not a placeholder of this recipe" + hint)
        return name


#the checker of one slot object, it shapes the slots and collects the problems
class SlotChecker:

    def __init__(self, r, recipeId):
        self.r = r
        self.recipeId = recipeId
        self.issues = []

    #check a text slot
    def checkText(self, sl, w, k, val):
        if len(val) > sl["max"]:
            self.issues.append(f"{w} is too long ({len(val)} characters, at most {sl['max']})")
            val = val[:sl["max"]]
        if not sl.get("opt") and not val.strip() and not re.search(r"meaning|say", k):
            self.issues.append(f"{w} is empty")
        return val

    #check a formula slot
    def checkTex(self, sl, w, val):
        kept = val
        if len(val) > 160:
            self.issues.append(f"{w} is too long ({len(val)} characters, at most {sl.get('max', 90)})")
            kept = val[:160]
        if val.strip():
            why = texIssue(val)
            if why:
                self.issues.append(f"{w}: {why}")
                return ""
        return kept

    #check one plain slot value, return the cleaned value
    def checkValue(self, sl, w, k, val):
        t = sl["t"]
        if t == "text":
            val = self.checkText(sl, w, k, val)
        if t == "num" and not numberPattern.match(val.strip()):
            self.issues.append(f'{w} must be a plain number like 0.5 (got "{val[:12]}")')
            val = "0"
        if t == "pick" and val not in sl["values"]:
            self.issues.append(f"{w} must be one of {', '.join(sl['values'])}")
            val = sl["values"][0]
        if t == "pic":
            art = findArt(val, "3d")
            if art.get("miss"):
                val = sl.get("def", "")
            else:
                val = art["name"]
        if t == "tex":
            val = self.checkTex(sl, w, val)
        if t == "say" and not sl.get("opt") and not val.strip():
            self.issues.append(f"{w} is empty: write the spoken sentence")
        return val

    #a slot value as text
    def asText(self, x):
        if isinstance(x, bool):
            x = "true" if x else "false"
        if isinstance(x, float) and x == int(x) and abs(x) < 1e15:
            x = int(x)
        if isinstance(x, str):
            return x
        if isinstance(x, (dict, list)):
            return json.dumps(x)
        return str(x)

    #a new dict with only the slot keys of the recipe, unknown keys a model adds are dropped
    def shape(self, spec, raw, where):
        v = {}
        for k in spec:
            if k in raw:
                v[k] = json.loads(json.dumps(raw[k]))
        for k in spec:
            sl = spec[k]
            w = k
            if where:
                w = f"{where}.{k}"
            x = v.get(k)
            if sl["t"] == "list":
                v[k] = self.shapeList(sl, w, x)
                continue
            if x is None:
                if not sl.get("opt") and sl["t"] != "tex":
                    self.issues.append(f"{w} is missing")
                v[k] = ""
                continue
            v[k] = self.checkValue(sl, w, k, self.asText(x))
        return v

    #a list slot with its items shaped
    def shapeList(self, sl, w, x):
        if not isinstance(x, list):
            self.issues.append(f"{w} must be a list")
            return []
        #too many items are cut to the most allowed below, only too few is a problem to send back
        if len(x) < sl["min"]:
            self.issues.append(f"{w} needs {sl['min']} to {sl['max']} items (has {len(x)})")
        items = []
        kept = x[:sl["max"]]
        for i in range(len(kept)):
            item = kept[i]
            if not isinstance(item, dict):
                item = {}
            items.append(self.shape(sl["item"], item, f"{w}[{i + 1}]"))
        return items

    #the shape of the spoken lines, symbols, capitals, length and placeholders
    def says(self, spec, v, where, names):
        for k in spec:
            sl = spec[k]
            w = k
            if where:
                w = f"{where}.{k}"
            if sl["t"] == "list":
                items = v.get(k) or []
                for i in range(len(items)):
                    self.says(sl["item"], items[i], f"{w}[{i + 1}]", names)
                continue
            if sl["t"] != "say" or not str(v.get(k) or "").strip():
                continue
            t = tidySay(v[k], part=bool(sl.get("part")))
            v[k] = t
            reader = PlaceholderReader(names, self.issues, w)
            t = placeholderPattern.sub(reader.replace, t)
            self.issues.extend(speakIssues(t, w, part=bool(sl.get("part"))))
            if len(t.split()) > 45:
                self.issues.append(f"{w} is too long (keep it to one or two sentences)")


#check the slots a model filled for a recipe, return the clean slots and the problems to send back
def validateSlots(recipeId, slots):
    r = recipe(recipeId)
    if r is None:
        return None, [f'unknown recipe "{str(recipeId)[:40]}"']
    if not isinstance(slots, dict):
        return None, ["not a JSON object"]
    checker = SlotChecker(r, recipeId)
    s = checker.shape(r["slots"], slots, "")
    try:
        checker.issues.extend(recipeChecks(recipeId, s))
    except (KeyError, TypeError, ValueError):
        checker.issues.append("the slots do not have this recipe's shape")
    checker.says(r["slots"], s, "", placeholderNames(recipeId, s))
    return s, list(dict.fromkeys(checker.issues))


#the spoken lines of a recipe in reading order, one text per line key
def lineTexts(r, slots):
    out = []
    for key in r["order"]:
        if key.endswith("[].say"):
            for it in slots.get(key[:-len("[].say")]) or []:
                if isinstance(it, dict):
                    out.append(it.get("say"))
        else:
            out.append(slots.get(key))
    return out


#the spoken lines of filled slots in reading order, placeholders are replaced by the values the recipe computes
def spokenLines(recipeId, slots, fill=True):
    r = recipe(recipeId)
    if r is None:
        return []
    values = {}
    if fill:
        values = placeholderValues(recipeId, slots)
    out = []
    for t in lineTexts(r, slots):
        if not str(t or "").strip():
            continue
        if fill:
            t = fillPlaceholders(t, values)[0]
        out.append(speakable(t))
    return out


#placeholders in the spoken lines that the code of the recipe does not compute
def unfilledPlaceholders(recipeId, slots):
    r = recipe(recipeId)
    if r is None:
        return []
    values = placeholderValues(recipeId, slots)
    out = []
    for t in lineTexts(r, slots):
        out.extend(fillPlaceholders(str(t or ""), values)[1])
    return list(dict.fromkeys(out))
