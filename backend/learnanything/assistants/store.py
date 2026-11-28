#reads and writes the assistant choice of a module, kept under the assistant key of spaces.profile_json
import json
import time

from .load import loadProfiles
from .select import applyOverride
from .select import pickProfile
from .select import pickWithModel

#the key inside profile_json, nothing else of profile_json is touched
storeKey = "assistant"
#the most document headings read for the pick
maxHeadings = 60


#parse profile_json, a broken value counts as empty
def parseProfile(text):
    try:
        value = json.loads(text or "{}")
    except (TypeError, ValueError):
        return {}
    if not isinstance(value, dict):
        return {}
    return value


#the space row of a module and its parsed profile, None when there is no such space
def moduleRow(db, moduleId):
    row = db.one("SELECT * FROM spaces WHERE id = ?", (moduleId,))
    if row is None:
        return None, None
    return row, parseProfile(row["profile_json"])


#the stored assistant data of a module, empty when nothing was stored
def readAssistant(db, moduleId):
    row, profile = moduleRow(db, moduleId)
    if row is None:
        return None
    stored = profile.get(storeKey)
    if not isinstance(stored, dict):
        return {}
    return stored


#change one part of the stored assistant data in one transaction so other keys are never lost
def updateAssistant(db, moduleId, part, value):
    with db.tx() as conn:
        cursor = conn.execute("SELECT profile_json FROM spaces WHERE id = ?", (moduleId,))
        row = cursor.fetchone()
        if row is None:
            print(f"Module not found {moduleId}")
            return None
        profile = parseProfile(row["profile_json"])
        stored = profile.get(storeKey)
        if not isinstance(stored, dict):
            stored = {}
        stored[part] = value
        stored["updated_at"] = time.time()
        profile[storeKey] = stored
        conn.execute("UPDATE spaces SET profile_json = ? WHERE id = ?", (json.dumps(profile), moduleId))
    return stored


#merge a change from the student into the stored override, auto or none clears that part
def writeOverride(db, moduleId, change):
    stored = readAssistant(db, moduleId)
    if stored is None:
        return None
    override = dict(stored.get("override") or {})
    for key in ("profile", "secondary", "exam"):
        if key not in change:
            continue
        #none or auto means the automatic choice, so the key is removed
        if change[key] is None or change[key] == "auto":
            override.pop(key, None)
        else:
            override[key] = change[key]
    return updateAssistant(db, moduleId, "override", override)


#everything the pick reads from a module, request, subject, units, headings, code language and goals
def moduleInputs(db, moduleId):
    row, profile = moduleRow(db, moduleId)
    if row is None:
        return None
    units = []
    for unit in db.all("SELECT title FROM units WHERE space_id = ? ORDER BY position", (moduleId,)):
        units.append(unit["title"])
    headings = []
    sql = ("SELECT DISTINCT c.heading AS heading FROM chunks c JOIN documents d ON d.id = c.document_id "
           "WHERE d.space_id = ? AND c.heading != '' LIMIT ?")
    for chunk in db.all(sql, (moduleId, maxHeadings)):
        headings.append(chunk["heading"])
    goals = db.all("SELECT kind, due_at, status FROM goals WHERE space_id = ?", (moduleId,))
    prefs = profile.get("prefs")
    if not isinstance(prefs, dict):
        prefs = {}
    request = profile.get("request") or row["goal"] or row["title"]
    return {"request": request, "subject": str(profile.get("subject") or ""), "units": units,
            "headings": headings, "codeLanguage": str(prefs.get("code_language") or ""), "goals": goals,
            "mathsOnly": str(prefs.get("subject") or "").lower() == "maths"}


#the assistant choice of a module, the stored override wins, a stored model pick settles an ambiguous one
def choiceForModule(db, moduleId, now=None):
    inputs = moduleInputs(db, moduleId)
    if inputs is None:
        return None
    stored = readAssistant(db, moduleId) or {}
    pick = pickProfile(inputs["request"], inputs["subject"], inputs["units"], inputs["headings"],
                       codeLanguage=inputs["codeLanguage"], goals=inputs["goals"], now=now,
                       mathsOnly=inputs["mathsOnly"])
    auto = stored.get("auto")
    if pick["method"] == "ambiguous" and isinstance(auto, dict) and auto.get("primary"):
        pick["primary"] = auto["primary"]
        pick["method"] = auto.get("method", "model")
    override = stored.get("override") or {}
    return applyOverride(pick, override, loadProfiles())


#run at blueprint time, settles an ambiguous pick with one small model call and stores it
async def settleAtBlueprint(router, db, moduleId):
    inputs = moduleInputs(db, moduleId)
    if inputs is None:
        return None
    pick = await pickWithModel(router, inputs["request"], inputs["subject"], inputs["units"], inputs["headings"],
                               codeLanguage=inputs["codeLanguage"], goals=inputs["goals"],
                               mathsOnly=inputs["mathsOnly"])
    auto = {"primary": pick["primary"], "secondary": pick["secondary"], "method": pick["method"]}
    updateAssistant(db, moduleId, "auto", auto)
    return choiceForModule(db, moduleId)
