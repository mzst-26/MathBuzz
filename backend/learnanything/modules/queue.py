#the one section queue of every module, in the order sections will be written (docs/MODULE_SYSTEM.md section 2)
from ..ai.module_drafts import teachingKinds
from ..core.text import loadJson
from .common import openStatuses

#only units whose stored page has an open section are read, every writer stores pages with json.dumps
queueSql = ("SELECT u.id, u.space_id, u.position, u.status, u.requested_at, u.page_json, s.created_at AS sc "
            "FROM units u JOIN spaces s ON s.id = u.space_id WHERE u.status IN ('outlined', 'ready', 'failed') "
            "AND u.page_json IS NOT NULL AND (u.status = 'outlined' OR u.page_json LIKE '%\"status\": \"planned\"%' "
            "OR u.page_json LIKE '%\"status\": \"writing\"%') ORDER BY s.created_at, s.id, u.position")
lastOpenedSql = ("SELECT u.id, u.space_id, u.position, s.created_at AS sc FROM units u JOIN spaces s ON "
                 "s.id = u.space_id WHERE u.requested_at IS NOT NULL ORDER BY u.requested_at DESC LIMIT 1")


#the order of queue items, writing first, then requests newest first, then from the viewed section on
class QueueOrder:

    def __init__(self, view):
        self.view = view

    def __call__(self, it):
        if it["status"] == "writing":
            return (0, 0, 0.0, it["course"])
        if it["requested_at"]:
            return (0, 1, -float(it["requested_at"]), it["course"])
        #supplementary sections come after every core item
        extra = 0
        if it.get("supplementary"):
            extra = 1
        c = it["course"]
        view = self.view
        if view is not None and c[1] == view[1]:
            if c[2] == view[2]:
                if c[3] >= view[3]:
                    return (extra, 2, 0.0, c)
                return (extra, 3, 0.0, c)
            if c[2] > view[2]:
                return (extra, 4, 0.0, c)
            return (extra, 5, 0.0, c)
        return (extra, 6, 0.0, c)


#the open sections of one unit as queue items, a cheat sheet or quiz waits for the teaching sections
def unitItems(r, secs):
    teachOpen = False
    for x in secs:
        #the cheat sheet and quiz do not wait for supplementary sections
        if x.get("supplementary"):
            continue
        if x.get("kind") in teachingKinds and x.get("status") in openStatuses:
            teachOpen = True
    items = []
    for i in range(len(secs)):
        x = secs[i]
        if x.get("status") not in openStatuses:
            continue
        items.append({
            "unit_id": r["id"], "space_id": r["space_id"], "section_id": x["id"], "heading": x.get("heading", ""),
            "nav": x.get("nav", ""), "kind": x.get("kind", "teach"), "status": x["status"],
            "unit_position": r["position"], "eligible": x.get("kind") in teachingKinds or not teachOpen,
            "retry_at": x.get("retry_at"), "requested_at": x.get("requested_at"),
            "supplementary": bool(x.get("supplementary")),
            "course": (r["sc"], r["space_id"], r["position"], i)})
    #asking for the cheat sheet or quiz early brings the teaching sections of the unit forward
    waiting = 0
    for it in items:
        if not it["eligible"]:
            waiting = max(waiting, it["requested_at"] or 0)
    if waiting:
        for it in items:
            if it["eligible"] and not it["requested_at"]:
                it["requested_at"] = waiting
    return items


#where the student is looking, as a course position, else the unit opened last
def viewPosition(db, rows, viewing):
    if viewing and viewing.get("unit_id"):
        for u in rows:
            if u["id"] == viewing["unit_id"]:
                page = loadJson(u["page_json"], None) or {}
                ids = []
                for x in page.get("sections") or []:
                    ids.append(x["id"])
                sid = viewing.get("section_id")
                index = 0
                if sid in ids:
                    index = ids.index(sid)
                return (u["sc"], u["space_id"], u["position"], index)
    u = db.one(lastOpenedSql)
    if u:
        return (u["sc"], u["space_id"], u["position"], 0)
    return None


#true when an item is the one given, compared as the same object
def isOneOf(item, items):
    for x in items:
        if x is item:
            return True
    return False


#a waiting cheat sheet or quiz goes after the last teaching section of its unit when that comes later
def placeWaiting(items):
    out = list(items)
    placed = []
    for it in items:
        if it["eligible"] or it["status"] != "planned":
            continue
        here = out.index(it)
        last = -1
        for k in range(len(out)):
            o = out[k]
            if o["unit_id"] == it["unit_id"] and not o["supplementary"] and (o["eligible"] or isOneOf(o, placed)):
                last = k
        if last > here:
            out.pop(here)
            out.insert(last, it)
        placed.append(it)
    return out


#the queue, requests first, then the viewed section and the rest of its unit, then course order
#a units cheat sheet and quiz wait until its teaching sections are written, position 0 is being written now
def sectionQueue(db, viewing=None):
    rows = db.all(queueSql)
    items = []
    for r in rows:
        page = loadJson(r["page_json"], None) or {}
        items.extend(unitItems(r, page.get("sections") or []))
    if not items:
        return []
    items.sort(key=QueueOrder(viewPosition(db, rows, viewing)))
    out = placeWaiting(items)
    n = 0
    for it in out:
        if it["status"] == "writing":
            it["position"] = 0
        else:
            n += 1
            it["position"] = n
        it.pop("course", None)
        it.pop("requested_at", None)
    return out
