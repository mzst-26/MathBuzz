#tests for the obsidian integration, every template makes a real vault zip, the export folder is guarded
import json
import os
import unittest
import zipfile

from toolfixtures_more import ToolCase
from toolfixtures_more import tinyPng


#the files of a vault zip as a dict of path to text
def readZip(path):
    found = {}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            found[name] = z.read(name)
    return found


class TestObsidianTemplates(ToolCase):

    def withFigures(self, templateId):
        params = self.example("obsidian", templateId)
        if templateId == "artefactEmbeds":
            params["figures"][0]["image"] = self.putArtifact("diagram.png", tinyPng())
        return params

    async def testAlwaysInstalled(self):
        self.assertTrue(self.registry.installed("obsidian"))

    async def testEveryTemplateMakesAZipOfNotes(self):
        for card in self.registry.templatesFor("obsidian", "export"):
            with self.subTest(template=card["id"]):
                job = await self.call("obsidian", "export", card["id"], self.withFigures(card["id"]))
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertEqual(self.fileNames(job), ["vault.zip"])
                files = readZip(self.artifactFile(job, "vault.zip"))
                self.assertEqual(sorted(files), sorted(job["artifact"]["result"]["paths"]))
                for name in files:
                    self.assertNotIn("..", name)
                    self.assertFalse(name.startswith("/"))

    async def testUnitNoteHasFrontMatterLinksAndCallouts(self):
        job = await self.call("obsidian", "export", "unitNote", self.example("obsidian", "unitNote"))
        files = readZip(self.artifactFile(job, "vault.zip"))
        text = files["Biology 101/Units/Cells.md"].decode("utf-8")
        self.assertTrue(text.startswith("---\n"))
        self.assertIn('created: "2026-11-21"', text)
        self.assertIn('module: "Biology 101"', text)
        self.assertIn("[[Nucleus]]", text)
        self.assertIn("> [!tip] Key ideas", text)
        self.assertIn("> [!question]- Where is DNA kept?", text)

    async def testCanvasIsValidJsonCanvas(self):
        job = await self.call("obsidian", "export", "conceptCanvas", self.example("obsidian", "conceptCanvas"))
        files = readZip(self.artifactFile(job, "vault.zip"))
        canvas = json.loads(files["Biology 101/Concept map.canvas"])
        ids = []
        for node in canvas["nodes"]:
            ids.append(node["id"])
            self.assertEqual(node["type"], "text")
            for key in ("x", "y", "width", "height"):
                self.assertIsInstance(node[key], int)
        for edge in canvas["edges"]:
            self.assertIn(edge["fromNode"], ids)
            self.assertIn(edge["toNode"], ids)
        columns = {}
        for node in canvas["nodes"]:
            columns[node["id"]] = node["x"]
        self.assertLess(columns["dna"], columns["rna"])
        self.assertLess(columns["rna"], columns["protein"])

    async def testCanvasEdgeToUnknownNodeIsRefused(self):
        params = self.example("obsidian", "conceptCanvas")
        params["edges"][0]["to"] = "ghost"
        job = await self.call("obsidian", "export", "conceptCanvas", params)
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("ghost", job["error"])

    async def testFullVaultLinksConceptsAndBuildsCanvas(self):
        job = await self.call("obsidian", "export", "fullVault", self.example("obsidian", "fullVault"))
        files = readZip(self.artifactFile(job, "vault.zip"))
        self.assertIn("Biology 101/Biology 101 index.md", files)
        self.assertIn("Biology 101/Concepts/Nucleus.md", files)
        self.assertIn("Biology 101/Glossary.md", files)
        self.assertIn("Biology 101/Daily review/2026-11-21.md", files)
        canvas = json.loads(files["Biology 101/Concept map.canvas"])
        self.assertEqual(len(canvas["edges"]), 2)

    async def testRelatedMustBeAConceptInAFullVault(self):
        params = self.example("obsidian", "fullVault")
        params["concepts"][0]["related"] = ["Ribosome"]
        job = await self.call("obsidian", "export", "fullVault", params)
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("Ribosome", job["error"])

    async def testSameNamesAreRefused(self):
        params = self.example("obsidian", "fullVault")
        params["concepts"][0]["name"] = "cells"
        job = await self.call("obsidian", "export", "fullVault", params)
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("same name", job["error"])

    async def testNamesAndTextAreMadeSafe(self):
        params = self.example("obsidian", "conceptNote")
        params["concept"]["name"] = "A/B: what? [x]"
        params["concept"]["definition"] = "Line one\n---\n<script>alert(1)</script>"
        job = await self.call("obsidian", "export", "conceptNote", params)
        files = readZip(self.artifactFile(job, "vault.zip"))
        notes = []
        for name in files:
            if name.endswith(".md"):
                notes.append(name)
        path = notes[0]
        self.assertEqual(path, "Biology 101/Concepts/A-B- what- -x.md")
        text = files[path].decode("utf-8")
        self.assertNotIn("<script>", text)
        self.assertEqual(text.count("\n---\n"), 1)

    async def testFiguresAreCopiedAndEmbedded(self):
        job = await self.call("obsidian", "export", "artefactEmbeds", self.withFigures("artefactEmbeds"))
        files = readZip(self.artifactFile(job, "vault.zip"))
        pictures = []
        for name in files:
            if "/attachments/" in name:
                pictures.append(name)
        self.assertEqual(len(pictures), 1)
        note = files["Biology 101/Figures Cells.md"].decode("utf-8")
        self.assertIn("![[" + os.path.basename(pictures[0]) + "]]", note)

    async def testMissingFigureIsRefused(self):
        job = await self.call("obsidian", "export", "artefactEmbeds", self.example("obsidian", "artefactEmbeds"))
        self.assertEqual(job["httpStatus"], 422)

    async def testExportWritesOnlyUnderTheExportFolder(self):
        params = self.example("obsidian", "unitNote")
        params["exportTo"] = "Uni/Biology"
        job = await self.call("obsidian", "export", "unitNote", params)
        self.assertEqual(job["status"], "done", job.get("error"))
        target = self.dataDir / "export" / "Uni" / "Biology" / "Biology 101" / "Units" / "Cells.md"
        self.assertTrue(target.is_file())
        #the worker reports the real path, on macos the temp folder is behind the /var to /private/var link
        self.assertEqual(job["artifact"]["result"]["exportedTo"], str(target.parents[2].resolve()))

    async def testExportPathsThatEscapeAreRefused(self):
        for bad in ("../outside", "/etc", "a/../../b", ".hidden", "a//b", "a/b/c/d/e"):
            with self.subTest(path=bad):
                params = self.example("obsidian", "unitNote")
                params["exportTo"] = bad
                job = await self.call("obsidian", "export", "unitNote", params)
                self.assertIn(job["httpStatus"], (422,))
        self.assertFalse((self.dataDir / "outside").exists())

    async def testSymlinkInsideTheExportFolderCannotRedirect(self):
        outside = self.folder / "elsewhere"
        outside.mkdir()
        exportDir = self.dataDir / "export"
        exportDir.mkdir()
        (exportDir / "trap").symlink_to(outside)
        params = self.example("obsidian", "unitNote")
        params["exportTo"] = "trap"
        job = await self.call("obsidian", "export", "unitNote", params)
        self.assertEqual(job["httpStatus"], 422)
        self.assertEqual(os.listdir(outside), [])

    async def testExportNeedsTheDataFolder(self):
        self.runner.workRoot = None
        params = self.example("obsidian", "unitNote")
        params["exportTo"] = "x"
        module = self.registry.runModule("obsidian")
        os.environ.pop("LA_DATA_DIR", None)
        problems = module.check({"template": "unitNote"}, params)
        self.assertIn("data folder", problems[0])

    async def testDailyReviewNeedsADate(self):
        params = self.example("obsidian", "dailyReview")
        params["date"] = ""
        job = await self.call("obsidian", "export", "dailyReview", params)
        self.assertEqual(job["httpStatus"], 422)

    async def testZipIsTheSameEachTime(self):
        first = await self.call("obsidian", "export", "glossaryNote", self.example("obsidian", "glossaryNote"))
        second = await self.call("obsidian", "export", "glossaryNote", self.example("obsidian", "glossaryNote"))
        self.assertTrue(second["cached"])
        self.assertEqual(first["artifact"]["hash"], second["artifact"]["hash"])

    async def testTemplateCount(self):
        self.assertGreaterEqual(len(self.registry.templatesFor("obsidian", "export")), 10)


if __name__ == "__main__":
    unittest.main()
