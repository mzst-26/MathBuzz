#scouts, small agents that each read one shelf of the toolkit and pick what one section needs, they run together
import asyncio
import logging

from ..ai.fence import fence
from ..ai.fence import untrustedRule
from ..ai.providers import ChatMessage
from ..assistants.prompting import moduleProfile
from ..experiences.registry import specShapes
from ..media.library import loadIndex
from ..mathbuzz import guard
from ..research.settings import webAllowed
from .domains import cueText
from .graph import CourseGraph
from .priority import adjust
from .priority import visualDomain
from .shelves import installedManifests
from .shelves import matchesDomain
from .shelves import moduleDomains
from .shelves import shelf

log = logging.getLogger("learnanything.orchestration")
#how many items one scout may pick and which scouts a kind of section calls
picksPerShelf = {"interactive": 1, "diagram": 1, "tool": 1, "practice": 2, "media": 1}
scoutsFor = {
    "teach": ["interactive", "diagram", "practice", "media", "tool"],
    "toolkit": ["diagram", "practice", "interactive"],
    "code": ["diagram", "practice", "tool"],
    "connections": ["practice"],
}
#a scout sees at most this many candidates, so even a tiny model reads a short list
maxCandidates = 7
clearScore = 3.0
clearLead = 1.5
scoutSeconds = 8.0


#true when pictures and sounds can be found, in the saved library or through web lookups
def mediaReady(ctx):
    if webAllowed(ctx.db):
        return True
    return len(loadIndex(ctx.settings)) > 0


#the candidates of a shelf with a score each, the best first
def scored(items, domains, text, recent, mediaOk, toolkit=None):
    out = []
    for item in items:
        if item.get("needs") == "media" and not mediaOk:
            continue
        if not matchesDomain(item, domains):
            continue
        score = 0.0
        for d in domains:
            if d in item.get("domains", []):
                score += 1.5
        for cue in item.get("cues", []):
            if cue.lower() in text:
                score += 2.0
        score += adjust(item["id"], domains, toolkit) if score > 0 else 0.0
        if item["id"] in recent:
            #the same thing twice in a row is dull, a third time is worse
            score -= 4.0 * recent.count(item["id"])
        out.append((score, item))
    out.sort(key=scoreKey, reverse=True)
    return out


def scoreKey(pair):
    return pair[0]


#one scout, rules first, a tiny model only when the rules are not clear
async def scout(ctx, shelfName, items, domains, text, recent, section, toolkit=None):
    mediaOk = mediaReady(ctx)
    ranked = scored(items, domains, text, recent, mediaOk, toolkit)
    if not ranked:
        return []
    most = picksPerShelf[shelfName]
    top = ranked[0][0]
    lead = top
    if len(ranked) > 1:
        lead = top - ranked[1][0]
    #a shelf with no cue hit at all offers nothing, except practice which every section needs
    seeWhat = shelfName == "practice" or (shelfName == "interactive" and visualDomain(domains, toolkit))
    if top < 1.5 and not seeWhat:
        return []
    if top >= clearScore and lead >= clearLead:
        return [{"id": ranked[0][1]["id"], "why": ranked[0][1]["use"], "by": "rules", "shelf": shelfName}]
    offered = ranked[:maxCandidates]
    picks = await askScout(ctx, shelfName, offered, most, section)
    if picks is None:
        #no model, the best by rules
        picks = [{"id": offered[0][1]["id"], "why": offered[0][1]["use"], "by": "rules-fallback"}]
    for p in picks:
        p["shelf"] = shelfName
    return picks


#the tiny model call, a short list in, at most two ids out
async def askScout(ctx, shelfName, offered, most, section):
    #low memory: the rules pick instead, so no second model is loaded
    if guard.lowMemory():
        return None
    ids = []
    lines = []
    for score, item in offered:
        ids.append(item["id"])
        lines.append(f"{item['id']}: {item['name']}, {item['use']}")
    schema = {"title": "ScoutPick", "type": "object", "properties": {
        "picks": {"type": "array", "maxItems": most, "items": {"type": "object", "properties": {
            "id": {"type": "string", "enum": ids + ["none"]}, "why": {"type": "string", "maxLength": 90}},
            "required": ["id", "why"]}}}, "required": ["picks"]}
    wrapped, tag = fence(section[:700], "SECTION")
    system = (f"You pick the {shelfName} items that help a learner most in this one part of a lesson. Pick at most "
              f"{most}, or none. Prefer what the learner can do over what they only read.\n" + untrustedRule
              + "\nItems:\n" + "\n".join(lines))
    messages = [ChatMessage("system", system), ChatMessage("user", wrapped)]
    try:
        reply = await asyncio.wait_for(ctx.router.askJson("intake", schema, messages, temperature=0.0, maxTokens=160),
                                       scoutSeconds)
    except Exception:
        log.info("scout %s fell back to rules", shelfName)
        return None
    picks = []
    for p in reply.get("picks", []):
        if p["id"] != "none" and p["id"] in ids:
            picks.append({"id": p["id"], "why": p["why"], "by": "model"})
    return picks[:most]


#the text a section is matched on
def sectionText(module, outline, s, concepts):
    names = []
    for c in concepts:
        names.append(c["name"])
    planned = []
    for x in s.get("steps") or []:
        planned.append(str(x))
    return cueText(s.get("heading"), s.get("focus"), s.get("lead"), s.get("visual_hint"), " ".join(names),
                   " ".join(planned))


#the first and avoid lists of the assistant of the module, empty when there is none
def moduleToolkit(ctx, module):
    try:
        profile = moduleProfile(ctx.db, module["id"])
    except Exception:
        return {}
    if not profile:
        return {}
    return profile.get("toolkit") or {}


#the brief of one section, 2 to 5 scouts run together and the course graph tells them what is done and left
async def makeBrief(ctx, unit, module, outline, s, concepts):
    names = scoutsFor.get(s["kind"], ["practice"])
    installed = installedManifests(ctx)
    domains = moduleDomains(module)
    text = sectionText(module, outline, s, concepts)
    toolkit = moduleToolkit(ctx, module)
    graph = CourseGraph(ctx.db, unit["space_id"])
    recent = graph.recentAssets(unit["id"])
    jobs = []
    for name in names:
        items = shelf(name, installed)
        if items:
            jobs.append(scout(ctx, name, items, domains, text, recent, text, toolkit))
    results = await asyncio.gather(*jobs, return_exceptions=True)
    picks = []
    for r in results:
        if isinstance(r, list):
            picks.extend(r)
    return {"picks": picks, "digest": graph.digest(unit["id"], s["id"]), "domains": domains}


#the picks as lines for the section prompt, widgets also carry the shape of their settings
def briefText(brief):
    if not brief or not brief["picks"]:
        return ""
    lines = ["Design brief for this section, picked from the course toolkit. Use these (leave one out only if it "
             "does not fit the content), and nothing else interactive. Show it, play it or let the learner move it "
             "before you tabulate it: a sound, an instrument, an organ, a shape or a drawing beats a table. "
             "The ask and the settings of an interactive block must name the same things, the same chords, notes "
             "and numbers:"]
    for p in brief["picks"]:
        line = f"- {p['shelf']}: {p['id']}, {p['why']}"
        if p["shelf"] == "interactive" and p["id"] in specShapes:
            line += f". Block: type experience, experience {{kind: {p['id']}, spec: {specShapes[p['id']]}, ask: one "
            line += "line telling the learner what to try}"
        if p["shelf"] == "interactive" and p["id"] == "play-back":
            line += (". Use it for a practice step instead of explain-it-back: put the exact notes or chords in "
                     "expected, in order, and name the same ones in the ask")
        if p["shelf"] == "interactive" and p["id"] == "show-work":
            line += (". Use it for a practice step instead of explain-it-back: say what to draw or show in brief and "
                     "give three criteria a good piece meets")
        if p["shelf"] == "diagram":
            line += ". Use it as the section panel or a visual block"
        if p["shelf"] == "media" and p["id"] == "scene":
            line += ". Set `picture` on the one step it suits best"
        lines.append(line)
    if brief["digest"]:
        lines.append(brief["digest"])
    return "\n".join(lines)


#the ids a written section really used, to record on the graph
def usedAssets(draft):
    used = []
    panel = draft.get("panel")
    if isinstance(panel, dict) and panel.get("kind") and panel["kind"] != "none":
        used.append(panel["kind"])
    for step in draft.get("steps") or []:
        if step.get("picture"):
            used.append("scene")
        for b in step.get("blocks") or []:
            t = b.get("type")
            if t == "experience" and isinstance(b.get("experience"), dict):
                used.append(b["experience"].get("kind", "experience"))
            elif t == "visual" and isinstance(b.get("visual"), dict):
                used.append(b["visual"].get("kind", "visual"))
            elif t == "exercise":
                used.append("exercise-code")
            elif t == "check":
                used.append("check-" + str((b.get("check_type") or "mcq")))
            elif t == "worked":
                used.append("worked-example")
    seen = []
    for u in used:
        if u not in seen:
            seen.append(u)
    return seen


#briefs are made ahead for the next section while the big model writes this one
class Orchestra:

    def __init__(self, ctx):
        self.ctx = ctx
        self.tasks = {}

    def key(self, unit, s):
        return unit["space_id"] + ":" + s["id"]

    #start the scouts of a section without waiting
    def prefetch(self, unit, module, outline, s, concepts):
        k = self.key(unit, s)
        if k not in self.tasks and len(self.tasks) < 40:
            self.tasks[k] = asyncio.ensure_future(makeBrief(self.ctx, unit, module, outline, s, concepts))

    #the brief of a section, ready if it was fetched ahead
    async def brief(self, unit, module, outline, s, concepts):
        self.prefetch(unit, module, outline, s, concepts)
        k = self.key(unit, s)
        task = self.tasks.pop(k)
        try:
            return await task
        except Exception:
            log.warning("brief failed for %s", s.get("id"), exc_info=True)
            return None


def orchestraOf(ctx):
    found = getattr(ctx, "orchestra", None)
    if found is None:
        found = Orchestra(ctx)
        ctx.orchestra = found
    return found
