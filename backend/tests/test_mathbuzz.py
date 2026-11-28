import tempfile
import unittest
from unittest import mock

from learnanything.mathbuzz import bkt, diagnostic, grade, guard, hint, store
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

    def test_lenient_forms(self):
        cases = [("0.75", "3/4"), ("0.33", "1/3"), ("0.333", "1/3"), (".5", "1/2"), (" 1 / 2 ", "0.5"), ("6×7", "42"),
                 ("12 ÷ 4", "3"), ("−5", "-5"), ("x = 3", "3"), ("+5", "5"), ("5.", "5"), ("0,75", "3/4"),
                 ("0.67", "2/3"), ("1,5", "3/2")]
        for given, want in cases:
            self.assertTrue(grade.isCorrect(given, want, "number"), (given, want))
        self.assertTrue(grade.isCorrect("y=2x+1", "2*x+1", "expr"))
        self.assertTrue(grade.isCorrect("x = 3", "3", "equation"))
        for given in ("0.3", "0.34", "0.5"):
            self.assertFalse(grade.isCorrect(given, "1/3", "number"), given)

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
            for lang in ("en", "es"):
                self.assertTrue(2 <= len(q["steps"][lang]) <= 4 and all(q["steps"][lang]), q["id"])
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

    #the real guard reads this machine's memory and load, which would make these tests flaky
    def setUp(self):
        patcher = mock.patch.object(hint.guard, "canRunModel", return_value=(True, "ok"))
        patcher.start()
        self.addCleanup(patcher.stop)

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


class GuardTests(unittest.TestCase):

    def mem(self, gb):
        return mock.Mock(available=int(gb * 2**30))

    def test_low_memory_uses_canned_without_calling_ollama(self):
        question = diagnostic.questionsById()["linear-equations-3"]
        with mock.patch.object(guard.psutil, "virtual_memory", return_value=self.mem(0.5)), \
                mock.patch.object(guard.os, "getloadavg", return_value=(0.1, 0, 0)), \
                mock.patch.object(hint, "pickModel", return_value="m"), \
                mock.patch.object(hint.httpx, "post") as post:
            out = hint.makeHint(question, "5", "en")
        post.assert_not_called()
        self.assertEqual(out["source"], "canned")
        self.assertEqual(out["reason"], "low memory")
        self.assertEqual(out["hint"], question["hint"]["en"])

    def test_ai_off_and_high_load(self):
        with mock.patch.dict(guard.os.environ, {"MATHBUZZ_AI": "off"}):
            self.assertFalse(guard.canRunModel()[0])
        with mock.patch.dict(guard.os.environ, {"MATHBUZZ_AI": ""}), \
                mock.patch.object(guard.psutil, "virtual_memory", return_value=self.mem(8)), \
                mock.patch.object(guard.os, "cpu_count", return_value=2), \
                mock.patch.object(guard.os, "getloadavg", return_value=(3.5, 0, 0)):
            ok, reason = guard.canRunModel()
        self.assertFalse(ok)
        self.assertEqual(reason, "high load")

    def test_payload_has_keep_alive_and_thread_limit(self):
        class R:
            def json(self):
                return {"message": {"content": "What could you do to both sides first?"}}
        question = diagnostic.questionsById()["linear-equations-3"]
        with mock.patch.object(hint, "pickModel", return_value="m"), \
                mock.patch.object(guard, "canRunModel", return_value=(True, "ok")), \
                mock.patch.object(guard, "modelOptions", return_value={"num_thread": 3, "num_ctx": 1024}), \
                mock.patch.object(hint.httpx, "post", return_value=R()) as post:
            out = hint.makeHint(question, "5", "en")
        body = post.call_args.kwargs["json"]
        self.assertEqual(out["source"], "model")
        self.assertEqual(body["keep_alive"], "2m")
        self.assertEqual(body["options"]["num_thread"], 3)
        self.assertEqual(body["options"]["num_ctx"], 1024)
        self.assertEqual(body["options"]["num_predict"], 80)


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

    def test_steps_endpoints(self):
        a = self.client.get("/api/mathbuzz/answer/fractions-1?lang=es").json()
        self.assertEqual(a["answer"], "3/4")
        self.assertIn("Denominador", a["steps"][0])
        ok = self.client.post("/api/mathbuzz/check", json={"questionId": "fractions-1", "answer": "0.75"}).json()
        self.assertTrue(ok["steps"])
        bad = self.client.post("/api/mathbuzz/check", json={"questionId": "fractions-1", "answer": "1", "lang": "es"}).json()
        self.assertNotIn("steps", bad)

    def test_export_and_delete_progress(self):
        self.client.post("/api/mathbuzz/check", json={"questionId": "fractions-1", "answer": "0.75"})
        exported = self.client.get("/api/mathbuzz/export")
        self.assertEqual(exported.status_code, 200)
        self.assertEqual(exported.headers["content-disposition"], "attachment; filename=\"mathbuzz-progress.json\"")
        self.assertIn("mastery", exported.json())
        self.assertTrue((self.settings.dataDir / "mathbuzz.json").exists())
        self.assertEqual(self.client.delete("/api/mathbuzz/state").json(), {"ok": True})
        self.assertFalse((self.settings.dataDir / "mathbuzz.json").exists())
        self.assertEqual(self.client.get("/api/mathbuzz/state").json()["path"], [])
        self.assertEqual(self.client.delete("/api/mathbuzz/state").json(), {"ok": True})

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


#students cut decimals off as often as they round them
def test_truncated_decimal_is_accepted():
    from learnanything.mathbuzz.grade import isCorrect
    assert isCorrect("0.66", "2/3", "number")
    assert isCorrect("0.67", "2/3", "number")
    assert not isCorrect("0.6", "2/3", "number")


#an all-wrong learner must see 0 correct on every skill they were asked about, not the BKT prior
def test_all_wrong_path_reports_zero_correct():
    from learnanything.mathbuzz.diagnostic import Diagnostic
    d = Diagnostic(goal=None, lang="en", seed=1)
    d.nextQuestion()
    for _ in range(16):
        if d.current is None or d.isDone():
            break
        d.answer(d.current["id"], False)
    items = d.result()
    asked = [i for i in items if i["asked"]]
    assert asked, "the diagnostic asked nothing"
    assert all(i["correct"] == 0 for i in asked)
