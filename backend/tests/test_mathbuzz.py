import tempfile
import unittest
from unittest import mock

from learnanything.mathbuzz import bkt, diagnostic, grade, hint, store
from learnanything.mathbuzz.diagnostic import Diagnostic, maxQuestions

from testing import AppTestCase, makeClient, makeSettings, tempFolder


def simulate(learner, goal=None):
    d = Diagnostic(goal)
    q = d.nextQuestion()
    n = 0
    while q is not None:
        q = d.answer(q["id"], learner(q))
        n += 1
        assert n <= maxQuestions
    return d, n


class GradeTests(unittest.TestCase):

    def test_equivalences(self):
        cases = [("1/2", "0.5", "number"), ("2(x+3)", "2x+6", "expr"), ("x=3", "3", "equation"),
                 ("3", "x=3", "equation"), ("x^2+7x+10", "(x+2)(x+5)", "expr"), ("y = 2x - 1", "2*x-1", "expr"),
                 ("0.75", "3/4", "number"), ("−5", "-5", "number")]
        for given, want, kind in cases:
            self.assertTrue(grade.isCorrect(given, want, kind), (given, want))

    def test_wrong(self):
        self.assertFalse(grade.isCorrect("2x+5", "2x+6", "expr"))
        self.assertFalse(grade.isCorrect("4", "3", "number"))
        self.assertFalse(grade.isCorrect("5", "2*x", "expr"))

    def test_garbage_never_raises(self):
        for bad in ["", "   ", "__import__('os').system('ls')", "x" * 500, "1/0", "(((", "a.__class__", "lambda: 1",
                    "open('f')", "[1,2]", "💥", None, 5, "x=", "==", "sqrt(", "9**9**9**9"]:
            self.assertFalse(grade.isCorrect(bad, "3", "number"), bad)


class DataTests(unittest.TestCase):

    def test_graph_is_dag_and_answers_grade(self):
        skills = diagnostic.skillsById()
        self.assertGreaterEqual(len(skills), 12)
        order = diagnostic.topoOrder(skills)
        self.assertEqual(len(order), len(skills))
        position = {s: i for i, s in enumerate(order)}
        for s in skills.values():
            for p in s["prereqs"]:
                self.assertLess(position[p], position[s["id"]])
            self.assertGreaterEqual(len(s["questions"]), 4)
            self.assertIn(s["widget"]["kind"], ("function", "fraction", "numberline"))
            self.assertTrue(s["tasks"])
            for lang in ("en", "es"):
                self.assertTrue(s["title"][lang] and s["idea"][lang])
        #no cycles: ancestors never contain the skill itself
        for s in skills:
            self.assertNotIn(s, bkt.ancestors(skills, s))
        for q in diagnostic.questionsById().values():
            self.assertTrue(grade.isCorrect(q["answer"], q["answer"], q["kind"]), q["id"])
            self.assertIn(q["difficulty"], (1, 2, 3))
            self.assertTrue(q["hint"]["en"] and q["hint"]["es"] and q["prompt"]["es"])


class DiagnosticTests(unittest.TestCase):

    def test_all_correct(self):
        d, n = simulate(lambda q: True)
        self.assertLessEqual(n, 12)
        known = [p for p in d.result() if p["status"] == "known"]
        self.assertGreaterEqual(len(known), 10)

    def test_all_wrong_starts_at_root(self):
        d, n = simulate(lambda q: False)
        self.assertLessEqual(n, maxQuestions)
        result = d.result()
        self.assertEqual(result[0]["skill"], "arithmetic")
        self.assertEqual(result[0]["status"], "next")
        self.assertTrue(all(p["status"] != "known" for p in result))

    def test_goal_restricts(self):
        d, n = simulate(lambda q: False, goal="straight-lines")
        wanted = {"straight-lines", "linear-equations", "expressions", "negatives", "fractions", "arithmetic"}
        self.assertEqual({p["skill"] for p in d.result()}, wanted)
        for qid in d.asked:
            self.assertIn(diagnostic.questionsById()[qid]["skill"], wanted)

    def test_mixed_learner_bounded(self):
        for seed in range(30):
            import random
            rng = random.Random(seed)
            d, n = simulate(lambda q: rng.random() < 0.5)
            self.assertTrue(1 <= n <= maxQuestions)

    def test_no_repeat_questions(self):
        d, n = simulate(lambda q: True)
        self.assertEqual(len(d.asked), len(set(d.asked)))

    def test_direct_evidence_beats_propagation(self):
        d = Diagnostic()
        by = diagnostic.questionsById()
        for qid, ok in [("straight-lines-3", True), ("straight-lines-5", True), ("linear-equations-3", False),
                        ("expressions-3", False), ("negatives-3", False), ("linear-equations-4", False),
                        ("expressions-4", False), ("fractions-3", False)]:
            d.current = by[qid]
            d.answer(qid, ok)
        self.assertGreaterEqual(d.mastery["straight-lines"], 0.5)

    def test_bkt_direction(self):
        self.assertGreater(bkt.update(0.35, True), 0.35)
        self.assertLess(bkt.update(0.35, False), 0.35)


class HintTests(unittest.TestCase):

    def question(self):
        return diagnostic.questionsById()["linear-equations-3"]

    def test_model_hint(self):
        class R:
            def json(self):
                return {"message": {"content": "What could you do to both sides first?"}}
        with mock.patch.object(hint, "pickModel", return_value="m"), mock.patch.object(hint.httpx, "post", return_value=R()):
            out = hint.makeHint(self.question(), "5", "en")
        self.assertEqual(out["source"], "model")

    def test_leak_falls_back(self):
        class R:
            def json(self):
                return {"message": {"content": "The answer is 6."}}
        with mock.patch.object(hint, "pickModel", return_value="m"), mock.patch.object(hint.httpx, "post", return_value=R()):
            out = hint.makeHint(self.question(), "5", "en")
        self.assertEqual(out["source"], "canned")
        self.assertEqual(out["hint"], self.question()["hint"]["en"])

    def test_error_falls_back(self):
        with mock.patch.object(hint, "pickModel", return_value="m"), mock.patch.object(hint.httpx, "post", side_effect=OSError):
            out = hint.makeHint(self.question(), "5", "es")
        self.assertEqual(out["source"], "canned")
        self.assertEqual(out["hint"], self.question()["hint"]["es"])


class ApiTests(AppTestCase, unittest.TestCase):

    def setUp(self):
        store.dataDir = None
        self.addCleanup(setattr, store, "dataDir", None)
        self.startApp()

    def test_token_required(self):
        bare = self.enterContext(makeClient(self.settings, headers={}))
        self.assertEqual(bare.get("/api/mathbuzz/skills").status_code, 401)

    def test_skills_and_quiz(self):
        skills = self.client.get("/api/mathbuzz/skills?lang=es").json()["skills"]
        self.assertGreaterEqual(len(skills), 12)
        self.assertIsInstance(skills[0]["title"], str)
        quiz = self.client.get("/api/mathbuzz/quiz/fractions").json()["questions"]
        self.assertEqual(len(quiz), 3)
        self.assertNotIn("answer", quiz[0])
        self.assertEqual(self.client.get("/api/mathbuzz/quiz/nope").status_code, 404)

    def test_full_flow(self):
        self.assertEqual(self.client.get("/api/mathbuzz/state").json()["path"], [])
        r = self.client.post("/api/mathbuzz/diagnostic/start", json={"goal": None, "lang": "en"}).json()
        sid, q = r["sessionId"], r["question"]
        self.assertEqual(r["progress"], {"asked": 0, "max": 15})
        for _ in range(16):
            ans = self.client.get(f"/api/mathbuzz/answer/{q['id']}").json()["answer"]
            out = self.client.post("/api/mathbuzz/diagnostic/answer",
                                   json={"sessionId": sid, "questionId": q["id"], "answer": ans}).json()
            self.assertTrue(out["correct"])
            if out["done"]:
                break
            q = out["question"]
        self.assertTrue(out["done"])
        self.assertEqual(out["path"][0]["status"], "known")
        state = self.client.get("/api/mathbuzz/state").json()
        self.assertEqual(len(state["path"]), len(out["path"]))
        self.assertTrue((self.settings.dataDir / "mathbuzz.json").exists())

    def test_check_and_hint(self):
        c = self.client.post("/api/mathbuzz/check", json={"questionId": "fractions-1", "answer": "0.75"}).json()
        self.assertTrue(c["correct"])
        self.assertGreater(c["mastery"]["fractions"], 0.35)
        with mock.patch.object(hint, "pickModel", return_value=None):
            h = self.client.post("/api/mathbuzz/hint", json={"questionId": "fractions-1", "answer": "1", "lang": "en"}).json()
        self.assertEqual(h["source"], "canned")
        self.assertEqual(self.client.post("/api/mathbuzz/check", json={"questionId": "zzz", "answer": "1"}).status_code, 404)
        self.assertEqual(self.client.post("/api/mathbuzz/diagnostic/answer",
                                          json={"sessionId": "x", "questionId": "y", "answer": "1"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
