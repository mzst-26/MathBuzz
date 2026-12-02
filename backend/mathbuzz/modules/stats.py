#the build status and progress of a module and its next deadline
import time

from ..core.text import loadJson


#the open goal due soonest, a day of grace after its date, None when there is none
def nextDeadline(goals):
    t = time.time()
    best = None
    for g in goals:
        if g["status"] == "open" and g["due_at"] and g["due_at"] >= t - 86400:
            if best is None or g["due_at"] < best["due_at"]:
                best = g
    if best is None:
        return None
    return {"goal_id": best["id"], "title": best["title"], "due_at": best["due_at"]}


#building, ready or failed
def moduleStatus(prof, units):
    state = prof.get("build", {}).get("state")
    if state == "failed":
        return "failed"
    if state in ("queued", "blueprint"):
        return "building"
    #research found too little and the learner was asked for more context
    if state == "needs_context":
        return "needs_context"
    for u in units:
        if u["status"] in ("planned", "generating", "outlined"):
            return "building"
    return "ready"


#progress while the materials are read and the blueprint is designed
def earlyState(db, spaceId):
    jobs = db.all("SELECT kind, progress, message, status FROM jobs WHERE space_id=? AND status IN "
                  "('queued','running') ORDER BY created_at", (spaceId,))
    ingest = []
    for j in jobs:
        if j["kind"] == "ingest":
            ingest.append(j)
    if not ingest:
        return {"progress": 0.27, "message": "Designing your module: units, concepts and goals", "phase": "blueprint"}
    total = 0.0
    running = ingest[0]
    for j in ingest:
        total += j["progress"]
    for j in ingest:
        if j["status"] == "running":
            running = j
            break
    return {"progress": round(0.25 * total / len(ingest), 3), "message": running["message"] or "Reading your materials",
            "phase": "reading"}


#build progress for the dashboard, reading, blueprint, structure then sections with the one being written
def buildState(db, spaceId, prof, units, queueOf):
    build = prof.get("build", {})
    state = build.get("state")
    if state == "failed":
        return {"progress": 0.0, "message": "Building the module failed: " + (build.get("error") or "")[:200],
                "phase": "failed"}
    if state in ("queued", "blueprint"):
        return earlyState(db, spaceId)
    if not units:
        return None
    total = 0
    done = 0
    planned = []
    for u in units:
        if u["status"] in ("planned", "generating"):
            planned.append(u)
        if u["status"] == "planned":
            continue
        page = loadJson(u["page_json"], None) or {}
        for x in page.get("sections", []):
            total += 1
            if (x.get("status") or "ready") in ("ready", "failed"):
                done += 1
    queue = []
    for it in queueOf():
        if it["space_id"] == spaceId:
            queue.append(it)
    if not planned and not queue:
        return None
    outlined = len(units) - len(planned)
    progress = round(0.3 + 0.1 * outlined / len(units) + 0.6 * done / max(1, total) * outlined / len(units), 3)
    base = {"progress": min(progress, 0.99), "sections_ready": done, "sections_total": total,
            "units_outlined": outlined, "units_total": len(units), "current": None}
    if planned:
        nxt = planned[0]
        base["phase"] = "structure"
        base["message"] = (f"Planning the course structure: {outlined} of {len(units)} units outlined "
                           f"(next: unit {nxt['position']}, {nxt['title']})")
        return base
    cur = queue[0]
    for it in queue:
        if it["status"] == "writing":
            cur = it
            break
    positions = {}
    for u in units:
        positions[u["id"]] = u["position"]
    k = min(total, done + 1)
    verb = "Next:"
    if cur["status"] == "writing":
        verb = "Writing"
    base["current"] = {"unit_id": cur["unit_id"], "section_id": cur["section_id"], "heading": cur["heading"],
                       "unit_position": positions.get(cur["unit_id"]), "status": cur["status"]}
    base["phase"] = "sections"
    base["message"] = (f"{verb} section {k} of {total}: {cur['heading'] or cur['nav']} "
                       f"(unit {positions.get(cur['unit_id'])})")
    return base
