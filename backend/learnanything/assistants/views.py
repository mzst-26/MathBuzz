#the json the web interface shows, the list of assistants and the choice of one module
from .compile import combine
from .compile import quickActions
from .load import loadProfiles
from .select import mathsProfiles
from .specialists import isInstalled
from .toolref import toolName

#the order the picker lists assistants in
listOrder = ["general", "maths", "programming", "sciences", "physics", "chemistry", "biology", "languages",
             "humanities", "writing", "music", "art", "business", "exam"]
methodTexts = {
    "clear": "Picked from your request and materials",
    "blend": "Your course mixes two subjects, so two assistants work together",
    "ambiguous": "Not sure yet which subject fits, using the general assistant",
    "general": "No specialised assistant fits clearly",
    "model": "Picked by a small model because the keywords were not clear",
    "student": "You chose this assistant",
}


#the short public card of one profile, what it does differently, its workflow and its tools
def profileCard(profile):
    tools = []
    for ref in profile["tools"]:
        tools.append({"id": ref["tool"], "name": toolName(ref["tool"])})
    checks = []
    for check in profile["checks"]:
        checks.append(check["kind"])
    chips = []
    for chip in profile["tutorQuickActions"]:
        chips.append(chip["label"])
    workflow = []
    for step in profile["workflow"]:
        workflow.append({"step": step["step"], "label": step["label"], "minutes": step["minutes"]})
    return {"id": profile["id"], "name": profile["name"], "title": profile["title"], "summary": profile["summary"],
            "kind": profile["kind"], "extends": profile["extends"], "differences": list(profile["differences"]),
            "workflow": workflow, "tools": tools, "checks": checks, "quick_actions": chips,
            "avoid": list(profile["avoid"])}


#the maths specialists for the picker, the router first then the specialists,
#each with its model and whether it is trained
def assistantList(profiles=None, installed=None):
    if profiles is None:
        profiles = loadProfiles()
    cards = []
    for profileId in mathsProfiles:
        profile = profiles.get(profileId)
        if profile is None:
            continue
        card = profileCard(profile)
        model = profile.get("model")
        card["automatic"] = profileId == "maths"
        if card["automatic"]:
            card["name"] = "Automatic (maths router)"
            card["title"] = "Automatic (maths router)"
            card["summary"] = "Routes each unit to the best specialist."
        card["model"] = model
        card["trained"] = bool(model) and isInstalled(model, installed)
        card["modelRoles"] = list(profile.get("modelRoles") or [])
        card["visuals"] = list((profile.get("visuals") or {}).get("kinds", []))
        cards.append(card)
    return {"assistants": cards}


#sort key for scores, highest first
def scoreOrder(item):
    return (-item[1], item[0])


#the five best scores for the why line
def topScores(scores):
    items = list(scores.items())
    items.sort(key=scoreOrder)
    found = []
    for item in items[:5]:
        if item[1] > 0:
            found.append({"id": item[0], "score": item[1]})
    return found


#the badge text, such as Maths tutor + Programming with the exam coach
def badgeLabel(profiles, pick):
    primary = profiles.get(pick["primary"]) or profiles["general"]
    label = primary["title"]
    secondary = profiles.get(pick.get("secondary") or "")
    if secondary is not None:
        label += " + " + secondary["name"]
    if pick.get("overlay"):
        label += " + Exam coach"
    return label


#the module view of the assistant choice, with the combined quick actions and tools
def moduleView(moduleId, pick, override, profiles=None):
    if profiles is None:
        profiles = loadProfiles()
    combined = combine(pick["primary"], pick.get("secondary"), pick.get("overlay"), profiles)
    chips = []
    for chip in quickActions(combined):
        chips.append({"id": chip["id"], "label": chip["label"], "strategy": chip["strategy"], "tool": chip["tool"]})
    tools = []
    for ref in combined["tools"]:
        tools.append({"id": ref["tool"], "name": toolName(ref["tool"])})
    source = "auto"
    if override:
        source = "student"
    secondaryCard = None
    if pick.get("secondary") in profiles:
        secondaryCard = profileCard(profiles[pick["secondary"]])
    overlayCard = None
    if pick.get("overlay") in profiles:
        overlayCard = profileCard(profiles[pick["overlay"]])
    primary = profiles.get(combined["id"]) or profiles["general"]
    return {"module_id": moduleId, "primary": combined["id"], "secondary": pick.get("secondary"),
            "overlay": pick.get("overlay"), "method": pick["method"],
            "method_text": methodTexts.get(pick["method"], ""), "source": source, "label": badgeLabel(profiles, pick),
            "why": list(pick.get("why", [])), "exam_why": list(pick.get("examWhy", [])),
            "scores": topScores(pick.get("scores", {})), "override": dict(override or {}),
            "card": profileCard(primary), "secondary_card": secondaryCard, "overlay_card": overlayCard,
            "quick_actions": chips, "tools": tools}
