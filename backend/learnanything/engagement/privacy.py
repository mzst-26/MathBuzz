#what the learner can do with their own records, export everything, delete all or one kind, keep only recent ones
import json

from ..core.ids import now
from .profile import learnerProfile
from .store import eventPrefix
from .store import eventKinds
from .store import retentionDays


#groups of data a learner can delete, each with the statements that remove it, every one limited to one space
groupStatements = {
    "events": ["DELETE FROM events WHERE space_id=? AND kind LIKE 'engagement.%'"],
    "feedback": ["DELETE FROM feedback WHERE space_id=?", "DELETE FROM tutor_ratings WHERE space_id=?",
                 "DELETE FROM step_events WHERE space_id=? AND kind='check_feedback'"],
    "corrections": ["DELETE FROM profile_corrections WHERE space_id=?"],
    "mastery": ["DELETE FROM mastery WHERE space_id=?", "DELETE FROM misconceptions WHERE space_id=?"],
    "activity": ["DELETE FROM step_events WHERE space_id=? AND kind<>'check_feedback'",
                 "DELETE FROM exercise_attempts WHERE space_id=?"],
}
secondsPerDay = 86400
deleteGroups = list(groupStatements.keys())


#every record of a table for one space as plain rows
def tableRows(db, sql, spaceId):
    return db.all(sql, (spaceId,))


#all learner data of a space as one json friendly dict
def exportLearnerData(db, spaceId):
    events = []
    sql = ("SELECT kind, payload_json, created_at FROM events WHERE space_id=? AND kind LIKE 'engagement.%' "
           "ORDER BY id")
    for row in tableRows(db, sql, spaceId):
        events.append({"kind": row["kind"][len(eventPrefix):], "payload": json.loads(row["payload_json"] or "{}"),
                       "created": row["created_at"]})
    queries = {
        "feedback": "SELECT target_kind, target_id, unit_id, concept_id, verdict, note, created_at FROM feedback "
                    "WHERE space_id=?",
        "corrections": "SELECT concept_id, state, created_at FROM profile_corrections WHERE space_id=?",
        "mastery": "SELECT concept_id, theta, variance, attempts, correct, streak, exposures, due_at, last_seen "
                   "FROM mastery WHERE space_id=?",
        "misconceptions": "SELECT concept_id, description, evidence, status, count, created_at FROM misconceptions "
                          "WHERE space_id=?",
        "stepEvents": "SELECT unit_id, step_id, kind, value, verdict, created_at FROM step_events WHERE space_id=?",
        "exerciseAttempts": "SELECT exercise_id, passed, ran, score, created_at FROM exercise_attempts "
                            "WHERE space_id=?",
        "tutorRatings": "SELECT id, model, rating, reasons_json, note, created_at FROM tutor_ratings WHERE space_id=?",
    }
    data = {"format": "learn-anything.learner-data", "version": 1, "exportedAt": now(), "spaceId": spaceId,
            "retentionDays": retentionDays(db), "events": events}
    for name in queries:
        data[name] = tableRows(db, queries[name], spaceId)
    data["profile"] = learnerProfile(db, spaceId)
    return data


#delete one group, or every group when kind is None, returns how many rows went and None for an unknown kind
def deleteLearnerData(db, spaceId, kind=None):
    groups = deleteGroups
    singleEvent = None
    if kind is not None:
        if kind in eventKinds:
            groups = []
            singleEvent = kind
        elif kind in groupStatements:
            groups = [kind]
        else:
            return None
    removed = 0
    with db.tx() as conn:
        for group in groups:
            for sql in groupStatements[group]:
                removed += conn.execute(sql, (spaceId,)).rowcount
        if singleEvent is not None:
            sql = "DELETE FROM events WHERE space_id=? AND kind=?"
            removed += conn.execute(sql, (spaceId, eventPrefix + singleEvent)).rowcount
    return removed


#drop records older than the retention setting, returns how many went, nothing happens when it is 0
def pruneExpired(db, stamp=None):
    days = retentionDays(db)
    if days <= 0:
        return 0
    if stamp is None:
        stamp = now()
    cutoff = stamp - days * secondsPerDay
    statements = ["DELETE FROM events WHERE kind LIKE 'engagement.%' AND created_at < ?",
                  "DELETE FROM feedback WHERE created_at < ?",
                  "DELETE FROM step_events WHERE created_at < ?",
                  "DELETE FROM exercise_attempts WHERE created_at < ?"]
    removed = 0
    with db.tx() as conn:
        for sql in statements:
            removed += conn.execute(sql, (cutoff,)).rowcount
    return removed
