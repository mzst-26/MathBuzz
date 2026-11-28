#deterministic quality checks for one model answer
import json
import re
import sys
from pathlib import Path

backendDir = Path(__file__).resolve().parent.parent / "backend"
#rule 0: the benchmark is a top level script, the backend is not installed as a package
if str(backendDir) not in sys.path:
    sys.path.insert(0, str(backendDir))

from learnanything.core.schema import validate

numberPattern = re.compile(r"-?\d+(?:\.\d+)?")


#remove a thinking block and code fences from an answer
def cleanText(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"^.*?</think>", "", text, flags=re.S)
    return text.strip()


#the first json object in a text, None when there is none
def findJson(text):
    text = cleanText(text)
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except ValueError:
        return None


#one check result
def item(name, passed, note=""):
    return {"name": name, "pass": bool(passed), "note": note}


#true when a fact is in the text, a fact may be a list of alternatives
def hasFact(text, fact):
    low = text.lower()
    if isinstance(fact, list):
        for option in fact:
            if option.lower() in low:
                return True
        return False
    return fact.lower() in low


#true when any number in the text is within the tolerance of the expected value
def hasNumber(text, expect, tolerance):
    for found in numberPattern.findall(text):
        if abs(float(found) - expect) <= tolerance:
            return True
    return False


#true when any accepted value is in the text, numeric is one dict or a list of dicts with expect and tolerance
def anyNumber(text, numeric):
    options = numeric
    if isinstance(numeric, dict):
        options = [numeric]
    for option in options:
        if hasNumber(text, option["expect"], option.get("tolerance", 0.01)):
            return True
    return False


#all checks of a task on an answer text, returns a list of results
def runChecks(task, text):
    spec = task.get("checks", {})
    answer = cleanText(text)
    results = []
    if task.get("schema"):
        data = findJson(text)
        if data is None:
            results.append(item("schema", False, "no json object"))
        else:
            clean, errors = validate(task["schema"], data)
            results.append(item("schema", clean is not None, str(errors[:1])))
    for fact in spec.get("requiredFacts", []):
        results.append(item(f"fact:{fact}", hasFact(answer, fact)))
    words = len(answer.split())
    if "minWords" in spec:
        results.append(item("minWords", words >= spec["minWords"], f"{words} words"))
    if "maxWords" in spec:
        results.append(item("maxWords", words <= spec["maxWords"], f"{words} words"))
    numeric = spec.get("numeric")
    if numeric:
        results.append(item("numeric", anyNumber(answer, numeric)))
    for word in spec.get("forbidden", []):
        results.append(item(f"forbidden:{word}", not hasFact(answer, word)))
    return results


#the share of checks that passed, 0 when there are none
def score(results):
    if not results:
        return 0.0
    passed = 0
    for result in results:
        if result["pass"]:
            passed += 1
    return passed / len(results)
