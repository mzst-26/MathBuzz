#routes the generation calls of a module to the maths specialist models its assistants carry, with a log of who did what
import logging
import time

from ..ai.errors import AIUnavailable
from ..mathbuzz import guard
from .load import loadProfiles
from .select import scoreProfile
from .store import choiceForModule
from .store import parseProfile

log = logging.getLogger("learnanything.assistants")
#the most specialists that share a module
maxSpecialists = 3
#the most events kept per module
maxEvents = 300
#the key inside the stored assistant data
logKey = "specialistLog"


#the profiles that carry a specialist model, as a dict from id to profile
def specialistProfiles(profiles=None):
    found = {}
    profiles = profiles if profiles is not None else loadProfiles()
    for profileId in profiles:
        if profiles[profileId].get("model"):
            found[profileId] = profiles[profileId]
    return found


#true when an ollama model is installed, a bare name means latest
def isInstalled(model, installed):
    names = set()
    for name in installed or []:
        names.add(name if ":" in name else name + ":latest")
    return model in names or (model + ":latest") in names


#the roster for the api, every specialist with whether its model is installed
def roster(installed, profiles=None):
    items = []
    found = specialistProfiles(profiles)
    for profileId in sorted(found):
        profile = found[profileId]
        items.append({"id": profileId, "name": profile["name"], "model": profile["model"],
                      "installed": isInstalled(profile["model"], installed)})
    return items


#the profiles that work on a module in order: primary, secondary, then the next best of the scores
#three share a module when every one of them is a specialist, else the old limit of two stays
def team(pick, profiles):
    ordered = [pick["primary"]]
    if pick.get("secondary"):
        ordered.append(pick["secondary"])
    scores = pick.get("scores") or {}
    top = scores.get(pick["primary"], 0)
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    for profileId, score in ranked:
        if profileId in ordered or profileId not in profiles or not profiles[profileId].get("model"):
            continue
        #every specialist whose keywords match the request or the unit titles joins the team
        if score > 0:
            ordered.append(profileId)
    #only the profiles that carry a model can work, the best three by order
    workers = [profileId for profileId in ordered if (profiles.get(profileId) or {}).get("model")]
    return workers[:maxSpecialists]


#the specialists of a module that can work now, each with its profile id, name and installed model
def moduleTeam(db, moduleId, installed, profiles=None):
    profiles = profiles if profiles is not None else loadProfiles()
    pick = choiceForModule(db, moduleId)
    if pick is None:
        return []
    members = []
    for profileId in team(pick, profiles):
        profile = profiles.get(profileId)
        if profile and profile.get("model") and isInstalled(profile["model"], installed):
            members.append({"id": profileId, "name": profile["name"], "model": profile["model"],
                            "modelRoles": profile.get("modelRoles")})
    return members


#the member whose keywords match a title best, the first member when none matches
def bestMember(members, title, profiles=None):
    if not members:
        return None
    profiles = profiles if profiles is not None else loadProfiles()
    sources = [{"texts": [title or ""], "weight": 1, "cap": 1}]
    best = members[0]
    top = 0
    for member in members:
        score, points = scoreProfile(profiles[member["id"]], sources)
        if score > top:
            best = member
            top = score
    return best


#the events of a module, newest last
def readEvents(db, moduleId):
    row = db.one("SELECT profile_json FROM spaces WHERE id = ?", (moduleId,))
    if row is None:
        return None
    stored = parseProfile(row["profile_json"]).get("assistant")
    events = (stored or {}).get(logKey) if isinstance(stored, dict) else None
    if not isinstance(events, list):
        return []
    return events


#add one event to the log of a module in one transaction, the oldest fall away past the cap
def addEvent(db, moduleId, event):
    import json
    with db.tx() as conn:
        row = conn.execute("SELECT profile_json FROM spaces WHERE id = ?", (moduleId,)).fetchone()
        if row is None:
            return None
        profile = parseProfile(row["profile_json"])
        stored = profile.get("assistant")
        if not isinstance(stored, dict):
            stored = {}
        events = stored.get(logKey)
        if not isinstance(events, list):
            events = []
        events.append(event)
        stored[logKey] = events[-maxEvents:]
        profile["assistant"] = stored
        conn.execute("UPDATE spaces SET profile_json = ? WHERE id = ?", (json.dumps(profile), moduleId))
    return event


#a handoff note when the unit outline came from another specialist than the one now writing a section
def handoffNote(events, member, role, unitId):
    if role != "section":
        return ""
    for old in reversed(events):
        if old.get("role") == "outline" and (old.get("target") or {}).get("id") == unitId:
            if old.get("specialist") and old["specialist"] != member["id"] and old.get("outcome") != "failed":
                return f"outline by {old['specialist']} to section by {member['id']}"
            return ""
    return ""


#run one generation call on the specialist of this target, default models when it fails, and log what happened
#call takes the models list (None for the usual route) and returns the result, the target is a dict of id and title
async def runSpecialist(ctx, moduleId, role, target, defaults, call, unitId=None, scoreText=None):
    members = []
    chosen = None
    try:
        members = moduleTeam(ctx.db, moduleId, getattr(ctx.router, "installed", []))
        chosen = bestMember(members, scoreText if scoreText is not None else target.get("title", ""))
    except Exception:
        log.debug("specialist choice failed", exc_info=True)
    if chosen is None:
        return await call(defaults)
    #low memory: the default models do the work, no specialist model is loaded
    if guard.lowMemory():
        return await call(defaults)
    started = time.perf_counter()
    #the tiny models only know some roles, the others go to the default models and the panel still shows the owner
    roles = chosen.get("modelRoles")
    if roles is not None and role not in roles:
        shown = dict(chosen, model=(defaults[0] if defaults else chosen["model"]))
        return await runDefault(ctx, moduleId, shown, role, target, call, defaults, started, "ok",
                                f"default model for {role}", unitId)
    ok, reason = guard.canRunModel()
    if not ok:
        return await runDefault(ctx, moduleId, chosen, role, target, call, defaults, started, "fallback",
                                f"skipped: {reason}", unitId)
    note = ""
    outcome = "ok"
    route = [chosen["model"]]
    try:
        result = await call(route)
    except AIUnavailable as error:
        if getattr(ctx.router, "status", "") == "offline":
            record(ctx, moduleId, chosen, role, target, started, "failed", str(error)[:200], unitId)
            raise
        note = str(error)[:200]
        outcome = "fallback"
        log.info("specialist %s failed for %s, using the default model: %s", chosen["model"], role, error)
        try:
            result = await call(defaults)
        except AIUnavailable as second:
            record(ctx, moduleId, chosen, role, target, started, "failed", str(second)[:200], unitId)
            raise
    record(ctx, moduleId, chosen, role, target, started, outcome, note, unitId)
    return result


#run the default models first, so the event carries the real time they took, a failure is logged and raised again
async def runDefault(ctx, moduleId, member, role, target, call, defaults, started, outcome, note, unitId):
    try:
        result = await call(defaults)
    except Exception as error:
        record(ctx, moduleId, member, role, target, started, "failed", str(error)[:200], unitId)
        raise
    record(ctx, moduleId, member, role, target, started, outcome, note, unitId)
    return result


#write the event, a broken log never breaks a build
def record(ctx, moduleId, member, role, target, started, outcome, note, unitId=None):
    try:
        events = readEvents(ctx.db, moduleId) or []
        event = {"at": time.time(), "specialist": member["id"], "model": member["model"], "role": role,
                 "target": target, "ms": int((time.perf_counter() - started) * 1000), "outcome": outcome,
                 "note": note}
        handoff = handoffNote(events, member, role, unitId or target.get("id") or "")
        if handoff:
            event["handoff"] = handoff
        addEvent(ctx.db, moduleId, event)
    except Exception:
        log.debug("specialist log failed", exc_info=True)


#the specialist that answers a tutor question, None when the module has none installed
def pickFor(ctx, moduleId, text):
    #low memory: no specialist answers the tutor, the default model does
    if guard.lowMemory():
        return None
    try:
        members = moduleTeam(ctx.db, moduleId, getattr(ctx.router, "installed", []))
        return bestMember(members, text)
    except Exception:
        log.debug("specialist choice failed", exc_info=True)
        return None


#the specialists of this module only, in team order with their part, installed or not
def teamRoster(db, moduleId, installed, profiles=None):
    profiles = profiles if profiles is not None else loadProfiles()
    pick = choiceForModule(db, moduleId)
    if pick is None:
        return []
    items = []
    for profileId in team(pick, profiles):
        profile = profiles.get(profileId)
        if not profile or not profile.get("model"):
            continue
        part = "primary" if not items else ("secondary" if len(items) == 1 else "helper")
        items.append({"id": profileId, "name": profile["name"], "model": profile["model"], "role": part,
                      "installed": isInstalled(profile["model"], installed)})
    return items
