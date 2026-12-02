#one click installs, the catalogue of installable components and the jobs that install them
import asyncio

from ..config import loadSettings
from .catalogue import catalogue as componentCatalogue
from .catalogue import publicComponent
from .service import buildManager
from .service import entry
from .service import listing
from .service import single

#the manager of this process, made when it is first needed
current = {"manager": None}


#the manager of this process, the data folder and the Ollama url come from the settings
def manager(settings=None):
    if current["manager"] is None:
        if settings is None:
            settings = loadSettings()
        current["manager"] = buildManager(settings.dataDir, settings.ollamaUrl)
    return current["manager"]


#every component with the install plan for this machine
def catalogue():
    work = manager()
    items = []
    for key in work.components:
        item = publicComponent(work.components[key])
        items.append(item)
    return items


#the status of one component, installed or not
def status(componentId):
    work = manager()
    return asyncio.run(single(work, componentId))


#start installing components, returns the job
def start(ids):
    return manager().start(ids)
