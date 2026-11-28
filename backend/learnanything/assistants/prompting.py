#the assistant rules of a module added to the system prompt of each model role
import logging

from ..ai.providers import ChatMessage
from .compile import fromPick
from .compile import rulesBlock
from .compile import toolPreferences
from .quality import lintMarks
from .quality import lintSection
from .store import choiceForModule

log = logging.getLogger("learnanything.assistants")


#the compiled assistant profile of a module, None when the module is unknown or the pick fails
def moduleProfile(db, moduleId):
    if not moduleId:
        return None
    try:
        pick = choiceForModule(db, moduleId)
    except Exception:
        log.debug("assistant pick failed", exc_info=True)
        return None
    if pick is None:
        return None
    try:
        return fromPick(pick)
    except Exception:
        log.debug("assistant profile failed", exc_info=True)
        return None


#the rules block of the assistant of a module for one role, empty when there is none
def assistantRules(db, moduleId, role, sectionKind=None, concepts=None, lintResults=None, installed=None):
    profile = moduleProfile(db, moduleId)
    if profile is None:
        return ""
    return rulesBlock(profile, role, sectionKind=sectionKind, concepts=concepts, lintResults=lintResults,
                      installed=installed)


#the messages with a rules block added to the one system message, unchanged when the block is empty
def withRules(messages, block):
    if not block:
        return messages
    if messages and messages[0].role == "system":
        first = ChatMessage("system", messages[0].content + "\n\n" + block)
        rest = list(messages[1:])
        return [first] + rest
    return [ChatMessage("system", block)] + list(messages)


#the tool refs of the assistant of a module for one role, empty when there is none
def assistantTools(db, moduleId, role):
    profile = moduleProfile(db, moduleId)
    if profile is None:
        return []
    return toolPreferences(profile, role)


#the profile the tool router reads, tools and subject, None when the module has no assistant
def toolProfile(db, moduleId, role):
    profile = moduleProfile(db, moduleId)
    if profile is None:
        return None
    return {"id": profile.get("id"), "subject": profile.get("name", ""), "tools": toolPreferences(profile, role)}


#the improver rules of a module with the lint result of each rule marked, empty when there is no assistant
def improverRules(db, moduleId, section, sectionKind="teach"):
    profile = moduleProfile(db, moduleId)
    if profile is None:
        return ""
    try:
        marks = lintMarks(lintSection(profile, section, sectionKind))
    except Exception:
        log.debug("lints failed", exc_info=True)
        marks = {}
    return rulesBlock(profile, "improver", sectionKind=sectionKind, lintResults=marks)
