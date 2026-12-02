#the model calls that draft one section, its cheat sheet or its quiz, and the sources they are grounded in
import json

from ..mathbuzz import guard
from ..orchestration.scouts import briefText
from ..orchestration.scouts import orchestraOf
from ..ai.errors import AIUnavailable
from ..ai.fence import fence
from ..ai.module_checks import checkCheatsheet
from ..ai.module_checks import checkSection
from ..ai.module_drafts import cheatSheetDraftSchema
from ..ai.module_drafts import sectionSchemaFor
from ..ai.module_drafts import teachingKinds
from ..ai.module_prompts import cheatsheetMessages
from ..ai.module_prompts import sectionMessages
from ..ai.module_prompts import unitQuizMessages
from ..ai.providers import ChatMessage
from ..ai.roles import checkQuestions
from ..ai.roles import questionSetSchema
from ..core.text import loadJson
from ..ingest.chunking import countTokens
from ..orchestrator.scenes import makeScene
from .code import checkCode
from .common import passageTokens
from .common import sectionMaxTokens
from ..assistants.prompting import assistantRules
from ..assistants.prompting import withRules
from ..ai.planner import routeModels
from ..assistants.specialists import runSpecialist
from .grounding import catalogLines
from .grounding import contextLines
from .grounding import learnerLines
from .grounding import researchSources
from .toolvisuals import installedTools


#the section check with the kind and language of the section
class SectionCheck:

    def __init__(self, kind, lang):
        self.kind = kind
        self.lang = lang

    def __call__(self, d):
        return checkSection(d, self.kind, self.lang)


#the part of the unit generator that drafts sections
class SectionDrafting:

    #the source passages for a section, its page range first, then search hits, within a token budget
    async def passages(self, unit, s):
        from ..retrieval.search import Hit
        spaceId = unit["space_id"]
        if not self.db.one("SELECT 1 FROM chunks WHERE space_id=? LIMIT 1", (spaceId,)):
            return ""
        docs = self.docs(unit)
        docIds = list(docs) or None
        query = f"{s['heading']} {s.get('focus', '')}".strip()
        hits = await self.ctx.retriever.search(spaceId, query, k=8, documentIds=docIds)
        if not hits and docIds:
            hits = await self.ctx.retriever.search(spaceId, query, k=8)
        a = s.get("page_start") or 0
        b = s.get("page_end") or 0
        ranged = []
        if a and docIds:
            marks = ",".join("?" * len(docIds))
            params = list(docIds)
            params.append(a)
            params.append(b or a)
            sql = (f"SELECT c.id, c.document_id, c.heading, c.page, c.page_end, c.text, d.filename FROM chunks c JOIN "
                   f"documents d ON d.id = c.document_id WHERE c.document_id IN ({marks}) AND "
                   f"COALESCE(c.page, 0) BETWEEN ? AND ? ORDER BY c.ordinal LIMIT 4")
            for r in self.db.all(sql, tuple(params)):
                ranged.append(Hit(r["id"], r["document_id"], r["filename"], r["heading"], r["page"], r["page_end"],
                                  r["text"], 1.0))
        return fencedPassages(ranged + hits)

    #draft a teaching section, its code checked, with one repair round that shows the model what failed
    async def draftSection(self, unit, module, outline, s, index, concepts, lang, instructions, before=None,
                           after=None, previousUnit=""):
        mine = []
        for c in concepts:
            if c["key"] in s.get("concepts", []):
                mine.append(c)
        if not mine:
            mine = concepts[:2]
        passages = await self.passages(unit, s)
        #the scouts pick the design for this section, the next scouts start while this one is written
        orchestra = orchestraOf(self.ctx)
        brief = briefText(await orchestra.brief(unit, module, outline, s, mine))
        if index + 1 < len(outline["sections"]):
            nextS = outline["sections"][index + 1]
            #low memory: no scouts for the next section ahead of time
            if nextS["kind"] in teachingKinds and not guard.lowMemory():
                orchestra.prefetch(unit, module, outline, nextS, concepts[:2])
        messages = sectionMessages(module, unit, outline, s, mine, passages, before or [], index, instructions, lang,
                                   later=after or [], previousUnit=previousUnit, brief=brief)
        names = []
        for c in mine:
            names.append(c["name"])
        installed = installedTools(self.ctx)
        if installed is None:
            installed = []
        rules = assistantRules(self.db, unit["space_id"], "section", sectionKind=s["kind"], concepts=names,
                               installed=installed)
        messages = withRules(messages, rules)
        #the course around the section, the learner and the sources to cite, each within its budget
        spaceId = unit["space_id"]
        extra = contextLines(self.db, unit["id"], s["id"])
        extra += learnerLines(self.db, spaceId)
        extra += catalogLines(researchSources(self.db, spaceId))
        messages[-1].content += extra
        models = routeModels(self.ctx.router, module.get("plan"), "section", "module")
        check = SectionCheck(s["kind"], lang)
        title = s.get("heading") or s.get("nav") or unit["title"]
        target = {"id": f"{unit['id']}/{s['id']}", "title": title, "unit": {"id": unit["id"], "title": unit["title"]}}
        #a section is routed by its own heading together with its unit title
        scoreText = f"{unit['title']} {title}"

        async def call(route):
            return await self.ctx.router.askJson("module", sectionSchemaFor(s["kind"]), messages, check=check,
                                                 maxTokens=sectionMaxTokens, temperature=0.3, models=route)

        d = await runSpecialist(self.ctx, unit["space_id"], "section", target, models, call, unit["id"], scoreText)
        problems = await checkCode(d, False, self.ctx.sandbox)
        if not problems:
            return d
        repair = list(messages)
        repair.append(ChatMessage("assistant", json.dumps(d)[:12000]))
        repair.append(ChatMessage("user", "Checking the code found these problems:\n- " + "\n- ".join(problems)[:3000]
                                  + "\nFix them and return the whole corrected JSON object."))
        try:
            d = await self.ctx.router.askJson("module", sectionSchemaFor(s["kind"]), repair, check=check,
                                              maxTokens=sectionMaxTokens, temperature=0.2, models=models)
        except AIUnavailable:
            pass
        left = await checkCode(d, True, self.ctx.sandbox)
        self.db.logEvent(unit["space_id"], "code_verified", {"unit": unit["id"], "section": s["id"],
                                                             "found": problems[:10], "remaining": left[:10]})
        return d

    #the animated scene for the first step the draft flagged with a picture
    async def scenes(self, module, s, d, vlog):
        for i in range(len(d["steps"])):
            st = d["steps"][i]
            if (st.get("picture") or "").strip():
                v = await makeScene(self.ctx.router, module.get("title", ""), s.get("heading", ""), st, vlog)
                if v:
                    return {i: v}
                return {}
        return {}

    #draft the cheat sheet of a unit
    async def cheatsheet(self, unit, module, outline, concepts):
        messages = cheatsheetMessages(module, unit, outline, concepts)
        return await self.ctx.router.askJson("module", cheatSheetDraftSchema, messages, check=checkCheatsheet,
                                             maxTokens=1500, temperature=0.2)

    #draft the quiz of a unit in two groups of concepts, returns questions with their concept group
    async def quiz(self, unit, module, concepts):
        docIds = loadJson(unit["document_ids_json"], []) or None
        hits = await self.ctx.retriever.search(unit["space_id"], f"{unit['title']} {unit['summary']}", k=3,
                                               documentIds=docIds)
        sources = ""
        if hits:
            parts = []
            for h in hits:
                parts.append(f"({h.citeLabel()})\n{h.text[:1200]}")
            sources = fence("\n\n".join(parts), "SOURCE")[0]
        groups = [concepts, concepts]
        if len(concepts) > 1:
            groups = [concepts[0::2] or concepts, concepts[1::2] or concepts]
        out = []
        prompts = []
        last = None
        for group in groups:
            if not group:
                continue
            try:
                qs = await self.ctx.router.askJson("questions", questionSetSchema,
                                                   unitQuizMessages(module, unit, group, sources, 5, prompts),
                                                   check=checkQuestions, maxTokens=4096, temperature=0.5)
            except AIUnavailable as error:
                last = error
                continue
            for q in qs["questions"]:
                known = set()
                for p in prompts:
                    known.add(p.lower())
                if q["prompt"].strip().lower() not in known:
                    prompts.append(q["prompt"].strip())
                    out.append((q, group))
        if not out:
            if last is not None:
                raise last
            raise AIUnavailable("The quiz could not be written.")
        return out[:10]

    #what a section draft is told about the rest of the course, the sections before and after it and the unit before
    def neighbours(self, unit, page, sectionId):
        teach = []
        for x in page.get("sections", []):
            if x.get("kind") in teachingKinds:
                teach.append(x)
        ids = []
        for x in teach:
            ids.append(x["id"])
        k = len(teach)
        if sectionId in ids:
            k = ids.index(sectionId)
        before = []
        for x in teach[:k]:
            before.append({"heading": x.get("heading") or x.get("nav", ""), "summary": x.get("summary") or "",
                           "written": x.get("status") == "ready" and bool(x.get("steps"))})
        after = []
        for x in teach[k + 1:]:
            after.append(x.get("heading") or x.get("nav", ""))
        prev = self.db.one("SELECT title, page_json FROM units WHERE space_id=? AND position<? ORDER BY position DESC "
                           "LIMIT 1", (unit["space_id"], unit["position"]))
        previous = ""
        if prev:
            pp = loadJson(prev["page_json"], None) or {}
            heads = []
            for x in pp.get("sections", []):
                if x.get("kind") in teachingKinds:
                    heads.append(x.get("heading", ""))
            heads = heads[:8]
            previous = f"{prev['title']}"
            if heads:
                named = []
                for h in heads:
                    if h:
                        named.append(h)
                previous += ": " + "; ".join(named)
        return before, after, previous


#search hits as fenced passages within the token budget, each chunk once
def fencedPassages(hits):
    seen = set()
    parts = []
    used = 0
    for h in hits:
        if h.chunkId in seen:
            continue
        seen.add(h.chunkId)
        label = f"[{h.heading or h.filename}]"
        if h.page:
            label = f"[p. {h.page}]"
        text = h.text
        tokens = countTokens(text)
        if used + tokens > passageTokens:
            if used > passageTokens * 0.6:
                break
            text = text[:max(300, int(len(text) * (passageTokens - used) / max(tokens, 1)))]
        heading = ""
        if h.heading:
            heading = " - " + h.heading
        parts.append(f"{label} {h.filename}{heading}\n{text}")
        used += countTokens(text)
        if used >= passageTokens:
            break
    if not parts:
        return ""
    return fence("\n\n".join(parts), "SOURCES")[0]
