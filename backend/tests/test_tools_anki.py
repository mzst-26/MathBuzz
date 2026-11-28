#tests for the anki integration, every template builds a real deck that is read back with sqlite and zipfile
import json
import os
import sqlite3
import tempfile
import unittest
import zipfile

from toolfixtures_more import ToolCase
from toolfixtures_more import hasModule
from toolfixtures_more import tinyPng

hasGenanki = hasModule("genanki")


#the notes of an apkg file as a list of field lists, and the media map
def readDeck(path):
    folder = tempfile.mkdtemp(prefix="la-apkg-")
    with zipfile.ZipFile(path) as z:
        z.extractall(folder)
        names = z.namelist()
    db = sqlite3.connect(os.path.join(folder, "collection.anki2"))
    rows = db.execute("select flds, tags, guid from notes").fetchall()
    cards = db.execute("select count(*) from cards").fetchone()[0]
    db.close()
    with open(os.path.join(folder, "media"), encoding="utf-8") as f:
        media = json.load(f)
    notes = []
    for row in rows:
        notes.append({"fields": row[0].split("\x1f"), "tags": row[1].strip(), "guid": row[2]})
    return {"notes": notes, "cards": cards, "media": media, "names": names}


@unittest.skipUnless(hasGenanki, "genanki is not installed")
class TestAnkiTemplates(ToolCase):

    def withMedia(self, templateId):
        params = self.example("anki", templateId)
        png = self.putArtifact("diagram.png", tinyPng())
        sound = self.putArtifact("word.wav", b"RIFF fake wav")
        if templateId == "imageOcclusionLite":
            params["image"] = png
        if templateId == "audioVocab":
            params["cards"][0]["audio"] = sound
        if templateId == "musicInterval":
            params["cards"][0]["audio"] = sound
            params["cards"][0]["notation"] = png
        return params

    async def testDetected(self):
        self.assertTrue(self.registry.installed("anki"))

    async def testEveryTemplateMakesARealDeck(self):
        for card in self.registry.templatesFor("anki", "export"):
            with self.subTest(template=card["id"]):
                params = self.withMedia(card["id"])
                job = await self.call("anki", "export", card["id"], params)
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertEqual(self.fileNames(job), ["deck.apkg", "cards.json"])
                deck = readDeck(self.artifactFile(job, "deck.apkg"))
                self.assertEqual(len(deck["notes"]), job["artifact"]["result"]["notes"])
                self.assertEqual(deck["cards"], job["artifact"]["result"]["cards"])
                self.assertGreaterEqual(len(deck["notes"]), 1)

    async def testClozeMarkersBecomeNumberedClozes(self):
        params = {"deckName": "Bio", "moduleId": "bio", "cards": [{"text": "[[A]] and [[B::hint]] and [[C]]"}]}
        job = await self.call("anki", "export", "cloze", params)
        deck = readDeck(self.artifactFile(job, "deck.apkg"))
        self.assertEqual(deck["notes"][0]["fields"][0], "{{c1::A}} and {{c2::B::hint}} and {{c3::C}}")
        self.assertEqual(deck["cards"], 3)

    async def testClozeNeedsMarkers(self):
        params = {"deckName": "Bio", "moduleId": "bio", "cards": [{"text": "no gap here"}]}
        job = await self.call("anki", "export", "cloze", params)
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("[[answer]]", job["error"])

    async def testTextIsEscapedAndGuidsAreStable(self):
        cards = [{"front": "<script>alert(1)</script> & x", "back": "a\nb"}]
        params = {"deckName": "T", "moduleId": "t1", "cards": cards}
        first = await self.call("anki", "export", "basic", params)
        deckOne = readDeck(self.artifactFile(first, "deck.apkg"))
        self.assertNotIn("<script>", deckOne["notes"][0]["fields"][0])
        self.assertIn("&lt;script&gt;", deckOne["notes"][0]["fields"][0])
        self.assertEqual(deckOne["notes"][0]["fields"][1], "a<br>b")
        params["cards"][0]["back"] = "changed back"
        second = await self.call("anki", "export", "basic", params)
        deckTwo = readDeck(self.artifactFile(second, "deck.apkg"))
        self.assertEqual(deckOne["notes"][0]["guid"], deckTwo["notes"][0]["guid"])

    async def testFormulaIsKatexBracketsAndUnsafeMacrosAreRefused(self):
        params = self.example("anki", "formula")
        job = await self.call("anki", "export", "formula", params)
        deck = readDeck(self.artifactFile(job, "deck.apkg"))
        self.assertTrue(deck["notes"][0]["fields"][1].startswith("\\("))
        self.assertTrue(deck["notes"][0]["fields"][1].endswith("\\)"))
        params["cards"][0]["formula"] = "\\input{/etc/passwd}"
        job = await self.call("anki", "export", "formula", params)
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("input", job["error"])

    async def testMediaIsStagedAndNamed(self):
        params = self.withMedia("imageOcclusionLite")
        job = await self.call("anki", "export", "imageOcclusionLite", params)
        deck = readDeck(self.artifactFile(job, "deck.apkg"))
        self.assertEqual(len(deck["media"]), 1)
        name = list(deck["media"].values())[0]
        self.assertTrue(name.startswith("la-"))
        self.assertIn(name, deck["notes"][0]["fields"][1])
        self.assertIn("left:40%", deck["notes"][0]["fields"][2])

    async def testMissingMediaIsRefused(self):
        params = self.example("anki", "audioVocab")
        job = await self.call("anki", "export", "audioVocab", params)
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("not found", job["error"])

    async def testUploadReferenceWorksAndBadOnesDoNot(self):
        params = self.withMedia("audioVocab")
        params["cards"][0]["audio"] = self.putUpload("rec1.wav", b"RIFF fake")
        job = await self.call("anki", "export", "audioVocab", params)
        self.assertEqual(job["status"], "done", job.get("error"))
        for bad in ({"upload": "../x.wav"}, {"upload": "a/b.wav"}, {"upload": ".hidden.wav"}):
            with self.subTest(ref=bad):
                params["cards"][0]["audio"] = bad
                job = await self.call("anki", "export", "audioVocab", params)
                self.assertEqual(job["httpStatus"], 422)

    async def testWrongFileKindIsRefused(self):
        params = self.withMedia("imageOcclusionLite")
        params["image"] = self.putUpload("notes.txt", b"hello")
        job = await self.call("anki", "export", "imageOcclusionLite", params)
        self.assertEqual(job["httpStatus"], 422)

    async def testRegionMustStayInThePicture(self):
        params = self.withMedia("imageOcclusionLite")
        params["regions"][0]["x"] = 95
        job = await self.call("anki", "export", "imageOcclusionLite", params)
        self.assertEqual(job["httpStatus"], 422)

    async def testRepeatedQuestionsAreRefused(self):
        cards = [{"front": "q", "back": "a"}, {"front": "q", "back": "b"}]
        params = {"deckName": "T", "moduleId": "t1", "cards": cards}
        job = await self.call("anki", "export", "basic", params)
        self.assertEqual(job["httpStatus"], 422)

    async def testChoiceCheckNeedsItsAnswerInTheOptions(self):
        params = self.example("anki", "sectionChecks")
        params["checks"][0]["answer"] = "Golgi"
        job = await self.call("anki", "export", "sectionChecks", params)
        self.assertEqual(job["httpStatus"], 422)

    async def testGlossaryDirections(self):
        params = self.example("anki", "glossary")
        job = await self.call("anki", "export", "glossary", params)
        self.assertEqual(readDeck(self.artifactFile(job, "deck.apkg"))["cards"], 2)
        params["direction"] = "forward"
        job = await self.call("anki", "export", "glossary", params)
        self.assertEqual(readDeck(self.artifactFile(job, "deck.apkg"))["cards"], 1)

    async def testTemplateCount(self):
        self.assertGreaterEqual(len(self.registry.templatesFor("anki", "export")), 10)


if __name__ == "__main__":
    unittest.main()
