#runs the example of every browser tool template through the real runner and writes the specs for the gallery and tests
import asyncio
import json
import os
import sys
import tempfile

webDir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(webDir), "backend"))

from learnanything.tools.artifacts import ArtifactStore
from learnanything.tools.detect import Detector
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.runner import ToolRunner

outPath = os.path.join(webDir, "src", "tools", "__fixtures__", "browserSpecs.json")


#a holder with no sandbox, browser tools never need one
class Holder:
    sandbox = None


async def main():
    registry = ToolRegistry(detector=Detector(searchPath=""))
    problems = registry.load()
    if problems:
        print("registry problems", problems)
        return 1
    await registry.detect()
    folder = tempfile.mkdtemp(prefix="la-specs-")
    runner = ToolRunner(registry, ArtifactStore(os.path.join(folder, "artifacts")), Holder(), workRoot=folder)
    docs = []
    failed = 0
    for toolId in registry.tools:
        manifest = registry.tool(toolId)
        if manifest.get("runsIn") != "browser":
            continue
        for action in manifest["actions"]:
            for card in registry.templatesFor(toolId, action["id"]):
                job = await runner.submit(toolId, action["id"], card["id"], card["example"])
                if job["status"] != "done":
                    print(f"{toolId} {card['id']} failed {job.get('error')}")
                    failed += 1
                    continue
                docs.append(job["artifact"]["result"])
    await runner.stop()
    with open(outPath, "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False)
    print(f"wrote {len(docs)} specs to {outPath}")
    return failed


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
