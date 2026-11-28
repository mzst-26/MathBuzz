#tests for the libreoffice integration, a fake soffice for the arguments and a real one when it runs here
import shutil
import unittest

from toolfixtures_more import ToolCase
from toolfixtures_more import linkProgram
from toolfixtures_more import pythonCommand

fakeSoffice = '''
import os
import sys
if "--version" in sys.argv:
    print("LibreOffice 26.8.3.2 abc")
    sys.exit(0)
args = sys.argv[1:]
for flag in ("--headless", "--convert-to", "--outdir"):
    if flag not in args:
        sys.exit(2)
if not any(a.startswith("-env:UserInstallation=file://") for a in args):
    sys.exit(2)
target = args[args.index("--convert-to") + 1]
out = args[args.index("--outdir") + 1]
source = args[-1]
stem = os.path.splitext(os.path.basename(source))[0]
extension = target.split(":")[0]
open(os.path.join(out, stem + "." + extension), "w").write("converted to " + target)
'''


class TestLibreOfficeFake(ToolCase):

    def makeBins(self, binDir):
        pythonCommand(binDir, "soffice", fakeSoffice)

    async def testEveryTemplateConverts(self):
        self.putUpload("slides.pptx", b"pk fake")
        expected = {"toPdf": "document.pdf", "toDocx": "document.docx", "toText": "document.txt"}
        for card in self.registry.templatesFor("libreoffice", "convert"):
            with self.subTest(template=card["id"]):
                job = await self.call("libreoffice", "convert", card["id"], card["example"])
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertEqual(self.fileNames(job), [expected[card["id"]]])
        self.assertEqual(len(self.sandbox.calls), 3)

    async def testTextComesBackInTheResult(self):
        self.putUpload("notes.docx", b"pk fake")
        job = await self.call("libreoffice", "convert", "toText", {"document": {"upload": "notes.docx"}})
        self.assertIn("converted to txt", job["artifact"]["result"]["text"])

    async def testUnknownKindOrFileIsRefused(self):
        job = await self.call("libreoffice", "convert", "toPdf", {"document": {"upload": "nothing.pptx"}})
        self.assertEqual(job["httpStatus"], 422)
        self.putUpload("image.png", b"png")
        job = await self.call("libreoffice", "convert", "toPdf", {"document": {"upload": "image.png"}})
        self.assertEqual(job["httpStatus"], 422)

    async def testNeedsTheSandboxHook(self):
        self.runner.holder.sandbox.wrapCommand = None
        self.putUpload("slides.pptx", b"pk fake")
        job = await self.call("libreoffice", "convert", "toPdf", self.example("libreoffice", "toPdf"))
        self.assertEqual(job["httpStatus"], 409)


if __name__ == "__main__":
    unittest.main()
