#artifact visuals of a drafted section, each one is made once by a local tool and stored with its files
import asyncio
import logging

from ..assistants.prompting import toolProfile

log = logging.getLogger("learnanything.modules")
#one tool picture per section keeps building fast
maxPerSection = 1
#seconds a section waits for its picture before it goes on without it
waitSeconds = 25.0


#the ids of the installed tools once detection has run, None before so no tool is offered
def installedTools(ctx):
    service = getattr(ctx, "tools", None)
    if service is None or not service.detected:
        return None
    return service.registry.installedIds()


#every draft visual of a section, the panel and the visual blocks of its steps
def draftVisuals(draft):
    found = []
    panel = draft.get("panel")
    if isinstance(panel, dict):
        found.append(panel)
    for step in draft.get("steps") or []:
        for block in step.get("blocks") or []:
            visual = block.get("visual")
            if block.get("type") == "visual" and isinstance(visual, dict):
                found.append(visual)
    return found


#ask the tool service for one picture, None when no tool fits or the run fails
async def makeOne(ctx, spaceId, visual, subject):
    service = getattr(ctx, "tools", None)
    if service is None:
        return None
    request = str(visual.get("request") or visual.get("caption") or visual.get("title") or "").strip()
    if not request:
        return None
    profile = toolProfile(ctx.db, spaceId, "section")
    context = {"moduleId": spaceId, "subject": subject}
    try:
        return await asyncio.wait_for(service.makeVisual(request, profile, context, timeout=waitSeconds),
                                      waitSeconds + 5)
    except Exception:
        log.warning("tool visual failed for %s", request[:80], exc_info=True)
        return None


#fill the artifact visuals of a draft, the ones over the limit or with no tool become none
async def resolveArtifacts(ctx, unit, draft, subject=""):
    made = 0
    for visual in draftVisuals(draft):
        if visual.get("kind") != "artifact":
            continue
        block = None
        if made < maxPerSection:
            block = await makeOne(ctx, unit["space_id"], visual, subject)
        if block is None:
            visual["kind"] = "none"
            continue
        visual["made"] = block
        made += 1
    return made
