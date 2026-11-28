#the course knowledge structure, nodes, links, sources, context budget and issue rules
import asyncio
import json
import unittest

from starlette.testclient import TestClient
from testing import AppTestCase
from testing import tempFolder

from learnanything.core.coord import sectionHash
from learnanything.db import Database
from learnanything.db import newId
from learnanything.db import now
from learnanything.knowledge import addSource
from learnanything.knowledge import contextFor
from learnanything.knowledge import findIssues
from learnanything.knowledge import modelIssues
from learnanything.knowledge import syncModule
from learnanything.knowledge.context import sizeOf
from learnanything.ai.errors import AIUnavailable


#a ready teaching section with one step and an optional list of defined terms
def makeSection(sectionId, heading, text, conceptId=None, terms=None, source=None, lead=""):
    blocks = [{"type": "md", "text": text}]
    if terms:
        blocks.append({"type": "md", "text": "terms", "terms": terms})
    step = {"id": "s" + sectionId[1:], "level": "simple", "title": heading, "blocks": blocks, "concept_id": conceptId}
    return {"id": sectionId, "nav": heading, "kind": "teach", "heading": heading, "lead": lead, "source": source,
            "steps": [step], "status": "ready"}


#a database with one space, one unit per list of sections and two concepts where b needs a
def makeSpace(db, unitSections, withConcepts=True):
    spaceId = newId()
    sql = "INSERT INTO spaces(id, title, created_at, updated_at) VALUES (?,?,?,?)"
    db.execute(sql, (spaceId, "Test", now(), now()))
    units = []
    for i in range(len(unitSections)):
        unitId = newId()
        page = {"title": f"Unit {i}", "lead": "", "tags": [], "sections": unitSections[i]}
        db.execute("INSERT INTO units(id, space_id, position, title, status, page_json, created_at, updated_at) "
                   "VALUES (?,?,?,?,?,?,?,?)", (unitId, spaceId, i, f"Unit {i}", "ready", json.dumps(page), now(),
                                                now()))
        units.append(unitId)
    for key in ("ca", "cb"):
        if not withConcepts:
            break
        db.execute("INSERT INTO concepts(id, space_id, name, key, summary, created_at) VALUES (?,?,?,?,?,?)",
                   (key, spaceId, "Concept " + key, key, "about " + key, now()))
    return spaceId, units


class TestKnowledge(unittest.TestCase):

    def setUp(self):
        self.folder = tempFolder(self)
        self.db = Database(self.folder / "k.db")
        self.addCleanup(self.db.close)
        self.spaceId, self.units = makeSpace(self.db, [
            [makeSection("sec1", "Mean and variance", "The **mean** is the average of the values, for example 5.",
                         "ca", [{"term": "mean", "meaning": "the average of all the values in a set, for example 5"}]),
             makeSection("sec2", "Spread", "Spread uses the Mean and variance section.", "cb")],
            [makeSection("sec3", "Averages again", "A recap.", None,
                         [{"term": "mean", "meaning": "the middle value, 9, of a sorted list of numbers"}])]])

    def testSyncBuildsNodesLinksAndTerms(self):
        result = syncModule(self.db, self.spaceId)
        self.assertEqual(result["sections"], 3)
        self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM knowledge_sections")["n"], 3)
        links = self.db.all("SELECT kind FROM knowledge_links")
        found = set()
        for row in links:
            found.add(row["kind"])
        kinds = sorted(found)
        self.assertEqual(kinds, ["next", "references"])
        self.assertEqual(len(self.db.all("SELECT 1 FROM knowledge_links WHERE kind='next'")), 2)
        self.assertGreaterEqual(self.db.one("SELECT COUNT(*) AS n FROM knowledge_terms")["n"], 2)

    def testSyncTwiceChangesNothingAndAnEditBumpsTheVersion(self):
        syncModule(self.db, self.spaceId)
        again = syncModule(self.db, self.spaceId)
        self.assertEqual(again["changed"], 0)
        row = self.db.one("SELECT page_json FROM units WHERE id=?", (self.units[0],))
        page = json.loads(row["page_json"])
        page["sections"][0]["steps"][0]["blocks"][0]["text"] = "The mean is the sum divided by the count."
        self.db.execute("UPDATE units SET page_json=? WHERE id=?", (json.dumps(page), self.units[0]))
        third = syncModule(self.db, self.spaceId)
        self.assertEqual(third["changed"], 1)
        node = self.db.one("SELECT version, content_hash FROM knowledge_sections WHERE section_id='sec1'")
        self.assertEqual(node["version"], 2)
        self.assertEqual(node["content_hash"], sectionHash(page["sections"][0]))
        changes = self.db.all("SELECT version FROM knowledge_changes WHERE node_id=?", (f"{self.units[0]}:sec1",))
        self.assertEqual(len(changes), 2)

    def testChangeHistoryLinksToTheSectionRevision(self):
        revisionId = newId()
        section = json.loads(self.db.one("SELECT page_json FROM units WHERE id=?",
                                         (self.units[0],))["page_json"])["sections"][0]
        self.db.execute("INSERT INTO section_revisions(id, space_id, unit_id, section_id, rev, page_section_json, "
                        "pass_kind, accepted, content_hash, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (revisionId, self.spaceId, self.units[0], "sec1", 0, "{}", "explain", 1,
                         sectionHash(section), now()))
        syncModule(self.db, self.spaceId)
        change = self.db.one("SELECT revision_id FROM knowledge_changes WHERE node_id=?", (f"{self.units[0]}:sec1",))
        self.assertEqual(change["revision_id"], revisionId)

    def testRemovedSectionsLeaveNoNode(self):
        syncModule(self.db, self.spaceId)
        page = json.loads(self.db.one("SELECT page_json FROM units WHERE id=?", (self.units[0],))["page_json"])
        page["sections"].pop()
        self.db.execute("UPDATE units SET page_json=? WHERE id=?", (json.dumps(page), self.units[0]))
        self.assertEqual(syncModule(self.db, self.spaceId)["sections"], 2)

    def testAddSourceKeepsTrustAndRefusesBadInput(self):
        syncModule(self.db, self.spaceId)
        good = addSource(self.db, self.spaceId, "sec2", {"kind": "web", "title": "A page", "url": "https://x.org/a",
                                                           "chunkIds": [], "trust": "established"})
        self.assertEqual(good["trust"], "established")
        model = addSource(self.db, self.spaceId, "sec2", {"kind": "model", "title": "model", "trust": "established"})
        self.assertEqual(model["trust"], "uncertain")
        self.assertIsNone(addSource(self.db, self.spaceId, "sec2", {"kind": "rumour"}))
        self.assertIsNone(addSource(self.db, self.spaceId, "nope", {"kind": "web"}))
        again = addSource(self.db, self.spaceId, "sec2", {"kind": "web", "title": "A page", "url": "https://x.org/a",
                                                            "trust": "uncertain"})
        self.assertEqual(again["id"], good["id"])
        row = self.db.one("SELECT trust FROM knowledge_sources WHERE id=?", (good["id"],))
        self.assertEqual(row["trust"], "established")

    def testIssuesFindConflictsAndMissingSources(self):
        syncModule(self.db, self.spaceId)
        issues = findIssues(self.db, self.spaceId, 50)
        rules = set()
        kinds = set()
        for item in issues:
            rules.add(item["rule"])
            kinds.add(item["kind"])
        self.assertIn("conflicting-numbers", rules)
        self.assertIn("no-source", rules)
        self.assertEqual(kinds, {"inconsistency", "gap"})
        addSource(self.db, self.spaceId, "sec1", {"kind": "web", "title": "t", "url": "u", "trust": "established"})
        later = findIssues(self.db, self.spaceId, 50)
        count = 0
        for item in later:
            if item["rule"] == "no-source":
                count += 1
        self.assertEqual(count, 2)
        self.assertEqual(len(findIssues(self.db, self.spaceId, 1)), 1)

    def testConceptTaughtBeforeItsPrerequisiteIsAGap(self):
        self.db.execute("INSERT INTO concept_edges(space_id, src, dst, kind) VALUES (?,?,?,?)",
                        (self.spaceId, "cb", "ca", "prereq"))
        syncModule(self.db, self.spaceId)
        issues = findIssues(self.db, self.spaceId, 50)
        order = []
        for item in issues:
            if item["rule"] == "prerequisite-order":
                order.append(item)
        self.assertEqual(len(order), 1)
        self.assertTrue(order[0]["sectionId"].endswith(":sec1"))
        links = self.db.all("SELECT kind FROM knowledge_links WHERE kind='prerequisite'")
        self.assertEqual(len(links), 1)

    def testContextIsASmallNeighbourhoodWithinTheBudget(self):
        self.db.execute("INSERT INTO concept_edges(space_id, src, dst, kind) VALUES (?,?,?,?)",
                        (self.spaceId, "ca", "cb", "prereq"))
        syncModule(self.db, self.spaceId)
        context = contextFor(self.db, self.units[0], "sec2")
        self.assertEqual(context["section"]["title"], "Spread")
        self.assertIn("Mean and variance", context["previous"])
        self.assertIn("Averages again", context["next"])
        self.assertEqual(context["prerequisites"][0]["title"], "Mean and variance")
        self.assertEqual(context["concepts"][0]["id"], "cb")
        self.assertEqual(context["glossary"][0]["term"], "mean")
        self.assertLessEqual(sizeOf(context), 2400)
        for budget in (1200, 600, 350):
            small = contextFor(self.db, self.units[0], "sec2", budget)
            self.assertLessEqual(sizeOf(small), budget)
            self.assertEqual(small["section"]["title"], "Spread")
        self.assertIsNone(contextFor(self.db, self.units[0], "missing")["section"])

    def testContextOfALongCourseStaysWithinTheBudget(self):
        sections = []
        for i in range(60):
            sections.append(makeSection(f"s{i}", f"Section number {i}", "Words " * 300, None, None, None,
                                        "A long lead about things " * 20))
        spaceId, units = makeSpace(self.db, [sections], False)
        syncModule(self.db, spaceId)
        context = contextFor(self.db, units[0], "s30", 900)
        self.assertLessEqual(sizeOf(context), 900)
        self.assertLess(sizeOf(context), len(json.dumps(sections)) / 20)


class FakeRouter:

    def __init__(self, answer):
        self.answer = answer
        self.calls = 0

    async def askJson(self, task, schema, messages, **kw):
        self.calls += 1
        if self.answer is None:
            raise AIUnavailable("down")
        return self.answer


class TestKnowledgeModelCheck(unittest.TestCase):

    def setUp(self):
        self.folder = tempFolder(self)
        self.db = Database(self.folder / "k.db")
        self.addCleanup(self.db.close)
        self.spaceId, self.units = makeSpace(self.db, [[
            makeSection("sec1", "Mean and variance", "text", "ca", None, None, "The mean of 5 and 7 is 6."),
            makeSection("sec2", "Spread", "Spread uses the Mean and variance section.", "cb", None, None,
                        "The mean of 5 and 7 is 7.")]])
        syncModule(self.db, self.spaceId)

    def testAModelFindingIsRecordedOnceAndAFailureAddsNothing(self):
        router = FakeRouter({"contradicts": True, "detail": "the mean differs"})
        found = asyncio.run(modelIssues(self.db, router, self.spaceId, "tiny"))
        self.assertEqual(len(found), 1)
        asyncio.run(modelIssues(self.db, router, self.spaceId, "tiny"))
        rows = self.db.all("SELECT 1 FROM knowledge_issues WHERE rule='model-check'")
        self.assertEqual(len(rows), 1)
        down = FakeRouter(None)
        self.assertEqual(asyncio.run(modelIssues(self.db, down, self.spaceId, "tiny")), [])


if __name__ == "__main__":
    unittest.main()
