#untrusted packages, traversal, links, zip bombs, forged content, limits, upgrades, replace, atomic import
import json
import os
import unittest
import zipfile
from unittest import mock

from sharingtesting import craftPackage
from sharingtesting import makeDb
from sharingtesting import marker
from sharingtesting import readZip
from sharingtesting import seedCourse
from sharingtesting import tempDir
from sharingtesting import tinyCourse
from sharingtesting import writeZip

from learnanything.sharing import ShareError
from learnanything.sharing import exportCourse
from learnanything.sharing import importCourse
from learnanything.sharing import inspectPackage
from learnanything.sharing import common
from learnanything.sharing import upgrade


class Base(unittest.TestCase):

    def setUp(self):
        self.db, self.dataDir = makeDb(self)
        self.folder = tempDir(self)

    #a path for a package file
    def pathFor(self, name="p.lacourse"):
        return str(self.folder / name)

    #the errors of inspecting a package
    def errors(self, path):
        found = inspectPackage(path)
        self.assertFalse(found["ok"], found)
        return " | ".join(found["errors"])

    #nothing was written to the database or the artifact store
    def assertNothingImported(self):
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM spaces")["n"], 0)
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM units")["n"], 0)


class TestArchiveAttacks(Base):

    def testTraversalNamesAreRefused(self):
        for name in ("../evil.txt", "/etc/passwd", "assets/../../x.png", "assets\\x.png", "a/b/c.json"):
            path = self.pathFor()
            craftPackage(path, tinyCourse(), extraFiles={name: b"x"})
            text = self.errors(path)
            self.assertTrue("Unsafe" in text or "not part of a course" in text, (name, text))

    def testSymlinkEntryIsRefused(self):
        path = self.pathFor()
        hashed = "a" * 64
        files = craftPackage(path, tinyCourse())
        files["assets/" + hashed + ".png"] = b"/etc/passwd"
        writeZip(path, files, {"assets/" + hashed + ".png": 0o120777})
        self.assertIn("link", self.errors(path))

    def testFolderEntryAndDuplicatesAreRefused(self):
        path = self.pathFor()
        craftPackage(path, tinyCourse())
        with zipfile.ZipFile(path, "a") as zf:
            zf.writestr("course.json", b"{}")
        self.assertIn("twice", self.errors(path))

    def testUnlistedAndMissingFilesAreRefused(self):
        path = self.pathFor()
        craftPackage(path, tinyCourse(), extraFiles={"assets/" + "b" * 64 + ".png": b"x"})
        text = self.errors(path)
        self.assertIn("do not match its manifest", text)
        self.assertIn("not in the manifest", text)

    def testExecutableAndHtmlAssetsAreRefused(self):
        data = b"<html>"
        digest = common.sha256Bytes(data)
        path = self.pathFor()
        craftPackage(path, tinyCourse(), assets={f"assets/{digest}.exe": data})
        self.assertTrue(self.errors(path))
        craftPackage(path, tinyCourse(), assets={f"assets/{digest}.mp4": data})
        self.assertTrue(self.errors(path))

    def testZipBombIsStoppedByTheRatioLimit(self):
        bomb = b"\x00" * (8 * 1024 * 1024)
        digest = common.sha256Bytes(bomb)
        path = self.pathFor()
        craftPackage(path, tinyCourse(), assets={f"assets/{digest}.png": bomb})
        self.assertLess(os.path.getsize(path), 100000)
        self.assertIn("zip bomb", self.errors(path))

    def testHeaderThatLiesAboutSizeDoesNotHelpTheAttacker(self):
        bomb = b"\x00" * (4 * 1024 * 1024)
        digest = common.sha256Bytes(bomb)
        path = self.pathFor()
        craftPackage(path, tinyCourse(), assets={f"assets/{digest}.png": bomb})
        with mock.patch.dict(common.limits, {"fileBytes": 1024 * 1024, "entryRatio": 100000, "totalRatio": 100000}):
            self.assertIn("larger than the limit", self.errors(path))

    def testTotalSizeAndEntryCountLimits(self):
        path = self.pathFor()
        craftPackage(path, tinyCourse(), assets={"assets/" + "c" * 64 + ".png": b"abc"})
        with mock.patch.dict(common.limits, {"entries": 2}):
            self.assertIn("more than 2 files", self.errors(path))
        with mock.patch.dict(common.limits, {"packageBytes": 100}):
            self.assertIn("larger than the limit", self.errors(path))
        with mock.patch.dict(common.limits, {"totalBytes": 10}):
            self.assertIn("unpack", self.errors(path))

    def testBadManifestShapes(self):
        path = self.pathFor()
        craftPackage(path, tinyCourse(), manifestExtra={"format": "scorm"})
        self.assertIn("wrong format", self.errors(path))
        craftPackage(path, tinyCourse(), manifestExtra={"courseId": "../../x"})
        self.assertIn("manifest is not valid", self.errors(path))
        writeZip(path, {"course.json": b"{}"})
        self.assertIn("no manifest.json", self.errors(path))


class TestContentAttacks(Base):

    def testBadJsonAndConstants(self):
        path = self.pathFor()
        files = craftPackage(path, tinyCourse())
        for body in (b"{not json", b'{"schemaVersion": NaN}', b"[]"):
            craftPackage(path, tinyCourse())
            manifest = json.loads(files["manifest.json"])
            records = manifest["files"]
            records[0]["sha256"] = common.sha256Bytes(body)
            records[0]["size"] = len(body)
            manifest["fingerprint"] = common.fingerprintOf(records)
            writeZip(path, {"manifest.json": json.dumps(manifest).encode(), "course.json": body})
            self.assertTrue(self.errors(path))

    def testDeepNestingIsRefused(self):
        course = tinyCourse()
        deep = {}
        node = deep
        for i in range(60):
            node["x"] = {}
            node = node["x"]
        course["units"][0]["page"]["sections"][0]["slots"] = deep
        path = self.pathFor()
        craftPackage(path, course)
        self.assertIn("deeply", self.errors(path))

    def testInvalidStructureGivesClearLocations(self):
        course = tinyCourse()
        course["units"][0]["page"]["sections"][0]["kind"] = "evil"
        del course["course"]["title"]
        path = self.pathFor()
        craftPackage(path, course, manifestExtra={"title": "T"})
        text = self.errors(path)
        self.assertIn("not valid", text)
        self.assertIn("course.json", text)

    def testForgedIdsAndDanglingLinksAreRefused(self):
        course = tinyCourse()
        course["units"][0]["id"] = "../../etc"
        path = self.pathFor()
        craftPackage(path, course)
        self.assertIn("not valid", self.errors(path))
        course = tinyCourse()
        course["units"][0]["conceptIds"] = ["nope"]
        craftPackage(path, course)
        self.assertIn("inconsistent", self.errors(path))
        self.assertIn("missing concept", self.errors(path))

    def testUnknownFieldsAreNotCopiedIntoTheDatabase(self):
        course = tinyCourse()
        course["course"]["isAdmin"] = True
        course["units"][0]["page"]["sections"][0]["steps"] = []
        course["units"][0]["sql"] = "DROP TABLE units"
        path = self.pathFor()
        craftPackage(path, course)
        result = importCourse(self.db, self.dataDir, path, "copy")
        row = self.db.one("SELECT page_json, profile_json FROM units u JOIN spaces s ON s.id=u.space_id "
                          "WHERE s.id=?", (result["spaceId"],))
        self.assertNotIn("isAdmin", row["profile_json"])
        self.assertNotIn("DROP", row["page_json"])

    def testScriptTextStaysDataInTheDatabase(self):
        course = tinyCourse("<script>alert(1)</script>")
        path = self.pathFor()
        craftPackage(path, course, manifestExtra={"title": "x"})
        result = importCourse(self.db, self.dataDir, path, "copy")
        self.assertEqual(result["title"], "<script>alert(1)</script>")

    def testArtifactFileTypeAndHashChecks(self):
        data = b"png-bytes"
        digest = common.sha256Bytes(data)
        course = tinyCourse()
        flat = [["a.png", digest]]
        artId = common.sha256Bytes(common.canonicalJson(flat).encode())
        course["artifacts"] = [{"id": artId, "files": [{"name": "a.png", "sha256": digest, "size": len(data)}]}]
        course["units"][0]["page"]["sections"][0]["panel"] = {"kind": "artifact", "title": "t",
                                                               "artifact": {"hash": artId, "files": ["a.png"]}}
        path = self.pathFor()
        craftPackage(path, course, assets={f"assets/{digest}.png": data})
        self.assertTrue(inspectPackage(path)["ok"])
        course["artifacts"][0]["id"] = "d" * 64
        craftPackage(path, course, assets={f"assets/{digest}.png": data})
        self.assertIn("does not match its files", self.errors(path))
        course["artifacts"][0]["files"][0]["name"] = "a.exe"
        course["artifacts"][0]["id"] = artId
        craftPackage(path, course, assets={f"assets/{digest}.png": data})
        self.assertIn("not allowed", self.errors(path))


class TestUpgrade(Base):

    def testOlderSchemaGoesThroughTheChain(self):
        def stepOne(data):
            data["course"]["description"] = "added by upgrade"
            return data
        path = self.pathFor()
        craftPackage(path, tinyCourse())
        with mock.patch.object(common, "schemaVersion", 2):
            with mock.patch.dict(upgrade.upgradeSteps, {1: stepOne}):
                found = inspectPackage(path)
                self.assertTrue(found["ok"], found)
                self.assertEqual(found["preview"]["upgradedFrom"], 1)
                result = importCourse(self.db, self.dataDir, path, "copy")
        row = self.db.one("SELECT goal FROM spaces WHERE id=?", (result["spaceId"],))
        self.assertEqual(row["goal"], "added by upgrade")
        imported = self.db.one("SELECT upgraded_from, schema_version FROM course_imports")
        self.assertEqual(imported["upgraded_from"], 1)

    def testMissingUpgradeStepIsAClearError(self):
        path = self.pathFor()
        craftPackage(path, tinyCourse())
        with mock.patch.object(common, "schemaVersion", 3):
            with mock.patch.dict(upgrade.upgradeSteps, {}, clear=True):
                self.assertIn("no upgrade", self.errors(path))

    def testCurrentVersionNeedsNoUpgrade(self):
        path = self.pathFor()
        craftPackage(path, tinyCourse())
        self.assertIsNone(inspectPackage(path)["preview"]["upgradedFrom"])


class TestModesAndAtomicImport(Base):

    def setUp(self):
        super().setUp()
        self.seed = seedCourse(self.db, self.dataDir)
        self.sid = self.seed["spaceId"]
        self.package = exportCourse(self.db, self.dataDir, self.sid)

    def testModeMustBeExplicit(self):
        for mode in ("", "overwrite", "replace:", None, "copy2"):
            with self.assertRaises(ShareError):
                importCourse(self.db, self.dataDir, self.package, mode)
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM spaces")["n"], 1)

    def testCopyNeverTouchesTheExistingCourse(self):
        before = self.db.one("SELECT page_json FROM units WHERE id='unitaaaaaaaaaa01'")["page_json"]
        importCourse(self.db, self.dataDir, self.package, "copy")
        self.assertEqual(self.db.one("SELECT page_json FROM units WHERE id='unitaaaaaaaaaa01'")["page_json"], before)
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM mastery")["n"], 1)
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM spaces")["n"], 2)

    def testReplaceKeepsTheSpaceAndItsChatsButSwapsTheCourse(self):
        self.db.execute("UPDATE units SET title='Changed locally' WHERE id='unitaaaaaaaaaa01'")
        result = importCourse(self.db, self.dataDir, self.package, f"replace:{self.sid}")
        self.assertEqual(result["spaceId"], self.sid)
        self.assertEqual(result["replacedUnits"], 2)
        titles = []
        for r in self.db.all("SELECT title FROM units WHERE space_id=? ORDER BY position", (self.sid,)):
            titles.append(r["title"])
        self.assertEqual(titles, ["Rewards", "Returns"])
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM spaces")["n"], 1)
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM messages")["n"], 1)
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM documents")["n"], 1)
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM mastery")["n"], 0)
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM course_ids")["n"], 1)
        again = exportCourse(self.db, self.dataDir, self.sid)
        self.assertEqual(readZip(again)["course.json"], readZip(self.package)["course.json"])

    def testReplaceOfAMissingCourseFails(self):
        with self.assertRaises(ShareError) as ctx:
            importCourse(self.db, self.dataDir, self.package, "replace:nothere")
        self.assertEqual(ctx.exception.status, 404)

    def testFailedImportLeavesNothingBehind(self):
        other, otherData = makeDb(self)
        with mock.patch("learnanything.sharing.rows.writeSources", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                importCourse(other, otherData, self.package, "copy")
        self.assertEqual(other.one("SELECT COUNT(*) n FROM spaces")["n"], 0)
        self.assertEqual(other.one("SELECT COUNT(*) n FROM units")["n"], 0)
        self.assertEqual(other.one("SELECT COUNT(*) n FROM concepts")["n"], 0)
        self.assertEqual(other.one("SELECT COUNT(*) n FROM course_ids")["n"], 0)
        self.assertEqual(os.listdir(otherData / "tmp"), [])

    def testFailureAfterArtifactsWerePlacedRemovesThem(self):
        other, otherData = makeDb(self)
        real = other.tx

        class Failing:
            def __init__(self, inner):
                self.inner = inner

            def __enter__(self):
                return self.inner.__enter__()

            def __exit__(self, kind, exc, tb):
                self.inner.__exit__(kind, exc, tb)
                raise RuntimeError("commit failed")

        def failingTx(self):
            return Failing(real())

        with mock.patch.object(type(other), "tx", failingTx):
            with self.assertRaises(RuntimeError):
                importCourse(other, otherData, self.package, "copy")
        artifacts = otherData / "artifacts"
        left = []
        if artifacts.exists():
            for n in os.listdir(artifacts):
                if not n.startswith("."):
                    left.append(n)
        self.assertEqual(left, [])

    def testTamperedPackageImportsNothing(self):
        files = readZip(self.package)
        files["course.json"] = files["course.json"] + b" "
        path = self.pathFor()
        writeZip(path, files)
        other, otherData = makeDb(self)
        with self.assertRaises(ShareError) as ctx:
            importCourse(other, otherData, path, "copy")
        self.assertIn("integrity", ctx.exception.message)
        self.assertEqual(other.one("SELECT COUNT(*) n FROM spaces")["n"], 0)

    def testImportedCourseCarriesNoSenderPrivateText(self):
        other, otherData = makeDb(self)
        importCourse(other, otherData, self.package, "copy")
        for table in ("spaces", "units", "concepts", "questions", "exercises", "goals", "course_sources",
                      "course_imports"):
            for row in other.all(f"SELECT * FROM {table}"):
                self.assertNotIn(marker, json.dumps(row, default=str))


if __name__ == "__main__":
    unittest.main()
