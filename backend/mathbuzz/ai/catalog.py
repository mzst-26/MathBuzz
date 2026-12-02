#picks a model for each role from what the runtime has installed, research in docs/RESEARCH.md section A
import re

import psutil

#name prefixes per role, best first, tags change monthly so nothing here is required
preferences = {
    #quality matters most, the MoE models are fast for their quality
    "tutor": [
        "qwen3.8:27b", "qwen3.6:35b", "gemma4:26b", "qwen3.6", "qwen3.8", "gemma4:12b", "gemma4",
        "qwen3.5:27b", "qwen3.5:9b", "qwen3:32b", "qwen3:30b", "qwen3:14b", "gemma3:27b", "gemma3:12b",
        "qwen2.5:32b", "qwen2.5:14b", "mistral-small", "phi4", "qwen3:8b", "llama3.1:8b", "qwen2.5:7b",
        "gemma3", "qwen3", "llama3",
    ],
    #speed matters most but it must still follow a json schema, so nothing under 2B
    "fast": [
        "qwen3.5:4b", "qwen3.5:9b", "gemma4:e4b", "qwen3:4b", "qwen3:8b", "qwen2.5:7b", "gemma3:4b",
        "llama3.2:3b", "qwen3.5:2b", "qwen2.5:3b", "phi4-mini", "llama3.1:8b",
    ],
    #general vision language models first, they read handwriting and diagrams, OCR models after
    "vision": [
        "qwen3.6", "qwen3.5:9b", "gemma4:12b", "gemma4", "qwen3.5", "qwen2.5vl", "qwen3-vl", "gemma3:12b",
        "gemma3", "minicpm-v", "llama3.2-vision", "granite3.2-vision", "llava", "glm-ocr",
    ],
    "embed": [
        "qwen3-embedding", "embeddinggemma", "bge-m3", "snowflake-arctic-embed2", "mxbai-embed-large",
        "nomic-embed-text", "all-minilm",
    ],
}
#models that complete text but are poor teachers
excludeGeneral = re.compile(r"(coder|code|embed|ocr|guard|reranker|math-only)", re.I)
#very large models make every step slow on a laptop, they are only used when configured
maxAutoParamsB = 40.0
#a role model may take this share of the total memory, the rest is left for the system and other models
ramShare = 0.45
#what the launcher offers to install when a role has no model
recommendedPulls = {
    "tutor": "qwen3.5:9b",
    "fast": "qwen3.5:4b",
    "vision": "qwen3.5:9b",
    "embed": "qwen3-embedding:0.6b",
}
sizePattern = re.compile(r"([\d.]+)\s*([BM])")
nameSizePattern = re.compile(r":(\d+(?:\.\d+)?)b")


#the model picked for one role and why
class RoleChoice:

    def __init__(self, role, model, reason):
        self.role = role
        self.model = model
        self.reason = reason

    def __eq__(self, other):
        if not isinstance(other, RoleChoice):
            return False
        return (self.role, self.model, self.reason) == (other.role, other.model, other.reason)

    def __repr__(self):
        return f"RoleChoice({self.role!r}, {self.model!r}, {self.reason!r})"


#the size of a model in billions of parameters, 0 when unknown
def paramsB(model):
    size = model.parameterSize.upper().strip()
    match = sizePattern.match(size)
    if match:
        value = float(match.group(1))
        if match.group(2) == "B":
            return value
        return value / 1000
    match = nameSizePattern.search(model.name.lower())
    if match:
        return float(match.group(1))
    return 0.0


#the memory a role model may take, a share of the total RAM
def ramBudget():
    return int(psutil.virtual_memory().total * ramShare)


#false when a model is known to be bigger than the budget, an unknown size (0) always fits
def fitsBudget(model, budget):
    if budget is None:
        return True
    if model.sizeBytes <= 0:
        return True
    return model.sizeBytes <= budget


#true when a model name belongs to a preference prefix
def matchesPrefix(name, prefix):
    name = name.lower()
    prefix = prefix.lower()
    if ":" in prefix:
        return name.startswith(prefix)
    if name.split(":")[0] == prefix:
        return True
    return name.startswith(prefix + ":") or name.startswith(prefix + "-")


#the installed models that can do a role at all
def candidates(role, installed, budget=None):
    pool = []
    for model in installed:
        if role == "embed":
            if "embedding" in model.capabilities or "embed" in model.name.lower():
                pool.append(model)
        elif role == "vision":
            if "vision" in model.capabilities and fitsBudget(model, budget):
                pool.append(model)
        elif "completion" in model.capabilities and "embedding" not in model.capabilities:
            if not excludeGeneral.search(model.name) and paramsB(model) <= maxAutoParamsB:
                if fitsBudget(model, budget):
                    pool.append(model)
    return pool


#pick the best installed model for a role
def choose(role, installed, budget=None):
    pool = candidates(role, installed, budget)
    for prefix in preferences[role]:
        hits = []
        for model in pool:
            if matchesPrefix(model.name, prefix):
                hits.append(model)
        if hits:
            #several sizes may match a family, the tutor and vision take the larger one and fast the smaller one
            hits.sort(key=paramsB, reverse=role in ("tutor", "vision"))
            return RoleChoice(role, hits[0].name, f"preferred ({prefix})")
    if not pool:
        return RoleChoice(role, None, "no suitable model installed")
    pool.sort(key=paramsB, reverse=role == "tutor")
    if role == "fast":
        usable = []
        for model in pool:
            if paramsB(model) >= 1.5:
                usable.append(model)
        if not usable:
            usable = pool
        return RoleChoice(role, usable[0].name, "smallest capable installed model")
    return RoleChoice(role, pool[0].name, "best installed fallback")


#pick a model for every role, a configured name wins over auto
def resolveRoles(configured, installed, budget=None):
    if budget is None:
        budget = ramBudget()
    names = set()
    for model in installed:
        names.add(model.name)
    choices = {}
    autoRoles = set()
    for role in ("tutor", "fast", "vision", "embed"):
        want = configured.get(role, "auto")
        if not want or want == "auto":
            autoRoles.add(role)
        if want and want != "auto":
            found = want in names
            for name in names:
                if name.split(":")[0] == want:
                    found = True
            reason = "configured"
            if not found:
                reason = "configured (not installed)"
            choices[role] = RoleChoice(role, want, reason)
        else:
            choices[role] = choose(role, installed, budget)
    #fast falls back to the tutor model and the tutor to the fast one
    if choices["fast"].model is None and choices["tutor"].model:
        choices["fast"] = RoleChoice("fast", choices["tutor"].model, "using the tutor model")
    if choices["tutor"].model is None and choices["fast"].model:
        choices["tutor"] = RoleChoice("tutor", choices["fast"].model, "using the fast model")
    #below 24 GB the smaller fast model does both jobs, two resident models would not fit
    from ..mathbuzz.guard import lowMemory
    if lowMemory() and "tutor" in autoRoles and "fast" in autoRoles and choices["fast"].model:
        choices["tutor"] = RoleChoice("tutor", choices["fast"].model, "one model on a low-memory computer")
    return choices
