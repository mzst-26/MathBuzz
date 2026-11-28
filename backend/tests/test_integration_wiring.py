#tests for the v3 integration pass, tools and assistants wired into the app, the prompts and the pages
import json
import time
import unittest

from moduletesting import createModule
from moduletesting import dbOf
from moduletesting import waitReady
from testing import AppTestCase
from testing import tempFolder

from learnanything.ai.fake.provider import loadRegistry
from learnanything.ai.providers import ChatMessage
from learnanything.assistants.prompting import assistantRules
from learnanything.assistants.prompting import moduleProfile
from learnanything.assistants.prompting import toolProfile
from learnanything.assistants.prompting import withRules
from learnanything.assistants.toolref import knownTools
from learnanything.db import Database
from learnanything.modules.actions import StudentActions
from learnanything.modules.service import ModuleService
from learnanything.modules.toolvisuals import resolveArtifacts
from learnanything.modules.visuals import cleanVisual
from learnanything.tools.artifacts import mimeFor
from learnanything.tools.runner import ToolRunner
from learnanything.tools.service import ToolService
from learnanything.tutor.memstore import MemoryStore


#a database with one module space
def makeModuleDb(test, request="Learn organic chemistry: alkanes and isomers", extra=None):
    folder = tempFolder(test)
    db = Database(folder / "la.db")
    profile = {"module": True, "request": request}
    if extra:
        profile.update(extra)
    stamp = time.time()
    db.execute("INSERT INTO spaces(id, title, goal, profile_json, created_at, updated_at) VALUES (?,?,?,?,?,?)",
               ("m1", "Chemistry", request, json.dumps(profile), stamp, stamp))
    return db


class SettingsLike:

    def __init__(self, dataDir):
        self.dataDir = dataDir


class HolderLike:

    def __init__(self, dataDir, sandbox=None):
        self.settings = SettingsLike(dataDir)
        self.sandbox = sandbox


class ToolSandbox:

    def status(self):
        return {"mode": "sandbox", "detail": "code runs sandboxed"}

    def toolStatus(self):
        return {"mode": "none", "detail": "tool self test failed"}

    def wrapCommand(self, argv, workDir, readRoots, env):
        return None


class FakeTools:

    def __init__(self, block):
        self.block = block
        self.requests = []
        self.detected = True

    async def makeVisual(self, request, profile=None, context=None, timeout=25.0):
        self.requests.append(request)
        return self.block


class CtxLike:

    def __init__(self, db, tools):
        self.db = db
        self.tools = tools


class LearnerLike:

    def __init__(self):
        self.added = []

    def addMisconception(self, spaceId, conceptId, text, source):
        self.added.append(text)


class ActionsLike:

    def __init__(self, db):
        self.db = db
        self.learner = LearnerLike()


class TestToolsFramework(unittest.IsolatedAsyncioTestCase):

    #the file kinds of the second batch are served
    def testMimeTypes(self):
        for name in ("deck.apkg", "notes.md", "book.epub", "song.mid", "voice.wav", "page.html", "notes.docx"):
            self.assertIsNotNone(mimeFor(name), name)
        self.assertIsNone(mimeFor("run.exe"))

    #the profiles name tools by their framework ids, read from tool.json
    def testToolIdsComeFromManifests(self):
        self.assertIn("rlang", knownTools)
        self.assertIn("mol3d", knownTools)
        self.assertNotIn("r", knownTools)
        self.assertIn("molecule", knownTools["rdkit"]["actions"])

    #every call carries the data folder of the app
    def testRunnerKnowsTheDataDir(self):
        runner = ToolRunner(None, None, HolderLike("/tmp/la-data"))
        self.assertEqual(runner.dataDir(), "/tmp/la-data")
        bare = ToolRunner(None, None, object())
        self.assertEqual(bare.dataDir(), "")

    #the tools panel shows the tool sandbox status, not the exercise one
    async def testInfoReportsTheToolSandbox(self):
        folder = tempFolder(self)
        service = ToolService(folder / "data", None, HolderLike(folder, ToolSandbox()), searchPath=str(folder))
        service.detected = True
        info = await service.info()
        self.assertEqual(info["sandbox"]["mode"], "none")
        self.assertTrue(info["sandbox"]["toolHook"])
        await service.stop()

    #the demo mode answers tool picks and params
    def testDemoModeHasToolReplies(self):
        found = loadRegistry()
        self.assertIn("ToolPick", found)
        self.assertIn("ToolParams", found)


class TestAssistantPrompts(unittest.TestCase):

    #the rules of the module assistant go into the system message
    def testRulesIntoPrompts(self):
        db = makeModuleDb(self)
        profile = moduleProfile(db, "m1")
        self.assertIsNotNone(profile)
        for role in ("blueprint", "outline", "section", "tutor", "video", "creator", "improver"):
            block = assistantRules(db, "m1", role)
            self.assertIsInstance(block, str)
        section = assistantRules(db, "m1", "section")
        self.assertTrue(section)
        messages = [ChatMessage("system", "base"), ChatMessage("user", "hi")]
        joined = withRules(messages, section)
        self.assertTrue(joined[0].content.startswith("base\n\n"))
        self.assertEqual(len(joined), 2)
        self.assertEqual(withRules(messages, ""), messages)
        self.assertEqual(assistantRules(db, "nope", "section"), "")

    #the tool router gets the preferred tools of the module assistant
    def testToolProfile(self):
        db = makeModuleDb(self)
        profile = toolProfile(db, "m1", "tutor")
        self.assertTrue(profile["tools"])
        for ref in profile["tools"]:
            self.assertIn(ref["tool"], knownTools)

    #saving a profile never loses keys written elsewhere such as the assistant
    def testSaveProfileKeepsOtherKeys(self):
        db = makeModuleDb(self, extra={"assistant": {"auto": {"primary": "chemistry"}}, "subject": "chemistry"})
        holder = ActionsLike(db)
        ModuleService.saveProfile(holder, "m1", {"module": True, "request": "x", "build": {"state": "units"}})
        stored = json.loads(db.one("SELECT profile_json FROM spaces WHERE id='m1'")["profile_json"])
        self.assertEqual(stored["assistant"]["auto"]["primary"], "chemistry")
        self.assertEqual(stored["subject"], "chemistry")
        self.assertEqual(stored["build"]["state"], "units")

    #a wrong idea named by check my explanation becomes a misconception memory, unsure checks do not
    def testExplainCheckSavesMisconception(self):
        db = makeModuleDb(self)
        holder = ActionsLike(db)
        unit = {"id": "u1", "space_id": "m1"}
        step = {"id": "s1", "concept_id": None}
        samples = [{"wrong": "heavier things fall faster"}]
        StudentActions.recordMisconception(holder, unit, step, "heavier things fall faster", False, "not_yet",
                                           samples)
        StudentActions.recordMisconception(holder, unit, step, "mass changes speed", True, "not_yet",
                                           [{"wrong": "mass changes speed"}])
        items = MemoryStore(db).items("m1")
        texts = []
        for item in items:
            if item["kind"] == "misconception":
                texts.append(item["text"])
        self.assertEqual(texts, ["heavier things fall faster"])


class TestArtifactVisuals(unittest.IsolatedAsyncioTestCase):

    #an artifact visual of a draft is made by a tool once and becomes a page visual
    async def testResolveAndClean(self):
        db = makeModuleDb(self)
        block = {"kind": "artifact", "tool": "mol3d", "action": "render", "template": "molecule3d",
                 "params": {"molecule": "methane"}, "artifact": {"hash": "a" * 64, "files": ["spec.json"]}}
        tools = FakeTools(block)
        first = {"kind": "artifact", "title": "Methane", "caption": "", "request": "3D model of methane"}
        second = {"kind": "artifact", "title": "Ethane", "caption": "", "request": "3D model of ethane"}
        draft = {"panel": first, "steps": [{"blocks": [{"type": "visual", "visual": second}]}]}
        made = await resolveArtifacts(CtxLike(db, tools), {"space_id": "m1"}, draft)
        self.assertEqual(made, 1)
        self.assertEqual(tools.requests, ["3D model of methane"])
        self.assertEqual(second["kind"], "none")
        log = []
        visual = cleanVisual(first, log)
        self.assertEqual(visual["kind"], "artifact")
        self.assertEqual(visual["tool"], "mol3d")
        self.assertEqual(visual["artifact"]["files"], ["spec.json"])
        self.assertEqual(visual["toolParams"], {"molecule": "methane"})
        self.assertIsNone(cleanVisual({"kind": "artifact", "title": "x", "caption": ""}, log))

    #with no tool service the artifact visuals are dropped and nothing fails
    async def testNoToolsDropsArtifact(self):
        db = makeModuleDb(self)
        visual = {"kind": "artifact", "title": "x", "caption": "", "request": "draw it"}
        made = await resolveArtifacts(CtxLike(db, None), {"space_id": "m1"}, {"panel": visual})
        self.assertEqual(made, 0)
        self.assertEqual(visual["kind"], "none")


class TestAppWiring(unittest.TestCase, AppTestCase):

    def setUp(self):
        self.startApp()

    #the app starts the tool service and the blueprint stores the assistant pick
    def testToolsAndAssistantAtBlueprint(self):
        ctx = self.client.app.state.ctx
        self.assertIsNotNone(ctx.tools)
        moduleId = createModule(self.client, "Learn calculus: derivatives and integrals")
        waitReady(self.client, moduleId)
        row = dbOf(self.client).one("SELECT profile_json FROM spaces WHERE id=?", (moduleId,))
        profile = json.loads(row["profile_json"])
        self.assertIn("assistant", profile)
        self.assertIn("auto", profile["assistant"])
        response = self.client.post("/api/tools/suggest", json={"request": "plot the derivative", "moduleId": moduleId})
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
