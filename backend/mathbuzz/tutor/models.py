#the tutor model picker, the installed chat models, their names and the automatic choice
import re

#ratings a model needs before Auto may pick it over the default
minRatings = 10
sizeTag = re.compile(r"^\d+(\.\d+)?[bmBM]$")


#the installed models that can chat, models that only embed are left out
def chatModels(router):
    found = []
    for info in getattr(router, "models", []) or []:
        caps = set(info.capabilities or [])
        if "completion" not in caps:
            continue
        found.append(info)
    return found


#a readable name for an Ollama tag, qwen3.5:9b becomes Qwen3.5 9B
def displayName(tag):
    if not isinstance(tag, str) or not tag:
        return ""
    family = tag
    variant = ""
    if ":" in tag:
        family, variant = tag.split(":", 1)
    family = family.split("/")[-1]
    if family:
        family = family[0].upper() + family[1:]
    if variant == "latest":
        variant = ""
    if sizeTag.match(variant):
        variant = variant.upper()
    if variant:
        return f"{family} {variant}"
    return family


#the public card of one model
def modelCard(info):
    return {"id": info.name, "name": displayName(info.name), "parameter_size": info.parameterSize or "",
            "size_bytes": info.sizeBytes or 0}


#sort key for the Auto choice, best score first then the most ratings
class AutoOrder:

    def __init__(self, board):
        self.board = board

    def key(self, modelId):
        item = self.board["models"][modelId]
        return (-item["score"], -item["ratings"])


#the model Auto uses, the best scoring installed model with enough ratings, else the default, else the first one
def pickAuto(board, installed, defaultId, needed=minRatings):
    installed = list(installed or [])
    eligible = []
    for modelId in installed:
        item = None
        if board:
            item = board["models"].get(modelId)
        if item is not None and item["ratings"] >= needed:
            eligible.append(modelId)
    if eligible:
        sorter = AutoOrder(board)
        eligible.sort(key=sorter.key)
        return eligible[0]
    if defaultId in installed:
        return defaultId
    if installed:
        return installed[0]
    return None


#the installed chat model ids
def chatIds(router):
    ids = []
    for info in chatModels(router):
        ids.append(info.name)
    return ids


#the model of one answer, a pinned model when it is installed, else the Auto choice
def chooseModel(router, board, pinned=None):
    ids = chatIds(router)
    if pinned and pinned in ids:
        return pinned
    return pickAuto(board, ids, router.modelFor("tutor"))


#the Models view line under the table
def autoLine(board, autoId, pinned=None):
    if pinned:
        return f"You chose {displayName(pinned)} in the menu. Choose \"Auto\" to let the scores decide."
    if not autoId:
        return "Auto uses the default model: the default until a model has 10 ratings."
    item = board["models"].get(autoId)
    if item is not None and item["ratings"] >= minRatings:
        return f"Auto uses {displayName(autoId)}: the best score among models with 10 or more ratings."
    return f"Auto uses {displayName(autoId)}: the default until a model has 10 ratings."
