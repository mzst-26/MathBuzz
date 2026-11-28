#the fake model runtime, it reads the schema title of each call and answers with a valid object
import asyncio
import importlib
import importlib.util
import json

from ..providers import ModelInfo
from .basics import textReply
from .words import hashEmbed

#the files under ai/fake that may hold a responders dict, files that do not exist yet are skipped
areaNames = ("basics", "explain", "module", "scenes", "video", "refine", "tutor", "tools", "assistants",
             "research", "smallmode")
#responders by schema title, filled on first use
registry = {}
#the schema titles of explainer video calls
videoTitles = ("VideoPlan", "VideoScene", "VideoCritic")
imageReply = "# Transcribed page\n\nThe image shows notes about $E = mc^2$ and energy.\n\n[Figure: a sketch]"


#collect the responders of every area file once
def loadRegistry():
    if registry:
        return registry
    for name in areaNames:
        path = f"learnanything.ai.fake.{name}"
        if importlib.util.find_spec(path) is None:
            continue
        area = importlib.import_module(path)
        found = getattr(area, "responders", None)
        if isinstance(found, dict):
            registry.update(found)
    return registry


#the text of every message with one role
def roleText(messages, role):
    parts = []
    for message in messages:
        if message.role == role:
            parts.append(message.content)
    return "\n".join(parts)


#true when any message carries an image
def hasImages(messages):
    for message in messages:
        if message.images:
            return True
    return False


#a deterministic stand in for a model runtime, used by tests and by the demo mode
class FakeProvider:
    name = "fake"

    def __init__(self, vision=True):
        self.vision = vision
        #model and schema title of every call
        self.calls = []
        #seconds per call, tests use it to watch the queue order
        self.delay = 0.0
        #seconds per call by schema title, the demo fills sections slowly enough to watch
        self.schemaDelays = {}
        #seconds per explainer video call
        self.videoDelay = 0
        #extra responders for this provider only, tests put their own here
        self.responders = {}
        self.lastSystem = ""

    async def aclose(self):
        return None

    #the fake installed models
    async def listModels(self):
        models = [ModelInfo("fake-tutor:8b", {"completion"}, parameterSize="8B"),
                  ModelInfo("fake-fast:3b", {"completion"}, parameterSize="3B"),
                  ModelInfo("fake-embed", {"embedding"}, parameterSize="100M")]
        if self.vision:
            models.append(ModelInfo("fake-vision:4b", {"completion", "vision"}, parameterSize="4B"))
        return models

    async def embed(self, model, texts):
        vectors = []
        for text in texts:
            vectors.append(hashEmbed(text))
        return vectors

    #one reply, json for a schema and teaching text without one
    async def chat(self, model, messages, opts):
        schema = opts.schema or {}
        title = schema.get("title", "text")
        self.calls.append((model, title))
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.schemaDelays.get(title):
            await asyncio.sleep(self.schemaDelays[title])
        #explainer video calls wait a moment so the demo shows the progress
        if self.videoDelay and title in videoTitles:
            await asyncio.sleep(self.videoDelay)
        user = roleText(messages, "user")
        system = roleText(messages, "system")
        if hasImages(messages):
            return imageReply
        responder = self.responders.get(title) or loadRegistry().get(title)
        if responder is not None:
            request = {"title": title, "user": user, "system": system, "schema": opts.schema, "provider": self}
            return json.dumps(responder(request))
        return textReply(user)

    #a teaching reply in pieces of 24 characters
    async def stream(self, model, messages, opts):
        self.calls.append((model, "stream"))
        self.lastSystem = roleText(messages, "system")
        text = textReply(roleText(messages, "user"), system=self.lastSystem)
        for i in range(0, len(text), 24):
            yield text[i:i + 24]
