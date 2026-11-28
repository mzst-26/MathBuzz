#tests of the distillation pipeline, topics, prompts, checks, generate and filter, with fake teacher replies
import json
import tempfile
import unittest
from pathlib import Path

from distilltesting import fakeGenerate
from distilltesting import makeConfig
from distilltesting import realConfig
from distilltesting import root
import common
import filter as filterStep
import generate
import prompts
import replyChecks
import teacher
import topics


class TestTopics(unittest.TestCase):

    def testTopicFileIsDiverse(self):
        found = topics.readTopics(root / "distill" / "topics.txt")
        subjects = set()
        for t in found:
            subjects.add(t["subject"])
            self.assertTrue(t["concepts"])
        self.assertTrue(len(found) >= 40)
        self.assertTrue(len(subjects) >= 10)

    def testConceptWithWrongBelief(self):
        c = topics.readConcept("variance: the average squared distance ~ it is the average distance")
        self.assertEqual(c["key"], "variance")
        self.assertEqual(c["misconceptions"], ["it is the average distance"])


class TestPrompts(unittest.TestCase):

    def setUp(self):
        self.topic = topics.readTopics(root / "distill" / "topics.txt")[1]

    def testHintMatchesRouter(self):
        source = (root / "backend" / "learnanything" / "ai" / "router.py").read_text()
        self.assertIn(prompts.hintStart, source)

    def testStudentFormatIsShorter(self):
        job = prompts.outlineJob(self.topic, "outline-001-0")
        self.assertIn(prompts.hintStart, job["messages"][0].content)
        teacherDicts = prompts.toDicts(job["messages"])
        student = prompts.studentMessages("outline", teacherDicts, job["meta"])
        self.assertEqual(len(student), 2)
        self.assertNotIn(prompts.hintStart, student[0]["content"])
        self.assertTrue(len(student[0]["content"]) < len(teacherDicts[0]["content"]) / 4)
        self.assertEqual(student[1]["content"], teacherDicts[1]["content"])

    def testTutorAndExplainKeepTheirData(self):
        job = prompts.tutorJob(self.topic, "tutor-001-0", 5)
        student = prompts.studentMessages("tutor", prompts.toDicts(job["messages"]), job["meta"])
        self.assertIn("About the student (data):", student[0]["content"])
        explain = prompts.explainJob(self.topic, "A step", "The step text about means.", "my words", "good", "e1")
        dicts = prompts.toDicts(explain["messages"])
        small = prompts.studentMessages("explain", dicts, explain["meta"])
        self.assertIn("STEP TEXT (data):", small[0]["content"])
        self.assertNotIn(prompts.hintStart, small[0]["content"])


class TestChecks(unittest.TestCase):

    def testTutorChecks(self):
        meta = {"concept": "variance", "belief": ""}
        good = ("Variance measures how spread out the data is around the mean. " * 6 +
                "Try it with 2, 4 and 6. What is the mean?")
        problems, target = replyChecks.checkReplyFor("tutor", good, meta)
        self.assertEqual(problems, [])
        short, none = replyChecks.checkReplyFor("tutor", "Variance is spread. Ok?", meta)
        self.assertTrue(short)
        self.assertEqual(none, None)
        cited, x = replyChecks.checkReplyFor("tutor", good.replace("mean?", "mean? [1]"), meta)
        self.assertTrue(cited)
        html, y = replyChecks.checkReplyFor("tutor", "<b>variance</b> " + good, meta)
        self.assertTrue(html)

    def testTutorMustCorrectABelief(self):
        meta = {"concept": "variance", "belief": "variance is not squared"}
        text = ("Variance measures how spread out the data is around the mean. " * 6 + "What is the mean?")
        problems, x = replyChecks.checkReplyFor("tutor", text, meta)
        self.assertTrue(problems)
        problems, x = replyChecks.checkReplyFor("tutor", "Not quite. " + text, meta)
        self.assertEqual(problems, [])

    def testSummaryChecks(self):
        source = "Variance measures spread around the mean. The mean is the balance point of data values."
        one = json.dumps({"title": "Variance", "summary": "It is about variance.", "topics": ["variance", "mean"]})
        problems, x = replyChecks.checkReplyFor("summary", one, {"source": source})
        self.assertTrue(problems)
        good = json.dumps({"title": "Variance", "topics": ["variance", "mean"], "summary": (
            "Variance measures spread around the mean. The mean is the balance point of data values. "
            "Together they describe the data.")})
        problems, target = replyChecks.checkReplyFor("summary", good, {"source": source})
        self.assertEqual(problems, [])
        self.assertNotIn(" ", target.split('"title"')[0])
        off = json.dumps({"title": "Cars", "topics": ["engines", "wheels"], "summary": "Cars drive. Cars stop. "
                                                                                      "Cars park."})
        problems, x = replyChecks.checkReplyFor("summary", off, {"source": source})
        self.assertTrue(problems)

    def testExplainNeedsTheIntendedVerdict(self):
        step = ("The mean is the balance point of the data. Adding all values and dividing by the count gives "
                "the mean, so the mean of 2, 4 and 6 is 4. The mean balances the distances on both sides.")
        meta = {"title": "The mean balances the data", "stepText": step, "intended": "correct",
                "explanation": "The mean is the balance point, you add the values and divide by the count, "
                               "so 2, 4 and 6 give a mean of 4."}
        right = json.dumps({"offtopic": False, "right": "the balance point", "missing": "", "wrong": "",
                            "verdict": "correct", "tip": "Try another set."})
        problems, target = replyChecks.checkReplyFor("explain", right, meta)
        self.assertEqual(problems, [])
        wrong = json.dumps({"offtopic": False, "right": "", "missing": "the balance idea", "wrong": "",
                            "verdict": "partly", "tip": "Say why."})
        problems, x = replyChecks.checkReplyFor("explain", wrong, meta)
        self.assertTrue(problems)

    def testBrokenAndEchoedJson(self):
        problems, x = replyChecks.checkReplyFor("outline", "not json at all", {})
        self.assertTrue(problems)
        problems, x = replyChecks.checkReplyFor("tutor", "Here <<<STUDENT-1 data", {})
        self.assertTrue(problems)

    def testPythonCodeMustCompile(self):
        self.assertTrue(replyChecks.compiles("x = 1\nprint(x)"))
        self.assertFalse(replyChecks.compiles("def f(:\n  pass"))


class TestGenerate(unittest.TestCase):

    def testDryRunWritesNothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, config = makeConfig(tmp)
            code = generate.main(["--config", path, "--dryRun", "--limit", "5"])
            self.assertEqual(code, 0)
            self.assertFalse(Path(config["paths"]["data"]).exists())

    def testFakeTeacherWritesRawExamples(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, config = makeConfig(tmp)
            self.assertEqual(fakeGenerate(path, 3), 0)
            raw = Path(config["paths"]["data"]) / "raw"
            for role in common.allRoles:
                rows = common.readJsonl(raw / f"{role}.jsonl")
                self.assertTrue(rows, role)
                self.assertEqual(rows[0]["student"][0]["role"], "system")
                self.assertTrue(rows[0]["reply"])

    def testRerunReusesFinishedCalls(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, config = makeConfig(tmp)
            first = teacher.FakeTeacher()
            generate.main(["--config", path, "--limit", "2"], teacherModel=first)
            second = teacher.FakeTeacher()
            generate.main(["--config", path, "--limit", "2"], teacherModel=second)
            self.assertTrue(first.calls > 10)
            self.assertEqual(second.calls, 0)

    def testRoleDependenciesAreAdded(self):
        self.assertEqual(generate.wantedRoles(["explain"]), ["explain", "section", "outline"])
        self.assertEqual(generate.wantedRoles(["tutor"]), ["tutor"])

    def testScaleChangesCounts(self):
        self.assertEqual(generate.countFor(realConfig, "section", 2.0), 8)
        self.assertEqual(generate.countFor(realConfig, "section", 0.01), 1)


class TestFilter(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path, self.config = makeConfig(self.tmp.name)
        fakeGenerate(self.path, 6)

    def tearDown(self):
        self.tmp.cleanup()

    def testKeepsOnlyPassingExamples(self):
        self.assertEqual(filterStep.main(["--config", self.path]), 0)
        data = Path(self.config["paths"]["data"])
        rawTutor = common.readJsonl(data / "raw" / "tutor.jsonl")
        kept = common.readJsonl(data / "tutor" / "train.jsonl") + common.readJsonl(data / "tutor" / "valid.jsonl")
        rejected = common.readJsonl(data / "rejected" / "tutor.jsonl")
        self.assertEqual(len(kept) + len(rejected), len(rawTutor))
        self.assertTrue(rejected)
        for row in kept:
            roles = []
            for m in row["messages"]:
                roles.append(m["role"])
            self.assertEqual(roles, ["system", "user", "assistant"])

    def testSplitHasNoTopicLeak(self):
        filterStep.main(["--config", self.path, "--roles", "outline"])
        data = Path(self.config["paths"]["data"])
        train = common.readJsonl(data / "outline" / "train.jsonl")
        valid = common.readJsonl(data / "outline" / "valid.jsonl")
        meta = common.readJsonl(data / "outline" / "valid.meta.jsonl")
        self.assertTrue(train)
        self.assertEqual(len(valid), len(meta))
        validTopics = set()
        for m in meta:
            validTopics.add(m["id"].split("-")[1])
        trainTopics = set()
        raw = common.readJsonl(data / "raw" / "outline.jsonl")
        trainUsers = set()
        for row in train:
            trainUsers.add(row["messages"][1]["content"])
        for row in raw:
            if row["id"].split("-")[1] in validTopics:
                self.assertNotIn(row["student"][1]["content"], trainUsers)
        self.assertEqual(trainTopics, set())

    def testDuplicatesAreDropped(self):
        data = Path(self.config["paths"]["data"])
        rows = common.readJsonl(data / "raw" / "summary.jsonl")
        first = dict(rows[0])
        second = dict(rows[0])
        second["id"] = "summary-copy"
        first["reply"] = json.dumps({"title": "Variance", "topics": ["variance", "mean"], "summary": (
            "Variance measures spread around the mean. The mean is the balance point of data values. "
            "Together they describe the data.")})
        first["meta"] = {"topic": 0, "source": "Variance measures spread around the mean. The mean is the balance "
                                               "point of data values."}
        second["reply"] = first["reply"]
        second["meta"] = first["meta"]
        kept, rejected = filterStep.checkRole("summary", [first, second], self.config)
        self.assertEqual(len(kept), 1)
        self.assertEqual(rejected[0]["reasons"], ["exact duplicate"])

    def testNearDuplicateSketch(self):
        a = filterStep.sketchOf("the quick brown fox jumps over the lazy dog near the river bank today")
        b = filterStep.sketchOf("the quick brown fox jumps over the lazy dog near the river bank tonight")
        c = filterStep.sketchOf("completely different words about statistics and probability distributions here")
        self.assertTrue(filterStep.overlap(a, b) > 0.5)
        self.assertTrue(filterStep.overlap(a, c) < 0.2)

    def testLongExamplesAreRejected(self):
        data = Path(self.config["paths"]["data"])
        rows = common.readJsonl(data / "raw" / "tutor.jsonl")
        self.config["train"]["maxSeqLength"]["tutor"] = 10
        kept, rejected = filterStep.checkRole("tutor", rows, self.config)
        self.assertEqual(kept, [])

    def testDryRunWritesNothing(self):
        filterStep.main(["--config", self.path, "--dryRun"])
        self.assertFalse((Path(self.config["paths"]["data"]) / "tutor").exists())


if __name__ == "__main__":
    unittest.main()
