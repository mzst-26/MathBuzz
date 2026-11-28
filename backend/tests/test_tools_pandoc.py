#tests for the pandoc integration with the real pandoc from pypandoc and a typst command made from the typst package
import unittest
import zipfile

from toolfixtures_more import ToolCase
from toolfixtures_more import hasModule
from toolfixtures_more import linkRealPandoc
from toolfixtures_more import pythonCommand
from toolfixtures_more import typstShim

ready = hasModule("pypandoc")


@unittest.skipUnless(ready, "pypandoc is not installed")
class TestPandoc(ToolCase):

    def makeBins(self, binDir):
        linkRealPandoc(binDir)
        if hasModule("typst"):
            pythonCommand(binDir, "typst", typstShim)

    async def testEveryTemplateAsDocx(self):
        for card in self.registry.templatesFor("pandoc", "export"):
            with self.subTest(template=card["id"]):
                params = self.example("pandoc", card["id"])
                params["format"] = "docx"
                job = await self.call("pandoc", "export", card["id"], params)
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertEqual(self.fileNames(job), ["document.docx"])
                path = self.artifactFile(job, "document.docx")
                with zipfile.ZipFile(path) as z:
                    self.assertIn("word/document.xml", z.namelist())

    async def testMarkdownAndHtmlOutput(self):
        params = self.example("pandoc", "handout")
        params["format"] = "md"
        job = await self.call("pandoc", "export", "handout", params)
        text = self.artifactFile(job, "document.md").read_text()
        self.assertIn("Organelles", text)
        params["format"] = "html"
        job = await self.call("pandoc", "export", "handout", params)
        self.assertIn("<h2", self.artifactFile(job, "document.html").read_text())

    async def testTextCannotBecomeMarkupOrFiles(self):
        params = self.example("pandoc", "handout")
        params["format"] = "html"
        params["sections"][0]["text"] = "<script>alert(1)</script> [x](http://evil) ![i](/etc/passwd) `code`"
        job = await self.call("pandoc", "export", "handout", params)
        self.assertEqual(job["status"], "done", job.get("error"))
        html = self.artifactFile(job, "document.html").read_text()
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("<a href", html)
        self.assertNotIn("<img", html)
        self.assertNotIn("<code>", html)

    async def testUnsafeFormulaIsRefused(self):
        params = self.example("pandoc", "handout")
        params["sections"][0]["formulas"] = ["\\input{/etc/passwd}"]
        job = await self.call("pandoc", "export", "handout", params)
        self.assertEqual(job["httpStatus"], 422)

    async def testSandboxFlagIsUsed(self):
        module = self.registry.runModule("pandoc")
        call = {"template": "handout", "commands": {}}
        folder = self.folder / "w"
        (folder / "out").mkdir(parents=True)
        argv = module.buildCommand(call, self.example("pandoc", "handout"), str(folder))
        self.assertIn("--sandbox", argv)
        self.assertNotIn("--filter", argv)

    @unittest.skipUnless(hasModule("typst"), "typst package is not installed")
    async def testPdfThroughTypst(self):
        for templateId in ("revisionSheet", "examPaper"):
            with self.subTest(template=templateId):
                params = self.example("pandoc", templateId)
                params["format"] = "pdf"
                job = await self.call("pandoc", "export", templateId, params)
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertTrue(self.artifactFile(job, "document.pdf").read_bytes().startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
