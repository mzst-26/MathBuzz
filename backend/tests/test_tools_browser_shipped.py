#tests for the six shipped browser tools, their manifests, guides, templates, checks and the specs they make
import unittest

from testing import tempFolder
from toolfixtures import Holder

from learnanything.core.coord import Activity
from learnanything.tools.artifacts import ArtifactStore
from learnanything.tools.detect import Detector
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.registry import defaultToolsDir
from learnanything.tools.runner import ToolRunner

browserTools = ["mermaid", "abcjs", "mol3d", "leaflet", "jsxgraph", "excalidraw"]


class ShippedCase(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.folder = tempFolder(self)
        self.registry = ToolRegistry(defaultToolsDir, Detector(searchPath=""))
        self.problems = self.registry.load()
        await self.registry.detect()
        self.runner = ToolRunner(self.registry, ArtifactStore(self.folder / "artifacts"), Holder(), activity=Activity(),
                                 workRoot=self.folder / "work")

    async def asyncTearDown(self):
        await self.runner.stop()

    #run one template with params and return the job
    async def runTemplate(self, toolId, templateId, params):
        action = self.registry.tool(toolId)["actions"][0]["id"]
        return await self.runner.submit(toolId, action, templateId, params)

    #the example params of a template with some keys changed
    def example(self, toolId, templateId, **changes):
        params = dict(self.registry.template(toolId, templateId)["example"])
        for key in changes:
            params[key] = changes[key]
        return params


class TestShippedBrowserTools(ShippedCase):

    async def testAllLoadAndAreInstalledFromTheWebBundle(self):
        for toolId in browserTools:
            with self.subTest(tool=toolId):
                self.assertIn(toolId, self.registry.tools, self.problems)
                manifest = self.registry.tool(toolId)
                self.assertEqual(manifest["runsIn"], "browser")
                self.assertGreaterEqual(len(self.registry.templatesFor(toolId, manifest["actions"][0]["id"])), 10)
                self.assertTrue(self.registry.installed(toolId), self.registry.status(toolId)["missing"])
                self.assertNotEqual(self.registry.status(toolId)["version"], "")

    async def testGuidesAreFullTutorials(self):
        for toolId in browserTools:
            manifest = self.registry.tool(toolId)
            action = manifest["actions"][0]
            ids = action["templates"][:2]
            guide = self.registry.toolGuide(toolId, action["id"], ids)
            with self.subTest(tool=toolId):
                self.assertIn("## Overview", guide)
                self.assertIn("## Mistakes", guide)
                self.assertIn("Example params for " + ids[0], guide)
                self.assertGreater(len(guide.split()), 250)

    async def testEveryExampleBecomesASpec(self):
        for toolId in browserTools:
            action = self.registry.tool(toolId)["actions"][0]["id"]
            for card in self.registry.templatesFor(toolId, action):
                with self.subTest(tool=toolId, template=card["id"]):
                    job = await self.runner.submit(toolId, action, card["id"], card["example"])
                    self.assertEqual(job["status"], "done", job.get("error"))
                    doc = job["artifact"]["result"]
                    self.assertEqual(doc["renderer"], toolId)
                    self.assertTrue(doc["spec"]["kind"])
                    self.assertEqual(job["artifact"]["files"][0]["name"], "spec.json")

    async def testTheMoleculeSpecCarriesBundledCoordinates(self):
        job = await self.runTemplate("mol3d", "functionalGroup", {"molecule": "aspirin", "group": "ester"})
        molecule = job["artifact"]["result"]["spec"]["molecules"][0]
        self.assertIn("V2000", molecule["sdf"])
        self.assertEqual(molecule["formula"], "C9H8O4")
        self.assertEqual(molecule["highlight"], [1, 2, 3])
        protein = await self.runTemplate("mol3d", "proteinCartoon", {"protein": "1A8O"})
        self.assertIn("ATOM", protein["artifact"]["result"]["spec"]["pdb"])

    async def testCadencesAndRoutesAreFilledByOurCode(self):
        job = await self.runTemplate("abcjs", "cadence", {"tonic": "A", "mode": "minor", "cadence": "perfect"})
        spec = job["artifact"]["result"]["spec"]
        self.assertEqual(spec["numerals"], ["i", "iv", "V", "i"])
        self.assertNotIn("cadence", spec)
        trip = {"routes": [{"name": "Trip", "stops": ["London", "Cairo"]}]}
        route = await self.runTemplate("leaflet", "routeMap", trip)
        stops = route["artifact"]["result"]["spec"]["routes"][0]["stops"]
        self.assertEqual(stops[0]["name"], "London")
        self.assertAlmostEqual(stops[0]["lat"], 51.5, delta=0.2)


class TestShippedChecks(ShippedCase):

    async def assertRefused(self, toolId, templateId, params, words):
        job = await self.runTemplate(toolId, templateId, params)
        self.assertEqual(job["status"], "rejected", job)
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn(words, job["error"])

    async def testMermaidLinksMustNameDefinedIds(self):
        params = self.example("mermaid", "flowchart", links=[{"from": "s", "to": "nowhere"}])
        await self.assertRefused("mermaid", "flowchart", params, "nowhere")
        bad = self.example("mermaid", "flowchart", title='x"] click')
        await self.assertRefused("mermaid", "flowchart", bad, "Invalid params")

    async def testMusicNotesMayNotCrossABarLine(self):
        params = self.example("abcjs", "rhythmDrill", beats=["q", "q", "q", "h"])
        await self.assertRefused("abcjs", "rhythmDrill", params, "crosses the bar line")
        melody = self.example("abcjs", "melody", notes=["C#4/q", "c4/q"])
        await self.assertRefused("abcjs", "melody", melody, "Invalid")

    async def testMoleculesNeedTheGroupAndResidue(self):
        await self.assertRefused("mol3d", "functionalGroup", {"molecule": "propanone", "group": "aldehyde"}, "has no")
        await self.assertRefused("mol3d", "proteinResidues", {"protein": "1A8O", "residues": [185]}, "185")

    async def testMapsNeedKnownCountriesAndCities(self):
        params = self.example("leaflet", "blankMapQuiz", countries=["FRA", "XXX", "DEU"])
        await self.assertRefused("leaflet", "blankMapQuiz", params, "XXX")
        route = {"routes": [{"name": "Trip", "stops": ["London", "Atlantis"]}]}
        await self.assertRefused("leaflet", "routeMap", route, "Atlantis")

    async def testGraphFormulasUseOnlyKnownNames(self):
        params = self.example("jsxgraph", "sliderFunction", functions=["q*x"])
        await self.assertRefused("jsxgraph", "sliderFunction", params, "q*x")
        params = self.example("jsxgraph", "sliderFunction", functions=["constructor(x)"])
        await self.assertRefused("jsxgraph", "sliderFunction", params, "cannot evaluate")
        curve = self.example("jsxgraph", "parametricCurve", x="x+t")
        await self.assertRefused("jsxgraph", "parametricCurve", curve, "not x")

    async def testBoardArrowsAndTreesAreChecked(self):
        params = self.example("excalidraw", "conceptSketch", arrows=[{"from": "sun", "to": "moon"}])
        await self.assertRefused("excalidraw", "conceptSketch", params, "moon")
        tree = {"nodes": [{"id": "a", "label": "A", "parent": ""}, {"id": "b", "label": "B", "parent": ""}]}
        await self.assertRefused("excalidraw", "treeSketch", tree, "exactly one root")


if __name__ == "__main__":
    unittest.main()
