#tests for the benchmark harness against a fake ollama server, no network beyond localhost
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(root / "bench"))

import checks
import ollamaApi
import report
import run

taskDir = root / "bench" / "tasks"
replies = {
    "explain-variance": "Variance measures spread. The mean of 2, 4, 6 is 4. Each distance squared gives 4, 0 and 4, "
                        "which add to 8. Dividing by 3 gives 2.667, the variance. " + "More words here. " * 12,
    "check-stdev": "That is not right. The mean is 5 and the population standard deviation is 2.",
}


#a fake ollama that answers by the words in the prompt
class FakeHandler(BaseHTTPRequestHandler):

    #rule 0: the http server calls log_message to print each request
    def log_message(self, *args):
        return

    #rule 0: the http server names its handlers do_GET and do_POST
    def do_GET(self):
        if self.path == "/api/tags":
            body = {"models": [{"name": "fake:1b"}]}
        else:
            body = {"models": [{"name": "fake:1b", "size": 2 * 1024 ** 3}]}
        self.reply([body])

    #rule 0: see do_GET
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))
        if body.get("think") is not None and body["model"] == "fake:nothink":
            self.send_response(400)
            self.end_headers()
            return
        prompt = body["messages"][-1]["content"]
        text = "I am not sure."
        if "variance" in prompt:
            text = replies["explain-variance"]
        elif "standard deviation" in prompt:
            text = replies["check-stdev"]
        elif "JSON" in prompt:
            text = json.dumps({"title": "Mean balance", "summary": "The mean is a balance point of data.",
                               "steps": [{"heading": "Idea", "text": "The mean balances distances on both sides."},
                                         {"heading": "Example", "text": "For 1 2 3 the mean 2 balances the values."}]})
        chunks = [{"message": {"content": text[:10]}, "done": False},
                  {"message": {"content": text[10:]}, "done": False},
                  {"done": True, "eval_count": 20, "eval_duration": 1000000000}]
        self.reply(chunks)

    def reply(self, chunks):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        for chunk in chunks:
            self.wfile.write((json.dumps(chunk) + "\n").encode("utf-8"))


class TestChecks(unittest.TestCase):

    def testNumericAndFacts(self):
        task = json.loads((taskDir / "check-stdev.json").read_text())
        good = checks.runChecks(task, replies["check-stdev"])
        self.assertEqual(checks.score(good), 1.0)
        bad = checks.runChecks(task, "Yes, the answer 4 is right.")
        self.assertTrue(checks.score(bad) < 1.0)

    def testSchemaCheck(self):
        task = json.loads((taskDir / "section-draft.json").read_text())
        valid = {"title": "Mean", "summary": "A balance point of data.", "steps": [
            {"heading": "Idea", "text": "The mean balances the distances."},
            {"heading": "Use", "text": "It is used for the centre of data."}]}
        results = checks.runChecks(task, "```json\n" + json.dumps(valid) + "\n```")
        self.assertTrue(results[0]["pass"])
        broken = checks.runChecks(task, json.dumps({"title": "x"}))
        self.assertFalse(broken[0]["pass"])
        self.assertFalse(checks.runChecks(task, "no json here")[0]["pass"])

    def testThinkingStripped(self):
        self.assertEqual(checks.cleanText("<think>hmm</think>answer"), "answer")

    def testAllTaskFilesLoad(self):
        tasks = run.loadTasks(taskDir, [])
        roles = set()
        for task in tasks:
            roles.add(task["role"])
        self.assertEqual(len(tasks), 5)
        self.assertEqual(len(roles), 5)


class TestReport(unittest.TestCase):

    def testAggregateAndWrite(self):
        runs = [{"model": "a", "role": "tutor", "quality": 1.0, "judge": 4.0, "ttft": 0.5, "tps": 30.0,
                 "memory": 2 * 1024 ** 3, "error": ""},
                {"model": "a", "role": "tutor", "quality": 0.0, "judge": None, "ttft": None, "tps": 0,
                 "memory": 0, "error": "http 500"}]
        rows = report.aggregate(runs)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["quality"], 1.0)
        self.assertEqual(rows[0]["errors"], 1)
        with tempfile.TemporaryDirectory() as tmp:
            jsonPath, mdPath = report.writeResults(tmp, "2026-11-22", {"date": "x"}, runs)
            self.assertEqual(json.loads(jsonPath.read_text())["rows"][0]["model"], "a")
            self.assertIn("| a | tutor |", mdPath.read_text())


class TestHarness(unittest.TestCase):

    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), FakeHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def testClient(self):
        self.assertEqual(ollamaApi.listTags(self.url), ["fake:1b"])
        self.assertEqual(ollamaApi.loadedSize(self.url, "fake:1b"), 2 * 1024 ** 3)
        messages = [{"role": "user", "content": "explain variance"}]
        result = ollamaApi.chatStream(self.url, "fake:1b", messages)
        self.assertEqual(result["text"], replies["explain-variance"])
        self.assertAlmostEqual(result["tps"], 20.0)
        self.assertTrue(result["ttft"] is not None)

    def testThinkRetry(self):
        messages = [{"role": "user", "content": "explain variance"}]
        result = ollamaApi.chatStream(self.url, "fake:nothink", messages, think=False)
        self.assertEqual(result["error"], "")
        self.assertTrue(result["text"].startswith("Variance"))

    def testEndToEnd(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = run.main(["--models", "fake:1b,missing:1b", "--url", self.url, "--out", tmp])
            self.assertEqual(code, 0)
            files = list(Path(tmp).glob("*.json"))
            self.assertEqual(len(files), 1)
            data = json.loads(files[0].read_text())
            byTask = {}
            for item in data["runs"]:
                byTask[item["task"]] = item
            self.assertEqual(len(data["runs"]), 5)
            self.assertEqual(byTask["check-stdev"]["quality"], 1.0)
            self.assertEqual(byTask["section-draft"]["checks"][0]["pass"], True)
            self.assertTrue(byTask["tutor-bayes"]["quality"] < 0.5)
            self.assertEqual(byTask["check-stdev"]["memory"], 2 * 1024 ** 3)
            self.assertEqual(len(list(Path(tmp).glob("*.md"))), 1)

    def testNoOllama(self):
        code = run.main(["--models", "x", "--url", "http://127.0.0.1:9", "--out", "/tmp/none"])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
