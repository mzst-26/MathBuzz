#the starter set a first run installs, one natural voice, a small and a medium model, light tools
import json
import time
from pathlib import Path

starterFile = Path(__file__).resolve().parent / "starter.json"
markerName = "setup-done.json"


#the starter definition from starter.json
def loadStarter(path=None):
    if path is None:
        path = starterFile
    return json.loads(Path(path).read_text("utf-8"))


#the small and the medium model for an amount of memory, the biggest row that fits
def modelsFor(starter, memoryGb):
    chosen = starter["byMemory"][0]
    for row in starter["byMemory"]:
        if memoryGb >= row["minGb"]:
            chosen = row
    return chosen["small"], chosen["medium"]


#the component ids of the starter set for this machine in install order
def starterIds(starter, env):
    small, medium = modelsFor(starter, env.memoryGb)
    ids = [starter["runtime"]]
    ids.extend(starter["voices"])
    ids.append(starter["embed"])
    ids.append(small)
    if medium != small:
        ids.append(medium)
    ids.extend(starter["tools"])
    return ids


#the id of the model that is loaded into memory after the install
def preloadId(starter, env):
    small, medium = modelsFor(starter, env.memoryGb)
    if starter.get("preload") == "medium":
        return medium
    return small


#the rows to show, with their sizes and the total, the needs of each id are included
def starterRows(ids, jobs, components):
    order = jobs.expand(ids)
    rows = []
    total = 0
    for cid in order:
        item = components[cid]
        rows.append({"id": cid, "name": item["name"], "kind": item["kind"], "sizeMb": item["sizeMb"]})
        total += item["sizeMb"]
    return rows, total


#the text of a size in megabytes
def sizeText(sizeMb):
    if sizeMb >= 1000:
        return f"{sizeMb / 1000:.1f} GB"
    return f"{sizeMb} MB"


#the marker file of a finished first run
def markerPath(dataDir):
    return Path(dataDir) / markerName


#true when the first run setup was done or declined
def setupDone(dataDir):
    return markerPath(dataDir).is_file()


#write the marker, it records what was installed and what failed
def writeMarker(dataDir, os, installed, failed, declined=False):
    Path(dataDir).mkdir(parents=True, exist_ok=True)
    body = {"at": int(time.time()), "os": os, "installed": installed, "failed": failed, "declined": declined}
    markerPath(dataDir).write_text(json.dumps(body, indent=2), "utf-8")
