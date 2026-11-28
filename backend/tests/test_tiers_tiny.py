#tests for the tiny tier, the explainCheck role and the tiny quality level
import unittest

from learnanything.ai import tiers

gb = 1024 ** 3


class TestTinyQuality(unittest.TestCase):

    def testTinyTierListsSubOneBillionModels(self):
        data = tiers.loadTiers()
        for tag in ("qwen3.5:0.8b", "qwen3:0.6b", "liquidai/lfm2.5-350m", "granite4:350m", "gemma3:270m",
                    "smollm2:360m", "qwen2.5:0.5b"):
            self.assertIn(tag, data["tiers"]["tiny"])
            self.assertIn(tag, data["sizesGb"])
        self.assertTrue(tiers.isTiny("gemma3:270m"))
        self.assertFalse(tiers.isTiny("qwen2.5:14b"))

    def testExplainCheckIsTiny(self):
        data = tiers.loadTiers()
        self.assertEqual(data["roles"]["explainCheck"], {"min": "tiny", "prefer": "tiny"})
        installed = ["qwen2.5:14b", "qwen3:0.6b"]
        self.assertEqual(tiers.pickModel("explainCheck", installed, 20 * gb, "balanced"), "qwen3:0.6b")
        #with no tiny model the role falls up to the next tier that is installed
        self.assertEqual(tiers.pickModel("explainCheck", ["qwen2.5:14b"], 20 * gb, "balanced"), "qwen2.5:14b")

    def testTinyQualityPrefersTinyForSectionWriting(self):
        installed = ["qwen2.5:14b", "qwen2.5:7b", "gemma3:270m", "qwen3.5:0.8b"]
        self.assertEqual(tiers.pickModel("section", installed, 40 * gb, "tiny"), "qwen3.5:0.8b")
        self.assertEqual(tiers.pickModel("section", installed, 40 * gb, "balanced"), "qwen2.5:14b")

    def testTinyQualityLeavesOtherRolesAlone(self):
        installed = ["qwen2.5:14b", "qwen3:0.6b"]
        #refineDesign needs medium, tiny quality must not hand it a tiny model
        self.assertEqual(tiers.pickModel("refineDesign", installed, 40 * gb, "tiny"), "qwen2.5:14b")
        self.assertEqual(tiers.pickModel("judge", ["qwen3:0.6b"], 40 * gb, "tiny"), None)

    def testTinyQualityFallsUpWhenNoTinyIsInstalled(self):
        self.assertEqual(tiers.pickModel("section", ["qwen2.5:7b"], 40 * gb, "tiny"), "qwen2.5:7b")


class TestInstalledNameCase(unittest.TestCase):

    def testNamespaceCaseIsKept(self):
        installed = ["LiquidAI/lfm2.5-350m:latest", "qwen2.5:14b"]
        self.assertEqual(tiers.pickModel("explainCheck", installed, 40 * gb, "balanced"), "LiquidAI/lfm2.5-350m:latest")

    def testBareNameStaysAsListed(self):
        self.assertEqual(tiers.pickModel("embed", ["nomic-embed-text"], 8 * gb), "nomic-embed-text")
