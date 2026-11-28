#the deterministic checks of each micro task, they tidy in place and return problems, the router sends them back once
import re

from ...core.text import parseNumber
from ...modules.expr import ExprError
from ...modules.expr import safeEval
from ..module_checks import copiesExample
from ..module_checks import wordset

numberPattern = re.compile(r"\d+(?:\.\d+)?")
labelPattern = re.compile(r"\[(?:p\. ?\d+(?:-\d+)?|\d{1,2})\]")
badStarts = ("as an ai", "sure,", "here is", "here's", "certainly")
looseWords = ("all of the above", "none of the above", "both a and b")


#the numbers written in a text
def numbersIn(text):
    found = set()
    for n in numberPattern.findall((text or "").replace(",", "")):
        found.add(str(float(n)))
    return found


#numbers of two or more digits or with decimals that a text uses and the sources do not, small whole numbers are free
def strayNumbers(text, ground):
    allowed = numbersIn(ground)
    stray = []
    for raw in numberPattern.findall((text or "").replace(",", "")):
        value = float(raw)
        if value <= 12 and "." not in raw:
            continue
        if str(value) not in allowed:
            stray.append(raw)
    return stray


#source labels in a text that the sources do not carry, removed in place by the caller
def labelsIn(text):
    return labelPattern.findall(text or "")


#the text without source labels that were not in the sources
def cleanLabels(text, ground):
    given = set(labelsIn(ground))

    def keep(match):
        if match.group(1) in given:
            return match.group(0)
        return ""

    return re.sub(r" ?(" + labelPattern.pattern + ")", keep, text or "")


#the checks of an explanation, ground is the source text the model saw, example the example text it must not copy
def textProblems(value, words, ground, example, topicText):
    text = value["text"]
    value["text"] = cleanLabels(text.strip(), ground)
    text = value["text"]
    count = len(text.split())
    if count < max(15, int(words * 0.4)):
        return [f"the text has {count} words, write about {words}"]
    if count > int(words * 2.2):
        return [f"the text has {count} words, write about {words} and no more than {int(words * 1.8)}"]
    lowered = text.lower()
    for start in badStarts:
        if lowered.startswith(start):
            return ["start with the explanation itself, no greeting"]
    if "```" in text or "{" in text and "}" in text and "$" not in text:
        return ["write plain sentences, no code or JSON inside the text"]
    mine = wordset(text)
    theirs = wordset(example)
    if theirs and len(mine & theirs) / max(len(theirs), 1) > 0.6:
        return ["the text repeats the example given; explain this step's own topic"]
    if topicText and not (mine & wordset(topicText)):
        return ["the text does not mention the topic of this step"]
    if ground.strip():
        stray = strayNumbers(text, ground)
        if stray:
            return ["these numbers are not in the sources, remove them or use numbers from the sources: "
                    + ", ".join(stray[:4])]
    return []


#the checks of a step title, a leading step number is dropped
def titleProblems(value):
    title = re.sub(r"^\s*step\s*\d+\s*[:.\-]\s*", "", value["title"], flags=re.I).strip()
    value["title"] = title
    if len(title) < 4 or len(title) > 90:
        return ["the title must be 4 to 90 characters"]
    if copiesExample(title):
        return ["the title copies an example, say what this step shows"]
    return []


#the checks of the key ideas, they are trimmed and deduplicated
def ideasProblems(value):
    seen = set()
    ideas = []
    for k in value["key_ideas"]:
        k = k.strip()
        if k and k.lower() not in seen and len(k) <= 120:
            seen.add(k.lower())
            ideas.append(k)
    value["key_ideas"] = ideas[:5]
    if len(ideas) < 2:
        return ["give 2 to 5 different short phrases"]
    return []


#the checks of a question and its right answer
def questionProblems(value):
    prompt = value["prompt"].strip()
    correct = value["correct"].strip()
    value["prompt"] = prompt
    value["correct"] = correct
    value["why_right"] = value["why_right"].strip()
    if len(prompt) < 12:
        return ["the question is too short"]
    if not correct or len(correct) > 160:
        return ["the correct answer must be a short phrase of at most 160 characters"]
    if parseNumber(correct) is not None:
        return ["the correct answer must be a phrase in words, not a bare number"]
    if not value["why_right"]:
        return ["say why the correct answer is right"]
    if correct.lower() in prompt.lower() and len(correct) > 12:
        return ["the question gives its own answer away"]
    return []


#the checks of the wrong answers, a function of the question made by the caller
class WrongCheck:

    def __init__(self, correct):
        self.correct = correct.strip()

    def __call__(self, value):
        wrong = []
        for w in value["wrong"]:
            wrong.append(w.strip())
        why = []
        for w in value["wrong_why"]:
            why.append(w.strip())
        value["wrong"] = wrong
        value["wrong_why"] = why
        lowered = set()
        for w in wrong:
            if not w:
                return ["no wrong answer may be empty"]
            if w.lower() == self.correct.lower() or w.lower() in lowered:
                return ["the 3 wrong answers must differ from each other and from the correct answer"]
            if w.lower() in looseWords or len(w) > 3 * max(len(self.correct), 20):
                return ["keep each wrong answer about as short as the correct one, no all of the above"]
            lowered.add(w.lower())
        for w in why:
            if len(w) < 8:
                return ["give a sentence on why each wrong answer is wrong"]
        return []


#the checks of a worked example, the expression must run and its numbers must appear in the text
def workedProblems(value):
    expr = value["expr"].strip()
    value["expr"] = expr
    value["text"] = value["text"].strip()
    try:
        result = safeEval(expr)
    except (ExprError, ValueError, ZeroDivisionError, OverflowError) as error:
        return [f"expr is not plain arithmetic ({error}); use numbers and + - * / ^ ( ) only"]
    if len(value["text"].split()) < 8:
        return ["the text must walk through the calculation in words"]
    shown = numbersIn(value["text"])
    for n in numbersIn(expr):
        if n not in shown:
            return ["every number of expr must appear in the text"]
    if abs(result) > 1e9:
        return ["use smaller numbers"]
    return []


#the checks of a one sentence summary
def summaryProblems(value):
    value["summary"] = value["summary"].strip()
    if len(value["summary"]) < 15 or len(value["summary"]) > 300:
        return ["the summary must be one sentence of 15 to 300 characters"]
    return []


#the best name for a check function by micro task, tasks with none are not checked
def noProblems(value):
    return []
