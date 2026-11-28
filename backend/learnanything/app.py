#the starlette app, its start and stop, the route table and the learn-anything command
import argparse
import asyncio
import html
import importlib
import importlib.util
import logging
import os
import threading
import time
import webbrowser

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.responses import FileResponse
from starlette.responses import HTMLResponse
from starlette.responses import JSONResponse
from starlette.routing import Mount
from starlette.routing import Route
from starlette.staticfiles import StaticFiles

from .ai.fake import FakeProvider
from .ai.providers import OllamaProvider
from .ai.providers import OpenAICompatProvider
from .ai.router import Router
from .api.http import httpExceptionHandler
from .api.http import serverErrorHandler
from .api.security import SecurityMiddleware
from .api.security import newToken
from .config import loadSettings
from .config import projectRoot
from .context import AppContext
from .core.jobs import JobRunner
from .db import Database

log = logging.getLogger("learnanything")
webDist = projectRoot / "web" / "dist"
#the modules that may hold api routes, in route order, a module that does not exist yet is skipped
apiAreas = (
    "learnanything.api.system",
    "learnanything.api.mathbuzz",
    "learnanything.api.spaces",
    "learnanything.api.documents",
    "learnanything.api.tutor",
    "learnanything.api.concepts",
    "learnanything.api.practice",
    "learnanything.api.modules",
    "learnanything.api.units",
    "learnanything.api.exercises",
    "learnanything.api.videos",
    "learnanything.api.refine",
    "learnanything.api.tools",
    "learnanything.api.install",
    "learnanything.api.assistants",
    "learnanything.api.voices",
    "learnanything.api.preferences",
    "learnanything.api.research",
    "learnanything.api.engagement",
    "learnanything.api.focus",
    "learnanything.api.media",
    "learnanything.api.orchestration",
    "learnanything.api.sharing",
    "learnanything.api.work",
    "learnanything.voice",
    "learnanything.voices.api",
)
#seconds per call of each schema in the demo, so the outline shows first and sections fill in one by one
demoDelays = {"ModuleBlueprint": 1.5, "UnitOutline": 0.7, "SectionDraft": 2.5, "CheatSheetDraft": 1.0,
              "QuestionSet": 1.0}
#the page shown when the web interface was never built
missingPage = ("<!doctype html><meta charset=utf-8><title>Learn Anything</title>"
               "<body style='font-family:system-ui;padding:3rem'><h1>Learn Anything</h1>"
               "<p>The web interface hasn't been built yet. Run <code>./start</code> (it builds it), "
               "or <code>cd web && npm install && npm run build</code>.</p>")


#a number from the environment, 0 when it is empty
def envNumber(name, default):
    text = os.environ.get(name, default)
    if not text:
        return 0.0
    return float(text)


#the model runtime the settings ask for, the fake one in demo mode
def makeProvider(settings):
    if settings.fakeLlm:
        fake = FakeProvider()
        #demo videos and module building wait a moment per call so the live progress can be seen
        fake.videoDelay = envNumber("LA_DEMO_VIDEO_DELAY", "0.8")
        scale = envNumber("LA_DEMO_BUILD_DELAY", "1")
        for title in demoDelays:
            if demoDelays[title] * scale > 0:
                fake.schemaDelays[title] = demoDelays[title] * scale
        return fake
    if settings.provider == "openai":
        return OpenAICompatProvider(settings.openaiBaseUrl, settings.openaiApiKey)
    return OllamaProvider(settings.ollamaUrl)


#the starlette routes of every api area
def areaParts():
    routes = []
    for path in apiAreas:
        if importlib.util.find_spec(path) is None:
            continue
        area = importlib.import_module(path)
        found = getattr(area, "routes", None)
        if isinstance(found, list):
            routes.extend(found)
    return routes


#pick up models the user installs while the app runs
async def refreshLoop(router):
    while True:
        if router.status == "ready":
            await asyncio.sleep(60)
        else:
            await asyncio.sleep(10)
        try:
            await router.refresh()
        except Exception:
            log.debug("model refresh failed", exc_info=True)


#starts and stops everything the app runs in the background, starlette uses it as the lifespan
class AppStarter:

    def __init__(self, settings, db, router, provider):
        self.settings = settings
        self.db = db
        self.router = router
        self.provider = provider
        self.app = None
        self.refresher = None

    #starlette calls this with the app and uses the result with async with
    def lifespan(self, app):
        self.app = app
        return self

    async def __aenter__(self):
        #imported here because these packages import the app context
        from .ingest.pipeline import Ingestor
        from .modules.scheduler import UnitScheduler
        from .refine.loop import Improver
        from .orchestrator.sandbox import Sandbox
        from .orchestrator.videos import VideoScheduler
        from .retrieval.search import Retriever
        from .tools.service import ToolService
        from .voices.service import TTSService
        settings = self.settings
        jobs = JobRunner(self.db)
        ctx = AppContext(settings, self.db, self.router, Retriever(self.db, self.router), jobs)
        self.app.state.ctx = ctx
        await self.router.refresh()
        jobs.start()
        #documents cut off by the last shutdown go back in the queue
        ingestor = Ingestor(ctx)
        for row in self.db.all("SELECT id FROM documents WHERE status IN ('queued','processing')"):
            ingestor.submit(row["id"])
        self.refresher = asyncio.create_task(refreshLoop(self.router))
        #the os sandbox for exercise code runs its self tests now
        ctx.sandbox = Sandbox(settings.dataDir, settings.dbPath())
        jobs.spawn(ctx.sandbox.ready())
        #module units, explainer videos and the background improver each work one at a time
        ctx.scheduler = UnitScheduler(ctx)
        ctx.scheduler.start()
        ctx.videos = VideoScheduler(ctx)
        ctx.videos.start()
        ctx.refiner = Improver(ctx)
        ctx.refiner.start()
        #tools are detected in the background, the first use waits for it
        ctx.tools = ToolService(settings.dataDir, self.router, ctx)
        jobs.spawn(ctx.tools.start())
        #server voices load nothing until the first speech request
        self.app.state.tts = TTSService(settings.dataDir)
        #old engagement records past the learners retention setting go at startup
        try:
            from .engagement import pruneExpired
            pruneExpired(self.db)
        except Exception:
            log.warning("engagement prune failed", exc_info=True)
        #the built-in maths fundamentals module is created or refreshed from skills.json
        try:
            from .mathbuzz import fundamentals_module, store
            store.setDataDir(settings.dataDir)
            fundamentals_module.ensure(self.db)
        except Exception:
            log.warning("fundamentals module failed", exc_info=True)
        chosen = {}
        for role in self.router.roles:
            chosen[role] = self.router.roles[role].model
        log.info("Models: %s", chosen)
        #starlette would read a returned value as lifespan state, so nothing is returned
        return None

    async def __aexit__(self, excType, exc, tb):
        ctx = self.app.state.ctx
        self.refresher.cancel()
        #the optional lan share link has its own small server
        lan = getattr(self.app.state, "lan", None)
        if lan is not None:
            lan.stop()
        self.app.state.tts.close()
        await ctx.refiner.stop()
        await ctx.videos.stop()
        await ctx.scheduler.stop()
        await ctx.jobs.stop()
        #tools stop last, the schedulers and jobs above may still submit a tool call while they wind down
        await ctx.tools.stop()
        await self.provider.aclose()
        return False


#serves the single page app with the token of this launch
class PageServer:

    def __init__(self, token):
        self.token = token

    #the index page with the token in a meta tag and a strict cookie for plain links
    def page(self):
        index = webDist / "index.html"
        body = missingPage
        if index.exists():
            meta = f'<head><meta name="la-token" content="{html.escape(self.token)}">'
            body = index.read_text("utf-8").replace("<head>", meta, 1)
        response = HTMLResponse(body)
        response.set_cookie("la_token", self.token, httponly=True, samesite="strict", secure=False, path="/api")
        response.headers["Cache-Control"] = "no-store"
        return response

    async def root(self, request):
        return self.page()

    #every other path is a page of the app, an unknown api path is a 404
    async def spa(self, request):
        path = request.path_params["path"]
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        return self.page()

    async def favicon(self, request):
        icon = webDist / "favicon.svg"
        if icon.exists():
            return FileResponse(icon)
        return JSONResponse({}, status_code=404)


#the built web files, voice runtime files are loaded only when the student uses the voice
def staticMounts():
    mounts = []
    for name in ("assets", "vendor", "voice", "mathbuzz"):
        folder = webDist / name
        if folder.exists():
            mounts.append(Mount(f"/{name}", app=StaticFiles(directory=folder), name=name))
    return mounts


#build the app, tests pass their own settings, provider and token
def createApp(settings=None, provider=None, token=None):
    if settings is None:
        settings = loadSettings()
    settings.dataDir.mkdir(parents=True, exist_ok=True)
    if token is None:
        token = newToken()
    db = Database(settings.dbPath())

    #every model call is logged for audits
    def telemetry(event):
        db.logEvent(None, event.pop("kind", "ai_call"), event)

    if provider is None:
        provider = makeProvider(settings)
    router = Router(provider, vars(settings.models), numCtx=settings.numCtx,
                    thinkForStructured=settings.thinkForStructured, telemetry=telemetry)
    starter = AppStarter(settings, db, router, provider)
    pages = PageServer(token)
    table = list(areaParts())
    table.extend(staticMounts())
    table.append(Route("/favicon.svg", pages.favicon, methods=["GET"]))
    table.append(Route("/", pages.root, methods=["GET"]))
    table.append(Route("/{path:path}", pages.spa, methods=["GET"]))
    middleware = [Middleware(SecurityMiddleware, token=token, port=settings.port)]
    handlers = {Exception: serverErrorHandler, HTTPException: httpExceptionHandler}
    app = Starlette(routes=table, middleware=middleware, exception_handlers=handlers, lifespan=starter.lifespan)
    app.state.token = token
    return app


#open the browser a moment after the server starts
def openLater(url):
    time.sleep(1.5)
    webbrowser.open(url)


#the learn-anything command
def run():
    parser = argparse.ArgumentParser(prog="learn-anything", description="Local AI learning platform")
    parser.add_argument("--port", type=int)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--demo", action="store_true", help="run with the built-in fake model (no AI runtime needed)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = loadSettings()
    if args.port:
        settings.port = args.port
    if args.demo:
        settings.fakeLlm = True
    if args.no_browser:
        settings.openBrowser = False
    import uvicorn
    app = createApp(settings)
    url = f"http://localhost:{settings.port}/"
    if settings.openBrowser:
        opener = threading.Thread(target=openLater, args=(url,), daemon=True)
        opener.start()
    print(f"\n  MathBuzz is running at {url}\n  Data: {settings.dataDir}\n  Press Ctrl+C to stop.\n", flush=True)
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="warning")


if __name__ == "__main__":
    run()
