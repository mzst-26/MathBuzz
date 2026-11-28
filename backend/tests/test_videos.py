#explainer videos, the api, the pipeline, edits, cancel, restart, the validators and the migration
import json
import re
import sqlite3
import time
import unittest
from unittest import mock

from testing import makeClient
from testing import makeSettings
from testing import tempFolder

from videohelp import Recorder
from videohelp import VideoCase
from videohelp import make
from videohelp import readyUnit
from videohelp import teach
from videohelp import vdb
from videohelp import waitVideo

from learnanything.ai.fake import FakeProvider
from learnanything.db import migrations
from learnanything.db.store import Database
from learnanything.orchestrator.video_facts import contentUnits
from learnanything.orchestrator.video_numbers import Allowed
from learnanything.orchestrator.video_numbers import badNumbers
from learnanything.orchestrator.video_numbers import echoesNote
from learnanything.orchestrator.video_numbers import numberAllowed
from learnanything.orchestrator.videos import Facts
from learnanything.orchestrator.videos import Recipes
from learnanything.orchestrator.videos import autoPlan
from learnanything.orchestrator.videos import fallbackCandidates
from learnanything.orchestrator.videos import sceneIssues

class TestPipeline(VideoCase):

    def testSectionVideoIsPlannedThenScenesArriveOneByOne(self):
        uid, u = readyUnit(self.client)
        sec = teach(u)
        self.provider.videoDelay = 0.15
        j = make(self.client, uid, scope="section", section_id=sec["id"])
        self.assertEqual(j["version"], 1)
        self.assertEqual(j["status"], "queued")
        seen = []
        v = waitVideo(self.client, j["id"], record=seen)
        self.assertEqual(v["status"], "done", v)
        rank = {"queued": 0, "planning": 1, "writing": 2, "done": 3}
        ranks = []
        for s in seen:
            ranks.append(rank[s[0]])
        self.assertEqual(ranks, sorted(ranks))
        self.assertIn(2, ranks)
        #scenes became ready progressively, scene 1 was ready while the job was still writing
        readies = []
        for s in seen:
            if s[0] == "writing":
                readies.append(s[1])
        self.assertEqual(readies, sorted(readies))
        partial = False
        for r in readies:
            if 0 < r < v["scene_total"]:
                partial = True
        self.assertTrue(partial)
        self.assertTrue(3 <= v["scene_total"] <= 6)
        self.assertEqual(v["scenes_ready"], v["scene_total"])
        self.assertTrue(v["plan"]["hook"])
        self.assertTrue(2 <= len(v["plan"]["takeaways"]) <= 3)
        sources = []
        for sc in v["scenes"]:
            self.assertEqual(sc["status"], "ready")
            self.assertTrue(sc["slots"])
            self.assertTrue(sc["says"])
            self.assertIn(sc["source"], ("recipe", "fallback"))
            self.assertIn(sc["recipe"], Recipes().ids())
            sources.append(sc["source"])
        self.assertIn("recipe", sources)
        #the planner saw the content of the section, fenced as data
        planPrompt = None
        for p in self.provider.prompts:
            if p[0] == "VideoPlan":
                planPrompt = p
                break
        self.assertIn("<<<CONTENT-", planPrompt[2])
        self.assertIn(sec["steps"][0]["id"], planPrompt[2])
        lst = self.client.get(f"/api/units/{uid}/videos").json()
        self.assertEqual(lst["videos"][0]["section_id"], sec["id"])
        self.assertEqual(lst["videos"][0]["versions"][0]["status"], "done")

    def testStepVideoHasOneToThreeScenes(self):
        uid, u = readyUnit(self.client)
        sec = teach(u)
        st = sec["steps"][1]
        j = make(self.client, uid, scope="step", section_id=sec["id"], step_id=st["id"])
        v = waitVideo(self.client, j["id"])
        self.assertEqual(v["status"], "done")
        self.assertEqual(v["scope"], "step")
        self.assertEqual(v["step_id"], st["id"])
        self.assertTrue(1 <= v["scene_total"] <= 3)
        #a section video and a step video are versioned separately
        lst = self.client.get(f"/api/units/{uid}/videos").json()["videos"]
        targets = set()
        for g in lst:
            targets.add(g["target"])
        self.assertEqual(targets, {f"{sec['id']}/{st['id']}"})

    def testFailedFillsFallBackToPageContent(self):
        uid, u = readyUnit(self.client)
        sec = teach(u)
        self.provider.videoBadScenes = True
        v = waitVideo(self.client, make(self.client, uid, scope="section", section_id=sec["id"])["id"])
        self.assertEqual(v["status"], "done")
        nar = []
        for sc in v["scenes"]:
            if sc["status"] == "ready":
                self.assertEqual(sc["source"], "fallback")
                nar.append(sc["narration"])
        self.assertGreaterEqual(v["scenes_ready"], 1)
        #no two scenes say the same thing
        self.assertEqual(len(set(nar)), len(nar))
        row = vdb(self.client).one("SELECT issues_json FROM video_scenes WHERE video_id=? AND idx=0", (v["id"],))
        self.assertTrue(json.loads(row["issues_json"]), "the rejected model tries are kept for diagnosis")

    def testFailedPlanFallsBackToThePageStructure(self):
        uid, u = readyUnit(self.client)
        self.provider.videoBadPlan = True
        v = waitVideo(self.client, make(self.client, uid, scope="section", section_id=teach(u)["id"])["id"])
        self.assertEqual(v["status"], "done")
        self.assertEqual(v["plan"]["by"], "page")
        self.assertGreaterEqual(v["scene_total"], 1)

    def testDuplicateRequestReturnsTheJobInProgress(self):
        uid, u = readyUnit(self.client)
        sec = teach(u)
        self.provider.videoDelay = 0.2
        a = make(self.client, uid, scope="section", section_id=sec["id"])
        b = make(self.client, uid, scope="section", section_id=sec["id"])
        self.assertEqual(b["id"], a["id"])
        self.assertIs(b["existing"], True)
        self.client.post(f"/api/videos/{a['id']}/cancel")


class TestEdits(VideoCase):

    def testFixEditRegeneratesOnlyTheFlaggedScene(self):
        uid, u = readyUnit(self.client)
        sec = teach(u)
        v1 = waitVideo(self.client, make(self.client, uid, scope="section", section_id=sec["id"])["id"])
        note = "I did not understand the second scene at all, please draw it differently"
        j = make(self.client, uid, scope="section", section_id=sec["id"], kind="edit", mode="fix", base_version=1,
                 scene_index=1, note=note)
        self.assertEqual(j["version"], 2)
        v2 = waitVideo(self.client, j["id"])
        self.assertEqual(v2["status"], "done")
        self.assertEqual(v2["kind"], "edit")
        self.assertEqual(v2["base_version"], 1)
        db = vdb(self.client)
        a = {}
        for r in db.all("SELECT * FROM video_scenes WHERE video_id=?", (v1["id"],)):
            a[r["idx"]] = r
        b = {}
        for r in db.all("SELECT * FROM video_scenes WHERE video_id=?", (v2["id"],)):
            b[r["idx"]] = r
        self.assertEqual(a.keys(), b.keys())
        for i in a:
            if i == 1:
                self.assertEqual(b[i]["kept"], 0)
                self.assertNotEqual(b[i]["narration"], a[i]["narration"])
                continue
            self.assertEqual(b[i]["kept"], 1)
            for col in ("recipe", "slots_json", "narration", "says_json", "title", "spec_source"):
                self.assertEqual(b[i][col], a[i][col], (i, col))
        planOne = db.one("SELECT plan_json FROM videos WHERE id=?", (v1["id"],))["plan_json"]
        planTwo = db.one("SELECT plan_json FROM videos WHERE id=?", (v2["id"],))["plan_json"]
        self.assertEqual(planTwo, planOne)
        #the note reached the model as fenced untrusted data with directives, and was never spoken
        fixPrompts = []
        for p in self.provider.prompts:
            if p[0] == "VideoScene" and "<<<NOTE-" in p[2]:
                fixPrompts.append(p)
        self.assertTrue(fixPrompts)
        for p in fixPrompts:
            self.assertEqual(p[2].count(note), 1)
            self.assertIn("NEVER quote", p[2])
        for sc in v2["scenes"]:
            self.assertFalse(echoesNote(sc["narration"], note))
        lst = self.client.get(f"/api/units/{uid}/videos").json()["videos"][0]
        versions = []
        for x in lst["versions"]:
            versions.append(x["version"])
        self.assertEqual(versions, [1, 2])

    def testNewEditReplansEveryScene(self):
        uid, u = readyUnit(self.client)
        sec = teach(u)
        v1 = waitVideo(self.client, make(self.client, uid, scope="section", section_id=sec["id"])["id"])
        again = make(self.client, uid, scope="section", section_id=sec["id"], kind="edit", mode="new",
                     base_version=1, note="too slow")
        v2 = waitVideo(self.client, again["id"])
        self.assertEqual(v2["status"], "done")
        self.assertEqual(v2["mode"], "new")
        for sc in v2["scenes"]:
            self.assertFalse(sc["kept"])
        plans = []
        for p in self.provider.prompts:
            if p[0] == "VideoPlan":
                plans.append(p)
        self.assertEqual(len(plans), 2)
        self.assertIn("This is a NEW version", plans[1][2])
        #the earlier titles are model written, they reach the prompt fenced as data, one per line
        earlier = re.search(r"<<<(EARLIER-[0-9a-f]{8})\n(.*?)\n\1>>>", plans[1][2], re.S)
        self.assertTrue(earlier)
        lines = earlier.group(2).split("\n")
        oldTitles = []
        for s in v1["plan"]["scenes"]:
            self.assertIn(s["title"], lines)
            oldTitles.append(s["title"])
        newTitles = []
        for s in v2["plan"]["scenes"]:
            newTitles.append(s["title"])
        self.assertNotEqual(newTitles, oldTitles)

    def testFeedback(self):
        uid, u = readyUnit(self.client)
        v = waitVideo(self.client, make(self.client, uid, scope="section", section_id=teach(u)["id"])["id"])
        r = self.client.post(f"/api/videos/{v['id']}/feedback", json={"rating": "up"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["feedback"], "up")
        self.assertEqual(self.client.get(f"/api/videos/{v['id']}").json()["feedback"], "up")
        r = self.client.post(f"/api/videos/{v['id']}/feedback", json={"rating": "down", "note": "x" * 120})
        self.assertEqual(r.status_code, 200)
        row = vdb(self.client).one("SELECT feedback FROM videos WHERE id=?", (v["id"],))
        self.assertEqual(row["feedback"], "down")
        count = vdb(self.client).one("SELECT COUNT(*) AS n FROM events WHERE kind='video_feedback'")["n"]
        self.assertEqual(count, 2)
        bad = self.client.post(f"/api/videos/{v['id']}/feedback", json={"rating": "meh"})
        self.assertEqual(bad.status_code, 422)
        long = self.client.post(f"/api/videos/{v['id']}/feedback", json={"rating": "up", "note": "x" * 501})
        self.assertEqual(long.status_code, 422)


class TestCancel(VideoCase):

    def testCancelStopsTheJobAndTheQueueMovesOn(self):
        uid, u = readyUnit(self.client)
        sec = teach(u)
        self.provider.videoDelay = 0.3
        a = make(self.client, uid, scope="section", section_id=sec["id"])
        b = make(self.client, uid, scope="step", section_id=sec["id"], step_id=sec["steps"][0]["id"])
        deadline = time.time() + 20
        while self.client.get(f"/api/videos/{a['id']}").json()["status"] != "writing":
            self.assertLess(time.time(), deadline)
            time.sleep(0.02)
        r = self.client.post(f"/api/videos/{a['id']}/cancel")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "cancelled")
        va = self.client.get(f"/api/videos/{a['id']}").json()
        self.assertEqual(va["status"], "cancelled")
        nReady = va["scenes_ready"]
        vb = waitVideo(self.client, b["id"])
        self.assertEqual(vb["status"], "done")
        #nothing more was written
        self.assertEqual(self.client.get(f"/api/videos/{a['id']}").json()["scenes_ready"], nReady)
        again = self.client.post(f"/api/videos/{a['id']}/cancel").json()
        self.assertEqual(again["status"], "cancelled")
        #cancelled versions are not listed
        lst = self.client.get(f"/api/units/{uid}/videos").json()["videos"]
        for g in lst:
            for x in g["versions"]:
                self.assertNotEqual(x["status"], "cancelled")


class TestRestart(unittest.TestCase):

    def testInterruptedJobResumesAfterARestart(self):
        settings = makeSettings(tempFolder(self))
        prov = FakeProvider()
        with makeClient(settings, prov) as c:
            uid, u = readyUnit(c)
            sec = teach(u)
            prov.videoDelay = 0.4
            vid = make(c, uid, scope="section", section_id=sec["id"])["id"]
            deadline = time.time() + 30
            while True:
                v = c.get(f"/api/videos/{vid}").json()
                if v["status"] == "writing" and v["scenes_ready"] >= 1:
                    break
                self.assertLess(time.time(), deadline)
                time.sleep(0.02)
            before = {}
            sql = "SELECT idx, slots_json FROM video_scenes WHERE video_id=? AND status='ready'"
            for r in vdb(c).all(sql, (vid,)):
                before[r["idx"]] = r["slots_json"]
        #the app stopped in the middle of the job, the row still says writing
        raw = sqlite3.connect(settings.dbPath())
        state = raw.execute("SELECT status FROM videos WHERE id=?", (vid,)).fetchone()[0]
        self.assertIn(state, ("writing", "planning"))
        raw.close()
        with makeClient(settings, FakeProvider()) as c2:
            v = waitVideo(c2, vid)
            self.assertEqual(v["status"], "done")
            self.assertEqual(v["scenes_ready"], v["scene_total"])
            after = {}
            for r in vdb(c2).all("SELECT idx, slots_json FROM video_scenes WHERE video_id=?", (vid,)):
                after[r["idx"]] = r["slots_json"]
            #finished scenes were kept and not made again
            for i in before:
                self.assertEqual(after[i], before[i])


class TestRequests(VideoCase):

    def post(self, uid, body):
        return self.client.post(f"/api/units/{uid}/videos", json=body)

    def testInputValidationAndOwnership(self):
        uid, u = readyUnit(self.client)
        sec = teach(u)
        quiz = None
        for s in u["page"]["sections"]:
            if s["kind"] == "quiz":
                quiz = s
        sid = sec["id"]
        self.assertEqual(self.post(uid, {"scope": "chapter", "section_id": sid}).status_code, 422)
        self.assertEqual(self.post(uid, {"scope": "section"}).status_code, 422)
        self.assertEqual(self.post(uid, {"scope": "section", "section_id": "../etc"}).status_code, 422)
        self.assertEqual(self.post(uid, {"scope": "step", "section_id": sid}).status_code, 422)
        self.assertEqual(self.post(uid, {"scope": "section", "section_id": sid, "note": "x" * 501}).status_code, 422)
        self.assertEqual(self.post(uid, {"scope": "section", "section_id": sid, "extra": 1}).status_code, 422)
        self.assertEqual(self.post(uid, {"scope": "section", "section_id": "nope"}).status_code, 404)
        self.assertEqual(self.post(uid, {"scope": "step", "section_id": sid, "step_id": "s999"}).status_code, 404)
        self.assertEqual(self.post("nounit", {"scope": "section", "section_id": sid}).status_code, 404)
        self.assertEqual(self.post(uid, {"scope": "section", "section_id": quiz["id"]}).status_code, 409)
        #edits need an existing finished base version and a scene that exists
        edit = {"scope": "section", "section_id": sid, "kind": "edit", "mode": "fix"}
        self.assertEqual(self.post(uid, edit).status_code, 422)
        self.assertEqual(self.post(uid, dict(edit, base_version=7, scene_index=0)).status_code, 404)
        v = waitVideo(self.client, make(self.client, uid, scope="section", section_id=sid)["id"])
        self.assertEqual(self.post(uid, dict(edit, base_version=1, scene_index=v["scene_total"])).status_code, 422)
        self.assertEqual(self.post(uid, dict(edit, base_version=1)).status_code, 422)
        self.assertEqual(self.client.get("/api/videos/nope").status_code, 404)
        self.assertEqual(self.client.post("/api/videos/nope/cancel").status_code, 404)
        self.assertEqual(self.client.post("/api/videos/nope/feedback", json={"rating": "up"}).status_code, 404)
        #a section that is still being written cannot have a video yet
        db = vdb(self.client)
        page = json.loads(db.one("SELECT page_json FROM units WHERE id=?", (uid,))["page_json"])
        for state in ("generating", "planned", "writing"):
            page["sections"][0]["status"] = state
            db.execute("UPDATE units SET page_json=? WHERE id=?", (json.dumps(page), uid))
            body = {"scope": "section", "section_id": page["sections"][0]["id"]}
            self.assertEqual(self.post(uid, body).status_code, 409, state)
        #a space from before modules answers 409 legacy on every video endpoint
        sp = db.one("SELECT space_id FROM units WHERE id=?", (uid,))["space_id"]
        prof = json.loads(db.one("SELECT profile_json FROM spaces WHERE id=?", (sp,))["profile_json"])
        prof.pop("module", None)
        db.execute("UPDATE spaces SET profile_json=? WHERE id=?", (json.dumps(prof), sp))
        self.assertEqual(self.post(uid, {"scope": "section", "section_id": sid}).status_code, 409)
        self.assertEqual(self.client.get(f"/api/videos/{v['id']}").status_code, 409)
        self.assertEqual(self.client.get(f"/api/units/{uid}/videos").status_code, 409)
        #the security middleware guards these routes like every other
        wrong = self.client.get(f"/api/videos/{v['id']}", headers={"x-la-token": "wrong"})
        self.assertIn(wrong.status_code, (401, 403))


#facts for a one step content
def stepFacts(text, scope="section"):
    units = [{"uid": "s1", "kind": "step", "title": "Means", "text": text, "step": "s1"}]
    return Facts(scope, "Means", "Means", "U", "M", "", units, text, text, Allowed(text), set())


class TestValidators(unittest.TestCase):

    def testNumberGrounding(self):
        a = Allowed("The mean of 3 and 5 is 4. The probability is 0.4897, about 95% of runs, and 1/3 of the time. "
                    "10,000 rows.")
        for ok in ("4", "0.49", "0.4897", "49%", "95%", "0.95", "1/3", "0.333", "10,000", "10000", "3"):
            self.assertTrue(numberAllowed(ok, a), ok)
        for bad in ("42", "0.6", "0.48", "7", "96%"):
            self.assertFalse(numberAllowed(bad, a), bad)
        self.assertEqual(badNumbers("Add 3 and 5 to get 8 and then 4.", a), ["8"])

    def testSceneValidatorRejectsInventedNumbersSymbolsAndNoteEcho(self):
        rec = Recipes()
        f = stepFacts("The mean of 3 and 5 is 4. Add the two numbers and halve the total to get the middle value.")
        good = {"pic": "calculator", "headline": "The mean", "detail": "",
                "say_main": "Add the two numbers and halve the total.", "say_detail": "The mean of 3 and 5 is 4."}
        self.assertEqual(sceneIssues(rec, f, "key-point", good)[0], [])
        bad = dict(good, say_detail="The mean of 3 and 5 is 42.")
        self.assertIn("not in the content", " ".join(sceneIssues(rec, f, "key-point", bad)[0]))
        sym = dict(good, say_main="Add them, then x̄ equals the total over two.")
        self.assertTrue(sceneIssues(rec, f, "key-point", sym)[0])
        lab = dict(good, headline="Mean is 17")
        self.assertIn("not in the content", " ".join(sceneIssues(rec, f, "key-point", lab)[0]))
        note = "please explain the halving part much more slowly"
        echo = dict(good, say_detail="Please explain the halving part much more slowly, says the student.")
        self.assertIn("feedback", " ".join(sceneIssues(rec, f, "key-point", echo, note)[0]))
        off = dict(good, say_main="Quantum chromodynamics describes gluons binding hadrons inside nuclei forever.",
                   say_detail="Strange quarks carry flavour charges between baryons and mesons.")
        self.assertIn("not about this content", " ".join(sceneIssues(rec, f, "key-point", off)[0]))


class TestFallbacks(VideoCase):

    def testFallbacksAndAutoPlanUseOnlyPageContent(self):
        uid, u = readyUnit(self.client)
        rec = Recipes()
        sec = teach(u)
        units = contentUnits(sec)
        for un in units:
            if un["kind"] == "check":
                self.assertNotIn("options", un)
        parts = []
        for x in units:
            parts.append(x.get("text", "") + " " + x.get("say", ""))
        text = "\n".join(parts)
        lead = sec.get("lead", "")
        f = Facts("section", sec["heading"], sec["heading"], "U", "M", lead, units, text, text + lead, Allowed(text),
                  set())
        p = autoPlan(rec, f)
        self.assertTrue(1 <= len(p["scenes"]) <= 6)
        self.assertTrue(p["hook"])
        self.assertGreaterEqual(len(p["takeaways"]), 2)
        cands = fallbackCandidates(rec, f, {"title": "The equation", "recipe": "formula-callouts", "uses": []})
        self.assertTrue(cands)
        passing = 0
        for c in cands:
            if not sceneIssues(rec, f, c[0], c[1])[0]:
                passing += 1
        self.assertGreater(passing, 0)


class TestMigration(unittest.TestCase):

    def testMigrationThreeToFourUpgradeAndRollback(self):
        p = tempFolder(self) / "v3.db"
        scripts = list(migrations.migrationScripts)
        c = sqlite3.connect(p)
        c.execute("PRAGMA foreign_keys=ON")
        for i in range(3):
            c.executescript("BEGIN;" + scripts[i] + f"; PRAGMA user_version = {i + 1}; COMMIT;")
        t = time.time()
        c.execute("INSERT INTO spaces(id,title,goal,profile_json,created_at,updated_at) "
                  "VALUES ('m1','M','g','{\"module\":true}',?,?)", (t, t))
        c.execute("INSERT INTO units(id,space_id,position,title,created_at,updated_at) VALUES ('u1','m1',0,'Unit',?,?)",
                  (t, t))
        c.commit()
        c.close()
        #a failing migration four leaves the database at three, untouched
        broken = scripts[:3] + [scripts[3] + "\nCREATE TABLE oops this is not sql;"]
        with mock.patch.object(migrations, "migrationScripts", broken):
            with self.assertRaises(sqlite3.OperationalError):
                Database(p)
        raw = sqlite3.connect(p)
        self.assertEqual(raw.execute("PRAGMA user_version").fetchone()[0], 3)
        found = raw.execute("SELECT COUNT(*) FROM sqlite_master WHERE name IN ('videos','video_scenes')").fetchone()
        self.assertEqual(found[0], 0)
        raw.close()
        d = Database(p)
        self.assertEqual(d.one("PRAGMA user_version")["user_version"], len(scripts))
        self.assertGreaterEqual(len(scripts), 4)
        names = set()
        for r in d.all("SELECT name FROM sqlite_master WHERE type='table'"):
            names.add(r["name"])
        self.assertTrue({"videos", "video_scenes"} <= names)
        self.assertEqual(d.one("SELECT title FROM units WHERE id='u1'")["title"], "Unit")
        d.execute("INSERT INTO videos(id,space_id,unit_id,section_id,target,scope,version,created_at,updated_at) "
                  "VALUES ('v1','m1','u1','sec','sec','section',1,?,?)", (t, t))
        d.execute("INSERT INTO video_scenes(video_id,idx,updated_at) VALUES ('v1',0,?)", (t,))
        #videos go with their unit
        d.execute("DELETE FROM units WHERE id='u1'")
        self.assertEqual(d.one("SELECT COUNT(*) AS n FROM video_scenes")["n"], 0)
        self.assertEqual(d.all("PRAGMA foreign_key_check"), [])
