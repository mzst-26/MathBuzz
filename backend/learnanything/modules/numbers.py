#the verify step for numbers, worked examples and numeric answers are recomputed and corrected
import re

from ..core.text import parseNumber
from .expr import ExprError
from .expr import safeEval

finalEquals = re.compile(r"=\s*(?:\\mathbf\{|\\boxed\{|\*\*|\\textbf\{)?\s*(-?\d[\d,]*(?:\.\d+)?)")
operatorPattern = re.compile(r"[+−×÷*/^]|(?<=\d)\s-\s|\\(?:times|cdot|frac|div)\b|\bx\s*\d")
calculationPattern = re.compile(
    r"\d\s*[)}\]]*\s*(?:[+−×÷*/^·]|\s-\s|\\(?:times|cdot|div)\b)\s*[({\[]*\s*(?:\\left\(\s*)?-?\d"
    r"|\\frac\{\s*-?\d[^{}]*\}\{\s*-?\d|\bx\s*\d")


#how many decimals a written number has
def decimals(s):
    match = re.search(r"\.(\d+)", s.replace(",", ""))
    if match:
        return len(match.group(1))
    return 0


#a computed value written like the number it replaces
def formatLike(value, original):
    d = decimals(original)
    if d == 0:
        if abs(value - round(value)) < 1e-9:
            return str(int(round(value)))
        if abs(value) < 1e4:
            return f"{value:.4g}"
        return f"{value:.6g}"
    return f"{value:.{min(d, 8)}f}"


#true when a written number is the computed one to its own precision
def sameNumber(computed, stated):
    v = parseNumber(stated)
    if v is None:
        return False
    tolerance = max(0.5 * 10 ** -decimals(stated), abs(computed) * 1e-6, 1e-9)
    return abs(computed - v) <= tolerance + 1e-12


#replace the last mention of a number, return the text and whether it was found
def replaceLast(text, old, new):
    pattern = re.compile(r"(?<![\d.])" + re.escape(old.strip()) + r"(?![\d])")
    found = list(pattern.finditer(text or ""))
    if not found:
        return text, False
    match = found[-1]
    return text[:match.start()] + new + text[match.end():], True


#true when this equals sign ends a calculation and is not an assignment like gamma = 0.9
def isResultEq(text, match):
    left = text[:match.start()]
    cut = max(left.rfind(". "), left.rfind("; "), left.rfind("\n"), left.rfind("="), left.rfind(": "))
    clause = left
    if cut >= 0:
        clause = left[cut + 1:]
    return bool(re.search(r"\d", clause) and operatorPattern.search(clause))


#the equals signs of a text that end a calculation
def resultMatches(text):
    found = []
    for match in finalEquals.finditer(text or ""):
        if isResultEq(text, match):
            found.append(match)
    return found


#the last result of a calculation in the text must be the computed value, an assignment is never rewritten
def fixFinalNumber(text, v, log):
    found = resultMatches(text)
    if not found:
        return text
    match = found[-1]
    if sameNumber(v, match.group(1)):
        return text
    new = formatLike(v, match.group(1))
    log.append(f"worked example: final '= {match.group(1)}' in the text corrected to {new}")
    return text[:match.start(1)] + new + text[match.end(1):]


#true when the text works something out, an operator between two numbers
def hasCalculation(text):
    return bool(calculationPattern.search(str(text or "")))


#a worked block with no calculation in it is shown as a paragraph, None when it really is a calculation
def demoteWorked(block, log):
    if hasCalculation(block["text"]) or hasCalculation(block["say"]):
        return None
    text = block["text"].strip()
    log.append(f"worked example without a calculation shown as a paragraph: {text[:60]!r}")
    if text:
        return {"type": "md", "text": text}
    return None


#recompute a worked example and correct its result, text and say in place
def verifyWorked(block, log):
    try:
        v = safeEval(block["expr"])
    except ExprError as error:
        log.append(f"worked example not verified ({error}): {block['expr'][:80]}")
        return
    if not sameNumber(v, block["result"]):
        new = formatLike(v, block["result"])
        old = block["result"].strip()
        log.append(f"worked example corrected: {old} -> {new} ({block['expr'][:80]})")
        #with no calculation to fix only the last mention of the stated result is rewritten
        if not resultMatches(block["text"]):
            text, found = replaceLast(block["text"], old, new)
            if not found:
                text = text.rstrip() + f" = **{new}**"
            block["text"] = text
        if block["say"] and not resultMatches(block["say"]):
            block["say"] = replaceLast(block["say"], old, new)[0]
        block["result"] = new
    #only the final result is rewritten, operands are never touched
    block["text"] = fixFinalNumber(block["text"], v, log)
    if block["say"]:
        block["say"] = fixFinalNumber(block["say"], v, log)


#recompute the answer of a numeric check
def verifyNumericCheck(block, log):
    if not block["expr"].strip():
        return
    try:
        v = safeEval(block["expr"])
    except ExprError as error:
        log.append(f"numeric check not verified ({error}): {block['expr'][:80]}")
        return
    if not sameNumber(v, block["answer"]):
        new = formatLike(v, block["answer"])
        log.append(f"numeric check answer corrected: {block['answer']} -> {new}")
        block["answer"] = new


#an mcq whose right option is a number, the key moves to the matching option or the keyed option is rewritten
def verifyMcqNumeric(block, log):
    options = block["options"]
    correct = block["correct"]
    if not block["expr"].strip() or not 0 <= correct < len(options):
        return
    if parseNumber(options[correct]) is None:
        return
    try:
        v = safeEval(block["expr"])
    except ExprError as error:
        log.append(f"mcq not verified ({error}): {block['expr'][:80]}")
        return
    if sameNumber(v, options[correct]):
        return
    oldText = options[correct]
    matches = []
    for i in range(len(options)):
        value = parseNumber(options[i])
        if value is not None and sameNumber(v, options[i]):
            matches.append((abs(v - value), i))
    feedback = list(block["option_feedback"])
    while len(feedback) < len(options):
        feedback.append("")
    feedback = feedback[:len(options)]
    if matches:
        newIndex = min(matches)[1]
        log.append(f"mcq answer key moved: option {correct} ({oldText}) -> option {newIndex} ({options[newIndex]})")
        feedback[correct] = (f"Check the arithmetic: {block['expr'].strip()} does not give {oldText.strip()}; "
                             "recompute it one step at a time.")
        feedback[newIndex] = ""
        block["correct"] = newIndex
        newValue = options[newIndex].strip()
    else:
        newValue = formatLike(v, oldText)
        log.append(f"mcq correct option rewritten: {oldText} -> {newValue}")
        options[correct] = newValue
    block["option_feedback"] = feedback
    if block["why_right"]:
        block["why_right"] = replaceLast(block["why_right"], oldText.strip(), newValue)[0]
