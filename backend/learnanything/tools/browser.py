#browser tools, their templates are json spec skeletons that our code fills with checked params and the browser draws
import asyncio
import copy
import json
import logging
import os
import shutil
import tempfile
from pathlib import Path

log = logging.getLogger("learnanything.tools")
#the biggest spec a browser tool may hand to the page
maxSpecBytes = 2 * 1024 * 1024
#the name of the file a browser artefact keeps its spec in
specFile = "spec.json"


#true when a value is a param slot like {"$param": "title"}
def isSlot(value):
    if not isinstance(value, dict) or "$param" not in value:
        return False
    for key in value:
        if key not in ("$param", "default"):
            return False
    return isinstance(value["$param"], str)


#the skeleton with every slot replaced by a copy of its param, never by text substitution
def fillSkeleton(value, params):
    if isSlot(value):
        name = value["$param"]
        if name in params:
            return copy.deepcopy(params[name])
        return copy.deepcopy(value.get("default"))
    if isinstance(value, dict):
        filled = {}
        for key in value:
            filled[key] = fillSkeleton(value[key], params)
        return filled
    if isinstance(value, list):
        items = []
        for item in value:
            items.append(fillSkeleton(item, params))
        return items
    return copy.deepcopy(value)


#the param names a skeleton uses
def skeletonParams(value, found=None):
    if found is None:
        found = []
    if isSlot(value):
        if value["$param"] not in found:
            found.append(value["$param"])
        return found
    if isinstance(value, dict):
        for key in value:
            skeletonParams(value[key], found)
    if isinstance(value, list):
        for item in value:
            skeletonParams(item, found)
    return found


#read a skeleton file, return the data and a problem text
def readSkeleton(path):
    try:
        data = json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError) as error:
        return None, f"cannot read {Path(path).name}: {error}"
    if not isinstance(data, dict):
        return None, f"{Path(path).name} is not a json object"
    return data, ""


#the problems of a skeleton, it needs a kind and may only name params its schema has
def skeletonProblems(skeleton, schema, templateId):
    problems = []
    kind = skeleton.get("kind")
    if not isinstance(kind, str) or not kind:
        problems.append(f"template {templateId} skeleton has no kind")
    known = schema.get("properties", {})
    for name in skeletonParams(skeleton):
        if name not in known:
            problems.append(f"template {templateId} skeleton names {name}, which its schema does not have")
    return problems


#makes the spec of one call and stores it like any other artefact, no process runs
class BrowserExecution:

    def __init__(self, runner, call, params, module):
        self.runner = runner
        self.call = call
        self.params = params
        self.module = module

    #the filled spec or None with a problem text
    def buildSpec(self):
        skeleton, problem = readSkeleton(self.call["templateFile"])
        if skeleton is None:
            return None, problem
        spec = fillSkeleton(skeleton, self.params)
        builder = getattr(self.module, "buildSpec", None)
        if not callable(builder):
            return spec, ""
        try:
            spec = builder(self.call, self.params, spec)
        except Exception as error:
            #a tool file crash must end this job only, never the runner
            log.exception("buildSpec of %s failed", self.call["tool"])
            return None, f"The tool call could not be prepared ({error.__class__.__name__})."
        if not isinstance(spec, dict):
            return None, "The tool call could not be prepared."
        return spec, ""

    #build the spec, save it as spec.json and return the manifest or an error text
    async def run(self):
        spec, problem = self.buildSpec()
        if spec is None:
            return None, problem
        doc = {"renderer": self.call["tool"], "template": self.call["template"],
               "templateVersion": self.call["templateVersion"], "toolVersion": self.call["version"], "spec": spec}
        text = json.dumps(doc, ensure_ascii=False)
        if len(text.encode("utf-8")) > maxSpecBytes:
            return None, "The spec is too big for the page."
        root = self.runner.workRoot
        if root is not None:
            os.makedirs(root, exist_ok=True)
        workDir = tempfile.mkdtemp(prefix="la-browser-", dir=root)
        try:
            path = os.path.join(workDir, specFile)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            meta = {"tool": self.call["tool"], "action": self.call["id"], "template": self.call["template"],
                    "params": self.params, "quality": self.call["quality"], "toolVersion": self.call["version"],
                    "templateVersion": self.call["templateVersion"], "log": "", "ms": 0, "runsIn": "browser"}
            #the store copies and hashes on a worker thread like the process tools do
            manifest = await asyncio.to_thread(self.runner.store.save, self.call["key"], [path], meta, doc)
        finally:
            shutil.rmtree(workDir, ignore_errors=True)
        if manifest is None:
            return None, "The spec could not be saved."
        return manifest, ""
