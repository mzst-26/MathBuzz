#the one place where the improver touches the modules and videos areas, every draft here is a plain dict
from ..ai.module_checks import checkBlock
from ..ai.module_drafts import draftBlockSchema
from ..ai.module_drafts import draftVisualSchema
from ..ai.module_drafts import teachingKinds
from ..ai.module_rules import teachingRules
from ..ai.module_rules import visualRules
from ..ai.page_schema import sectionSchema
from ..core.schema import errorText
from ..core.schema import validate
from ..orchestrator.curriculum import cleanField
from ..orchestrator.recipe_fit import allowedRecipes as fitRecipes

#the fields a block check may tidy in place
tidyFields = ("option_feedback", "rows", "tests", "test_names")


#a block dict without its ref, the draft block rules do not know ref
def plainBlock(block):
    data = {}
    for key in block:
        if key != "ref":
            data[key] = block[key]
    return data


#a block checked against the draft block schema with its defaults filled, raises when it does not fit
def draftBlock(block):
    clean, errors = validate(draftBlockSchema, plainBlock(block))
    if errors:
        #rule 0: callers catch a broken block like the old validation error
        raise ValueError(errorText(errors))
    return clean


#a problem text when a new block breaks the block rules of the modules area, tidies the block in place
def blockRuleProblem(block, where):
    try:
        clean = draftBlock(block)
    except ValueError as error:
        return str(error)
    problems = checkBlock(clean, where)
    if problems:
        return problems[0]
    for name in tidyFields:
        if name in clean:
            block[name] = clean[name]
    return ""


#a draft visual with its defaults filled
def draftVisual(visual):
    clean, errors = validate(draftVisualSchema, visual or {})
    if errors:
        #rule 0: callers catch a broken visual like the old validation error
        raise ValueError(errorText(errors))
    return clean


#the code check of the modules area for the new blocks of a patch, the tests it drops are dropped from the patch
async def patchCodeProblems(patch, final, sandbox):
    from ..modules.code import checkCode
    pairs = []
    drafts = []
    for step in patch["steps"]:
        for block in step["blocks"]:
            if block["type"] != "keep":
                draft = draftBlock(block)
                drafts.append(draft)
                pairs.append((block, draft))
    step = {"title": "patch", "level": "building", "concept": "", "key_ideas": [], "blocks": drafts, "picture": ""}
    draft = {"steps": [step], "panel": draftVisual(patch["panel"])}
    problems = await checkCode(draft, final, sandbox)
    for block, clean in pairs:
        block["tests"] = list(clean.get("tests") or [])
        block["test_names"] = list(clean.get("test_names") or [])
    return problems


#the number of tests of each new python exercise of a patch
def exerciseTestCounts(patch):
    counts = []
    for step in patch["steps"]:
        for block in step["blocks"]:
            if block["type"] == "exercise" and (block.get("lang") or "").lower() in ("python", "py"):
                counts.append(len(block["tests"]))
    return counts


#wraps the page builder that verifies and converts blocks and writes question and exercise rows
class Builder:

    def __init__(self, ctx, unit, concepts, vlog, stepStart):
        from ..modules.page import PageBuilder
        self.real = PageBuilder(ctx, unit, concepts, vlog, stepStart=stepStart)

    #the id of the next new step
    def newStepId(self):
        stepId = f"s{self.real.counter}"
        self.real.counter += 1
        return stepId

    #a new block verified and converted to a stored block, None when it could not be used
    def block(self, block, conceptId, sectionId, stepId):
        return self.real.block(draftBlock(block), conceptId, sectionId, stepId)

    #the ids of the question and exercise rows this builder wrote
    def createdIds(self):
        return set(self.real.createdQ)

    #delete the rows this builder wrote that nothing uses
    def dropCreated(self):
        self.real.dropCreated()


#the context of a unit, its module, concepts and code language
def unitContext(ctx, unit):
    from ..modules.sections import UnitGenerator
    return UnitGenerator(ctx).context(unit)


#the source passages for a section of the outline, a coroutine
def unitPassages(ctx, unit, outlineSection):
    from ..modules.sections import UnitGenerator
    return UnitGenerator(ctx).passages(unit, outlineSection)


#a stored visual, panel or scene as a draft visual cleaned by the modules area
def cleanPanel(panel, vlog):
    from ..modules.visuals import cleanVisual
    return cleanVisual(draftVisual(panel), vlog)


#a draft step with the text blocks of a stored step, for the scene pipeline
def sceneStep(title, level, blocks, picture):
    drafts = []
    for block in blocks:
        kind = block.get("type")
        if kind in ("md", "note", "warn", "worked"):
            drafts.append({"type": kind, "text": block.get("text") or "", "say": block.get("say") or ""})
        elif kind == "equation":
            drafts.append({"type": "equation", "tex": block.get("tex") or "", "say": block.get("say") or ""})
    return {"title": title, "level": level, "concept": "", "key_ideas": [], "blocks": drafts, "picture": picture}


#a router that sends every call to the chosen models through the yield aware wrapper, for the scene pipeline
class PinnedRouter:

    def __init__(self, router, models, call):
        self.router = router
        self.models = models
        self.call = call

    #the json call with a schema dict
    async def askJson(self, task, schema, messages, **kw):
        return await self.call(self.router.askJson(task, schema, messages, models=self.models, **kw))


#a designed picture for a step made by the scene pipeline with the chosen model, None when it failed
async def makeScene(router, models, call, moduleTitle, heading, step, vlog):
    from ..orchestrator.scenes import makeScene as sceneOf
    return await sceneOf(PinnedRouter(router, models, call), moduleTitle, heading, step, vlog)


#the names of the designed scenes that fit a text
def allowedRecipes(text):
    return fitRecipes(text, [])


#raise when a section does not fit the page contract
def validateSection(section):
    clean, errors = validate(sectionSchema, section)
    if errors:
        #rule 0: callers catch this like the old validation error
        raise ValueError(errorText(errors))


#raise when a page does not fit the page contract
def validatePage(page):
    from ..modules.page import checkPage
    checkPage(page)


#the module service of the modules area
def moduleService(ctx):
    from ..modules.service import ModuleService
    return ModuleService(ctx)


#the not found and conflict errors of the modules area
def moduleErrors():
    from ..modules.common import Conflict
    from ..modules.common import ModuleError
    from ..modules.common import NotFound
    return ModuleError, NotFound, Conflict


#the names the other improver files import from here
__all__ = ["Builder", "PinnedRouter", "allowedRecipes", "blockRuleProblem", "cleanField", "cleanPanel", "draftBlock",
           "exerciseTestCounts", "makeScene", "moduleErrors", "moduleService", "patchCodeProblems", "sceneStep",
           "teachingKinds", "teachingRules", "unitContext", "unitPassages", "validatePage", "validateSection",
           "visualRules"]
