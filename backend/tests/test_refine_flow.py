#the whole improver flow on a hand made page, the modules area is replaced by small stand ins so these tests do not
#depend on how pages are generated
import json
import time
import unittest
from unittest import mock

from test_refine import RefineFake
from test_refine import improverOf
from test_refine import pageOf
from test_refine import sectionOf
from test_refine import tickOf
from testing import AppTestCase
from testing import lowMemoryOff

from learnanything.ai.fake import refine as fakeRefine
from learnanything.refine import bridge
from learnanything.refine import passes
from learnanything.refine import writer
from learnanything.refine.revisions import record


#stands in for the page builder, a new block becomes a stored block
class StandInBuilder:

    def __init__(self, ctx, unit, concepts, vlog, stepStart):
        self.counter = stepStart
        self.created = set()

    def newStepId(self):
        stepId = f"s{self.counter}"
        self.counter += 1
        return stepId

    def block(self, block, conceptId, sectionId, stepId):
        out = {"type": block["type"], "text": block.get("text", "")}
        for key in ("say", "expr", "result"):
            if block.get(key):
                out[key] = block[key]
        return out

    def createdIds(self):
        return set(self.created)

    def dropCreated(self):
        self.created.clear()


async def noProblems(patch, final, sandbox):
    return []


async def noPassages(ctx, unit, outlineSection):
    return ""


#the module, concepts and code language of a unit
def standInContext(ctx, unit):
    return {"title": "Reinforcement learning", "level": "beginner"}, [], "python"


#a stored teach section with two steps, the second has a check the student can answer
def teachSection():
    first = {"id": "s1", "title": "Step 1: rewards", "level": "simple", "concept_id": None,
             "blocks": [{"type": "md", "text": "An agent gets a reward after each action it takes."}]}
    check = {"type": "check", "question": {"id": "q1", "type": "mcq", "prompt": "What does an agent receive?",
                                           "options": ["a reward", "a map", "a loss"]}}
    second = {"id": "s2", "title": "Step 2: returns", "level": "building", "concept_id": None,
              "blocks": [{"type": "md", "text": "The return adds up the rewards that come later."}, check]}
    return {"id": "sec1", "kind": "teach", "status": "ready", "heading": "Rewards", "lead": "What a reward is.",
            "panel": None, "steps": [first, second]}


class TestFlowOnAHandMadePage(AppTestCase, unittest.TestCase):

    def setUp(self):
        lowMemoryOff(self)
        self.provider = RefineFake()
        self.startApp(self.provider)
        self.db = self.client.app.state.ctx.db
        moment = time.time()
        profile = json.dumps({"module": True, "prefs": {"code_language": "python"}})
        self.db.execute("INSERT INTO spaces(id,title,goal,profile_json,created_at,updated_at) "
                        "VALUES ('sp1','RL','g',?,?,?)", (profile, moment, moment))
        page = {"sections": [teachSection()], "next_step": 3, "build_id": "b1"}
        self.db.execute("INSERT INTO units(id,space_id,position,title,status,page_json,outline_json,created_at,"
                        "updated_at) VALUES ('u1','sp1',0,'Unit','ready',?,?,?,?)",
                        (json.dumps(page), json.dumps({"sections": []}), moment, moment))
        data = {"type": "mcq", "prompt": "What does an agent receive?", "options": [{"text": "a reward"}],
                "correct_index": 0, "why_right": "It is what the environment gives back."}
        self.db.connection().execute("PRAGMA foreign_keys = OFF")
        self.db.execute("INSERT INTO questions(id, space_id, concept_id, qtype, prompt, data_json, created_at) "
                        "VALUES ('q1', 'sp1', 'c', 'mcq', 'p', ?, 1)", (json.dumps(data),))
        patches = [mock.patch.object(passes, "Builder", StandInBuilder),
                   mock.patch.object(bridge, "unitContext", standInContext),
                   mock.patch.object(bridge, "unitPassages", noPassages),
                   mock.patch.object(bridge, "patchCodeProblems", noProblems),
                   mock.patch.object(bridge, "validateSection", mock.Mock()),
                   mock.patch.object(bridge, "validatePage", mock.Mock()),
                   mock.patch.object(bridge, "allowedRecipes", mock.Mock(return_value=[]))]
        for patch in patches:
            self.enterContext(patch)
        self.improver = improverOf(self.client)

    def page(self):
        return pageOf(self.client, "u1")

    #make the explain pass the next one
    def pickExplain(self):
        target = self.improver.pickTarget()
        while target and target.kind != "explain":
            record(self.improver.db, target, target.kind, False, "test skip")
            target = self.improver.pickTarget()
        return target

    def testAnExplainPassIsAcceptedAndWritten(self):
        before = self.page()
        target = self.pickExplain()
        self.assertEqual(target.sectionId, "sec1")
        self.assertEqual(tickOf(self.client, self.improver), "accepted", self.improver.state)
        section = sectionOf(self.page(), "sec1")
        self.assertEqual(section["revision"]["rev"], 1)
        self.assertEqual(section["revision"]["kind"], "explain")
        self.assertEqual(section["steps"][0]["id"], "s1")
        self.assertIn("In plain words first", section["steps"][0]["blocks"][0]["text"])
        #the answered check block is carried over byte for byte
        self.assertEqual(section["steps"][1], before["sections"][0]["steps"][1])
        rows = self.db.all("SELECT rev, pass_kind FROM section_revisions WHERE rev IS NOT NULL ORDER BY rev")
        found = []
        for row in rows:
            found.append((row["rev"], row["pass_kind"]))
        self.assertEqual(found, [(0, "original"), (1, "explain")])
        self.assertEqual(self.page()["next_step"], 3)

    def testALeakingPatchIsRejectedByTheGuard(self):
        self.pickExplain()
        real = fakeRefine.patch

        def leaky(user, provider=None):
            out = real(user, provider)
            out["steps"][0]["blocks"][0]["text"] = "Remember: the right answer is “a reward”, pick that one."
            return out
        before = self.page()
        with mock.patch.object(fakeRefine, "patch", leaky):
            self.assertEqual(tickOf(self.client, self.improver), "rejected")
        row = self.db.one("SELECT reason FROM section_revisions WHERE rev IS NULL ORDER BY created_at DESC")
        self.assertIn("answer-key guard", row["reason"])
        self.assertEqual(self.page(), before)

    def testTheWriteIsRefusedWhenTheStudentAnsweredMeanwhile(self):
        self.pickExplain()

        def studentChangesTheCheck():
            page = self.page()
            page["sections"][0]["steps"][1]["blocks"][1]["question"]["prompt"] = "Changed by the student?"
            self.db.execute("UPDATE units SET page_json=? WHERE id='u1'", (json.dumps(page),))
        self.provider.mutate = studentChangesTheCheck
        self.assertEqual(tickOf(self.client, self.improver), "rejected")
        row = self.db.one("SELECT reason FROM section_revisions WHERE rev IS NULL ORDER BY created_at DESC")
        self.assertIn("changed while", row["reason"])

    def testAnAnsweredCheckMustBeKeptByTheNewVersion(self):
        self.pickExplain()
        self.db.execute("INSERT INTO attempts(id, space_id, question_id, concept_id, response, score, created_at) "
                        "VALUES ('a1','sp1','q1','c','0',1.0,1)")
        protected = self.improver.protectedBlocks(self.page()["sections"][0])
        self.assertEqual(protected, {"s2": {2}})
        current = self.page()["sections"][0]
        dropped = json.loads(json.dumps(current))
        dropped["steps"][1]["blocks"].pop()
        with self.assertRaises(Exception) as caught:
            writer.Writer.checkProtected(self.improver, current, dropped)
        self.assertIn("answered a check", str(caught.exception))

    def testThePassStopsAtTheHardCap(self):
        target = self.pickExplain()
        section = sectionOf(self.page(), "sec1")
        for i in range(4):
            record(self.db, target, "explain", True, "accepted", section={"steps": []}, rev=100 + i)
        result = self.client.portal.call(self.improver.improve, target, "fake-tutor:8b", "fake-fast:3b")
        self.assertFalse(result["accepted"])
        self.assertIn("improved enough", result["message"])
        self.assertTrue(section)


    #a bug after the new section was built leaves the stored page as it was
    def testABugAfterTheBuildLeavesThePage(self):
        from learnanything.refine.loop import Improver
        target = self.pickExplain()
        before = self.page()
        real = Improver.applyPatch

        async def broken(improver, *args, **kw):
            await real(improver, *args, **kw)
            raise RuntimeError("a bug after the section was built")
        self.client.portal.call(self.improver.stop)
        Improver.applyPatch = broken
        self.addCleanup(setattr, Improver, "applyPatch", real)
        self.assertIsInstance(self.improver, Improver)
        with self.assertRaises(RuntimeError):
            self.client.portal.call(self.improver.improve, target, "fake-tutor:8b", "fake-fast:3b")
        self.assertEqual(self.page(), before)


if __name__ == "__main__":
    unittest.main()
