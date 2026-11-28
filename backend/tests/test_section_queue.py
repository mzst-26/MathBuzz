#structure first then section by section (docs/MODULE_SYSTEM.md section 2), outlines before any draft, one queue in
#learning order, the priorities of the student, cheat sheet and quiz after the teaching sections, restart safety
import asyncio
import json
import time
import unittest
from unittest import mock

from moduletesting import Bound
from moduletesting import allOutlined
from moduletesting import createModule
from moduletesting import dbOf
from moduletesting import sectionById
from moduletesting import waitReady
from moduletesting import waitUntil
from moduletesting import written
from testing import AppTestCase

from learnanything.ai import module_schema as ms
from learnanything.ai.fake.module import lineAfter
from learnanything.ai.fake.module import sectionText
from learnanything.core.schema import validate
from learnanything.modules.queue import sectionQueue
from learnanything.modules.scheduler import UnitScheduler
from learnanything.modules.sections import UnitGenerator

teachKinds = ("teach", "toolkit", "code", "connections")


#the module with five units listed, else None
def fiveUnits(client, mid):
    m = client.get(f"/api/modules/{mid}").json()
    if len(m["units"]) == 5:
        return m
    return None


#the section ids written for one unit
def writtenFor(client, mid, unitId):
    out = []
    for uid, sid, ok in written(client, mid):
        if uid == unitId:
            out.append(sid)
    return out


#counts how many sections are written at the same time
class LiveCounter:

    def __init__(self):
        self.now = 0
        self.most = 0
        self.real = UnitGenerator.writeSection

    async def run(self, generator, unitId, sectionId, claim=None):
        self.now += 1
        self.most = max(self.most, self.now)
        try:
            await asyncio.sleep(0.01)
            return await self.real(generator, unitId, sectionId, claim)
        finally:
            self.now -= 1


#records the prompt of every section draft by section id
class PromptSpy:

    def __init__(self):
        self.prompts = {}

    def __call__(self, request):
        user = request["user"]
        self.prompts.setdefault(lineAfter(user, "Section id:"), []).append(user)
        return sectionText(user)

    #the prompt of a section that names the unit
    def promptFor(self, sectionId, unitTitle):
        for p in self.prompts[sectionId]:
            if unitTitle in p:
                return p
        return None


#a section draft that is invalid for the in-steps section
def failInSteps(request):
    if "Section id: in-steps" in request["user"]:
        return {"steps": []}
    return sectionText(request["user"])


class TestQueue(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def outlined(self, mid):
        return waitUntil(Bound(allOutlined, self.client, mid))

    def testStructureFirstThenOneSectionAtATime(self):
        counter = LiveCounter()

        #the patched method, the generator comes in as its first argument
        async def counted(generator, unitId, sectionId, claim=None):
            return await counter.run(generator, unitId, sectionId, claim)

        self.enterContext(mock.patch.object(UnitGenerator, "writeSection", counted))
        mid = createModule(self.client, files=[])
        m = waitReady(self.client, mid)
        titles = []
        for model, title in self.provider.calls:
            titles.append(title)
        self.assertEqual(titles.count("UnitOutline"), 5)
        outlines = []
        for i in range(len(titles)):
            if titles[i] == "UnitOutline":
                outlines.append(i)
        firstDraft = titles.index("SectionDraft")
        #the first section of unit 1 is written right after its outline, the other outlines wait for it
        self.assertLess(outlines[0], firstDraft, "unit 1 is outlined before any draft")
        self.assertLess(firstDraft, outlines[1], "the first section comes before the outlines of units 2 to 5")
        self.assertEqual(counter.most, 1, "one section at a time by default")
        events = written(self.client, mid)
        self.assertEqual(len(events), len(set(events)))
        for u in m["units"]:
            self.assertEqual(u["status"], "ready")
            self.assertTrue(u["sections_ready"] == u["sections_total"] > 0)
            mine = writtenFor(self.client, mid, u["id"])
            kinds = {}
            for s in u["sections"]:
                kinds[s["id"]] = s["kind"]
            teachLast = 0
            for i in range(len(mine)):
                if kinds[mine[i]] in teachKinds:
                    teachLast = i
            self.assertGreater(mine.index("cheatsheet"), teachLast, mine)
            self.assertGreater(mine.index("quiz"), teachLast, mine)
        self.assertEqual(validate(ms.moduleViewSchema, self.client.get(f"/api/modules/{mid}").json())[1], [])
        self.assertEqual(validate(ms.graphSchema, self.client.get(f"/api/modules/{mid}/graph").json())[1], [])

    def testStructureIsPublishedBeforeContent(self):
        self.provider.schemaDelays = {"SectionDraft": 0.15}
        mid = createModule(self.client, files=[])
        m = self.outlined(mid)
        ready = 0
        total = 0
        for u in m["units"]:
            self.assertGreaterEqual(u["sections_total"], 5)
            ready += u["sections_ready"]
            total += u["sections_total"]
        #the first section of unit 1 may already be written, it goes before the other outlines
        self.assertLessEqual(ready, total)
        self.assertEqual(m["status"], "building")
        self.assertEqual(m["build"]["phase"], "sections")
        self.assertEqual(m["build"]["sections_total"], total)
        #timing decides which early section is being written, so any section number is fine
        self.assertRegex(m["build"]["message"], r"^(Writing section [0-9]+ of|Next: section)")
        for u in self.client.get(f"/api/modules/{mid}/graph").json()["units"]:
            self.assertGreaterEqual(u["sections_total"], 5)
        u = self.client.get(f"/api/units/{m['units'][2]['id']}").json()
        self.assertEqual(validate(ms.unitDetailSchema, u)[1], [])
        secs = u["page"]["sections"]
        self.assertEqual(u["status"], "outlined")
        self.assertTrue(secs[0]["planned_steps"], "planned sections carry their step titles")
        for s in secs:
            self.assertEqual(s["status"], "planned")
            self.assertGreaterEqual(s["queue_position"], 1)
        self.assertNotIn("build_id", u["page"])
        self.assertNotIn("requested_at", secs[0])
        q = self.client.get(f"/api/modules/{mid}/queue").json()
        positions = []
        for item in q:
            self.assertEqual(validate(ms.queueItemSchema, item)[1], [])
            if item["status"] == "planned":
                positions.append(item["position"])
        self.assertEqual(positions, list(range(1, len(positions) + 1)))
        self.provider.schemaDelays = {}
        waitReady(self.client, mid)
        self.assertEqual(self.client.get(f"/api/modules/{mid}/queue").json(), [])

    def testViewingMovesTheQueueToThatSection(self):
        self.provider.schemaDelays = {"SectionDraft": 0.08}
        mid = createModule(self.client, files=[])
        last = self.outlined(mid)["units"][4]["id"]
        n0 = len(written(self.client, mid))
        u = self.client.get(f"/api/units/{last}", params={"viewing": "weighting"}).json()
        self.assertIn(sectionById(u["page"], "weighting")["queue_position"], (1, 2))
        waitUntil(Bound(self.lastWritten, mid, n0, last), timeout=40)
        after = written(self.client, mid)[n0:]
        #at most the section in flight finishes first, then the viewed one, the ones after it, the ones before it,
        #then the cheat sheet and quiz of the unit
        if after[0][0] != last:
            after = after[1:]
        ids = []
        for uid, sid, ok in after[:6]:
            ids.append(sid)
        self.assertEqual(ids, ["weighting", "in-steps", "code", "big-idea", "cheatsheet", "quiz"], after)
        self.provider.schemaDelays = {}
        waitReady(self.client, mid)

    #true once six sections of a unit were written after n0 events
    def lastWritten(self, mid, n0, unitId):
        count = 0
        for e in written(self.client, mid)[n0:]:
            if e[0] == unitId:
                count += 1
        return count >= 6

    def testAPlannedUnitHasNoSectionsToAskFor(self):
        self.provider.schemaDelays = {"UnitOutline": 0.2}
        mid = createModule(self.client, files=[])
        m = waitUntil(Bound(fiveUnits, self.client, mid))
        planned = m["units"][4]
        self.assertEqual(planned["status"], "planned")
        self.assertEqual(planned["sections"], [])
        r = self.client.post(f"/api/units/{planned['id']}/sections/big-idea/write-now")
        self.assertEqual(r.status_code, 409)
        self.assertIn(m["build"]["phase"], ("structure", "blueprint"))
        self.provider.schemaDelays = {}
        waitReady(self.client, mid)

    def testSectionQueueOrderFunction(self):
        self.provider.schemaDelays = {"SectionDraft": 0.3}
        mid = createModule(self.client, files=[])
        m = self.outlined(mid)
        db = dbOf(self.client)
        u3 = m["units"][2]["id"]
        u5 = m["units"][4]["id"]
        q = sectionQueue(db, {"unit_id": u5, "section_id": "in-steps"})
        planned = []
        for i in q:
            if i["status"] == "planned":
                planned.append((i["unit_id"], i["section_id"]))
        self.assertEqual(planned[:2], [(u5, "in-steps"), (u5, "code")])
        self.assertGreater(planned.index((u5, "cheatsheet")), planned.index((u5, "big-idea")))
        byUnit = {}
        for i in q:
            byUnit.setdefault(i["unit_id"], []).append(i["kind"])
        for kinds in byUnit.values():
            self.assertEqual(kinds[-2:], ["cheatsheet", "quiz"])
        page = json.loads(db.one("SELECT page_json FROM units WHERE id=?", (u3,))["page_json"])
        page["sections"][2]["requested_at"] = time.time()
        db.execute("UPDATE units SET page_json=? WHERE id=?", (json.dumps(page), u3))
        for i in sectionQueue(db, {"unit_id": u5, "section_id": "in-steps"}):
            if i["status"] == "planned":
                self.assertEqual((i["unit_id"], i["section_id"]), (u3, "in-steps"))
                break
        self.provider.schemaDelays = {}
        waitReady(self.client, mid)


class TestPriorities(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    #true once a section of a unit was written
    def wasWritten(self, mid, unitId, sectionId):
        for e in written(self.client, mid):
            if e[:2] == (unitId, sectionId):
                return True
        return False

    def testWriteNowAndItsErrors(self):
        c = self.client
        self.provider.schemaDelays = {"SectionDraft": 0.08}
        mid = createModule(c, files=[])
        m = waitUntil(Bound(allOutlined, c, mid))
        uid = m["units"][3]["id"]
        n0 = len(written(c, mid))
        r = c.post(f"/api/units/{uid}/sections/code/write-now")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["ok"])
        self.assertEqual(r.json()["queue_position"], 1)
        for item in c.get(f"/api/modules/{mid}/queue").json():
            if item["status"] == "planned":
                self.assertEqual(item["section_id"], "code")
                break
        waitUntil(Bound(self.wasWritten, mid, uid, "code"))
        first = []
        for e in written(c, mid)[n0:n0 + 2]:
            first.append(e[:2])
        self.assertIn((uid, "code"), first)
        #asking for the quiz early writes the teaching sections of the unit first, then the quiz
        other = m["units"][2]["id"]
        self.assertEqual(c.post(f"/api/units/{other}/sections/quiz/write-now").status_code, 200)
        waitUntil(Bound(self.wasWritten, mid, other, "quiz"), timeout=40)
        mine = writtenFor(c, mid, other)
        for teach in ("big-idea", "weighting", "in-steps", "code"):
            self.assertGreater(mine.index("quiz"), mine.index(teach))
        self.assertEqual(c.post(f"/api/units/{uid}/sections/code/write-now").status_code, 409, "already written")
        self.assertEqual(c.post(f"/api/units/{uid}/sections/nope/write-now").status_code, 404)
        self.assertEqual(c.post("/api/units/nope/sections/code/write-now").status_code, 404)
        self.assertEqual(c.get("/api/modules/nope/queue").status_code, 404)
        self.provider.schemaDelays = {}
        waitReady(c, mid)
        #legacy spaces answer 409
        sp = c.post("/api/spaces", json={"title": "old"}).json()["id"]
        self.assertEqual(c.get(f"/api/modules/{sp}/queue").status_code, 409)
        dbOf(c).execute("UPDATE units SET space_id=? WHERE id=?", (sp, uid))
        self.assertEqual(c.post(f"/api/units/{uid}/sections/quiz/write-now").status_code, 409)

    def testEachDraftGetsTheSectionsBeforeAndAfterIt(self):
        spy = PromptSpy()
        self.provider.responders["SectionDraft"] = spy
        mid = createModule(self.client, files=[])
        m = waitReady(self.client, mid)
        page = self.client.get(f"/api/units/{m['units'][1]['id']}").json()["page"]
        heads = {}
        summary = {}
        for s in page["sections"]:
            heads[s["id"]] = s["heading"]
            summary[s["id"]] = s.get("summary", "")
        self.assertTrue(summary["big-idea"].startswith("Taught that"))
        title = m["units"][1]["title"]
        first = spy.promptFor("big-idea", title)
        second = spy.promptFor("weighting", title)
        third = spy.promptFor("in-steps", title)
        self.assertNotIn("<<<EARLIER-", first)
        self.assertIn("<<<LATER-", first)
        self.assertIn(heads["weighting"], first)
        self.assertIn("<<<EARLIER-", second)
        self.assertIn(f"{heads['big-idea']}: {summary['big-idea']}", second)
        self.assertIn(heads["in-steps"], second.split("<<<LATER-")[1], "the headings after it come as coming next")
        self.assertIn(summary["weighting"], third)
        self.assertIn("do not teach these yet", second)
        self.assertIn("Planned steps", first)
        self.assertIn("The previous unit taught", first)
        #the draft built on the earlier section
        sec = sectionById(page, "weighting")
        self.assertTrue(sec["steps"][0]["blocks"][0]["text"].startswith("Building on the section before"))

    #the in-steps section once it is ready
    def inStepsReady(self, uid):
        page = self.client.get(f"/api/units/{uid}").json()["page"]
        return sectionById(page, "in-steps")["status"] == "ready"

    def testOneFailingSectionDoesNotBlockTheQueue(self):
        self.provider.responders["SectionDraft"] = failInSteps
        mid = createModule(self.client, files=[])
        m = waitReady(self.client, mid)
        for u in m["units"]:
            self.assertEqual(u["status"], "ready")
            states = {}
            for s in u["sections"]:
                states[s["id"]] = s["status"]
            self.assertEqual((states["in-steps"], states["code"], states["quiz"]), ("failed", "ready", "ready"))
        u = self.client.get(f"/api/units/{m['units'][0]['id']}").json()
        sec = sectionById(u["page"], "in-steps")
        self.assertTrue(sec["error"])
        self.assertTrue(sec["planned_steps"])
        self.assertIsNone(sec["queue_position"])
        #try again on the failed section puts it back in the queue and it is written
        del self.provider.responders["SectionDraft"]
        self.assertTrue(self.client.post(f"/api/units/{u['id']}/sections/in-steps/write-now").json()["ok"])
        waitUntil(Bound(self.inStepsReady, u["id"]))


class TestRestart(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    #the stored page of a unit
    def storedPage(self, uid):
        return json.loads(dbOf(self.client).one("SELECT page_json FROM units WHERE id=?", (uid,))["page_json"])

    def testRestartPutsWritingSectionsBackAndNeverRewritesReadyOnes(self):
        c = self.client
        ctx = c.app.state.ctx
        mid = createModule(c, files=[])
        uid = waitReady(c, mid)["units"][1]["id"]
        before = c.get(f"/api/units/{uid}").json()["page"]
        page = self.storedPage(uid)
        #a crash while writing weighting, with an old style pending rewrite of in-steps
        page["sections"][1]["status"] = "writing"
        page["sections"][1]["steps"] = []
        pending = json.dumps([{"section_id": "in-steps", "instructions": "simpler"}])
        ctx.db.execute("UPDATE units SET page_json=?, status='outlined', pending_sections_json=? WHERE id=?",
                       (json.dumps(page), pending, uid))
        UnitScheduler(ctx).recover()
        page = self.storedPage(uid)
        states = {}
        for s in page["sections"]:
            states[s["id"]] = s["status"]
        self.assertEqual((states["weighting"], states["in-steps"], states["big-idea"]), ("planned", "planned", "ready"))
        self.assertEqual(page["sections"][2]["instructions"], "simpler")
        n0 = len(written(c, mid))
        ctx.scheduler.kick()
        waitReady(c, mid)
        again = []
        for e in written(c, mid)[n0:]:
            again.append(e[:2])
        self.assertEqual(sorted(again), sorted([(uid, "weighting"), (uid, "in-steps")]), again)
        after = c.get(f"/api/units/{uid}").json()["page"]
        for a, b in zip(before["sections"], after["sections"]):
            if a["id"] not in ("weighting", "in-steps"):
                self.assertEqual(a, b, f"ready section {a['id']} was rewritten")
        #a legacy unit interrupted while generating keeps every finished section, here all, so it is ready again
        ctx.db.execute("UPDATE units SET status='generating' WHERE id=?", (uid,))
        UnitScheduler(ctx).recover()
        self.assertEqual(ctx.db.one("SELECT status FROM units WHERE id=?", (uid,))["status"], "ready")
        self.assertEqual(c.get(f"/api/units/{uid}").json()["page"]["sections"], after["sections"])
        #with nothing finished it is planned again and rebuilt structure first
        pg = self.storedPage(uid)
        for s in pg["sections"]:
            s["steps"] = []
            s["status"] = "generating"
            s.pop("questions", None)
            s.pop("table", None)
        ctx.db.execute("UPDATE units SET status='generating', page_json=? WHERE id=?", (json.dumps(pg), uid))
        UnitScheduler(ctx).recover()
        self.assertEqual(ctx.db.one("SELECT status FROM units WHERE id=?", (uid,))["status"], "planned")
        ctx.scheduler.kick()
        for u in waitReady(c, mid)["units"]:
            self.assertEqual(u["status"], "ready")


if __name__ == "__main__":
    unittest.main()
