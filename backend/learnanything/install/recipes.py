#the fixed install recipes, only these are ever run, nothing comes from the network or from the learner
import shlex
import subprocess

#a step that installs python packages into the app environment
def pipStep(packages, sizeMb=0):
    return {"method": "pip", "packages": list(packages), "sizeMb": sizeMb, "admin": False}


#a step that installs a python command line program as its own tool with uv
def uvToolStep(package, sizeMb=0):
    return {"method": "uvTool", "packages": [package], "sizeMb": sizeMb, "admin": False}


#a step that installs packages with a system package manager
def managerStep(method, packages, sizeMb=0, cask=False):
    admin = method in ("apt", "dnf", "pacman")
    return {"method": method, "packages": list(packages), "sizeMb": sizeMb, "admin": admin, "cask": cask}


#an option is a list of steps that works when its package manager is there
def option(requires, steps):
    return {"requires": requires, "steps": list(steps)}


#the recipes of a program that every package manager has, a name of None means that manager does not have it
def packaged(sizeMb, brew=None, cask=None, apt=None, dnf=None, pacman=None, winget=None):
    recipes = {"macos": [], "linux": [], "windows": []}
    if brew:
        recipes["macos"].append(option("brew", [managerStep("brew", [brew], sizeMb)]))
    if cask:
        recipes["macos"].append(option("brew", [managerStep("brew", [cask], sizeMb, cask=True)]))
    if apt:
        recipes["linux"].append(option("apt", [managerStep("apt", apt, sizeMb)]))
    if dnf:
        recipes["linux"].append(option("dnf", [managerStep("dnf", dnf, sizeMb)]))
    if pacman:
        recipes["linux"].append(option("pacman", [managerStep("pacman", pacman, sizeMb)]))
    if brew:
        #homebrew also exists on linux, it needs no administrator rights
        recipes["linux"].insert(0, option("brew", [managerStep("brew", [brew], sizeMb)]))
    if winget:
        recipes["windows"].append(option("winget", [managerStep("winget", [winget], sizeMb)]))
    return recipes


#the recipes of a program that is a python package
def pythonPackage(packages, sizeMb):
    step = pipStep(packages, sizeMb)
    out = {}
    for name in ("macos", "linux", "windows"):
        out[name] = [option("pip", [step])]
    return out


#the portable ollama program that needs no administrator rights on linux
ollamaPortable = {
    "method": "portable", "admin": False, "sizeMb": 1700, "packages": [],
    "url": "https://github.com/ollama/ollama/releases/latest/download/ollama-linux-{arch}.tar.zst",
    "checksumUrl": "https://github.com/ollama/ollama/releases/latest/download/sha256sum.txt",
    "archiveName": "ollama-linux-{arch}.tar.zst", "extract": "tarZst", "binary": "bin/ollama",
}

#tools that need a program or a package, by tool id
toolRecipes = {
    "sympy": pythonPackage(["sympy"], 40),
    "anki": pythonPackage(["genanki"], 5),
    "jupyter": pythonPackage(["nbclient", "ipykernel", "nbformat", "matplotlib", "numpy"], 120),
    "rdkit": pythonPackage(["rdkit"], 70),
    "manim": {
        "macos": [option("brew", [managerStep("brew", ["cairo", "pkg-config"], 60), pipStep(["manim"], 150)])],
        "linux": [option("apt", [managerStep("apt", ["libcairo2-dev", "libpango1.0-dev"], 40),
                                 pipStep(["manim"], 150)]),
                  option("dnf", [managerStep("dnf", ["cairo-devel", "pango-devel"], 40), pipStep(["manim"], 150)]),
                  option("pacman", [managerStep("pacman", ["cairo", "pango"], 40), pipStep(["manim"], 150)])],
        "windows": [option("pip", [pipStep(["manim"], 150)])],
    },
    "graphviz": packaged(30, brew="graphviz", apt=["graphviz"], dnf=["graphviz"], pacman=["graphviz"],
                         winget="Graphviz.Graphviz"),
    "ffmpeg": packaged(100, brew="ffmpeg", apt=["ffmpeg"], dnf=["ffmpeg-free"], pacman=["ffmpeg"],
                       winget="Gyan.FFmpeg"),
    "pandoc": packaged(150, brew="pandoc", apt=["pandoc"], dnf=["pandoc"], pacman=["pandoc"],
                       winget="JohnMacFarlane.Pandoc"),
    "typst": packaged(40, brew="typst", pacman=["typst"], winget="Typst.Typst"),
    "tesseract": packaged(60, brew="tesseract", apt=["tesseract-ocr"], dnf=["tesseract"], pacman=["tesseract"],
                          winget="UB-Mannheim.TesseractOCR"),
    "octave": packaged(600, brew="octave", apt=["octave"], dnf=["octave"], pacman=["octave"], winget="GNU.Octave"),
    "rlang": packaged(300, brew="r", apt=["r-base", "r-cran-jsonlite"], dnf=["R", "R-jsonlite"],
                      pacman=["r"], winget="RProject.R"),
    "libreoffice": packaged(1000, cask="libreoffice", apt=["libreoffice"], dnf=["libreoffice"],
                            pacman=["libreoffice-fresh"], winget="TheDocumentFoundation.LibreOffice"),
    "blender": packaged(1000, cask="blender", pacman=["blender"], winget="BlenderFoundation.Blender"),
    "lilypond": packaged(100, brew="lilypond", apt=["lilypond"], dnf=["lilypond"], pacman=["lilypond"]),
    "kiwix": packaged(10, brew="kiwix-tools", apt=["kiwix-tools"], dnf=["kiwix-tools"], pacman=["kiwix-tools"]),
    "languagetool": packaged(250, brew="languagetool", pacman=["languagetool"]),
    "whisper": packaged(30, brew="whisper-cpp"),
}
#licence and source shown with a recipe when the tool file gives none
toolSources = {"pip": "PyPI", "brew": "Homebrew", "apt": "the Linux distribution", "dnf": "the Linux distribution",
               "pacman": "the Linux distribution", "winget": "WinGet", "uvTool": "PyPI"}

#the recipes of the runtimes, ollama runs the models
runtimeRecipes = {
    "ollama": {
        "macos": [option("brew", [managerStep("brew", ["ollama"], 1000)])],
        "linux": [option("brew", [managerStep("brew", ["ollama"], 1000)]),
                  option("portable", [ollamaPortable])],
        "windows": [option("winget", [managerStep("winget", ["Ollama.Ollama"], 1000)])],
    },
}


#the argument list of a step on this machine, None when the step is not run as a program
def stepArgv(step, env):
    method = step["method"]
    packages = step.get("packages", [])
    if method == "pip":
        if env.has("uv"):
            return ["uv", "pip", "install", "--python", env.pythonExe] + packages
        return [env.pythonExe, "-m", "pip", "install", "--disable-pip-version-check"] + packages
    if method == "uvTool":
        return ["uv", "tool", "install"] + packages
    if method == "brew":
        argv = ["brew", "install"]
        if step.get("cask"):
            argv.append("--cask")
        return argv + packages
    if method == "winget":
        return ["winget", "install", "--id", packages[0], "-e", "--scope", "user", "--silent",
                "--accept-package-agreements", "--accept-source-agreements"]
    admin = []
    if not env.isRoot:
        admin = ["sudo"]
    if method == "apt":
        return admin + ["apt-get", "install", "-y"] + packages
    if method == "dnf":
        return admin + ["dnf", "install", "-y"] + packages
    if method == "pacman":
        return admin + ["pacman", "-S", "--noconfirm"] + packages
    return None


#a command as one line the learner can paste into a terminal
def commandText(argv, osName):
    if osName == "windows":
        return subprocess.list2cmdline(argv)
    return shlex.join(argv)


#requirements that need no package manager
alwaysAvailable = ("pip", "portable", "ollama", "voice")


#the first option of a recipe list whose package manager is there, None when there is none
def chooseOption(options, env):
    for item in options:
        needs = item["requires"]
        if needs in alwaysAvailable or env.has(needs):
            return item
    return None


#what clicking Install does here, the method, whether an administrator is needed, the command to copy
def planFor(component, env):
    recipes = component.get("recipes") or {}
    options = recipes.get(env.os, [])
    chosen = chooseOption(options, env)
    if chosen is None:
        note = component.get("manualNote") or f"No automatic recipe for {env.os}."
        if env.os == "macos" and not env.has("brew") and options:
            note = "Install Homebrew from https://brew.sh first, then press Install again."
        if env.os == "windows" and not env.has("winget") and options:
            note = "Install App Installer (WinGet) from the Microsoft Store first, then press Install again."
        if env.os == "linux" and options:
            note = "No supported package manager was found (brew, apt, dnf or pacman)."
        return {"available": False, "method": "manual", "admin": False, "steps": [], "command": "", "note": note,
                "sizeMb": component.get("sizeMb", 0)}
    commands = []
    admin = False
    for step in chosen["steps"]:
        argv = stepArgv(step, env)
        if argv is not None:
            commands.append(commandText(argv, env.os))
        if step["admin"] and not env.isRoot:
            admin = True
    method = chosen["steps"][0]["method"]
    note = ""
    if admin:
        note = "This needs administrator rights. Copy the command, run it in a terminal, then press Check again."
    return {"available": True, "method": method, "admin": admin, "steps": chosen["steps"],
            "command": " && ".join(commands), "note": note, "sizeMb": component.get("sizeMb", 0)}
