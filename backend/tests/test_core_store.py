#tests for the database, its migrations, the job runner and the coordination helpers
import asyncio
import sqlite3
import time
import unittest
from unittest import mock

from testing import tempFolder

from learnanything.core import coord
from learnanything.core.ids import newId
from learnanything.core.ids import now
from learnanything.core.jobs import JobRunner
from learnanything.db import Database
from learnanything.db import migrations


class TestMigrations(unittest.TestCase):

    #a database made before modules upgrades cleanly and keeps its spaces
    def testUpgradeFromVersion2KeepsOldSpaces(self):
        path = tempFolder(self) / "old.db"
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA foreign_keys=ON")
        for i in range(2):
            conn.executescript("BEGIN;" + migrations.migrationScripts[i] + f"; PRAGMA user_version = {i + 1}; COMMIT;")
        t = time.time()
        sql = "INSERT INTO spaces(id,title,goal,profile_json,created_at,updated_at) VALUES ('old1','Old','x','{}',?,?)"
        conn.execute(sql, (t, t))
        conn.commit()
        conn.close()
        db = Database(path)
        self.assertEqual(db.one("PRAGMA user_version")["user_version"], len(migrations.migrationScripts))
        names = set()
        for row in db.all("SELECT name FROM sqlite_master WHERE type='table'"):
            names.add(row["name"])
        self.assertTrue({"units", "goals", "step_events", "exercises", "exercise_attempts"} <= names)
        columns = []
        for row in db.all("PRAGMA table_info(concepts)"):
            columns.append(row["name"])
        self.assertIn("unit_id", columns)
        self.assertEqual(db.all("PRAGMA foreign_key_check"), [])
        self.assertEqual(db.one("SELECT title FROM spaces WHERE id='old1'")["title"], "Old")

    #a failed migration leaves nothing half applied
    def testFailedMigrationRollsBack(self):
        path = tempFolder(self) / "x.db"
        Database(path).close()
        bad = "CREATE TABLE half_done(x); CREATE TABLE this is not sql;"
        scripts = list(migrations.migrationScripts)
        scripts.append(bad)
        with mock.patch.object(migrations, "migrationScripts", scripts):
            with self.assertRaises(sqlite3.OperationalError):
                Database(path)
        conn = sqlite3.connect(path)
        self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], len(scripts) - 1)
        count = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='half_done'").fetchone()[0]
        self.assertEqual(count, 0)
        conn.close()


class TestDatabase(unittest.TestCase):

    def setUp(self):
        self.db = Database(tempFolder(self) / "d.db")
        self.addCleanup(self.db.close)

    #meta values and events are stored, old method names still work
    def testMetaAndEvents(self):
        self.assertIsNone(self.db.getMeta("missing"))
        self.assertEqual(self.db.getMeta("missing", "x"), "x")
        self.db.setMeta("k", "1")
        self.db.setMeta("k", "2")
        self.assertEqual(self.db.getMeta("k"), "2")
        self.db.logEvent(None, "test", {"a": 1})
        row = self.db.one("SELECT kind, payload_json FROM events WHERE kind='test'")
        self.assertEqual(row["payload_json"], '{"a": 1}')

    #a transaction that fails changes nothing
    def testTransactionRollsBack(self):
        with self.assertRaises(ValueError):
            with self.db.tx() as conn:
                conn.execute("INSERT INTO meta(key, value) VALUES ('t', 'v')")
                raise ValueError("stop")
        self.assertIsNone(self.db.getMeta("t"))
        self.assertIs(self.db.connection(), self.db.connection())

    #ids are short and unique
    def testIds(self):
        self.assertEqual(len(newId()), 16)
        self.assertNotEqual(newId(), newId())
        self.assertGreater(now(), 0)


class TestJobs(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.db = Database(tempFolder(self) / "j.db")
        self.jobs = JobRunner(self.db)
        self.jobs.start()

    async def asyncTearDown(self):
        await self.jobs.stop()
        self.db.close()

    #a job runs, reports progress and ends done, a failing job ends failed
    async def testJobsRunAndFail(self):
        seen = []

        async def good(handle):
            handle.progress(0.5, "half")
            seen.append(handle.cancelled())

        async def bad(handle):
            raise RuntimeError("broken")

        goodId = self.jobs.addJob("test", good)
        badId = self.jobs.addJob("test", bad, spaceId=None)
        await self.jobs.drain()
        self.assertEqual(seen, [False])
        self.assertEqual(self.db.one("SELECT status FROM jobs WHERE id=?", (goodId,))["status"], "done")
        row = self.db.one("SELECT status, error FROM jobs WHERE id=?", (badId,))
        self.assertEqual(row["status"], "failed")
        self.assertEqual(row["error"], "broken")

    #a cancelled job never runs and side tasks are waited for
    async def testCancelledJobAndSideTask(self):
        ran = []

        async def job(handle):
            ran.append("job")

        async def side():
            ran.append("side")

        jobId = self.jobs.addJob("test", job)
        self.db.execute("UPDATE jobs SET status='cancelled' WHERE id=?", (jobId,))
        self.jobs.spawn(side())
        await self.jobs.drain()
        self.assertEqual(ran, ["side"])


class TestCoord(unittest.IsolatedAsyncioTestCase):

    #the hash ignores bookkeeping keys
    async def testSectionHash(self):
        section = {"title": "A", "steps": [{"id": "s1"}]}
        busy = dict(section)
        busy["status"] = "writing"
        self.assertEqual(coord.sectionHash(section), coord.sectionHash(busy))
        changed = dict(section)
        changed["title"] = "B"
        self.assertNotEqual(coord.sectionHash(section), coord.sectionHash(changed))

    #the next step id comes after the page, its counter and the step events
    async def testNextStepId(self):
        db = Database(tempFolder(self) / "c.db")
        self.addCleanup(db.close)
        page = {"sections": [{"steps": [{"id": "s3"}, {"id": "x"}]}], "next_step": 2}
        self.assertEqual(coord.nextStepId(db, page, "u1"), 4)
        self.assertEqual(coord.nextStepId(db, None, "u1"), 1)

    #foreground work makes the app busy, touch resets the idle clock
    async def testActivity(self):
        activity = coord.Activity()
        self.assertFalse(activity.isBusy())
        async with activity.foreground("ai"):
            self.assertTrue(activity.isBusy())
            self.assertEqual(activity.kinds(), ["ai"])
            self.assertTrue(activity.shouldYield())
        self.assertFalse(activity.isBusy())
        activity.touch()
        self.assertFalse(activity.idleFor(5))


if __name__ == "__main__":
    unittest.main()
