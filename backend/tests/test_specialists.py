#tests for the maths specialist routing, the fallback, the collaboration log and the specialists endpoint
import asyncio
import copy
import unittest
from types import SimpleNamespace
from unittest import mock

from test_assistants_api import addModule
from testing import AppTestCase
from testing import lowMemoryOff

from learnanything import app as appModule
from learnanything.ai.errors import StructuredOutputError
from learnanything.assistants import specialists
from learnanything.assistants.load import loadProfiles
from learnanything.mathbuzz import guard


#the real profiles with specialist models on three subjects
def specialistProfiles():
    profiles = copy.deepcopy(loadProfiles())
    for profileId, model in (("maths", "mathbuzz-tiny-maths"), ("statistics", "mathbuzz-tiny-stats"),
                             ("physics", "mathbuzz-tiny-physics")):
        profiles[profileId]["model"] = model
        profiles[profileId].pop("modelRoles", None)
    return profiles


def fakePick(primary, secondary=None, scores=None):
    return {"primary": primary, "secondary": secondary, "overlay": None, "method": "blend", "scores": scores or {}}


class TestSpecialists(AppTestCase, unittest.TestCase):

    def setUp(self):
        lowMemoryOff(self)
        self.profiles = specialistProfiles()
        self.enterContext(mock.patch.object(specialists, "loadProfiles", lambda: self.profiles))
        self.enterContext(mock.patch.object(appModule, "apiAreas",
                                            appModule.apiAreas + ("learnanything.api.assistants",)
                                            if "learnanything.api.assistants" not in appModule.apiAreas
                                            else appModule.apiAreas))
        self.enterContext(mock.patch.object(guard, "canRunModel", lambda: (True, "ok")))
        self.startApp()
        self.db = self.client.app.state.ctx.db
        addModule(self.db, "m1", "maths and statistics", units=["Probability and statistics", "Algebra"])
        self.router = SimpleNamespace(installed=["mathbuzz-tiny-maths:latest", "mathbuzz-tiny-stats"],
                                      status="ready")
        self.ctx = SimpleNamespace(db=self.db, router=self.router)
        self.calls = []

    def pick(self, pick):
        return mock.patch.object(specialists, "choiceForModule", lambda db, moduleId: pick)

    def run_(self, role, target, failing=(), scoreText=None, unitId=None):
        async def call(route):
            self.calls.append(route)
            if route and route[0] in failing:
                raise StructuredOutputError("bad json")
            return {"route": route}
        return asyncio.run(specialists.runSpecialist(self.ctx, "m1", role, target, ["qwen3:1.7b"], call, unitId,
                                                     scoreText))

    def events(self):
        return specialists.readEvents(self.db, "m1")

    def testSingleSpecialist(self):
        with self.pick(fakePick("maths", None, {"maths": 20})):
            out = self.run_("outline", {"id": "u1", "title": "Algebra"})
        self.assertEqual(out["route"], ["mathbuzz-tiny-maths"])
        event = self.events()[0]
        self.assertEqual((event["specialist"], event["outcome"], event["role"]), ("maths", "ok", "outline"))
        self.assertEqual(event["model"], "mathbuzz-tiny-maths")
        self.assertEqual(event["target"]["id"], "u1")

    def testNoSpecialistInstalledUsesDefault(self):
        self.router.installed = ["qwen3:1.7b"]
        with self.pick(fakePick("maths", None, {"maths": 20})):
            out = self.run_("outline", {"id": "u1", "title": "Algebra"})
        self.assertEqual(out["route"], ["qwen3:1.7b"])
        self.assertEqual(self.events(), [])

    def testBlendAssignsUnitsByKeyword(self):
        self.router.installed.append("mathbuzz-tiny-physics")
        scores = {"maths": 20, "statistics": 12, "physics": 9}
        members = None
        with self.pick(fakePick("maths", "statistics", scores)):
            members = specialists.moduleTeam(self.db, "m1", self.router.installed, self.profiles)
        self.assertEqual([m["id"] for m in members], ["maths", "statistics", "physics"])
        stats = specialists.bestMember(members, "Probability, mean, variance and standard deviation", self.profiles)
        maths = specialists.bestMember(members, "Solving quadratic equations in algebra", self.profiles)
        self.assertEqual(stats["id"], "statistics")
        self.assertEqual(maths["id"], "maths")

    def testThreeWhenAllSpecialistsElseTwo(self):
        scores = {"maths": 20, "statistics": 12, "physics": 9}
        pick = fakePick("maths", "statistics", scores)
        self.assertEqual(specialists.team(pick, self.profiles), ["maths", "statistics", "physics"])
        plain = copy.deepcopy(self.profiles)
        del plain["physics"]["model"]
        self.assertEqual(specialists.team(pick, plain), ["maths", "statistics"])

    def realProfiles(self):
        profiles = copy.deepcopy(loadProfiles())
        for profileId, model in (("calculus", "mathbuzz-tiny-calculus"),
                                 ("linear-algebra", "mathbuzz-tiny-linear-algebra")):
            profiles[profileId]["model"] = model
            profiles[profileId]["modelRoles"] = ["tutor", "summary"]
        return profiles

    def testMlRequestTeamHasCalculusAndLinearAlgebra(self):
        from learnanything.assistants.select import pickProfile
        profiles = self.realProfiles()
        request = "Calculus and linear algebra for machine learning: derivatives, gradients, matrices and eigenvectors"
        pick = pickProfile(request, "", ["Introduction to Derivatives", "Matrices"], [], profiles=profiles,
                           mathsOnly=True)
        members = specialists.team(pick, profiles)
        self.assertIn("calculus", members)
        self.assertIn("linear-algebra", members)
        installed = ["mathbuzz-tiny-calculus", "mathbuzz-tiny-linear-algebra"]
        team = [{"id": i, "name": i, "model": profiles[i]["model"]} for i in members
                if profiles[i].get("model") in installed]
        self.assertEqual(specialists.bestMember(team, "Introduction to Derivatives", profiles)["id"], "calculus")

    def testSectionUsesDefaultModelTutorUsesSpecialist(self):
        self.profiles["maths"]["modelRoles"] = ["tutor", "summary"]
        with self.pick(fakePick("maths", None, {"maths": 20})):
            out = self.run_("section", {"id": "u1", "title": "Algebra"})
            tutor = self.run_("tutor", {"id": "u1", "title": "Algebra"})
        self.assertEqual(out["route"], ["qwen3:1.7b"])
        self.assertEqual(tutor["route"], ["mathbuzz-tiny-maths"])
        first = self.events()[0]
        self.assertEqual((first["specialist"], first["outcome"], first["model"]), ("maths", "ok", "qwen3:1.7b"))
        self.assertEqual(first["note"], "default model for section")

    def testFallbackRecordedAndHandoff(self):
        with self.pick(fakePick("maths", "statistics", {"maths": 20, "statistics": 12})):
            self.run_("outline", {"id": "u1", "title": "Algebra equations"}, unitId="u1")
            out = self.run_("section", {"id": "u1/s1", "title": "Spread", "unit": {"id": "u1", "title": "Algebra"}},
                            failing=("mathbuzz-tiny-stats",), scoreText="Probability variance standard deviation",
                            unitId="u1")
        self.assertEqual(out["route"], ["qwen3:1.7b"])
        self.assertEqual(self.calls[-2:], [["mathbuzz-tiny-stats"], ["qwen3:1.7b"]])
        events = self.events()
        self.assertEqual([e["outcome"] for e in events], ["ok", "fallback"])
        self.assertIn("bad json", events[1]["note"])
        self.assertEqual(events[1]["handoff"], "outline by maths to section by statistics")

    def testLowMemorySkipsSpecialist(self):
        with self.pick(fakePick("maths", None, {"maths": 20})):
            with mock.patch.object(guard, "canRunModel", lambda: (False, "low memory")):
                out = self.run_("outline", {"id": "u1", "title": "Algebra"})
        self.assertEqual(out["route"], ["qwen3:1.7b"])
        self.assertEqual(self.calls, [["qwen3:1.7b"]])
        event = self.events()[0]
        self.assertEqual((event["specialist"], event["outcome"]), ("maths", "fallback"))
        self.assertEqual(event["note"], "skipped: low memory")

    def testBothFailRecordsFailed(self):
        async def call(route):
            raise StructuredOutputError("nope")
        with self.pick(fakePick("maths", None, {"maths": 20})):
            with self.assertRaises(StructuredOutputError):
                asyncio.run(specialists.runSpecialist(self.ctx, "m1", "outline", {"id": "u1", "title": "x"},
                                                      ["qwen3:1.7b"], call))
        self.assertEqual(self.events()[0]["outcome"], "failed")

    def testDefaultModelEventRecordsRealTime(self):
        self.profiles["maths"]["modelRoles"] = ["tutor", "summary"]

        async def slowCall(route):
            await asyncio.sleep(0.02)
            return {"route": route}
        with self.pick(fakePick("maths", None, {"maths": 20})):
            out = asyncio.run(specialists.runSpecialist(self.ctx, "m1", "section", {"id": "u1", "title": "Algebra"},
                                                        ["qwen3:1.7b"], slowCall, "u1"))
        self.assertEqual(out["route"], ["qwen3:1.7b"])
        event = self.events()[0]
        self.assertEqual((event["outcome"], event["note"]), ("ok", "default model for section"))
        self.assertGreaterEqual(event["ms"], 15)

    def testCollapseConsecutiveRepeats(self):
        from learnanything.api.assistants import collapseEvents
        target = {"id": "u1/s1", "title": "Spread"}
        other = {"id": "u1/s2", "title": "Mean"}
        events = [
            {"specialist": "maths", "role": "section", "target": target, "outcome": "ok", "ms": 1, "note": "a"},
            {"specialist": "maths", "role": "section", "target": target, "outcome": "ok", "ms": 2, "note": "b"},
            {"specialist": "maths", "role": "section", "target": target, "outcome": "ok", "ms": 3, "note": "c"},
            {"specialist": "maths", "role": "section", "target": target, "outcome": "failed", "ms": 4, "note": "d"},
            {"specialist": "maths", "role": "section", "target": other, "outcome": "ok", "ms": 5, "note": "e"},
            {"specialist": "maths", "role": "section", "target": target, "outcome": "ok", "ms": 6, "note": "f"},
        ]
        collapsed = collapseEvents(events)
        summary = []
        for e in collapsed:
            summary.append((e["target"]["id"], e["outcome"], e["count"]))
        self.assertEqual(summary, [("u1/s1", "ok", 3), ("u1/s1", "failed", 1), ("u1/s2", "ok", 1), ("u1/s1", "ok", 1)])
        self.assertEqual(collapsed[0]["ms"], 3)
        self.assertEqual(collapsed[0]["note"], "c")
        self.assertEqual(events[0].get("count"), None)

    def testEndpointShape(self):
        self.client.app.state.ctx.router.installed = ["mathbuzz-tiny-maths"]
        with mock.patch("learnanything.api.assistants.specialists.loadProfiles", lambda: self.profiles):
            specialists.addEvent(self.db, "m1", {"at": 1.0, "specialist": "maths", "model": "mathbuzz-tiny-maths",
                                                 "role": "outline", "target": {"id": "u1", "title": "A"}, "ms": 5,
                                                 "outcome": "ok", "note": ""})
            response = self.client.get("/api/spaces/m1/specialists")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(set(body), {"specialists", "events"})
        #only this module's team comes back, with its part
        with self.pick(fakePick("maths", "statistics", {"maths": 20, "statistics": 12})):
            with mock.patch("learnanything.api.assistants.specialists.loadProfiles", lambda: self.profiles):
                body = self.client.get("/api/spaces/m1/specialists").json()
        self.assertEqual([(i["id"], i["role"], i["installed"]) for i in body["specialists"]],
                         [("maths", "primary", True), ("statistics", "secondary", False)])
        self.assertEqual(set(body["specialists"][0]), {"id", "name", "model", "role", "installed"})
        self.assertEqual(body["events"][0]["specialist"], "maths")
        self.assertEqual(self.client.get("/api/spaces/nope/specialists").status_code, 404)


if __name__ == "__main__":
    unittest.main()
