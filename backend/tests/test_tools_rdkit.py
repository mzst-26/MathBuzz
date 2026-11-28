#tests for the rdkit integration, real rdkit in the worker process
import unittest

from toolfixtures_more import ToolCase
from toolfixtures_more import hasModule


@unittest.skipUnless(hasModule("rdkit"), "rdkit is not installed")
class TestRdkit(ToolCase):

    async def testEveryTemplateRuns(self):
        for card in self.registry.templatesFor("rdkit", "molecule"):
            with self.subTest(template=card["id"]):
                job = await self.call("rdkit", "molecule", card["id"], card["example"])
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertIsInstance(job["artifact"]["result"], dict)

    async def testEthanoicAcidProperties(self):
        job = await self.call("rdkit", "molecule", "molecule2d", {"smiles": "CC(=O)O"})
        result = job["artifact"]["result"]
        self.assertEqual(result["formula"], "C2H4O2")
        self.assertAlmostEqual(result["molecularWeight"], 60.05, places=1)
        svg = self.artifactFile(job, "molecule.svg").read_text()
        self.assertIn("<svg", svg)

    async def testInvalidSmilesFailsClearly(self):
        job = await self.call("rdkit", "molecule", "molecule2d", {"smiles": "C(C"})
        self.assertEqual(job["status"], "failed")
        self.assertIn("not a valid SMILES", job["error"])

    async def testOddCharactersAreRefused(self):
        for bad in ("CC O", "C;rm", "$(ls)"):
            with self.subTest(smiles=bad):
                job = await self.call("rdkit", "molecule", "molecule2d", {"smiles": bad})
                self.assertEqual(job["httpStatus"], 422)

    async def testPathLikeTextIsJustAnInvalidMolecule(self):
        job = await self.call("rdkit", "molecule", "molecule2d", {"smiles": "../../etc"})
        self.assertEqual(job["status"], "failed")

    async def testIsomersShareAFormula(self):
        job = await self.call("rdkit", "molecule", "isomerCompare", {"smiles": ["CCCC", "CC(C)C"]})
        self.assertTrue(job["artifact"]["result"]["sameFormula"])
        self.assertEqual(self.fileNames(job), ["molecule1.svg", "molecule2.svg", "result.json"])

    async def testFunctionalGroupsAreFound(self):
        params = self.example("rdkit", "functionalGroups")
        job = await self.call("rdkit", "molecule", "functionalGroups", params)
        names = []
        for item in job["artifact"]["result"]["found"]:
            names.append(item["group"])
        self.assertIn("carboxylic acid", names)

    async def testTooBigMoleculeFails(self):
        job = await self.call("rdkit", "molecule", "molecule2d", {"smiles": "C" * 120})
        self.assertEqual(job["status"], "failed")
        self.assertIn("heavy atoms", job["error"])


if __name__ == "__main__":
    unittest.main()
