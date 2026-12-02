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

    def testExpandRejectsBrackets(self):
        self.assertFalse(grade.isCorrect("2(x+3)", "2*x+6", "expr", form="expanded"))
        self.assertTrue(grade.isCorrect("2x+6", "2*x+6", "expr", form="expanded"))
        self.assertTrue(grade.isCorrect("6+2x", "2*x+6", "expr", form="expanded"))

    def testFactoriseNeedsBrackets(self):
        self.assertTrue(grade.isCorrect("3(2x+3)", "3*(2*x+3)", "expr", form="factored"))
        self.assertFalse(grade.isCorrect("6x+9", "3*(2*x+3)", "expr", form="factored"))

    def testFactoriseQuadratic(self):
        self.assertTrue(grade.isCorrect("(x+3)(x+2)", "(x+2)*(x+3)", "expr", form="factored"))
        self.assertFalse(grade.isCorrect("x^2+5x+6", "(x+2)*(x+3)", "expr", form="factored"))

    def testSimplifyMergesPowers(self):
        self.assertTrue(grade.isCorrect("x^7", "x**7", "expr", form="simplified"))
        self.assertFalse(grade.isCorrect("x^3*x^4", "x**7", "expr", form="simplified"))

    def testNoFormKeepsOldBehaviour(self):
        self.assertTrue(grade.isCorrect("2(x+3)", "2*x+6", "expr"))
        self.assertTrue(grade.isCorrect("x^3*x^4", "x**7", "expr", form=None))
        self.assertTrue(grade.isCorrect("x^2", "x^2", "expr", form="unknown"))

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
            self.assertIn(s["widget"]["kind"], ("function", "fraction", "numberline", "vectors3d", "surface3d"))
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

    def test_weak_prereq_hint(self):
        q = self.question()
        pre = diagnostic.skillsById()[q["skill"]]["prereqs"][0]
        class R:
            def json(self): return {"message": {"content": "Which operation undoes adding?"}}
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(store, "dataDir", None), mock.patch.object(hint, "pickModel", return_value="m"), \
                mock.patch.object(hint.httpx, "post", return_value=R()) as post:
            store.setDataDir(d)
            try:
                store.save({"mastery": {pre: 0.2}})
                out = hint.makeHint(q, "5", "en")
                store.save({"mastery": {pre: 0.9}})
                fine = hint.makeHint(q, "5", "en")
            finally:
                store.dataDir = None
        self.assertEqual(out["prereq"]["skill"], pre)
        self.assertIn("shaky on", post.call_args_list[0].kwargs["json"]["messages"][1]["content"])
        self.assertNotIn("prereq", fine)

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

    def test_hint_feedback(self):
        body = {"questionId": "fractions-1", "hint": "Think parts", "model": "m", "helpful": True}
        self.assertEqual(self.client.post("/api/mathbuzz/hint/feedback", json=body).json(), {"ok": True})
        path = self.settings.dataDir / "mathbuzz" / "hint_feedback.jsonl"
        self.assertEqual(len(path.read_text().splitlines()), 1)
        self.assertEqual(self.client.post("/api/mathbuzz/hint/feedback", json={**body, "questionId": "zzz"}).status_code, 404)
        with mock.patch.object(store, "feedbackCap", 3):
            for _ in range(5):
                self.client.post("/api/mathbuzz/hint/feedback", json=body)
        self.assertEqual(len(path.read_text().splitlines()), 3)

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


class RecommendTests(AppTestCase, unittest.TestCase):

    def setUp(self):
        store.dataDir = None
        self.addCleanup(setattr, store, "dataDir", None)
        self.startApp()
        db = self.client.app.state.ctx.db
        db.execute("INSERT INTO spaces(id, title, goal, created_at, updated_at) VALUES (?,?,?,?,?)",
                   ("eig", "Eigenvectors", "Understand eigenvectors of a matrix", 1.0, 1.0))

    def ask(self, moduleId):
        return self.client.get(f"/api/mathbuzz/recommend?moduleId={moduleId}")

    def test_eigenvectors_map_to_simultaneous_equations(self):
        data = self.ask("eig").json()
        skills = [n["skill"] for n in data["needed"]]
        self.assertIn("simultaneous-equations", skills)
        self.assertLessEqual(len(skills), 4)
        self.assertFalse(data["placementTaken"])
        self.assertEqual(data["moduleId"], "eig")
        self.assertTrue(all(n["reason"] and n["title"] for n in data["needed"]))
        order = diagnostic.topoOrder(diagnostic.skillsById(), set(skills))
        self.assertEqual(skills, order)

    def test_known_skills_are_left_out(self):
        mastery = {s: 0.95 for s in diagnostic.skillsById()}
        mastery["simultaneous-equations"] = 0.3
        store.setDataDir(self.folder)
        store.save({"mastery": mastery, "goal": None, "direct": {}})
        data = self.ask("eig").json()
        self.assertEqual([n["skill"] for n in data["needed"]], ["simultaneous-equations"])
        self.assertTrue(data["placementTaken"])

    def test_fundamentals_and_unknown_modules_need_nothing(self):
        self.assertEqual(self.ask("fundamentals").json()["needed"], [])
        self.assertEqual(self.ask("nope").json()["needed"], [])
        self.assertEqual(self.client.get("/api/mathbuzz/recommend").status_code, 422)


class FundamentalsModuleTests(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def unitsOf(self):
        return self.client.get("/api/modules/fundamentals").json()

    #the fundamentals have a concept map: one concept per skill and the prerequisite edges between them
    def test_concept_map(self):
        m = self.client.get("/api/spaces/fundamentals/map").json()
        import json, os
        from learnanything.mathbuzz import fundamentals_module
        detail = fundamentals_module.loadDetail()
        subs = [x for v in detail.values() for x in v]
        self.assertEqual(len(m["concepts"]), len(subs))
        self.assertGreater(len(m["edges"]), len(subs))
        ids = {c["id"] for c in m["concepts"]}
        self.assertTrue(all(e["src"] in ids and e["dst"] in ids for e in m["edges"]))

    def test_created_once_with_twelve_units_of_four_sections(self):
        m = self.unitsOf()
        self.assertEqual(m["title"], "Maths fundamentals")
        self.assertEqual(m["status"], "ready")
        self.assertEqual(len(m["units"]), 13)
        self.assertEqual(m["units"][0]["title"], diagnostic.skillsById()["arithmetic"]["title"]["en"])
        for u in m["units"]:
            self.assertEqual([s["nav"] for s in u["sections"]], ["The idea", "Try it", "Worked example", "Check yourself"])
            self.assertEqual({s["status"] for s in u["sections"]}, {"ready"})
        d = self.client.get(f"/api/units/{m['units'][1]['id']}").json()
        blocks = [s["steps"][0]["blocks"][0] for s in d["page"]["sections"]]
        self.assertEqual(blocks[1], {"type": "mathbuzz-widget", "skill": "fractions"})
        self.assertEqual(blocks[3], {"type": "mathbuzz-quiz", "skill": "fractions"})

    def test_idempotent_across_restart(self):
        from learnanything.mathbuzz import fundamentals_module as fm
        ctx = self.client.app.state.ctx
        ctx.db.execute("UPDATE units SET studied=1 WHERE id=?", ("fundamentals-arithmetic",))
        fm.ensure(ctx.db)
        fm.ensure(ctx.db)
        self.assertEqual(ctx.db.one("SELECT COUNT(*) AS n FROM spaces WHERE id='fundamentals'")["n"], 1)
        self.assertEqual(ctx.db.one("SELECT COUNT(*) AS n FROM units WHERE space_id='fundamentals'")["n"], 13)
        self.assertEqual(ctx.db.one("SELECT studied FROM units WHERE id='fundamentals-arithmetic'")["studied"], 1)
        with makeClient(self.settings, self.provider) as again:
            m = again.get("/api/modules/fundamentals").json()
            self.assertEqual(len(m["units"]), 13)
            cards = [c for c in again.get("/api/modules").json() if c["id"] == "fundamentals"]
            self.assertEqual(len(cards), 1)

    def test_progress_comes_from_bkt_mastery(self):
        store.setDataDir(self.folder)
        store.save({"mastery": {"arithmetic": 0.9, "fractions": 0.5}, "goal": None})
        m = self.unitsOf()
        by = {u["id"]: u for u in m["units"]}
        self.assertTrue(by["fundamentals-arithmetic"]["studied"])
        self.assertFalse(by["fundamentals-fractions"]["studied"])
        self.assertEqual(by["fundamentals-fractions"]["mastery"], 0.5)
        self.assertEqual(m["stats"]["units_studied"], 1)

    def test_never_regenerated(self):
        r = self.client.post("/api/units/fundamentals-arithmetic/regenerate", json={})
        self.assertEqual(r.status_code, 409)
