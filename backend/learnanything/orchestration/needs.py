#the needs scout, what would make this course better that is not installed yet, one list for one Install all button
from .domains import cueText
from .domains import domainsOf

maxTools = 4
pictureWords = ["picture", "image", "photo", "diagram", "anatomy", "map", "painting", "drawing", "scan", "slides"]
voiceDomains = ["language", "music"]
voiceFirst = "voice:phonon"
voiceRich = "voice:kokoro"
visionFirst = "model:moondream"


#the manifest subject names that stand for each domain
domainSubjects = {"coding": ["computer science"], "science": ["biology", "chemistry", "physics"], "maths": ["maths"],
                  "music": ["music"], "art": ["art"], "humanities": ["history"], "business": ["business"],
                  "language": ["languages"], "health": ["medicine", "biology"]}


#how well a tool component fits a request, by its manifest subjects and keywords
def toolScore(component, text, domains):
    manifest = component.get("manifest") or {}
    score = 0.0
    for kw in manifest.get("keywords", []):
        if kw.lower() in text:
            score += 2.0
    subjects = []
    for sub in manifest.get("subjects", []):
        subjects.append(sub.lower())
    for d in domains:
        for name in domainSubjects.get(d, []):
            if name in subjects:
                score += 1.5
    return score


#the line a learner reads for one suggestion
def reason(kind, name, why):
    return {"kind": kind, "name": name, "why": why}


#the components that would help and are not installed, from the install listing and the request
def suggest(components, request, hint=""):
    text = cueText(request, hint)
    domains = domainsOf(text)
    byId = {}
    installed = {}
    for c in components:
        byId[c["id"]] = c
        installed[c["id"]] = bool(c.get("installed"))
    wanted = []
    #tools that match the subject, the strongest few
    scored = []
    for c in components:
        if c["kind"] != "tool":
            continue
        s = toolScore(c, text, domains)
        if s >= 2.0:
            scored.append((s, c))
    scored.sort(key=pairKey, reverse=True)
    for s, c in scored[:maxTools]:
        wanted.append((c["id"], "Makes " + c["summary"][:70]))
    #a model that can look at pictures when the course is about things seen
    wantsPictures = False
    for w in pictureWords:
        if w in text:
            wantsPictures = True
    for d in domains:
        if d in ("art", "science", "health"):
            wantsPictures = True
    if wantsPictures and visionFirst in byId:
        wanted.append((visionFirst, "Checks the pictures in your course make sense"))
    #a voice for reading aloud, a richer one for languages and music
    haveVoice = False
    for cid in installed:
        if cid.startswith("voice:") and installed[cid]:
            haveVoice = True
    if not haveVoice and voiceFirst in byId:
        wanted.append((voiceFirst, "Reads lessons aloud"))
    for d in domains:
        if d in voiceDomains and voiceRich in byId and not installed.get(voiceRich):
            wanted.append((voiceRich, "A more natural voice for " + d))
    #the runtime every model needs
    if "runtime:ollama" in byId and not installed["runtime:ollama"]:
        wanted.insert(0, ("runtime:ollama", "Runs the AI models on this computer"))
    out = []
    seen = []
    size = 0
    for cid, why in wanted:
        if cid in seen or installed.get(cid):
            continue
        seen.append(cid)
        c = byId[cid]
        size += c.get("sizeMb", 0)
        out.append({"id": cid, "name": c["name"], "kind": c["kind"], "why": why, "sizeMb": c.get("sizeMb", 0)})
    return {"domains": domains, "items": out, "sizeMb": size}


def pairKey(pair):
    return pair[0]
