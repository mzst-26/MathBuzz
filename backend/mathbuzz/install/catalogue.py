#every installable thing in one list, tools that need a program, voices, ollama models and the runtimes
import json
from pathlib import Path

from ..tools.mathset import isMathsTool
from ..voices.api import kokoroInfo
from ..voices.installs import installEngines
from ..voices.service import engineInfo
from .recipes import runtimeRecipes
from .recipes import toolRecipes

toolsDir = Path(__file__).resolve().parents[1] / "tools"
tiersFile = Path(__file__).resolve().parents[1] / "ai" / "tiers.json"
groupNames = {"tool": "Tools", "voice": "Voices", "model": "Models", "runtime": "Runtimes"}
#download sizes in megabytes of the voices, the app installer prints the same figures
voiceSizesMb = {"phonon": 70, "kokoro": 170, "kitten": 80, "piper": 65, "pocket": 1500}
runtimeInfo = {
    "ollama": {"name": "Ollama", "summary": "runs the AI models on this computer", "sizeMb": 1000,
               "licence": "MIT", "source": "https://ollama.com", "command": "ollama"},
}
modelRoles = {"tiny": "tiny", "small": "small", "medium": "medium", "large": "large"}


#the recipe of one voice, the pinned installer of the app, the same on every system
def voiceRecipes(engine, sizeMb):
    step = {"method": "voice", "engine": engine, "packages": [], "admin": False, "sizeMb": sizeMb}
    out = {}
    for name in ("macos", "linux", "windows"):
        out[name] = [{"requires": "voice", "steps": [step]}]
    return out


#the recipe of one model, pulled by the local Ollama
def modelRecipes(tag, sizeMb):
    step = {"method": "ollamaPull", "model": tag, "packages": [], "admin": False, "sizeMb": sizeMb}
    out = {}
    for name in ("macos", "linux", "windows"):
        out[name] = [{"requires": "ollama", "steps": [step]}]
    return out


#the components that come from the tool manifests, only tools that need a program or a package
def toolComponents(mathsOnly=False):
    out = []
    for path in sorted(toolsDir.glob("*/tool.json")):
        manifest = json.loads(path.read_text("utf-8"))
        if manifest.get("runsIn") == "browser":
            continue
        detect = manifest.get("detect", {})
        if not detect.get("commands") and not detect.get("python"):
            continue
        toolId = manifest["id"]
        if mathsOnly and not isMathsTool(toolId):
            continue
        recipes = toolRecipes.get(toolId, {})
        sizeMb = 0
        for item in recipes.get("linux", []) + recipes.get("macos", []):
            for step in item["steps"]:
                sizeMb += step["sizeMb"]
            break
        install = manifest.get("install", {})
        out.append({"id": f"tool:{toolId}", "kind": "tool", "group": groupNames["tool"], "name": manifest["name"],
                    "summary": manifest["summary"], "sizeMb": sizeMb, "licence": manifest["licence"],
                    "source": manifest["homepage"], "needs": [], "recipes": recipes, "manifest": manifest,
                    "manualNote": install.get("mac", "") + " | " + install.get("linux", "")})
    return out


#the components of the voices, five server engines and the browser voice kokoro
def voiceComponents():
    out = []
    keys = list(installEngines)
    if "kokoro" not in keys:
        keys.append("kokoro")
    for key in keys:
        if key == "kokoro":
            info = {"label": kokoroInfo["label"], "blurb": kokoroInfo["blurb"], "licence": kokoroInfo["licence"],
                    "quality": kokoroInfo["quality"]}
        else:
            info = engineInfo[key]
        sizeMb = voiceSizesMb.get(key, 100)
        summary = info["blurb"]
        if info.get("quality"):
            summary = info["quality"]
        out.append({"id": f"voice:{key}", "kind": "voice", "group": groupNames["voice"], "name": info["label"],
                    "summary": summary, "sizeMb": sizeMb, "licence": info["licence"],
                    "source": "pinned files checked by checksum", "needs": [],
                    "recipes": voiceRecipes(key, sizeMb), "engine": key})
    return out


#the model tags and their sizes in gigabytes from the model tiers file
def tierData():
    data = json.loads(tiersFile.read_text("utf-8"))
    return data


#the components of the ollama models, every tag the app knows
def modelComponents():
    data = tierData()
    sizes = data["sizesGb"]
    out = []
    seen = []
    for tier in ("tiny", "small", "medium", "large"):
        for tag in data["tiers"][tier]:
            if tag in seen:
                continue
            seen.append(tag)
            sizeMb = int(sizes.get(tag, 1.0) * 1000)
            out.append({"id": f"model:{tag}", "kind": "model", "group": groupNames["model"], "name": tag,
                        "summary": f"{tier} model for the tutor and the module builder", "sizeMb": sizeMb,
                        "licence": "see the model page on ollama.com", "source": f"https://ollama.com/library/{tag}",
                        "needs": ["runtime:ollama"], "recipes": modelRecipes(tag, sizeMb), "model": tag,
                        "tier": tier})
    #small models that can look at a picture, used to check and describe the pictures of a course
    for tag in data.get("vision", []):
        sizeMb = int(sizes.get(tag, 2.0) * 1000)
        out.append({"id": f"model:{tag}", "kind": "model", "group": groupNames["model"], "name": tag,
                    "summary": "small model that can look at pictures", "sizeMb": sizeMb,
                    "licence": "see the model page on ollama.com", "source": f"https://ollama.com/library/{tag}",
                    "needs": ["runtime:ollama"], "recipes": modelRecipes(tag, sizeMb), "model": tag,
                    "tier": "vision"})
        seen.append(tag)
    for tag in data["embedding"]:
        if tag in seen:
            continue
        seen.append(tag)
        out.append({"id": f"model:{tag}", "kind": "model", "group": groupNames["model"], "name": tag,
                    "summary": "embedding model for search", "sizeMb": 300, "licence": "see ollama.com",
                    "source": f"https://ollama.com/library/{tag}", "needs": ["runtime:ollama"],
                    "recipes": modelRecipes(tag, 300), "model": tag, "tier": "embedding"})
    return out


#the components of the runtimes
def runtimeComponents():
    out = []
    for key in runtimeRecipes:
        info = runtimeInfo[key]
        out.append({"id": f"runtime:{key}", "kind": "runtime", "group": groupNames["runtime"], "name": info["name"],
                    "summary": info["summary"], "sizeMb": info["sizeMb"], "licence": info["licence"],
                    "source": info["source"], "needs": [], "recipes": runtimeRecipes[key], "command": info["command"],
                    "manualNote": "Download Ollama from https://ollama.com/download."})
    return out


#the whole catalogue in display order, a dict by id
def catalogue(mathsOnly=False):
    items = runtimeComponents() + voiceComponents() + modelComponents() + toolComponents(mathsOnly)
    out = {}
    for item in items:
        out[item["id"]] = item
    return out


#the component without its heavy fields, for the api
def publicComponent(item):
    keys = ("id", "kind", "group", "name", "summary", "sizeMb", "licence", "source", "needs", "tier")
    out = {}
    for key in keys:
        if key in item:
            out[key] = item[key]
    return out
