#course packages, export, exclusion of private data, round trip, inspect and import
import json
import unittest

from sharingtesting import assetNames
from sharingtesting import marker
from sharingtesting import makeDb
from sharingtesting import readZip
from sharingtesting import seedCourse
from sharingtesting import tampered
from sharingtesting import tempDir

from learnanything.sharing import ShareError
from learnanything.sharing import exportCourse
from learnanything.sharing import importCourse
from learnanything.sharing import inspectPackage


#the text of every file of a package, names included
def everything(path):
    files = readZip(path)
    text = ""
    for name in files:
        text += name + "\n" + files[name].decode("utf-8", "replace") + "\n"
    return text


class TestExport(unittest.TestCase):

    def setUp(self):
        self.db, self.dataDir = makeDb(self)
        self.seed = seedCourse(self.db, self.dataDir)
        self.sid = self.seed["spaceId"]

    def testPackageHasManifestCourseAndAssetsOnly(self):
        path = exportCourse(self.db, self.dataDir, self.sid)
        files = readZip(path)
        names = sorted(files)
        self.assertEqual(len(names), 3)
        self.assertIn("manifest.json", files)
        self.assertIn("course.json", files)
        for name in names:
            self.assertTrue(name in ("manifest.json", "course.json") or name.startswith("assets/"))
        manifest = json.loads(files["manifest.json"])
        self.assertEqual(manifest["format"], "learn-anything.course")
        self.assertEqual(manifest["packageVersion"], 1)
        self.assertEqual(manifest["schemaVersion"], 1)
        self.assertEqual(len(manifest["files"]), len(files) - 1)

    def testNothingPrivateIsInThePackage(self):
        path = exportCourse(self.db, self.dataDir, self.sid)
        text = everything(path)
        self.assertNotIn(marker, text)
        self.assertNotIn("secretSetting", text)
        self.assertNotIn("2027-01-01", text)
        self.assertNotIn("mp4", text)
        self.assertNotIn("clip", text)
        names = readZip(path)
        for name in names:
            self.assertNotIn(name.rsplit(".", 1)[-1], ("mp4", "webm"))
        #the course itself is there
        course = json.loads(readZip(path)["course.json"])
        self.assertEqual(course["course"]["title"], "Reinforcement learning basics")
        self.assertEqual(len(course["units"]), 2)
        self.assertEqual(len(course["concepts"]), 2)
        self.assertEqual(len(course["questions"]), 1)
        self.assertEqual(len(course["exercises"]), 1)
        self.assertEqual(course["sources"][0]["filename"], "notes.pdf")

    def testNoPrivateTableNamesLeakAsKeys(self):
        path = exportCourse(self.db, self.dataDir, self.sid)
        text = everything(path)
        for word in ("mastery", "tutor_memory", "step_events", "attempts", "messages", "section_revisions"):
            self.assertNotIn(word, text)

    def testUnfinishedCourseIsRefusedUnlessPartial(self):
        self.db.execute("UPDATE units SET status='planned' WHERE id='unitbbbbbbbbbb02'")
        with self.assertRaises(ShareError) as ctx:
            exportCourse(self.db, self.dataDir, self.sid)
        self.assertEqual(ctx.exception.status, 409)
        self.assertIn("still being built", ctx.exception.message)
        path = exportCourse(self.db, self.dataDir, self.sid, True)
        course = json.loads(readZip(path)["course.json"])
        self.assertEqual(len(course["units"]), 1)
        manifest = json.loads(readZip(path)["manifest.json"])
        self.assertTrue(manifest["warnings"])

    def testUnknownCourseIsNotFound(self):
        with self.assertRaises(ShareError) as ctx:
            exportCourse(self.db, self.dataDir, "nope")
        self.assertEqual(ctx.exception.status, 404)

    def testCourseIdIsStableAcrossExports(self):
        first = json.loads(readZip(exportCourse(self.db, self.dataDir, self.sid))["manifest.json"])
        second = json.loads(readZip(exportCourse(self.db, self.dataDir, self.sid))["manifest.json"])
        self.assertEqual(first["courseId"], second["courseId"])
        self.assertEqual(first["fingerprint"], second["fingerprint"])

    def testMissingArtifactIsClearedWithAWarning(self):
        import shutil
        shutil.rmtree(self.dataDir / "artifacts" / self.seed["art"])
        path = exportCourse(self.db, self.dataDir, self.sid)
        manifest = json.loads(readZip(path)["manifest.json"])
        self.assertIn("missing", " ".join(manifest["warnings"]))
        self.assertEqual(manifest["counts"]["assets"], 0)


class TestMissingRows(unittest.TestCase):

    def testAPageThatPointsAtADeletedQuestionStillExportsAndImports(self):
        db, dataDir = makeDb(self)
        seed = seedCourse(db, dataDir)
        db.execute("DELETE FROM questions WHERE id='qqqq000000000001'")
        db.execute("DELETE FROM exercises WHERE id='xxxx000000000001'")
        path = exportCourse(db, dataDir, seed["spaceId"])
        manifest = json.loads(readZip(path)["manifest.json"])
        self.assertIn("left out", " ".join(manifest["warnings"]))
        other, otherData = makeDb(self)
        result = importCourse(other, otherData, path, "copy")
        self.assertEqual(result["units"], 2)


class TestRoundTrip(unittest.TestCase):

    def setUp(self):
        self.db, self.dataDir = makeDb(self)
        self.seed = seedCourse(self.db, self.dataDir)
        self.sid = self.seed["spaceId"]
        self.package = exportCourse(self.db, self.dataDir, self.sid)

    def testImportCopyThenExportGivesTheSameCourse(self):
        other, otherData = makeDb(self)
        result = importCourse(other, otherData, self.package, "copy")
        self.assertEqual(result["mode"], "copy")
        again = exportCourse(other, otherData, result["spaceId"])
        before = readZip(self.package)
        after = readZip(again)
        self.assertEqual(before["course.json"], after["course.json"])
        beforeAssets = assetNames(before)
        self.assertEqual(beforeAssets, assetNames(after))
        for name in beforeAssets:
            self.assertEqual(before[name], after[name])
        self.assertEqual(json.loads(before["manifest.json"])["fingerprint"],
                         json.loads(after["manifest.json"])["fingerprint"])

    def testImportedCourseWorksWithoutTheSenderData(self):
        other, otherData = makeDb(self)
        result = importCourse(other, otherData, self.package, "copy")
        sid = result["spaceId"]
        units = other.all("SELECT * FROM units WHERE space_id=? ORDER BY position", (sid,))
        self.assertEqual(len(units), 2)
        self.assertEqual(units[0]["status"], "ready")
        page = json.loads(units[0]["page_json"])
        block = page["sections"][0]["steps"][0]["blocks"][2]
        qid = block["question"]["id"]
        row = other.one("SELECT * FROM questions WHERE id=?", (qid,))
        self.assertIsNotNone(row)
        self.assertEqual(row["space_id"], sid)
        self.assertEqual(other.one("SELECT COUNT(*) n FROM concepts WHERE space_id=?", (sid,))["n"], 2)
        self.assertEqual(other.one("SELECT COUNT(*) n FROM concept_edges WHERE space_id=?", (sid,))["n"], 1)
        self.assertEqual(other.one("SELECT COUNT(*) n FROM exercises WHERE space_id=?", (sid,))["n"], 1)
        self.assertEqual(other.one("SELECT COUNT(*) n FROM mastery")["n"], 0)
        self.assertEqual(other.one("SELECT COUNT(*) n FROM messages")["n"], 0)
        #the artifact files are in the store of the receiver
        visual = page["sections"][0]["steps"][0]["blocks"][1]["visual"]
        self.assertEqual(visual["artifact"]["files"], ["plot.png"])
        self.assertTrue((otherData / "artifacts" / visual["artifact"]["hash"] / "plot.png").is_file())
        #no database id of the sender is reused
        self.assertEqual(other.one("SELECT COUNT(*) n FROM units WHERE id='unitaaaaaaaaaa01'")["n"], 0)

    def testSecondCopyHasANewIdAndATitleNumber(self):
        other, otherData = makeDb(self)
        one = importCourse(other, otherData, self.package, "copy")
        two = importCourse(other, otherData, self.package, "copy")
        self.assertNotEqual(one["spaceId"], two["spaceId"])
        self.assertEqual(one["title"], "Reinforcement learning basics")
        self.assertEqual(two["title"], "Reinforcement learning basics (2)")


class TestInspect(unittest.TestCase):

    def setUp(self):
        self.db, self.dataDir = makeDb(self)
        self.seed = seedCourse(self.db, self.dataDir)
        self.package = exportCourse(self.db, self.dataDir, self.seed["spaceId"])

    def testPreviewShowsContentChecksAndConflicts(self):
        found = inspectPackage(self.package, self.db)
        self.assertTrue(found["ok"])
        preview = found["preview"]
        self.assertEqual(preview["title"], "Reinforcement learning basics")
        self.assertEqual(preview["counts"]["units"], 2)
        self.assertTrue(preview["verification"]["hashesOk"])
        self.assertEqual(len(preview["conflicts"]), 1)
        self.assertEqual(preview["conflicts"][0]["spaceId"], self.seed["spaceId"])
        self.assertIn("same course id", preview["conflicts"][0]["reasons"])

    def testInspectWritesNothing(self):
        before = self.db.one("SELECT COUNT(*) n FROM spaces")["n"]
        inspectPackage(self.package, self.db)
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM spaces")["n"], before)

    def testNoConflictInAFreshLibrary(self):
        other, otherData = makeDb(self)
        found = inspectPackage(self.package, other)
        self.assertEqual(found["preview"]["conflicts"], [])

    def testGarbageFileGivesAClearError(self):
        path = tempDir(self) / "x.lacourse"
        path.write_bytes(b"this is not a zip")
        found = inspectPackage(str(path))
        self.assertFalse(found["ok"])
        self.assertIn("not a course package", found["errors"][0])

    def testMissingFileGivesAnError(self):
        found = inspectPackage("/nonexistent/file.lacourse")
        self.assertFalse(found["ok"])

    def testTamperedCourseJsonIsCaught(self):
        files = readZip(self.package)
        edited = files["course.json"].replace(b"Reinforcement", b"Reinforcemxnt")
        path = str(tempDir(self) / "t.lacourse")
        tampered(self.package, path, "course.json", edited)
        found = inspectPackage(path)
        self.assertFalse(found["ok"])
        self.assertIn("integrity", found["errors"][0])
        self.assertIn("course.json", found["errors"][1])

    def testTamperedAssetIsCaught(self):
        files = readZip(self.package)
        asset = ""
        for name in files:
            if name.startswith("assets/"):
                asset = name
        path = str(tempDir(self) / "t.lacourse")
        tampered(self.package, path, asset, b"other bytes")
        found = inspectPackage(path)
        self.assertFalse(found["ok"])
        self.assertIn("integrity", found["errors"][0])

    def testNewerVersionsAreRefusedWithAClearMessage(self):
        files = readZip(self.package)
        manifest = json.loads(files["manifest.json"])
        manifest["packageVersion"] = 9
        path = str(tempDir(self) / "t.lacourse")
        tampered(self.package, path, "manifest.json", json.dumps(manifest).encode())
        found = inspectPackage(path)
        self.assertIn("Update Learn Anything", found["errors"][0])
        manifest["packageVersion"] = 1
        manifest["schemaVersion"] = 5
        tampered(self.package, path, "manifest.json", json.dumps(manifest).encode())
        self.assertIn("schema version 5", inspectPackage(path)["errors"][0])


if __name__ == "__main__":
    unittest.main()
