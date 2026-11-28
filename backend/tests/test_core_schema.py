#tests for the json schema validator in core/schema.py
import unittest

from learnanything.core import schema

#a schema that uses every form the guide describes
noteSchema = {
    "title": "Note",
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["fact", "tip"]},
        "text": {"type": "string", "minLength": 1, "maxLength": 20, "title": "Text"},
        "tags": {"type": "array", "items": {"type": "string"}, "maxItems": 2, "default": []},
        "score": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.5},
        "parts": {"type": "array", "default": [], "items": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "done": {"type": "boolean", "default": False}},
            "required": ["name"],
        }},
        "link": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
    },
    "required": ["kind", "text"],
}
strictSchema = {
    "type": "object",
    "properties": {"a": {"type": "integer"}},
    "required": ["a"],
    "additionalProperties": False,
}


class TestValidate(unittest.TestCase):

    #defaults are filled at every level and undeclared keys are dropped
    def testDefaultsAndExtraKeys(self):
        data = {"kind": "fact", "text": "hi", "parts": [{"name": "a"}], "other": 1}
        clean, errors = schema.validate(noteSchema, data)
        self.assertEqual(errors, [])
        self.assertEqual(clean["tags"], [])
        self.assertEqual(clean["score"], 0.5)
        self.assertEqual(clean["parts"], [{"name": "a", "done": False}])
        self.assertIsNone(clean["link"])
        self.assertNotIn("other", clean)

    #the input is never changed and defaults are fresh copies
    def testInputIsNotChanged(self):
        data = {"kind": "tip", "text": "x"}
        first, errors = schema.validate(noteSchema, data)
        first["tags"].append("changed")
        second, errors = schema.validate(noteSchema, data)
        self.assertEqual(data, {"kind": "tip", "text": "x"})
        self.assertEqual(second["tags"], [])

    #each kind of problem gives an error with its location
    def testErrorsHaveLocations(self):
        data = {"kind": "story", "text": "", "tags": ["a", "b", "c"], "score": 2, "parts": [{}]}
        clean, errors = schema.validate(noteSchema, data)
        self.assertIsNone(clean)
        places = []
        for item in errors:
            places.append(item["loc"])
        self.assertIn(["kind"], places)
        self.assertIn(["text"], places)
        self.assertIn(["tags"], places)
        self.assertIn(["score"], places)
        self.assertIn(["parts", 0], places)

    #a missing required key is reported at the object
    def testMissingRequired(self):
        clean, errors = schema.validate(noteSchema, {"kind": "fact"})
        self.assertEqual(errors[0]["loc"], [])
        self.assertIn("'text' is a required property", errors[0]["msg"])

    #additionalProperties false is like extra forbid
    def testExtraForbidden(self):
        clean, errors = schema.validate(strictSchema, {"a": 1, "b": 2})
        self.assertIsNone(clean)
        self.assertIn("Additional properties", errors[0]["msg"])
        clean, errors = schema.validate(strictSchema, {"a": 1})
        self.assertEqual(clean, {"a": 1})

    #a bool is not an integer
    def testStrictTypes(self):
        clean, errors = schema.validate(strictSchema, {"a": True})
        self.assertEqual(len(errors), 1)


class TestHelpers(unittest.TestCase):

    #error text joins location and message, at most six items
    def testErrorText(self):
        errors = []
        for i in range(8):
            errors.append({"loc": ["items", i], "msg": "bad"})
        text = schema.errorText(errors)
        self.assertTrue(text.startswith("items.0: bad; items.1: bad"))
        self.assertEqual(text.count("bad"), 6)
        self.assertEqual(schema.errorText([{"loc": [], "msg": "root"}]), "root")

    #compact drops defaults and inner titles but keeps the top title and a property called title
    def testCompact(self):
        withTitle = {"title": "T", "type": "object",
                     "properties": {"title": {"type": "string", "title": "Title", "default": ""}}}
        small = schema.compact(withTitle)
        self.assertEqual(small["title"], "T")
        self.assertEqual(small["properties"]["title"], {"type": "string"})
        self.assertNotIn("default", schema.compact(noteSchema)["properties"]["tags"])
        self.assertIn("default", noteSchema["properties"]["tags"])

    #isValid answers yes or no
    def testIsValid(self):
        self.assertTrue(schema.isValid(strictSchema, {"a": 3}))
        self.assertFalse(schema.isValid(strictSchema, {}))


if __name__ == "__main__":
    unittest.main()
