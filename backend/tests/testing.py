#shared builders for the tests, the app, a test client, the fake provider and small helpers
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from unittest import mock

#test suite only, this container has no bubblewrap so exercises run with the in process guard alone
os.environ["LA_TEST_UNSANDBOXED"] = "1"
#the background improver never starts on its own in tests, test_refine.py drives it step by step
os.environ.setdefault("LA_REFINE_IDLE_S", "1000000")

from starlette.testclient import TestClient

from learnanything.ai.fake import FakeProvider
from learnanything.app import createApp
from learnanything.config import Settings

#the app token every test client sends
token = "test-token-123"


#settings for a test app with its data in a folder
def makeSettings(folder):
    settings = Settings()
    settings.dataDir = Path(folder) / "data"
    settings.fakeLlm = True
    settings.openBrowser = False
    settings.extractTimeoutS = 60
    return settings


#a test client for a new app, use it with a with block or enterContext so the app starts
def makeClient(settings, provider=None, headers=None):
    if provider is None:
        provider = FakeProvider()
    app = createApp(settings, provider=provider, token=token)
    if headers is None:
        headers = {"x-la-token": token}
    return TestClient(app, base_url="http://localhost", headers=headers)


#the background work tests expect a big computer, so the low memory switch is off until the test ends
def lowMemoryOff(test):
    patcher = mock.patch.dict(os.environ, {"MATHBUZZ_LOW_MEMORY": "0"})
    patcher.start()
    test.addCleanup(patcher.stop)


#a temporary folder that is removed when the test ends
def tempFolder(test):
    folder = tempfile.mkdtemp(prefix="la-test-")
    test.addCleanup(shutil.rmtree, folder, True)
    return Path(folder)


#a test case with a running app, a client and the fake provider
class AppTestCase:

    #call from setUp of a unittest.TestCase
    def startApp(self, provider=None):
        self.folder = tempFolder(self)
        self.settings = makeSettings(self.folder)
        if provider is None:
            provider = FakeProvider()
        self.provider = provider
        self.client = self.enterContext(makeClient(self.settings, provider))
        return self.client


#wait until every job of a space is done or failed
def waitJobs(client, spaceId, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        jobs = client.get(f"/api/spaces/{spaceId}/jobs").json()
        finished = True
        for job in jobs:
            if job["status"] not in ("done", "failed"):
                finished = False
        if jobs and finished:
            return jobs
        if not jobs:
            time.sleep(0.2)
            again = client.get(f"/api/spaces/{spaceId}/jobs").json()
            if not again:
                return []
        time.sleep(0.2)
    raise AssertionError("jobs did not finish in time")


#the events of a server sent events response
def sseEvents(response):
    events = []
    for line in response.text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


#a small valid PDF with one Helvetica text line per paragraph
def makePdf(pages):
    objects = []
    kids = []
    for i in range(len(pages)):
        kids.append(f"{4 + 2 * i} 0 R")
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i in range(len(pages)):
        lines = []
        y = 760
        for paragraph in pages[i].split("\n"):
            safe = paragraph.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            lines.append(f"BT /F1 11 Tf 50 {y} Td ({safe}) Tj ET")
            y -= 16
        stream = "\n".join(lines).encode()
        page = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> "
                f"/Contents {5 + 2 * i} 0 R >>")
        objects.append(page.encode())
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i in range(len(objects)):
        offsets.append(len(out))
        out += f"{i + 1} 0 obj\n".encode() + objects[i] + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)
