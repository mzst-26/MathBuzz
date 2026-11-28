#what a video may say, the content as the planner reads it with its numbers, symbols and the page questions
import json

from ..recipe_fit import mathsOnly
from ..video_facts import allText
from ..video_facts import contentUnits
from ..video_facts import factText
from ..video_facts import sectionText
from ..video_numbers import Allowed
from ..video_numbers import numberAllowed
from ..video_numbers import numberTokens
from ..video_numbers import symbolsOf
from ...ai.video_roles import sceneRange


#a json column as data, the default when it is empty or broken
def loadJson(text, default=None):
    if not text:
        return default
    try:
        return json.loads(text)
    except ValueError:
        return default


#the content of a video, its numbers and symbols and the questions of the page
class Facts:

    def __init__(self, scope, title, sectionTitle, unitTitle, moduleTitle, lead, units, text, source, allowed,
                 symbols, level="", answers=None, checks=None, examplePlan=None, recipesOk=None):
        self.scope = scope
        self.title = title
        self.sectionTitle = sectionTitle
        self.unitTitle = unitTitle
        self.moduleTitle = moduleTitle
        self.lead = lead
        self.units = units
        self.text = text
        self.source = source
        self.allowed = allowed
        self.symbols = symbols
        self.level = level
        #the numeric answer keys of the page that the page does not state elsewhere
        self.answers = answers or []
        #the text of every check prompt and option on the page
        self.checks = checks or []
        #the example plan shown to the planner, a plan must not copy it
        self.examplePlan = examplePlan
        #the recipes whose preconditions hold for this content
        self.recipesOk = recipesOk or []

    def sceneRange(self):
        return sceneRange(self.scope)

    #the recipes this content can support, worked out on the content without its questions
    def allowedRecipes(self, rec):
        if not self.recipesOk:
            factUnits = []
            for u in self.units:
                if u.get("kind") != "check":
                    factUnits.append(u)
            kinds = set()
            for u in factUnits:
                kinds.add(u.get("kind", ""))
            #maths videos show the maths (graphs, equations, sums), never icon or box scenes
            self.recipesOk = mathsOnly(rec.allowed(factText(self.lead, factUnits, self.title), sorted(kinds)))
        return self.recipesOk

    def steps(self):
        out = []
        for u in self.units:
            if u.get("kind") == "step":
                out.append(u["uid"])
        return out

    #each uid with the step it belongs to, a step maps to itself
    def stepOf(self):
        out = {}
        for u in self.units:
            if u.get("kind") == "step":
                out[u["uid"]] = u["uid"]
            else:
                out[u["uid"]] = str(u.get("step") or "")
        return out

    #the worked examples and equations of the content, a plan must build a scene on one of them
    def anchors(self):
        out = []
        for u in self.units:
            if u.get("kind") in ("work", "eq"):
                out.append(u)
        return out



#every section and question pair of a unit page, checks inside steps and the quiz questions
def pageQuestions(page):
    out = []
    for sec in (page or {}).get("sections") or []:
        for q in sec.get("questions") or []:
            out.append((sec, q))
        for st in sec.get("steps") or []:
            for b in st.get("blocks") or []:
                if b.get("type") == "check" and isinstance(b.get("question"), dict):
                    out.append((sec, b["question"]))
    return out


#the prompt and options of every question on the page, a check question scene must not ask them again
def pageChecks(page):
    out = []
    for sec, q in pageQuestions(page):
        out.append(str(q.get("prompt") or ""))
        for o in q.get("options") or []:
            out.append(str(o))
    for sec in (page or {}).get("sections") or []:
        for st in sec.get("steps") or []:
            for b in st.get("blocks") or []:
                if b.get("type") == "exercise" and isinstance(b.get("exercise"), dict):
                    out.append(str(b["exercise"].get("prompt") or ""))
    kept = []
    for x in out:
        if x.strip():
            kept.append(x)
    return kept


#the numeric tokens of the answer of one stored question
def answerTokens(d):
    if d.get("type") == "numeric":
        return numberTokens(str(d.get("answer") or ""))
    if d.get("type") == "mcq" and isinstance(d.get("correct_index"), int):
        opts = d.get("options") or []
        ci = d["correct_index"]
        opt = ""
        if 0 <= ci < len(opts) and isinstance(opts[ci], dict):
            opt = opts[ci].get("text", "")
        given = Allowed(str(d.get("prompt") or ""))
        out = []
        for t in numberTokens(opt):
            if not numberAllowed(t, given):
                out.append(t)
        return out
    return []


#the numeric answers of every question on the unit page from the server side answer keys, an answer the page
#already states outside its questions is no secret so it is left out
def answerKeys(db, page, allowed):
    ids = []
    for sec, q in pageQuestions(page):
        if isinstance(q, dict) and q.get("id"):
            ids.append(q.get("id"))
    out = []
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        marks = ",".join("?" * len(part))
        for r in db.all(f"SELECT data_json FROM questions WHERE id IN ({marks})", tuple(part)):
            d = loadJson(r["data_json"], {}) or {}
            for t in answerTokens(d):
                if not numberAllowed(t, allowed):
                    out.append(t)
    return list(dict.fromkeys(out))


#the section and step of a page, either may be None
def locate(page, sectionId, stepId):
    sec = None
    for s in (page or {}).get("sections", []):
        if s.get("id") == sectionId:
            sec = s
            break
    if not sec or not stepId:
        return sec, None
    for st in sec.get("steps") or []:
        if st.get("id") == stepId:
            return sec, st
    return sec, None


#the facts of one video row, or None when its part of the page no longer exists
def buildFacts(db, v):
    unit = db.one("SELECT * FROM units WHERE id=?", (v["unit_id"],))
    if not unit:
        return None
    page = loadJson(unit["page_json"], None)
    sec, st = locate(page, v["section_id"], v["step_id"])
    if not sec or (v["step_id"] and not st):
        return None
    sp = db.one("SELECT title, profile_json FROM spaces WHERE id=?", (unit["space_id"],))
    prof = {}
    if sp:
        prof = loadJson(sp["profile_json"], {})
    units = contentUnits(sec, v["step_id"])
    lead = sec.get("lead", "") or ""
    title = (st or {}).get("title") or sec.get("heading") or sec.get("nav") or ""
    limit = 7000
    if v["scope"] == "step":
        limit = 3500
    text = sectionText(lead, units, limit)
    src = allText(lead, units, title)
    #numbers only in the questions of the page are not facts
    allowed = Allowed(factText(lead, units, title))
    page = page or {}
    moduleTitle = ""
    if sp:
        moduleTitle = sp["title"]
    found = Facts(v["scope"], title, sec.get("heading") or sec.get("nav") or "", unit["title"], moduleTitle, lead,
                 units, text, src, allowed, symbolsOf(src), level=str((prof or {}).get("level") or ""),
                 answers=answerKeys(db, page, allowed), checks=pageChecks(page))
    #the module id lets the planner add the teaching rules of the module assistant
    found.spaceId = unit["space_id"]
    return found
