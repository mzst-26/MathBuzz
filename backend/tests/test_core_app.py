#tests for the starlette app, its security, the legacy FastAPI adapter, the http helpers and the settings
import importlib.machinery
import json
import sys
import types
import unittest
from unittest import mock

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from testing import AppTestCase
from testing import makeClient
from testing import makeSettings
from testing import tempFolder
from testing import token

from learnanything import app as appModule
from learnanything.api.http import httpError
from learnanything.api.http import readJson
from learnanything.api.http import readQuery
from learnanything.config import loadSettings

noteSchema = {
    "type": "object",
    "properties": {"title": {"type": "string", "minLength": 1}, "pinned": {"type": "boolean", "default": False}},
    "required": ["title"],
    "additionalProperties": False,
}
limitSchema = {"type": "object", "properties": {"limit": {"type": "integer", "minimum": 1, "default": 10}}}


#a converted handler that echoes a checked json body
async def createNote(request):
    data, problem = await readJson(request, noteSchema)
    if problem is not None:
        return problem
    return JSONResponse({"note": data, "state": request.app.state.ctx is not None})


#a converted handler that reads a checked query string
async def listNotes(request):
    query, problem = readQuery(request, limitSchema)
    if problem is not None:
        return problem
    return JSONResponse(query)


#a converted handler that returns an error
async def missingNote(request):
    return httpError(404, f"Note {request.path_params['noteId']} not found")


#a converted handler that raises from deep code
async def raisingNote(request):
    raise HTTPException(409, "busy")


#a converted handler that crashes
async def brokenNote(request):
    raise RuntimeError("boom")


#a module made at run time that holds an api area
def fakeArea(name, routes=None):
    module = types.ModuleType(name)
    module.__spec__ = importlib.machinery.ModuleSpec(name, None)
    if routes is not None:
        module.routes = routes
    return module


class TestSecurity(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    #the api needs the token and a local host, state changes need the own origin
    def testTokenHostAndOrigin(self):
        app = self.client.app
        with TestClient(app, base_url="http://localhost") as anonymous:
            self.assertEqual(anonymous.get("/api/spaces").status_code, 401)
        with TestClient(app, base_url="http://evil.example", headers={"x-la-token": token}) as rebinding:
            self.assertEqual(rebinding.get("/api/spaces").status_code, 421)
        refused = self.client.post("/api/spaces", json={"title": "x"}, headers={"origin": "http://evil.example"})
        self.assertEqual(refused.status_code, 403)
        self.assertIn("default-src", refused.headers["content-security-policy"])
        allowed = self.client.post("/api/spaces", json={"title": "x"}, headers={"origin": "http://localhost:8765"})
        self.assertEqual(allowed.status_code, 200)

    #the page has the security headers and a strict token cookie
    def testPageHeadersAndCookie(self):
        page = self.client.get("/")
        self.assertIn("default-src 'self'", page.headers["content-security-policy"])
        self.assertEqual(page.headers["x-content-type-options"], "nosniff")
        self.assertEqual(page.headers["cross-origin-embedder-policy"], "require-corp")
        self.assertIn("la_token", page.headers.get("set-cookie", ""))
        self.assertIn("SameSite=strict", page.headers["set-cookie"])

    #an unknown api path is a json 404 and any other path is the app page
    def testUnknownApiRouteAndSpaFallback(self):
        missing = self.client.get("/api/nope")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json(), {"detail": "Not found"})
        self.assertEqual(missing.headers["cache-control"], "no-store")
        self.assertEqual(self.client.get("/spaces/abc").status_code, 200)
        self.assertEqual(self.client.post("/api/nope").status_code, 405)


class TestAreas(unittest.TestCase):

    #area routes come first and a crash in a handler gives the json 500
    def testAreaRoutes(self):
        routes = [Route("/api/notes", createNote, methods=["POST"]),
                  Route("/api/notes", listNotes, methods=["GET"]),
                  Route("/api/notes/{noteId}", missingNote, methods=["GET"]),
                  Route("/api/notes/{noteId}/busy", raisingNote, methods=["POST"]),
                  Route("/api/notes/{noteId}/broken", brokenNote, methods=["POST"])]
        converted = fakeArea("learnanything.api.testnotes", routes=routes)
        areas = ("learnanything.api.testnotes",) + appModule.apiAreas
        modules = {converted.__name__: converted}
        with mock.patch.dict(sys.modules, modules), mock.patch.object(appModule, "apiAreas", areas):
            client = makeClient(makeSettings(tempFolder(self)))
            with client:
                self.checkConverted(client)
                self.checkCrash(client)

    #the converted handlers validate, answer errors as json and keep the shapes
    def checkConverted(self, client):
        made = client.post("/api/notes", json={"title": "A"})
        self.assertEqual(made.json(), {"note": {"title": "A", "pinned": False}, "state": True})
        extra = client.post("/api/notes", json={"title": "A", "x": 1})
        self.assertEqual(extra.status_code, 422)
        self.assertEqual(extra.json()["detail"][0]["loc"], ["body"])
        broken = client.post("/api/notes", content=b"{not json", headers={"content-type": "application/json"})
        self.assertEqual(broken.json()["detail"][0]["type"], "json_invalid")
        self.assertEqual(client.post("/api/notes").status_code, 422)
        self.assertEqual(client.get("/api/notes?limit=3").json(), {"limit": 3})
        self.assertEqual(client.get("/api/notes").json(), {"limit": 10})
        bad = client.get("/api/notes?limit=zero")
        self.assertEqual(bad.json()["detail"][0]["loc"], ["query", "limit"])
        missing = client.get("/api/notes/n1")
        self.assertEqual((missing.status_code, missing.json()), (404, {"detail": "Note n1 not found"}))
        busy = client.post("/api/notes/n1/busy")
        self.assertEqual((busy.status_code, busy.json()), (409, {"detail": "busy"}))

    #a crash in a handler gives the json 500
    def checkCrash(self, client):
        safe = TestClient(client.app, base_url="http://localhost", headers={"x-la-token": token},
                          raise_server_exceptions=False)
        crashed = safe.post("/api/notes/n1/broken")
        self.assertEqual(crashed.status_code, 500)
        self.assertIn("Something went wrong", crashed.json()["detail"])


class TestSettings(unittest.TestCase):

    #the app never listens on the network and the files and environment are read
    def testRemoteBindIsRefused(self):
        folder = tempFolder(self)
        env = {"LA_HOST": "0.0.0.0", "LA_PORT": "9000", "LA_MODEL_TUTOR": "x:1b", "LA_FAKE_LLM": "yes"}
        settings = loadSettings(configFile=folder / "none.toml", env=env)
        self.assertEqual(settings.host, "127.0.0.1")
        self.assertEqual(settings.port, 9000)
        self.assertEqual(settings.models.tutor, "x:1b")
        self.assertTrue(settings.fakeLlm)
        (folder / "c.toml").write_text('port = 9100\nsection_parallel = 2\n[models]\nembed = "bge-m3"\n')
        second = loadSettings(configFile=folder / "c.toml", env={})
        self.assertEqual(second.port, 9100)
        self.assertEqual(second.sectionParallel, 2)
        self.assertEqual(second.models.embed, "bge-m3")
        json.dumps(vars(second.models))


if __name__ == "__main__":
    unittest.main()
