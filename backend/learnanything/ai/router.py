#the one gateway every model call goes through, routing, json replies with one repair, streaming
import asyncio
import contextvars
import json
import logging
import time

from ..core.coord import activity
from ..core.schema import compact
from ..core.schema import errorText
from ..core.schema import schemaGuide
from ..core.schema import validate
from ..core.text import parseJson
from ..core.text import stripThink
from .catalog import resolveRoles
from .errors import AIUnavailable
from .errors import RuntimeUnavailable
from .errors import StructuredOutputError
from .errors import runtimeDown
from .fence import fence
from .fence import untrustedRule
from .providers import AIError
from .providers import ChatMessage
from .providers import GenOptions
from .replies import ThinkFilter
from .tinyformat import isStudent
from .tinyformat import roleOfSchema
from .tinyformat import studentChat
from .tiers import isTiny

log = logging.getLogger("learnanything.ai")

#which model roles a task may use in order, the second one is the fallback
taskRoutes = {
    "intake": ["fast", "tutor"],
    "observe": ["fast", "tutor"],
    "grade": ["fast", "tutor"],
    "check": ["fast"],
    "plan": ["tutor", "fast"],
    "questions": ["tutor", "fast"],
    "summarise": ["fast", "tutor"],
    "teach": ["tutor", "fast"],
    "vision": ["vision"],
    #module blueprint, unit outline, section drafts, cheat sheet
    "module": ["tutor", "fast"],
    #creator chat reads the edit request of the student
    "edit": ["fast", "tutor"],
    #explainer videos, the plan, one scene and a cheap review of each scene; MathBuzz writes them with the fast
    #model first (about 3x quicker on the GPU than the large tutor model) and keeps the tutor model as fallback
    "video_plan": ["fast", "tutor"],
    "video_scene": ["fast", "tutor"],
    "video_critic": ["fast", "tutor"],
}
#set by the background improver, its calls do not count as foreground activity
backgroundCall = contextvars.ContextVar("la_background_call", default=False)
repairLimit = 6000
#a small model loses the task under a long bad reply, it sees only the start of it
smallRepairLimit = 1200
#at temperature 0 a grammar-constrained small model tends to write the same wrong reply again
smallRepairHeat = 0.2


#a schema longer than this many characters goes into the prompt as a short field guide
maxHintSchema = 3000


#reads a reply against a json schema dict
class SchemaReply:

    def __init__(self, schema):
        self.schema = schema

    #return the clean data and a problem text
    def read(self, parsed):
        clean, errors = validate(self.schema, parsed)
        if errors:
            return None, errorText(errors)
        return clean, ""


#one call slot, it marks foreground activity unless the background improver calls
class CallSlot:

    def __init__(self, router):
        self.router = router
        self.work = None

    async def __aenter__(self):
        if not backgroundCall.get():
            self.work = activity.foreground("ai")
            await self.work.__aenter__()
        try:
            await self.router.slots.acquire()
        except BaseException:
            if self.work is not None:
                await self.work.__aexit__(None, None, None)
            raise
        return self

    async def __aexit__(self, excType, exc, tb):
        self.router.slots.release()
        if self.work is not None:
            await self.work.__aexit__(excType, exc, tb)
        return False


#the list of installed models of a provider
def modelLister(provider):
    return provider.listModels


#the messages with the schema hint added to the one system message
def withHint(messages, hint):
    #several chat templates drop a second system turn
    if messages and messages[0].role == "system":
        first = ChatMessage("system", messages[0].content + "\n\n" + hint)
        return [first] + list(messages[1:])
    return [ChatMessage("system", hint)] + list(messages)


#a distilled specialist or a model in the tiny tier, it gets a gentler repair round
def smallModel(model):
    return isStudent(model) or isTiny(model)


#milliseconds since a start time
def elapsedMs(started):
    return int((time.perf_counter() - started) * 1000)


#the limits of each sampling option a caller may set, num_predict is the answer length in tokens
samplingLimits = {"temperature": (0.0, 2.0), "top_p": (0.0, 1.0), "top_k": (0, 200), "repeat_penalty": (0.5, 2.0),
                  "num_predict": (16, 8192)}


#generation options with the sampling dict applied, unknown keys and values that are not numbers are ignored
def withSampling(temperature, maxTokens, numCtx, think, sampling):
    clean = {}
    for key in samplingLimits:
        value = None
        if sampling:
            value = sampling.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        low, high = samplingLimits[key]
        clean[key] = min(high, max(low, value))
    opts = GenOptions(temperature=clean.get("temperature", temperature), maxTokens=maxTokens, numCtx=numCtx,
                      think=think, topP=clean.get("top_p"), repeatPenalty=clean.get("repeat_penalty"))
    if "top_k" in clean:
        opts.topK = int(clean["top_k"])
    if "num_predict" in clean:
        opts.maxTokens = int(clean["num_predict"])
    return opts


#copy the provider counts and the model load time into an ai_call event, missing keys are skipped
def addCallStats(event, stats):
    for key in ("promptCount", "evalCount", "loadMs"):
        if key in stats:
            event[key] = stats[key]
    return event


#fill the stats of a finished stream, the provider counts may be missing so the text length is the fallback
def finishStats(stats, model, started, firstAt, count, opts):
    stats["model"] = model
    stats["ms"] = elapsedMs(started)
    firstMs = stats["ms"]
    if firstAt is not None:
        firstMs = int((firstAt - started) * 1000)
    stats["firstMs"] = firstMs
    stats["chars"] = count
    for key in ("evalCount", "evalMs", "promptCount"):
        if key in opts.stats:
            stats[key] = opts.stats[key]
    genTokens = stats.get("evalCount") or max(1, round(count / 4))
    stats["genTokens"] = genTokens
    seconds = (stats.get("evalMs") or max(1, stats["ms"] - firstMs)) / 1000
    stats["tokPerS"] = round(genTokens / seconds, 1)
    return stats


#picks models for tasks and makes every call
class Router:

    def __init__(self, provider, configured, numCtx=8192, thinkForStructured=False, telemetry=None,
                 maxParallel=2):
        self.provider = provider
        self.configured = configured
        self.numCtx = numCtx
        self.thinkForStructured = thinkForStructured
        self.telemetry = telemetry
        self.roles = {}
        self.installed = []
        #the installed models with their capabilities, the tutor lists the chat models from it
        self.models = []
        self.status = "unknown"
        self.statusDetail = ""
        self.slots = asyncio.Semaphore(maxParallel)

    #ask the runtime what is installed and pick a model per role
    async def refresh(self):
        lister = modelLister(self.provider)
        try:
            models = await lister()
        except AIError as error:
            self.status = "offline"
            self.statusDetail = str(error)
            self.installed = []
            self.models = []
            self.roles = resolveRoles(self.configured, [])
            return
        self.models = list(models)
        self.installed = []
        for model in models:
            self.installed.append(model.name)
        self.roles = resolveRoles(self.configured, models)
        missing = []
        for role in self.roles:
            if self.roles[role].model is None:
                missing.append(role)
        self.status = "ready"
        if "tutor" in missing or "embed" in missing:
            self.status = "degraded"
        self.statusDetail = ""
        if missing:
            self.statusDetail = "missing: " + ", ".join(missing)

    #the model of a role or None
    def modelFor(self, role):
        choice = self.roles.get(role)
        if choice is None:
            return None
        return choice.model

    #true when a role has a model
    def has(self, role):
        return self.modelFor(role) is not None

    #the route of a task, or only the chosen model when it is installed
    def routeWith(self, task, model):
        if model and model in self.installed:
            return [model]
        return self.routeFor(task)

    #the models to try for a task, without repeats
    def routeFor(self, task):
        models = []
        for role in taskRoutes.get(task, ["tutor"]):
            model = self.modelFor(role)
            if model and model not in models:
                models.append(model)
        return models

    #send a telemetry event, it never breaks a request
    def emit(self, event):
        if not self.telemetry:
            return
        try:
            self.telemetry(event)
        except Exception:
            log.exception("telemetry failed")

    #one of the shared call slots, use with async with
    def slot(self):
        return CallSlot(self)

    #ask for a json object that fits a schema dict, check returns a list of problems for one repair round
    async def askJson(self, task, schema, messages, check=None, temperature=0.2, maxTokens=2048, think=None,
                      models=None):
        name = str(schema.get("title") or "object")
        reader = SchemaReply(schema)
        return await self.structuredCall(task, compact(schema), name, reader.read, messages, check, temperature,
                                         maxTokens, think, models)

    #parse and check one reply, return the value and a problem text
    def readReply(self, raw, convert, check):
        parsed, problem = parseJson(raw)
        if problem:
            return None, problem
        value, problem = convert(parsed)
        if problem:
            return None, problem
        if check is not None:
            problems = check(value)
            if problems:
                return None, "; ".join(problems)
        return value, ""

    #the shared engine of every json call, each model gets one repair round then the next model is tried
    async def structuredCall(self, task, jsonSchema, name, convert, messages, check, temperature, maxTokens, think,
                             models):
        route = []
        if models:
            for model in models:
                if model:
                    route.append(model)
        else:
            route = self.routeFor(task)
        if not route:
            if self.status == "offline":
                raise RuntimeUnavailable(self.whyUnavailable(task))
            raise AIUnavailable(self.whyUnavailable(task))
        full = json.dumps(jsonSchema)
        if len(full) > maxHintSchema:
            hint = ("Reply with one JSON object. No prose, no code fences. The reply is checked against a schema, "
                    "these are its fields:\n" + schemaGuide(jsonSchema))
        else:
            hint = "Reply with one JSON object that matches this schema exactly. No prose, no code fences.\n" + full
        base = withHint(messages, hint)
        if think is None:
            think = self.thinkForStructured
        lastError = ""
        #did any model answer at all, else the runtime is down and the output was never judged
        answered = False
        for model in route:
            convo = list(base)
            #a distilled tiny model gets its short student prompt, the schema still goes as the ollama format
            if isStudent(model) and name in roleOfSchema:
                convo = studentChat(roleOfSchema[name], messages)
            for attempt in range(2):
                started = time.perf_counter()
                heat = temperature
                if attempt > 0:
                    heat = 0.0
                    if smallModel(model):
                        heat = min(temperature, smallRepairHeat)
                opts = GenOptions(temperature=heat, maxTokens=maxTokens, numCtx=self.numCtx, schema=jsonSchema,
                                  think=think)
                opts.stats = {}
                try:
                    async with self.slot():
                        raw = await self.provider.chat(model, convo, opts)
                except Exception as error:
                    log.warning("structured call to %s failed: %s", model, error)
                    lastError = str(error)
                    #a 4xx or an error the model reported is not an outage
                    if not runtimeDown(error):
                        answered = True
                    self.emit({"kind": "ai_call", "task": task, "model": model, "ok": False,
                               "error": lastError[:300], "ms": elapsedMs(started)})
                    break
                answered = True
                self.markUp()
                value, problem = self.readReply(raw, convert, check)
                if not problem:
                    event = {"kind": "ai_call", "task": task, "model": model, "ok": True, "attempt": attempt,
                             "ms": elapsedMs(started)}
                    self.emit(addCallStats(event, opts.stats))
                    return value
                lastError = problem
                event = {"kind": "ai_call", "task": task, "model": model, "ok": False, "attempt": attempt,
                         "error": lastError[:300], "ms": elapsedMs(started)}
                #failed replies keep their counts too, a huge prompt or a reload shows up here
                self.emit(addCallStats(event, opts.stats))
                repair = f"That output was invalid: {lastError}\nReturn the corrected JSON object only."
                limit = repairLimit
                if smallModel(model):
                    limit = smallRepairLimit
                convo = convo + [ChatMessage("assistant", raw[:limit]), ChatMessage("user", repair)]
        if not answered:
            self.markDown(lastError)
            raise RuntimeUnavailable(f"The local AI runtime could not be reached: {lastError}"[:500])
        raise StructuredOutputError(f"The model could not produce a valid {name}: {lastError}")

    #every model of a call failed to answer, the runtime is offline until a refresh or an answer
    def markDown(self, detail):
        if self.status != "offline":
            log.warning("the AI runtime looks unreachable: %s", detail[:200])
        self.status = "offline"
        self.statusDetail = detail[:300]

    #a model answered, so the runtime is back
    def markUp(self):
        if self.status == "offline":
            self.status = "ready"
            self.statusDetail = ""

    #a plain text reply, each model of the route is tried in turn, model picks one installed model
    async def askText(self, task, messages, temperature=0.4, maxTokens=2048, think=False, model=None, sampling=None):
        route = self.routeWith(task, model)
        if not route:
            raise AIUnavailable(self.whyUnavailable(task))
        last = ""
        for model in route:
            started = time.perf_counter()
            opts = withSampling(temperature, maxTokens, self.numCtx, think, sampling)
            opts.stats = {}
            try:
                async with self.slot():
                    out = await self.provider.chat(model, messages, opts)
            except Exception as error:
                last = str(error)
                self.emit({"kind": "ai_call", "task": task, "model": model, "ok": False, "error": last[:300]})
                continue
            event = {"kind": "ai_call", "task": task, "model": model, "ok": True, "ms": elapsedMs(started)}
            self.emit(addCallStats(event, opts.stats))
            return stripThink(out)
        raise AIUnavailable(last or "model unavailable")

    #a streamed text reply from the first model of the route, think spans are dropped
    #model picks one installed model, sampling sets extra options and stats is a dict filled when the stream ends
    async def streamText(self, task, messages, temperature=0.5, maxTokens=2048, think=False, model=None,
                         sampling=None, stats=None):
        route = self.routeWith(task, model)
        if not route:
            raise AIUnavailable(self.whyUnavailable(task))
        model = route[0]
        #a distilled tiny tutor gets its short student prompt
        if isStudent(model) and task in ("tutor", "teach"):
            messages = studentChat("tutor", messages)
        started = time.perf_counter()
        firstAt = None
        count = 0
        thinkFilter = ThinkFilter()
        opts = withSampling(temperature, maxTokens, self.numCtx, think, sampling)
        opts.stats = {}
        work = None
        if not backgroundCall.get():
            work = activity.foreground("ai")
            await work.__aenter__()
        try:
            async for piece in self.provider.stream(model, messages, opts):
                piece = thinkFilter.feed(piece)
                if piece:
                    if firstAt is None:
                        firstAt = time.perf_counter()
                    count += len(piece)
                    yield piece
            tail = thinkFilter.flush()
            if tail:
                yield tail
        except AIUnavailable:
            raise
        except Exception as error:
            self.emit({"kind": "ai_call", "task": task, "model": model, "ok": False, "error": str(error)[:300]})
            raise AIUnavailable(str(error)) from error
        finally:
            if work is not None:
                await work.__aexit__(None, None, None)
        if stats is not None:
            finishStats(stats, model, started, firstAt, count, opts)
        event = {"kind": "ai_call", "task": task, "model": model, "ok": True, "chars": count,
                 "ms": elapsedMs(started)}
        self.emit(addCallStats(event, opts.stats))

    #embeddings for texts, sent in batches
    async def embed(self, texts, batch=32):
        model = self.modelFor("embed")
        if not model:
            raise AIUnavailable("No embedding model is installed.")
        vectors = []
        for i in range(0, len(texts), batch):
            part = []
            for text in texts[i:i + batch]:
                part.append(text[:8000] or " ")
            try:
                async with self.slot():
                    vectors.extend(await self.provider.embed(model, part))
            except Exception as error:
                raise AIUnavailable(str(error)) from error
        return vectors

    #describe an image with the vision model
    async def vision(self, prompt, image, maxTokens=2048):
        model = self.modelFor("vision")
        if not model:
            raise AIUnavailable("No vision model is installed, so images and scanned pages can't be read.")
        message = ChatMessage("user", prompt, images=[image])
        opts = GenOptions(temperature=0.0, maxTokens=maxTokens, numCtx=max(self.numCtx, 16384), think=False)
        try:
            async with self.slot():
                out = await self.provider.chat(model, [message], opts)
        except Exception as error:
            raise AIUnavailable(str(error)) from error
        return stripThink(out)

    #the text shown when no model can do a task
    def whyUnavailable(self, task):
        if self.status == "offline":
            return ("The local AI runtime isn't reachable, so I can't answer right now. Start Ollama (open the app or "
                    "run `ollama serve`); I'll reconnect automatically.")
        return f"No model is installed for this ({task}). Open Settings to see which model to install."
