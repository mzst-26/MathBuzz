#small text helpers shared by every package
import json
import re

thinkPattern = re.compile(r"<think>.*?</think>\s*", re.S)
fencePattern = re.compile(r"^```(?:json)?\s*|\s*```$", re.M)


#cut a text to a limit
def clip(text, limit):
    if text is None:
        return ""
    return str(text)[:limit]


#read json text and give back a default when it is empty or broken
def loadJson(text, default=None):
    if text is None or text == "":
        return default
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return default


#remove the think spans some models write before their answer
def stripThink(text):
    return thinkPattern.sub("", text)


#read the json object in a model reply, return the value and a problem text
def parseJson(raw):
    text = stripThink(raw).strip()
    text = fencePattern.sub("", text).strip()
    try:
        return json.loads(text), ""
    except ValueError:
        pass
    #the model may have written words around the object
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None, "reply was not JSON"
    try:
        return json.loads(text[start:end + 1]), ""
    except ValueError as error:
        return None, str(error)


numberPattern = re.compile(r"^[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?$")
numberWithUnit = re.compile(r"^\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)\s*([a-zA-Z°%µΩ][\w°%/^·\-²³]*)?\s*$")


#read a number from an answer, units and fractions are allowed, None when it is not a number
def parseNumber(text):
    text = text.strip().replace(",", "").replace("−", "-")
    match = numberWithUnit.match(text)
    if match:
        return float(match.group(1))
    if "/" in text:
        top, mark, bottom = text.partition("/")
        try:
            return float(top) / float(bottom)
        except (ValueError, ZeroDivisionError):
            return None
    if numberPattern.match(text):
        return float(text)
    return None
