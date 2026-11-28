#the learning algorithms are plain code, they are tested directly
import random
import unittest

from fsrs import Rating

from learnanything.learning import bandit
from learnanything.learning import graph
from learnanything.learning import mastery
from learnanything.learning import scheduling


class TestMastery(unittest.TestCase):

    def testCorrectAnswersRaiseAbilityAndWrongLowerIt(self):
        up = mastery.update(0.0, 0, 0.0, 1.0)
        down = mastery.update(0.0, 0, 0.0, 0.0)
        self.assertGreater(up.theta, 0)
        self.assertLess(down.theta, 0)
        #the steps are symmetric at a chance of one half
        self.assertAlmostEqual(abs(up.theta), abs(down.theta))

    def testGuessingCorrectionMakesChoiceSuccessLessInformative(self):
        free = mastery.update(0.0, 0, 0.0, 1.0, nOptions=0)
        choice = mastery.update(0.0, 0, 0.0, 1.0, nOptions=4)
        self.assertLess(choice.theta, free.theta)

    def testStepSizeDecaysWithAttempts(self):
        self.assertGreater(mastery.kFactor(0), mastery.kFactor(10))
        self.assertGreater(mastery.kFactor(10), mastery.kFactor(50))

    def testHardItemSuccessCountsMoreThanEasy(self):
        hard = mastery.update(0.0, 0, mastery.difficultyScale["hard"], 1.0)
        easy = mastery.update(0.0, 0, mastery.difficultyScale["easy"], 1.0)
        self.assertGreater(hard.theta, easy.theta)

    def testMasteryNeedsAttemptsHighEstimateAndAppliedRecentSuccesses(self):
        self.assertFalse(mastery.isMastered(3.0, 2, [(1, "apply"), (1, "apply")]))
        self.assertFalse(mastery.isMastered(0.5, 6, [(1, "apply"), (1, "apply")]))
        self.assertFalse(mastery.isMastered(3.0, 6, [(1, "remember"), (1, "understand")]))
        self.assertFalse(mastery.isMastered(3.0, 6, [(0.5, "apply"), (1, "apply")]))
        self.assertTrue(mastery.isMastered(3.0, 6, [(1, "apply"), (1, "understand")]))

    def testARunOfCorrectAnswersReachesMastery(self):
        theta = 0.0
        n = 0
        recent = []
        for i in range(12):
            step = mastery.update(theta, n, mastery.difficultyScale["hard"], 1.0)
            theta = step.theta
            n += 1
            recent.insert(0, (1.0, "apply"))
            if mastery.isMastered(theta, n, recent):
                break
        self.assertTrue(mastery.isMastered(theta, n, recent))
        self.assertLessEqual(n, 10)

    def testZoneOfProximalDevelopmentTargetsSeventyPercent(self):
        self.assertEqual(mastery.difficultyForTarget(-2.0), "easy")
        self.assertEqual(mastery.difficultyForTarget(2.5), "hard")

    def testColdStartInheritsFromPrerequisites(self):
        self.assertEqual(mastery.coldStartTheta([]), 0.0)
        self.assertEqual(mastery.coldStartTheta([2.0, 1.0]), 1.0)

    def testStateNamesFollowTheEvidence(self):
        self.assertEqual(mastery.stateOf(0.0, 0, False, 0), "new")
        self.assertEqual(mastery.stateOf(0.0, 0, False, 1), "learning")
        self.assertEqual(mastery.stateOf(-3.0, 3, False, 1), "struggling")
        self.assertEqual(mastery.stateOf(3.0, 8, True, 1), "mastered")

    def testProgressIsZeroWithoutEvidenceAndOneWhenMastered(self):
        self.assertEqual(mastery.progress(5.0, 0, False), 0.0)
        self.assertEqual(mastery.progress(0.0, 3, True), 1.0)
        self.assertLess(mastery.progress(5.0, 3, False), 1.0)

class TestScheduling(unittest.TestCase):

    def testRatingsAndIntervals(self):
        self.assertEqual(scheduling.ratingFor(0.2), Rating.Again)
        self.assertEqual(scheduling.ratingFor(0.6), Rating.Hard)
        self.assertEqual(scheduling.ratingFor(0.9), Rating.Good)
        self.assertEqual(scheduling.ratingFor(1.0, confident=True, fast=True), Rating.Easy)
        card = scheduling.newCardJson()
        good, dueGood = scheduling.review(card, 1.0)
        again, dueAgain = scheduling.review(card, 0.0)
        self.assertGreater(dueGood, dueAgain)
        self.assertTrue(0.0 <= scheduling.retrievability(good) <= 1.0)
        self.assertIsNone(scheduling.retrievability(None))


class TestBandit(unittest.TestCase):

    def testLearnsTheBetterStrategy(self):
        rng = random.Random(7)
        stats = {}
        rates = {"intuition": 0.3, "worked_example": 0.85, "analogy": 0.4, "formal": 0.2}
        picks = []
        for i in range(300):
            pick = bandit.choose(stats, rng)
            picks.append(pick)
            value = 0.0
            if rng.random() < rates[pick]:
                value = 1.0
            stats[pick] = bandit.reward(stats, pick, value)
        self.assertGreater(picks[-100:].count("worked_example"), 70)

    def testRewardIsClamped(self):
        self.assertEqual(bandit.reward({}, "analogy", 5.0), (2.0, 1.0))
        self.assertEqual(bandit.reward({}, "analogy", -1.0), (1.0, 2.0))


class TestGraph(unittest.TestCase):

    def testBreakCyclesKeepsStrongestEdges(self):
        edges = [("a", "b", 1.0), ("b", "c", 0.9), ("c", "a", 0.5)]
        kept = graph.breakCycles(["a", "b", "c"], edges)
        self.assertNotIn(("c", "a", 0.5), kept)
        self.assertEqual(len(kept), 2)

    def testBreakCyclesDropsSelfLoopsUnknownNodesAndDuplicates(self):
        edges = [("a", "a", 1.0), ("a", "z", 1.0), ("a", "b", 0.9), ("a", "b", 0.8)]
        self.assertEqual(graph.breakCycles(["a", "b"], edges), [("a", "b", 0.9)])

    def testTransitiveReduction(self):
        edges = [("a", "b", 1), ("b", "c", 1), ("a", "c", 1)]
        self.assertEqual(sorted(graph.transitiveReduction(edges)), [("a", "b", 1), ("b", "c", 1)])

    def testTopologicalOrderRespectsPrerequisites(self):
        order = graph.topoOrder(["c", "b", "a"], [("a", "b"), ("b", "c")])
        self.assertEqual(order, ["a", "b", "c"])

    def testPriorityBreaksTies(self):
        order = graph.topoOrder(["x", "y", "z"], [], {"x": 2, "y": 1, "z": 3})
        self.assertEqual(order, ["y", "x", "z"])

    def testDepthLevels(self):
        levels = graph.depthLevels(["a", "b", "c"], [("a", "b"), ("b", "c")])
        self.assertEqual(levels, {"a": 0, "b": 1, "c": 2})

    def testFrontierPrefersReadyConceptsAndNeverStrandsTheStudent(self):
        a = graph.Candidate("a", "mastered", 0.9, 0.5, 1, [])
        b = graph.Candidate("b", "new", 0.5, 0.9, 2, ["a"])
        c = graph.Candidate("c", "new", 0.5, 0.9, 3, ["b"])
        found = graph.frontier([a, b, c], {"a"})
        ids = []
        for item in found:
            ids.append(item.id)
        self.assertEqual(ids, ["b"])
        #nothing mastered and every concept has prerequisites, the fewest unmet come first
        x = graph.Candidate("x", "new", 0.5, 0.5, 1, ["y"])
        y = graph.Candidate("y", "new", 0.5, 0.5, 2, ["z", "x"])
        self.assertEqual(graph.frontier([x, y], set())[0].id, "x")

    def testConceptKeysAreStable(self):
        self.assertEqual(graph.conceptKey("Bayes' Theorem"), "bayes-theorem")
        self.assertEqual(graph.conceptKey("Ångström units!"), "angstrom-units")
        self.assertEqual(graph.conceptKey("!!!"), "concept")
