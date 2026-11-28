#the fixed maths fundamentals course as a built-in module: one unit per skill in prerequisite order, four ready
#sections each, so no generation job ever runs for it. progress comes from the MathBuzz BKT mastery
import json
import os

from ..core.ids import now
from . import diagnostic, store

moduleId = "fundamentals"
title = "Maths fundamentals"
masteredAt = 0.85


def unitId(skillId):
    return f"{moduleId}-{skillId}"


def isBuiltin(spaceId):
    return spaceId == moduleId


#the mastery of the skill behind a fundamentals unit and whether it counts as mastered, the one place progress is read
def unitProgress(unit):
    skillId = str(unit["id"])[len(moduleId) + 1:]
    p = float((store.load().get("mastery") or {}).get(skillId, 0.0) or 0.0)
    return round(p, 3), p >= masteredAt


#the english text of a field that may be a plain string or per language
def english(value):
    if isinstance(value, dict):
        return value.get("en") or ""
    return value or ""


#the idea section: the lesson hook, steps and misconception when the skill has them, else the one line idea
def ideaMarkdown(skill):
    lesson = (skill.get("lesson") or {})
    lesson = lesson.get("en") if isinstance(lesson.get("en"), dict) else lesson
    parts = []
    hook = (lesson.get("hook") or "").strip() if isinstance(lesson, dict) else ""
    steps = [str(x) for x in (lesson.get("steps") or [])] if isinstance(lesson, dict) else []
    wrong = (lesson.get("misconception") or "").strip() if isinstance(lesson, dict) else ""
    if hook:
        parts.append(hook)
    if steps:
        parts.append("\n".join(f"{i + 1}. {x}" for i, x in enumerate(steps)))
    if not parts:
        parts.append(english(skill["idea"]))
    if wrong:
        parts.append(f"**A common mistake.** {wrong}")
    return "\n\n".join(parts)


def workedMarkdown(skill):
    questions = skill.get("questions") or []
    if not questions:
        return english(skill["idea"])
    q = questions[0]
    steps = (q.get("steps") or {}).get("en") or []
    lines = "\n".join(f"{i + 1}. {x}" for i, x in enumerate(steps))
    return f"**Problem.** {english(q['prompt'])}\n\n{lines}".strip()


def step(stepId, heading, block):
    return {"id": stepId, "level": "simple", "title": heading, "blocks": [block], "concept_id": None}


def section(sectionId, nav, kind, heading, stepId, block):
    return {"id": sectionId, "nav": nav, "kind": kind, "heading": heading, "lead": "", "source": None,
            "steps": [step(stepId, heading, block)], "panel": None, "status": "ready", "planned_steps": [],
            "summary": "", "queue_position": None, "error": None}


#the page of one skill, four sections
def pageFor(skill):
    name = english(skill["title"])
    sid = skill["id"]
    return {"title": name, "lead": english(skill["idea"]), "tags": [{"text": "Maths fundamentals", "kind": "level"}],
            "sections": [
                section("idea", "The idea", "teach", "The idea", "s1", {"type": "md", "text": ideaMarkdown(skill)}),
                section("try", "Try it", "toolkit", "Try it", "s2", {"type": "mathbuzz-widget", "skill": sid}),
                section("worked", "Worked example", "teach", "Worked example", "s3",
                        {"type": "md", "text": workedMarkdown(skill)}),
                section("check", "Check yourself", "teach", "Check yourself", "s4",
                        {"type": "mathbuzz-quiz", "skill": sid})]}


#create or update the module and its units, safe to run on every start, studied flags and other profile keys stay
def ensure(db):
    skills = diagnostic.skillsById()
    order = diagnostic.topoOrder(skills)
    t = now()
    row = db.one("SELECT * FROM spaces WHERE id=?", (moduleId,))
    prof = {}
    if row:
        try:
            prof = json.loads(row["profile_json"]) or {}
        except ValueError:
            prof = {}
    prof.update({"module": True, "builtin": True, "level": "beginner", "subtitle": f"{len(skills)} skills, in order, from zero",
                 "lead": "The maths that later topics lean on: arithmetic up to exponentials. Each unit has the idea, "
                         "a widget to play with, a worked example and a short check.",
                 "build": {"state": "ready", "error": ""}})
    prof.setdefault("prefs", {})["subject"] = "maths"
    if row:
        db.execute("UPDATE spaces SET title=?, goal=?, profile_json=? WHERE id=?",
                   (title, "Learn the maths fundamentals", json.dumps(prof), moduleId))
    else:
        db.execute("INSERT INTO spaces(id, title, goal, profile_json, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                   (moduleId, title, "Learn the maths fundamentals", json.dumps(prof), t, t))
    have = {r["id"] for r in db.all("SELECT id FROM units WHERE space_id=?", (moduleId,))}
    wanted = set()
    for i, sid in enumerate(order):
        skill = skills[sid]
        uid = unitId(sid)
        wanted.add(uid)
        page = json.dumps(pageFor(skill))
        name = english(skill["title"])
        if uid in have:
            db.execute("UPDATE units SET position=?, title=?, short=?, summary=?, status='ready', progress=1, "
                       "error=NULL, page_json=? WHERE id=?",
                       (i + 1, name, name[:32], english(skill["idea"])[:400], page, uid))
        else:
            db.execute("INSERT INTO units(id, space_id, position, title, short, kind, summary, status, progress, "
                       "page_json, created_at, updated_at) VALUES (?,?,?,?,?, 'lesson', ?, 'ready', 1, ?, ?, ?)",
                       (uid, moduleId, i + 1, name, name[:32], english(skill["idea"])[:400], page, t, t))
    for uid in have - wanted:
        db.execute("DELETE FROM units WHERE id=?", (uid,))
    ensureConcepts(db, skills, order, t)


#the concept map of the fundamentals: one concept per skill, linked to its unit, prerequisite edges from skills.json
def ensureConcepts(db, skills, order, t):
    depth = {}
    for sid in order:
        prereqs = skills[sid].get("prereqs", [])
        depth[sid] = 1 + max((depth.get(p, 0) for p in prereqs), default=0)
    deepest = max(depth.values(), default=1)
    for i, sid in enumerate(order):
        skill = skills[sid]
        cid = "fund-" + sid
        row = (english(skill["title"]), english(skill["idea"])[:400], round(depth[sid] / deepest, 2), i + 1, unitId(sid))
        if db.one("SELECT id FROM concepts WHERE id=?", (cid,)):
            db.execute("UPDATE concepts SET name=?, summary=?, difficulty=?, position=?, unit_id=?, status='active' "
                       "WHERE id=?", row + (cid,))
        else:
            db.execute("INSERT INTO concepts(id, space_id, name, key, summary, difficulty, position, unit_id, origin, "
                       "status, created_at) VALUES (?,?,?,?,?,?,?,?, 'builtin', 'active', ?)",
                       (cid, moduleId, row[0], sid, row[1], row[2], row[3], row[4], t))
    db.execute("DELETE FROM concept_edges WHERE space_id=?", (moduleId,))
    detail = loadDetail()
    if detail:
        ensureSubConcepts(db, skills, order, detail, t)
        return
    for sid in order:
        for p in skills[sid].get("prereqs", []):
            if p in skills:
                db.execute("INSERT OR IGNORE INTO concept_edges(space_id, src, dst, kind, weight) VALUES (?,?,?, 'prereq', 1)",
                           (moduleId, "fund-" + p, "fund-" + sid))


#the finer concept map (concept_detail.json): sub-concepts of every skill and the links between them
def loadDetail():
    path = os.path.join(os.path.dirname(__file__), "concept_detail.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


#sub-concepts replace the skill-level concepts on the map; each stays linked to its skill's unit
def ensureSubConcepts(db, skills, order, detail, t):
    db.execute("DELETE FROM concepts WHERE space_id=? AND id LIKE 'fund-%' AND id NOT LIKE 'fund-%.%'", (moduleId,))
    keys = set()
    position = 0
    for sid in order:
        subs = detail.get(sid, [])
        for j, sub in enumerate(subs):
            position += 1
            cid = "fund-" + sub["key"]
            keys.add(cid)
            row = (sub["name"][:80], sub.get("summary", "")[:400], round((j + 1) / max(len(subs), 1), 2), position,
                   unitId(sid))
            if db.one("SELECT id FROM concepts WHERE id=?", (cid,)):
                db.execute("UPDATE concepts SET name=?, summary=?, difficulty=?, position=?, unit_id=?, status='active' "
                           "WHERE id=?", row + (cid,))
            else:
                db.execute("INSERT INTO concepts(id, space_id, name, key, summary, difficulty, position, unit_id, "
                           "origin, status, created_at) VALUES (?,?,?,?,?,?,?,?, 'builtin', 'active', ?)",
                           (cid, moduleId, row[0], sub["key"], row[1], row[2], row[3], row[4], t))
    for sid in order:
        for sub in detail.get(sid, []):
            for before in sub.get("after", []):
                if "fund-" + before in keys:
                    db.execute("INSERT OR IGNORE INTO concept_edges(space_id, src, dst, kind, weight) "
                               "VALUES (?,?,?, 'prereq', 1)", (moduleId, "fund-" + before, "fund-" + sub["key"]))
    stale = [r["id"] for r in db.all("SELECT id FROM concepts WHERE space_id=?", (moduleId,)) if r["id"] not in keys]
    for cid in stale:
        db.execute("DELETE FROM concepts WHERE id=?", (cid,))
