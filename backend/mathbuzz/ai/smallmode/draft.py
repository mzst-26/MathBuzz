#a section draft written by tiny models one micro task at a time, the same shape as the normal section draft
import re

from ...core.schema import validate
from ..errors import AIUnavailable
from ..errors import RuntimeUnavailable
from ..errors import StructuredOutputError
from ..module_checks import checkSection
from ..module_drafts import sectionDraftSchema
from .checkflow import makeCheck
from .checkflow import makeWorked
from .checks import ideasProblems
from .checks import summaryProblems
from .checks import textProblems
from .checks import titleProblems
from .examples import pickExample
from .ground import groundFor
from .prompts import microMessages
from .schemas import smallIdeasSchema
from .schemas import smallSummarySchema
from .schemas import smallTextSchema
from .schemas import smallTitleSchema

#the section kinds smallmode writes, a code section needs exercises and tests that a tiny model cannot be trusted with
supportedKinds = ("teach", "toolkit", "connections")
workedWords = ("calculate", "formula", "equation", "rate", "mean", "probability", "percent", "sum", "number",
               "value", "average", "cost", "total")
digit = re.compile(r"\d")


#true when smallmode can write a section of this kind
def supports(kind):
    return kind in supportedKinds


#a draft text checker with the numbers a step may use
class TextCheck:

    def __init__(self, words, ground, example, topicText):
        self.words = words
        self.ground = ground
        self.example = example
        self.topicText = topicText

    def __call__(self, value):
        return textProblems(value, self.words, self.ground, self.example, self.topicText)


#how many steps to write
def stepCount(section, plan):
    planned = section.get("steps") or []
    n = len(planned) or 3
    limit = int((plan or {}).get("stepsPerSection") or 4)
    low = 1
    if section.get("kind") in ("teach", "toolkit"):
        low = 2
    return max(low, min(n, limit, 4))


#the level of step i of n
def levelOf(i, n):
    if i == 0:
        return "simple"
    if i == n - 1 and n >= 3:
        return "harder"
    return "building"


#the step title of a planned step, always with its number
def titled(planned, i):
    t = re.sub(r"^\s*step\s*\d+\s*[:.\-]\s*", "", str(planned), flags=re.I).strip()
    return f"Step {i + 1}: {t}"


#true when a section has numbers to work with, only then a worked example is asked for
def wantsWorked(section, ground):
    probe = " ".join([section.get("heading", ""), section.get("focus", ""), ground]).lower()
    if digit.search(probe):
        return True
    for w in workedWords:
        if w in probe:
            return True
    return False


#the concept lines a step may rely on
def conceptText(concepts):
    lines = []
    for c in concepts:
        lines.append(f"{c['name']}: {c.get('summary', '')}".strip())
    return " ".join(lines)[:400] or "the topic of this section"


#key ideas from the concept names and the step title when the model gave no usable ones
def fallbackIdeas(concepts, title):
    ideas = []
    for c in concepts:
        ideas.append(c["name"])
    plain = re.sub(r"^step \d+: ", "", title.lower()).strip()
    if plain:
        ideas.append(plain)
    ideas.append("the main idea in your own words")
    seen = []
    for i in ideas:
        if i not in seen:
            seen.append(i)
    return seen[:3]


#the first sentence of a text
def firstSentence(text):
    match = re.match(r"(.+?[.!?])(\s|$)", text.strip())
    if match:
        return match.group(1)
    return text.strip()[:200]


#write one step, returns its draft dict
async def writeStep(runner, section, concepts, i, n, facts, plan, wantWorked, ex):
    planned = section.get("steps") or []
    stepFacts = dict(facts)
    stepFacts["level"] = levelOf(i, n)
    stepFacts["number"] = i + 1
    if i < len(planned) and str(planned[i]).strip():
        title = titled(planned[i], i)
    else:
        found = await runner.ask("title", smallTitleSchema, microMessages("title", stepFacts, ex), titleProblems)
        title = titled(found["title"], i)
    stepFacts["stepTitle"] = title
    query = " ".join([section.get("heading", ""), section.get("focus", ""), title])
    stepFacts["ground"] = groundFor(facts["passages"], facts["context"], facts["sources"], query)
    words = int((plan or {}).get("wordsPerStep") or 90)
    stepFacts["words"] = words
    check = TextCheck(words, stepFacts["ground"], ex["text"], " ".join([title, stepFacts["concepts"]]))
    body = await runner.ask("text", smallTextSchema, microMessages("text", stepFacts, ex), check, 0.4)
    stepFacts["text"] = body["text"]
    blocks = [{"type": "md", "text": body["text"]}]
    try:
        found = await runner.ask("ideas", smallIdeasSchema, microMessages("ideas", stepFacts, ex), ideasProblems)
        ideas = found["key_ideas"]
    except RuntimeUnavailable:
        raise
    except AIUnavailable:
        ideas = fallbackIdeas(concepts, title)
        runner.stats.dropped.append("ideas")
    if wantWorked and i == min(1, n - 1):
        worked = await makeWorked(runner, stepFacts, ex)
        if worked is None:
            runner.stats.dropped.append("worked")
        else:
            blocks.append(worked)
    return {"title": title, "level": levelOf(i, n), "concept": concepts[min(i, len(concepts) - 1)]["key"],
            "key_ideas": ideas, "blocks": blocks, "stepFacts": stepFacts}


#a check for a step, the tiny models first and then a larger one, None when neither can make one that holds
async def checkFor(runner, stepFacts, ex):
    block = await makeCheck(runner, stepFacts, ex)
    if block is None:
        other = runner.escalated()
        if other is not None:
            runner.stats.fallbacks.append("check")
            block = await makeCheck(other, stepFacts, ex)
    return block


#the sentence that sums up the section, from the model or else the first sentence of the first step
async def summaryOf(runner, steps, ex):
    parts = []
    for st in steps:
        parts.append(f"- {st['title']}: {st['blocks'][0]['text'][:300]}")
    try:
        found = await runner.ask("summary", smallSummarySchema,
                                 microMessages("summary", {"text": "\n".join(parts)}, ex), summaryProblems)
        return found["summary"]
    except RuntimeUnavailable:
        raise
    except AIUnavailable:
        runner.stats.dropped.append("summary")
        return firstSentence(steps[0]["blocks"][0]["text"])


#write a teaching section as a draft the page builder takes unchanged
#section is the outline section, passages the raw source text, context the course lines, plan the size of a step
#rule is one line of the learner wishes that every micro task carries
async def draftSection(runner, section, concepts, passages="", context="", sources=None, plan=None, checkEvery=2,
                       rule=""):
    if not supports(section.get("kind", "teach")):
        raise StructuredOutputError(f"smallmode does not write {section.get('kind')} sections")
    if not concepts:
        concepts = [{"key": section.get("id", "topic"), "name": section.get("heading", "the topic"), "summary": ""}]
    ex = pickExample(section.get("heading", ""), section.get("focus", ""), conceptText(concepts))
    facts = {"heading": section.get("heading", ""), "concepts": conceptText(concepts), "passages": passages,
             "context": context, "sources": sources or [], "rule": rule}
    n = stepCount(section, plan)
    wantWorked = wantsWorked(section, passages + context)
    steps = []
    made = 0
    for i in range(n):
        step = await writeStep(runner, section, concepts, i, n, facts, plan, wantWorked, ex)
        lastStep = i == n - 1
        due = (i + 1) % max(1, checkEvery) == 0 or (lastStep and made == 0)
        if due:
            block = await checkFor(runner, step["stepFacts"], ex)
            if block is None:
                runner.stats.dropped.append("check")
            else:
                step["blocks"].append(block)
                made += 1
        steps.append(step)
    out = []
    for st in steps:
        out.append({"title": st["title"], "level": st["level"], "concept": st["concept"],
                    "key_ideas": st["key_ideas"], "blocks": st["blocks"]})
    draft = {"summary": await summaryOf(runner, out, ex), "steps": out}
    clean, errors = validate(sectionDraftSchema, draft)
    if errors:
        raise StructuredOutputError(f"smallmode built an invalid SectionDraft: {errors[0]['msg']}")
    problems = checkSection(clean, section.get("kind", "teach"))
    if problems:
        raise StructuredOutputError("smallmode draft failed the section checks: " + "; ".join(problems)[:300])
    return clean
