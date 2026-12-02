#the toolkit, one shelf per kind of thing, each shelf is the one list a scout reads
import json
from pathlib import Path

from .domains import domainsOf

shelfFile = Path(__file__).resolve().parent / "shelves.json"
shelfNames = ["interactive", "diagram", "tool", "practice", "media"]
#tool manifest subjects mapped to the domains used here
subjectDomain = {"computer science": "coding", "maths": "maths", "biology": "science", "chemistry": "science",
                 "physics": "science", "music": "music", "art": "art", "history": "humanities",
                 "business": "business", "languages": "language", "medicine": "health", "all": "general"}
cache = {}


#the fixed shelves from the data file
def fixedShelves():
    if "fixed" not in cache:
        cache["fixed"] = json.loads(shelfFile.read_text("utf-8"))
    return cache["fixed"]


#the tool shelf is built from the manifests of the installed tools, nothing is written twice
def toolShelf(installed):
    items = []
    if not installed:
        return items
    for toolId in installed:
        entry = installed[toolId]
        domains = []
        for sub in entry.get("subjects", []):
            d = subjectDomain.get(sub.lower(), "")
            if d and d not in domains:
                domains.append(d)
        if not domains:
            domains = ["general"]
        items.append({"id": "tool:" + toolId, "name": entry["name"], "domains": domains,
                      "cues": entry.get("keywords", [])[:12], "use": entry.get("summary", "")[:120]})
    return items


#the items of one shelf, installed is a dict of tool manifests by id or None
def shelf(name, installed=None):
    if name == "tool":
        return toolShelf(installed)
    return fixedShelves().get(name, [])


#the manifests of the installed tools by id
def installedManifests(ctx):
    service = getattr(ctx, "tools", None)
    if service is None or not service.detected:
        return {}
    out = {}
    for toolId in service.registry.installedIds():
        entry = service.registry.tools.get(toolId)
        if entry:
            out[toolId] = entry["manifest"]
    return out


#the domains a shelf item belongs to, as a quick check against the course domains
def matchesDomain(item, domains):
    have = item.get("domains", [])
    if "general" in have:
        return True
    for d in domains:
        if d in have:
            return True
    return False


#the domains of a module from its title and request
def moduleDomains(module):
    return domainsOf((module.get("title") or "") + " " + (module.get("goal") or "")[:300])
