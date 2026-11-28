#audit 4 regressions of the improver side (docs/VERIFICATION.md audit 4), A step ids, B revision chains, D bounded
#growth, E the answer key guard and the judge, H a check answered during a pass, minor findings M2 to M9
import json
import sqlite3
import time
import unittest

from moduletesting import Bound
from test_refine import RefineCase
from test_refine import firstTarget
from test_refine import sectionOf
from test_refine import tickOf
from testing import tempFolder

from learnanything import db as dbPackage
from learnanything.ai.refine_schema import sectionPatchSchema
from learnanything.core.coord import sectionHash
from learnanything.core.schema import validate
from learnanything.refine.targets import Target


#every step id of a page
def stepIds(page):
    ids = []
    for s in page["sections"]:
        for st in s.get("steps") or []:
            ids.append(st["id"])
    return ids


#the kept revisions of a section, oldest first
def revisionRows(db, uid, sid):
    return db.all("SELECT rev, pass_kind, chain, content_hash FROM section_revisions WHERE unit_id=? AND section_id=? "
                  "AND rev IS NOT NULL ORDER BY rev", (uid, sid))


#a patch with every default filled
def patchOf(data):
    clean, errors = validate(sectionPatchSchema, data)
    if errors:
        raise AssertionError(errors)
    return clean


#no block rule problems, the block rules are not what these tests look at
def noBlockProblem(block, where):
    return ""


class AuditRefineCase(RefineCase):

    #one improvement pass of a kind on a section, forced
    def force(self, sectionId, kind):
        target = Target(self.unitId, self.moduleId, sectionId, "", kind)
        return self.client.portal.call(self.improver.improve, target, "fake-tutor:8b", "fake-fast:3b")

    def tick(self):
        return tickOf(self.client, self.improver)

    #the section of the stored page
    def section(self, sectionId):
        return sectionOf(self.page(), sectionId)

    #the reason of the last rejected pass
    def lastReason(self):
        return self.db.one("SELECT reason FROM section_revisions WHERE rev IS NULL ORDER BY created_at DESC "
                           "LIMIT 1")["reason"]

    #wait until a function gives something true
    def waitFor(self, fn, timeout=30.0):
        end = time.time() + timeout
        while time.time() < end:
            if fn():
                return
            time.sleep(0.05)
        raise AssertionError("timeout")


class TestStepIdsAndChains(AuditRefineCase):

    #true once a rewritten section is ready on a new chain
    def rewritten(self, sectionId, chain):
        sec = self.section(sectionId)
        return sec["status"] == "ready" and sec.get("chain") != chain

    def testANewStepThenASectionRewriteNeverDuplicatesStepIds(self):
        self.provider.refineNewStep = True
        target = firstTarget(self.improver, "explain")
        before = self.page()
        self.assertEqual(self.tick(), "accepted")
        after = self.page()
        newIds = sorted(set(stepIds(after)) - set(stepIds(before)))
        numbers = []
        for i in stepIds(after):
            numbers.append(int(i[1:]))
        self.assertTrue(newIds)
        self.assertGreater(after["next_step"], max(numbers), "the counter moved on")
        other = None
        for s in after["sections"]:
            if s["id"] != target.sectionId and s["kind"] in ("teach", "toolkit") and s.get("steps"):
                other = s
                break
        r = self.client.post(f"/api/units/{self.unitId}/regenerate", json={"instructions": "simpler",
                                                                          "section_id": other["id"]})
        self.assertEqual(r.status_code, 200, r.text)
        self.waitFor(Bound(self.rewritten, other["id"], other.get("chain")))
        ids = stepIds(self.page())
        self.assertEqual(len(ids), len(set(ids)))
        rewrittenIds = set(stepIds({"sections": [self.section(other["id"])]}))
        self.assertFalse(set(newIds) & rewrittenIds)

    def testRestoreRefusesAVersionWhoseStepsNowBelongElsewhere(self):
        target = self.improver.pickTarget()
        self.assertEqual(self.tick(), "accepted")
        other = None
        for s in self.page()["sections"]:
            if s["id"] != target.sectionId and s.get("steps"):
                other = s
                break
        row = self.db.one("SELECT id, page_section_json FROM section_revisions WHERE unit_id=? AND section_id=? AND "
                          "rev=0", (self.unitId, target.sectionId))
        old = json.loads(row["page_section_json"])
        #that id now belongs to another section
        old["steps"][0]["id"] = other["steps"][0]["id"]
        self.db.execute("UPDATE section_revisions SET page_section_json=? WHERE id=?", (json.dumps(old), row["id"]))
        r = self.client.post(f"/api/units/{self.unitId}/sections/{target.sectionId}/revisions/0/restore")
        self.assertEqual(r.status_code, 409)
        self.assertIn("another section", r.json()["detail"])

    #true once the section was written again with no revision on it
    def freshRewrite(self, sectionId):
        sec = self.section(sectionId)
        return sec["status"] == "ready" and "revision" not in sec

    def testARewriteStartsANewChainAndRestoresNeverCrossIt(self):
        target = self.improver.pickTarget()
        sid = target.sectionId
        self.assertEqual(self.tick(), "accepted")
        chain0 = self.section(sid).get("chain")
        r = self.client.post(f"/api/units/{self.unitId}/regenerate", json={"instructions": "use a cooking analogy",
                                                                          "section_id": sid})
        self.assertEqual(r.status_code, 200, r.text)
        self.waitFor(Bound(self.freshRewrite, sid))
        rewritten = self.section(sid)
        self.assertNotEqual(rewritten["chain"], chain0)
        #the rewritten version is stored as the first version of the new chain, tied to the page build
        rows = revisionRows(self.db, self.unitId, sid)
        kinds = []
        for x in rows:
            kinds.append(x["pass_kind"])
        self.assertEqual(kinds, ["original", target.kind, "rewrite"])
        self.assertEqual(rows[-1]["chain"], rewritten["chain"])
        self.assertEqual(rows[-1]["content_hash"], sectionHash(rewritten))
        full = self.db.one("SELECT build_id FROM section_revisions WHERE unit_id=? AND section_id=? AND "
                           "pass_kind='rewrite'", (self.unitId, sid))
        self.assertEqual(full["build_id"], self.page()["build_id"])
        #only the current chain is offered and the earlier chain cannot be restored over the rewrite
        revs = self.client.get(f"/api/units/{self.unitId}/sections/{sid}/revisions").json()["revisions"]
        offered = []
        for x in revs:
            offered.append((x["rev"], x["kind"], x["current"]))
        self.assertEqual(offered, [(2, "rewrite", True)])
        for rev in (0, 1):
            r = self.client.post(f"/api/units/{self.unitId}/sections/{sid}/revisions/{rev}/restore")
            self.assertEqual(r.status_code, 409)
            self.assertIn("written again", r.json()["detail"])
        self.assertEqual(sectionHash(self.section(sid)), sectionHash(rewritten))
        #the next improvement continues the new chain from the stored rewrite
        self.improver.sectionGap = 0.0
        self.improver.settleSeconds = 0.0
        result = self.force(sid, "explain")
        self.assertTrue(result["accepted"], result)
        kinds = []
        for x in revisionRows(self.db, self.unitId, sid):
            kinds.append(x["pass_kind"])
        self.assertEqual(kinds, ["original", target.kind, "rewrite", "explain"])
        r = self.client.post(f"/api/units/{self.unitId}/sections/{sid}/revisions/2/restore")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["changed"])

    def testTheReplacedVersionIsStoredWhenTheChainDoesNotEndWithIt(self):
        target = self.improver.pickTarget()
        self.assertEqual(self.tick(), "accepted")
        pg = self.page()
        sec = sectionOf(pg, target.sectionId)
        sec["lead"] = "A lead changed outside the improver (an older version's edit)."
        self.db.execute("UPDATE units SET page_json=? WHERE id=?", (json.dumps(pg), self.unitId))
        kind = "explain"
        if target.kind == "explain":
            kind = "checks"
        result = self.force(target.sectionId, kind)
        self.assertTrue(result["accepted"], result)
        rows = revisionRows(self.db, self.unitId, target.sectionId)
        self.assertEqual(rows[-2]["pass_kind"], "snapshot")
        self.assertEqual(rows[-2]["content_hash"], sectionHash(sec))


class TestMigration(unittest.TestCase):

    def testMigrationSixUpgradesInPlace(self):
        path = tempFolder(self) / "v5.db"
        conn = sqlite3.connect(path)
        scripts = dbPackage.migrationScripts
        for i in range(5):
            conn.executescript("BEGIN;" + scripts[i] + f"; PRAGMA user_version = {i + 1}; COMMIT;")
        conn.close()
        d = dbPackage.Database(path)
        cols = set()
        for r in d.all("PRAGMA table_info(section_revisions)"):
            cols.add(r["name"])
        self.assertLessEqual({"build_id", "chain", "content_hash"}, cols)
        unitCols = set()
        for r in d.all("PRAGMA table_info(units)"):
            unitCols.add(r["name"])
        self.assertLessEqual({"retry_at", "fails"}, unitCols)
        self.assertEqual(d.one("PRAGMA user_version")["user_version"], len(scripts))
        self.assertGreaterEqual(len(scripts), 6)


if __name__ == "__main__":
    unittest.main()
