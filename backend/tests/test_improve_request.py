#the learner asks for a section to be improved and the improver takes it first
import unittest

from test_refine import RefineCase
from learnanything.ai.module_drafts import teachingKinds
from test_refine import pageOf


class TestImproveRequest(RefineCase):

    #the last teaching section of the unit, so it would not be first in course order
    def lastSection(self):
        page = pageOf(self.client, self.unitId)
        found = None
        for section in page["sections"]:
            if section["kind"] in teachingKinds and section.get("steps"):
                found = section
        return found

    def testRequestPutsTheSectionFirstWithTheNote(self):
        section = self.lastSection()
        url = f"/api/units/{self.unitId}/sections/{section['id']}/improve-request"
        body = {"stepId": section["steps"][0]["id"], "blockIndex": 0, "kind": "text", "text": "the formula",
                "note": "please explain it more slowly"}
        answer = self.client.post(url, json=body)
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer.json(), {"ok": True, "queued": True})
        target = self.improver.pickTarget()
        self.assertEqual(target.sectionId, section["id"])
        joined = " ".join(target.signals)
        self.assertIn("please explain it more slowly", joined)
        #the request is used once
        again = self.improver.pickTarget()
        self.assertNotIn("please explain it more slowly", " ".join(again.signals))

    def testUnknownSectionAndLongNoteAreRefused(self):
        url = f"/api/units/{self.unitId}/sections/nope/improve-request"
        self.assertEqual(self.client.post(url, json={"note": "x"}).status_code, 404)
        section = self.lastSection()
        url = f"/api/units/{self.unitId}/sections/{section['id']}/improve-request"
        self.assertEqual(self.client.post(url, json={"note": "x" * 301}).status_code, 422)
        bad = f"/api/units/{self.unitId}/sections/bad%20id/improve-request"
        self.assertEqual(self.client.post(bad, json={}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
