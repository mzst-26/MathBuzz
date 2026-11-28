#shared builders for the sharing tests, a seeded course with learner data, package editing helpers
import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

from learnanything.core.ids import now
from learnanything.db import Database
from learnanything.tools.artifacts import ArtifactStore

#a text put into every kind of private data, it must never appear in a package
marker = "PRIVATEMARK7731"
courseTitle = "Reinforcement learning basics"
pngBytes = b"\x89PNG\r\n\x1a\n" + b"fake-png-body" * 20


#a temporary folder removed when the test ends
def tempDir(test):
    folder = tempfile.mkdtemp(prefix="la-share-")
    test.addCleanup(shutil.rmtree, folder, True)
    return Path(folder)


#a database and data folder for a test
def makeDb(test):
    folder = tempDir(test)
    db = Database(folder / "data" / "app.db")
    test.addCleanup(db.close)
    return db, folder / "data"


#a tool artifact with a picture and a video, returns its hash
def seedArtifact(dataDir, hashText):
    work = Path(tempfile.mkdtemp(prefix="la-art-"))
    try:
        (work / "plot.png").write_bytes(pngBytes)
        (work / "clip.mp4").write_bytes(b"video-bytes-" + marker.encode())
        store = ArtifactStore(Path(dataDir) / "artifacts")
        store.save(hashText, [work / "plot.png", work / "clip.mp4"], {"tool": "x"})
    finally:
        shutil.rmtree(work, True)
    return hashText


#the page of one unit with a check, an exercise, a picture visual and a text visual
def makePage(conceptId, questionId, exerciseId, artHash, docId):
    check = {"id": questionId, "type": "mcq", "prompt": "What is a reward?", "options": ["A signal", "A state"],
             "bloom": "understand", "difficulty": "easy", "has_hint": True, "concept_id": conceptId}
    exercise = {"id": exerciseId, "title": "Compute a return", "prompt": "Write return(rs, g).", "lang": "python",
                "starter": "def ret(rs, g):\n    pass\n", "runnable": True, "test_names": ["basic"],
                "has_hint": True, "concept_id": conceptId}
    picture = {"kind": "artifact", "title": "Reward plot", "caption": "A plot", "tool": "x",
               "artifact": {"hash": artHash, "files": ["plot.png", "clip.mp4"]}}
    cards = {"kind": "cards", "title": "Parts", "cards": [{"title": "Agent", "text": "Acts"}]}
    steps = [{"id": "s1", "level": "simple", "title": "Rewards", "concept_id": conceptId, "key_ideas": ["reward"],
              "blocks": [{"type": "md", "text": "A reward is a number the agent gets."},
                         {"type": "visual", "visual": picture}, {"type": "check", "question": check}]},
             {"id": "s2", "level": "building", "title": "Returns", "concept_id": conceptId, "key_ideas": [],
              "blocks": [{"type": "equation", "tex": "G=\\sum r_t"}, {"type": "visual", "visual": cards},
                         {"type": "exercise", "exercise": exercise}]}]
    section = {"id": "rewards", "nav": "Rewards", "kind": "teach", "heading": "Rewards", "lead": "Start here",
               "source": {"label": "Notes p.2", "document_id": docId, "page": 2}, "steps": steps,
               "status": "ready", "summary": "rewards"}
    return {"title": "Rewards", "lead": "About rewards", "tags": [{"text": "source", "kind": "source"}],
            "sections": [section]}


#seed a full course and every kind of private data, returns the ids
def seedCourse(db, dataDir, title=courseTitle, learnerData=True):
    sid = "space0000000001"
    stamp = now()
    db.execute("INSERT INTO spaces(id, title, goal, profile_json, created_at, updated_at) VALUES (?,?,?,?,?,?)",
               (sid, title, "Learn the basics of RL", json.dumps({
                   "module": True, "request": marker + " private request", "prefs": {"code_language": "python",
                   "deadline": "2027-01-01"}, "level": "beginner", "subtitle": "Sub", "lead": "Lead",
                   "subject": "ai", "build": {"state": "ready", "error": ""}, "secretSetting": marker}), stamp, stamp))
    db.execute("INSERT INTO documents(id, space_id, filename, kind, size, sha256, status, pages, title, summary, "
               "created_at) VALUES ('doc1',?,?,?,?,?,?,?,?,?,?)", (sid, "notes.pdf", "pdf", 10, "ab", "ready", 12,
                                                                   "RL notes", marker + " summary", stamp))
    db.execute("INSERT INTO chunks(space_id, document_id, ordinal, text, tokens) VALUES (?,?,?,?,?)",
               (sid, "doc1", 0, marker + " chunk text", 3))
    art = seedArtifact(dataDir, "a" * 64)
    conceptIds = ["conceptaaaaaaaa1", "conceptbbbbbbbb2"]
    db.execute("INSERT INTO units(id, space_id, position, title, short, kind, summary, status, progress, page_json, "
               "outline_json, concept_ids_json, goal_ids_json, document_ids_json, source_refs_json, studied, "
               "instructions, created_at, updated_at) VALUES (?,?,1,'Rewards','R','lesson','About rewards','ready',1,"
               "?,?,?,?,?,?,1,?,?,?)",
               ("unitaaaaaaaaaa01", sid, json.dumps(makePage(conceptIds[0], "qqqq000000000001", "xxxx000000000001",
                                                             art, "doc1")),
                json.dumps({"note": marker + " outline"}), json.dumps(conceptIds), json.dumps(["goalaaaaaaaaaa01"]),
                json.dumps(["doc1"]), json.dumps([{"document_id": "doc1", "page_start": 1, "page_end": 4}]),
                marker + " instruction", stamp, stamp))
    db.execute("INSERT INTO units(id, space_id, position, title, short, kind, summary, status, page_json, "
               "created_at, updated_at) VALUES ('unitbbbbbbbbbb02',?,2,'Returns','T','lesson','About returns','ready',"
               "?,?,?)", (sid, json.dumps({"title": "Returns", "lead": "Lead", "sections": [{
                   "id": "ret", "nav": "Returns", "kind": "teach", "heading": "Returns", "steps": [],
                   "status": "ready"}]}), stamp, stamp))
    db.execute("INSERT INTO goals(id, space_id, title, kind, description, weight, due_at, status, unit_ids_json, "
               "created_at) VALUES ('goalaaaaaaaaaa01',?,'Know rewards','milestone','Understand', 1.0, ?, 'done',?,?)",
               (sid, stamp + 999999, json.dumps(["unitaaaaaaaaaa01"]), stamp))
    for i in range(2):
        db.execute("INSERT INTO concepts(id, space_id, name, key, summary, difficulty, importance, bloom, origin, "
                   "position, unit_id, created_at) VALUES "
                   "(?,?,?,?,?,0.3,0.6,'understand','goal',?,'unitaaaaaaaaaa01',?)",
                   (conceptIds[i], sid, f"Concept {i}", f"concept-{i}", f"About {i}", i, stamp))
    db.execute("INSERT INTO concept_edges(space_id, src, dst, kind, weight) VALUES (?,?,?,'prereq',1)",
               (sid, conceptIds[0], conceptIds[1]))
    qdata = {"type": "mcq", "prompt": "What is a reward?", "options": [{"text": "A signal", "correct": True,
             "misconception": "", "feedback": ""}, {"text": "A state", "correct": False, "misconception": "mixes up",
             "feedback": "no"}], "correct_index": 0, "answer": "", "tolerance": 0, "rubric": [], "hint": "think",
             "explanation": "a number", "why_right": "number", "bloom": "understand", "difficulty": "easy",
             "purpose": "check", "unit_id": "unitaaaaaaaaaa01", "section_id": "rewards", "step_id": "s1",
             "sources": [{"private": marker}]}
    db.execute("INSERT INTO questions(id, space_id, concept_id, qtype, prompt, data_json, bloom, difficulty, "
               "created_at) VALUES ('qqqq000000000001',?,?,'mcq','What is a reward?',?,'understand',0.2,?)",
               (sid, conceptIds[0], json.dumps(qdata), stamp))
    db.execute("INSERT INTO exercises(id, space_id, unit_id, concept_id, lang, title, prompt, starter, solution, "
               "tests, test_names_json, rubric_json, hint, explanation, created_at) VALUES "
               "('xxxx000000000001',?,'unitaaaaaaaaaa01',?,'python','Compute a return','Write return(rs, g).',"
               "'def ret(rs, g):\\n    pass\\n','def ret(rs, g):\\n    return 1\\n',?,?,?,'hint','why',?)",
               (sid, conceptIds[0], json.dumps(["assert ret([1],0.5)==1"]), json.dumps(["basic"]),
                json.dumps(["solves it"]), stamp))
    if learnerData:
        seedLearner(db, sid, conceptIds, stamp)
    return {"spaceId": sid, "art": art}


#chats, memory, progress, feedback, videos, revisions, notes and events that must never travel
def seedLearner(db, sid, conceptIds, stamp):
    unit = "unitaaaaaaaaaa01"
    db.execute("INSERT INTO messages(id, space_id, role, content, created_at) VALUES ('m1',?,'user',?,?)",
               (sid, marker + " chat", stamp))
    db.execute("INSERT INTO tutor_memory(id, space_id, kind, text, created) VALUES ('tm1',?,'note',?,?)",
               (sid, marker + " memory", stamp))
    db.execute("INSERT INTO mastery(concept_id, space_id, theta, attempts, correct) VALUES (?,?,0.9,5,4)",
               (conceptIds[0], sid))
    db.execute("INSERT INTO misconceptions(id, space_id, concept_id, description, evidence, created_at) "
               "VALUES ('mc1',?,?,?,?,?)", (sid, conceptIds[0], marker + " misconception", "e", stamp))
    db.execute("INSERT INTO attempts(id, space_id, question_id, concept_id, response, score, created_at) "
               "VALUES ('at1',?,'qqqq000000000001',?,?,1,?)", (sid, conceptIds[0], marker + " answer", stamp))
    db.execute("INSERT INTO exercise_attempts(id, space_id, exercise_id, code, passed, ran, score, created_at) "
               "VALUES ('ea1',?,'xxxx000000000001',?,1,1,1,?)", (sid, marker + " code", stamp))
    db.execute("INSERT INTO step_events(id, space_id, unit_id, step_id, kind, value, text, created_at) "
               "VALUES ('se1',?,?,'s1','note','',?,?)", (sid, unit, marker + " note", stamp))
    db.execute("INSERT INTO events(space_id, kind, payload_json, created_at) VALUES (?,?,?,?)",
               (sid, "engagement", json.dumps({"text": marker}), stamp))
    db.execute("INSERT INTO section_revisions(id, space_id, unit_id, section_id, rev, page_section_json, pass_kind, "
               "summary, created_at) VALUES ('rv1',?,?,'rewards',1,?,'explain',?,?)",
               (sid, unit, json.dumps({"x": marker}), marker + " revision", stamp))
    db.execute("INSERT INTO videos(id, space_id, unit_id, section_id, target, scope, version, message, created_at, "
               "updated_at) VALUES ('vd1',?,?,'rewards','rewards','section',1,?,?,?)",
               (sid, unit, marker + " video", stamp, stamp))
    db.execute("INSERT INTO jobs(id, space_id, kind, status, progress, message, created_at, updated_at) "
               "VALUES ('jb1',?,'refine','done',1,?,?,?)", (sid, marker + " job", stamp, stamp))
    db.execute("INSERT INTO meta(key, value) VALUES ('secretSetting', ?) ON CONFLICT(key) DO NOTHING", (marker,))


#every file of a package as a dict of name and bytes
def readZip(path):
    out = {}
    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            out[info.filename] = zf.read(info)
    return out


#write a zip from a dict of name and bytes, extra options per entry by name
def writeZip(path, files, modes=None):
    modes = modes or {}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in files:
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            #rule 0: zipfile names these attributes
            info.compress_type = zipfile.ZIP_DEFLATED
            #rule 0: zipfile names these attributes
            info.external_attr = modes.get(name, 0o100644) << 16
            zf.writestr(info, files[name])


#the same package with one file replaced
def tampered(src, dst, name, data):
    files = readZip(src)
    files[name] = data
    writeZip(dst, files)


def exists(path):
    return os.path.exists(path)


#a package written by hand from a course dict and assets (name to bytes), hashes made right unless told otherwise
def craftPackage(path, course, assets=None, manifestExtra=None, extraFiles=None, modes=None):
    from learnanything.sharing.common import fingerprintOf
    from learnanything.sharing.common import sha256Bytes
    assets = assets or {}
    courseBytes = json.dumps(course).encode("utf-8")
    records = [{"path": "course.json", "sha256": sha256Bytes(courseBytes), "size": len(courseBytes),
                "kind": "course"}]
    files = {"course.json": courseBytes}
    for name in assets:
        records.append({"path": name, "sha256": sha256Bytes(assets[name]), "size": len(assets[name]),
                        "kind": "asset"})
        files[name] = assets[name]
    manifest = {"format": "learn-anything.course", "packageVersion": 1, "schemaVersion": course["schemaVersion"],
                "courseId": "11111111-2222-4333-8444-555555555555", "title": course["course"].get("title", "x"),
                "createdAt": 1.0, "fingerprint": fingerprintOf(records), "files": records}
    manifest.update(manifestExtra or {})
    files["manifest.json"] = json.dumps(manifest).encode("utf-8")
    for name in extraFiles or {}:
        files[name] = extraFiles[name]
    writeZip(path, files, modes)
    return files


#the smallest valid course
def tinyCourse(title="Tiny"):
    page = {"title": "U", "lead": "l", "sections": [{"id": "a", "nav": "A", "kind": "teach", "heading": "A",
                                                       "steps": [], "status": "ready"}]}
    return {"schemaVersion": 1, "course": {"title": title}, "units": [{"id": "u1", "title": "U", "page": page}]}


#the names of the entries of a zip that start with assets
def assetNames(files):
    names = []
    for name in sorted(files):
        if name.startswith("assets/"):
            names.append(name)
    return names


#the files of a zip held in memory as a dict of name and bytes
def readZipBytes(data):
    import io
    out = {}
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for name in zf.namelist():
            out[name] = zf.read(name)
    return out
