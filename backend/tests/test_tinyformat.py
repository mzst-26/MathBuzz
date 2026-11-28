#the short student prompts of the distilled tiny models and the planner choice of the tiny quality
import unittest

from learnanything.ai.planner import planBuild
from learnanything.ai.providers import ChatMessage
from learnanything.ai.tinyformat import hintStart
from learnanything.ai.tinyformat import isStudent
from learnanything.ai.tinyformat import studentChat
from learnanything.ai.tinyformat import studentSystems


class TestTinyFormat(unittest.TestCase):

    def testOnlyDistilledModelsAreStudents(self):
        self.assertTrue(isStudent("learnanything-tiny-section"))
        self.assertFalse(isStudent("qwen2.5:0.5b"))
        self.assertFalse(isStudent(None))

    def testJsonCallGetsTheShortSystemWithoutTheHint(self):
        system = "Long teaching rules.\n\n" + hintStart + "\n{}"
        messages = [ChatMessage("system", system), ChatMessage("user", "Write it.")]
        out = studentChat("section", messages)
        self.assertEqual(out[0].role, "system")
        self.assertTrue(out[0].content.startswith(studentSystems["section"]))
        self.assertNotIn(hintStart, out[0].content)
        self.assertEqual(out[1].content, "Write it.")

    def testTutorChatKeepsEveryTurnAndItsMode(self):
        from learnanything.tutor.prompts import modeRules
        system = "Tutor rules. " + modeRules["quiz"] + "\n\nAbout the student (data):\nlevel beginner"
        messages = [ChatMessage("system", system), ChatMessage("user", "hi"), ChatMessage("assistant", "hello"),
                    ChatMessage("user", "quiz me")]
        out = studentChat("tutor", messages)
        self.assertEqual(len(out), 4)
        self.assertIn(modeRules["quiz"], out[0].content)
        self.assertIn("level beginner", out[0].content)
        self.assertEqual(out[3].content, "quiz me")


class TestPlannerTiny(unittest.TestCase):

    def testTinyWithoutATinyModelStaysBalanced(self):
        hardware = {"freeBytes": 16 * 1024 ** 3, "totalBytes": 32 * 1024 ** 3, "models": []}
        plan = planBuild({"modelSize": "tiny"}, hardware)
        self.assertEqual(plan["quality"], "balanced")
        self.assertEqual(plan["smallFallback"], "")


if __name__ == "__main__":
    unittest.main()
