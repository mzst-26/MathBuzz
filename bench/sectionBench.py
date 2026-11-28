#compares smallmode on tiny models with the normal one call section draft on larger models, same section tasks
import asyncio
import copy
import json
import sys
import time
from pathlib import Path

here = Path(__file__).resolve().parent
backendDir = here.parent / "backend"
#rule 0: run as a script, the backend is not installed as a package
if str(backendDir) not in sys.path:
    sys.path.insert(0, str(backendDir))

import ollamaApi
from learnanything.ai.fence import fence
from learnanything.ai.module_checks import checkSection
from learnanything.ai.module_checks import copiesExample
from learnanything.ai.module_drafts import sectionDraftSchema
from learnanything.ai.module_prompts import sectionMessages
from learnanything.ai.router import Router
from learnanything.ai.smallmode import MicroRunner
from learnanything.ai.smallmode import SmallStats
from learnanything.ai.smallmode import draftSection
from learnanything.ai.smallmode.checks import strayNumbers
from learnanything.core.schema import validate
from learnanything.modules.expr import safeEval
from learnanything.modules.numbers import sameNumber

folder = here / "sectiontasks"


#every section task of a folder
def loadSectionTasks(path=None, only=None):
    tasks = []
    for p in sorted(Path(path or folder).glob("*.json")):
        task = json.loads(p.read_text())
        if only and task["id"] not in only:
            continue
        tasks.append(task)
    return tasks


#a provider that counts the calls and the seconds the model took
class TimedProvider:

    def __init__(self, inner):
        self.inner = inner
        self.calls = 0
        self.seconds = 0.0

    async def chat(self, model, messages, opts):
        started = time.perf_counter()
        self.calls += 1
        try:
            return await self.inner.chat(model, messages, opts)
        finally:
            self.seconds += time.perf_counter() - started

    async def listModels(self):
        return await self.inner.listModels()

    async def aclose(self):
        await self.inner.aclose()


#the outline section of a task
def sectionOf(task):
    keys = []
    for c in task["concepts"]:
        keys.append(c["key"])
    return {"id": task["id"], "nav": task["title"][:30], "kind": task["kind"], "heading": task["heading"],
            "focus": task["focus"], "steps": task["steps"], "concepts": keys}


#one call draft written by a larger model, the normal mode with the normal prompt and checks
async def normalDraft(router, model, task):
    section = sectionOf(task)
    module = {"title": task["title"], "level": "beginner", "goal": "learn " + task["title"]}
    unit = {"position": 1, "title": task["title"], "kind": "lecture", "summary": task["focus"]}
    outline = {"title": task["title"], "sections": [section]}
    passages = ""
    if task["passages"]:
        passages = fence(task["passages"], "SOURCES")[0]
    messages = sectionMessages(module, unit, outline, section, task["concepts"], passages, [], 0)

    def check(d):
        return checkSection(d, task["kind"])

    return await router.askJson("module", sectionDraftSchema, messages, check=check, maxTokens=3000,
                                temperature=0.3, think=False, models=[model])


#smallmode on a tiny model with an optional larger fallback
async def smallDraft(router, tiny, fallback, task, stats):
    fallbackTags = []
    if fallback:
        fallbackTags.append(fallback)
    runner = MicroRunner(router, [tiny], fallbackTags, stats)
    plan = {"wordsPerStep": task["wordsPerStep"]}
    return await draftSection(runner, sectionOf(task), task["concepts"], task["passages"], "", None, plan)


#the text of every md block of a draft
def draftText(draft):
    parts = [draft.get("summary", "")]
    for st in draft["steps"]:
        for b in st["blocks"]:
            for k in ("text", "prompt", "why_right"):
                if b.get(k):
                    parts.append(str(b[k]))
            for o in b.get("options") or []:
                parts.append(str(o))
    return " ".join(parts)


#one check result
def item(name, passed, note=""):
    return {"name": name, "pass": bool(passed), "note": note}


#true when a fact, or any of its alternatives, is in the text
def hasFact(fact, lowered):
    if isinstance(fact, str):
        fact = [fact]
    for alt in fact:
        if alt.lower() in lowered:
            return True
    return False


#the deterministic quality checks of one draft
def scoreDraft(task, draft):
    results = []
    clean, errors = validate(sectionDraftSchema, draft)
    results.append(item("schema", not errors, str(errors[:1])))
    problems = checkSection(copy.deepcopy(draft), task["kind"])
    results.append(item("section checks", not problems, "; ".join(problems)[:120]))
    results.append(item("steps 2 to 4", 2 <= len(draft["steps"]) <= 4, str(len(draft["steps"]))))
    lowered = draftText(draft).lower()
    for fact in task["checks"]["requiredFacts"]:
        results.append(item(f"fact {fact}", hasFact(fact, lowered)))
    stray = []
    wrong = []
    keys = task["checks"].get("checkKeys") or []
    keyOk = True
    for st in draft["steps"]:
        results.append(item("title not copied", not copiesExample(st["title"])))
        for b in st["blocks"]:
            if b["type"] == "md" and task["passages"]:
                stray += strayNumbers(b["text"], task["passages"] + " " + task["focus"])
            if b["type"] == "worked":
                try:
                    wrong.append(not sameNumber(safeEval(b["expr"]), b["result"]))
                except (ValueError, ZeroDivisionError):
                    wrong.append(True)
            if b["type"] == "check" and b["check_type"] == "mcq" and keys:
                right = str(b["options"][b["correct"]]).lower()
                if not hasFact(keys[0], right):
                    keyOk = False
    results.append(item("numbers grounded", not stray, ", ".join(stray[:3])))
    results.append(item("worked arithmetic", not any(wrong)))
    results.append(item("check key plausible", keyOk))
    return results


#the share of checks passed
def quality(results):
    if not results:
        return 0.0
    passed = 0
    for r in results:
        if r["pass"]:
            passed += 1
    return passed / len(results)


#one run of one mode on one task, returns the row dict
async def runTask(url, mode, model, fallback, task, numCtx=8192):
    from learnanything.ai.providers import OllamaProvider
    provider = TimedProvider(OllamaProvider(url))
    router = Router(provider, {}, numCtx=numCtx)
    stats = SmallStats()
    row = {"mode": mode, "model": model, "fallback": fallback or "", "task": task["id"], "quality": 0.0, "error": "",
           "seconds": 0.0, "modelCalls": 0, "fallbackCalls": 0, "memoryGb": 0.0, "checks": []}
    started = time.perf_counter()
    try:
        if mode == "small":
            draft = await smallDraft(router, model, fallback, task, stats)
        else:
            draft = await normalDraft(router, model, task)
        results = scoreDraft(task, draft)
        row["checks"] = results
        row["quality"] = quality(results)
    except Exception as error:
        row["error"] = str(error)[:200]
    row["seconds"] = time.perf_counter() - started
    row["modelCalls"] = provider.calls
    row["fallbackCalls"] = stats.fallbackCalls
    row["stats"] = stats.asDict()
    await provider.aclose()
    names = [model]
    if stats.fallbackCalls and fallback:
        names.append(fallback)
    for name in names:
        row["memoryGb"] += ollamaApi.loadedSize(url, name) / 1024 ** 3
    return row


#runs of every mode, model and task, the arguments are lists of tags
def runAll(url, tiny, normal, fallback, tasks, repeats=1):
    rows = []
    for task in tasks:
        for i in range(repeats):
            for model in tiny:
                rows.append(asyncio.run(runTask(url, "small", model, fallback, task)))
            for model in normal:
                rows.append(asyncio.run(runTask(url, "normal", model, "", task)))
    return rows
