#study mode sessions in the engagement area, the tutor summary and the do not disturb switch
import subprocess
import unittest

from learnanything import app as appModule
from learnanything.core.focus import focusCommand
from learnanything.core.focus import macOn
from learnanything.core.focus import setFocus
from learnanything.engagement import profileSummary
from learnanything.engagement import record
from learnanything.engagement import studySessions
from learnanything.engagement import studySummary
from learnanything.engagement import timeline
from test_engagement import seedDb
from testing import AppTestCase


#a pretend subprocess run that answers with fixed text and keeps the commands it was given
class FakeRun:

    def __init__(self, listed="", code=0):
        self.listed = listed
        self.code = code
        self.calls = []

    #the keyword options of subprocess.run are accepted and ignored
    def __call__(self, command, **options):
        self.calls.append(command)
        out = ""
        if command[:2] == ["shortcuts", "list"]:
            out = self.listed
        return subprocess.CompletedProcess(command, self.code, out, "")


#a which that finds every command
def findAll(name):
    return "/usr/bin/" + name


#a which that finds nothing
def findNone(name):
    return None


def session(focus="good", activeSec=1500, endedBy="learner"):
    return {"unitId": "u1", "unitTitle": "Q-learning", "plannedMin": 25, "activeSec": activeSec, "wallSec": 1700,
            "idleSec": 200, "pauses": 1, "sectionsReached": 3, "sectionsTotal": 6, "furthest": "The update",
            "goal": "Build an agent", "focus": focus, "endedBy": endedBy}


class TestStudySessions(unittest.TestCase):

    def setUp(self):
        self.db = seedDb(self, [("a", "Mean")])

    def testSessionIsStoredAndListedNewestFirst(self):
        self.assertTrue(record(self.db, "s1", "study", session()))
        record(self.db, "s1", "study", session(focus="low", activeSec=240, endedBy="idle"))
        found = studySessions(self.db, "s1")
        self.assertEqual(len(found), 2)
        self.assertEqual(found[0]["sectionsTotal"], 6)
        self.assertIn(found[0]["focus"], ["good", "low"])

    def testUnknownFocusBecomesOk(self):
        record(self.db, "s1", "study", session(focus="wild"))
        self.assertEqual(studySessions(self.db, "s1")[0]["focus"], "ok")

    def testSummaryForTheTutorCountsLowFocus(self):
        self.assertEqual(studySummary(self.db, "s1"), "")
        record(self.db, "s1", "study", session(focus="low", activeSec=240, endedBy="idle"))
        text = studySummary(self.db, "s1")
        self.assertIn("1 sessions", text)
        self.assertIn("low focus", text)
        self.assertIn("stopped after no activity", text)
        self.assertIn("Recent study", profileSummary(self.db, "s1"))

    def testTimelineReadsAsASentence(self):
        record(self.db, "s1", "study", session())
        lines = []
        for item in timeline(self.db, "s1"):
            lines.append(item["text"])
        self.assertIn("study: studied Q-learning for 25 min, 3 of 6 sections, good focus", lines)


class TestFocusSwitch(unittest.TestCase):

    def testMacNeedsBothShortcuts(self):
        run = FakeRun(listed="Other\n")
        result = setFocus(True, system="macos", which=findAll, run=run)
        self.assertFalse(result["ok"])
        self.assertIn(macOn, result["setup"])

    def testMacRunsTheShortcut(self):
        run = FakeRun(listed="Learn Anything Focus On\nLearn Anything Focus Off\n")
        result = setFocus(True, system="macos", which=findAll, run=run)
        self.assertTrue(result["ok"])
        self.assertEqual(run.calls[-1], ["shortcuts", "run", "Learn Anything Focus On"])

    def testLinuxUsesGsettingsAndUndoes(self):
        command, setup = focusCommand("linux", False, findAll, FakeRun())
        self.assertEqual(command[-1], "true")
        self.assertEqual(setup, "")
        command, setup = focusCommand("linux", True, findNone, FakeRun())
        self.assertIsNone(command)

    def testWindowsSaysWhatToDo(self):
        result = setFocus(True, system="windows", which=findAll, run=FakeRun())
        self.assertFalse(result["supported"])
        self.assertIn("Focus assist", result["setup"])

    def testFailedCommandIsReported(self):
        result = setFocus(False, system="linux", which=findAll, run=FakeRun(code=1))
        self.assertTrue(result["supported"])
        self.assertFalse(result["ok"])


class TestStudyApi(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()
        space = self.client.post("/api/spaces", json={"title": "RL", "goal": "Learn"}).json()
        self.base = f"/api/spaces/{space['id']}/engagement"

    def testPostThenList(self):
        posted = self.client.post(f"{self.base}/events", json={"kind": "study", "payload": session()})
        self.assertEqual(posted.status_code, 200)
        listed = self.client.get(f"{self.base}/study").json()
        self.assertEqual(listed["sessions"][0]["unitTitle"], "Q-learning")

    def testFocusRouteValidates(self):
        bad = self.client.post("/api/system/focus", json={"on": "yes"})
        self.assertEqual(bad.status_code, 422)
        self.assertIn("learnanything.api.focus", appModule.apiAreas)
