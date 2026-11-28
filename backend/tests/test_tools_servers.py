#tests for kiwix and languagetool with fake local servers that the run helpers start, ask and stop
import json
import unittest

from toolfixtures_more import ToolCase
from toolfixtures_more import pythonCommand

fakeKiwix = '''
import http.server
import sys
if "--version" in sys.argv:
    print("kiwix-serve 3.5.0")
    sys.exit(0)
port = 0
for arg in sys.argv:
    if arg.startswith("--port="):
        port = int(arg.split("=")[1])
    if arg.startswith("--address=") and arg != "--address=127.0.0.1":
        sys.exit(3)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = "ok"
        if self.path.startswith("/search"):
            body = ("<rss><channel><item><title>Mitochondrion</title><link>/content/wiki/A/Mitochondrion</link>"
                    "<description>An &lt;b&gt;organelle&lt;/b&gt; that makes ATP</description></item></channel></rss>")
        if self.path.startswith("/content/"):
            body = ("<html><head><title>Mitochondrion</title></head><body><script>bad()</script>"
                    "<p>The mitochondrion makes ATP.</p><p>It has two membranes.</p></body></html>")
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


http.server.HTTPServer(("127.0.0.1", port), Handler).serve_forever()
'''

fakeLanguageTool = '''
import http.server
import json
import sys
import urllib.parse
if "--version" in sys.argv:
    print("LanguageTool 6.8")
    sys.exit(0)
port = int(sys.argv[sys.argv.index("--port") + 1])


class Handler(http.server.BaseHTTPRequestHandler):
    def reply(self, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply([{"name": "English"}])

    def do_POST(self):
        size = int(self.headers["Content-Length"])
        form = urllib.parse.parse_qs(self.rfile.read(size).decode("utf-8"))
        text = form["text"][0]
        matches = []
        if "This are" in text:
            matches.append({"message": "Use is", "offset": 5, "length": 3, "context": {"text": text},
                            "replacements": [{"value": "is"}],
                            "rule": {"id": "AGREEMENT", "category": {"id": "GRAMMAR"}}})
        if "cheker" in text:
            matches.append({"message": "Spelling", "offset": 20, "length": 6, "context": {"text": text},
                            "replacements": [{"value": "checker"}],
                            "rule": {"id": "MORFOLOGIK", "category": {"id": "TYPOS"}}})
        disabled = form.get("disabledCategories", [""])[0].split(",")
        kept = []
        for m in matches:
            if m["rule"]["category"]["id"] not in disabled:
                kept.append(m)
        matches = kept
        self.reply({"language": {"name": form["language"][0] + " " + form["level"][0]}, "matches": matches})

    def log_message(self, *args):
        pass


http.server.HTTPServer(("127.0.0.1", port), Handler).serve_forever()
'''


class TestKiwix(ToolCase):

    def makeBins(self, binDir):
        pythonCommand(binDir, "kiwix-serve", fakeKiwix)

    async def asyncSetUp(self):
        await super().asyncSetUp()
        (self.dataDir / "zim").mkdir()
        (self.dataDir / "zim" / "wiki.zim").write_bytes(b"zim")

    async def testSearchAndRead(self):
        job = await self.call("kiwix", "search", "searchArticles", {"zim": "wiki.zim", "query": "mitochondrion"})
        self.assertEqual(job["status"], "done", job.get("error"))
        first = job["artifact"]["result"]["results"][0]
        self.assertEqual(first["title"], "Mitochondrion")
        self.assertEqual(first["snippet"], "An organelle that makes ATP")
        job = await self.call("kiwix", "read", "readArticle", {"zim": "wiki.zim", "path": "A/Mitochondrion"})
        self.assertEqual(job["status"], "done", job.get("error"))
        result = job["artifact"]["result"]
        self.assertEqual(result["title"], "Mitochondrion")
        self.assertIn("makes ATP", result["text"])
        self.assertNotIn("bad()", result["text"])

    async def testMissingZimAndOddPathsAreRefused(self):
        job = await self.call("kiwix", "search", "searchArticles", {"zim": "none.zim", "query": "x"})
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("zim folder", job["error"])
        for bad in ("../../etc/passwd", "A/../B", "http://x/y", "A b"):
            with self.subTest(path=bad):
                job = await self.call("kiwix", "read", "readArticle", {"zim": "wiki.zim", "path": bad})
                self.assertEqual(job["httpStatus"], 422)
        job = await self.call("kiwix", "search", "searchArticles", {"zim": "../wiki.zim", "query": "x"})
        self.assertEqual(job["httpStatus"], 422)

    async def testServerListensOnLoopbackOnly(self):
        module = self.registry.runModule("kiwix")
        call = {"template": "searchArticles", "commands": {"kiwix-serve": "/x/kiwix-serve"}}
        argv = module.buildCommand(call, {"zim": "wiki.zim", "query": "q", "count": 3}, "/w")
        self.assertNotIn("0.0.0.0", " ".join(argv))


class TestLanguageTool(ToolCase):

    def makeBins(self, binDir):
        pythonCommand(binDir, "languagetool-server", fakeLanguageTool)

    async def testIssuesAreGroupedByCategory(self):
        job = await self.call("languagetool", "check", "checkText", self.example("languagetool", "checkText"))
        self.assertEqual(job["status"], "done", job.get("error"))
        result = job["artifact"]["result"]
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["byCategory"], {"GRAMMAR": 1, "TYPOS": 1})
        self.assertEqual(result["issues"][1]["replacements"], ["checker"])
        self.assertEqual(result["language"], "en-GB default")

    async def testEssayUsesThePickyLevelAndCanIgnoreCategories(self):
        params = {"text": "This are a test of the cheker.", "language": "en-US", "ignore": ["TYPOS"]}
        job = await self.call("languagetool", "check", "checkEssay", params)
        result = job["artifact"]["result"]
        self.assertEqual(result["language"], "en-US picky")
        self.assertEqual(result["byCategory"], {"GRAMMAR": 1})

    async def testTextIsNeverOnTheCommandLine(self):
        module = self.registry.runModule("languagetool")
        folder = self.folder / "w"
        (folder / "out").mkdir(parents=True)
        call = {"template": "checkText", "commands": {"languagetool-server": "/x/lt"}}
        argv = module.buildCommand(call, {"text": "secret text; rm -rf", "language": "en-GB"}, str(folder))
        self.assertNotIn("secret", " ".join(argv))
        self.assertEqual((folder / "text.txt").read_text(), "secret text; rm -rf")

    async def testLanguageIsAnEnum(self):
        params = {"text": "hello", "language": "en-GB --x"}
        job = await self.call("languagetool", "check", "checkText", params)
        self.assertEqual(job["httpStatus"], 422)


if __name__ == "__main__":
    unittest.main()
