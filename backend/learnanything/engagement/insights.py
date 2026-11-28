#actions that follow from the profile, what to revise, what to teach next, what keeps going wrong, and the timeline
from .profile import learnerProfile
from .store import eventRows
from .study import sessionLine
from .study import sessionOf

nextCap = 5
timelineCap = 100


#the prerequisite concept ids of every concept of a space
def prereqMap(db, spaceId):
    found = {}
    for row in db.all("SELECT src, dst FROM concept_edges WHERE space_id=? AND kind='prereq'", (spaceId,)):
        found.setdefault(row["dst"], []).append(row["src"])
    return found


#an insight line
def insight(conceptId, name, reason, evidence, action):
    return {"conceptId": conceptId, "name": name, "reason": reason, "evidence": evidence, "action": action}


#what to revise next, concepts that are due or hard, then prerequisites that block a concept not yet met
def reviseNext(profile, prereqs):
    found = []
    seen = {}
    for item in profile["revisionDue"]:
        found.append(insight(item["conceptId"], item["name"], item["why"], "demonstrated", "revise"))
        seen[item["conceptId"]] = True
    names = {}
    shaky = {}
    for item in profile["struggling"]:
        names[item["conceptId"]] = item["name"]
        shaky[item["conceptId"]] = True
        if item["conceptId"] not in seen:
            found.append(insight(item["conceptId"], item["name"], item["why"], item["evidence"], "revise"))
            seen[item["conceptId"]] = True
    for gap in profile["gaps"]:
        for pre in prereqs.get(gap["conceptId"], []):
            if pre in shaky and pre not in seen:
                reason = f"it is a prerequisite of {gap['name']}"
                found.append(insight(pre, names[pre], reason, "demonstrated", "revise"))
                seen[pre] = True
    return found[:nextCap]


#what to teach next, concepts not yet met whose prerequisites are understood
def teachNext(profile, prereqs):
    understood = {}
    for item in profile["understood"]:
        understood[item["conceptId"]] = True
    found = []
    for gap in profile["gaps"]:
        needed = prereqs.get(gap["conceptId"], [])
        ready = True
        for pre in needed:
            if pre not in understood:
                ready = False
        if not ready:
            continue
        if needed:
            reason = "you understand what it builds on"
        else:
            reason = "it has no prerequisites and has not been started"
        found.append(insight(gap["conceptId"], gap["name"], reason, gap["evidence"], "teach"))
    return found[:nextCap]


#failed attempts counted per coding exercise
def failedExercises(db, spaceId):
    sql = ("SELECT e.id, e.title, COUNT(*) AS n FROM exercise_attempts a JOIN exercises e ON e.id=a.exercise_id "
           "WHERE a.space_id=? AND a.passed=0 GROUP BY e.id HAVING COUNT(*) >= 3 ORDER BY n DESC")
    return db.all(sql, (spaceId,))


#units whose explanations got thumbs down at least twice
def unitsMarkedDown(db, spaceId):
    sql = ("SELECT f.unit_id, u.title, COUNT(*) AS n FROM feedback f JOIN units u ON u.id=f.unit_id "
           "WHERE f.space_id=? AND f.verdict='down' GROUP BY f.unit_id HAVING COUNT(*) >= 2 ORDER BY n DESC")
    return db.all(sql, (spaceId,))


#things that keep going wrong
def repeatedDifficulties(db, spaceId, profile):
    found = []
    for item in profile["struggling"]:
        found.append(insight(item["conceptId"], item["name"], item["why"], item["evidence"], "explain differently"))
    for item in profile["misconceptions"]:
        if item["count"] >= 2:
            reason = f"seen {item['count']} times: {item['description']}"
            found.append(insight(item["conceptId"], item["name"] or item["description"], reason, "demonstrated",
                                 "correct the misconception"))
    for row in failedExercises(db, spaceId):
        reason = f"{row['n']} attempts did not pass"
        found.append(insight("", row["title"], reason, "demonstrated", "give a smaller exercise"))
    for row in unitsMarkedDown(db, spaceId):
        found.append(insight("", row["title"], f"{row['n']} thumbs down on its content", "demonstrated", "rewrite it"))
    return found[:10]


#the insights of a space, each with the reason it is shown
def insights(db, spaceId):
    profile = learnerProfile(db, spaceId)
    prereqs = prereqMap(db, spaceId)
    result = {"reviseNext": reviseNext(profile, prereqs), "teachNext": teachNext(profile, prereqs),
              "repeatedDifficulties": repeatedDifficulties(db, spaceId, profile),
              "recommendation": profile["recommendation"]}
    result["empty"] = not (result["reviseNext"] or result["teachNext"] or result["repeatedDifficulties"])
    return result


#one line of text of an engagement event
def eventText(event):
    payload = event["payload"]
    kind = event["kind"]
    #a study session reads as a sentence
    if kind == "study":
        return "study: " + sessionLine(sessionOf(event))
    detail = str(payload.get("text") or payload.get("id") or payload.get("verdict") or "")
    return f"{kind}: {detail}".strip().rstrip(":")


#a time sort key
def timeKey(item):
    return item["t"]


#the newest things the learner did in one list, from events, feedback, exercises and step signals
def timeline(db, spaceId, limit=timelineCap):
    found = []
    for event in eventRows(db, spaceId, limit=limit):
        found.append({"t": event["t"], "kind": event["kind"], "text": eventText(event)})
    sql = "SELECT target_kind, verdict, created_at FROM feedback WHERE space_id=? ORDER BY created_at DESC LIMIT ?"
    for row in db.all(sql, (spaceId, limit)):
        thumb = "thumbs up" if row["verdict"] == "up" else "thumbs down"
        found.append({"t": row["created_at"], "kind": "feedback", "text": f"{thumb} on a {row['target_kind']}"})
    sql = ("SELECT e.title, a.passed, a.created_at FROM exercise_attempts a JOIN exercises e ON e.id=a.exercise_id "
           "WHERE a.space_id=? ORDER BY a.created_at DESC LIMIT ?")
    for row in db.all(sql, (spaceId, limit)):
        result = "passed" if row["passed"] else "did not pass"
        found.append({"t": row["created_at"], "kind": "exercise", "text": f"{row['title']} {result}"})
    sql = "SELECT kind, value, created_at FROM step_events WHERE space_id=? ORDER BY created_at DESC LIMIT ?"
    for row in db.all(sql, (spaceId, limit)):
        if row["kind"] == "rating":
            found.append({"t": row["created_at"], "kind": "rating", "text": f"rated a step: {row['value']}"})
    found.sort(key=timeKey, reverse=True)
    return found[:limit]
