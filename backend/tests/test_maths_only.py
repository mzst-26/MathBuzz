#tests that MathBuzz only creates maths modules and that a maths module only picks maths profiles
import json
import unittest

from testing import AppTestCase

from learnanything.assistants import select

rejectedText = "MathBuzz only teaches maths. Try a maths topic, for example 'eigenvalues' or 'probability'."
acceptedRequests = ["probability for beginners", "eigenvectors", "derivatives", "learn the quadratic formula"]
rejectedRequests = ["learn python", "french cooking"]


class TestMathsOnlyCreate(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def post(self, text):
        return self.client.post("/api/modules", data={"request": text, "prefs": json.dumps({})})

    #non maths requests are refused with 422 and the MathBuzz detail
    def testRejectsNonMaths(self):
        for text in rejectedRequests:
            r = self.post(text)
            self.assertEqual(r.status_code, 422, text)
            self.assertEqual(r.json()["detail"], rejectedText)

    #maths requests create a module whose prefs are maths
    def testAcceptsMaths(self):
        for text in acceptedRequests:
            r = self.post(text)
            self.assertEqual(r.status_code, 200, text)
            mid = r.json()["id"]
            m = self.client.get(f"/api/modules/{mid}").json()
            self.assertEqual(m["prefs"]["subject"], "maths")

    #a request of another subject sent with the maths subject is still a maths module
    def testSubjectForcedToMaths(self):
        r = self.client.post("/api/modules", data={"request": "fractions", "prefs": json.dumps({"subject": "art"})})
        self.assertEqual(r.status_code, 200)
        m = self.client.get(f"/api/modules/{r.json()['id']}").json()
        self.assertEqual(m["prefs"]["subject"], "maths")


class TestMathsOnlySelect(unittest.TestCase):

    #a maths module never picks a non maths subject, even for a non maths request
    def testSelectNeverNonMaths(self):
        requests = acceptedRequests + rejectedRequests + ["COMP3003 machine learning in MATLAB", "Revision for finals"]
        for text in requests:
            pick = select.pickProfile(text, "", [], [], mathsOnly=True)
            self.assertIn(pick["primary"], select.mathsProfiles, text)
            if pick["secondary"] is not None:
                self.assertIn(pick["secondary"], select.mathsProfiles, text)

    #the default selection is unchanged for other modules
    def testDefaultUnchanged(self):
        pick = select.pickProfile("learn Spanish for travel", "", [], [])
        self.assertEqual(pick["primary"], "languages")

    #the word list and the profiles both make a maths request
    def testMathsRequest(self):
        for text in acceptedRequests:
            self.assertTrue(select.mathsRequest(text), text)
        for text in rejectedRequests:
            self.assertFalse(select.mathsRequest(text), text)


if __name__ == "__main__":
    unittest.main()
