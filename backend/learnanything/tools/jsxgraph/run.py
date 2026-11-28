#jsxgraph run file, formulas are checked by the same rules as the browser parser in web/src/lib/expr.ts
import re

from learnanything.modules.expr import plotExprOk

xWord = re.compile(r"\bx\b")
tWord = re.compile(r"\bt\b")

#the variable of each formula field
fieldVariables = {"function": "x", "functions": "x", "x": "t", "y": "t"}


#problems of one formula, the slider names are the only other names allowed
def formulaProblems(text, variable, names):
    allowed = list(names)
    #plotExprOk always allows x, so for a curve in t we swap t for x before the check
    if variable == "t":
        if xWord.search(text):
            return [f"the formula {text} may use t but not x"]
        text = tWord.sub("x", text)
    if not plotExprOk(text, allowed):
        return [f"the formula {text} uses something the graph cannot evaluate"]
    return []


#problems of a window whose ends are the wrong way round
def windowProblems(window):
    problems = []
    if window["xMin"] >= window["xMax"]:
        problems.append("window xMin must be less than xMax")
    if window["yMin"] >= window["yMax"]:
        problems.append("window yMin must be less than yMax")
    return problems


#the problems the schema cannot see
def check(call, params):
    problems = []
    names = []
    for slider in params.get("sliders", []):
        if slider["name"] in names:
            problems.append(f"two sliders are called {slider['name']}")
        names.append(slider["name"])
        if not slider["min"] <= slider["value"] <= slider["max"]:
            problems.append(f"slider {slider['name']} starts outside its range")
    for field in fieldVariables:
        value = params.get(field)
        if value is None:
            continue
        if isinstance(value, str):
            value = [value]
        for text in value:
            problems.extend(formulaProblems(text, fieldVariables[field], names))
    if "window" in params:
        problems.extend(windowProblems(params["window"]))
    for low, high in (("a", "b"), ("lower", "upper"), ("tMin", "tMax")):
        if call["template"] != "vectorAddition" and low in params and high in params and params[low] >= params[high]:
            problems.append(f"{low} must be less than {high}")
    return problems
