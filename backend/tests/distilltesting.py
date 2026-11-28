#helpers shared by the distillation tests
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(root / "distill"))

import common
import generate

realConfig = json.loads((root / "distill" / "config.json").read_text())


#a config like the real one with every path inside a temp folder
def makeConfig(tmp):
    config = json.loads(json.dumps(realConfig))
    config["paths"] = {"topics": str(root / "distill" / "topics.txt"), "data": str(Path(tmp) / "data"),
                       "work": str(Path(tmp) / "work"), "reports": str(Path(tmp) / "reports")}
    path = Path(tmp) / "config.json"
    path.write_text(json.dumps(config))
    return str(path), config


#run the fake generation of a few topics
def fakeGenerate(path, limit=4):
    return generate.main(["--config", path, "--fake", "--limit", str(limit)])


#write training rows of one role by hand
def writeTrain(config, role, count):
    rows = []
    for i in range(count):
        rows.append({"messages": [{"role": "system", "content": "s"}, {"role": "user", "content": f"q{i}"},
                                  {"role": "assistant", "content": f"a{i}"}]})
    folder = Path(config["paths"]["data"]) / role
    common.writeJsonl(folder / "train.jsonl", rows)
    common.writeJsonl(folder / "valid.jsonl", rows[:1])
    (folder / "stats.json").write_text(json.dumps({"trainTokens": 60000}))
