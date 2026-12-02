#settings, errors and small helpers shared by the module system
import datetime
import re

from ..core.text import loadJson
from ..orchestrator.curriculum import cleanField

passageTokens = 2500
sectionMaxTokens = 3000
#the MathBuzz scope, put before the request of a module whose subject preference is maths
mathsScope = ("[Scope: the learner is a foundation-year maths student. Teach it as maths with exact notation and "
              "worked numeric examples. Prefer function plots, JSXGraph or SymPy figures for visuals, and give "
              "answers as a value or expression that SymPy can check.] ")


#the request with the maths scope in front when the module is a maths one
def scoped(request, prefs):
    if str((prefs or {}).get("subject", "")).lower() == "maths":
        return mathsScope + (request or "")
    return request


allowedPrefs = ("code_language", "level", "deadline")
codeLanguages = ("python", "matlab", "javascript", "r", "java", "cpp", "julia")
levels = ("beginner", "intermediate", "advanced")
ratings = ("got", "shaky", "lost")
destructive = ("remove_unit", "remove_goal", "regenerate_unit")
removalWords = re.compile(r"\b(remove|delete|drop|get rid of)\b", re.I)
confirmTtl = 600.0
#a runtime outage puts work back in the queue with a growing pause, invalid output fails it after maxBad tries
retryUnavailableS = 5.0
retryBadS = 15.0
retryMaxS = 600.0
maxBad = 3
retryKeys = ("retry_at", "fails", "unavailable")
defaultExRubric = ["solves the task that was asked", "handles the edge cases", "clear, readable code"]
idPattern = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
#a page tag is a label, the goal title is cut at a word boundary
tagMax = 60
openStatuses = ("planned", "writing")
stopWords = set("""the and for with that this from are was were what how why which into your you about their there have
has had not but can will would should could also than then them they these those when where while been being its
it's per each one two any all our out use used using does doing done just only more most less very""".split())


#a module error with the http status the api answers with
class ModuleError(Exception):
    status = 400

    def __init__(self, message):
        super().__init__(message)
        self.message = message


#a module, unit, step or section that does not exist
class NotFound(ModuleError):
    status = 404


#a request that does not fit the current state
class Conflict(ModuleError):
    status = 409


#a request with bad input
class BadInput(ModuleError):
    status = 422


#the pause before trying again after n failures
def retryDelay(base, n):
    return min(retryMaxS, base * 2 ** max(0, n - 1))


#the profile of a space
def profileOf(space):
    return loadJson(space.get("profile_json"), {})


#a YYYY-MM-DD date as a time at noon, None when it is not a date
def parseDue(s):
    match = re.fullmatch(r"\s*(\d{4})-(\d{2})-(\d{2})\s*", s or "")
    if not match:
        return None
    try:
        return datetime.datetime(int(match[1]), int(match[2]), int(match[3]), 12, 0).timestamp()
    except ValueError:
        return None


#a code language name made plain
def cleanLang(v):
    v = re.sub(r"[^a-z0-9+#]", "", (v or "").lower())[:20]
    return {"py": "python", "python3": "python", "m": "matlab"}.get(v, v)


#every section and step of a page as pairs
def pageSteps(page):
    pairs = []
    for sec in (page or {}).get("sections", []):
        for st in sec.get("steps", []) or []:
            pairs.append((sec, st))
    return pairs


#the section and step with this id, two Nones when it is not on the page
def findStep(page, stepId):
    for sec, st in pageSteps(page):
        if st["id"] == stepId:
            return sec, st
    return None, None


#the readable text of a step, for grading explanations and the ask dock
def stepText(step):
    parts = [step.get("title", "")]
    for b in step.get("blocks", []):
        t = b.get("type")
        if t in ("md", "note", "warn", "goal", "worked"):
            parts.append(b.get("text") or "")
        elif t == "equation":
            parts.append(b.get("say") or b.get("tex") or "")
        elif t == "code":
            notes = []
            for note in b.get("notes") or []:
                notes.append(note["text"])
            parts.append("\n".join(notes))
        elif t == "check" and b.get("question"):
            parts.append("Check: " + b["question"]["prompt"])
        elif t == "experience" and b.get("experience"):
            parts.append("Try it: " + (b["experience"].get("ask") or b["experience"]["kind"]))
    kept = []
    for p in parts:
        if p:
            kept.append(p)
    return "\n".join(kept).strip()


#the content words of a text with a few endings cut
def wordsOf(s):
    out = set()
    for w in re.findall(r"[a-z0-9]+", (s or "").lower()):
        if len(w) < 2 or w in stopWords:
            continue
        for suffix in ("ing", "es", "ed", "s"):
            if len(w) > 4 and w.endswith(suffix):
                w = w[:-len(suffix)]
                break
        out.add(w)
    return out


#an idea counts as present when at least half of its content words appear
def keyIdeaOverlap(text, ideas):
    have = wordsOf(text)
    found = []
    missing = []
    for idea in ideas:
        ws = wordsOf(idea)
        hit = 0
        for w in ws:
            if w in have:
                hit += 1
        if ws and hit * 2 >= len(ws):
            found.append(idea)
        else:
            missing.append(idea)
    return found, missing


#at most n characters, cut at a word boundary and ending with an ellipsis when cut
def clipWords(text, n):
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(t) <= n:
        return t
    cut = t[:n - 1]
    space = cut.rfind(" ")
    if space > n // 2:
        cut = cut[:space]
    return cut.rstrip(" ,:;-–") + "…"


#a short label for a source document, its title when sensible else a cleaned file name
def docLabel(title, filename):
    t = cleanField(title, 120)
    if 3 <= len(t) <= 60 and not re.fullmatch(r"[\w\-]+\.\w{2,5}", t):
        return t
    stem = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", filename or "")
    return cleanField(re.sub(r"[_]+", " ", stem), 60) or filename


#a step title without its step number
def shortStep(title):
    return re.sub(r"^(step|tool|stage)\s+[\w.]+\s*[:.–-]\s*", "", str(title or ""), flags=re.I).strip() or \
        str(title or "")


#true when a section has content on screen
def hasContent(sec):
    return bool(sec.get("steps") or sec.get("questions") or sec.get("table"))


#the section of a page with this id, None when there is none
def sectionOf(page, sectionId):
    for sec in (page or {}).get("sections") or []:
        if sec.get("id") == sectionId:
            return sec
    return None
