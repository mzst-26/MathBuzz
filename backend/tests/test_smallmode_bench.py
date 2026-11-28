#smallmode and the section bench against a fake ollama server on localhost, no model and no download
import asyncio
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from http.server import HTTPServer
from pathlib import Path

root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(root / "bench"))

import sectionBench
import smallrun

from learnanything.ai.fake.provider import loadRegistry
from learnanything.ai.fake.smallmode import responders
from learnanything.ai.providers import OllamaProvider
from learnanything.ai.router import Router
from learnanything.ai.smallmode import SmallStats

calls = []


#a fake ollama that answers a schema by the responders of the fake provider
class FakeOllama(BaseHTTPRequestHandler):

    #rule 0: the http server calls log_message to print each request
    def log_message(self, *args):
        return

    def send(self, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    #rule 0: the http server names its handlers do_GET and do_POST
    def do_GET(self):
        if self.path == "/api/tags":
            self.send({"models": [{"name": "tiny:0.5b", "capabilities": ["completion"], "size": 400000000},
                                  {"name": "big:7b", "capabilities": ["completion"], "size": 4700000000}]})
            return
        self.send({"models": [{"name": "tiny:0.5b", "size": 500000000}, {"name": "big:7b", "size": 5000000000}]})

    #rule 0: see do_GET
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))
        schema = body.get("format") or {}
        title = schema.get("title", "")
        calls.append((body["model"], title))
        users = []
        for m in body["messages"]:
            if m["role"] == "user":
                users.append(m["content"])
        request = {"title": title, "user": "\n".join(users), "system": "", "schema": schema, "provider": None}
        found = responders.get(title) or loadRegistry().get(title)
        self.send({"message": {"content": json.dumps(found(request))}, "done": True})


class TestSmallmodeHttp(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeOllama)
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def testDraftThroughTheOllamaProvider(self):
        del calls[:]
        task = sectionBench.loadSectionTasks(None, ["mean-balance"])[0]
        stats = SmallStats()

        async def go():
            provider = OllamaProvider(self.url)
            router = Router(provider, {})
            draft = await sectionBench.smallDraft(router, "tiny:0.5b", "big:7b", task, stats)
            await provider.aclose()
            return draft

        draft = asyncio.run(go())
        self.assertGreaterEqual(len(draft["steps"]), 2)
        models = set()
        titles = []
        for m, title in calls:
            models.add(m)
            titles.append(title)
        self.assertEqual(models, {"tiny:0.5b"})
        self.assertIn("SmallPick", titles)
        results = sectionBench.scoreDraft(task, draft)
        #the fake model knows nothing of the topic, so only the structural checks must pass
        failed = []
        for r in results:
            if not r["pass"] and not r["name"].startswith("fact") and r["name"] != "check key plausible":
                failed.append(r["name"])
        self.assertEqual(failed, [])

    def testBenchRunsBothModes(self):
        tasks = sectionBench.loadSectionTasks(None, ["mean-balance"])
        rows = sectionBench.runAll(self.url, ["tiny:0.5b"], ["big:7b"], "big:7b", tasks)
        self.assertEqual(len(rows), 2)
        small = rows[0]
        self.assertEqual(small["mode"], "small")
        self.assertEqual(small["error"], "")
        self.assertGreater(small["modelCalls"], 5)
        self.assertGreater(small["memoryGb"], 0)
        normal = rows[1]
        self.assertEqual(normal["mode"], "normal")
        self.assertEqual(normal["modelCalls"], 1)

    def testCliWritesTheReport(self):
        out = tempfile.mkdtemp(prefix="la-small-")
        code = smallrun.main(["--tiny", "tiny:0.5b,missing:1b", "--normal", "big:7b", "--url", self.url,
                              "--tasks", "mean-balance", "--out", out])
        self.assertEqual(code, 0)
        files = []
        for p in sorted(Path(out).iterdir()):
            files.append(p.name)
        self.assertEqual(len(files), 2)
        text = (Path(out) / files[1]).read_text()
        self.assertIn("| small | tiny:0.5b |", text)
        self.assertIn("| normal | big:7b |", text)
        self.assertNotIn("missing:1b", text)


if __name__ == "__main__":
    unittest.main()
