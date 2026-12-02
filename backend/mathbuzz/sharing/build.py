#builds the content of a course package from the database by an allow list, never a copy of a table
import os

from ..ai.page_schema import dropNones
from ..ai.page_schema import unitPageSchema
from ..core.schema import cleanValue
from ..core.text import loadJson
from ..tools.artifacts import mimeFor
from .common import ShareError
from .common import canonicalJson
from .common import schemaVersion
from .common import sha256Bytes
from .common import videoSuffixes
from .ids import IdMaps

#the keys of a stored question that are course content, everything else in data_json is dropped
questionKeys = ("type", "prompt", "options", "correct_index", "answer", "tolerance", "rubric", "hint",
                "explanation", "why_right", "bloom", "difficulty", "purpose", "section_id", "step_id")
#the keys of a section the app sets while it builds, they are not part of the course
sectionDrop = ("error", "queue_position", "planned_steps")


#every dict in a value that is an artifact reference, in the order they appear
def artifactRefs(value, found):
    if isinstance(value, list):
        for item in value:
            artifactRefs(item, found)
    elif isinstance(value, dict):
        art = value.get("artifact")
        if isinstance(art, dict) and "hash" in art:
            found.append(value)
        for key in value:
            if key != "artifact":
                artifactRefs(value[key], found)
    return found


#the ready sections of a page and the titles of the others
def readySections(page):
    keep = []
    skipped = []
    for sec in page.get("sections") or []:
        state = sec.get("status") or "ready"
        if state == "ready":
            keep.append(sec)
        else:
            skipped.append(sec.get("heading") or sec.get("id") or "a section")
    return keep, skipped


#reads one course out of the database
class CourseBuilder:

    def __init__(self, db, artifactStore, spaceId, partial=False):
        self.db = db
        self.store = artifactStore
        self.spaceId = spaceId
        self.partial = partial
        self.ids = IdMaps()
        self.warnings = []
        #asset sha256 to the path of its file on disk
        self.assets = {}
        self.artifacts = {}
        self.stored = {}

    #the whole course dict and the assets, ready for the packer
    def build(self):
        space = self.db.one("SELECT * FROM spaces WHERE id=?", (self.spaceId,))
        if space is None:
            raise ShareError("Course not found", 404)
        profile = loadJson(space["profile_json"], {}) or {}
        units = self.readyUnits()
        concepts = self.concepts()
        goals = self.goals()
        pages = self.pages(units)
        course = {
            "schemaVersion": schemaVersion,
            "course": self.header(space, profile),
            "units": self.unitList(units, pages),
            "goals": goals,
            "concepts": concepts,
            "edges": self.edges(),
            "questions": self.questions(),
            "exercises": self.exercises(),
            "sources": self.sources(units),
            "artifacts": self.artifactList(),
        }
        return course

    #the title, description and display facts of a course
    def header(self, space, profile):
        prefs = profile.get("prefs") or {}
        level = profile.get("level")
        if level not in ("beginner", "intermediate", "advanced"):
            level = "unknown"
        return {"title": space["title"], "description": space["goal"] or "", "subtitle": profile.get("subtitle") or "",
                "lead": profile.get("lead") or "", "subject": profile.get("subject") or "", "level": level,
                "codeLanguage": prefs.get("code_language") or ""}

    #the units that are written, a half built course is refused unless partial export was asked for
    def readyUnits(self):
        rows = self.db.all("SELECT * FROM units WHERE space_id=? ORDER BY position, id", (self.spaceId,))
        ready = []
        waiting = []
        for row in rows:
            if row["status"] == "ready" and row["page_json"]:
                ready.append(row)
            else:
                waiting.append(row["title"])
        if len(ready) == 0:
            raise ShareError("This course has no finished units to share yet", 409)
        if waiting and not self.partial:
            names = ", ".join(waiting[:5])
            raise ShareError(f"The course is still being built (not finished: {names}). Wait until it is finished "
                             "or export the finished part only.", 409, waiting)
        for name in waiting:
            self.warnings.append(f"Unit left out because it is not finished: {name}")
        for row in ready:
            self.ids.unit(row["id"])
        return ready

    #the page of each unit, cleaned through the page schema so only declared fields remain
    def pages(self, units):
        out = {}
        for row in units:
            page = loadJson(row["page_json"], {}) or {}
            clean = dropNones(cleanValue(unitPageSchema, page))
            keep, skipped = readySections(clean)
            if skipped and not self.partial:
                raise ShareError("The course is still being built (not finished: " + ", ".join(skipped[:5]) + ")",
                                 409, skipped)
            for name in skipped:
                self.warnings.append(f"Section left out because it is not finished: {name}")
            for sec in keep:
                self.pruneMissing(sec)
                for key in sectionDrop:
                    sec.pop(key, None)
                sec["status"] = "ready"
            clean["sections"] = keep
            out[row["id"]] = clean
        return out

    #true when a stored question exists and belongs to a concept that goes in the package
    def questionKnown(self, qid):
        row = self.db.one("SELECT concept_id FROM questions WHERE id=? AND space_id=?", (qid, self.spaceId))
        return row is not None and row["concept_id"] in self.ids.concepts

    #true when a stored exercise exists
    def exerciseKnown(self, xid):
        return self.db.one("SELECT 1 FROM exercises WHERE id=? AND space_id=?", (xid, self.spaceId)) is not None

    #take out the checks and exercises whose stored row is gone, a package must never point at nothing
    def pruneMissing(self, sec):
        dropped = 0
        if sec.get("questions"):
            kept = []
            for q in sec["questions"]:
                if self.questionKnown(q["id"]):
                    kept.append(q)
                else:
                    dropped += 1
            sec["questions"] = kept
        for step in sec.get("steps", []):
            blocks = []
            for block in step.get("blocks", []):
                q = block.get("question")
                x = block.get("exercise")
                if isinstance(q, dict) and not self.questionKnown(q["id"]):
                    dropped += 1
                elif isinstance(x, dict) and not self.exerciseKnown(x["id"]):
                    dropped += 1
                else:
                    blocks.append(block)
            step["blocks"] = blocks
        if dropped:
            self.warnings.append(f"{dropped} check or exercise left out of a section because its data was missing")

    #the units with their pages rewritten to package ids
    def unitList(self, units, pages):
        out = []
        for row in units:
            page = pages[row["id"]]
            self.mapPage(page)
            conceptIds = []
            for cid in loadJson(row["concept_ids_json"], []) or []:
                if isinstance(cid, str) and cid in self.ids.concepts:
                    conceptIds.append(self.ids.concepts[cid])
            goalIds = []
            for gid in loadJson(row["goal_ids_json"], []) or []:
                if isinstance(gid, str) and gid in self.ids.goals:
                    goalIds.append(self.ids.goals[gid])
            out.append({"id": self.ids.units[row["id"]], "title": row["title"], "short": row["short"] or "",
                        "kind": row["kind"] or "lesson", "summary": row["summary"] or "", "conceptIds": conceptIds,
                        "goalIds": goalIds, "page": page})
        return out

    #rewrite the ids and artifact references inside a page, in place
    def mapPage(self, page):
        for sec in page.get("sections", []):
            source = sec.get("source")
            if isinstance(source, dict):
                source["document_id"] = None
            for q in sec.get("questions") or []:
                self.mapQuestion(q)
            for step in sec.get("steps", []):
                if step.get("concept_id"):
                    step["concept_id"] = self.ids.concepts.get(step["concept_id"])
                for block in step.get("blocks", []):
                    if isinstance(block.get("question"), dict):
                        self.mapQuestion(block["question"])
                    if isinstance(block.get("exercise"), dict):
                        ex = block["exercise"]
                        ex["id"] = self.ids.exercise(ex["id"])
                        ex["concept_id"] = self.ids.concepts.get(ex.get("concept_id") or "", "")
        for ref in artifactRefs(page, []):
            self.mapArtifact(ref)

    #a public question of a page gets its package id
    def mapQuestion(self, q):
        q["id"] = self.ids.question(q["id"])
        q["concept_id"] = self.ids.concepts.get(q.get("concept_id") or "", "")

    #point an artifact reference at the package copy of its files, a missing artifact is cleared with a warning
    def mapArtifact(self, ref):
        art = ref["artifact"]
        files = art.get("files") or []
        key = canonicalJson([art.get("hash"), files])
        if key not in self.stored:
            self.stored[key] = self.collectArtifact(art.get("hash"), files)
        found = self.stored[key]
        if found is None:
            ref["artifact"] = None
            self.warnings.append("A picture made by a tool was left out because its files are missing")
            return
        ref["artifact"] = {"hash": found["id"], "files": found["names"]}

    #read the files of an artifact from the store, none when it is not there
    def collectArtifact(self, hashText, names):
        manifest = self.store.manifest(hashText)
        if manifest is None:
            return None
        listed = []
        for item in manifest.get("files", []):
            listed.append(item.get("name"))
        wanted = []
        for name in names or listed:
            if name in listed and os.path.splitext(name)[1].lower() not in videoSuffixes:
                wanted.append(name)
        records = []
        for name in sorted(wanted):
            path = self.store.filePath(hashText, name)
            if path is None or mimeFor(name) is None:
                continue
            with open(path, "rb") as f:
                data = f.read()
            digest = sha256Bytes(data)
            self.assets[digest] = path
            records.append({"name": name, "sha256": digest, "size": len(data), "mime": mimeFor(name)})
        if not records:
            return None
        names = []
        flat = []
        for r in records:
            names.append(r["name"])
            flat.append([r["name"], r["sha256"]])
        newId = sha256Bytes(canonicalJson(flat).encode("utf-8"))
        self.artifacts[newId] = {"id": newId, "files": records}
        return {"id": newId, "names": names}

    #the artifact records, sorted by id
    def artifactList(self):
        out = []
        for key in sorted(self.artifacts):
            out.append(self.artifacts[key])
        return out

    #the goals of the course in the order they were made
    def goals(self):
        out = []
        rows = self.db.all("SELECT * FROM goals WHERE space_id=? ORDER BY created_at, rowid", (self.spaceId,))
        for row in rows:
            unitIds = []
            for uid in loadJson(row["unit_ids_json"], []) or []:
                if uid in self.ids.units:
                    unitIds.append(self.ids.units[uid])
            out.append({"id": self.ids.goal(row["id"]), "title": row["title"], "kind": row["kind"] or "milestone",
                        "description": row["description"] or "", "weight": row["weight"], "unitIds": unitIds})
        return out

    #the concept map nodes, learner state like mastery is never read
    def concepts(self):
        rows = self.db.all("SELECT id, key, name, summary, difficulty, importance, bloom, origin, position, unit_id "
                           "FROM concepts WHERE space_id=? AND status='active' ORDER BY position, key",
                           (self.spaceId,))
        for row in rows:
            self.ids.concept(row["id"])
        out = []
        for row in rows:
            unitId = None
            if row["unit_id"] in self.ids.units:
                unitId = self.ids.units[row["unit_id"]]
            out.append({"id": self.ids.concepts[row["id"]], "key": row["key"], "name": row["name"],
                        "summary": row["summary"] or "", "difficulty": row["difficulty"],
                        "importance": row["importance"], "bloom": row["bloom"], "origin": row["origin"],
                        "position": row["position"], "unitId": unitId})
        return out

    #the prerequisite edges between the concepts above
    def edges(self):
        out = []
        rows = self.db.all("SELECT src, dst, kind, weight FROM concept_edges WHERE space_id=?", (self.spaceId,))
        for row in rows:
            if row["src"] in self.ids.concepts and row["dst"] in self.ids.concepts:
                out.append({"from": self.ids.concepts[row["src"]], "to": self.ids.concepts[row["dst"]],
                            "kind": row["kind"], "weight": row["weight"]})
        out.sort(key=edgeOrder)
        return out

    #the check questions the pages use, with their answers, never the attempts
    def questions(self):
        out = []
        for oldId in self.ids.questionOrder:
            row = self.db.one("SELECT * FROM questions WHERE id=? AND space_id=?", (oldId, self.spaceId))
            if row is None:
                continue
            stored = loadJson(row["data_json"], {}) or {}
            data = {}
            for key in questionKeys:
                if key in stored:
                    data[key] = stored[key]
            unitId = self.ids.units.get(stored.get("unit_id") or "", "")
            data["unit_id"] = unitId
            conceptId = self.ids.concepts.get(row["concept_id"])
            if conceptId is None:
                continue
            out.append({"id": self.ids.questions[oldId], "conceptId": conceptId, "type": row["qtype"],
                        "prompt": row["prompt"], "bloom": row["bloom"], "difficulty": row["difficulty"],
                        "data": data})
        return out

    #the exercises the pages use, with starter code, solution and tests, never the attempts
    def exercises(self):
        out = []
        for oldId in self.ids.exerciseOrder:
            row = self.db.one("SELECT * FROM exercises WHERE id=? AND space_id=?", (oldId, self.spaceId))
            if row is None:
                continue
            out.append({"id": self.ids.exercises[oldId], "unitId": self.ids.units.get(row["unit_id"]),
                        "conceptId": self.ids.concepts.get(row["concept_id"] or ""), "lang": row["lang"],
                        "title": row["title"], "prompt": row["prompt"], "starter": row["starter"] or "",
                        "solution": row["solution"] or "", "tests": loadJson(row["tests"], []) or [],
                        "testNames": loadJson(row["test_names_json"], []) or [],
                        "rubric": loadJson(row["rubric_json"], []) or [], "hint": row["hint"] or "",
                        "explanation": row["explanation"] or ""})
        return out

    #the references to the documents the course was made from, names and page ranges only, no document text
    def sources(self, units):
        found = {}
        order = []
        for row in units:
            unitId = self.ids.units[row["id"]]
            for ref in loadJson(row["source_refs_json"], []) or []:
                if not isinstance(ref, dict):
                    continue
                doc = self.db.one("SELECT id, filename, title, kind, pages FROM documents WHERE id=?",
                                  (ref.get("document_id"),))
                if doc is None:
                    continue
                if doc["id"] not in found:
                    found[doc["id"]] = {"title": doc["title"] or "", "filename": os.path.basename(doc["filename"]),
                                        "kind": doc["kind"] or "", "pages": doc["pages"] or 0, "refs": []}
                    order.append(doc["id"])
                found[doc["id"]]["refs"].append({"unitId": unitId, "pageStart": ref.get("page_start"),
                                                 "pageEnd": ref.get("page_end")})
        out = []
        for docId in order:
            item = found[docId]
            item["id"] = f"src{len(out) + 1}"
            out.append(item)
        return self.importedSources(units, out)

    #sources kept from an earlier import of this course go out again with it
    def importedSources(self, units, out):
        positions = {}
        for row in units:
            positions[row["position"]] = self.ids.units[row["id"]]
        rows = self.db.all("SELECT * FROM course_sources WHERE space_id=?", (self.spaceId,))
        rows.sort(key=sourceOrder)
        for row in rows:
            refs = []
            for ref in loadJson(row["refs_json"], []) or []:
                unitId = positions.get(ref.get("unit"))
                if unitId is not None:
                    refs.append({"unitId": unitId, "pageStart": ref.get("page_start"), "pageEnd": ref.get("page_end")})
            out.append({"id": f"src{len(out) + 1}", "title": row["title"], "filename": row["filename"],
                        "kind": row["kind"], "pages": row["pages"], "refs": refs})
        return out


#sort key of an edge
def edgeOrder(item):
    return (item["from"], item["to"], item["kind"])


#sort key of a stored source, by the number in its id
def sourceOrder(row):
    digits = ""
    for ch in row["source_id"]:
        if ch.isdigit():
            digits += ch
    return (int(digits or 0), row["source_id"])
