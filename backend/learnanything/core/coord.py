#coordination between the foreground builders and the background improver, see docs/MODULE_SYSTEM.md section 9
import asyncio
import hashlib
import json
import re
import time


#one lock per unit, every write of units.page_json happens under it
unitLocks = {}
#bookkeeping keys of a stored section that are not content
notContent = ("status", "revision", "revisions", "improved_at", "chain", "claim", "started_at", "requested_at",
              "instructions", "retry_at", "fails", "unavailable", "error", "queue_position")
stepIdPattern = re.compile(r"s(\d+)")


#the one lock for writing a unit page (sections, cheat sheet, quiz, revisions)
def unitLock(unitId):
    lock = unitLocks.get(unitId)
    if lock is None:
        lock = asyncio.Lock()
        unitLocks[unitId] = lock
    return lock


#a stable hash of the content of a section, used to see that it changed between a read and a write
def sectionHash(section):
    body = {}
    if section:
        for key in section:
            if key not in notContent:
                body[key] = section[key]
    text = json.dumps(body, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


#the highest step number used in a list of sections
def maxStepNumber(sections):
    highest = 0
    for section in sections or []:
        steps = (section or {}).get("steps") or []
        for step in steps:
            match = stepIdPattern.fullmatch(str(step.get("id", "")))
            if match:
                highest = max(highest, int(match.group(1)))
    return highest


#the next free step number of a unit, call it under unitLock and store the counter back in page next_step
def nextStepId(db, page, unitId):
    page = page or {}
    used = [maxStepNumber(page.get("sections")), int(page.get("next_step") or 1) - 1]
    #every step the student ever rated or explained
    rows = db.all("SELECT DISTINCT step_id FROM step_events WHERE unit_id=?", (unitId,))
    for row in rows:
        match = stepIdPattern.fullmatch(row["step_id"] or "")
        if match:
            used.append(int(match.group(1)))
    #every step of every stored revision
    revisionSql = "SELECT page_section_json FROM section_revisions WHERE unit_id=? AND rev IS NOT NULL"
    for row in db.all(revisionSql, (unitId,)):
        try:
            stored = json.loads(row["page_section_json"] or "{}")
        except (TypeError, ValueError):
            continue
        used.append(maxStepNumber([stored]))
    return max(used) + 1


#one piece of foreground work, used with async with
class ForegroundWork:

    def __init__(self, activity, kind):
        self.activity = activity
        self.kind = kind

    async def __aenter__(self):
        self.activity.begin(self.kind)
        return self

    async def __aexit__(self, excType, exc, tb):
        self.activity.end(self.kind)
        return False


#counts foreground jobs in flight and remembers when the last one ended
class Activity:

    def __init__(self):
        self.active = {}
        self.lastEnd = time.monotonic()
        self.lastKind = ""
        self.changed = asyncio.Event()

    #use as async with activity.foreground(kind)
    def foreground(self, kind):
        return ForegroundWork(self, kind)

    #a foreground job starts
    def begin(self, kind):
        self.active[kind] = self.active.get(kind, 0) + 1
        self.changed.set()

    #a foreground job ends
    def end(self, kind):
        self.active[kind] -= 1
        if not self.active[kind]:
            del self.active[kind]
        self.lastEnd = time.monotonic()
        self.changed.set()

    #true while any foreground job runs
    def isBusy(self):
        return bool(self.active)

    #the kinds of foreground work in flight
    def kinds(self):
        return sorted(self.active)

    #an instant student action, the app is not idle so the improver waits again
    def touch(self, kind="student"):
        self.lastEnd = time.monotonic()
        self.lastKind = kind
        self.changed.set()

    #true when nothing ran for the given seconds
    def idleFor(self, seconds):
        if self.active:
            return False
        return time.monotonic() - self.lastEnd >= seconds

    #background work should stop at the next safe point
    def shouldYield(self):
        return bool(self.active)

    #wait until something changes or the timeout passes
    async def waitChange(self, timeout):
        self.changed.clear()
        try:
            await asyncio.wait_for(self.changed.wait(), timeout)
        except asyncio.TimeoutError:
            pass



#the one activity tracker of the app
activity = Activity()
