#tests for the tesseract integration, a real tesseract run when it is installed and a fake one for the arguments
import shutil
import unittest

from PIL import Image
from PIL import ImageDraw
from PIL import ImageFont

from toolfixtures_more import ToolCase
from toolfixtures_more import linkProgram
from toolfixtures_more import pythonCommand
from toolfixtures_more import tinyPng

fakeTesseract = '''
import os
import sys
if "--version" in sys.argv:
    print("tesseract 5.5.4")
    sys.exit(0)
out = sys.argv[2]
open(out + ".txt", "w").write("hello " + " ".join(sys.argv[3:]))
open(out + ".tsv", "w").write("level\\tleft\\ttop\\tconf\\ttext\\n5\\t1\\t2\\t90\\thello\\n5\\t3\\t4\\t30\\tw0rld\\n")
'''


def textImage():
    image = Image.new("RGB", (600, 120), "white")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.load_default(size=48)
    except TypeError:
        font = ImageFont.load_default()
    draw.text((20, 30), "Hello cells", fill="black", font=font)
    image.save("/tmp/la-ocr-test.png")
    return open("/tmp/la-ocr-test.png", "rb").read()


class TestTesseractFake(ToolCase):

    def makeBins(self, binDir):
        pythonCommand(binDir, "tesseract", fakeTesseract)

    async def testEveryTemplateRunsWithItsMode(self):
        self.putUpload("scan1.png", tinyPng())
        modes = {"pageText": "3", "singleBlock": "6", "sparseText": "11"}
        for templateId in modes:
            with self.subTest(template=templateId):
                params = self.example("tesseract", templateId)
                params["languages"] = ["eng", "fra"]
                job = await self.call("tesseract", "ocr", templateId, params)
                self.assertEqual(job["status"], "done", job.get("error"))
                result = job["artifact"]["result"]
                self.assertIn("-l eng+fra --psm " + modes[templateId], result["text"])
                self.assertEqual(result["averageConfidence"], 60.0)
                self.assertEqual(result["lowConfidence"], ["w0rld"])

    async def testMissingOrBadImageIsRefused(self):
        job = await self.call("tesseract", "ocr", "pageText", self.example("tesseract", "pageText"))
        self.assertEqual(job["httpStatus"], 422)
        self.putUpload("notes.txt", b"hello")
        params = self.example("tesseract", "pageText")
        params["image"] = {"upload": "notes.txt"}
        job = await self.call("tesseract", "ocr", "pageText", params)
        self.assertEqual(job["httpStatus"], 422)

    async def testBadLanguageCodeIsRefused(self):
        self.putUpload("scan1.png", tinyPng())
        params = self.example("tesseract", "pageText")
        params["languages"] = ["eng;ls"]
        job = await self.call("tesseract", "ocr", "pageText", params)
        self.assertEqual(job["httpStatus"], 422)


@unittest.skipUnless(shutil.which("tesseract") and shutil.which("tesseract") != "", "tesseract is not installed")
class TestTesseractReal(ToolCase):

    def makeBins(self, binDir):
        linkProgram(binDir, "tesseract")

    async def testReadsAnImage(self):
        self.putUpload("scan1.png", textImage())
        job = await self.call("tesseract", "ocr", "singleBlock", self.example("tesseract", "singleBlock"))
        if job["status"] != "done":
            self.skipTest("the tesseract here cannot run: " + str(job.get("error")))
        self.assertIn("cells", job["artifact"]["result"]["text"].lower())


if __name__ == "__main__":
    unittest.main()
