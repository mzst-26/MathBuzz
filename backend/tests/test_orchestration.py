#tests for the scouts, the course graph and the install suggestions
import asyncio
import unittest

from testing import AppTestCase

from learnanything.orchestration.domains import domainsOf
from learnanything.orchestration.graph import CourseGraph
from learnanything.orchestration.needs import suggest
from learnanything.orchestration.scouts import briefText
from learnanything.orchestration.scouts import scored
from learnanything.orchestration.scouts import usedAssets
from learnanything.orchestration.shelves import shelf


class OrchestrationTests(unittest.TestCase):

    #a subject can belong to several domains
    def testDomains(self):
        self.assertEqual(domainsOf("Classical guitar basics")[0], "music")
        self.assertIn("coding", domainsOf("machine learning with python"))
        self.assertEqual(domainsOf("knitting"), ["general"])

    #the music shelf wins for a chord section, and a repeat is pushed down
    def testScoring(self):
        items = shelf("interactive")
        text = "how a major chord and a minor chord sound different"
        ranked = scored(items, ["music"], text, [], True)
        self.assertEqual(ranked[0][1]["id"], "chord-explorer")
        again = scored(items, ["music"], text, ["chord-explorer", "chord-explorer"], True)
        self.assertNotEqual(again[0][1]["id"], "chord-explorer")

    #a maths course is never offered a keyboard, and media items wait for a library
    def testDomainFilter(self):
        ranked = scored(shelf("interactive"), ["maths"], "graph of a function slope", [], False)
        ids = []
        for s, item in ranked:
            ids.append(item["id"])
        self.assertNotIn("instrument", ids)
        self.assertNotIn("labelled-image", ids)
        self.assertEqual(ranked[0][1]["id"], "function-explorer")

    #the brief names the pick and the shape of a widget
    def testBriefText(self):
        brief = {"picks": [{"shelf": "interactive", "id": "order", "why": "put in order", "by": "rules"}],
                 "digest": "Done in this unit: Intro", "domains": ["general"]}
        text = briefText(brief)
        self.assertIn("experience", text)
        self.assertIn("Done in this unit", text)
        self.assertEqual(briefText({"picks": [], "digest": ""}), "")

    #what a draft really used
    def testUsedAssets(self):
        draft = {"panel": {"kind": "cycle"}, "steps": [{"picture": "a story", "blocks": [
            {"type": "experience", "experience": {"kind": "sort"}}, {"type": "worked"}, {"type": "check"}]}]}
        self.assertEqual(usedAssets(draft), ["cycle", "scene", "sort", "worked-example", "check-mcq"])

    #the install suggestions list only what is missing and add up the size
    def testSuggest(self):
        comps = [
            {"id": "runtime:ollama", "kind": "runtime", "name": "Ollama", "summary": "x", "sizeMb": 1000,
             "installed": True},
            {"id": "tool:abcjs", "kind": "tool", "name": "abcjs", "summary": "music notation", "sizeMb": 0,
             "installed": False, "manifest": {"keywords": ["chord", "scale"], "subjects": ["music"]}},
            {"id": "tool:mermaid", "kind": "tool", "name": "Mermaid", "summary": "diagrams", "sizeMb": 0,
             "installed": True, "manifest": {"keywords": ["flowchart"], "subjects": ["all"]}},
            {"id": "model:moondream", "kind": "model", "name": "moondream", "summary": "x", "sizeMb": 1700,
             "installed": False},
            {"id": "voice:phonon", "kind": "voice", "name": "Phonon", "summary": "x", "sizeMb": 70,
             "installed": False},
        ]
        out = suggest(comps, "learn classical guitar chords and scales")
        ids = []
        for i in out["items"]:
            ids.append(i["id"])
        self.assertIn("tool:abcjs", ids)
        self.assertIn("voice:phonon", ids)
        self.assertNotIn("tool:mermaid", ids)
        self.assertNotIn("model:moondream", ids)
        self.assertEqual(out["sizeMb"], 70)
        art = suggest(comps, "learn to paint with colour theory")
        artIds = []
        for i in art["items"]:
            artIds.append(i["id"])
        self.assertIn("model:moondream", artIds)


class GraphTests(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()
        self.db = self.client.app.state.ctx.db

    #the graph shows what is done, what is left and where else an idea appears
    def testDigest(self):
        g = CourseGraph(self.db, "sp1")
        g.plan("u1", [{"id": "a", "heading": "Chords", "concepts": ["triad"]},
                      {"id": "b", "heading": "Scales", "concepts": ["scale"]},
                      {"id": "c", "heading": "Triads again", "concepts": ["triad"]}])
        g.done("a", ["chord-explorer"])
        again = CourseGraph(self.db, "sp1")
        text = again.digest("u1", "c")
        self.assertIn("Done in this unit: Chords [chord-explorer]", text)
        self.assertIn("Still to come: Scales", text)
        self.assertIn("Same ideas appear in: Chords (done)", text)
        self.assertEqual(again.recentAssets("u1"), ["chord-explorer"])

    #the needs endpoint answers with a list
    def testNeedsEndpoint(self):
        data = self.client.get("/api/orchestration/needs?q=learn classical guitar chords").json()
        self.assertIn("items", data)
        self.assertEqual(data["domains"][0], "music")
        self.assertEqual(self.client.get("/api/orchestration/needs?q=hi").json()["items"], [])


if __name__ == "__main__":
    unittest.main()


class VisualFirstTests(unittest.TestCase):

    #music reaches for the fretboard or the notes before a table
    def testMusicFirst(self):
        text = "the notes of a guitar chord and the strings"
        ranked = scored(shelf("interactive"), ["music"], text, [], True)
        self.assertIn(ranked[0][1]["id"], ("fretboard", "note-map", "chord-explorer"))

    #biology reaches for the drawn organ
    def testBiologyFirst(self):
        ranked = scored(shelf("interactive"), ["biology"], "how the heart pumps blood", [], True)
        self.assertEqual(ranked[0][1]["id"], "anatomy")

    #coding reaches for an animated algorithm and maths for a shape
    def testCodingAndMaths(self):
        coding = scored(shelf("interactive"), ["coding"], "sorting an array with a loop", [], True)
        self.assertEqual(coding[0][1]["id"], "sort-visualiser")
        maths = scored(shelf("interactive"), ["maths"], "the area of a triangle and its angles", [], True)
        self.assertEqual(maths[0][1]["id"], "shape-lab")

    #the assistant toolkit list adds its own first choices
    def testToolkitFirst(self):
        from learnanything.orchestration.priority import adjust
        self.assertGreater(adjust("paint-canvas", ["general"], {"first": ["paint-canvas"]}), 0)
        self.assertLess(adjust("table", ["art"], None), 0)
