#tests for the ffmpeg integration with a fake ffmpeg that records its arguments and writes the output file
import unittest

from toolfixtures_more import ToolCase
from toolfixtures_more import pythonCommand
from toolfixtures_more import tinyPng

fakeFfmpeg = '''
import json
import os
import sys
if "-version" in sys.argv:
    print("ffmpeg version 9.0.2 Copyright")
    sys.exit(0)
args = sys.argv[1:]
if args[args.index("-protocol_whitelist") + 1] != "file":
    sys.exit(2)
out = args[-1]
if "-i" in args:
    first = args[args.index("-i") + 1]
    if not os.path.exists(first % 1 if "%04d" in first else first):
        sys.stderr.write("error: no input " + first + "\\n")
        sys.exit(1)
open(out, "wb").write(b"fake")
open(out + ".args", "w").write(json.dumps(args))
'''


class TestFfmpeg(ToolCase):

    def makeBins(self, binDir):
        pythonCommand(binDir, "ffmpeg", fakeFfmpeg)

    async def testVersionAndEveryTemplate(self):
        self.assertEqual(self.registry.status("ffmpeg")["version"], "9.0.2")
        self.putUpload("f1.png", tinyPng())
        self.putUpload("f2.png", tinyPng())
        for name in ("lecture.mp4", "rec.m4a", "anim.mp4"):
            self.putUpload(name, b"media")
        for card in self.registry.templatesFor("ffmpeg", "process"):
            with self.subTest(template=card["id"]):
                job = await self.call("ffmpeg", "process", card["id"], card["example"])
                self.assertEqual(job["status"], "done", job.get("error"))

    async def argsOf(self, templateId, params):
        job = await self.call("ffmpeg", "process", templateId, params)
        self.assertEqual(job["status"], "done", job.get("error"))
        return job

    async def testFramesAreOrderedAndNarrationIsAdded(self):
        self.putUpload("f1.png", tinyPng(8, 8, (1, 2, 3)))
        self.putUpload("f2.png", tinyPng(8, 8, (9, 9, 9)))
        self.putUpload("voice.wav", b"RIFF")
        params = {"frames": [{"upload": "f2.png"}, {"upload": "f1.png"}], "fps": 24, "audio": {"upload": "voice.wav"}}
        module = self.registry.runModule("ffmpeg")
        folder = self.folder / "w"
        (folder / "out").mkdir(parents=True)
        argv = module.buildCommand({"template": "framesToMp4"}, params, str(folder))
        self.assertIn("file", argv)
        self.assertEqual(argv[argv.index("-framerate") + 1], "24")
        self.assertIn("-shortest", argv)
        first = (folder / "frames" / "f_0001.png").read_bytes()
        self.assertEqual(first, tinyPng(8, 8, (9, 9, 9)))

    async def testNothingExceptFilesIsAccepted(self):
        for bad in ({"upload": "http://x/y.mp4"}, {"upload": "../x.mp4"}, {"upload": "missing.mp4"}):
            with self.subTest(ref=bad):
                job = await self.call("ffmpeg", "process", "toWav16k", {"input": bad})
                self.assertEqual(job["httpStatus"], 422)

    async def testMixedFrameKindsAreRefused(self):
        self.putUpload("a.png", tinyPng())
        self.putUpload("b.jpg", tinyPng())
        params = {"frames": [{"upload": "a.png"}, {"upload": "b.jpg"}]}
        job = await self.call("ffmpeg", "process", "framesToMp4", params)
        self.assertEqual(job["httpStatus"], 422)

    async def testWavSettingsForWhisper(self):
        self.putUpload("rec.m4a", b"media")
        module = self.registry.runModule("ffmpeg")
        folder = self.folder / "w2"
        (folder / "out").mkdir(parents=True)
        argv = module.buildCommand({"template": "toWav16k"}, {"input": {"upload": "rec.m4a"}}, str(folder))
        self.assertEqual(argv[argv.index("-ar") + 1], "16000")
        self.assertEqual(argv[argv.index("-ac") + 1], "1")


if __name__ == "__main__":
    unittest.main()
