#one tool run from start to end, a work folder, params.json, the command, the sandbox and the artefact
import asyncio
import json
import logging
import os
import shutil
import tempfile

from .process import Limits
from .process import cleanEnv
from .process import lastErrorLine
from .process import runProcess

log = logging.getLogger("learnanything.tools")
#the most bytes of stdout kept in a manifest as the log of a run
logChars = 4000
#the biggest file a tool process may write
fileCap = 250 * 1024 * 1024


#the sandbox of the app or None, with the reason it cannot be used
async def usableSandbox(holder):
    sandbox = getattr(holder, "sandbox", None)
    if sandbox is None:
        return None, "the OS sandbox is not running"
    ready = await sandbox.ready()
    if not ready:
        return None, "the OS sandbox failed its self tests (see /api/system)"
    wrapper = getattr(sandbox, "wrapCommand", None)
    if not callable(wrapper):
        return None, "the OS sandbox has no wrapCommand hook for tool processes yet"
    return sandbox, ""


#the folders a sandboxed tool may read besides its work folder
def readRootsFor(module, call):
    roots = [call["toolDir"]]
    finder = getattr(module, "readRoots", None)
    if callable(finder):
        for root in finder(call):
            if root and root not in roots:
                roots.append(str(root))
    return roots


#the public part of a manifest that a job carries
def publicArtifact(manifest):
    files = []
    for item in manifest.get("files", []):
        files.append({"name": item["name"], "mime": item["mime"], "size": item["size"]})
    return {"hash": manifest["hash"], "files": files, "result": manifest.get("result"), "log": manifest.get("log", "")}


#write text into a file of the work folder
def writeText(folder, name, text):
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        f.write(text)


#the command of a call with its first word turned into the detected path
def resolvedArgv(argv, call):
    argv = list(argv)
    commands = call.get("commands", {})
    if argv and argv[0] in commands:
        argv[0] = commands[argv[0]]
    return argv


#runs one prepared call and saves what it makes
class Execution:

    def __init__(self, runner, call, params, module):
        self.runner = runner
        self.call = call
        self.params = params
        self.module = module
        self.workDir = None

    #build the argv, a broken run file gives None and a message
    def command(self):
        try:
            argv = self.module.buildCommand(self.call, self.params, self.workDir)
        except Exception as error:
            #a tool file crash must end this job only, never the runner
            log.exception("buildCommand of %s failed", self.call["tool"])
            return None, f"The tool call could not be prepared ({error.__class__.__name__})."
        if not argv:
            return None, "The tool call could not be prepared."
        return resolvedArgv(argv, self.call), ""

    #extra environment from the run file
    def extraEnv(self):
        maker = getattr(self.module, "env", None)
        if not callable(maker):
            return {}
        return maker(self.call, self.workDir) or {}

    #wrap the argv in the sandbox when the tool asks for it
    async def sandboxed(self, argv, env):
        mode = self.call["sandbox"]
        if mode == "none":
            return argv, ""
        sandbox, reason = await usableSandbox(self.runner.holder)
        if sandbox is None:
            if mode == "required":
                return None, f"{self.call['toolName']} runs code, so it only runs inside the OS sandbox: {reason}."
            return argv, ""
        wrapped = sandbox.wrapCommand(argv, self.workDir, readRootsFor(self.module, self.call), env)
        if not wrapped:
            if mode == "required":
                return None, f"The OS sandbox could not wrap {self.call['toolName']}."
            return argv, ""
        return wrapped, ""

    #read the outputs through the run file
    def collected(self):
        try:
            found = self.module.collect(self.workDir)
        except Exception as error:
            #same reason as in command
            log.exception("collect of %s failed", self.call["tool"])
            return {"files": [], "result": None, "error": f"The output could not be read ({error.__class__.__name__})."}
        if found is None:
            return {"files": [], "result": None, "error": "The output could not be read."}
        return found

    #the error text of a finished process or an empty text
    def failure(self, result, found):
        if found.get("error"):
            return found["error"]
        if result["code"] != 0:
            line = lastErrorLine(result["stderr"]) or lastErrorLine(result["stdout"])
            if line:
                return line
            return f"The tool stopped with exit code {result['code']}."
        if not found.get("files") and found.get("result") is None:
            return "The tool made no output."
        return ""

    #run the call and return the manifest or an error text
    async def run(self):
        root = self.runner.workRoot
        if root is not None:
            os.makedirs(root, exist_ok=True)
        self.workDir = os.path.realpath(tempfile.mkdtemp(prefix="la-tool-", dir=root))
        try:
            return await self.runIn()
        finally:
            shutil.rmtree(self.workDir, ignore_errors=True)

    #the work of run inside the work folder
    async def runIn(self):
        os.makedirs(os.path.join(self.workDir, "out"))
        writeText(self.workDir, "params.json", json.dumps(self.params, ensure_ascii=False))
        argv, problem = self.command()
        if argv is None:
            return None, problem
        env = cleanEnv(self.workDir, self.extraEnv())
        argv, problem = await self.sandboxed(argv, env)
        if argv is None:
            return None, problem
        timeout = self.runner.timeouts[self.call["cost"]]
        limits = Limits(fileBytes=fileCap)
        result = await runProcess(argv, self.workDir, env, timeout, self.runner.outputCap, limits)
        if result["error"]:
            return None, result["error"]
        if result["timedOut"]:
            return None, f"Took longer than {timeout:g} seconds and was stopped."
        writeText(self.workDir, "stdout.txt", result["stdout"])
        writeText(self.workDir, "stderr.txt", result["stderr"])
        found = self.collected()
        problem = self.failure(result, found)
        if problem:
            return None, problem
        meta = {"tool": self.call["tool"], "action": self.call["id"], "template": self.call["template"],
                "params": self.params, "quality": self.call["quality"], "toolVersion": self.call["version"],
                "templateVersion": self.call["templateVersion"], "log": result["stdout"][-logChars:],
                "ms": result["ms"]}
        files = found.get("files", [])
        #copying and hashing a video can take seconds, so it runs off the event loop
        manifest = await asyncio.to_thread(self.runner.store.save, self.call["key"], files, meta, found.get("result"))
        if manifest is None:
            return None, "The output could not be saved."
        return manifest, ""
