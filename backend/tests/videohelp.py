#helpers shared by the video tests, a ready unit, waiting for a video and a provider that records the prompts
import json
import time
import unittest

from testing import AppTestCase

from learnanything.ai.fake import FakeProvider

notes = b"""# Reinforcement learning

## Rewards and returns
An agent acts in an environment and receives a reward. The return adds up future rewards.

## Discounting
A discount factor gamma between 0 and 1 makes later rewards count less, so the return stays finite.

## Q-learning
Q-learning updates action values towards the reward plus the discounted best next value.
"""


#start a module from a short request and a notes file, return its id
def createModule(client, text="I want to learn the probability and expected value maths of reinforcement learning"):
    files = [("files", ("rl.md", notes, "text/markdown"))]
    data = {"request": text, "prefs": json.dumps({"code_language": "python"})}
    r = client.post("/api/modules", data=data, files=files)
    assert r.status_code == 200, r.text
    return r.json()["id"]


#wait until a module has been built
def waitReady(client, mid, timeout=60.0):
    deadline = time.time() + timeout
    m = {}
    while time.time() < deadline:
        m = client.get(f"/api/modules/{mid}").json()
        if m["status"] != "building" and m["build"] is None:
            return m
        time.sleep(0.1)
    raise AssertionError(f"module did not finish: {m.get('status')} {m.get('build')}")


#a module with one ready unit, return its id and the unit
def readyUnit(client):
    mid = createModule(client)
    m = waitReady(client, mid)
    uid = m["units"][0]["id"]
    deadline = time.time() + 60
    while time.time() < deadline:
        u = client.get(f"/api/units/{uid}").json()
        if u["status"] == "ready":
            return uid, u
        time.sleep(0.1)
    raise AssertionError("unit not ready")


#the first teaching section of a unit that has steps
def teach(u):
    for s in u["page"]["sections"]:
        if s["kind"] == "teach" and s.get("steps"):
            return s
    return None


#ask for a video, return the answer
def make(client, uid, **body):
    r = client.post(f"/api/units/{uid}/videos", json=body)
    assert r.status_code == 202, r.text
    return r.json()


#wait until a video is done, failed or cancelled, record is a list that gets each new state
def waitVideo(client, vid, timeout=60.0, record=None):
    deadline = time.time() + timeout
    v = {}
    while time.time() < deadline:
        v = client.get(f"/api/videos/{vid}").json()
        if record is not None:
            snap = (v["status"], v["scenes_ready"], v["scene_total"])
            if not record or record[-1] != snap:
                record.append(snap)
        if v["status"] in ("done", "failed", "cancelled"):
            return v
        time.sleep(0.02)
    raise AssertionError(f"video did not finish: {v.get('status')}")


#the database of the running app
def vdb(client):
    return client.app.state.ctx.db


#a fake provider that keeps every video prompt so tests can check what the model was told
class Recorder(FakeProvider):

    def __init__(self):
        super().__init__()
        self.prompts = []

    async def chat(self, model, messages, opts):
        title = (opts.schema or {}).get("title", "")
        if title in ("VideoPlan", "VideoScene"):
            system = []
            user = []
            for m in messages:
                if m.role == "system":
                    system.append(m.content)
                if m.role == "user":
                    user.append(m.content)
            self.prompts.append((title, "\n".join(system), "\n".join(user)))
        return await super().chat(model, messages, opts)


#a test case with a running app and a recording provider
class VideoCase(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp(Recorder())
