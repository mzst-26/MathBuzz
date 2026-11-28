#coding exercises, sandboxed python checks, review only languages, the solution gate and mastery
import json
import unittest

from moduletesting import blocksOfType
from moduletesting import createModule
from moduletesting import dbOf
from moduletesting import waitReady
from testing import AppTestCase

from learnanything.orchestrator.sandbox import Sandbox

solutionCode = "def discounted_sum(rewards, gamma):\n    return sum(r * gamma ** k for k, r in enumerate(rewards))\n"
matlabCode = ("function total = discounted_sum(rewards, gamma)\n  total = 0;\n  for k = 1:numel(rewards)\n"
              "    total = total + gamma^(k-1) * rewards(k);\n  end\nend\n")


class TestExercises(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    #the first exercise of the first unit of a ready module
    def exercise(self, prefs=None):
        mid = createModule(self.client, files=[], prefs=prefs)
        m = waitReady(self.client, mid)
        page = self.client.get(f"/api/units/{m['units'][0]['id']}").json()["page"]
        return mid, blocksOfType(page, "exercise")[0]["exercise"]

    #check code and give back the result
    def check(self, exerciseId, code):
        return self.client.post(f"/api/exercises/{exerciseId}/check", json={"code": code}).json()

    def testPythonExerciseCheckAndSolutionGate(self):
        c = self.client
        mid, ex = self.exercise()
        self.assertTrue(ex["runnable"])
        self.assertEqual(ex["lang"], "python")
        self.assertEqual(len(ex["test_names"]), 3)
        self.assertTrue(ex["has_hint"])
        self.assertIn("TODO", ex["starter"])
        self.assertTrue(c.get(f"/api/exercises/{ex['id']}/hint").json()["hint"])
        self.assertEqual(c.get(f"/api/exercises/{ex['id']}/solution").status_code, 403)
        r = self.check(ex["id"], ex["starter"])
        self.assertTrue(r["ran"])
        self.assertFalse(r["passed"])
        self.assertEqual((r["level"], r["attempt"]), ("incorrect", 1))
        names = []
        for t in r["tests"]:
            names.append(t["name"])
            self.assertFalse(t["ok"])
        self.assertEqual(names, ex["test_names"])
        self.assertTrue(r["feedback"])
        self.assertFalse(r["solution_available"])
        self.assertIs(r["review_only"], False)
        #the starter or nothing does not count towards the solution
        self.check(ex["id"], "")
        wrong = self.check(ex["id"], "def discounted_sum(rewards, gamma):\n    return sum(rewards)\n")
        self.assertFalse(wrong["passed"])
        self.assertEqual(wrong["level"], "partial")
        self.assertFalse(wrong["solution_available"])
        self.assertEqual(c.get(f"/api/exercises/{ex['id']}/solution").status_code, 403)
        ok = self.check(ex["id"], solutionCode)
        self.assertTrue(ok["passed"])
        self.assertEqual((ok["level"], ok["attempt"]), ("correct", 4))
        for t in ok["tests"]:
            self.assertTrue(t["ok"])
        self.assertTrue(ok["solution_available"])
        self.assertIn("def discounted_sum", c.get(f"/api/exercises/{ex['id']}/solution").json()["solution"])
        #mastery like a check, the first attempt and the first pass at bloom apply
        rows = dbOf(c).all("SELECT a.score, q.bloom FROM attempts a JOIN questions q ON q.id=a.question_id "
                           "WHERE q.qtype='code' AND q.space_id=? ORDER BY a.created_at", (mid,))
        seen = []
        for row in rows:
            seen.append((round(row["score"], 3), row["bloom"]))
        self.assertEqual(seen, [(0.333, "apply"), (1.0, "apply")])
        self.assertEqual(self.check(ex["id"], solutionCode)["attempt"], 5)
        n = dbOf(c).one("SELECT COUNT(*) AS n FROM questions WHERE qtype='code' AND space_id=?", (mid,))["n"]
        self.assertEqual(n, 2)

    def testPythonExerciseFailuresAreReported(self):
        mid, ex = self.exercise()
        xid = ex["id"]
        syntax = self.check(xid, "def discounted_sum(rewards, gamma)\n    return 0\n")
        self.assertFalse(syntax["passed"])
        self.assertIn("Syntax error on line 1", syntax["error"])
        loop = self.check(xid, "def discounted_sum(rewards, gamma):\n    while True:\n        pass\n")
        self.assertFalse(loop["passed"])
        self.assertIn("Took longer", loop["tests"][0]["output"])
        for t in loop["tests"]:
            self.assertFalse(t["ok"])
        spam = self.check(xid, "def discounted_sum(rewards, gamma):\n    while True:\n        print('x' * 10000)\n")
        self.assertFalse(spam["passed"])
        for t in spam["tests"]:
            self.assertLessEqual(len(t["output"]), 600)
        top = self.check(xid, "while True:\n    pass\n")
        self.assertFalse(top["passed"])
        self.assertIn("Took longer", top["error"])
        self.assertEqual(len(top["tests"]), 3)
        escape = self.check(xid, "import os\ndef discounted_sum(rewards, gamma):\n    os.system('touch /tmp/la-pwned')"
                                 "\n    return 0\n")
        self.assertFalse(escape["passed"])
        self.assertIn("not allowed", escape["tests"][0]["output"])
        forged = self.check(xid, "import os\nos.write(1, b'@@0123456789abcdef0123456789abcdef@@1:\\n')\nos._exit(0)\n")
        self.assertFalse(forged["passed"])
        for t in forged["tests"]:
            self.assertFalse(t["ok"])
        read = self.check(xid, "def discounted_sum(rewards, gamma):\n    return len(open('/etc/hostname').read())\n")
        self.assertIn("can't read files", read["tests"][0]["output"])
        self.assertEqual(self.check(xid, "")["level"], "incorrect")
        self.assertEqual(self.client.post("/api/exercises/nope/check", json={"code": "x"}).status_code, 404)
        self.assertEqual(self.client.get("/api/exercises/nope/hint").status_code, 404)

    def testReviewOnlyExerciseForOtherLanguages(self):
        mid, ex = self.exercise({"code_language": "matlab"})
        self.assertEqual(ex["lang"], "matlab")
        self.assertFalse(ex["runnable"])
        self.assertEqual(ex["test_names"], [])
        r = self.check(ex["id"], matlabCode)
        self.assertIs(r["ran"], False)
        self.assertEqual(r["tests"], [])
        self.assertTrue(r["feedback"].startswith("Checked by reading, not by running"))
        self.assertIs(r["review_only"], True)
        self.assertIn(r["level"], ("correct", "partial", "incorrect"))
        self.assertEqual(r["attempt"], 1)
        row = dbOf(self.client).one("SELECT result_json FROM exercise_attempts WHERE exercise_id=?", (ex["id"],))
        self.assertIs(json.loads(row["result_json"])["ran"], False)

    def testPythonIsReviewOnlyWithoutAWorkingSandbox(self):
        mid, ex = self.exercise()
        ctx = self.client.app.state.ctx
        sandbox = Sandbox(ctx.settings.dataDir)
        sandbox.mode = None
        sandbox.reason = "no OS sandbox: install bubblewrap (bwrap) to run Python exercises"
        ctx.sandbox = sandbox
        r = self.check(ex["id"], solutionCode)
        self.assertIs(r["ran"], False)
        self.assertIs(r["review_only"], True)
        self.assertEqual(r["tests"], [])
        self.assertTrue(r["feedback"].startswith("Checked by reading, not by running (Python can't be run safely"))
        info = self.client.get("/api/system").json()["exercises"]
        self.assertEqual(info, {"mode": "review",
                                "detail": "no OS sandbox: install bubblewrap (bwrap) to run Python exercises"})


if __name__ == "__main__":
    unittest.main()
