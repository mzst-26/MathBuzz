#writes of the engagement area, events, feedback, profile corrections and the retention setting
import json

from ..core.ids import newId
from ..core.ids import now

eventKinds = ["question", "selection", "feedback", "exercise", "completion", "revision", "struggle", "view", "study",
              "experience"]
eventPrefix = "engagement."
targetKinds = ["section", "step", "visual", "tutor", "exercise", "video", "answer"]
correctionStates = ["understood", "struggling", "gap"]
retentionChoices = [0, 30, 90, 180, 365]
retentionKey = "retentionDays"
maxText = 300


#a short clean text
def cleanText(value, limit=maxText):
    if not isinstance(value, str):
        return ""
    text = " ".join(value.split())
    return text[:limit]


#keep only plain small values of a payload so an event can never hold a huge blob
def cleanPayload(payload):
    clean = {}
    if not isinstance(payload, dict):
        return clean
    for key in payload:
        value = payload[key]
        if isinstance(value, str):
            clean[str(key)[:40]] = cleanText(value)
        elif isinstance(value, bool) or isinstance(value, int) or isinstance(value, float):
            clean[str(key)[:40]] = value
    return clean


#save one learning event, returns False for an unknown kind
def record(db, spaceId, kind, payload):
    if kind not in eventKinds:
        return False
    db.logEvent(spaceId, eventPrefix + kind, cleanPayload(payload))
    return True


#the feedback on one output, a second verdict on the same target replaces the first
def saveFeedback(db, spaceId, target, verdict, note=""):
    if not isinstance(target, dict) or target.get("kind") not in targetKinds:
        return None
    if verdict not in ("up", "down"):
        return None
    targetId = cleanText(str(target.get("id") or ""), 120)
    if targetId == "":
        return None
    unitId = cleanText(str(target.get("unitId") or ""), 120)
    conceptId = cleanText(str(target.get("conceptId") or ""), 120)
    clean = cleanText(note)
    sql = ("INSERT INTO feedback(id, space_id, target_kind, target_id, unit_id, concept_id, verdict, note, created_at) "
           "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(space_id, target_kind, target_id) DO UPDATE SET "
           "verdict=excluded.verdict, note=excluded.note, unit_id=excluded.unit_id, concept_id=excluded.concept_id, "
           "created_at=excluded.created_at")
    stamp = now()
    db.execute(sql, (newId(), spaceId, target["kind"], targetId, unitId, conceptId, verdict, clean, stamp))
    record(db, spaceId, "feedback", {"target": target["kind"], "id": targetId, "unitId": unitId, "verdict": verdict})
    return {"kind": target["kind"], "id": targetId, "unitId": unitId, "verdict": verdict, "note": clean,
            "created": stamp}


#the feedback the learner gave on one target or None
def feedbackFor(db, spaceId, kind, targetId):
    sql = "SELECT * FROM feedback WHERE space_id=? AND target_kind=? AND target_id=?"
    return db.one(sql, (spaceId, kind, targetId))


#set what the learner says about a concept, state clear removes the correction
def correctProfile(db, spaceId, conceptId, state):
    found = db.one("SELECT id FROM concepts WHERE id=? AND space_id=?", (conceptId, spaceId))
    if found is None:
        return None
    if state == "clear":
        db.execute("DELETE FROM profile_corrections WHERE space_id=? AND concept_id=?", (spaceId, conceptId))
        return {"conceptId": conceptId, "state": "clear"}
    if state not in correctionStates:
        return None
    sql = ("INSERT INTO profile_corrections(id, space_id, concept_id, state, created_at) VALUES (?,?,?,?,?) "
           "ON CONFLICT(space_id, concept_id) DO UPDATE SET state=excluded.state, created_at=excluded.created_at")
    db.execute(sql, (newId(), spaceId, conceptId, state, now()))
    return {"conceptId": conceptId, "state": state}


#every correction of a space as concept id and state
def corrections(db, spaceId):
    found = {}
    for row in db.all("SELECT concept_id, state FROM profile_corrections WHERE space_id=?", (spaceId,)):
        found[row["concept_id"]] = row["state"]
    return found


#how many days records are kept, 0 means until the learner deletes them
def retentionDays(db):
    row = db.one("SELECT value FROM engagement_settings WHERE key=?", (retentionKey,))
    if row is None:
        return 0
    try:
        return int(row["value"])
    except ValueError:
        return 0


#change the retention, only the listed choices are allowed
def setRetentionDays(db, days):
    if days not in retentionChoices or isinstance(days, bool):
        return None
    sql = ("INSERT INTO engagement_settings(key, value) VALUES (?,?) "
           "ON CONFLICT(key) DO UPDATE SET value=excluded.value")
    db.execute(sql, (retentionKey, str(days)))
    return days


#the engagement events of a space, newest first
def eventRows(db, spaceId, kind=None, limit=500):
    if kind is None:
        sql = ("SELECT * FROM events WHERE space_id=? AND kind LIKE 'engagement.%' "
               "ORDER BY created_at DESC, id DESC LIMIT ?")
        rows = db.all(sql, (spaceId, limit))
    else:
        sql = "SELECT * FROM events WHERE space_id=? AND kind=? ORDER BY created_at DESC, id DESC LIMIT ?"
        rows = db.all(sql, (spaceId, eventPrefix + kind, limit))
    found = []
    for row in rows:
        payload = json.loads(row["payload_json"] or "{}")
        found.append({"id": row["id"], "kind": row["kind"][len(eventPrefix):], "payload": payload,
                      "t": row["created_at"]})
    return found
