#start up check used by ./start, prints one json object about the runtime and the models of each role
import asyncio
import json
import sys

from .ai.catalog import recommendedPulls
from .ai.catalog import resolveRoles
from .ai.providers import AIError
from .ai.providers import OllamaProvider
from .ai.providers import OpenAICompatProvider
from .config import loadSettings


#the provider the settings ask for
def providerFor(settings):
    if settings.provider == "openai":
        return OpenAICompatProvider(settings.openaiBaseUrl, settings.openaiApiKey)
    return OllamaProvider(settings.ollamaUrl)


#the models to pull for a list of roles, without repeats
def pullsFor(roles):
    pulls = []
    for role in roles:
        tag = recommendedPulls[role]
        if tag not in pulls:
            pulls.append(tag)
    return pulls


#is the runtime reachable and which roles have a model
async def check():
    settings = loadSettings()
    provider = providerFor(settings)
    try:
        models = await provider.listModels()
    except AIError as error:
        await provider.aclose()
        return {"reachable": False, "detail": str(error), "roles": {}, "pull": [], "provider": settings.provider}
    await provider.aclose()
    roles = resolveRoles(vars(settings.models), models)
    #only the tutor and embedding roles are needed, fast falls back to the tutor and vision is optional
    essential = []
    for role in ("tutor", "embed"):
        if roles[role].model is None:
            essential.append(role)
    optional = []
    if roles["vision"].model is None:
        optional.append("vision")
    chosen = {}
    for role in roles:
        chosen[role] = roles[role].model
    installed = []
    for model in models:
        installed.append(model.name)
    return {"reachable": True, "detail": "", "provider": settings.provider, "roles": chosen,
            "pull": pullsFor(essential), "optional_pull": pullsFor(optional), "installed": installed}


#print the check as json
def main():
    out = asyncio.run(check())
    json.dump(out, sys.stdout)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
