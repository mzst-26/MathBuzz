#findings from a real qwen2.5:14b run on 21 Nov, module Reinforcement Learning Basics, see docs/VERIFICATION.md
#A section videos, B worked examples without a calculation, C unit outlines, E the goal tags
import json
import re
import unittest
from unittest import mock

from testing import makeClient
from testing import makeSettings
from testing import tempFolder
from videohelp import Recorder
from videohelp import VideoCase
from videohelp import createModule
from videohelp import make
from videohelp import readyUnit
from videohelp import teach
from videohelp import vdb
from videohelp import waitReady
from videohelp import waitVideo

from learnanything.ai.fake import FakeProvider
from learnanything.ai.fake.module import outlineText as fakeOutline
from learnanything.ai.module_checks import outlineOverlaps
from learnanything.ai.module_drafts import draftBlockSchema
from learnanything.ai.module_drafts import outlineSectionSchema
from learnanything.ai.module_drafts import unitOutlineSchema
from learnanything.ai.module_prompts import outlineMessages
from learnanything.core.schema import cleanValue
from learnanything.ai.router import taskRoutes
from learnanything.orchestrator import recipes as R
from learnanything.modules.numbers import demoteWorked
from learnanything.modules.numbers import hasCalculation
from learnanything.modules.page import PageBuilder
from learnanything.modules.common import clipWords
from learnanything.orchestrator.scenes import makeScene
from learnanything.orchestrator.video_facts import allText
from learnanything.orchestrator.video_facts import factText
from learnanything.orchestrator.video_numbers import Allowed
from learnanything.orchestrator.videos import Facts
from learnanything.orchestrator.videos import Recipes
from learnanything.orchestrator.videos import VideoMaker
from learnanything.orchestrator.videos import planIssues
from learnanything.orchestrator.videos import sceneIssues
from test_recipes import oneModelRouter

gamma = ("The discount factor gamma decides how much a future reward is worth now. With gamma = 0.9 a reward "
         "counts for a little less each step it is delayed, so the agent still plans ahead. With gamma = 0.1 the "
         "agent only cares about rewards that come almost at once.")


#facts for a list of units about the discount factor
def gammaFacts(units, lead="", scope="section"):
    src = allText(lead, units, "The discount factor")
    allowed = Allowed(factText(lead, units, "The discount factor"))
    return Facts(scope, "The discount factor", "The discount factor", "U", "M", lead, units, src, src, allowed, set())


def gammaUnits(worked=True):
    u = [{"uid": "s1", "kind": "step", "title": "Rewards now and later", "text": gamma, "step": "s1"},
         {"uid": "s2", "kind": "step", "title": "Small and large gamma",
          "text": "A small gamma makes the agent short-sighted. A gamma near 1 makes it far-sighted.", "step": "s2"}]
    if worked:
        work = "A reward of 10 two steps away is worth 0.9 × 0.9 × 10 = 8.1 now."
        u.append({"uid": "s2b2", "kind": "work", "text": work, "say": "", "step": "s2"})
    return u


#the maths version of the gamma content: coins, a probability of each event and a worked example with numbers
coins = ("The probability of an event is the number of outcomes we want divided by the number of equally likely "
         "outcomes. A fair coin lands heads with probability 0.5, so heads is one outcome in two.")


#facts for a list of units about the probability of coins
def coinFacts(units, lead="", scope="section"):
    src = allText(lead, units, "Probability of coins")
    allowed = Allowed(factText(lead, units, "Probability of coins"))
    return Facts(scope, "Probability of coins", "Probability of coins", "U", "M", lead, units, src, src, allowed, set())


def coinUnits(worked=True):
    u = [{"uid": "s1", "kind": "step", "title": "Counting outcomes", "text": coins, "step": "s1"},
         {"uid": "s2", "kind": "step", "title": "Two events in a row",
          "text": "Independent events multiply their probabilities, so two heads in a row is less likely than one.",
          "step": "s2"}]
    if worked:
        work = "Two heads in a row: 0.5 × 0.5 = 0.25."
        u.append({"uid": "s2b2", "kind": "work", "text": work, "say": "", "step": "s2"})
    return u


def planOf(scenes):
    return {"learner_question": "Why are two heads in a row less likely than one?",
            "key_insight": "Independent chances multiply.", "misconception": "", "example": "the content's own coins",
            "hook": "Why is getting two heads in a row less likely than getting one head?",
            "scenes": scenes, "takeaways": ["Independent events multiply their probabilities.",
                                            "Each extra event makes the chance smaller."]}


def sc(title, recipe, uses, move="picture"):
    return {"title": title, "move": move, "recipe": recipe, "idea": "Each outcome has its own chance.", "uses": uses}


def hasText(texts, part):
    for t in texts:
        if part in t:
            return True
    return False


class TestPreconditions(unittest.TestCase):

    def testRecipePreconditionsFollowTheContent(self):
        ok = R.allowedRecipes(gamma)
        for generic in R.genericRecipes:
            self.assertIn(generic, ok)
        #the mistake of the real run, counts invented for count-to-prob on a section without any
        for no in ("count-to-prob", "confusion-matrix", "bayes-update", "kmeans-run", "pca-3d", "line-fit", "q-table",
                   "network-pass", "formula-callouts", "equation-parts", "table-read"):
            self.assertNotIn(no, ok, no)
        self.assertIn("discounted-return", ok)
        self.assertIn("worked-calc", ok)
        #gamma = 0.9 is an assignment, not an equation
        self.assertFalse(R.hasEquation("$\\gamma = 0.9$"))
        self.assertTrue(R.hasEquation("G = r_1 + \\gamma r_2 + \\gamma^2 r_3"))
        self.assertIn("formula-callouts", R.allowedRecipes("The return is G = r1 + γ r2 + γ² r3."))
        self.assertIn("formula-callouts", R.allowedRecipes("anything", ["eq"]))
        self.assertIn("table-read", R.allowedRecipes("x", ["table"]))
        counts = "Of 42 emails, 12 spam emails contained the word free and 30 normal emails did not."
        self.assertIn("count-to-prob", R.allowedRecipes(counts))
        self.assertNotIn("count-to-prob", R.allowedRecipes("A reward of 10 two steps away is worth 8.1 now."))
        classifier = "The classifier found 40 true positives and 10 false positives among 50 emails."
        self.assertIn("confusion-matrix", R.allowedRecipes(classifier))
        self.assertIn("kmeans-run", R.allowedRecipes("k-means moves each centroid to the mean of its cluster."))
        self.assertIn("bayes-update", R.allowedRecipes("The prior times the likelihood gives the posterior."))
        self.assertNotIn("worked-calc", R.allowedRecipes("Rewards later count for less."))

    def testPlanUsingARecipeOutsideTheAllowedListIsSentBack(self):
        rec = Recipes()
        f = coinFacts(coinUnits())
        good = planOf([sc("Counting outcomes", "curve-walk", ["s1"]),
                       sc("Two heads in a row", "worked-calc", ["s2b2"], "numbers"),
                       sc("Chance of one head", "equation-parts", ["s1"], "compare")])
        self.assertEqual(planIssues(rec, f, good), [])
        bad = planOf([sc("Counting outcomes", "curve-walk", ["s1"]),
                      sc("Counting heads", "count-to-prob", ["s2b2"], "numbers"),
                      sc("Chance of one head", "equation-parts", ["s1"], "compare")])
        why = []
        for x in planIssues(rec, f, bad):
            if "does not fit this content" in x:
                why.append(x)
        self.assertTrue(why)
        self.assertIn("count-to-prob", why[0])
        self.assertIn("use only these recipes: ", why[0])
        self.assertIn("worked-calc", why[0])
        self.assertNotIn("count-to-prob", why[0].split("use only these recipes: ")[1])


class TestPlannerPrompts(VideoCase):

    def testPlannerIsShownOnlyTheAllowedRecipes(self):
        uid, u = readyUnit(self.client)
        sec = teach(u)
        v = waitVideo(self.client, make(self.client, uid, scope="section", section_id=sec["id"])["id"])
        self.assertEqual(v["status"], "done")
        self.assertEqual(v["plan"]["by"], "model", v["plan"])
        row = {"unit_id": uid, "section_id": sec["id"], "step_id": None, "scope": "section"}
        facts = VideoMaker(self.client.app.state.ctx).facts(row)
        ok = facts.allowedRecipes(Recipes())
        system = ""
        for p in self.provider.prompts:
            if p[0] == "VideoPlan":
                system = p[1]
                break
        listed = set(re.findall(r"^- ([a-z0-9-]+) \[", system, re.M))
        self.assertEqual(listed, set(ok))
        self.assertLess(len(ok), len(R.recipeIds()))
        for scene in v["scenes"]:
            self.assertTrue(scene["recipe"] in ok or scene["source"] == "fallback")

    def testPlanPromptAsksForTheStepsInOrderAndTheWorkedExample(self):
        uid, u = readyUnit(self.client)
        sec = teach(u)
        waitVideo(self.client, make(self.client, uid, scope="section", section_id=sec["id"])["id"])
        system = ""
        for p in self.provider.prompts:
            if p[0] == "VideoPlan":
                system = p[1]
                break
        self.assertIn("map the scenes to its own steps in the order it teaches them", system)


#a provider that picks fixed recipes in turn and fills a good cycle
class PickProvider:
    name = "seq"

    def __init__(self, picks):
        self.picks = list(picks)
        self.calls = []
        self.schemas = []

    async def listModels(self):
        return []

    async def chat(self, model, messages, opts):
        title = (opts.schema or {}).get("title")
        self.calls.append(title)
        if title == "ScenePick":
            self.schemas.append(opts.schema)
            return json.dumps({"recipe": self.picks.pop(0)})
        return json.dumps(R.examplesFor("cycle")[0]["slots"])


def loopStep(text):
    return {"title": "The loop", "picture": "the update loop", "blocks": [{"type": "md", "text": text}]}


class TestScenePick(unittest.IsolatedAsyncioTestCase):

    async def testUnitPageScenePickOffersOnlyRecipesThatFit(self):
        p = PickProvider(["count-to-prob", "count-to-prob"])
        r = oneModelRouter(p, self)
        log = []
        step = loopStep("Repeat the update until nothing changes.")
        self.assertIsNone(await makeScene(r, "M", "H", step, log))
        enum = p.schemas[0]["properties"]["recipe"]["enum"]
        self.assertNotIn("count-to-prob", enum)
        self.assertIn("cycle", enum)
        #repaired once, the message names the recipes that fit
        p = PickProvider(["count-to-prob", "cycle"])
        r = oneModelRouter(p, self)
        v = await makeScene(r, "M", "H", step, log)
        self.assertEqual(v["recipe"], "cycle")
        self.assertEqual(p.calls[:2], ["ScenePick", "ScenePick"])


class TestCritic(VideoCase):

    def testCriticIsRoutedToTheFastModelFirst(self):
        self.assertEqual(taskRoutes["video_critic"], ["fast", "tutor"])

    def testEverySceneGetsACriticVerdictFromTheFastModel(self):
        uid, u = readyUnit(self.client)
        v = waitVideo(self.client, make(self.client, uid, scope="section", section_id=teach(u)["id"])["id"])
        self.assertEqual(v["status"], "done")
        self.assertIn(("fake-fast:3b", "VideoCritic"), self.provider.calls)
        rows = vdb(self.client).all("SELECT spec_source, issues_json FROM video_scenes WHERE video_id=?", (v["id"],))
        for r in rows:
            if r["spec_source"] == "recipe":
                kept = False
                for x in json.loads(r["issues_json"]):
                    if x.startswith("critic: keep"):
                        kept = True
                self.assertTrue(kept)

    def testARedoVerdictRefillsOnceWithTheCriticsNotes(self):
        uid, u = readyUnit(self.client)
        self.provider.videoCriticRedo = 1
        v = waitVideo(self.client, make(self.client, uid, scope="section", section_id=teach(u)["id"])["id"])
        self.assertEqual(v["status"], "done")
        sql = "SELECT spec_source, issues_json FROM video_scenes WHERE video_id=? AND idx=0"
        first = vdb(self.client).one(sql, (v["id"],))
        issues = json.loads(first["issues_json"])
        redo = []
        keep = False
        for x in issues:
            if x.startswith("critic: redo"):
                redo.append(x)
            if x.startswith("critic: keep"):
                keep = True
        self.assertTrue(redo)
        self.assertIn("ten immediate rewards", redo[0])
        self.assertTrue(keep)
        self.assertEqual(first["spec_source"], "recipe")
        refill = []
        for p in self.provider.prompts:
            if p[0] == "VideoScene" and "A reviewer compared" in p[2]:
                refill.append(p)
        self.assertEqual(len(refill), 1)
        self.assertIn("<<<REVIEW-", refill[0][2])
        self.assertIn("ten immediate rewards", refill[0][2])

    def testStillRedoAfterTheRefillFallsBackToThePage(self):
        uid, u = readyUnit(self.client)
        self.provider.videoCriticRedo = True
        v = waitVideo(self.client, make(self.client, uid, scope="section", section_id=teach(u)["id"])["id"])
        self.assertEqual(v["status"], "done")
        sql = "SELECT status, spec_source, issues_json FROM video_scenes WHERE video_id=?"
        rows = vdb(self.client).all(sql, (v["id"],))
        for r in rows:
            self.assertIn(r["spec_source"], ("fallback", None))
        first = json.loads(rows[0]["issues_json"])
        count = 0
        for x in first:
            if x.startswith("critic: redo"):
                count += 1
        self.assertEqual(count, 2)


class TestPlaceholders(unittest.TestCase):

    def testSpokenNumbersAreWrittenLikeTheKit(self):
        pairs = [(0.0095, "0.0095"), (8.3333, "8.33"), (12.345, "12.3"), (123.4, "123"), (1 / 3, "0.333"),
                 (9.0, "9"), (-0.5, "-0.5"), (0.0, "0"), (1.0, "1"), (2.5, "2.5")]
        for x, want in pairs:
            self.assertEqual(R.spokenNum(x), want, x)

    def testPlaceholdersAreFilledBeforeTheChecks(self):
        one = "A reward of 10 one step later is worth {r1}."
        two = "Two steps later it is worth only {r2}."
        s = {"lines": [{"left": "Later reward", "expr": "0.1 × 10", "say": one},
                       {"left": "Two steps", "expr": "0.1 × 0.1 × 10", "say": two}],
             "say_end": "So with a small gamma later rewards hardly count."}
        lines = R.spokenLines("worked-calc", s)
        self.assertTrue(lines[0].endswith("worth 1."))
        self.assertIn("0.1", lines[1])
        self.assertNotIn("{", " ".join(lines))
        self.assertNotIn("worth r1", " ".join(lines))
        f = Recipes().fill("worked-calc", s)
        self.assertIn("worth 1.", " ".join(f.says))
        #an unknown placeholder is a scene issue and is never read out as a bare word
        bad = dict(s, say_end="That is {total} in all.")
        issues, fill = sceneIssues(Recipes(), gammaFacts(gammaUnits()), "worked-calc", bad)
        self.assertTrue(hasText(issues, "{total}"))
        #numbers the code computes are checked as spoken, 19 is computed here so it may be said
        dr = {"rewards": [{"r": "10"}, {"r": "10"}], "gamma": "0.9",
              "say_intro": "The agent gets a reward of 10 now and 10 one step later.",
              "say_discount": "The later reward is multiplied by gamma, which is 0.9.",
              "say_total": "Added up, the rewards are worth {G} now."}
        why, fill = sceneIssues(Recipes(), gammaFacts(gammaUnits()), "discounted-return", dr)
        self.assertIn("worth 19 now.", " ".join(fill.says))
        self.assertFalse(hasText(why, "not in the content"), why)


class TestPlanQuality(unittest.TestCase):

    def testScenesMustCoverHalfTheStepsAndUseTheWorkedExample(self):
        rec = Recipes()
        units = coinUnits()
        units.append({"uid": "s3", "kind": "step", "title": "Independent chances",
                      "text": "Independent events do not change each other's chances.", "step": "s3"})
        units.append({"uid": "s4", "kind": "step", "title": "Choosing a method", "text": "Pick a counting method.",
                      "step": "s4"})
        f = coinFacts(units)
        oneStep = planOf([sc("Counting outcomes", "curve-walk", ["s1"]), sc("Chance shrinks", "equation-parts", ["s1"]),
                          sc("Chance of one head", "formula-callouts", ["nonsense-id"], "compare")])
        why = planIssues(rec, f, oneStep)
        self.assertTrue(hasText(why, "only 1 of the content's 4 steps"))
        found = False
        for x in why:
            if "worked example" in x and "s2b2" in x:
                found = True
        self.assertTrue(found)
        fixed = planOf([sc("Counting outcomes", "curve-walk", ["s1"]),
                        sc("Two heads in a row", "worked-calc", ["s2"], "numbers"),
                        sc("Independent chances", "formula-callouts", ["s3"], "compare")])
        #a numbers recipe on the step of the worked example counts as built on it
        self.assertEqual(planIssues(rec, f, fixed), [])
        noExample = coinFacts(coinUnits(worked=False))
        self.assertFalse(hasText(planIssues(rec, noExample, oneStep), "worked example"))


class TestWorkedExamples(unittest.TestCase):

    def testWorkedBlockWithoutACalculationBecomesAParagraph(self):
        self.assertFalse(hasCalculation("γ = 0.9 means future rewards count for less."))
        self.assertTrue(hasCalculation("0.9 × 10 = 9"))
        self.assertTrue(hasCalculation("1 + 0.9 = 1.9"))
        self.assertTrue(hasCalculation("$\\frac{1}{3}$"))
        log = []
        b = draftBlock(type="worked", text="With γ = 0.9, later rewards still matter.", expr="0.9 * 10", result="9")
        self.assertEqual(demoteWorked(b, log), {"type": "md", "text": "With γ = 0.9, later rewards still matter."})
        pb = PageBuilder.__new__(PageBuilder)
        pb.vlog = []
        block = draftBlock(type="worked", text="With γ = 0.1, only rewards now matter.", expr="0.1*10", result="1",
                       say="With gamma 0.1, only rewards now matter.")
        out = pb.block(block, None, "sec", "s1")
        #nothing is rewritten by expr
        self.assertEqual(out, {"type": "md", "text": "With γ = 0.1, only rewards now matter."})
        self.assertIn("shown as a paragraph", pb.vlog[-1])
        out = pb.block(draftBlock(type="worked", text="0.9 × 10 = 9", expr="0.9*10", result="9"), None, "sec", "s1")
        self.assertEqual(out["type"], "worked")


#a draft block with its defaults filled
def draftBlock(**fields):
    return cleanValue(draftBlockSchema, fields)


#an outline section with its defaults filled
def outlineSection(**fields):
    return cleanValue(outlineSectionSchema, fields)


#an outline with a teaching section per heading, then the cheat sheet and the quiz
def outlineOf(headings):
    secs = []
    for i in range(len(headings)):
        h = headings[i]
        secs.append(outlineSection(id=f"s{i}", nav=h[:20], kind="teach", heading=h))
    secs.append(outlineSection(id="cheatsheet", nav="Cheat sheet", kind="cheatsheet", heading="Cheat sheet"))
    secs.append(outlineSection(id="quiz", nav="Quiz", kind="quiz", heading="Check yourself"))
    outline = {"title": "Introduction to Reinforcement Learning", "lead": "x", "sections": secs}
    return cleanValue(unitOutlineSchema, outline)


others = [{"position": 2, "title": "Rewards and Return", "concepts": ["Reward", "Return"]},
          {"position": 3, "title": "Discount Factor", "concepts": ["Discount factor"]},
          {"position": 4, "title": "Q-Learning Introduction", "concepts": ["Q-learning", "Q-value"]}]


class TestUnitOverlap(unittest.TestCase):

    def testOutlineSectionsThatTeachAnotherUnitsConceptsAreFound(self):
        o = outlineOf(["An agent acts in an environment", "Rewards tell the agent how well it did",
                       "The discount factor makes later rewards count less",
                       "Q-learning learns the value of each action"])
        notes = outlineOverlaps(o, others, ["Agent", "Environment"])
        self.assertEqual(len(notes), 3)
        self.assertIn("unit 2", notes[0])
        self.assertIn("unit 3", notes[1])
        self.assertIn("unit 4", notes[2])
        #a concept this unit teaches itself is never counted
        self.assertEqual(len(outlineOverlaps(o, others, ["Agent", "Reward signal"])), 2)
        module = {"title": "RL", "other_units": others}
        unit = {"position": 1, "title": "Intro", "kind": "lesson", "summary": "x"}
        msgs = outlineMessages(module, unit, [], "")
        self.assertIn("taught in unit 3 (Discount Factor): Discount factor", msgs[1].content)
        self.assertIn("<<<OTHER_UNITS-", msgs[1].content)


#a provider whose outline of unit 1 teaches the first concept of unit 2, fix means the repair removes it
class OverlapProvider(FakeProvider):

    def __init__(self, fix):
        super().__init__()
        self.fix = fix
        self.repairs = 0
        self.responders["UnitOutline"] = self.unitOutline

    #the outline reply, it teaches a concept of unit 2 until the repair round when fix is true
    def unitOutline(self, request):
        user = request["user"]
        o = fakeOutline(user)
        if "taught in unit 2" not in user:
            return o
        name = re.search(r"taught in unit 2 \([^)]*\): ([^,\n]+)", user).group(1).strip()
        if "teach another unit's concept" in user:
            self.repairs += 1
            if self.fix:
                return o
        o["sections"].insert(1, {"id": "other", "nav": name[:20], "kind": "teach", "heading": f"{name} explained in "
                                 "full", "lead": "x", "focus": "x", "concepts": [], "page_start": 0, "page_end": 0,
                                 "visual_hint": ""})
        return o


class TestOutlineRepair(unittest.TestCase):

    def testAnOutlineTeachingAnotherUnitsConceptIsRepairedOnceThenTrimmed(self):
        for fix in (True, False):
            with self.subTest(fix=fix):
                settings = makeSettings(tempFolder(self))
                p = OverlapProvider(fix)
                with makeClient(settings, p) as c:
                    m = waitReady(c, createModule(c))
                    u1 = c.get(f"/api/units/{m['units'][0]['id']}").json()
                    self.assertEqual(u1["status"], "ready")
                    self.assertGreaterEqual(p.repairs, 1)
                    for s in u1["page"]["sections"]:
                        self.assertNotEqual(s["id"], "other")
                        self.assertNotIn("explained in full", s["heading"])


class TestGoalTags(VideoCase):

    def testFeedsTagIsClippedAtAWordBoundary(self):
        self.assertEqual(clipWords("Feeds: short goal", 60), "Feeds: short goal")
        long = "Feeds: Understand reinforcement learning well enough to implement Q-learning for the coursework"
        t = clipWords(long, 60)
        self.assertLessEqual(len(t), 60)
        self.assertTrue(t.endswith("…"))
        self.assertTrue(long.startswith(t[:-1]))
        self.assertNotEqual(t[-2], " ")
        uid, unusedUnit = readyUnit(self.client)
        db = vdb(self.client)
        unit = db.one("SELECT * FROM units WHERE id=?", (uid,))
        gid = json.loads(unit["goal_ids_json"])[0]
        db.execute("UPDATE goals SET title=? WHERE id=?", (long[len("Feeds: "):], gid))
        pb = PageBuilder(self.client.app.state.ctx, unit, [], [])
        tag = None
        for x in pb.tags():
            if x["kind"] == "goal":
                tag = x
                break
        self.assertEqual(tag["text"], t)
