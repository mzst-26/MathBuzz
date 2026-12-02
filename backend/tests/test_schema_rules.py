#the section schema carries the rules of the checks and the prompt gets a short field guide
import json
import unittest

from learnanything.ai.module_checks import checkSection
from learnanything.ai.module_drafts import sectionDraftSchema
from learnanything.ai.module_drafts import sectionSchemaFor
from learnanything.core.schema import compact
from learnanything.core.schema import schemaGuide
from learnanything.core.schema import validate


#a teaching section with two steps and one mcq check
def teachDraft():
    check = {"type": "check", "check_type": "mcq", "prompt": "Which is right here?", "options": ["a", "b", "c"],
             "correct": 0, "option_feedback": ["", "why b is wrong", "why c is wrong"]}
    return {"steps": [
        {"title": "Step 1: an idea", "level": "simple", "key_ideas": ["one", "two"],
         "blocks": [{"type": "md", "text": "hi"}, check]},
        {"title": "Step 2: more", "level": "building", "key_ideas": ["three", "four"],
         "blocks": [{"type": "md", "text": "more"}]}]}


class TestSchemaRules(unittest.TestCase):

    def testKeyIdeasBounds(self):
        ideas = sectionDraftSchema["properties"]["steps"]["items"]["properties"]["key_ideas"]
        self.assertEqual(ideas["minItems"], 2)
        self.assertEqual(ideas["maxItems"], 5)

    def testStepBoundsMatchTheCheck(self):
        for kind in ("teach", "toolkit"):
            steps = sectionSchemaFor(kind)["properties"]["steps"]
            self.assertEqual((steps["minItems"], steps["maxItems"]), (2, 4))
            one = teachDraft()
            one["steps"] = one["steps"][:1]
            self.assertTrue(checkSection(one, kind))
            self.assertTrue(validate(sectionSchemaFor(kind), one)[1])
            five = teachDraft()
            five["steps"] = five["steps"] * 3
            self.assertTrue(checkSection(five, kind))
            self.assertTrue(validate(sectionSchemaFor(kind), five)[1])

    def testOtherKindsKeepTheDefault(self):
        steps = sectionSchemaFor("code")["properties"]["steps"]
        self.assertEqual((steps["minItems"], steps["maxItems"]), (1, 5))

    def testCopyDoesNotChangeTheShared(self):
        sectionSchemaFor("teach")["properties"]["steps"]["minItems"] = 3
        self.assertEqual(sectionDraftSchema["properties"]["steps"]["minItems"], 1)

    def testBlockTypeIsRequired(self):
        block = sectionDraftSchema["properties"]["steps"]["items"]["properties"]["blocks"]["items"]
        self.assertIn("type", block["required"])

    def testAcceptedReplyStillValidates(self):
        draft = teachDraft()
        self.assertEqual(checkSection(draft, "teach"), [])
        clean, errors = validate(sectionSchemaFor("teach"), draft)
        self.assertEqual(errors, [])
        self.assertEqual(len(clean["steps"]), 2)

    def testGuideIsShort(self):
        schema = compact(sectionSchemaFor("teach"))
        guide = schemaGuide(schema)
        self.assertIn("key_ideas", guide)
        self.assertIn("Required keys: steps", guide)
        self.assertLess(len(guide), 4000)
        self.assertLess(len(guide), len(json.dumps(schema)))

    def testGuideLine(self):
        guide = schemaGuide({"type": "object", "required": ["a"], "properties": {"a": {
            "type": "array", "items": {"type": "object", "properties": {"k": {
                "type": "array", "minItems": 2, "maxItems": 5, "description": "short phrases"}}}}}})
        self.assertIn("a[].k: 2-5 items; short phrases", guide)


if __name__ == "__main__":
    unittest.main()
