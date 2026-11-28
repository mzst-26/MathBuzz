#the check of a module blueprint, goals and dates nobody stated are removed and split concepts merged back
import re

from ..learning.graph import conceptKey
from .module_checks import wordset

months = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
goalWords = ("exam", "examination", "test", "quiz", "coursework", "assignment", "assessment", "assessed", "project",
             "report", "deadline", "due", "submission", "submit", "portfolio", "presentation", "viva", "midterm",
             "final", "dissertation", "essay", "lab report", "practical")
negation = re.compile(r"\b(is|are|does|do|was|were|can|has|have)\s+not\b|\b(isn't|aren't|doesn't|don't|can't|cannot|"
                      r"never)\b", re.I)
filler = re.compile(r"\b(important|unimportant|used|useful|implemented|derived|needed|necessary|defined|relevant|"
                    r"applied|applicable|probabilistic|real|exist|exists|matter|matters|required|significant|"
                    r"clearly|covered|part)\b", re.I)
splitSuffixes = ("implementation", "implementations", "usage", "use", "uses", "derivation", "convergence",
                 "components", "component", "basics", "overview", "introduction", "intro", "fundamentals",
                 "applications", "application", "in practice", "explained", "details", "concepts")
splitPrefixes = ("introduction to", "intro to", "overview of", "implementing", "implementation of", "using",
                 "basics of", "fundamentals of", "applications of", "derivation of", "convergence of", "the")


#true when a YYYY-MM-DD date or a clear day and month form of it appears in the text
def dateStated(due, text):
    match = re.fullmatch(r"\s*(\d{4})-(\d{2})-(\d{2})\s*", due or "")
    if not match:
        return False
    y = int(match[1])
    mo = int(match[2])
    d = int(match[3])
    if not 1 <= mo <= 12:
        return False
    t = (text or "").lower()
    if match.group(0).strip() in t:
        return True
    full = months[mo - 1]
    abbr = full[:3]
    other = abbr
    if mo == 9:
        other = "sept"
    mon = rf"(?:{full}|{abbr}\.?|{other})"
    day = rf"0?{d}(?:st|nd|rd|th)?"
    patterns = [rf"\b{day}\s+(?:of\s+)?{mon}\b", rf"\b{mon}\s+{day}\b",
                rf"\b0?{d}[/.]0?{mo}(?:[/.](?:{y}|{y % 100}))?\b"]
    for pattern in patterns:
        if re.search(pattern, t):
            return True
    return False


#a misconception that only denies the concept exists or matters, or only negates the summary, is not real
def isFillerMisconception(text, name, summary=""):
    t = (text or "").strip()
    if len(t) < 8:
        return True
    if not negation.search(t):
        return False
    rest = wordset(t) - wordset(name)
    fillers = set()
    for w in filler.findall(t):
        fillers.add(w.lower())
    if filler.search(t) and len(rest - fillers) <= 2:
        return True
    own = wordset(name) | wordset(summary)
    if not rest:
        return True
    return len(rest) >= 2 and len(rest & own) / len(rest) >= 0.75


#a short goal title in the words of the student, from their request
def goalFromRequest(request, fallback):
    t = re.split(r"[.;\n]|,\s*(?:and\s+)?(?:create|make|build|give|write|design)\b|\s+and\s+(?:create|make|build|"
                 r"give|write|design)\b", (request or "").strip(), maxsplit=1)[0]
    t = re.sub(r"^\s*(?:please\s+)?(?:i\s+(?:want|would like|'d like|need|wish)\s+to\s+|i'd\s+like\s+to\s+|"
               r"help\s+me\s+(?:to\s+)?|teach\s+me\s+(?:about\s+|how\s+to\s+)?|can\s+you\s+)", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" ,-")
    if len(t) < 4:
        return fallback
    t = t[0].upper() + t[1:]
    #a goal title is a label, cut before a trailing then part or at a word boundary
    if len(t) > 80:
        head = re.split(r",?\s+then\s+", t, maxsplit=1)[0]
        if len(head) >= 12:
            t = head
    if len(t) > 80:
        t = t[:80].rsplit(" ", 1)[0].rstrip(" ,:;-") + "…"
    return t


#the name a split off concept belongs to, x implementation belongs to x, None when it is not split off
def parentName(name, names):
    n = re.sub(r"\s+", " ", (name or "").lower()).strip()
    for suffix in splitSuffixes:
        head = n[:-len(suffix) - 1].strip()
        if n.endswith(" " + suffix) and head in names:
            return head
    for prefix in splitPrefixes:
        tail = n[len(prefix) + 1:].strip()
        if n.startswith(prefix + " ") and tail in names:
            return tail
    return None


#a concept name made plain for comparing
def plainName(name):
    return re.sub(r"\s+", " ", name.lower()).strip()


#keep only goals the student or the materials state, else one milestone in the words of the student
def checkGoals(bp, request, evidence, deadline):
    stated = f"{request}\n{evidence}".lower()
    hasWords = False
    for w in goalWords:
        if re.search(rf"\b{re.escape(w)}", stated):
            hasWords = True
    keep = []
    for gi in range(len(bp["goals"])):
        g = bp["goals"][gi]
        if not dateStated(g["due"], f"{request}\n{deadline}"):
            g["due"] = ""
        if g["weight"] and not re.search(rf"(?<![\d.]){g['weight']:g}\s*%", stated):
            g["weight"] = 0
        if g["kind"] != "milestone" and hasWords and g["title"].strip():
            keep.append(gi)
    remap = {}
    if keep:
        goals = []
        for new in range(len(keep)):
            remap[keep[new]] = new
            goals.append(bp["goals"][keep[new]])
        bp["goals"] = goals
        return remap
    for old in range(len(bp["goals"])):
        remap[old] = 0
    due = ""
    if dateStated(deadline, deadline):
        due = deadline
    title = goalFromRequest(request, f"Understand {bp['title'].strip()}")
    bp["goals"] = [{"title": title, "kind": "milestone", "description": (request or "").strip()[:400], "due": due,
                    "weight": 0}]
    return remap


#the concept each split off concept merges into, by the key of the split off one
def splitParents(bp):
    allNames = {}
    for u in bp["units"]:
        for c in u["concepts"]:
            allNames[plainName(c["name"])] = c
    parents = {}
    for u in bp["units"]:
        for c in u["concepts"]:
            p = parentName(c["name"], set(allNames))
            if p and allNames[p] is not c:
                parents[c["key"]] = allNames[p]
    return parents


#clean a blueprint in place, returns its problems
def checkBlueprint(bp, nDocuments=0, request="", evidence="", deadline=""):
    if not bp["title"].strip():
        return ["title must not be empty"]
    remap = checkGoals(bp, request, evidence, deadline)
    parents = splitParents(bp)
    seen = set()
    renamed = {}
    for i in range(len(bp["units"])):
        u = bp["units"][i]
        if not u["title"].strip():
            return [f"units[{i}]: title must not be empty"]
        u["short"] = (u["short"].strip() or u["title"])[:32]
        merged = []
        for c in u["concepts"]:
            if not c["name"].strip():
                return [f"units[{i}]: every concept needs a name"]
            parent = parents.get(c["key"])
            if parent is not None:
                renamed[conceptKey(c["key"] or c["name"])] = conceptKey(parent["key"] or parent["name"])
                parent["misconceptions"] = parent["misconceptions"] + c["misconceptions"]
                c = parent
            #equal concepts are kept once
            if c not in merged:
                merged.append(c)
        u["concepts"] = merged[:5]
        for c in u["concepts"]:
            c["key"] = conceptKey(c["key"] or c["name"])
            seen.add(c["key"])
        goals = set()
        for g in u["goals"]:
            if g in remap:
                goals.add(remap[g])
        u["goals"] = sorted(goals) or [0]
        if not 0 <= u["document"] < nDocuments:
            u["document"] = -1
            u["page_start"] = 0
            u["page_end"] = 0
        u["page_end"] = max(u["page_end"], u["page_start"])
    for u in bp["units"]:
        for c in u["concepts"]:
            tidyConcept(c, renamed, seen)
    bp["code_language"] = re.sub(r"[^a-z0-9+#]", "", bp["code_language"].lower())[:20]
    return []


#known prerequisites after the merge and at most three real misconceptions
def tidyConcept(c, renamed, seen):
    prerequisites = []
    for x in c["prerequisites"]:
        p = renamed.get(conceptKey(x), conceptKey(x))
        if p in seen and p != c["key"] and p not in prerequisites:
            prerequisites.append(p)
    c["prerequisites"] = prerequisites
    kept = []
    for m in c["misconceptions"]:
        m = m.strip()
        if m and m not in kept and not isFillerMisconception(m, c["name"], c["summary"]):
            kept.append(m)
    c["misconceptions"] = kept[:3]
