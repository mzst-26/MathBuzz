#builders for the second batch of tool tests, a runner with a fake sandbox, a data folder and the served file kinds
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

from testing import tempFolder
from toolfixtures import FakeSandbox
from toolfixtures import Holder
from toolfixtures import writeBinary

from learnanything.core.coord import Activity
from learnanything.tools.artifacts import ArtifactStore
from learnanything.tools.cache import hashOf
from learnanything.tools.detect import Detector
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.registry import defaultToolsDir
from learnanything.tools.runner import ToolRunner

#a python script that runs as a command, the first line is a shebang for this python
def pythonCommand(folder, name, body):
    return writeBinary(folder, name, "#!PYTHON\n" + body)


#a test case with a runner, a fake sandbox, a data folder and fake commands from makeBins
class ToolCase(unittest.IsolatedAsyncioTestCase):
    sandboxWraps = True

    #override to write fake commands into a folder
    def makeBins(self, binDir):
        return None

    async def asyncSetUp(self):
        self.folder = tempFolder(self)
        self.binDir = self.folder / "bin"
        self.binDir.mkdir()
        self.makeBins(self.binDir)
        self.dataDir = self.folder / "data"
        self.dataDir.mkdir()
        patcher = mock.patch.dict(os.environ, {"LA_DATA_DIR": str(self.dataDir), "LA_EXPORT_DIR": "",
                                               "PATH": str(self.binDir) + os.pathsep + os.environ.get("PATH", "")})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.registry = ToolRegistry(defaultToolsDir, Detector(searchPath=str(self.binDir)))
        self.registry.load()
        await self.registry.detect()
        self.sandbox = FakeSandbox(wraps=self.sandboxWraps)
        self.store = ArtifactStore(self.dataDir / "artifacts")
        self.runner = ToolRunner(self.registry, self.store, Holder(self.sandbox), activity=Activity())
        self.runner.timeouts["fast"] = 30
        self.runner.timeouts["medium"] = 60

    async def asyncTearDown(self):
        await self.runner.stop()

    #run one call and wait for it
    async def call(self, toolId, actionId, templateId, params, quality="preview"):
        return await self.runner.submit(toolId, actionId, templateId, params, quality=quality, wait=True)

    #the example params of a template
    def example(self, toolId, templateId):
        return self.registry.template(toolId, templateId)["example"]

    #the names of the files of a finished job
    def fileNames(self, job):
        names = []
        for item in job["artifact"]["files"]:
            names.append(item["name"])
        return names

    #the path of one file of a finished job
    def artifactFile(self, job, name):
        return self.store.filePath(job["artifact"]["hash"], name)

    #put a file into the artefact store the way a tool job does and return a reference to it
    def putArtifact(self, name, data):
        source = self.folder / "source" / name
        source.parent.mkdir(exist_ok=True)
        source.write_bytes(data)
        key = hashOf(["test", name, len(data)])
        self.store.save(key, [str(source)], {"tool": "test"})
        return {"artifact": key, "name": name}

    #put a file into the uploads folder and return a reference to it
    def putUpload(self, name, data):
        folder = self.dataDir / "uploads"
        folder.mkdir(exist_ok=True)
        (folder / name).write_bytes(data)
        return {"upload": name}


#a tiny valid png made without extra packages
def tinyPng(width=8, height=8, colour=(200, 40, 40)):
    from PIL import Image
    import io
    image = Image.new("RGB", (width, height), colour)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


#the typst command for the tests, a script that compiles with the typst python package
typstShim = '''import sys
import typst
args = sys.argv[1:]
if args[:1] == ["--version"]:
    print("typst 0.15.2")
    sys.exit(0)
if args[0] != "compile":
    sys.stderr.write("error: only compile is supported\\n")
    sys.exit(2)
args = args[1:]
root = None
formats = None
ppi = None
inputs = {}
files = []
i = 0
while i < len(args):
    arg = args[i]
    if arg in ("--root", "--format", "--ppi", "--input", "--font-path", "--package-cache-path"):
        value = args[i + 1]
        i += 2
        if arg == "--root":
            root = value
        elif arg == "--format":
            formats = value
        elif arg == "--ppi":
            ppi = float(value)
        elif arg == "--input":
            key, _, val = value.partition("=")
            inputs[key] = val
        continue
    files.append(arg)
    i += 1
source = files[0]
target = files[1]
try:
    if formats is None:
        formats = target.rsplit(".", 1)[-1]
    typst.compile(source, output=target, root=root, format=formats, ppi=ppi, sys_inputs=inputs)
except Exception as error:
    sys.stderr.write("error: " + str(error).splitlines()[0] + "\\n")
    sys.exit(1)
'''


#the real pandoc that ships with pypandoc, linked into a folder, None when it is not installed
def linkRealPandoc(binDir):
    try:
        import pypandoc
    except ImportError:
        return None
    path = pypandoc.get_pandoc_path()
    target = Path(binDir) / "pandoc"
    target.symlink_to(path)
    return target


#true when a python package can be imported
def hasModule(name):
    import importlib.util
    return importlib.util.find_spec(name) is not None


#a link to a real program found on this machine, None when it is missing
def linkProgram(binDir, name):
    found = shutil.which(name)
    if not found:
        return None
    target = Path(binDir) / name
    target.symlink_to(found)
    return target


pythonPath = sys.executable
