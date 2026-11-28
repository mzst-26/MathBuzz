#what a section writer gets besides its outline, course context, the learner profile and research sources
import logging

from ..ai.fence import fence

log = logging.getLogger("learnanything.modules")
#characters of course context and learner profile in a section prompt
contextBudget = 1400
profileBudget = 400


#the neighbourhood of a section from the knowledge graph as prompt lines, empty when there is none
def contextLines(db, unitId, sectionId, budget=contextBudget):
    try:
        from ..knowledge import contextFor
        found = contextFor(db, unitId, sectionId, budget)
    except Exception:
        log.warning("section context failed for %s", sectionId, exc_info=True)
        return ""
    lines = []
    if found.get("previous"):
        lines.append(f"Before this section: {found['previous']}")
    if found.get("next"):
        lines.append(f"After this section: {found['next']}")
    for p in found.get("prerequisites") or []:
        lines.append(f"Prerequisite: {p['title']} {p.get('summary', '')}".strip())
    for g in found.get("glossary") or []:
        lines.append(f"Term used in the course: {g['term']} means {g['meaning']}")
    if not lines:
        return ""
    return "\nCourse context (keep terms consistent):\n" + fence("\n".join(lines), "COURSE")[0]


#a short summary of the learner for prompts, empty when the engagement area is missing
def learnerLines(db, spaceId, budget=profileBudget):
    try:
        from ..engagement import profileSummary
        text = profileSummary(db, spaceId, budget)
    except Exception:
        log.warning("learner summary failed for %s", spaceId, exc_info=True)
        return ""
    if not text:
        return ""
    return "\nAbout this learner:\n" + fence(text, "LEARNER")[0]


#the sources research found for a module, None when research did not run for it
def researchSources(db, spaceId):
    try:
        from ..research import lastResult
        found = lastResult(db, spaceId)
    except Exception:
        return None
    if not isinstance(found, dict):
        return None
    sources = found.get("sources")
    if not isinstance(sources, list):
        return []
    return sources


#the numbered source catalog a writer cites from, empty when research did not run
def catalogLines(sources):
    if sources is None:
        return ""
    from ..research.marks import catalogText
    return "\n" + catalogText(sources)


#mark every step of a written section with its sources and register them with the knowledge graph
def markSection(db, spaceId, unitId, sec, sources):
    if sources is None or not sec:
        return sec
    from ..research.marks import markStep
    from ..research.marks import registerSources
    for step in sec.get("steps") or []:
        markStep(step, sources)
    try:
        registerSources(db, spaceId, f"{unitId}:{sec['id']}", sources)
    except Exception:
        log.warning("registering sources failed for %s", sec.get("id"), exc_info=True)
    return sec


#keep the knowledge graph current after a write, a failure must not fail the write
def syncKnowledge(db, spaceId):
    try:
        from ..knowledge import syncModule
        syncModule(db, spaceId)
    except Exception:
        log.exception("knowledge sync failed for %s", spaceId)


#an engagement event, a missing engagement area or a failure never stops the action that records it
def recordEvent(db, spaceId, kind, payload):
    try:
        from ..engagement import record
        record(db, spaceId, kind, payload)
    except Exception:
        log.debug("engagement event %s not recorded", kind, exc_info=True)
