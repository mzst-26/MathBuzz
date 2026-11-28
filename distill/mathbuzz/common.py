#shared bits for the mathbuzz lora experiment
import json, re, sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "backend"))
from learnanything.mathbuzz.hint import systemPrompt, leaks  # same prompt and leak check as production

skillIds = ["functions", "straight-lines", "linear-equations", "quadratics"]
#simple keyword list per skill for the "mentions the concept" metric
concepts = {
    "functions": ["function", "f(", "input", "output", "substitut", "plug", "replace", "inner", "compos", "evaluat"],
    "straight-lines": ["gradient", "slope", "intercept", "y = mx", "y=mx", "rise", "run", "change in", "cross", "axis"],
    "linear-equations": ["both sides", "same operation", "inverse", "undo", "isolate", "alone", "opposite", "balance"],
    "quadratics": ["factor", "root", "parabola", "vertex", "bracket", "square", "multiply", "sum", "product", "symmetr", "zero", "substitut"],
}


def loadQuestions():
    data = json.load(open(root / "backend/learnanything/mathbuzz/skills.json"))["skills"]
    return [q for s in data if s["id"] in skillIds for q in s["questions"]]


def userMsg(q, wrong):
    return f"Question: {q['prompt']['en']}\nThe student answered: {wrong}\nGive one Socratic hint."


def clean(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"^.*?</think>", "", text, flags=re.S)  # chat template may already have opened the think block
    return text.strip().replace("\n", " ")


#one sentence: exactly one terminal sentence mark and no list/multi-line structure
def oneSentence(text):
    t = text.strip()
    if not t or len(t) > 300:
        return False
    parts = re.split(r"(?<=[.?!])\s+(?=[A-Z$\\(])", t)
    return len(parts) == 1


def mentions(skill, text):
    t = text.lower()
    return any(k in t for k in concepts[skill])
