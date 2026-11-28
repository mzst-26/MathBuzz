#writes the rows of an imported course inside the open transaction of the caller
import json
import uuid

from ..core.ids import newId
from ..core.ids import now
from .remap import remapPage

#tables that hold the course content of a space, removed in a replace, the learner data tied to them goes with them
replaceTables = ("units", "goals", "concepts", "questions", "exercises", "course_sources", "course_ids")


#the id maps of a package, every package id gets a new database id
def newMaps(course):
    maps = {"units": {}, "concepts": {}, "goals": {}, "questions": {}, "exercises": {}}
    for item in course["units"]:
        maps["units"][item["id"]] = newId()
    for item in course["concepts"]:
        maps["concepts"][item["id"]] = newId()
    for item in course["goals"]:
        maps["goals"][item["id"]] = newId()
    for item in course["questions"]:
        maps["questions"][item["id"]] = newId()
    for item in course["exercises"]:
        maps["exercises"][item["id"]] = newId()
    return maps


#the profile of an imported course, the same fields a built course has and nothing personal
def profileOf(head):
    prefs = {}
    if head["codeLanguage"]:
        prefs["code_language"] = head["codeLanguage"]
    return {"module": True, "request": "", "prefs": prefs, "level": head["level"], "subtitle": head["subtitle"],
            "lead": head["lead"], "subject": head["subject"], "build": {"state": "ready", "error": ""},
            "imported": True}


#the title for a copy, a number is added when the title is already taken
def copyTitle(conn, title):
    taken = conn.execute("SELECT 1 FROM spaces WHERE lower(title)=lower(?)", (title,)).fetchone()
    if taken is None:
        return title
    n = 2
    while True:
        candidate = f"{title} ({n})"
        found = conn.execute("SELECT 1 FROM spaces WHERE lower(title)=lower(?)", (candidate,)).fetchone()
        if found is None:
            return candidate
        n += 1


#remove the course content of a space for a replace and return what was there
def clearSpace(conn, spaceId):
    before = conn.execute("SELECT COUNT(*) AS n FROM units WHERE space_id=?", (spaceId,)).fetchone()["n"]
    for table in replaceTables:
        conn.execute(f"DELETE FROM {table} WHERE space_id=?", (spaceId,))
    return before


#write the space row, a new one for a copy, the chosen one for a replace
def writeSpace(conn, course, kind, target):
    head = course["course"]
    profile = json.dumps(profileOf(head))
    if kind == "copy":
        spaceId = newId()
        title = copyTitle(conn, head["title"])
        conn.execute("INSERT INTO spaces(id, title, goal, profile_json, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                     (spaceId, title, head["description"], profile, now(), now()))
        return spaceId, title
    conn.execute("UPDATE spaces SET title=?, goal=?, profile_json=?, updated_at=? WHERE id=?",
                 (head["title"], head["description"], profile, now(), target))
    return target, head["title"]


#write every part of a course, returns what was done
def writeCourseRows(conn, result, kind, target):
    course = result["course"]
    manifest = result["manifest"]
    replacedUnits = 0
    if kind == "replace":
        replacedUnits = clearSpace(conn, target)
    spaceId, title = writeSpace(conn, course, kind, target)
    maps = newMaps(course)
    stamp = now()
    for item in course["concepts"]:
        sql = ("INSERT INTO concepts(id, space_id, name, key, summary, difficulty, importance, bloom, origin, "
               "status, position, created_at) VALUES (?,?,?,?,?,?,?,?,?, 'active', ?,?)")
        conn.execute(sql, (maps["concepts"][item["id"]], spaceId, item["name"], item["key"], item["summary"],
                           item["difficulty"], item["importance"], item["bloom"], item["origin"], item["position"],
                           stamp))
    for item in course["edges"]:
        conn.execute("INSERT OR IGNORE INTO concept_edges(space_id, src, dst, kind, weight) VALUES (?,?,?,?,?)",
                     (spaceId, maps["concepts"][item["from"]], maps["concepts"][item["to"]], item["kind"],
                      item["weight"]))
    for item in course["goals"]:
        unitIds = []
        for uid in item["unitIds"]:
            unitIds.append(maps["units"][uid])
        sql = ("INSERT INTO goals(id, space_id, title, kind, description, weight, status, unit_ids_json, created_at) "
               "VALUES (?,?,?,?,?,?, 'open', ?,?)")
        conn.execute(sql, (maps["goals"][item["id"]], spaceId, item["title"], item["kind"], item["description"],
                           item["weight"], json.dumps(unitIds), stamp))
    writeUnits(conn, course, maps, spaceId, stamp)
    writeQuestions(conn, course, maps, spaceId, stamp)
    for item in course["concepts"]:
        if item["unitId"] is not None:
            conn.execute("UPDATE concepts SET unit_id=? WHERE id=?",
                         (maps["units"][item["unitId"]], maps["concepts"][item["id"]]))
    writeSources(conn, course, spaceId)
    courseId = manifest["courseId"]
    if kind == "copy":
        courseId = str(uuid.uuid4())
    conn.execute("INSERT INTO course_ids(space_id, course_id, origin_course_id, created_at) VALUES (?,?,?,?)",
                 (spaceId, courseId, manifest["courseId"], stamp))
    replaced = ""
    if kind == "replace":
        replaced = target
    conn.execute("INSERT INTO course_imports(id, space_id, course_id, title, mode, replaced_space_id, fingerprint, "
                 "package_version, schema_version, upgraded_from, units, files, imported_at) "
                 "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (newId(), spaceId, manifest["courseId"], title, kind, replaced, manifest["fingerprint"],
                  manifest["packageVersion"], manifest["schemaVersion"], result["upgradedFrom"],
                  len(course["units"]), len(manifest["files"]), stamp))
    return {"spaceId": spaceId, "title": title, "mode": kind, "replacedUnits": replacedUnits,
            "units": len(course["units"]), "warnings": manifest.get("warnings", [])}


#the units with their remapped pages
def writeUnits(conn, course, maps, spaceId, stamp):
    position = 0
    for item in course["units"]:
        position += 1
        conceptIds = []
        for cid in item["conceptIds"]:
            conceptIds.append(maps["concepts"][cid])
        goalIds = []
        for gid in item["goalIds"]:
            goalIds.append(maps["goals"][gid])
        page = remapPage(item["page"], maps)
        sql = ("INSERT INTO units(id, space_id, position, title, short, kind, summary, status, progress, page_json, "
               "concept_ids_json, goal_ids_json, created_at, updated_at) VALUES (?,?,?,?,?,?,?, 'ready', 1, ?,?,?,?,?)")
        conn.execute(sql, (maps["units"][item["id"]], spaceId, position, item["title"], item["short"], item["kind"],
                           item["summary"], json.dumps(page, ensure_ascii=False), json.dumps(conceptIds),
                           json.dumps(goalIds), stamp, stamp))


#the questions and exercises the pages use
def writeQuestions(conn, course, maps, spaceId, stamp):
    for item in course["questions"]:
        data = dict(item["data"])
        data["unit_id"] = maps["units"].get(data.get("unit_id") or "", "")
        sql = ("INSERT INTO questions(id, space_id, concept_id, qtype, prompt, data_json, bloom, difficulty, "
               "created_at) VALUES (?,?,?,?,?,?,?,?,?)")
        conn.execute(sql, (maps["questions"][item["id"]], spaceId, maps["concepts"][item["conceptId"]], item["type"],
                           item["prompt"], json.dumps(data, ensure_ascii=False), item["bloom"], item["difficulty"],
                           stamp))
    for item in course["exercises"]:
        unitId = maps["units"].get(item["unitId"] or "")
        conceptId = maps["concepts"].get(item["conceptId"] or "")
        sql = ("INSERT INTO exercises(id, space_id, unit_id, concept_id, lang, title, prompt, starter, solution, "
               "tests, test_names_json, rubric_json, hint, explanation, created_at) "
               "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")
        conn.execute(sql, (maps["exercises"][item["id"]], spaceId, unitId, conceptId, item["lang"], item["title"],
                           item["prompt"], item["starter"], item["solution"], json.dumps(item["tests"]),
                           json.dumps(item["testNames"]), json.dumps(item["rubric"]), item["hint"],
                           item["explanation"], stamp))


#the source references, they stay as text because the documents themselves do not travel
def writeSources(conn, course, spaceId):
    positions = {}
    place = 0
    for item in course["units"]:
        place += 1
        positions[item["id"]] = place
    for item in course["sources"]:
        refs = []
        for ref in item["refs"]:
            refs.append({"unit": positions[ref["unitId"]], "page_start": ref["pageStart"], "page_end": ref["pageEnd"]})
        conn.execute("INSERT INTO course_sources(space_id, source_id, title, filename, kind, pages, refs_json) "
                     "VALUES (?,?,?,?,?,?,?)", (spaceId, item["id"], item["title"], item["filename"], item["kind"],
                                                item["pages"], json.dumps(refs)))
