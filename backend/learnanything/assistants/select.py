#picks the assistant profile of a module by weighted keywords, a blend of two, one small model call, or general
import copy
import logging
import re
import time
import unicodedata

from ..ai.errors import AIUnavailable
from ..ai.fence import fence
from ..ai.fence import untrustedRule
from ..ai.providers import ChatMessage
from .load import loadProfiles

log = logging.getLogger("learnanything.assistants")
#how much one match counts by where it was found
requestWeight = 3
subjectWeight = 4
listWeight = 1
#a keyword counts at most this many times from the unit titles or the headings
listCap = 3
#extra points for programming when the module has a code language
codeBonus = 3
#the winner must beat the runner up by this factor to be clear
clearFactor = 1.5
#the runner up becomes the secondary when it reaches this share of the winner
secondaryShare = 0.4
#an exam goal due within this many days adds the exam coach
examDays = 56
overlayId = "exam"
fallbackId = "general"
#the most candidates the model sees when the pick is ambiguous
maxCandidates = 4
#words in the text that stand for a language or symbol the tokenizer would lose
replacements = [("c++", " cpp "), ("c#", " csharp "), ("f#", " fsharp ")]
wordPattern = re.compile(r"[a-z0-9]+")
#keyword tables by profile id, built once
tables = {}
#MathBuzz: the only subject profiles a maths module may take, the first one is the fallback
mathsProfiles = ("maths", "algebra", "calculus", "linear-algebra", "statistics", "trigonometry", "geometry")
#a request with one of these words is a maths request even when no profile keyword matches
mathsWordList = ("math", "maths", "mathematics", "equation", "number", "algebra", "calculus", "matrix", "matrices",
                 "vector", "probability", "statistics", "graph", "function", "geometry", "trigonometry", "integral",
                 "derivative", "proof", "fraction", "percentage", "ratio", "logarithm", "sequence", "series",
                 "ecuaciones", "derivadas", "integrales", "vectores", "probabilidad", "estadistica", "fracciones",
                 "logaritmos", "ecuacion", "derivada", "fraccion", "logaritmo", "matematicas", "matematica",
                 "funcion", "funciones", "geometria", "trigonometria", "calculo", "porcentaje", "matriz")
mathsRejection = "MathBuzz only teaches maths. Try a maths topic, for example 'eigenvalues' or 'probability'."


#a light plural stemmer so maths and math or chords and chord match
def stem(word):
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


#lower case, no accents, no apostrophes, then the list of stemmed words
def tokens(text):
    text = str(text or "").lower()
    for old, new in replacements:
        text = text.replace(old, new)
    text = text.replace("'", "").replace("’", "")
    folded = unicodedata.normalize("NFKD", text)
    plain = ""
    for ch in folded:
        if not unicodedata.combining(ch):
            plain += ch
    words = []
    for match in wordPattern.finditer(plain):
        words.append(stem(match.group(0)))
    return words


#every start position where a phrase occurs in a list of words
def findPhrase(words, phrase):
    found = []
    size = len(phrase)
    if size == 0:
        return found
    for i in range(len(words) - size + 1):
        if words[i:i + size] == phrase:
            found.append(i)
    return found


#the keyword table of a profile, stemmed phrases with the highest weight and the original text
def keywordTable(profile):
    cached = tables.get(profile["id"])
    if cached is not None and cached["version"] is profile:
        return cached
    keywords = {}
    for text in profile["detect"]["keywords"]:
        phrase = tuple(tokens(text))
        weight = profile["detect"]["keywords"][text]
        if not phrase:
            continue
        old = keywords.get(phrase)
        if old is None or old["weight"] < weight:
            keywords[phrase] = {"weight": weight, "text": text}
    negatives = []
    for text in profile["detect"]["negative"]:
        phrase = tokens(text)
        if phrase:
            negatives.append(phrase)
    table = {"version": profile, "keywords": keywords, "negatives": negatives}
    tables[profile["id"]] = table
    return table


#the positions a negative phrase covers, keywords there do not count
def maskedPositions(words, negatives):
    masked = set()
    for phrase in negatives:
        for start in findPhrase(words, phrase):
            for i in range(start, start + len(phrase)):
                masked.add(i)
    return masked


#true when a keyword occurs at a position no negative phrase covers
def keywordHit(words, phrase, masked):
    for start in findPhrase(words, list(phrase)):
        clear = True
        for i in range(start, start + len(phrase)):
            if i in masked:
                clear = False
        if clear:
            return True
    return False


#the matched keywords of one text, as phrase to weight
def textHits(text, table):
    words = tokens(text)
    masked = maskedPositions(words, table["negatives"])
    hits = {}
    for phrase in table["keywords"]:
        if keywordHit(words, phrase, masked):
            hits[phrase] = table["keywords"][phrase]["weight"]
    return hits


#the score of one profile over every source and the points each keyword brought
def scoreProfile(profile, sources):
    table = keywordTable(profile)
    points = {}
    for source in sources:
        counts = {}
        for text in source["texts"]:
            hits = textHits(text, table)
            for phrase in hits:
                used = counts.get(phrase, 0)
                if used >= source["cap"]:
                    continue
                counts[phrase] = used + 1
                keyword = table["keywords"][phrase]["text"]
                points[keyword] = points.get(keyword, 0) + hits[phrase] * source["weight"]
    total = 0
    for keyword in points:
        total += points[keyword]
    return total, points


#the sources with their weights, one big cap for the single texts
def buildSources(request, blueprintSubject, unitTitles, docHeadings):
    return [
        {"texts": [request], "weight": requestWeight, "cap": 1},
        {"texts": [blueprintSubject], "weight": subjectWeight, "cap": 1},
        {"texts": list(unitTitles or []), "weight": listWeight, "cap": listCap},
        {"texts": list(docHeadings or []), "weight": listWeight, "cap": listCap},
    ]


#sort key for profile scores, high score first then id so ties are stable
def scoreOrder(item):
    return (-item[1], item[0])


#sort key for keyword points, the biggest first
def pointOrder(item):
    return (-item[1], item[0])


#the keywords that brought the most points, for the why line
def topKeywords(points, limit=5):
    items = list(points.items())
    items.sort(key=pointOrder)
    found = []
    for item in items[:limit]:
        found.append(item[0])
    return found


#true when an open exam goal is due soon or has no date
def examGoalDue(goals, now):
    for goal in goals or []:
        if goal.get("kind") != "exam":
            continue
        if goal.get("status", "open") != "open":
            continue
        due = goal.get("due_at")
        if due is None:
            return True
        if due >= now - 86400 and due - now <= examDays * 86400:
            return True
    return False


#the exam coach overlay from exam words in the request or subject, or an exam goal
def examOverlay(profiles, request, blueprintSubject, goals, now):
    exam = profiles.get(overlayId)
    if exam is None:
        return None, []
    sources = buildSources(request, blueprintSubject, [], [])
    score, points = scoreProfile(exam, sources)
    why = topKeywords(points, 3)
    if examGoalDue(goals, now):
        why.append("exam goal")
        return overlayId, why
    if score >= exam["detect"]["minScore"]:
        return overlayId, why
    return None, why


#the related ids of a profile, itself and its parent
def family(profiles, profileId):
    found = [profileId]
    profile = profiles.get(profileId)
    if profile is not None and profile["extends"]:
        found.append(profile["extends"])
    return found


#true when one profile extends the other, a child already holds its parent
def related(profiles, first, second):
    if second in family(profiles, first):
        return True
    if first in family(profiles, second):
        return True
    return False


#the ranked subject scores, the overlay and the fallback never compete
def rankScores(profiles, sources, codeLanguage):
    scores = {}
    allPoints = {}
    for profileId in profiles:
        profile = profiles[profileId]
        if profile["kind"] != "subject":
            continue
        score, points = scoreProfile(profile, sources)
        if profileId == "programming" and codeLanguage and codeLanguage not in ("none", "auto"):
            score += codeBonus
            points["code language"] = codeBonus
        scores[profileId] = score
        allPoints[profileId] = points
    ranked = list(scores.items())
    ranked.sort(key=scoreOrder)
    return scores, allPoints, ranked


#the runner up that is not the winner or its parent or child
def runnerUp(profiles, ranked, winner):
    for item in ranked[1:]:
        if item[1] <= 0:
            return None
        if related(profiles, winner, item[0]):
            continue
        return item
    return None


#decide primary, secondary and method from the ranked scores
def decide(profiles, ranked):
    if not ranked or ranked[0][1] <= 0:
        return fallbackId, None, "general", []
    top = ranked[0]
    candidates = []
    for item in ranked[:maxCandidates]:
        if item[1] > 0:
            candidates.append(item[0])
    if top[1] < profiles[top[0]]["detect"]["minScore"]:
        return fallbackId, None, "ambiguous", candidates
    second = runnerUp(profiles, ranked, top[0])
    if second is None:
        return top[0], None, "clear", candidates
    third = runnerUp(profiles, [top] + ranked[ranked.index(second) + 1:], top[0])
    strongSecond = second[1] >= profiles[second[0]]["detect"]["minScore"]
    if third is not None and top[1] < clearFactor * third[1] and strongSecond:
        return fallbackId, None, "ambiguous", candidates
    secondary = None
    if strongSecond and second[1] >= secondaryShare * top[1]:
        secondary = second[0]
    if top[1] >= clearFactor * second[1]:
        return top[0], secondary, "clear", candidates
    return top[0], secondary, "blend", candidates


#apply what the student chose, the override wins over the automatic pick
def applyOverride(pick, override, profiles):
    if not override:
        return pick
    chosen = override.get("profile")
    if chosen and chosen != "auto" and chosen in profiles and profiles[chosen]["kind"] != "overlay":
        pick["primary"] = chosen
        pick["method"] = "student"
        if pick["secondary"] is not None and related(profiles, chosen, pick["secondary"]):
            pick["secondary"] = None
    secondary = override.get("secondary")
    if secondary == "none":
        pick["secondary"] = None
    elif secondary and secondary in profiles and profiles[secondary]["kind"] == "subject":
        pick["secondary"] = secondary
    if pick["secondary"] is not None and related(profiles, pick["primary"], pick["secondary"]):
        pick["secondary"] = None
    exam = override.get("exam")
    if exam is True:
        pick["overlay"] = overlayId
    elif exam is False:
        pick["overlay"] = None
    return pick


#true when the request is a maths one: a maths profile scores on it or it holds a maths word
def mathsRequest(request, profiles=None):
    if profiles is None:
        profiles = loadProfiles()
    sources = [{"texts": [request or ""], "weight": requestWeight, "cap": 1}]
    for profileId in mathsProfiles:
        profile = profiles.get(profileId)
        if profile is not None and scoreProfile(profile, sources)[0] > 0:
            return True
    words = set(tokens(request))
    for word in mathsWordList:
        if stem(word) in words:
            return True
    return False


#pick the profile of a module, deterministic, no model call
def pickProfile(request, blueprintSubject, unitTitles, docHeadings, codeLanguage="", goals=None, override=None,
                now=None, profiles=None, mathsOnly=False):
    if profiles is None:
        profiles = loadProfiles()
    #a maths module only sees the maths profiles and the exam overlay, so no other subject can be picked
    if mathsOnly:
        kept = {}
        for k, v in profiles.items():
            if k in mathsProfiles or v["kind"] == "overlay":
                kept[k] = v
        profiles = kept
    if now is None:
        now = time.time()
    sources = buildSources(request, blueprintSubject, unitTitles, docHeadings)
    scores, allPoints, ranked = rankScores(profiles, sources, codeLanguage)
    primary, secondary, method, candidates = decide(profiles, ranked)
    overlay, examWhy = examOverlay(profiles, request, blueprintSubject, goals, now)
    why = []
    if primary in allPoints:
        why = topKeywords(allPoints[primary])
    pick = {"primary": primary, "secondary": secondary, "overlay": overlay, "method": method, "scores": scores,
            "why": why, "examWhy": examWhy, "candidates": candidates}
    pick = applyOverride(pick, override, profiles)
    #the general fallback is not a maths profile, a maths module falls back to maths itself
    if mathsOnly and pick["primary"] not in mathsProfiles:
        pick["primary"] = mathsProfiles[0]
    return pick


#a lab unit or a unit with code concepts gets programming as its secondary
def unitChoice(pick, unitKind, hasCode):
    choice = copy.deepcopy(pick)
    if choice["primary"] == "programming":
        choice["secondary"] = None
        return choice
    if unitKind == "lab" or hasCode:
        choice["secondary"] = "programming"
    return choice


#the json schema of the one model call, the candidates are an enum
def pickSchema(candidates):
    choices = list(candidates)
    if fallbackId not in choices:
        choices.append(fallbackId)
    return {
        "title": "AssistantPick",
        "type": "object",
        "properties": {"profile": {"type": "string", "enum": choices}},
        "required": ["profile"],
    }


#the messages of the model call, the students text is fenced as data
def pickMessages(profiles, candidates, request, blueprintSubject, unitTitles, docHeadings):
    lines = []
    for profileId in candidates + [fallbackId]:
        profile = profiles.get(profileId)
        if profile is not None:
            lines.append(f"{profileId}: {profile['summary']}")
    material = "Request: " + str(request or "")[:600] + "\nSubject: " + str(blueprintSubject or "")[:120]
    material += "\nUnits: " + "; ".join(list(unitTitles or [])[:10])
    material += "\nHeadings: " + "; ".join(list(docHeadings or [])[:10])
    wrapped, tag = fence(material, "COURSE")
    system = ("Pick the teaching assistant that fits this course best. Reply with its id only, as JSON. "
              "Pick general when none fits clearly.\n" + untrustedRule)
    user = "Assistants:\n" + "\n".join(lines) + "\n\nCourse:\n" + wrapped
    return [ChatMessage("system", system), ChatMessage("user", user)]


#the pick with one small model call when the keywords are ambiguous, general when the call fails
async def pickWithModel(router, request, blueprintSubject, unitTitles, docHeadings, **options):
    pick = pickProfile(request, blueprintSubject, unitTitles, docHeadings, **options)
    if pick["method"] != "ambiguous":
        return pick
    if router is None:
        pick["method"] = "general"
        return pick
    profiles = options.get("profiles") or loadProfiles()
    schema = pickSchema(pick["candidates"])
    messages = pickMessages(profiles, pick["candidates"], request, blueprintSubject, unitTitles, docHeadings)
    try:
        answer = await router.askJson("intake", schema, messages, temperature=0.0, maxTokens=60)
    except AIUnavailable as error:
        log.warning("assistant pick by model failed: %s", error)
        pick["method"] = "general"
        return pick
    chosen = answer.get("profile")
    if chosen not in profiles or (options.get("mathsOnly") and chosen not in mathsProfiles):
        pick["method"] = "general"
        return pick
    pick["primary"] = chosen
    pick["method"] = "model"
    if chosen == fallbackId:
        pick["method"] = "general"
    return applyOverride(pick, options.get("override"), profiles)
