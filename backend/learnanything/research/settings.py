#the learner setting for web research, off until the learner switches it on
import json

metaKey = "research.settings"


#the settings, web research is off by default
def loadResearchSettings(db):
    raw = db.getMeta(metaKey)
    data = {}
    if raw:
        try:
            data = json.loads(raw)
        except ValueError:
            data = {}
    return {"webEnabled": data.get("webEnabled") is True}


#change the settings, only known keys are kept
def saveResearchSettings(db, changes):
    current = loadResearchSettings(db)
    if isinstance(changes.get("webEnabled"), bool):
        current["webEnabled"] = changes["webEnabled"]
    db.setMeta(metaKey, json.dumps(current))
    return current


#true when the learner allowed web research
def webAllowed(db):
    return loadResearchSettings(db)["webEnabled"]
