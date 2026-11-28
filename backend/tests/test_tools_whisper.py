#tests for the whisper integration with fake whisper-cli and ffmpeg commands
import json
import unittest

from toolfixtures_more import ToolCase
from toolfixtures_more import pythonCommand

fakeWhisper = '''
import json
import sys
args = sys.argv[1:]
if "--help" in args:
    print("usage: whisper-cli")
    sys.exit(0)
for flag in ("-m", "-f", "-oj", "-of"):
    if flag not in args:
        sys.stderr.write("error: missing " + flag + "\\n")
        sys.exit(1)
wav = args[args.index("-f") + 1]
if not open(wav, "rb").read().startswith(b"16k"):
    sys.stderr.write("error: not 16k wav\\n")
    sys.exit(1)
language = args[args.index("-l") + 1]
words = {"en": " hello there world", "fr": " je voudrais un cafe"}[language]
data = {"result": {"language": language}, "transcription": [
    {"offsets": {"from": 0, "to": 1500}, "text": words}, {"offsets": {"from": 1500, "to": 2000}, "text": " "}]}
json.dump(data, open(args[args.index("-of") + 1] + ".json", "w"))
'''

fakeFfmpeg = '''
import sys
if "-version" in sys.argv:
    print("ffmpeg version 9.0.2")
    sys.exit(0)
open(sys.argv[-1], "wb").write(b"16k wav")
'''


class TestWhisper(ToolCase):

    def makeBins(self, binDir):
        pythonCommand(binDir, "whisper-cli", fakeWhisper)
        pythonCommand(binDir, "ffmpeg", fakeFfmpeg)

    async def asyncSetUp(self):
        await super().asyncSetUp()
        models = self.dataDir / "models" / "whisper"
        models.mkdir(parents=True)
        for name in ("base.en", "small"):
            (models / f"ggml-{name}.bin").write_bytes(b"model")
        self.putUpload("rec1.wav", b"RIFF")

    async def testShortClipGivesTextAndSegments(self):
        job = await self.call("whisper", "transcribe", "shortClip", self.example("whisper", "shortClip"))
        self.assertEqual(job["status"], "done", job.get("error"))
        result = job["artifact"]["result"]
        self.assertEqual(result["text"], "hello there world")
        self.assertEqual(result["segments"], [{"start": 0.0, "end": 1.5, "text": "hello there world"}])

    async def testSpeakingPracticeComparesWordsOnly(self):
        params = {"audio": {"upload": "rec1.wav"}, "language": "fr", "model": "small",
                  "expectedText": "Je voudrais un cafe, s'il vous plait"}
        job = await self.call("whisper", "transcribe", "speakingPractice", params)
        self.assertEqual(job["status"], "done", job.get("error"))
        match = job["artifact"]["result"]["wordMatch"]
        self.assertEqual(match["matched"], 4)
        self.assertEqual(match["missed"], ["s'il", "vous", "plait"])
        self.assertEqual(match["ratio"], 0.57)
        self.assertIn("not a pronunciation score", job["artifact"]["result"]["note"])
        for key in job["artifact"]["result"]:
            self.assertNotIn("pronunciation", key.lower())

    async def testMissingModelAndRecordingAreRefused(self):
        params = self.example("whisper", "shortClip")
        params["model"] = "medium"
        job = await self.call("whisper", "transcribe", "shortClip", params)
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("not installed", job["error"])
        job = await self.call("whisper", "transcribe", "shortClip", {"audio": {"upload": "none.wav"}})
        self.assertEqual(job["httpStatus"], 422)

    async def testLanguageIsAnEnumAndCannotCarryFlags(self):
        params = self.example("whisper", "shortClip")
        params["language"] = "en -f /etc/passwd"
        job = await self.call("whisper", "transcribe", "shortClip", params)
        self.assertEqual(job["httpStatus"], 422)


if __name__ == "__main__":
    unittest.main()
