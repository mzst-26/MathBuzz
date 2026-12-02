#lightweight background work, prompts from the section neighbourhood, a measured budget, the smallest adequate model
import json
import sys
import time
import unittest
from unittest import mock

from test_refine import RefineFake
from test_refine import improverOf
from test_refine import pageOf
from test_refine import sectionOf
from test_refine import tickOf
from test_refine_flow import StandInBuilder
from test_refine_flow import noPassages
from test_refine_flow import noProblems
from test_refine_flow import standInContext
from test_refine_flow import teachSection
from test_refine_units import macModels
from test_refine_units import memory
from testing import AppTestCase
from testing import lowMemoryOff

from learnanything.core.coord import activity
from learnanything.knowledge.context import sizeOf
from learnanything.refine import bridge
from learnanything.refine import passes
from learnanything.refine import resources
from learnanything.refine import settings
from learnanything.refine.revisions import record
from learnanything.refine.settings import Yielded


#a fake provider that keeps the size of every prompt of the improver
class PromptFake(RefineFake):

    def __init__(self):
        super().__init__()
        self.prompts = []

    async def chat(self, model, messages, opts):
        title = (opts.schema or {}).get("title", "")
        if title in ("RefineCritique", "SectionPatch", "RefineJudge"):
            text = ""
            for message in messages:
                text += message.content
            self.prompts.append((title, text))
        return await super().chat(model, messages, opts)


#a ready section that is only filler, its step ids stay clear of the teach section
def fillerSection(i):
    step = {"id": f"s{100 + i}", "title": f"Filler step {i}", "level": "simple", "concept_id": None,
            "blocks": [{"type": "md", "text": f"Filler text number {i}. " * 40}]}
    return {"id": f"f{i}", "nav": f"F{i}", "kind": "teach", "heading": f"Filler section {i}", "lead": f"Lead {i}",
            "panel": None, "steps": [step], "status": "ready"}


class TestLightPasses(AppTestCase, unittest.TestCase):

    fillers = 30

    def setUp(self):
        lowMemoryOff(self)
        self.provider = PromptFake()
        self.startApp(self.provider)
        self.db = self.client.app.state.ctx.db
        moment = time.time()
        profile = json.dumps({"module": True, "prefs": {"code_language": "python"}})
        self.db.execute("INSERT INTO spaces(id,title,goal,profile_json,created_at,updated_at) "
                        "VALUES ('sp1','RL','g',?,?,?)", (profile, moment, moment))
        sections = []
        for i in range(self.fillers):
            sections.append(fillerSection(i))
        sections.append(teachSection())
        page = {"sections": sections, "next_step": 1000, "build_id": "b1"}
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

    #make the explain pass of the teach section the next one
    def pickExplain(self):
        target = self.improver.pickTarget()
        while target and not (target.kind == "explain" and target.sectionId == "sec1"):
            record(self.improver.db, target, target.kind, False, "test skip")
            target = self.improver.pickTarget()
        return target

    def testPromptsUseTheNeighbourhoodAndNotTheWholeUnit(self):
        self.assertIsNotNone(self.pickExplain())
        self.assertEqual(tickOf(self.client, self.improver), "accepted", self.improver.state)
        self.assertGreaterEqual(len(self.provider.prompts), 2)
        for title, text in self.provider.prompts:
            if title != "RefineJudge":
                self.assertIn("Filler section 29", text)
            self.assertNotIn("Filler section 3:", text)
            self.assertNotIn("Filler section 10", text)
            self.assertLess(len(text), settings.passPromptChars)
        section = sectionOf(pageOf(self.client, "u1"), "sec1")
        self.assertEqual(section["revision"]["kind"], "explain")

    def testTheBudgetIsLoggedWithPromptCharsAndPeakModel(self):
        self.pickExplain()
        tickOf(self.client, self.improver)
        rows = json.loads(self.db.getMeta(settings.budgetKey))
        row = rows[-1]
        self.assertEqual(row["sectionId"], "sec1")
        self.assertEqual(row["kind"], "explain")
        self.assertGreater(row["promptChars"], 0)
        self.assertLessEqual(row["promptChars"], settings.passPromptChars)
        names = []
        for call in row["calls"]:
            names.append(call["call"])
        self.assertEqual(names, ["review", "rewrite", "judge"])
        self.assertGreater(row["contextChars"], 0)
        self.assertLessEqual(row["contextChars"], settings.contextChars + 600)
        self.assertGreaterEqual(row["peakModelBytes"], 0)

    def testBudgetStaysFlatWhenTheUnitGrows(self):
        self.pickExplain()
        tickOf(self.client, self.improver)
        small = json.loads(self.db.getMeta(settings.budgetKey))[-1]["promptChars"]
        page = pageOf(self.client, "u1")
        extra = []
        for i in range(30, 90):
            extra.append(fillerSection(i))
        page["sections"] = extra + page["sections"]
        self.db.execute("UPDATE units SET page_json=? WHERE id='u1'", (json.dumps(page),))
        self.db.execute("DELETE FROM section_revisions")
        self.provider.prompts = []
        self.pickExplain()
        tickOf(self.client, self.improver)
        big = json.loads(self.db.getMeta(settings.budgetKey))[-1]["promptChars"]
        self.assertLess(abs(big - small), 1500)

    def testNoPassStartsWhileTheLearnerIsActive(self):
        target = self.pickExplain()
        state = self.improver.startPass(target, "m", "m")
        held = activity.foreground("student")

        async def run():
            async with held:
                await self.improver.improveSection(state, target, "m", "m")

        with self.assertRaises(Yielded):
            self.client.portal.call(run)
        self.assertEqual(self.provider.prompts, [])

    def testAPromptOverTheBudgetIsNotSent(self):
        self.pickExplain()
        with mock.patch.object(settings.PassBudget, "fits", return_value=False):
            result = tickOf(self.client, self.improver)
        self.assertEqual(result, "rejected")
        self.assertEqual(self.provider.prompts, [])

    def testTheKnowledgeNodeFollowsAnAcceptedPass(self):
        self.pickExplain()
        tickOf(self.client, self.improver)
        node = self.db.one("SELECT version FROM knowledge_sections WHERE id='u1:sec1'")
        self.assertEqual(node["version"], 2)
        change = self.db.one("SELECT revision_id FROM knowledge_changes WHERE node_id='u1:sec1' AND version=2")
        self.assertIsNotNone(change["revision_id"])


class TestSmallestAdequateModel(unittest.TestCase):

    def testLightModePicksTheSmallestTierThatFits(self):
        light = resources.makePlan(macModels(), memory(100, 128), "light", 6)
        self.assertEqual(light.models["explain"], "qwen2.5:7b")
        self.assertEqual(light.models["checks"], "qwen2.5:7b")
        self.assertLessEqual(light.needs[light.models["code"]], light.needs["qwen2.5:7b"])

    def testTheCurrentChoiceStaysWithoutATiersModule(self):
        plain = resources.makePlan(macModels(), memory(48), "balanced", 6, smallest=False)
        with mock.patch.dict(sys.modules, {"learnanything.ai.tiers": None}):
            same = resources.makePlan(macModels(), memory(48), "balanced", 6, smallest=True)
        self.assertEqual(plain.models, same.models)

    def testABrokenPickModelKeepsTheCurrentChoice(self):
        plain = resources.makePlan(macModels(), memory(48), "balanced", 6, smallest=False)
        with mock.patch("learnanything.ai.tiers.pickModel", side_effect=ValueError("broken")):
            same = resources.makePlan(macModels(), memory(48), "balanced", 6, smallest=True)
        self.assertEqual(plain.models, same.models)

    def testThoroughModeKeepsTheStrongestModels(self):
        plan = resources.makePlan(macModels(), memory(100, 128), "thorough", 6)
        self.assertEqual(plan.models["code"], "qwen2.5-coder:32b")

    def testAModelAlreadyInMemoryIsNotSwappedForASmallerOne(self):
        plan = resources.makePlan(macModels({"qwen2.5:14b": int(11 * resources.gb)}), memory(16), "balanced", 6)
        self.assertEqual(plan.models["explain"], "qwen2.5:14b")


class TestBudgetNumbers(unittest.TestCase):

    def testPassBudgetAddsCallsAndTakesThePeakModel(self):
        budget = settings.PassBudget("explain", 1000)
        budget.useModel("a", 2 * resources.gb)
        budget.useModel("b", 5 * resources.gb)
        budget.addEstimate("judge", 300)
        self.assertEqual(budget.total(), 300)
        self.assertEqual(budget.peakModelBytes(), 5 * resources.gb)
        self.assertTrue(budget.fits(700))
        self.assertFalse(budget.fits(701))
        self.assertEqual(sizeOf({"a": 1}), len(json.dumps({"a": 1})))


if __name__ == "__main__":
    unittest.main()
