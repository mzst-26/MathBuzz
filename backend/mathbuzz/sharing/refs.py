#checks that the parts of a course point at each other correctly, so nothing dangles after import
import os

from ..tools.artifacts import mimeFor
from .common import canonicalJson
from .common import sha256Bytes
from .common import videoSuffixes


#every dict in a value that carries an artifact reference
def artifactRefs(value, found):
    if isinstance(value, list):
        for item in value:
            artifactRefs(item, found)
    elif isinstance(value, dict):
        art = value.get("artifact")
        if isinstance(art, dict):
            found.append(art)
        for key in value:
            if key != "artifact":
                artifactRefs(value[key], found)
    return found


#the ids of a list of records, a repeated id is added to the problems
def idSet(items, label, problems):
    seen = set()
    for item in items:
        if item["id"] in seen:
            problems.append(f"The {label} id {item['id']} is used twice")
        seen.add(item["id"])
    return seen


#the problems found in the links between the parts of a course, an empty list means it is consistent
def checkReferences(course, manifest):
    problems = []
    units = idSet(course["units"], "unit", problems)
    goals = idSet(course["goals"], "goal", problems)
    concepts = idSet(course["concepts"], "concept", problems)
    questions = idSet(course["questions"], "question", problems)
    exercises = idSet(course["exercises"], "exercise", problems)
    idSet(course["sources"], "source", problems)
    keys = set()
    for c in course["concepts"]:
        if c["key"] in keys:
            problems.append(f"The concept key {c['key'][:40]} is used twice")
        keys.add(c["key"])
        if c["unitId"] is not None and c["unitId"] not in units:
            problems.append(f"Concept {c['id']} points at a missing unit")
    for u in course["units"]:
        for cid in u["conceptIds"]:
            if cid not in concepts:
                problems.append(f"Unit {u['id']} points at a missing concept {cid}")
        for gid in u["goalIds"]:
            if gid not in goals:
                problems.append(f"Unit {u['id']} points at a missing goal {gid}")
    for g in course["goals"]:
        for uid in g["unitIds"]:
            if uid not in units:
                problems.append(f"Goal {g['id']} points at a missing unit {uid}")
    for e in course["edges"]:
        if e["from"] not in concepts or e["to"] not in concepts:
            problems.append("A concept link points at a missing concept")
    for q in course["questions"]:
        if q["conceptId"] not in concepts:
            problems.append(f"Question {q['id']} points at a missing concept")
    for x in course["exercises"]:
        if x["unitId"] is not None and x["unitId"] not in units:
            problems.append(f"Exercise {x['id']} points at a missing unit")
        if x["conceptId"] is not None and x["conceptId"] not in concepts:
            problems.append(f"Exercise {x['id']} points at a missing concept")
    for s in course["sources"]:
        for ref in s["refs"]:
            if ref["unitId"] not in units:
                problems.append(f"Source {s['id']} points at a missing unit")
    checkPages(course, concepts, questions, exercises, problems)
    checkArtifacts(course, manifest, problems)
    return problems


#the question, exercise and concept links inside the pages
def checkPages(course, concepts, questions, exercises, problems):
    for u in course["units"]:
        for sec in u["page"].get("sections", []):
            for q in sec.get("questions") or []:
                checkQuestion(q, concepts, questions, problems)
            for step in sec.get("steps", []):
                cid = step.get("concept_id")
                if cid and cid not in concepts:
                    problems.append(f"A step in unit {u['id']} points at a missing concept {cid}")
                for block in step.get("blocks", []):
                    if isinstance(block.get("question"), dict):
                        checkQuestion(block["question"], concepts, questions, problems)
                    ex = block.get("exercise")
                    if isinstance(ex, dict) and ex.get("id") not in exercises:
                        problems.append(f"A block in unit {u['id']} points at a missing exercise {ex.get('id')}")


#one question of a page
def checkQuestion(q, concepts, questions, problems):
    if q.get("id") not in questions:
        problems.append(f"A page uses a question that is not in the package ({str(q.get('id'))[:20]})")
    if q.get("concept_id") and q["concept_id"] not in concepts:
        problems.append("A page question points at a missing concept")


#the artifact records and the places in pages that use them
def checkArtifacts(course, manifest, problems):
    sizes = {}
    for item in manifest["files"]:
        if item["kind"] == "asset":
            sizes[item["sha256"]] = item["size"]
    known = {}
    for art in course["artifacts"]:
        flat = []
        for f in art["files"]:
            if f["sha256"] not in sizes:
                problems.append(f"An artifact file is not in the package ({f['name'][:40]})")
            elif sizes[f["sha256"]] != f["size"]:
                problems.append(f"An artifact file size does not match the manifest ({f['name'][:40]})")
            suffix = os.path.splitext(f["name"])[1].lower()
            if suffix in videoSuffixes or mimeFor(f["name"]) is None:
                problems.append(f"An artifact file type is not allowed ({f['name'][:40]})")
            flat.append([f["name"], f["sha256"]])
        if sha256Bytes(canonicalJson(flat).encode("utf-8")) != art["id"]:
            problems.append(f"The artifact {art['id'][:12]} does not match its files")
        known[art["id"]] = []
        for f in art["files"]:
            known[art["id"]].append(f["name"])
    for u in course["units"]:
        for ref in artifactRefs(u["page"], []):
            if ref.get("hash") not in known:
                problems.append(f"A picture in unit {u['id']} points at files that are not in the package")
                continue
            for name in ref.get("files") or []:
                if name not in known[ref["hash"]]:
                    problems.append(f"A picture in unit {u['id']} names a file that is not in the package")
