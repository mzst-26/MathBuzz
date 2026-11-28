#tests for the model tiers file and the choice of a model for a role
import unittest

from learnanything.ai import tiers

gb = 1024 ** 3
roles = ("blueprint", "outline", "section", "checks", "tutor", "refineExplain", "refineDesign", "refineCode",
         "judge", "summary", "research", "embed")
ownerModels = ["qwen2.5:7b", "qwen2.5:14b", "qwen2.5-coder:32b", "deepseek-r1:70b"]


class TestTiers(unittest.TestCase):

    def testLoad(self):
        data = tiers.loadTiers()
        for name in tiers.tierOrder:
            self.assertTrue(len(data["tiers"][name]) > 0)
        for role in roles:
            self.assertIn(role, data["roles"])
            self.assertIn(data["roles"][role]["min"], tiers.tierOrder)
            self.assertIn(data["roles"][role]["prefer"], tiers.tierOrder)
        for tag in ownerModels:
            found = False
            for name in tiers.tierOrder:
                if tag in data["tiers"][name]:
                    found = True
            self.assertTrue(found, tag)

    def testBalancedPrefersMediumTier(self):
        pick = tiers.pickModel("tutor", ownerModels, 40 * gb, "balanced")
        self.assertEqual(pick, "qwen2.5:14b")

    def testFastUsesSmallest(self):
        pick = tiers.pickModel("tutor", ownerModels + ["qwen3:4b"], 40 * gb, "fast")
        self.assertEqual(pick, "qwen3:4b")

    def testBestUsesLargest(self):
        pick = tiers.pickModel("judge", ownerModels, 60 * gb, "best")
        self.assertEqual(pick, "qwen2.5-coder:32b")

    def testReasoningModelOnlyForSlowRoles(self):
        self.assertEqual(tiers.pickModel("tutor", ["deepseek-r1:70b"], 80 * gb, "best"), None)
        self.assertEqual(tiers.pickModel("judge", ["deepseek-r1:70b"], 80 * gb, "best"), "deepseek-r1:70b")

    def testMemoryLimit(self):
        pick = tiers.pickModel("tutor", ownerModels, 8 * gb, "balanced")
        self.assertEqual(pick, "qwen2.5:7b")
        self.assertEqual(tiers.pickModel("tutor", ownerModels, 1 * gb, "balanced"), None)

    def testRoleMinimumRespected(self):
        self.assertEqual(tiers.pickModel("refineDesign", ["qwen3:0.6b", "qwen3:4b"], 20 * gb), None)
        self.assertEqual(tiers.pickModel("summary", ["qwen3:0.6b"], 20 * gb, "fast"), "qwen3:0.6b")

    def testCoderFirstForCode(self):
        pick = tiers.pickModel("refineCode", ownerModels, 40 * gb, "balanced")
        self.assertEqual(pick, "qwen2.5-coder:32b")

    def testEmbedAndUnknown(self):
        installed = ["nomic-embed-text:latest", "qwen3:4b"]
        self.assertEqual(tiers.pickModel("embed", installed, 8 * gb), "nomic-embed-text:latest")
        self.assertEqual(tiers.pickModel("nonsense", ownerModels, 40 * gb), None)

    def testDictOfSizesAndUnknownMemory(self):
        sizes = {"qwen3:4b": int(2.6 * gb)}
        self.assertEqual(tiers.pickModel("tutor", sizes, None), "qwen3:4b")
        self.assertEqual(tiers.pickModel("tutor", sizes, 1 * gb), None)

    def testNothingInstalled(self):
        self.assertEqual(tiers.pickModel("tutor", [], 40 * gb), None)


if __name__ == "__main__":
    unittest.main()
