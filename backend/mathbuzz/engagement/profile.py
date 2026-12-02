#the learner profile, built only from records already stored, every item says demonstrated or assumed
from ..core.ids import now
from .store import corrections
from .store import eventRows
from .study import studySummary

listCap = 30
gapCap = 20
minAttempts = 2
strongRate = 0.8
weakRate = 0.5
secondsPerDay = 86400


#one concept item of the profile
def conceptItem(row, evidence, why, corrected=False):
    return {"conceptId": row["id"], "name": row["name"], "evidence": evidence, "corrected": corrected, "why": why}


#every active concept with its mastery numbers, missing mastery counts as zero
def conceptRows(db, spaceId):
    sql = ("SELECT c.id, c.name, c.position, c.importance, m.attempts, m.correct, m.exposures, m.card_json, "
           "m.due_at, m.last_seen FROM concepts c LEFT JOIN mastery m ON m.concept_id=c.id "
           "WHERE c.space_id=? AND c.status='active' ORDER BY c.position, c.name")
    found = []
    for row in db.all(sql, (spaceId,)):
        for key in ("attempts", "correct", "exposures"):
            if row[key] is None:
                row[key] = 0
        found.append(row)
    return found


#thumbs per concept from the feedback table and from the ratings of tutor answers
def feedbackSignals(db, spaceId):
    found = {}
    rows = db.all("SELECT concept_id, verdict FROM feedback WHERE space_id=? AND concept_id<>''", (spaceId,))
    for row in rows:
        entry = found.setdefault(row["concept_id"], {"up": 0, "down": 0})
        entry[row["verdict"]] += 1
    sql = ("SELECT m.concept_id AS concept_id, r.rating AS rating FROM tutor_ratings r "
           "JOIN messages m ON m.id=r.id WHERE r.space_id=? AND m.concept_id IS NOT NULL AND m.concept_id<>''")
    for row in db.all(sql, (spaceId,)):
        entry = found.setdefault(row["concept_id"], {"up": 0, "down": 0})
        if row["rating"] > 0:
            entry["up"] += 1
        else:
            entry["down"] += 1
    return found


#the active misconceptions grouped by concept
def activeMisconceptions(db, spaceId):
    sql = ("SELECT x.id, x.concept_id, x.description, x.evidence, x.count FROM misconceptions x "
           "WHERE x.space_id=? AND x.status='active' ORDER BY x.count DESC, x.created_at")
    return db.all(sql, (spaceId,))


#the state a concept shows from its records alone, a tuple of state, evidence and the reason
def judge(row, signal, hasMisconception):
    attempts = row["attempts"]
    rate = 0.0
    if attempts > 0:
        rate = row["correct"] / attempts
    if attempts >= minAttempts and rate < weakRate:
        return "struggling", "demonstrated", f"{row['correct']} of {attempts} answers correct"
    if row["card_json"] is not None:
        return "understood", "demonstrated", "mastered and scheduled for review"
    if attempts >= 3 and rate >= strongRate:
        return "understood", "demonstrated", f"{row['correct']} of {attempts} answers correct"
    if hasMisconception:
        return "struggling", "demonstrated", "a misconception was seen in your answers"
    if signal["down"] >= 2 and signal["down"] > signal["up"]:
        return "struggling", "assumed", f"{signal['down']} thumbs down on its explanations"
    if row["exposures"] > 0 and attempts == 0:
        return "understood", "assumed", "marked as understood, not tested yet"
    if attempts == 0:
        return "gap", "assumed", "no answers or notes yet"
    return "learning", "demonstrated", "still being learned"


#questions and selections grouped by topic, a topic asked about twice or more shows curiosity
def curiousTopics(db, spaceId, names):
    counts = {}
    labels = {}
    for event in eventRows(db, spaceId, limit=2000):
        if event["kind"] not in ("question", "selection"):
            continue
        payload = event["payload"]
        conceptId = payload.get("conceptId") or ""
        text = str(payload.get("text") or "")
        key = conceptId or text.lower()[:60]
        if key == "":
            continue
        counts[key] = counts.get(key, 0) + 1
        labels[key] = names.get(conceptId) or text[:60]
    sql = ("SELECT concept_id, COUNT(*) AS n FROM messages WHERE space_id=? AND role='user' AND concept_id IS NOT NULL "
           "AND concept_id<>'' GROUP BY concept_id")
    for row in db.all(sql, (spaceId,)):
        counts[row["concept_id"]] = counts.get(row["concept_id"], 0) + row["n"]
        labels[row["concept_id"]] = names.get(row["concept_id"], "")
    found = []
    for key in counts:
        if counts[key] >= 2 and labels[key] != "":
            found.append({"topic": labels[key], "conceptId": key if key in names else "", "count": counts[key],
                          "evidence": "demonstrated"})
    found.sort(key=countKey, reverse=True)
    return found[:10]


#sort key of a curious topic
def countKey(item):
    return item["count"]


#how fast, in what pieces and how hard, with the reasons so the learner can see them
def recommend(rows, signals, struggling):
    attempts = 0
    correct = 0
    for row in rows:
        attempts += row["attempts"]
        correct += row["correct"]
    downs = 0
    for conceptId in signals:
        downs += signals[conceptId]["down"]
    advice = {"pace": "steady", "chunk": "medium", "difficulty": "same", "evidence": "assumed", "basis": []}
    if attempts < 4:
        advice["basis"].append("too few answers so far, using a steady default")
        return advice
    advice["evidence"] = "demonstrated"
    rate = correct / attempts
    share = len(struggling) / max(1, len(rows))
    if rate < 0.55 or share >= 0.4:
        advice.update({"pace": "thorough", "chunk": "small", "difficulty": "easier"})
        advice["basis"].append(f"{correct} of {attempts} answers correct, {len(struggling)} concepts are hard")
    elif rate >= 0.85 and attempts >= 6 and not struggling:
        advice.update({"pace": "quick", "chunk": "large", "difficulty": "harder"})
        advice["basis"].append(f"{correct} of {attempts} answers correct and nothing is hard")
    else:
        advice["basis"].append(f"{correct} of {attempts} answers correct")
    if downs >= 3 and advice["chunk"] != "small":
        advice["chunk"] = "small"
        advice["basis"].append(f"{downs} thumbs down on explanations")
    return advice


#the whole profile of a space
def learnerProfile(db, spaceId):
    rows = conceptRows(db, spaceId)
    signals = feedbackSignals(db, spaceId)
    fixes = corrections(db, spaceId)
    misc = activeMisconceptions(db, spaceId)
    hasMisc = {}
    for item in misc:
        hasMisc[item["concept_id"]] = True
    profile = {"understood": [], "struggling": [], "gaps": [], "misconceptions": [], "revisionDue": [],
               "curious": [], "corrections": fixes}
    names = {}
    byState = {"understood": [], "struggling": [], "gap": []}
    for row in rows:
        names[row["id"]] = row["name"]
        signal = signals.get(row["id"], {"up": 0, "down": 0})
        state, evidence, why = judge(row, signal, row["id"] in hasMisc)
        item = conceptItem(row, evidence, why)
        if row["id"] in fixes:
            state = fixes[row["id"]]
            item = conceptItem(row, "assumed", "you told us this", True)
        if state in byState:
            byState[state].append(item)
    profile["understood"] = byState["understood"][:listCap]
    profile["struggling"] = byState["struggling"][:listCap]
    profile["gaps"] = byState["gap"][:gapCap]
    for item in misc:
        if fixes.get(item["concept_id"]) == "understood":
            continue
        profile["misconceptions"].append({"id": item["id"], "conceptId": item["concept_id"] or "",
                                          "name": names.get(item["concept_id"], ""), "description": item["description"],
                                          "count": item["count"], "evidence": "demonstrated",
                                          "why": item["evidence"] or "seen in your answers", "corrected": False})
    stamp = now()
    for row in rows:
        if row["due_at"] is not None and row["due_at"] <= stamp:
            late = int((stamp - row["due_at"]) / secondsPerDay)
            profile["revisionDue"].append({"conceptId": row["id"], "name": row["name"], "due": row["due_at"],
                                           "evidence": "demonstrated", "corrected": False,
                                           "why": f"review was due {late} days ago" if late > 0 else "review is due"})
    profile["revisionDue"].sort(key=dueKey)
    profile["curious"] = curiousTopics(db, spaceId, names)
    profile["recommendation"] = recommend(rows, signals, byState["struggling"])
    return profile


#sort key of a revision item, the oldest due first
def dueKey(item):
    return item["due"]


#set an item list as short text
def joinNames(items, limit, mark):
    parts = []
    for item in items[:limit]:
        text = item.get("name") or item.get("topic") or item.get("description") or ""
        if mark and item.get("evidence") == "assumed":
            text += " (assumed)"
        parts.append(text)
    return ", ".join(parts)


#a short text for prompts, demonstrated items plainly and assumed ones marked, cut to the budget
def profileSummary(db, spaceId, budgetChars=600):
    profile = learnerProfile(db, spaceId)
    advice = profile["recommendation"]
    lines = []
    sections = [("Understands", profile["understood"]), ("Struggles with", profile["struggling"]),
                ("Misconceptions", profile["misconceptions"]), ("Revision due", profile["revisionDue"]),
                ("Not yet met", profile["gaps"]), ("Curious about", profile["curious"])]
    for label, items in sections:
        if items:
            lines.append(f"{label}: {joinNames(items, 5, True)}.")
    lines.append(f"Suggested pace {advice['pace']}, {advice['chunk']} chunks, difficulty {advice['difficulty']}"
                 f" ({advice['evidence']}).")
    #recent study sessions tell the tutor how focused the learner has been
    study = studySummary(db, spaceId)
    if study:
        lines.insert(0, study)
    text = " ".join(lines)
    if len(text) > budgetChars:
        text = text[:budgetChars].rsplit(" ", 1)[0] + "..."
    return text
