#builds the install manager for the app and describes components with their status and plan
from .catalogue import catalogue
from .catalogue import publicComponent
from .jobs import InstallJobs
from .ollama import OllamaClient
from .osinfo import detectEnv
from .recipes import planFor
from .runner import Runner
from .status import Status
from .starter import loadStarter
from .starter import starterIds
from .starter import preloadId


#the manager for a data folder and an Ollama url, every part can be replaced for tests
def buildManager(dataDir, ollamaUrl="http://127.0.0.1:11434", env=None, runner=None, ollama=None, detectorFactory=None,
                 sleep=None):
    if env is None:
        env = detectEnv(dataDir, ollamaUrl)
    if runner is None:
        runner = Runner()
    if ollama is None:
        ollama = OllamaClient(ollamaUrl)
    status = Status(env, ollama, detectorFactory)
    if sleep is None:
        return InstallJobs(env, runner, ollama, status, components=catalogue(mathsOnly=True))
    return InstallJobs(env, runner, ollama, status, components=catalogue(mathsOnly=True), sleep=sleep)


#the public form of a plan, the steps themselves are not sent
def publicPlan(plan):
    keys = ("available", "method", "admin", "command", "note", "sizeMb")
    out = {}
    for key in keys:
        out[key] = plan[key]
    return out


#one component with its status, its plan on this machine and the job that installs it now
def entry(manager, componentId, state):
    component = manager.components[componentId]
    out = publicComponent(component)
    out["installed"] = state["installed"]
    out["version"] = state["version"]
    out["plan"] = publicPlan(planFor(component, manager.env))
    out["job"] = manager.jobFor(componentId)
    return out


#every component with its status, for GET /api/install
async def listing(manager):
    states = await manager.status.many(list(manager.components.values()))
    items = []
    for componentId in manager.components:
        items.append(entry(manager, componentId, states[componentId]))
    starter = loadStarter()
    ids = starterIds(starter, manager.env)
    return {"env": manager.env.public(), "components": items, "starter": {"ids": ids,
            "preload": preloadId(starter, manager.env)}}


#one component with its status, None when the id is unknown
async def single(manager, componentId):
    if componentId not in manager.components:
        return None
    state = await manager.status.one(manager.components[componentId])
    return entry(manager, componentId, state)
