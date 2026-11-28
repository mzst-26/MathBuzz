#tests for the review of the work a learner shows
import base64
import unittest

from testing import AppTestCase

from learnanything.api.work import imageBytes
from learnanything.api.work import parseReview

pixel = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 40).decode("ascii")


class WorkTests(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    #only small real pictures are read
    def testImageBytes(self):
        self.assertIsNotNone(imageBytes(pixel))
        self.assertIsNone(imageBytes("data:text/html;base64," + base64.b64encode(b"<script>x</script>").decode()))
        self.assertIsNone(imageBytes("not base64 !!"))

    #the answer lines become a verdict per criterion
    def testParse(self):
        text = "1. yes: clear light side\n2. partly: edges are soft\nNext: darken the shadow"
        out = parseReview(text, ["Light is clear", "Edges are crisp"])
        self.assertEqual(out["marks"][1]["verdict"], "partly")
        self.assertEqual(out["next"], "darken the shadow")

    #a bad picture is refused, a good one gets an answer or says no model is available
    def testEndpoint(self):
        bad = self.client.post("/api/work/review", json={"image": "data:text/plain;base64,aGVsbG8gd29ybGQgaGVsbG8="})
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post("/api/work/review", json={"image": pixel, "criteria": ["It is a cube"]})
        self.assertEqual(ok.status_code, 200)
        self.assertIn("available", ok.json())
