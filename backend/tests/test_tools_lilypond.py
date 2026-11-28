#tests for the lilypond integration with a fake lilypond command that reads the score the run file wrote
import unittest

from toolfixtures_more import ToolCase
from toolfixtures_more import pythonCommand

fakeLilypond = '''
import os
import sys
if "--version" in sys.argv:
    print("GNU LilyPond 2.26.0")
    sys.exit(0)
for flag in ("--svg", "-dno-point-and-click"):
    if flag not in sys.argv:
        sys.stderr.write("error: missing " + flag + "\\n")
        sys.exit(1)
out = sys.argv[sys.argv.index("-o") + 1]
text = open(sys.argv[-1]).read()
if "\\\\version" not in text:
    sys.stderr.write("error: no version\\n")
    sys.exit(1)
open(out + ".svg", "w").write("<svg><!-- " + str(len(text)) + " --></svg>")
open(out + ".midi", "wb").write(b"MThd fake")
'''


class TestLilypond(ToolCase):

    def makeBins(self, binDir):
        pythonCommand(binDir, "lilypond", fakeLilypond)

    async def testEveryTemplateGivesSvgMidiAndSource(self):
        for card in self.registry.templatesFor("lilypond", "engrave"):
            with self.subTest(template=card["id"]):
                job = await self.call("lilypond", "engrave", card["id"], card["example"])
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertEqual(self.fileNames(job), ["score.svg", "score.mid", "score.ly"])
        self.assertGreaterEqual(len(self.sandbox.calls), 5)

    async def source(self, templateId, params):
        job = await self.call("lilypond", "engrave", templateId, params)
        self.assertEqual(job["status"], "done", job.get("error"))
        return self.artifactFile(job, "score.ly").read_text()

    async def testScaleIsTransposedWithItsKey(self):
        text = await self.source("scale", self.example("lilypond", "scale"))
        self.assertIn("\\transpose c d", text)
        self.assertIn("\\key c \\major", text)
        self.assertIn("c4 d4 e4 f4 g4 a4 b4 c4", text)

    async def testChordsAndCadences(self):
        text = await self.source("chordProgression", self.example("lilypond", "chordProgression"))
        self.assertIn("<g b d' f'>1", text)
        text = await self.source("cadences", {"cadence": "plagal"})
        self.assertIn("<f a c'>2 <c e g>2", text)

    async def testSchemeAndCodeAreRefused(self):
        params = self.example("lilypond", "melodyFromNotes")
        for bad in ("#(system \"ls\")", "c'4 $x", "\\include \"x\"", "c'4}"):
            with self.subTest(note=bad):
                params["notes"] = [bad]
                job = await self.call("lilypond", "engrave", "melodyFromNotes", params)
                self.assertEqual(job["httpStatus"], 422)
        params["notes"] = ["c'4"]
        params["title"] = "a #b"
        job = await self.call("lilypond", "engrave", "melodyFromNotes", params)
        self.assertEqual(job["httpStatus"], 422)

    async def testNoteTokensMustBeReal(self):
        params = self.example("lilypond", "melodyFromNotes")
        for bad in ("C4", "c'", "h4", "cis'''''4", "c4x"):
            with self.subTest(note=bad):
                params["notes"] = [bad]
                job = await self.call("lilypond", "engrave", "melodyFromNotes", params)
                self.assertEqual(job["httpStatus"], 422)

    async def testRhythmMustFillTheBars(self):
        params = self.example("lilypond", "rhythmPattern")
        params["durations"] = ["4", "4"]
        job = await self.call("lilypond", "engrave", "rhythmPattern", params)
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("beats", job["error"])
        params = {"time": "6/8", "bars": 1, "durations": ["4.", "4."]}
        text = await self.source("rhythmPattern", params)
        self.assertIn("c'4. c'4. |", text)

    async def testNeedsTheSandbox(self):
        self.runner.holder.sandbox = None
        job = await self.call("lilypond", "engrave", "scale", self.example("lilypond", "scale"))
        self.assertEqual(job["httpStatus"], 409)


if __name__ == "__main__":
    unittest.main()
