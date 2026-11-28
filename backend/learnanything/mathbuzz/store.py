#one local learner saved as json in the data folder
import json
import threading
from pathlib import Path

lock = threading.Lock()
dataDir = None


#set the data folder, tests point this at a temporary one
def setDataDir(path):
    global dataDir
    dataDir = Path(path)


def filePath():
    folder = dataDir
    if folder is None:
        from ..config import projectRoot
        folder = projectRoot / "data"
    return Path(folder) / "mathbuzz.json"


def load():
    with lock:
        try:
            data = json.loads(filePath().read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"mastery": {}, "goal": None}


def save(state):
    with lock:
        target = filePath()
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(".tmp")
        temp.write_text(json.dumps(state), encoding="utf-8")
        temp.replace(target)


#delete the saved learner, the next load starts from nothing
def remove():
    with lock:
        try:
            filePath().unlink()
        except FileNotFoundError:
            pass
