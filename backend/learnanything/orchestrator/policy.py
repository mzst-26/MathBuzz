#what the student should do next, misconceptions first, then a probe, a review or the next concept
import json
import random
import time

from ..learning import graph
from ..learning.mastery import sigmoid
from .learner import dueReviews

#about three of ten steps are spaced reviews
reviewShare = 0.3
probeWindowS = 86400


#true when the prerequisite was probed for this concept in the last day
def probedRecently(db, prereqId, forId, withinS=probeWindowS):
    sql = "SELECT payload_json FROM events WHERE kind='probe' AND created_at > ?"
    for row in db.all(sql, (time.time() - withinS,)):
        payload = json.loads(row["payload_json"])
        if payload.get("prereq") == prereqId and payload.get("for") == forId:
            return True
    return False


#a misconception that blocks progress is fixed first
def remediateStep(db, byId, spaceId):
    sql = ("SELECT m.id, m.description, m.concept_id FROM misconceptions m JOIN concepts c ON c.id=m.concept_id "
           "WHERE m.space_id=? AND m.status='active' AND c.status='active' ORDER BY m.count DESC, "
           "m.created_at LIMIT 1")
    found = db.one(sql, (spaceId,))
    if not found or found["concept_id"] not in byId:
        return None
    concept = byId[found["concept_id"]]
    return {"kind": "remediate", "concept": concept.public(), "misconception": found["description"],
            "reason": f"Let's fix a misunderstanding about {concept.name} first."}


#repeated struggle with a mastered prerequisite means the prerequisite is probed, maybe the map is wrong
def probeStep(db, states, byId, mastered):
    for state in states:
        if state.state != "struggling" or state.attempts < 3:
            continue
        for prereq in state.prereqs:
            if prereq in mastered and not probedRecently(db, prereq, state.id):
                return {"kind": "probe", "concept": byId[prereq].public(), "for": state.public(),
                        "reason": f"You're finding {state.name} hard. A quick check on {byId[prereq].name} will "
                                  f"show whether a foundation needs a refresh."}
    return None


#the step for the best concept at the frontier of what the student can learn
def frontierStep(states, byId, mastered):
    candidates = []
    for state in states:
        candidates.append(graph.Candidate(state.id, state.state, sigmoid(state.theta - 0.0), state.importance,
                                          state.position, state.prereqs))
    front = graph.frontier(candidates, mastered)
    if not front:
        return None
    concept = byId[front[0].id]
    if concept.attempts == 0 and concept.exposures == 0:
        if concept.prereqs:
            reason = f"{concept.name}. Everything it builds on is in place."
        else:
            reason = f"{concept.name}, a good place to start."
        return {"kind": "learn", "concept": concept.public(), "reason": reason}
    if concept.attempts == 0:
        reason = f"{concept.name}. Check you've got it with a few questions."
    else:
        reason = f"{concept.name}. You're at {concept.pMastery:.0%}; a few more right answers will lock it in."
    return {"kind": "practise", "concept": concept.public(), "reason": reason}


#choose the next step for a space, the rng is only for the review share and tests pass their own
def nextStep(db, learner, spaceId, rng=None):
    if rng is None:
        rng = random.Random()
    states = learner.states(spaceId)
    if not states:
        return {"kind": "empty", "reason": "Tell me what you want to learn, or add some material."}
    byId = {}
    mastered = set()
    for state in states:
        byId[state.id] = state
        if state.state == "mastered":
            mastered.add(state.id)
    step = remediateStep(db, byId, spaceId)
    if step:
        return step
    step = probeStep(db, states, byId, mastered)
    if step:
        return step
    #due reviews are mixed in, always when many are due
    due = dueReviews(states)
    if due and (len(due) >= 3 or rng.random() < reviewShare):
        return {"kind": "review", "concept": due[0].public(), "due_count": len(due),
                "reason": f"Time to recall {due[0].name} — spaced review keeps it from fading."}
    step = frontierStep(states, byId, mastered)
    if step:
        return step
    if due:
        return {"kind": "review", "concept": due[0].public(), "due_count": len(due),
                "reason": f"Everything is mastered. Review {due[0].name} to keep it."}
    return {"kind": "done", "reason": "You've mastered every concept on your map. Add a new goal or material."}
