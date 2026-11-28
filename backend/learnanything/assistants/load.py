#reads the profile files, checks them and merges a child profile into the profile it extends
import copy
import json
import logging
import os

from ..core.schema import errorText
from ..core.schema import validate
from . import quality
from .spec import profileSchema
from .spec import roleNames
from .spec import sectionKinds
from .toolref import toolProblems

log = logging.getLogger("learnanything.assistants")
profileFolder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "profiles")
recipeFile = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "recipes.json")
#a rule may have at most this many words, small models follow short rules better
maxRuleWords = 25
#at most this many rules apply to one role and one section kind
maxRulesPerRole = 6
#loaded profiles by folder, filled on first use
cache = {}


#the recipe ids of the scene kit
def recipeIds():
    try:
        with open(recipeFile, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        print(f"Could not read {recipeFile}")
        return []
    ids = []
    for item in data.get("recipes", []):
        ids.append(item["id"])
    return ids


#read one profile file, return the clean dict or None
def readProfile(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as error:
        log.warning("assistant profile %s could not be read: %s", path, error)
        return None
    clean, errors = validate(profileSchema, data)
    if errors:
        log.warning("assistant profile %s is invalid: %s", path, errorText(errors))
        return None
    return clean


#the rules of a parent with a childs drops and overrides applied
def mergeRules(parentRules, childRules, drop):
    childIds = []
    for rule in childRules:
        childIds.append(rule["id"])
    merged = []
    for rule in parentRules:
        if rule["id"] in drop or rule["id"] in childIds:
            continue
        merged.append(rule)
    for rule in childRules:
        merged.append(rule)
    return merged


#join two lists of dicts by one key, the first list wins on equal keys
def mergeBy(first, second, key):
    seen = []
    merged = []
    for item in first + second:
        if item[key] in seen:
            continue
        seen.append(item[key])
        merged.append(item)
    return merged


#join two lists of texts without repeats
def mergeTexts(first, second, limit):
    merged = []
    for text in first + second:
        if text not in merged:
            merged.append(text)
    return merged[:limit]


#the childs list when it has one, else the parents
def childOrParent(child, parent, key):
    if child[key]:
        return copy.deepcopy(child[key])
    return copy.deepcopy(parent[key])


#merge a child profile into its parent, lists merge and the child wins on equal ids
def mergeProfile(parent, child):
    merged = copy.deepcopy(child)
    merged["teaching"] = mergeRules(parent["teaching"], child["teaching"], child["drop"])
    merged["checks"] = mergeBy(child["checks"], parent["checks"], "kind")
    kinds = mergeTexts(child["visuals"].get("kinds", []), parent["visuals"].get("kinds", []), 12)
    recipes = mergeTexts(child["visuals"].get("recipes", []), parent["visuals"].get("recipes", []), 12)
    merged["visuals"] = {"kinds": kinds, "recipes": recipes}
    merged["tools"] = mergeBy(child["tools"], parent["tools"], "tool")[:10]
    merged["misconceptions"] = mergeBy(child["misconceptions"], parent["misconceptions"], "id")[:10]
    merged["avoid"] = mergeTexts(child["avoid"], parent["avoid"], 8)
    for key in ("tutorQuickActions", "creatorHints", "workflow", "differences"):
        merged[key] = childOrParent(child, parent, key)
    merged["toolkit"] = {
        "first": mergeTexts(child["toolkit"].get("first", []), parent["toolkit"].get("first", []), 12),
        "avoid": mergeTexts(child["toolkit"].get("avoid", []), parent["toolkit"].get("avoid", []), 8)}
    tutor = copy.deepcopy(parent["tutor"])
    tutor.update(child["tutor"])
    merged["tutor"] = tutor
    return merged


#the rules of a profile that apply to one role and one section kind
def rulesFor(profile, role, sectionKind=None):
    found = []
    for rule in profile["teaching"]:
        if role not in rule["roles"]:
            continue
        if sectionKind is not None and rule["sections"] and sectionKind not in rule["sections"]:
            continue
        found.append(rule)
    return found


#problems a schema cannot see, empty when the merged profile is fine
def profileProblems(profile, recipes):
    problems = []
    for rule in profile["teaching"]:
        if len(rule["text"].split()) > maxRuleWords:
            problems.append(f"rule {rule['id']} has more than {maxRuleWords} words")
        if rule["lint"] and rule["lint"] not in quality.lintRegistry:
            problems.append(f"rule {rule['id']} names unknown lint {rule['lint']}")
    for role in roleNames:
        for kind in sectionKinds:
            count = len(rulesFor(profile, role, kind))
            if count > maxRulesPerRole:
                problems.append(f"{count} rules apply to role {role} in {kind} sections")
    for ref in profile["tools"]:
        problems.extend(toolProblems(ref))
    for recipe in profile["visuals"].get("recipes", []):
        if recipes and recipe not in recipes:
            problems.append(f"unknown recipe {recipe}")
    chips = len(profile["tutorQuickActions"])
    if chips < 4 or chips > 6:
        problems.append(f"{chips} quick actions, a profile needs 4 to 6")
    return problems


#read every profile of a folder, return raw profiles by id
def readFolder(folder):
    raw = {}
    if not os.path.isdir(folder):
        print(f"Profile folder not found {folder}")
        return raw
    names = sorted(os.listdir(folder))
    for name in names:
        if not name.endswith(".json"):
            continue
        profile = readProfile(os.path.join(folder, name))
        if profile is None:
            continue
        if profile["id"] + ".json" != name:
            log.warning("assistant profile %s has id %s, skipped", name, profile["id"])
            continue
        raw[profile["id"]] = profile
    return raw


#resolve extends for every profile, a missing parent or a chain longer than one is skipped
def resolveAll(raw):
    merged = {}
    for profileId in raw:
        profile = raw[profileId]
        parentId = profile["extends"]
        if parentId is None:
            merged[profileId] = copy.deepcopy(profile)
            continue
        parent = raw.get(parentId)
        if parent is None or parent["extends"] is not None:
            log.warning("assistant profile %s extends %s which cannot be used, skipped", profileId, parentId)
            continue
        merged[profileId] = mergeProfile(parent, profile)
    return merged


#load, merge and check every profile, bad ones are logged and skipped, never a crash
def loadProfiles(folder=None, refresh=False):
    if folder is None:
        folder = profileFolder
    if folder in cache and not refresh:
        return cache[folder]
    merged = resolveAll(readFolder(folder))
    recipes = recipeIds()
    good = {}
    for profileId in merged:
        problems = profileProblems(merged[profileId], recipes)
        if problems:
            log.warning("assistant profile %s skipped: %s", profileId, "; ".join(problems[:6]))
            continue
        good[profileId] = merged[profileId]
    cache[folder] = good
    return good


#one profile by id, the general profile when the id is unknown
def profileById(profileId, folder=None):
    profiles = loadProfiles(folder)
    found = profiles.get(profileId)
    if found is None:
        return profiles.get("general")
    return found


#the problems of every profile file, for tests and the start up check
def allProblems(folder=None):
    if folder is None:
        folder = profileFolder
    found = {}
    merged = resolveAll(readFolder(folder))
    recipes = recipeIds()
    for profileId in merged:
        problems = profileProblems(merged[profileId], recipes)
        if problems:
            found[profileId] = problems
    return found
