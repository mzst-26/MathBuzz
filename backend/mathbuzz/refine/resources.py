#memory aware model choice for the background improver, measured again before every improvement job
import os
import re
import subprocess
import sys
from pathlib import Path

import httpx


gb = 1024 ** 3
kinds = ("explain", "design", "code", "checks")
modes = ("light", "balanced", "thorough")
#light uses small models only, balanced up to 32B and no slow reasoning models, thorough anything that fits
modeMaxParams = {"light": 9.0, "balanced": 40.0, "thorough": 1000.0}
#a reasoning model must fit in 85 percent of the budget to count as comfortable
comfort = 0.85
#runtime buffers beyond weights and the kv cache
overhead = 0.5 * gb
#the context the improver asks for
refineCtx = 16384
#the modes whose plans prefer the smallest adequate tier of ai/tiers.py, see tiering.py
smallestModes = ("light", "balanced")

coderPattern = re.compile(r"(coder|codestral|codegemma|starcoder|deepseek-coder|codellama|devstral)", re.I)
reasoningPattern = re.compile(r"(deepseek-r1|\br1\b|qwq|reason|think|magistral|phi4-reasoning|-r1)", re.I)
embedPattern = re.compile(r"(embed|bge-|minilm|rerank)", re.I)
notWriterPattern = re.compile(r"(guard|ocr|whisper|tts)", re.I)
quantPattern = re.compile(r"(?:q|Q)(\d+)|(?:f|F)(16|32)|(?:bf)(16)")


#total and available memory of the machine
class Memory:

    def __init__(self, total, available, source):
        self.total = total
        self.available = available
        self.source = source

    def asDict(self):
        return {"total": self.total, "available": self.available, "total_gb": round(self.total / gb, 1),
                "available_gb": round(self.available / gb, 1), "source": self.source}



#bytes macos can hand to a new process now, free and inactive and purgeable and speculative pages
def parseVmStat(text):
    match = re.search(r"page size of (\d+) bytes", text or "")
    page = 4096
    if match:
        page = int(match.group(1))
    pages = 0
    for key in ("Pages free", "Pages inactive", "Pages purgeable", "Pages speculative"):
        found = re.search(re.escape(key) + r":\s+(\d+)", text or "")
        if found:
            pages += int(found.group(1))
    return pages * page


#memory total and available in bytes from the text of /proc/meminfo
def parseMeminfo(text):
    values = {}
    for line in (text or "").splitlines():
        match = re.match(r"(\w+):\s+(\d+)\s*kB", line)
        if match:
            values[match.group(1)] = int(match.group(2)) * 1024
    total = values.get("MemTotal", 0)
    available = values.get("MemAvailable", values.get("MemFree", 0) + values.get("Cached", 0))
    return total, available


#run a command and return its output, an empty text when it fails
def runCommand(args):
    env = {"PATH": "/usr/sbin:/usr/bin:/bin:/sbin", "LC_ALL": "C"}
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=3, check=False, env=env)
    except (OSError, subprocess.SubprocessError):
        return ""
    if done.returncode == 0:
        return done.stdout
    return ""


#the first whole number in the output of a command, 0 when there is none
def parseInt(text):
    match = re.search(r"\b(\d{1,20})\b", text or "")
    if not match:
        return 0
    try:
        return int(match.group(1))
    except ValueError:
        return 0


#total and available memory now, never fails and unknown memory is 0
def measureMemory():
    try:
        return readMemory()
    except Exception:
        #a status line must never fail on an odd reading
        return Memory(0, 0, "unknown")


#the memory of this machine from the best source it has
def readMemory():
    if sys.platform == "darwin":
        total = parseInt(runCommand(["/usr/sbin/sysctl", "-n", "hw.memsize"]))
        available = parseVmStat(runCommand(["/usr/bin/vm_stat"]))
        if total:
            return Memory(total, min(available, total), "vm_stat")
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        try:
            total, available = parseMeminfo(meminfo.read_text())
            if total:
                return Memory(total, min(available, total), "meminfo")
        except OSError:
            pass
    try:
        total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        available = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_AVPHYS_PAGES")
        return Memory(total, available, "sysconf")
    except (ValueError, OSError, AttributeError):
        return Memory(0, 0, "unknown")


#true when the computer itself is busy, the one minute load is above half the cores
def systemBusy():
    try:
        return os.getloadavg()[0] > max(1, os.cpu_count() or 1) * 0.5
    except (OSError, AttributeError):
        return False


#one installed model
class LocalModel:

    def __init__(self, name, size, paramsB, quant="", family="", loaded=0, kind="general", estimated=False,
                 virtual=False):
        self.name = name
        #bytes on disk, about the weights in memory
        self.size = size
        self.paramsB = paramsB
        self.quant = quant
        self.family = family
        #bytes it holds now, 0 when not loaded
        self.loaded = loaded
        #general, coder, reasoning or embed
        self.kind = kind
        #the size was estimated from the parameter count
        self.estimated = estimated
        #the demo model has no weights and no kv cache
        self.virtual = virtual

    #bits per weight from the quantisation name, 4 when unknown
    def bits(self):
        match = quantPattern.search(self.quant or "")
        if not match:
            return 4.0
        for group in match.groups():
            if group:
                return float(group)
        return 4.0


#billions of parameters from the size text or the name
def paramsOf(name, parameterSize=""):
    text = (parameterSize or "").upper().strip()
    match = re.match(r"([\d.]+)\s*([BM])", text)
    if match:
        value = float(match.group(1))
        if match.group(2) == "B":
            return value
        return value / 1000
    match = re.search(r"[:\-](\d+(?:\.\d+)?)b\b", (name or "").lower())
    if match:
        return float(match.group(1))
    return 0.0


#the kind of a model from its name, family and capabilities
def classify(name, family="", caps=None):
    text = f"{name} {family}"
    if embedPattern.search(text) or (caps and "embedding" in caps):
        return "embed"
    if coderPattern.search(text):
        return "coder"
    if reasoningPattern.search(text):
        return "reasoning"
    if notWriterPattern.search(text):
        return "other"
    return "general"


#rough kv cache size for a context, fp16 keys and values, a smooth conservative curve
def kvCacheBytes(paramsB, ctx):
    perToken = 160000 * max(0.25, paramsB / 14) ** 0.5
    return int(min(420000, max(30000, perToken)) * max(512, ctx))


#memory a model needs to run, weights times 1.2 plus the kv cache plus runtime overhead
def needBytes(model, ctx=refineCtx):
    if model.virtual:
        return model.size
    return int(model.size * 1.2 + kvCacheBytes(model.paramsB, ctx) + overhead)


#what loading a model would take from the available memory now, a loaded model holds its share already
def extraNeed(model, ctx=refineCtx):
    return max(0, needBytes(model, ctx) - model.loaded)


#the models the ollama runtime has and the ones it holds in memory
async def ollamaModels(baseUrl, client=None):
    own = client is None
    http = client
    if own:
        http = httpx.AsyncClient(base_url=baseUrl.rstrip("/"), timeout=httpx.Timeout(5.0))
    try:
        tags = (await http.get("/api/tags")).json()
        try:
            loaded = (await http.get("/api/ps")).json()
        except (httpx.HTTPError, ValueError):
            loaded = {}
    finally:
        if own:
            await http.aclose()
    return modelsFromOllama(tags, loaded)


#local models from the answers of ollama tags and ps
def modelsFromOllama(tags, ps):
    held = {}
    for item in (ps or {}).get("models") or []:
        if isinstance(item, dict) and item.get("name"):
            held[item["name"]] = int(item.get("size") or item.get("size_vram") or 0)
    out = []
    for item in (tags or {}).get("models") or []:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        details = item.get("details") or {}
        name = str(item["name"])
        size = int(item.get("size") or 0)
        paramsB = paramsOf(name, str(details.get("parameter_size") or ""))
        estimated = False
        if not size and paramsB:
            size = int(paramsB * 0.6 * gb)
            estimated = True
        family = str(details.get("family") or "")
        out.append(LocalModel(name, size, paramsB, str(details.get("quantization_level") or ""), family,
                              held.get(name, 0), classify(name, family), estimated))
    return out


#the installed models, ollama sizes when the runtime is ollama, else estimates from the parameter count
async def localModels(ctx):
    provider = ctx.router.provider
    if getattr(provider, "name", "") == "ollama":
        try:
            return await ollamaModels(ctx.settings.ollamaUrl, getattr(provider, "client", None))
        except (httpx.HTTPError, ValueError, OSError):
            return []
    try:
        infos = await provider.listModels()
    except Exception:
        #no models is a status, not an error
        return []
    out = []
    #the demo model takes no memory at all
    demo = getattr(provider, "name", "") == "fake"
    for info in infos:
        paramsB = paramsOf(info.name, info.parameterSize)
        size = int(info.sizeBytes or 0)
        estimated = not size
        if not size:
            if demo:
                size = 50 * 1024 ** 2
            else:
                size = int(max(paramsB, 0.5) * 0.6 * gb)
        kind = classify(info.name, "", set(info.capabilities))
        out.append(LocalModel(info.name, size, paramsB, kind=kind, estimated=estimated, virtual=demo))
    return out


#ask ollama to drop a model from memory now, nothing happens for other runtimes
async def unload(ctx, name):
    provider = ctx.router.provider
    if getattr(provider, "name", "") != "ollama" or not name:
        return False
    try:
        response = await provider.client.post("/api/generate", json={"model": name, "keep_alive": 0})
        return response.status_code < 400
    except (httpx.HTTPError, AttributeError):
        return False


#the choice of models for one moment
class Plan:

    def __init__(self, mode, memory, budget):
        self.mode = mode
        self.memory = memory
        self.budget = budget
        #explain, design, code, checks and judge
        self.models = {}
        #model name and estimated bytes
        self.needs = {}
        self.why = []
        self.installed = []

    #the model that writes one kind of improvement
    def writer(self, kind):
        return self.models.get(kind)

    #the judge for a writer, a different model when one fits
    def judgeFor(self, writer):
        return self.models.get(f"judge:{writer}") or self.models.get("judge")

    def asDict(self):
        chosen = {}
        for key in ("code", "explain", "design", "checks", "judge"):
            chosen[key] = self.models.get(key)
        return {"mode": self.mode, "memory": self.memory.asDict(), "budget_gb": round(self.budget / gb, 1),
                "models": chosen, "why": self.why, "installed": self.installed}



#how strong a model is, bigger and more precise first
def strength(model):
    return (model.paramsB, model.bits(), model.size)


#a number of bytes as a text in gigabytes
def gbText(n):
    return f"{n / gb:.1f} GB"


#true when a model fits the budget and the size limit of the mode, a reasoning model must fit comfortably
def modelFits(model, plan, cap, comfortable=False):
    limit = plan.budget
    if comfortable:
        limit = plan.budget * comfort
    if model.paramsB > cap:
        return False
    #the demo model needs no memory
    return model.virtual or plan.needs[model.name] <= limit


#the models of one kind that fit, strongest first
def fittingModels(usable, kindNames, plan, cap, comfortable=False):
    found = []
    for model in usable:
        if model.kind in kindNames and modelFits(model, plan, cap, comfortable):
            found.append(model)
    found.sort(key=strength, reverse=True)
    return found


#the installed models as a list of dicts for the status line
def installedView(usable, plan):
    rows = []
    for model in sorted(usable, key=strength, reverse=True):
        need = plan.needs[model.name]
        rows.append({"name": model.name, "params_b": model.paramsB, "size_gb": round(model.size / gb, 1),
                     "kind": model.kind, "need_gb": round(need / gb, 1), "loaded": bool(model.loaded),
                     "fits": need <= plan.budget})
    return rows


#the judge of each writer, a different model and the next size down from the writer when there is one
def chooseJudges(plan, pool, writers):
    for writer in writers:
        others = []
        for model in pool:
            if model.name != writer.name:
                others.append(model)
        smaller = []
        for model in others:
            if model.paramsB < writer.paramsB:
                smaller.append(model)
        chosen = None
        if smaller:
            chosen = smaller[0]
        elif others:
            chosen = others[0]
        if chosen is None:
            plan.models[f"judge:{writer.name}"] = writer.name
        else:
            plan.models[f"judge:{writer.name}"] = chosen.name


#choose the writer per kind and a judge, reclaim is the bytes held by models the improver loaded itself
def makePlan(models, memory, mode="balanced", keepFreeGb=6.0, reclaim=None, ctxTokens=refineCtx, smallest=None):
    if mode not in modes:
        mode = "balanced"
    held = sum((reclaim or {}).values())
    budget = max(0, memory.available + held - int(keepFreeGb * gb))
    plan = Plan(mode, memory, budget)
    cap = modeMaxParams[mode]
    plan.why.append(f"{gbText(memory.available)} free of {gbText(memory.total)}; keeping {keepFreeGb:g} GB free "
                    f"leaves {gbText(budget)} for a model")
    usable = []
    for model in models:
        if model.kind not in ("embed", "other"):
            usable.append(model)
    for model in usable:
        plan.needs[model.name] = extraNeed(model, ctxTokens)
    plan.installed = installedView(usable, plan)
    general = fittingModels(usable, ("general", "vision"), plan, cap)
    reasoning = []
    if mode == "thorough":
        reasoning = fittingModels(usable, ("reasoning",), plan, cap, True)
    coders = fittingModels(usable, ("coder",), plan, cap)
    tooBig = []
    for model in usable:
        if model.paramsB <= cap and plan.needs[model.name] > budget:
            tooBig.append(model)
    #the prose writer is the strongest general model, a reasoning model only if it is stronger and fits comfortably
    prose = None
    if general:
        prose = general[0]
    if reasoning and (prose is None or reasoning[0].paramsB > prose.paramsB):
        prose = reasoning[0]
        plan.why.append(f"thorough mode: {prose.name} fits comfortably ({gbText(plan.needs[prose.name])}), its "
                        f"thinking is stripped")
    if prose is None and coders:
        prose = coders[0]
        plan.why.append(f"no general model fits; {prose.name} writes the prose too")
    code = prose
    if coders:
        code = coders[0]
    for kind in ("explain", "design", "checks"):
        plan.models[kind] = prose.name if prose else None
    plan.models["code"] = code.name if code else None
    if prose:
        plan.why.append(f"explanations, design and checks: {prose.name} ({prose.paramsB:g}B, needs about "
                        f"{gbText(plan.needs[prose.name])})")
    if code and code is not prose:
        plan.why.append(f"code: {code.name}, a coder model ({gbText(plan.needs[code.name])})")
    if tooBig:
        big = max(tooBig, key=strength)
        plan.why.append(f"{big.name} would need about {gbText(plan.needs[big.name])}: not enough free memory now")
    hasReasoning = False
    for model in usable:
        if model.kind == "reasoning":
            hasReasoning = True
    if mode != "thorough" and hasReasoning:
        plan.why.append("reasoning models are only used in Thorough mode")
    addJudges(plan, general, reasoning, coders, prose, code)
    if smallest is None:
        smallest = mode in smallestModes
    if smallest:
        from .tiering import preferSmallest
        preferSmallest(plan, usable, mode)
    return plan


#the judge of the prose writer and the code writer, and the reasons for the choice
def addJudges(plan, general, reasoning, coders, prose, code):
    pool = list(general) + list(reasoning)
    if not general:
        pool += coders
    pool.sort(key=strength, reverse=True)
    writers = []
    for writer in (prose, code):
        if writer is not None:
            writers.append(writer)
    chooseJudges(plan, pool, writers)
    if not prose:
        plan.models["judge"] = None
        plan.why.append("no installed model fits in the memory that is free now")
        return
    plan.models["judge"] = plan.models.get(f"judge:{prose.name}")
    if plan.models["judge"] == prose.name:
        plan.why.append("only one model fits, so it also judges its own rewrite (a weaker check)")
    else:
        plan.why.append(f"judge: {plan.models['judge']} (a different model compares old and new blind)")
