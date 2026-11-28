#every pass kind of the improver in the demo, and the code pass in the sandbox
import json
import unittest

from test_refine import RefineCase
from test_refine import sectionOf

from learnanything.refine.targets import Target
from learnanything.refine.targets import applicableKinds


class TestEveryKind(RefineCase):

    def improveKind(self, kind, designOnCodePanel=False):
        sections = self.page()["sections"]
        chosen = None
        for section in sections:
            if not section.get("steps") or kind not in applicableKinds(section, "python"):
                continue
            if kind == "design" and (section.get("panel") or {}).get("kind") != "code":
                continue
            chosen = section
            break
        target = Target(self.unitId, self.moduleId, chosen["id"], chosen["heading"], kind)
        plan = self.client.portal.call(self.improver.plan, True)
        writer = plan.writer(kind)
        result = self.client.portal.call(self.improver.improve, target, writer, plan.judgeFor(writer))
        reason = self.db.one("SELECT reason FROM section_revisions WHERE accepted=0")
        self.assertTrue(result["accepted"], (result, reason))
        new = sectionOf(self.page(), chosen["id"])
        self.assertEqual(new["revision"]["kind"], kind)
        return chosen, new

    def testExplain(self):
        old, new = self.improveKind("explain")
        found = False
        for step in new["steps"]:
            for block in step["blocks"]:
                if block["type"] == "worked" and "14" in block["text"]:
                    found = True
        self.assertTrue(found)

    def testDesign(self):
        old, new = self.improveKind("design")
        self.assertGreater(sceneCount(new), sceneCount(old))

    def testChecksAddAnAnswerableQuestion(self):
        old, new = self.improveKind("checks")
        oldQuestions = checkIds(old)
        newQuestions = checkIds(new)
        self.assertEqual(len(newQuestions), len(oldQuestions) + 1)
        row = self.db.one("SELECT data_json FROM questions WHERE id=?", (newQuestions[-1],))
        self.assertEqual(json.loads(row["data_json"])["section_id"], old["id"])
        answer = self.client.post(f"/api/questions/{newQuestions[-1]}/answer", json={"response": "0", "confidence": 2})
        self.assertEqual(answer.status_code, 200, answer.text)

    def testCode(self):
        old, new = self.improveKind("code")
        found = False
        for step in new["steps"]:
            for block in step["blocks"]:
                if block["type"] == "note" and "top to bottom" in block["text"]:
                    found = True
        self.assertTrue(found)


#how many designed scenes a section has
def sceneCount(section):
    count = 0
    for step in section["steps"]:
        for block in step["blocks"]:
            if block["type"] == "visual" and block["visual"]["kind"] == "scene":
                count += 1
    return count


#the question ids of the checks of a section
def checkIds(section):
    ids = []
    for step in section["steps"]:
        for block in step["blocks"]:
            if block["type"] == "check":
                ids.append(block["question"]["id"])
    return ids


class TestCodeSandbox(RefineCase):

    def runCodePass(self, mode):
        self.provider.refineExercise = mode
        self.provider.refineJudge = "contains:running_total"
        chosen = None
        for section in self.page()["sections"]:
            if section["kind"] == "code":
                chosen = section
        oldIds = []
        for step in chosen["steps"]:
            for block in step["blocks"]:
                if block["type"] == "exercise":
                    oldIds.append(block["exercise"]["id"])
        before = self.db.one("SELECT COUNT(*) AS n FROM exercises")["n"]
        target = Target(self.unitId, self.moduleId, chosen["id"], chosen["heading"], "code")
        plan = self.client.portal.call(self.improver.plan, True)
        writer = plan.writer("code")
        result = self.client.portal.call(self.improver.improve, target, writer, plan.judgeFor(writer))
        new = sectionOf(self.page(), chosen["id"])
        exercises = []
        for step in new["steps"]:
            for block in step["blocks"]:
                if block["type"] == "exercise":
                    exercises.append(block["exercise"])
        return result, exercises, oldIds, before, new

    def testAGoodExerciseIsRunInTheSandbox(self):
        result, exercises, oldIds, before, new = self.runCodePass("good")
        self.assertTrue(result["accepted"], result)
        self.assertNotIn(exercises[0]["id"], oldIds)
        self.assertTrue(exercises[0]["runnable"])
        self.assertEqual(len(exercises[0]["test_names"]), 2)
        code = ("def running_total(xs):\n    out, t = [], 0\n    for x in xs:\n        t += x\n"
                "        out.append(t)\n    return out\n")
        checked = self.client.post(f"/api/exercises/{exercises[0]['id']}/check", json={"code": code}).json()
        self.assertTrue(checked["passed"], checked)
        #an exercise the student attempted is never replaced
        wrong = {"code": "def running_total(xs):\n    return []\n"}
        self.client.post(f"/api/exercises/{exercises[0]['id']}/check", json=wrong)
        self.assertTrue(any(self.improver.protectedBlocks(new).values()))

    def testABadTestIsDroppedByTheSandboxCheck(self):
        result, exercises, oldIds, before, new = self.runCodePass("bad")
        row = self.db.one("SELECT reason, accepted FROM section_revisions WHERE pass_kind='code'")
        if result["accepted"]:
            self.assertEqual(exercises[0]["test_names"], ["adds as it goes"])
        else:
            self.assertTrue("code check" in row["reason"] or "tests" in row["reason"])
            self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM exercises")["n"], before)


if __name__ == "__main__":
    unittest.main()
