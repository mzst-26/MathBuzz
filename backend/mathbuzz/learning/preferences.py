#the simple learning preferences of a learner, their schema, defaults and cleaning
from ..modules.common import cleanLang
from ..modules.common import codeLanguages
from ..modules.common import levels
from ..modules.common import parseDue

paceValues = ("quick", "steady", "thorough")
lengthValues = ("short", "standard", "extensive")
depthValues = ("overview", "working", "expert")
chunkValues = ("small", "medium", "large")
detailValues = ("light", "balanced", "rich")
modelSizeValues = ("auto", "tiny")
minMinutes = 5
maxMinutes = 120

#the choices of each learning field, in the order a screen shows them
choiceFields = {"pace": paceValues, "length": lengthValues, "depth": depthValues, "chunk": chunkValues,
                "detail": detailValues, "modelSize": modelSizeValues}

defaultPreferences = {"pace": "steady", "length": "standard", "depth": "working", "chunk": "medium",
                      "detail": "balanced", "modelSize": "auto", "sessionMinutes": 30}

preferenceSchema = {
    "type": "object",
    "properties": {
        "pace": {"type": "string", "enum": list(paceValues), "default": "steady"},
        "length": {"type": "string", "enum": list(lengthValues), "default": "standard"},
        "depth": {"type": "string", "enum": list(depthValues), "default": "working"},
        "chunk": {"type": "string", "enum": list(chunkValues), "default": "medium"},
        "detail": {"type": "string", "enum": list(detailValues), "default": "balanced"},
        "modelSize": {"type": "string", "enum": list(modelSizeValues), "default": "auto"},
        "sessionMinutes": {"type": "integer", "minimum": minMinutes, "maximum": maxMinutes, "default": 30},
        "level": {"type": "string", "enum": list(levels)},
        "codeLanguage": {"type": "string"},
        "deadline": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
    },
    "additionalProperties": True,
}


#the minutes of a session as a whole number, None when it is not one
def wholeMinutes(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, float) and v == int(v):
        return int(v)
    if isinstance(v, int):
        return v
    text = str(v).strip()
    if text.isdigit():
        return int(text)
    return None


#the code language of a raw value, an empty text for auto, None with an error for one that is not allowed
def cleanCode(v, errors):
    if not v or v == "auto":
        return ""
    lang = cleanLang(v)
    if lang == "c++":
        lang = "cpp"
    if lang not in codeLanguages and lang != "none":
        errors.append(f"Unsupported code language: {v[:20]}")
        return ""
    return lang


#the preferences a learner gave made safe, only the valid keys that were given, and the errors of the others
#the old keys code_language, level and deadline keep working
def cleanPreferences(raw):
    prefs = {}
    errors = []
    if not isinstance(raw, dict):
        return prefs, ["preferences must be an object"]
    for k in choiceFields:
        v = str(raw.get(k) or "").strip().lower()
        if not v:
            continue
        if v not in choiceFields[k]:
            errors.append(f"{k} must be " + ", ".join(choiceFields[k][:-1]) + f" or {choiceFields[k][-1]}")
            continue
        prefs[k] = v
    given = raw.get("sessionMinutes", raw.get("session_minutes"))
    if given not in (None, ""):
        minutes = wholeMinutes(given)
        if minutes is None or minutes < minMinutes or minutes > maxMinutes:
            errors.append(f"sessionMinutes must be a whole number from {minMinutes} to {maxMinutes}")
        else:
            prefs["sessionMinutes"] = minutes
    level = str(raw.get("level") or "").strip().lower()
    if level:
        if level not in levels:
            errors.append("level must be beginner, intermediate or advanced")
        else:
            prefs["level"] = level
    codeRaw = str(raw.get("codeLanguage") or raw.get("code_language") or "").strip().lower()
    lang = cleanCode(codeRaw, errors)
    if lang:
        prefs["codeLanguage"] = lang
    deadline = str(raw.get("deadline") or "").strip().lower()
    if deadline:
        if parseDue(deadline) is None:
            errors.append("deadline must be a date written YYYY-MM-DD")
        else:
            prefs["deadline"] = deadline
    return prefs, errors


#the preferences with every learning field filled from the defaults, invalid values are ignored
def withDefaults(raw):
    prefs, errors = cleanPreferences(raw or {})
    full = dict(defaultPreferences)
    full.update(prefs)
    return full
