#step lists for the sympy templates, derivative rules and the integration rule tree in plain words
#rule 0: sympy integration rules are dataclasses, this module only reads their fields
import dataclasses
import re

import sympy

maxSteps = 14
#friendlier names for the rules of sympy manualintegrate
ruleNames = {
    "PowerRule": "power rule: add one to the power and divide by the new power",
    "ConstantRule": "constant rule: the integral of a constant c is c x",
    "ConstantTimesRule": "constant multiple rule: take the constant outside the integral",
    "AddRule": "sum rule: integrate each term on its own",
    "URule": "substitution",
    "PartsRule": "integration by parts: the integral of u dv is u v minus the integral of v du",
    "CyclicPartsRule": "integration by parts twice, the integral comes back and is solved for",
    "ExpRule": "exponential rule: the integral of e^x is e^x",
    "ReciprocalRule": "reciprocal rule: the integral of 1/x is ln|x|",
    "SinRule": "the integral of sin is minus cos",
    "CosRule": "the integral of cos is sin",
    "RewriteRule": "rewrite the integrand in an easier form",
    "AlternativeRule": "several methods work, the first is shown",
    "DontKnowRule": "no step by step rule is known for this part",
    "DerivativeRule": "the integral of a derivative is the function itself",
    "TrigSubstitutionRule": "trigonometric substitution",
    "PiecewiseRule": "integrate each piece",
    "HeavisideRule": "heaviside rule",
}


#latex text of a sympy object
def tex(expr):
    return sympy.latex(expr)


#a rule class name made readable, used when no friendly name is known
def plainRuleName(name):
    name = name.replace("Rule", "")
    words = re.findall(r"[A-Z][a-z]*|[a-z]+", name)
    return " ".join(words).lower() + " rule"


#describe how to differentiate expr, the steps are appended to out
def derivativeSteps(expr, x, out, depth=0):
    if len(out) >= maxSteps or depth > 4:
        return
    result = sympy.diff(expr, x)
    line = tex(sympy.Derivative(expr, x)) + " = " + tex(result)
    if not expr.has(x):
        out.append({"rule": "constant rule: a constant has derivative 0", "latex": line})
        return
    if expr == x:
        out.append({"rule": "the derivative of x is 1", "latex": line})
        return
    if expr.is_Add:
        out.append({"rule": "sum rule: differentiate each term", "latex": line})
        for term in expr.args:
            derivativeSteps(term, x, out, depth + 1)
        return
    if expr.is_Mul:
        coeff, rest = expr.as_independent(x)
        if coeff != 1:
            out.append({"rule": "constant multiple rule: keep the constant " + tex(coeff), "latex": line})
            derivativeSteps(rest, x, out, depth + 1)
            return
        numer, denom = sympy.fraction(expr)
        if denom != 1 and denom.has(x):
            text = f"quotient rule with u = {tex(numer)} and v = {tex(denom)}: (u v' is subtracted from u' v) over v^2"
            out.append({"rule": text, "latex": line})
            derivativeSteps(numer, x, out, depth + 1)
            derivativeSteps(denom, x, out, depth + 1)
            return
        first = expr.args[0]
        second = sympy.Mul(*expr.args[1:])
        out.append({"rule": f"product rule with u = {tex(first)} and v = {tex(second)}: u' v + u v'", "latex": line})
        derivativeSteps(first, x, out, depth + 1)
        derivativeSteps(second, x, out, depth + 1)
        return
    if expr.is_Pow:
        base, power = expr.args
        if base == x and not power.has(x):
            out.append({"rule": "power rule: bring the power down and reduce it by one", "latex": line})
            return
        if not power.has(x):
            out.append({"rule": f"chain rule with the power rule, inner part u = {tex(base)}", "latex": line})
            derivativeSteps(base, x, out, depth + 1)
            return
        if not base.has(x):
            out.append({"rule": "exponential rule: a^u has derivative a^u ln(a) u'", "latex": line})
            derivativeSteps(power, x, out, depth + 1)
            return
        out.append({"rule": "logarithmic differentiation: take ln of both sides first", "latex": line})
        return
    if isinstance(expr, sympy.Function) and len(expr.args) == 1:
        inner = expr.args[0]
        name = expr.func.__name__
        if inner == x:
            out.append({"rule": f"standard derivative of {name}", "latex": line})
            return
        out.append({"rule": f"chain rule: outer function {name}, inner part u = {tex(inner)}, times du/dx",
                    "latex": line})
        derivativeSteps(inner, x, out, depth + 1)
        return
    out.append({"rule": "differentiate directly", "latex": line})


#the child rules of an integration rule
def childRules(rule):
    children = []
    for field in dataclasses.fields(rule):
        value = getattr(rule, field.name)
        if dataclasses.is_dataclass(value):
            children.append(value)
        elif isinstance(value, (list, tuple)):
            for item in value:
                if dataclasses.is_dataclass(item):
                    children.append(item)
    return children


#describe the rule tree of an integral, the steps are appended to out
def integralSteps(rule, out, depth=0):
    if len(out) >= maxSteps or depth > 6:
        return
    name = type(rule).__name__
    text = ruleNames.get(name) or plainRuleName(name)
    if name == "URule":
        text = f"substitution: let u = {tex(rule.u_func)}"
    if name == "PartsRule":
        text = f"integration by parts with u = {tex(rule.u)} and dv = {tex(rule.dv)} dx"
    integrand = getattr(rule, "integrand", None)
    variable = getattr(rule, "variable", None)
    line = ""
    if integrand is not None and variable is not None:
        line = "\\int " + tex(integrand) + " \\, d" + tex(variable)
    if name not in ("AlternativeRule",):
        out.append({"rule": text, "latex": line})
    children = childRules(rule)
    if name == "AlternativeRule" and children:
        children = children[:1]
    for child in children:
        integralSteps(child, out, depth + 1)
