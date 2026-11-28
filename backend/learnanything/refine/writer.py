#building the new section from a patch, and writing it as a revision under the unit lock
import copy
import json
import logging

from ..ai.refine_schema import passLabel
from ..core.coord import nextStepId
from ..core.coord import sectionHash
from ..db import now
from . import bridge
from .bridge import cleanField
from .revisions import prune
from .revisions import record
from .settings import Rejected
from .settings import readJson
from ..assistants.prompting import toolProfile
from ..modules.visuals import artifactVisual

log = logging.getLogger("learnanything.refine")
#bookkeeping keys of a revision that are not content
revisionKeys = ("revision", "improved_at")


#a stable text of a block for comparing blocks
def blockText(block):
    return json.dumps(block, sort_keys=True)


#the blocks of one patched step, kept blocks are copied byte for byte and new blocks are verified and converted
def patchedBlocks(pstep, orig, conceptId, sectionId, stepId, builder, vlog):
    blocks = []
    for block in pstep["blocks"]:
        if block["type"] == "keep":
            blocks.append(copy.deepcopy(orig[block["ref"] - 1]))
            continue
        converted = builder.block(block, conceptId, sectionId, stepId)
        if converted is None:
            vlog.append(f"a new {block['type']} block could not be used")
            continue
        blocks.append(converted)
    return blocks


#the index of the first designed scene block of a step, None when there is none
def sceneIndex(blocks):
    for i in range(len(blocks)):
        visual = blocks[i].get("visual") or {}
        if blocks[i].get("type") == "visual" and visual.get("kind") == "scene":
            return i
    return None


#a mixin of the improver, it builds the new section and writes it
class Writer:

    #the picture of a step made by the scene pipeline, a generic key point picture is replaced
    async def addPicture(self, pstep, blocks, section, module, writer, vlog):
        step = bridge.sceneStep(pstep["title"], pstep["level"], blocks, pstep["picture"].strip())
        scene = await bridge.makeScene(self.ctx.router, [writer], self.call, module.get("title", ""),
                                       section.get("heading", ""), step, vlog)
        if not scene:
            #no designed scene fits, a local tool may still draw it
            scene = await self.toolPicture(pstep["picture"].strip(), module, vlog)
        if not scene:
            vlog.append("the new picture could not be made")
            return
        at = sceneIndex(blocks)
        if at is None:
            blocks.insert(min(1, len(blocks)), {"type": "visual", "visual": scene})
        elif blocks[at]["visual"].get("recipe") == "key-point":
            blocks[at] = {"type": "visual", "visual": scene}
        else:
            vlog.append("that step already has a designed picture")

    #a picture drawn by a local tool for the design pass, None when no tool fits or none is installed
    async def toolPicture(self, picture, module, vlog):
        service = getattr(self.ctx, "tools", None)
        spaceId = module.get("space_id") or ""
        if service is None or not picture or not spaceId:
            return None
        profile = toolProfile(self.db, spaceId, "improver")
        try:
            block = await service.makeVisual(picture, profile, {"moduleId": spaceId})
        except Exception:
            vlog.append("the tool picture failed")
            return None
        if block is None:
            return None
        return artifactVisual({"kind": "artifact", "made": block, "request": picture}, vlog)

    #the patch as a contract section, kept blocks copied, written blocks verified and converted by the page builder
    #and pictures made by the scene pipeline with the chosen model
    async def applyPatch(self, section, patch, kind, builder, module, writer, vlog):
        new = copy.deepcopy(section)
        for key in revisionKeys:
            new.pop(key, None)
        oldSteps = section["steps"]
        outSteps = copy.deepcopy(oldSteps)
        inserts = {}
        for pstep in patch["steps"]:
            if pstep["step"]:
                step = outSteps[pstep["step"] - 1]
                orig = oldSteps[pstep["step"] - 1]["blocks"]
                stepId = step["id"]
                conceptId = step.get("concept_id")
            else:
                stepId = builder.newStepId()
                conceptId = None
                if oldSteps:
                    conceptId = oldSteps[max(0, pstep["after"] - 1)].get("concept_id")
                orig = []
                ideas = []
                for idea in pstep["key_ideas"]:
                    ideas.append(cleanField(idea, 80))
                step = {"id": stepId, "concept_id": conceptId, "key_ideas": ideas[:5]}
            blocks = patchedBlocks(pstep, orig, conceptId, section["id"], stepId, builder, vlog)
            if pstep["picture"].strip():
                await self.addPicture(pstep, blocks, section, module, writer, vlog)
            if not blocks:
                vlog.append(f"step {pstep['step'] or 'new'} ended up empty")
                continue
            step.update(title=cleanField(pstep["title"], 160), level=pstep["level"], blocks=blocks)
            if pstep["step"]:
                outSteps[pstep["step"] - 1] = step
            else:
                inserts.setdefault(pstep["after"], []).append(step)
        steps = list(inserts.get(0, []))
        for i in range(1, len(outSteps) + 1):
            steps.append(outSteps[i - 1])
            steps.extend(inserts.get(i, []))
        new["steps"] = steps
        if patch["panel"].get("kind", "none") != "none":
            visual = bridge.cleanPanel(patch["panel"], vlog)
            if visual is None:
                vlog.append("the new panel could not be drawn")
            else:
                new["panel"] = visual
        new["status"] = "ready"
        return new

    #reject when the student answered a check or tried an exercise meanwhile that the new version would not keep
    def checkProtected(self, current, new):
        newBy = {}
        for step in new["steps"]:
            newBy[step["id"]] = step
        protected = self.protectedBlocks(current)
        for stepId in protected:
            old = None
            for step in current["steps"]:
                if step["id"] == stepId:
                    old = step
            kept = set()
            for block in (newBy.get(stepId) or {}).get("blocks") or []:
                kept.add(blockText(block))
            for number in protected[stepId]:
                if blockText(old["blocks"][number - 1]) not in kept:
                    raise Rejected("the student answered a check (or tried an exercise) of this section meanwhile, "
                                   "and the new version would not keep it as it was")

    #new step ids must still be unused, another section may have been written meanwhile
    def renumberTaken(self, page, current, new, unitId, sectionId):
        others = set()
        for section in page["sections"]:
            if section["id"] != sectionId:
                for step in section.get("steps") or []:
                    others.add(step["id"])
        olds = set()
        for step in current.get("steps") or []:
            olds.add(step["id"])
        following = nextStepId(self.db, page, unitId)
        for step in new["steps"]:
            if step["id"] in olds or step["id"] not in others:
                continue
            oldId = step["id"]
            step["id"] = f"s{following}"
            following += 1
            for block in step.get("blocks") or []:
                questionId = None
                if block.get("type") == "check":
                    questionId = (block.get("question") or {}).get("id")
                if questionId:
                    self.db.execute("UPDATE questions SET data_json=json_set(data_json, '$.step_id', ?) WHERE id=?",
                                    (step["id"], questionId))
            log.info("renumbered new step %s → %s (taken meanwhile)", oldId, step["id"])

    #store the version being replaced as a revision of the chain unless it is already the latest one
    def storeReplaced(self, target, current, baseHash, buildId):
        sql = ("SELECT rev, content_hash, page_section_json FROM section_revisions WHERE unit_id=? AND "
               "section_id=? AND chain=? AND rev IS NOT NULL ORDER BY rev DESC LIMIT 1")
        latest = self.db.one(sql, (target.unitId, target.sectionId, target.chain))
        latestHash = None
        if latest:
            latestHash = latest["content_hash"] or sectionHash(readJson(latest["page_section_json"], {}))
        sql = "SELECT MAX(rev) AS r FROM section_revisions WHERE unit_id=? AND section_id=? AND rev IS NOT NULL"
        top = self.db.one(sql, (target.unitId, target.sectionId))
        rev = -1
        if top["r"] is not None:
            rev = top["r"]
        if latestHash != baseHash:
            rev += 1
            orig = {}
            for key in current:
                if key not in revisionKeys:
                    orig[key] = current[key]
            first = rev == 0
            kind = "snapshot"
            reason = "the version this improvement replaced"
            if first:
                kind = "original"
                reason = "the version before the first improvement"
            record(self.db, target, kind, True, reason, section=orig, baseHash=baseHash, rev=rev, buildId=buildId)
        return rev + 1

    #called under the unit lock, read the page again and reject if the section changed since it was read, else write
    #the new version and keep the one it replaces as a revision of the same chain, there is no await in here
    def writeRevision(self, target, kind, baseHash, new, models, scores, summary):
        row = self.db.one("SELECT page_json, status FROM units WHERE id=?", (target.unitId,))
        if not row or row["status"] != "ready":
            raise Rejected("the section changed while it was being improved")
        page = readJson(row["page_json"], None) or {}
        index = None
        for i in range(len(page.get("sections") or [])):
            if page["sections"][i]["id"] == target.sectionId:
                index = i
        if index is None:
            raise Rejected("the section changed while it was being improved")
        current = page["sections"][index]
        changed = current.get("status") != "ready" or sectionHash(current) != baseHash
        if changed or current.get("chain", "") != target.chain:
            raise Rejected("the section changed while it was being improved")
        self.checkProtected(current, new)
        self.renumberTaken(page, current, new, target.unitId, target.sectionId)
        buildId = page.get("build_id") or ""
        rev = self.storeReplaced(target, current, baseHash, buildId)
        moment = now()
        new["revision"] = {"rev": rev, "kind": kind, "label": passLabel.get(kind, kind), "summary": summary,
                           "at": moment, "by": "refine"}
        new["improved_at"] = moment
        new["chain"] = target.chain
        page["sections"][index] = new
        page["next_step"] = nextStepId(self.db, page, target.unitId)
        bridge.validatePage(page)
        record(self.db, target, kind, True, "accepted", section=new, baseHash=baseHash, models=models, scores=scores,
               summary=summary, rev=rev, buildId=buildId)
        self.db.execute("UPDATE units SET page_json=?, updated_at=? WHERE id=?",
                        (json.dumps(page), moment, target.unitId))
        prune(self.db, target.unitId, target.sectionId, target.chain)
        return rev
