#the blueprint check, goals, dates and weights nobody stated are removed and split concepts are merged back
import unittest

from learnanything.ai.blueprint_checks import checkBlueprint
from learnanything.ai.blueprint_checks import dateStated
from learnanything.ai.blueprint_checks import isFillerMisconception
from learnanything.ai.module_drafts import moduleBlueprintSchema
from learnanything.core.schema import validate

#three goals with dates and weights a real run of qwen2.5 14b invented
invented = [{"title": "Reinforcement Learning Project", "kind": "project", "due": "2027-02-15", "weight": 50},
            {"title": "Midterm Exam", "kind": "exam", "due": "2027-01-15"},
            {"title": "Final Exam", "kind": "exam", "due": "2027-03-15"}]


#a blueprint with every default filled
def blueprint(data):
    clean, errors = validate(moduleBlueprintSchema, data)
    if errors:
        raise AssertionError(errors)
    return clean


#a blueprint of three units with the goals given
def withGoals(goals, units=None):
    if units is None:
        units = []
        for i in range(3):
            units.append({"title": f"U{i}", "short": "u", "summary": "s", "goals": [0, 1, 2],
                          "concepts": [{"key": f"c{i}", "name": f"Concept {i}", "summary": "s"}]})
    return blueprint({"title": "Reinforcement learning", "subtitle": "s", "lead": "l", "goals": goals,
                      "units": units})


#the names of the concepts of a unit
def conceptNames(unit):
    names = []
    for c in unit["concepts"]:
        names.append(c["name"])
    return names


class TestBlueprint(unittest.TestCase):

    def testBlueprintIsCleaned(self):
        units = []
        for i in range(3):
            units.append({"title": f"U{i}", "short": "", "summary": "s", "goals": [0, 7], "document": 5,
                          "concepts": [{"key": f"C {i}", "name": "c", "summary": "s",
                                        "prerequisites": ["c-0", "nope"]}]})
        bp = blueprint({"title": "RL", "subtitle": "s", "lead": "l", "code_language": "Python 3",
                        "goals": [{"title": "g"}], "units": units})
        self.assertEqual(checkBlueprint(bp, 1), [])
        self.assertEqual(bp["units"][0]["goals"], [0])
        self.assertEqual(bp["units"][0]["document"], -1)
        self.assertEqual(bp["units"][1]["concepts"][0]["key"], "c-1")
        self.assertEqual(bp["units"][1]["concepts"][0]["prerequisites"], ["c-0"])
        self.assertEqual(bp["code_language"], "python3")

    def testInventedGoalsCollapseToOneMilestoneFromTheRequest(self):
        req = "understand reinforcement learning concepts and applications, create a course teaching me this"
        bp = withGoals(invented)
        checkBlueprint(bp, request=req, evidence="Lecture 7: RL foundations. Agents, rewards, returns.")
        self.assertEqual(len(bp["goals"]), 1)
        g = bp["goals"][0]
        self.assertEqual(g["title"], "Understand reinforcement learning concepts and applications")
        self.assertEqual(g["kind"], "milestone")
        self.assertEqual(g["due"], "")
        self.assertEqual(g["weight"], 0)
        for u in bp["units"]:
            self.assertEqual(u["goals"], [0])

    def testStatedGoalsDatesAndWeightsAreKept(self):
        bp = withGoals(invented)
        checkBlueprint(bp, request="I have a project worth 50% due 15th Feb and an exam on 2027-01-15")
        titles = []
        dues = []
        for g in bp["goals"]:
            titles.append(g["title"])
            dues.append(g["due"])
        self.assertEqual(titles, ["Reinforcement Learning Project", "Midterm Exam", "Final Exam"])
        self.assertEqual(dues, ["2027-02-15", "2027-01-15", ""])
        self.assertEqual(bp["goals"][0]["weight"], 50)
        bp2 = withGoals([{"title": "Coursework", "kind": "assessment", "due": "2027-02-15", "weight": 40}])
        checkBlueprint(bp2, request="learn RL", evidence="Assessment 2 brief: coursework worth 40%",
                       deadline="2027-02-15")
        self.assertEqual(bp2["goals"][0]["due"], "2027-02-15")
        self.assertEqual(bp2["goals"][0]["weight"], 40)

    def testDateForms(self):
        self.assertTrue(dateStated("2027-02-15", "due February 15"))
        self.assertTrue(dateStated("2027-02-15", "by 15/02/2027"))
        self.assertTrue(dateStated("2027-02-15", "hand in on the 15th of feb"))
        self.assertFalse(dateStated("2027-02-15", "due in February"))
        self.assertFalse(dateStated("2027-02-15", "15 March"))
        self.assertFalse(dateStated("", "x"))

    #real output, bellman equations are not important in RL, q-learning is not implemented
    def testFillerMisconceptionsAreDropped(self):
        unit = {"title": "U", "short": "u", "summary": "s", "concepts": [
            {"key": "bellman", "name": "Bellman equations", "summary": "Value of a state in terms of the next states.",
             "misconceptions": ["Bellman equations are not important in RL.", "Bellman equations are not used.",
                                "The value of a state does not depend on the next states.",
                                "Thinks the Bellman equation gives the optimal policy directly without solving for "
                                "values"]},
            {"key": "q", "name": "Q-learning", "summary": "s", "misconceptions": ["Q-learning is not implemented."]}]}
        bp = withGoals([], [unit, unit, unit])
        checkBlueprint(bp, request="learn RL")
        c = bp["units"][0]["concepts"]
        self.assertEqual(c[0]["misconceptions"], ["Thinks the Bellman equation gives the optimal policy directly "
                                                  "without solving for values"])
        self.assertEqual(c[1]["misconceptions"], [])
        self.assertFalse(isFillerMisconception("Confusing the discount factor with the learning rate",
                                               "Discount factor"))

    #real output, value iteration implementation and bellman equations usage next to the main concepts
    def testSplitConceptsAreMergedAndCapped(self):
        cs = [{"key": "vi", "name": "Value iteration", "summary": "s",
               "misconceptions": ["Thinks it needs a model-free agent"]},
              {"key": "vi-impl", "name": "Value Iteration Implementation", "summary": "s",
               "misconceptions": ["Stops after one sweep"]},
              {"key": "be", "name": "Bellman equations", "summary": "s"},
              {"key": "be-use", "name": "Bellman Equations Usage", "summary": "s"},
              {"key": "a", "name": "A", "summary": "s"}, {"key": "b", "name": "B", "summary": "s"},
              {"key": "c", "name": "C", "summary": "s"},
              {"key": "d", "name": "D", "summary": "s", "prerequisites": ["vi-impl"]}]
        later = {"title": "Lab", "short": "lab", "summary": "s",
                 "concepts": [{"key": "q", "name": "Introduction to Q-learning", "summary": "s"},
                              {"key": "ql", "name": "Q-learning", "summary": "s", "prerequisites": ["vi-impl"]}]}
        last = {"title": "W", "short": "w", "summary": "s", "concepts": [{"key": "w", "name": "W", "summary": "s"}]}
        bp = withGoals([], [{"title": "U", "short": "u", "summary": "s", "concepts": cs}, later, last])
        checkBlueprint(bp, request="learn RL")
        self.assertEqual(conceptNames(bp["units"][0]), ["Value iteration", "Bellman equations", "A", "B", "C"])
        self.assertIn("Stops after one sweep", bp["units"][0]["concepts"][0]["misconceptions"])
        self.assertEqual(conceptNames(bp["units"][1]), ["Q-learning"])
        self.assertEqual(bp["units"][1]["concepts"][0]["prerequisites"], ["vi"], "prerequisites follow the merge")


if __name__ == "__main__":
    unittest.main()
