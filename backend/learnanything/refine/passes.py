#one improvement of one section, review then patch then verify then judge then write
import json
import logging
import re

from ..ai.errors import AIUnavailable
from ..ai.errors import RuntimeUnavailable
from ..ai.providers import ChatMessage
from ..ai.refine_roles import critiqueMessages
from ..ai.refine_roles import patchMessages
from ..ai.refine_schema import PatchChecker
from ..ai.refine_schema import StepView
from ..ai.refine_schema import maxSteps
from ..ai.refine_schema import passLabel
from ..ai.refine_schema import passSummary
from ..ai.refine_schema import refineCritiqueSchema
from ..ai.refine_schema import sectionMaxBytes
from ..ai.refine_schema import sectionPatchSchema
from ..ai.refine_view import diffView
from ..ai.refine_view import sectionText
from ..ai.refine_view import sectionView
from ..ai.refine_view import similar
from ..core.coord import activity
from ..core.coord import nextStepId
from ..core.coord import sectionHash
from ..core.coord import unitLock
from . import bridge
from .bridge import Builder
from .bridge import cleanField
from .judge import decide
from .revisions import prune
from .revisions import record
from .settings import PassBudget
from .settings import Rejected
from .settings import Yielded
from .settings import benignLogPattern
from .settings import contextChars
from .settings import hardCap
from .settings import readJson
from .settings import saveBudget
from .settings import softCap
from .settings import taskName
from .targets import acceptedRows
from ..knowledge import contextFor
from ..knowledge import isCurrent
from ..knowledge import syncModule
from ..assistants.prompting import improverRules
from ..assistants.prompting import withRules

log = logging.getLogger("learnanything.refine")


#everything one pass knows while it runs
class PassState:

    def __init__(self, target, writer, judge):
        self.target = target
        self.kind = target.kind
        self.writer = writer
        self.judge = judge
        self.models = {"writer": writer, "judge": judge}
        self.unit = None
        self.page = None
        self.section = None
        self.baseHash = ""
        self.module = {}
        self.concepts = []
        self.lang = ""
        self.passages = ""
        self.earlier = []
        self.protected = {}
        self.keys = None
        self.critique = None
        self.problems = []
        self.done = []
        self.builder = None
        self.budget = PassBudget(target.kind)


#the step numbers the reviewer notes point at, like step 2 block 1
def targetSteps(critique, stepCount):
    out = set()
    for problem in critique["problems"]:
        for match in re.finditer(r"\bsteps?\s*(\d+)(?:\s*(?:-|–|to|and|&)\s*(\d+))?", problem["where"], re.I):
            first = int(match.group(1))
            last = int(match.group(2) or first)
            for number in range(min(first, last), max(first, last) + 1):
                if 1 <= number <= stepCount:
                    out.add(number)
    return out


#a short sentence of the earlier sections of a page for the prompts
def earlierLines(page, sectionId):
    lines = []
    for section in page["sections"]:
        if section["id"] == sectionId:
            break
        if section.get("kind") in bridge.teachingKinds and section.get("status") == "ready":
            titles = []
            for step in section.get("steps") or []:
                titles.append(cleanField(step.get("title", ""), 80))
            heading = cleanField(section.get("heading", ""), 160)
            lead = cleanField(section.get("lead", ""), 200)
            lines.append(f"{heading}: {lead} (steps: {'; '.join(titles)})"[:400])
    return lines


#the characters of a list of messages
def promptSize(messages):
    size = 0
    for message in messages:
        size += len(message.content)
    return size


#the neighbourhood of a section as short lines for the prompts, from the knowledge structure and not the whole unit
def neighbourhoodLines(db, unit, section, page):
    try:
        if not isCurrent(db, unit["id"], section):
            syncModule(db, unit["space_id"])
        context = contextFor(db, unit["id"], section["id"], contextChars)
    except Exception:
        #the knowledge structure is an aid, without it the last few earlier sections are used
        return earlierLines(page, section["id"])[-4:]
    if context["section"] is None:
        return earlierLines(page, section["id"])[-4:]
    lines = []
    if context["previous"]:
        lines.append("Just before this section: " + context["previous"])
    for item in context["prerequisites"]:
        lines.append(f"Needed first, {item['title']}: {item['summary']}")
    if context["glossary"]:
        terms = []
        for item in context["glossary"]:
            terms.append(f"{item['term']} = {item['meaning']}")
        lines.append("Terms already defined: " + "; ".join(terms))
    if context["next"]:
        lines.append("Comes next, do not teach it here: " + context["next"])
    return lines


#mixin of the improver, the flow of one pass
class Passes:

    #read the unit and section again, None when the section changed since it was picked
    def startPass(self, target, writer, judge):
        state = PassState(target, writer, judge)
        state.unit = self.db.one("SELECT * FROM units WHERE id=?", (target.unitId,))
        page = None
        if state.unit:
            page = readJson(state.unit["page_json"], None)
        section = None
        for candidate in (page or {}).get("sections") or []:
            if candidate["id"] == target.sectionId:
                section = candidate
        if not state.unit or state.unit["status"] != "ready" or not section or section.get("status") != "ready":
            return None
        state.page = page
        state.section = section
        target.chain = section.get("chain", "")
        state.baseHash = sectionHash(section)
        return state

    #read the module, the passages and the earlier sections for the prompts
    async def gatherContext(self, state):
        unit = state.unit
        state.module, state.concepts, state.lang = bridge.unitContext(self.ctx, unit)
        #the design pass asks tools for pictures on behalf of this module
        state.module["space_id"] = unit["space_id"]
        outline = readJson(unit["outline_json"], {}) or {}
        found = None
        for item in outline.get("sections") or []:
            if item.get("id") == state.section["id"]:
                found = item
        if found is None:
            found = {"id": state.section["id"], "heading": state.section.get("heading", ""),
                     "focus": state.section.get("lead", "")}
        try:
            state.passages = await self.call(bridge.unitPassages(self.ctx, unit, found))
        except Yielded:
            raise
        except Exception:
            #no passages, the prompts say so
            state.passages = ""
        state.earlier = neighbourhoodLines(self.db, unit, state.section, state.page)
        for line in state.earlier:
            state.budget.contextChars += len(line)
        state.protected = self.protectedBlocks(state.section)
        if state.kind == "checks":
            state.keys = self.sectionKeys(state.section)

    #record a rejection that is not a model failure and give the message
    def giveUp(self, state, reason, message, summary=""):
        record(self.db, state.target, state.kind, False, reason, baseHash=state.baseHash, models=state.models,
               summary=summary)
        return {"accepted": False, "message": message}

    #ask the reviewer, returns a result dict when the pass ends here, None to go on
    async def review(self, state):
        target = state.target
        heading = cleanField(target.heading, 60)
        shown = sectionText(state.section, keys=state.keys, protected=state.protected)
        kind = state.section.get("kind") or "teach"
        rules = improverRules(self.db, state.unit["space_id"], state.section, kind)
        messages = withRules(critiqueMessages(state.kind, state.module, state.unit, shown, state.earlier,
                                              state.passages, state.lang, target.signals), rules)
        if not state.budget.fits(promptSize(messages)) and state.passages:
            #the source passages go first when the prompt is over the budget of a background pass
            state.passages = ""
            messages = withRules(critiqueMessages(state.kind, state.module, state.unit, shown, state.earlier,
                                                  state.passages, state.lang, target.signals), rules)
        if not state.budget.fits(promptSize(messages)):
            return self.giveUp(state, "the prompt is over the background budget", "That section is too big for a "
                               "light pass; it is left as it is.")
        state.budget.addMessages("review", messages)
        try:
            state.critique = await self.call(self.ctx.router.askJson(
                taskName, refineCritiqueSchema, messages, models=[state.writer], temperature=0.2, maxTokens=900))
        except RuntimeUnavailable as error:
            #the runtime is down, nothing to judge and no back off, it is tried again later
            raise Yielded() from error
        except AIUnavailable as error:
            return self.giveUp(state, f"the reviewer could not answer: {str(error)[:160]}",
                               "The model couldn't review that section; trying another later.")
        critique = state.critique
        if not critique["worth_it"] or not critique["problems"]:
            return self.giveUp(state, "nothing worth changing (the reviewer)",
                               f"“{heading}” is already good in this respect.",
                               cleanField(critique["summary"], 200))
        state.problems = []
        for problem in critique["problems"]:
            state.problems.append(cleanField(problem["problem"], 200))
        if len(state.done) >= softCap:
            return self.sameProblems(state, heading)
        return None

    #an improved section is only improved again for problems not named and fixed before
    def sameProblems(self, state, heading):
        before = []
        for row in state.done:
            before += readJson(row["scores_json"], {}).get("problems") or []
        for problem in state.problems:
            fresh = True
            for old in before:
                if similar(problem, old) >= 0.7:
                    fresh = False
            if fresh:
                return None
        return self.giveUp(state, "nothing worth changing: the reviewer named the same problems as before",
                           f"“{heading}” was improved enough in this respect.")

    #ask the writer for the patch, then compile and run the code of it in the sandbox like first time generation
    async def writePatch(self, state):
        section = state.section
        kind = state.kind
        sandboxOk = state.lang == "python" and self.ctx.sandbox is not None and await self.ctx.sandbox.ready()
        views = []
        for step in section["steps"]:
            views.append(StepView(step.get("blocks") or [], state.protected.get(step["id"], set())))
        #the writer sees the steps the reviewer pointed at in full and may change only steps it saw in full
        wanted = targetSteps(state.critique, len(section["steps"]))
        text, full = sectionView(section, keys=state.keys, protected=state.protected, must=wanted)
        checker = PatchChecker(kind, views, bridge.blockRuleProblem, (section.get("panel") or {}).get("kind"),
                               sandboxOk, full, maxSteps)
        hint = ""
        if kind == "design":
            lines = []
            for i in range(1, len(section["steps"]) + 1):
                if i in full:
                    one = sectionText({"steps": [section["steps"][i - 1]]}, numbered=False)
                    lines.append(f"- step {i}: " + ", ".join(bridge.allowedRecipes(one)[:24]))
            hint = "\n".join(lines)
        messages = patchMessages(kind, state.module, state.unit, text, state.earlier, state.passages, state.lang,
                                 state.critique, hint)
        router = self.ctx.router
        if not state.budget.fits(promptSize(messages)):
            raise Rejected("the rewrite prompt is over the background budget")
        state.budget.addMessages("rewrite", messages)
        try:
            patch = await self.call(router.askJson(taskName, sectionPatchSchema, messages, check=checker.check,
                                                   models=[state.writer], temperature=0.3, maxTokens=3000))
        except RuntimeUnavailable as error:
            raise Yielded() from error
        except AIUnavailable as error:
            raise Rejected(f"the rewrite did not pass its checks: {str(error)[:200]}") from error
        problems = await bridge.patchCodeProblems(patch, False, self.ctx.sandbox)
        if problems and kind == "code":
            patch = await self.repairCode(state, messages, patch, problems, checker)
        hadTests = bridge.exerciseTestCounts(patch)
        left = await bridge.patchCodeProblems(patch, True, self.ctx.sandbox)
        if left:
            raise Rejected("code check: " + "; ".join(left)[:300])
        after = bridge.exerciseTestCounts(patch)
        for i in range(len(hadTests)):
            if hadTests[i] and not after[i]:
                raise Rejected("the new exercise's tests did not pass on its solution and fail on its starter")
        return patch

    #one repair round for code that did not compile or whose tests did not hold
    async def repairCode(self, state, messages, patch, problems, checker):
        listed = "\n- ".join(problems)[:3000]
        #one repair round is allowed only when it still fits the budget
        if not state.budget.fits(len(listed) + 12000):
            return patch
        repair = list(messages) + [
            ChatMessage("assistant", json.dumps(patch)[:12000]),
            ChatMessage("user", "Checking the code found these problems:\n- " + listed
                        + "\nFix them and return the whole corrected JSON patch.")]
        try:
            return await self.call(self.ctx.router.askJson(taskName, sectionPatchSchema, repair, check=checker.check,
                                                           models=[state.writer], temperature=0.2, maxTokens=3000))
        except AIUnavailable:
            return patch

    #reserve new step ids under the unit lock, the page counter moves on even if the pass is rejected
    async def reserveIds(self, unitId, count):
        async with unitLock(unitId):
            row = self.db.one("SELECT page_json FROM units WHERE id=?", (unitId,))
            page = None
            if row:
                page = readJson(row["page_json"], None)
            start = nextStepId(self.db, page, unitId)
            if page is not None and count:
                page["next_step"] = start + count
                self.db.execute("UPDATE units SET page_json=? WHERE id=?", (json.dumps(page), unitId))
            return start

    #the new section built from the patch and every size and repeat limit checked, raises Rejected otherwise
    async def buildSection(self, state, patch):
        section = state.section
        vlog = []
        adding = 0
        for step in patch["steps"]:
            if step["step"] == 0:
                adding += 1
        start = await self.reserveIds(state.target.unitId, adding)
        state.builder = Builder(self.ctx, state.unit, state.concepts, vlog, start)
        new = await self.applyPatch(section, patch, state.kind, state.builder, state.module, state.writer, vlog)
        bad = []
        for line in vlog:
            if not re.search(benignLogPattern, line):
                bad.append(line)
        if bad:
            raise Rejected("verification: " + "; ".join(bad)[:300])
        if sectionHash(new) == state.baseHash:
            raise Rejected("the rewrite changed nothing")
        bridge.validateSection(new)
        hasCheck = False
        for step in new["steps"]:
            for block in step["blocks"]:
                if block.get("type") == "check":
                    hasCheck = True
        if section["kind"] in ("teach", "toolkit") and not hasCheck:
            raise Rejected("the rewrite lost every check")
        if len(new["steps"]) > max(maxSteps, len(section["steps"])):
            raise Rejected(f"the section would have more than {maxSteps} steps")
        if len(json.dumps(new)) > max(sectionMaxBytes, len(json.dumps(section))):
            raise Rejected("the section would grow too long")
        why = self.repeatsText(section, new)
        if why:
            raise Rejected(why)
        return new

    #patch, verify, guard, judge and write, a rejection is recorded and a crash drops the rows it wrote
    async def rewrite(self, state):
        target = state.target
        kind = state.kind
        try:
            patch = await self.writePatch(state)
            new = await self.buildSection(state, patch)
            summary = cleanField(patch["summary"] or state.critique["summary"], 200)
            leaks = self.guardProblems(state.section, new, state.page, [], state.builder.createdIds())
            if leaks:
                raise Rejected("answer-key guard: " + "; ".join(leaks)[:300])
            #the student only ever sees guard passed text
            if not summary or self.guardProblems(state.section, state.section, state.page, [summary], set()):
                summary = passSummary[kind]
            self.estimateJudge(state, new)
            await self.releaseWriter(state)
            verdicts = await self.compareVersions(kind, state.section, new, state.passages, state.writer,
                                                  state.judge, state.page)
            ok, reason, scores = decide(verdicts)
            if not ok:
                raise Rejected(reason, scores)
            scores["problems"] = state.problems
            async with unitLock(target.unitId):
                rev = self.writeRevision(target, kind, state.baseHash, new, state.models, scores, summary)
            self.syncKnowledge(state)
        except Rejected as rejected:
            if state.builder is not None:
                state.builder.dropCreated()
            record(self.db, target, kind, False, rejected.reason, baseHash=state.baseHash, models=state.models,
                   scores=rejected.scores)
            prune(self.db, target.unitId, target.sectionId, target.chain)
            return {"accepted": False, "message": f"Kept “{cleanField(target.heading, 60)}” as it was: "
                                                  f"{rejected.reason[:120]}."}
        except BaseException:
            if state.builder is not None:
                state.builder.dropCreated()
            raise
        return {"accepted": True, "rev": rev,
                "message": f"Improved “{cleanField(target.heading, 60)}”: {summary[:140]}"}

    #the knowledge nodes follow the section that was just written, a failure here never undoes the write
    def syncKnowledge(self, state):
        try:
            syncModule(self.db, state.unit["space_id"])
        except Exception:
            log.exception("knowledge sync after a refine write failed")

    #the writer model leaves memory before the judge loads, so only one model is in memory at a time
    async def releaseWriter(self, state):
        sizes = self.modelSizes()
        state.budget.useModel(state.writer, sizes.get(state.writer, 0))
        state.budget.useModel(state.judge, sizes.get(state.judge, 0))
        if state.judge and state.judge != state.writer and hasattr(self, "unloadModels"):
            await self.unloadModels({state.writer})

    #the bytes each model needs, from the last plan
    def modelSizes(self):
        cached = getattr(self, "planCache", (0.0, None))[1]
        if cached is None:
            return {}
        return dict(cached.needs)

    #the judge prompts are estimated from the two versions and the passages, the judge runs in judge.py
    def estimateJudge(self, state, new):
        aText, bText = diffView(state.section, new, None)
        size = 2 * (len(aText) + len(bText) + len(state.passages) + 1500)
        state.budget.addEstimate("judge", size)

    #one improvement of a section by the writer model and the judge model, its prompt budget is logged
    async def improve(self, target, writer, judge):
        state = self.startPass(target, writer, judge)
        if state is None:
            return {"accepted": False, "message": "That section changed; looking again."}
        try:
            return await self.improveSection(state, target, writer, judge)
        finally:
            sizes = self.modelSizes()
            state.budget.useModel(writer, sizes.get(writer, 0))
            if state.budget.calls:
                saveBudget(self.db, target.unitId, target.sectionId, state.budget)

    #the work of one pass on the section that startPass read
    async def improveSection(self, state, target, writer, judge):
        #the learner comes first, nothing starts while they are using the app
        if activity.shouldYield():
            raise Yielded()
        hist = self.history().get((target.unitId, target.sectionId), [])
        state.done = acceptedRows(hist, target.chain, state.kind)
        heading = cleanField(target.heading, 60)
        if len(state.done) >= hardCap:
            return self.giveUp(state, "nothing worth changing: this kind of improvement was made "
                                      f"{len(state.done)} times already",
                               f"“{heading}” was improved enough in this respect.")
        await self.gatherContext(state)
        early = await self.review(state)
        if early is not None:
            return early
        return await self.rewrite(state)
