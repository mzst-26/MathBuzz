#shared builders for the module tests, a module made through the api, waits and page walkers
import json
import time

from testing import sseEvents

notes = b"""# Reinforcement learning

## Rewards and returns
An agent acts in an environment and receives a reward. The return adds up future rewards.

## Discounting
A discount factor gamma between 0 and 1 makes later rewards count less, so the return stays finite.

## Q-learning
Q-learning updates action values towards the reward plus the discounted best next value.
"""
defaultRequest = "I want to learn reinforcement learning maths for my coursework"


#a new module through the api with the notes file unless files are given, returns its id
def createModule(client, text=defaultRequest, files=None, prefs=None):
    if files is None:
        files = [("files", ("rl.md", notes, "text/markdown"))]
    if prefs is None:
        prefs = {"code_language": "python"}
    r = client.post("/api/modules", data={"request": text, "prefs": json.dumps(prefs)}, files=files or None)
    if r.status_code != 200:
        raise AssertionError(r.text)
    return r.json()["id"]


#wait until a module is built and nothing is left to write
def waitReady(client, mid, timeout=60.0):
    deadline = time.time() + timeout
    m = None
    while time.time() < deadline:
        m = client.get(f"/api/modules/{mid}").json()
        if m["status"] != "building" and m["build"] is None:
            return m
        time.sleep(0.1)
    raise AssertionError(f"module did not finish: {m['status']} {m['build']}")


#the database of a test app
def dbOf(client):
    return client.app.state.ctx.db


#wait until a function gives something true and return it
def waitUntil(fn, timeout=30.0, step=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        v = fn()
        if v:
            return v
        time.sleep(step)
    raise AssertionError("condition not met in time")


#a visual and the visuals of its code stages
def walkVisuals(v):
    out = [v]
    for st in v.get("stages", []):
        if st.get("visual"):
            out.extend(walkVisuals(st["visual"]))
    return out


#every step of a page
def allSteps(page):
    steps = []
    for sec in page["sections"]:
        steps.extend(sec.get("steps") or [])
    return steps


#every block of a page
def allBlocks(page):
    blocks = []
    for st in allSteps(page):
        blocks.extend(st["blocks"])
    return blocks


#the blocks of one type on a page
def blocksOfType(page, kind):
    out = []
    for b in allBlocks(page):
        if b["type"] == kind:
            out.append(b)
    return out


#the block types and visual kinds used on a page
def pageInventory(page):
    blocks = set()
    visuals = set()
    for sec in page["sections"]:
        if sec.get("panel"):
            for v in walkVisuals(sec["panel"]):
                visuals.add(v["kind"])
    for b in allBlocks(page):
        blocks.add(b["type"])
        if b["type"] == "visual":
            for v in walkVisuals(b["visual"]):
                visuals.add(v["kind"])
    return blocks, visuals


#the section of a page with this id
def sectionById(page, sectionId):
    for s in page["sections"]:
        if s["id"] == sectionId:
            return s
    return None


#the positions of the units in the order they became ready
def readyOrder(client, mid):
    order = []
    for e in dbOf(client).all("SELECT payload_json FROM events WHERE space_id=? AND kind='unit_ready' ORDER BY id",
                              (mid,)):
        order.append(json.loads(e["payload_json"])["position"])
    return order


#unit id, section id and ok of every section written in a module, in order
def written(client, mid):
    out = []
    for e in dbOf(client).all("SELECT payload_json FROM events WHERE space_id=? AND kind='section_written' ORDER BY id",
                              (mid,)):
        p = json.loads(e["payload_json"])
        out.append((p["unit"], p["section"], p["ok"]))
    return out


#the module once every unit has its outline, else None
def allOutlined(client, mid):
    m = client.get(f"/api/modules/{mid}").json()
    if len(m["units"]) != 5:
        return None
    for u in m["units"]:
        if u["status"] == "planned":
            return None
    return m


#the action of one creator turn
def creatorAction(client, mid, text):
    events = sseEvents(client.post(f"/api/modules/{mid}/creator", json={"text": text}))
    for e in events:
        if e["type"] == "action":
            return e["action"]
    return None


#true when any of the texts holds the part
def anyHas(texts, part):
    for t in texts:
        if part in t:
            return True
    return False


#a function with its arguments bound, for waitUntil
class Bound:

    def __init__(self, fn, *args):
        self.fn = fn
        self.args = args

    def __call__(self):
        return self.fn(*self.args)
