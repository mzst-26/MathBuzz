#study sessions from study mode, the list for the engagement centre and a short line for the tutor
from .store import eventRows

sessionCap = 20
focusWords = {"good": "good focus", "ok": "fair focus", "low": "low focus", "short": "too short to rate"}
endWords = {"learner": "ended by the learner", "idle": "stopped after no activity", "left": "left the page"}


#a whole number from a payload value, 0 when it is missing or not a number
def num(value):
    if isinstance(value, bool):
        return 0
    if isinstance(value, int) or isinstance(value, float):
        return int(value)
    return 0


#one study session as the interface shows it
def sessionOf(event):
    p = event["payload"]
    focus = p.get("focus")
    if focus not in focusWords:
        focus = "ok"
    session = {"t": event["t"], "unitId": str(p.get("unitId") or ""), "unitTitle": str(p.get("unitTitle") or ""),
               "plannedMin": num(p.get("plannedMin")), "activeSec": num(p.get("activeSec")),
               "wallSec": num(p.get("wallSec")), "idleSec": num(p.get("idleSec")), "pauses": num(p.get("pauses")),
               "sectionsReached": num(p.get("sectionsReached")), "sectionsTotal": num(p.get("sectionsTotal")),
               "furthest": str(p.get("furthest") or ""), "goal": str(p.get("goal") or ""), "focus": focus,
               "endedBy": str(p.get("endedBy") or "learner")}
    return session


#the newest study sessions of a space
def studySessions(db, spaceId, limit=sessionCap):
    found = []
    for event in eventRows(db, spaceId, kind="study", limit=limit):
        found.append(sessionOf(event))
    return found


#minutes as short text
def minutesText(seconds):
    minutes = round(seconds / 60)
    if minutes < 1:
        return "under a minute"
    return f"{minutes} min"


#one session as a timeline line
def sessionLine(session):
    where = session["unitTitle"] or "a unit"
    reached = ""
    if session["sectionsTotal"]:
        reached = f", {session['sectionsReached']} of {session['sectionsTotal']} sections"
    focus = focusWords[session["focus"]]
    return f"studied {where} for {minutesText(session['activeSec'])}{reached}, {focus}"


#what the tutor reads about recent study, empty when there was none
def studySummary(db, spaceId, count=5):
    sessions = studySessions(db, spaceId, limit=count)
    if not sessions:
        return ""
    total = 0
    low = 0
    for s in sessions:
        total += s["activeSec"]
        if s["focus"] == "low":
            low += 1
    last = sessions[0]
    text = f"Recent study: {len(sessions)} sessions, {minutesText(total)} in all"
    if low:
        text += f", {low} with low focus"
    text += f". Last: {sessionLine(last)}, {endWords.get(last['endedBy'], 'ended')}."
    return text
