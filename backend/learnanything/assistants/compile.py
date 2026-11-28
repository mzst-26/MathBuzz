#turns a profile into short prompt blocks per model role, highest priority first and never over the token budget
import copy
import math

from .load import loadProfiles
from .load import rulesFor
from .toolref import toolName

#the token budget of the profile block for each role, docs/research/ASSISTANTS.md 12.4
roleBudgets = {"blueprint": 60, "outline": 120, "section": 300, "tutor": 180, "quick": 120, "creator": 100,
               "video": 80, "improver": 200}
#the most rules each role sees, small models drop later instructions
roleRuleLimits = {"blueprint": 0, "outline": 3, "section": 6, "tutor": 4, "video": 2, "improver": 6, "creator": 0}
gateTexts = {
    "two-attempts": "Give the final answer only after two real attempts by the student.",
    "one-attempt": "Give the final answer only after one real attempt by the student.",
    "hint-only": "Never give the final answer or solution; give hints and questions.",
    "open": "You may give answers, but ask the student to try first.",
}
refuteText = ("When the student holds a misconception: name the wrong idea, why it is tempting, the evidence "
              "against it, then the right idea.")
maxChips = 6
maxTools = 8


#a safe over estimate of the tokens in a text, about four characters or three quarters of a word each
def estimateTokens(text):
    if not text:
        return 0
    byChars = len(text) / 3.6
    byWords = len(text.split()) * 1.4
    return int(math.ceil(max(byChars, byWords)))


#the loaded profile, or None with a message when the id is unknown
def findProfile(profiles, profileId):
    if profileId is None:
        return None
    found = profiles.get(profileId)
    if found is None:
        print(f"Unknown assistant profile {profileId}")
    return found


#join lists of dicts by a key, earlier lists win
def unionBy(lists, key, limit):
    seen = []
    merged = []
    for items in lists:
        for item in items:
            if item[key] in seen:
                continue
            seen.append(item[key])
            merged.append(item)
    return merged[:limit]


#join lists of texts without repeats
def unionTexts(lists, limit):
    merged = []
    for items in lists:
        for text in items:
            if text not in merged:
                merged.append(text)
    return merged[:limit]


#the rules of the primary with the overlay rules added, each marked with where it came from
def combinedRules(primary, overlay):
    rules = []
    for rule in primary["teaching"]:
        item = copy.deepcopy(rule)
        item["from"] = primary["id"]
        item["order"] = 0
        rules.append(item)
    if overlay is not None:
        for rule in overlay["teaching"]:
            item = copy.deepcopy(rule)
            item["from"] = overlay["id"]
            item["order"] = 1
            rules.append(item)
    return rules


#one profile made of a primary, an optional secondary and an optional overlay
def combine(primaryId, secondaryId=None, overlayId=None, profiles=None):
    if profiles is None:
        profiles = loadProfiles()
    primary = findProfile(profiles, primaryId)
    if primary is None:
        primary = profiles["general"]
    secondary = findProfile(profiles, secondaryId)
    overlay = findProfile(profiles, overlayId)
    if secondary is not None and secondary["id"] == primary["id"]:
        secondary = None
    parts = [primary]
    if overlay is not None:
        parts.append(overlay)
    if secondary is not None:
        parts.append(secondary)
    combined = copy.deepcopy(primary)
    combined["teaching"] = combinedRules(primary, overlay)
    checkLists = []
    kindLists = []
    recipeLists = []
    toolLists = []
    for part in parts:
        checkLists.append(part["checks"])
        kindLists.append(part["visuals"].get("kinds", []))
        recipeLists.append(part["visuals"].get("recipes", []))
        toolLists.append(part["tools"])
    combined["checks"] = unionBy(checkLists, "kind", 10)
    combined["visuals"] = {"kinds": unionTexts(kindLists, 8), "recipes": unionTexts(recipeLists, 10)}
    combined["tools"] = unionBy(toolLists, "tool", 12)
    hintLists = [primary["creatorHints"]]
    if overlay is not None:
        hintLists.append(overlay["creatorHints"])
    combined["creatorHints"] = unionTexts(hintLists, 8)
    combined["parts"] = {"primary": primary["id"], "secondary": None, "overlay": None}
    if secondary is not None:
        combined["parts"]["secondary"] = secondary["id"]
    if overlay is not None:
        combined["parts"]["overlay"] = overlay["id"]
    combined["chipSources"] = chipSources(primary, secondary, overlay)
    return combined


#the combined profile of a pick from select.pickProfile
def fromPick(pick, profiles=None):
    return combine(pick["primary"], pick.get("secondary"), pick.get("overlay"), profiles)


#the quick action lists in the order they fill the six chips
def chipSources(primary, secondary, overlay):
    sources = []
    if overlay is None:
        sources.append({"profile": primary["id"], "chips": primary["tutorQuickActions"], "take": maxChips})
    else:
        sources.append({"profile": primary["id"], "chips": primary["tutorQuickActions"], "take": 4})
        sources.append({"profile": overlay["id"], "chips": overlay["tutorQuickActions"], "take": 2})
    if secondary is not None:
        sources.append({"profile": secondary["id"], "chips": secondary["tutorQuickActions"], "take": 1})
    return sources


#sort key for rules, priority first, then primary before overlay, then file order
def ruleOrder(item):
    return (item[0]["priority"], item[0].get("order", 0), item[1])


#the rules of a role in priority order, capped for the role
def rankedRules(profile, role, sectionKind):
    found = rulesFor(profile, role, sectionKind)
    indexed = []
    for i in range(len(found)):
        indexed.append((found[i], i))
    indexed.sort(key=ruleOrder)
    limit = roleRuleLimits.get(role, 6)
    rules = []
    for item in indexed[:limit]:
        rules.append(item[0])
    return rules


#add lines one by one while the block stays in budget, a line that does not fit is skipped
class BlockWriter:

    def __init__(self, budget):
        self.budget = budget
        self.lines = []

    def used(self):
        return estimateTokens("\n".join(self.lines))

    def add(self, line):
        if not line:
            return False
        trial = "\n".join(self.lines + [line])
        if estimateTokens(trial) > self.budget:
            return False
        self.lines.append(line)
        return True

    def text(self):
        return "\n".join(self.lines)


#the header line naming the assistant
def headerLine(profile):
    line = f"Assistant: {profile['title']}."
    parts = profile.get("parts", {})
    if parts.get("overlay"):
        line = f"Assistant: {profile['title']} with the exam coach."
    return line


#the check kinds of a profile as one line
def checksLine(profile, limit=6):
    kinds = []
    for check in profile["checks"][:limit]:
        kinds.append(check["kind"])
    if not kinds:
        return ""
    return "Prefer these check kinds: " + ", ".join(kinds) + "."


#the preferred visuals as one line
def visualsLine(profile, limit=6):
    kinds = profile["visuals"].get("kinds", [])[:4]
    recipes = profile["visuals"].get("recipes", [])[:limit]
    if not kinds and not recipes:
        return ""
    line = "Prefer visuals: " + ", ".join(kinds)
    if recipes:
        line += "; scene recipes " + ", ".join(recipes)
    return line + "."


#the misconceptions for the concepts of a section, general ones when no concept matches
def misconceptionsFor(profile, concepts=None, limit=3):
    wanted = []
    for concept in concepts or []:
        wanted.append(str(concept).lower())
    chosen = []
    for item in profile["misconceptions"]:
        tags = []
        for tag in item["concepts"]:
            tags.append(tag.lower())
        if not tags:
            continue
        for tag in tags:
            if tag in wanted and item not in chosen:
                chosen.append(item)
    if not chosen:
        for item in profile["misconceptions"]:
            if not item["concepts"]:
                chosen.append(item)
    return chosen[:limit]


#the numbered rule lines, with lint marks for the improver
def ruleLines(rules, marks=None):
    lines = []
    for i in range(len(rules)):
        rule = rules[i]
        line = f"{i + 1}. {rule['text']}"
        if marks is not None and rule["id"] in marks:
            if marks[rule["id"]]:
                line += " [lint: pass]"
            else:
                line += " [lint: FAIL, fix this]"
        lines.append(line)
    return lines


#the tutor lines about the answer gate, hints and refutation
def tutorLines(profile):
    gate = profile["tutor"].get("answerGate", "two-attempts")
    hints = profile["tutor"].get("maxHintLevel", 3)
    lines = [gateTexts.get(gate, gateTexts["two-attempts"])]
    lines.append(refuteText)
    lines.append(f"Use a hint ladder of up to {hints} hints, each a little more specific.")
    return lines


#the tool lines of the creator block, one short line each
def toolLines(profile, role, installed=None):
    lines = []
    for ref in toolPreferences(profile, role, installed):
        line = f"{toolName(ref['tool'])}: {', '.join(ref['actions'])}"
        if ref["templates"]:
            line += " (" + ", ".join(ref["templates"][:3]) + ")"
        lines.append(line)
    return lines


#the extras after the rules of each role, in the order they are tried
def roleExtras(profile, role, concepts, installed):
    if role == "section":
        extras = [checksLine(profile), visualsLine(profile)]
        items = misconceptionsFor(profile, concepts)
        if items:
            texts = []
            for item in items:
                texts.append(item["text"])
            extras.append("Wrong ideas to refute: " + "; ".join(texts) + ".")
        if profile["avoid"]:
            extras.append("Never: " + profile["avoid"][0] + ".")
        names = []
        for ref in toolPreferences(profile, "section", installed, 3):
            names.append(toolName(ref["tool"]))
        if installed is not None and names:
            extras.append("At most one visual may be kind artifact with a request line, drawn by " + ", ".join(names)
                          + ".")
        return extras
    if role == "tutor":
        return tutorLines(profile)
    if role == "video":
        return [visualsLine(profile, 4)]
    if role == "outline":
        return [checksLine(profile, 4)]
    if role == "blueprint":
        extras = [checksLine(profile, 5)]
        parts = profile.get("parts", {})
        if profile["id"] == "programming" or parts.get("secondary") == "programming":
            extras.append("Make a unit of kind lab for hands-on code practice.")
        return extras
    if role == "creator":
        extras = []
        if profile["creatorHints"]:
            extras.append("Requests this assistant handles well: " + "; ".join(profile["creatorHints"][:4]) + ".")
        for line in toolLines(profile, "creator", installed):
            extras.append("Tool " + line)
        return extras
    return []


#the profile block for one role, highest priority first and never over budget
def rulesBlock(profile, role, budgetTokens=None, sectionKind=None, concepts=None, lintResults=None,
               installed=None):
    if role not in roleBudgets:
        print(f"Unknown role {role}")
        return ""
    budget = roleBudgets[role]
    if budgetTokens is not None:
        budget = min(budget, budgetTokens)
    writer = BlockWriter(budget)
    if not writer.add(headerLine(profile)):
        return ""
    rules = rankedRules(profile, role, sectionKind)
    if role == "improver":
        writer.add("Check this section against these rules:")
        for line in ruleLines(rules, lintResults or {}):
            writer.add(line)
        return writer.text()
    if rules:
        writer.add("Teaching rules, most important first:")
    for line in ruleLines(rules):
        writer.add(line)
    for line in roleExtras(profile, role, concepts, installed):
        writer.add(line)
    return writer.text()


#the quick action chips of a profile, four to six, the overlay and secondary add theirs
def quickActions(profile, limit=maxChips):
    sources = profile.get("chipSources")
    if sources is None:
        sources = [{"profile": profile["id"], "chips": profile["tutorQuickActions"], "take": limit}]
    chips = []
    labels = []
    for source in sources:
        taken = 0
        for chip in source["chips"]:
            if taken >= source["take"] or len(chips) >= limit:
                break
            if chip["label"] in labels:
                continue
            item = copy.deepcopy(chip)
            item["id"] = source["profile"] + "." + chip["id"]
            item["profile"] = source["profile"]
            chips.append(item)
            labels.append(chip["label"])
            taken += 1
    return chips


#the prompt of one chip, cut to the quick action budget
def quickActionPrompt(profile, chipId, budgetTokens=None):
    budget = roleBudgets["quick"]
    if budgetTokens is not None:
        budget = min(budget, budgetTokens)
    for chip in quickActions(profile):
        pieces = chip["id"].split(".", 1)
        if chip["id"] != chipId and pieces[-1] != chipId:
            continue
        words = chip["prompt"].split()
        while words and estimateTokens(" ".join(words)) > budget:
            words = words[:-1]
        return " ".join(words)
    print(f"Unknown quick action {chipId}")
    return None


#the tools a role should prefer, only installed ones when the list is given
def toolPreferences(profile, role, installed=None, limit=maxTools):
    found = []
    for ref in profile["tools"]:
        if ref["roles"] and role not in ref["roles"]:
            continue
        if installed is not None and ref["tool"] not in installed:
            continue
        found.append({"tool": ref["tool"], "actions": list(ref["actions"]), "templates": list(ref["templates"])})
    return found[:limit]


#the check kinds of a profile with how each is verified
def checkKinds(profile):
    kinds = []
    for check in profile["checks"]:
        kinds.append({"kind": check["kind"], "verify": check["verify"]})
    return kinds
