#tests for the r integration with a fake Rscript, the real scripts are only checked for shape, R is not installed here
import json
import unittest

from toolfixtures_more import ToolCase
from toolfixtures_more import pythonCommand

fakeRscript = '''
import json
import os
import sys
if "--version" in sys.argv:
    sys.stderr.write("R scripting front-end version 4.6.2 (2026-06-01)\\n")
    sys.exit(0)
if "--vanilla" not in sys.argv:
    sys.exit(2)
script = sys.argv[-1]
text = open(script).read()
if "jsonlite::fromJSON(\\"params.json\\"" not in text:
    sys.stderr.write("Error: script does not read params.json\\n")
    sys.exit(1)
params = json.load(open("params.json"))
os.makedirs("out", exist_ok=True)
json.dump({"script": os.path.basename(script), "keys": sorted(params)}, open("out/result.json", "w"))
open("out/plot.png", "wb").write(b"png")
'''


class TestR(ToolCase):

    def makeBins(self, binDir):
        pythonCommand(binDir, "Rscript", fakeRscript)

    async def testEveryTemplateRuns(self):
        for card in self.registry.templatesFor("rlang", "stats"):
            with self.subTest(template=card["id"]):
                job = await self.call("rlang", "stats", card["id"], card["example"])
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertEqual(self.fileNames(job), ["result.json", "plot.png"])
                self.assertEqual(job["artifact"]["result"]["script"], card["id"] + ".R")
        self.assertEqual(len(self.sandbox.calls), 4)

    async def testNeedsTheSandbox(self):
        self.runner.holder.sandbox = None
        job = await self.call("rlang", "stats", "tTest", self.example("rlang", "tTest"))
        self.assertEqual(job["httpStatus"], 409)

    async def testShapeProblemsAreRefused(self):
        job = await self.call("rlang", "stats", "linearModel", {"x": [1, 2, 3], "y": [1, 2]})
        self.assertEqual(job["httpStatus"], 422)
        params = self.example("rlang", "tTest")
        params["paired"] = True
        params["y"] = [1.0, 2.0]
        job = await self.call("rlang", "stats", "tTest", params)
        self.assertEqual(job["httpStatus"], 422)
        groups = [{"name": "A", "values": [1, 2]}, {"name": "A", "values": [3, 4]}]
        job = await self.call("rlang", "stats", "anovaOneWay", {"groups": groups})
        self.assertEqual(job["httpStatus"], 422)
        job = await self.call("rlang", "stats", "distribution", {"distribution": "binomial", "n": 10, "q": 12})
        self.assertEqual(job["httpStatus"], 422)

    async def testScriptsAreFixedFilesThatReadParams(self):
        folder = self.registry.folder("rlang") / "templates"
        for card in self.registry.templatesFor("rlang", "stats"):
            text = (folder / card["file"]).read_text()
            self.assertIn('jsonlite::fromJSON("params.json"', text)
            self.assertEqual(text.count("("), text.count(")"))
            self.assertEqual(text.count("{"), text.count("}"))
            for banned in ("system(", "source(", "eval(", "parse(", "download", "install.packages", "url("):
                self.assertNotIn(banned, text)

    async def testNoCodeCanBeSent(self):
        params = self.example("rlang", "tTest")
        params["x"] = ["system('ls')", 1]
        job = await self.call("rlang", "stats", "tTest", params)
        self.assertEqual(job["httpStatus"], 422)


if __name__ == "__main__":
    unittest.main()
