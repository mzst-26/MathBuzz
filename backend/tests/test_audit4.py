#audit 4 regressions of the module side (docs/VERIFICATION.md audit 4), the repros turned round to assert the fix
#A one step id counter, C no section left writing and a failing outline retries then keeps the previous page,
#F a short outage fails nothing, G deleting a module mid write leaves the others building, M1 M2 M9 minor findings
import asyncio
import json
import logging
import time
import unittest
from unittest import mock

import httpx
from moduletesting import Bound
from moduletesting import createModule
from moduletesting import dbOf
from moduletesting import waitReady
from moduletesting import waitUntil
from testing import AppTestCase

from learnanything.ai.errors import AIUnavailable
from learnanything.ai.errors import RuntimeUnavailable
from learnanything.ai.errors import StructuredOutputError
from learnanything.ai.errors import runtimeDown
from learnanything.ai.fake import FakeProvider
from learnanything.ai.providers import AIError
from learnanything.core.coord import nextStepId
from learnanything.modules import common
from learnanything.modules import queue as queueModule
from learnanything.modules.sections import UnitGenerator

outageTitles = ("SectionDraft", "CheatSheetDraft", "QuestionSet", "UnitOutline")


#the stored page of a unit
def storedPage(client, uid):
    return json.loads(dbOf(client).one("SELECT page_json FROM units WHERE id=?", (uid,))["page_json"])


#the first teaching section of a page
def firstTeach(page):
    for s in page["sections"]:
        if s["kind"] == "teach":
            return s
    return None


#every step id of a page
def stepIds(page):
    ids = []
    for s in page["sections"]:
        for st in s.get("steps") or []:
            ids.append(st["id"])
    return ids


#the section of a page with this id
def sectionIn(page, sectionId):
    for s in page["sections"]:
        if s["id"] == sectionId:
            return s
    raise AssertionError("no such section")


#an outline call that always fails
async def failingOutline(generator, *args, **kw):
    raise AIUnavailable("model went away")


#a fake runtime that can go down for the module calls
class OutageFake(FakeProvider):

    def __init__(self):
        super().__init__()
        self.down = False

    async def chat(self, model, messages, opts):
        title = (opts.schema or {}).get("title", "")
        if self.down and title in outageTitles:
            raise ConnectionError("ollama restarting")
        return await FakeProvider.chat(self, model, messages, opts)


class AuditCase(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    #a ready module and its first unit
    def readyModule(self):
        mid = createModule(self.client)
        m = waitReady(self.client, mid, 90)
        return mid, m["units"][0]["id"]


class TestStepIdsAndClaims(AuditCase):

    def testNextStepIdCountsEverySource(self):
        mid, uid = self.readyModule()
        db = dbOf(self.client)
        pg = storedPage(self.client, uid)
        numbers = []
        for i in stepIds(pg):
            numbers.append(int(i[1:]))
        base = nextStepId(db, pg, uid)
        self.assertGreater(base, max(numbers))
        counted = dict(pg)
        counted["next_step"] = base + 10
        self.assertEqual(nextStepId(db, counted, uid), base + 10)
        db.execute("INSERT INTO step_events(id, space_id, unit_id, step_id, kind, value, created_at) VALUES "
                   "('e9', ?, ?, 's400', 'rating', 'got', 1)", (mid, uid))
        self.assertEqual(nextStepId(db, pg, uid), 401, "a rated step of an older page")
        db.execute("INSERT INTO section_revisions(id, space_id, unit_id, section_id, rev, page_section_json, "
                   "pass_kind, created_at) VALUES ('rv', ?, ?, 'x', 7, ?, 'design', 1)",
                   (mid, uid, json.dumps({"steps": [{"id": "s900"}]})))
        self.assertEqual(nextStepId(db, pg, uid), 901, "a stored revision")

    #the status of a section, from the stored page
    def statusOf(self, uid, sectionId):
        return sectionIn(storedPage(self.client, uid), sectionId)["status"]

    def testWholeUnitRewriteDuringAWriteWithAFailingOutlineLeavesNothingWriting(self):
        mid, uid = self.readyModule()
        self.provider.schemaDelays = {"SectionDraft": 1.5}
        teach = firstTeach(storedPage(self.client, uid))
        r = self.client.post(f"/api/units/{uid}/regenerate", json={"instructions": "again", "section_id": teach["id"]})
        self.assertEqual(r.status_code, 200)
        waitUntil(Bound(self.isWriting, uid, teach["id"]))
        self.enterContext(mock.patch.object(UnitGenerator, "outline", failingOutline))
        r = self.client.post(f"/api/units/{uid}/regenerate", json={"instructions": "whole unit"})
        self.assertEqual(r.status_code, 200)
        waitUntil(Bound(self.notWriting, uid, teach["id"]), 10)
        for it in self.client.get(f"/api/modules/{mid}/queue").json():
            self.assertNotEqual(it["status"], "writing")
        u = dbOf(self.client).one("SELECT status, fails, retry_at FROM units WHERE id=?", (uid,))
        self.assertEqual(u["status"], "planned", "retried, not failed")
        self.assertEqual(u["fails"], 1)
        self.assertGreater(u["retry_at"], time.time())

    def isWriting(self, uid, sectionId):
        return self.statusOf(uid, sectionId) == "writing"

    def notWriting(self, uid, sectionId):
        return self.statusOf(uid, sectionId) != "writing"

    #the unit once it is no longer planned
    def notPlanned(self, uid):
        u = self.client.get(f"/api/units/{uid}").json()
        if u["status"] != "planned":
            return u
        return None

    def testAnOutlineThatKeepsFailingRestoresThePreviousPage(self):
        mid, uid = self.readyModule()
        before = storedPage(self.client, uid)
        self.enterContext(mock.patch.object(UnitGenerator, "outline", failingOutline))
        self.enterContext(mock.patch.object(common, "maxBad", 1))
        self.assertEqual(self.client.post(f"/api/units/{uid}/regenerate", json={"instructions": "whole unit"})
                         .status_code, 200)
        u = waitUntil(Bound(self.notPlanned, uid), 20)
        self.assertEqual(u["status"], "ready")
        self.assertIn("previous version is kept", u["error"])
        self.assertEqual(stepSectionIds(storedPage(self.client, uid)), stepSectionIds(before))

    def testAConverterErrorReleasesTheClaim(self):
        from learnanything.modules.page import PageBuilder
        mid, uid = self.readyModule()
        teach = firstTeach(storedPage(self.client, uid))
        real = PageBuilder.section

        def badSection(builder, s, d, scenes=None):
            out = real(builder, s, d, scenes)
            #fails the contract of a section
            out["steps"][0]["level"] = "not-a-level"
            return out

        self.enterContext(mock.patch.object(PageBuilder, "section", badSection))
        db = dbOf(self.client)
        questions = db.one("SELECT COUNT(*) AS n FROM questions")["n"]
        self.client.post(f"/api/units/{uid}/regenerate", json={"instructions": "x", "section_id": teach["id"]})
        waitUntil(Bound(self.failedWrite, teach["id"]), 20)
        now = sectionIn(storedPage(self.client, uid), teach["id"])
        self.assertEqual(now["status"], "ready")
        self.assertNotIn("claim", now)
        self.assertEqual(now["steps"], teach["steps"], "the old content stays")
        self.assertEqual(db.one("SELECT COUNT(*) AS n FROM questions")["n"], questions, "its rows are gone")

    #a section_written event that failed for this section
    def failedWrite(self, sectionId):
        sql = ("SELECT 1 FROM events WHERE kind='section_written' AND json_extract(payload_json, '$.section')=? "
               "AND json_extract(payload_json, '$.ok')=0")
        return dbOf(self.client).one(sql, (sectionId,))

    def testReleaseClaimOnlyTouchesItsOwnClaim(self):
        mid, uid = self.readyModule()
        pg = storedPage(self.client, uid)
        sec = firstTeach(pg)
        sec["status"] = "writing"
        sec["claim"] = "mine"
        sec["started_at"] = time.time()
        dbOf(self.client).execute("UPDATE units SET page_json=? WHERE id=?", (json.dumps(pg), uid))
        gen = UnitGenerator(self.client.app.state.ctx)
        self.assertIs(self.client.portal.call(gen.releaseClaim, uid, sec["id"], "someone-else"), False)
        self.assertIs(self.client.portal.call(gen.releaseClaim, uid, sec["id"], "mine"), True)
        now = sectionIn(storedPage(self.client, uid), sec["id"])
        self.assertEqual(now["status"], "planned")
        self.assertNotIn("claim", now)
        self.assertTrue(now["steps"])

    def testWriterEventsAfterDeletionAreSkipped(self):
        mid, uid = self.readyModule()
        db = dbOf(self.client)
        gen = UnitGenerator(self.client.app.state.ctx)
        pg = storedPage(self.client, uid)
        sec = firstTeach(pg)
        sec["status"] = "planned"
        db.execute("UPDATE units SET page_json=? WHERE id=?", (json.dumps(pg), uid))
        unit = db.one("SELECT * FROM units WHERE id=?", (uid,))
        db.execute("DELETE FROM spaces WHERE id=?", (mid,))
        out = self.client.portal.call(gen.writeClaimed, unit, pg, sec["id"], "c", pg.get("build_id"), "")
        self.assertIs(out, False)


#the section ids of a page in order
def stepSectionIds(page):
    ids = []
    for s in page["sections"]:
        ids.append(s["id"])
    return ids


class TestOutages(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp(OutageFake())

    #the module once a section is ready
    def anySectionReady(self, mid):
        for u in self.client.get(f"/api/modules/{mid}").json()["units"]:
            for s in u["sections"]:
                if s["status"] == "ready":
                    return True
        return False

    #the module once every unit is ready
    def allReady(self, mid):
        m = self.client.get(f"/api/modules/{mid}").json()
        if not m["units"]:
            return None
        for u in m["units"]:
            if u["status"] != "ready":
                return None
        return m

    def testAShortRuntimeOutageFailsNothing(self):
        self.provider.schemaDelays = {"SectionDraft": 0.3}
        mid = createModule(self.client)
        waitUntil(Bound(self.anySectionReady, mid), 60)
        self.provider.down = True
        time.sleep(3.0)
        self.provider.down = False
        time.sleep(1.0)
        m = self.client.get(f"/api/modules/{mid}").json()
        for u in m["units"]:
            self.assertNotEqual(u["status"], "failed")
            for s in u["sections"]:
                self.assertNotEqual(s["status"], "failed")
        m = waitUntil(Bound(self.allReady, mid), 120)
        for u in m["units"]:
            for s in u["sections"]:
                self.assertEqual(s["status"], "ready")

    def testAnOutlineHitByAnOutageWaitsAndRetries(self):
        calls = {"n": 0}
        real = UnitGenerator.outline

        async def flaky(generator, *args, **kw):
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeUnavailable("The local AI runtime could not be reached")
            return await real(generator, *args, **kw)

        self.enterContext(mock.patch.object(UnitGenerator, "outline", flaky))
        self.enterContext(mock.patch.object(common, "retryUnavailableS", 0.3))
        mid = createModule(self.client)
        waitUntil(Bound(self.allReady, mid), 120)
        self.assertGreaterEqual(calls["n"], 2)


#an error raised from another, the way the router wraps transport errors
def wrapped(error):
    try:
        try:
            raise error
        except Exception as inner:
            raise AIUnavailable(str(inner)) from inner
    except AIUnavailable as out:
        return out


#a provider that is down
class DownProvider:
    name = "fake"

    async def chat(self, *args, **kw):
        raise ConnectionError("refused")


#a provider that answers with something that is not json
class BadProvider:
    name = "fake"

    async def chat(self, *args, **kw):
        await asyncio.sleep(0)
        return "not json"


class TestRouterOutages(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def testRouterTellsAnOutageFromBadOutput(self):
        self.assertTrue(runtimeDown(ConnectionError("x")))
        self.assertTrue(runtimeDown(AIError("Cannot reach Ollama at x: boom")))
        self.assertTrue(runtimeDown(AIError("Ollama chat failed (503): busy")))
        self.assertTrue(runtimeDown(wrapped(httpx.ConnectError("refused"))))
        self.assertFalse(runtimeDown(AIError("Ollama chat failed (404): model not found")))
        self.assertFalse(runtimeDown(ValueError("bad json")))
        router = self.client.app.state.ctx.router
        schema = {"title": "RefineJudge", "type": "object", "properties": {"winner": {"type": "string"}}}
        real = router.provider
        router.provider = DownProvider()
        try:
            with self.assertRaises(RuntimeUnavailable):
                self.client.portal.call(router.askJson, "module", schema, [])
            self.assertEqual(router.status, "offline")
        finally:
            router.provider = real
        router.provider = BadProvider()
        try:
            with self.assertRaises(StructuredOutputError):
                self.client.portal.call(router.askJson, "module", schema, [])
            self.assertNotEqual(router.status, "offline")
        finally:
            router.provider = real


class TestDeletionAndRecovery(AuditCase):

    #the second module once two sections are ready
    def twoReady(self, mid):
        m = self.client.get(f"/api/modules/{mid}").json()
        total = 0
        for u in m["units"]:
            total += u["sections_ready"]
        if total >= 2:
            return m
        return None

    #true once a section of the module is being written
    def anyWriting(self, mid):
        for u in self.client.get(f"/api/modules/{mid}").json()["units"]:
            for s in u["sections"]:
                if s["status"] == "writing":
                    return True
        return False

    def testDeletingAModuleMidWriteLeavesTheOthersBuilding(self):
        self.enterContext(self.assertNoLogs(level=logging.ERROR))
        self.provider.schemaDelays = {"SectionDraft": 0.8}
        mid = createModule(self.client)
        other = createModule(self.client, text="I want to learn linear algebra basics")
        waitUntil(Bound(self.anyWriting, mid), 60)
        deletedAt = time.time()
        self.assertEqual(self.client.delete(f"/api/spaces/{mid}").status_code, 200)
        self.assertTrue(waitUntil(Bound(self.twoReady, other), 60)["units"])
        time.sleep(1.0)
        n = dbOf(self.client).one("SELECT COUNT(*) AS n FROM events WHERE space_id=? AND created_at > ?",
                                  (mid, deletedAt + 0.05))["n"]
        self.assertEqual(n, 0, "nothing logged for the deleted module")

    #the status of a unit
    def unitStatus(self, uid):
        return dbOf(self.client).one("SELECT status FROM units WHERE id=?", (uid,))["status"]

    def testRecoverKeepsTheFinishedSectionsOfAnOldGeneratingUnit(self):
        mid, uid = self.readyModule()
        db = dbOf(self.client)
        pg = storedPage(self.client, uid)
        teach = []
        for s in pg["sections"]:
            if s["kind"] in ("teach", "toolkit", "code", "connections"):
                teach.append(s)
        keep = json.loads(json.dumps(teach[0]))
        for s in teach[1:]:
            s["status"] = "generating"
            s["steps"] = []
        db.execute("UPDATE units SET status='generating', page_json=? WHERE id=?", (json.dumps(pg), uid))
        scheduler = self.client.app.state.ctx.scheduler
        scheduler.recover()
        self.assertEqual(self.unitStatus(uid), "outlined")
        p2 = storedPage(self.client, uid)
        self.assertEqual(sectionIn(p2, keep["id"])["status"], "ready")
        self.assertEqual(sectionIn(p2, keep["id"])["steps"], keep["steps"])
        for s in teach[1:]:
            self.assertEqual(sectionIn(p2, s["id"])["status"], "planned")
        scheduler.kick()
        waitUntil(Bound(self.isReady, uid), 60)
        self.assertEqual(sectionIn(storedPage(self.client, uid), keep["id"])["steps"], keep["steps"], "never rewritten")

    def isReady(self, uid):
        return self.unitStatus(uid) == "ready"

    def testPollsAreCheap(self):
        mid, uid = self.readyModule()
        db = dbOf(self.client)
        #a finished course, the section queue reads no page at all
        reads = []
        realLoad = queueModule.loadJson

        def counted(text, default=None):
            reads.append(1)
            return realLoad(text, default)

        with mock.patch.object(queueModule, "loadJson", counted):
            self.assertEqual(queueModule.sectionQueue(db), [])
        self.assertEqual(reads, [])
        #unit detail polls write requested_at only when the order changes
        db.execute("UPDATE units SET status='outlined' WHERE id=?", (uid,))
        self.client.get(f"/api/units/{uid}")
        t1 = db.one("SELECT requested_at FROM units WHERE id=?", (uid,))["requested_at"]
        time.sleep(0.02)
        self.client.get(f"/api/units/{uid}")
        self.assertEqual(db.one("SELECT requested_at FROM units WHERE id=?", (uid,))["requested_at"], t1)
        db.execute("UPDATE units SET status='ready' WHERE id=?", (uid,))


if __name__ == "__main__":
    unittest.main()
