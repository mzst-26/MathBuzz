#tests for the typst integration with a typst command made from the typst python package
import unittest

from toolfixtures_more import ToolCase
from toolfixtures_more import hasModule
from toolfixtures_more import pythonCommand
from toolfixtures_more import typstShim


@unittest.skipUnless(hasModule("typst"), "the typst package is not installed")
class TestTypst(ToolCase):

    def makeBins(self, binDir):
        pythonCommand(binDir, "typst", typstShim)

    async def testDetectedVersion(self):
        self.assertEqual(self.registry.status("typst")["version"], "0.15.2")

    async def testEveryTemplateMakesAPdf(self):
        for card in self.registry.templatesFor("typst", "render"):
            with self.subTest(template=card["id"]):
                job = await self.call("typst", "render", card["id"], card["example"])
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertTrue(self.artifactFile(job, "document.pdf").read_bytes().startswith(b"%PDF"))

    async def testCodeInAFormulaIsRefused(self):
        params = self.example("typst", "formulaCard")
        for bad in ('#read("/etc/passwd")', 'x "y"', "a \\ b"):
            with self.subTest(formula=bad):
                params["formula"] = bad
                job = await self.call("typst", "render", "formulaCard", params)
                self.assertEqual(job["httpStatus"], 422)

    async def testTextIsDataNotMarkup(self):
        params = self.example("typst", "examCover")
        params["title"] = '#read("/etc/passwd") *x* $y$'
        job = await self.call("typst", "render", "examCover", params)
        self.assertEqual(job["status"], "done", job.get("error"))

    async def testGridRowsMustFitTheColumns(self):
        params = self.example("typst", "conceptGrid")
        params["rows"][0]["cells"] = ["one"]
        job = await self.call("typst", "render", "conceptGrid", params)
        self.assertEqual(job["httpStatus"], 422)

    async def testCompileIsRootedInTheWorkFolder(self):
        module = self.registry.runModule("typst")
        templateFile = str(self.registry.folder("typst") / "templates" / "examCover.typ")
        call = {"template": "examCover", "templateFile": templateFile}
        folder = self.folder / "w"
        folder.mkdir()
        argv = module.buildCommand(call, {}, str(folder))
        self.assertEqual(argv[argv.index("--root") + 1], str(folder))


if __name__ == "__main__":
    unittest.main()
