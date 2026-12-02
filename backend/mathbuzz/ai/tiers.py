#model tiers and the choice of one model for one role, the data is in tiers.json
import json
from pathlib import Path

from ..refine.resources import LocalModel, needBytes, paramsOf

gb = 1024 ** 3
tierOrder = ("tiny", "small", "medium", "large")
#tiny asks for the smallest models for the roles smallmode can serve, the others behave like fast
qualities = ("fast", "balanced", "best", "tiny")
#the context a role call asks for, used to estimate the kv cache
roleCtx = 8192
tiersFile = Path(__file__).with_name("tiers.json")


#the tiers, the roles and the size table from tiers.json
def loadTiers():
    text = tiersFile.read_text()
    return json.loads(text)


#the tag as ollama lists it, a bare name means latest, the case is dropped because namespaces differ in case
def fullTag(tag):
    if ":" not in tag:
        tag = tag + ":latest"
    return tag.lower()


#the installed names as a dict from full tag to bytes on disk, 0 when unknown
def installedMap(available):
    found = {}
    if isinstance(available, dict):
        for tag in available:
            found[fullTag(tag)] = int(available[tag] or 0)
        return found
    for tag in available or []:
        found[fullTag(tag)] = 0
    return found


#bytes needed to run a tag, from the real size when known, else the table, else the parameter count
def needOf(tag, size, tiers):
    sizeBytes = size
    if not sizeBytes:
        known = tiers.get("sizesGb", {}).get(tag)
        if known is None:
            known = tiers.get("sizesGb", {}).get(tag.replace(":latest", ""))
        if known is not None:
            sizeBytes = int(known * gb)
    params = paramsOf(tag)
    if not sizeBytes:
        sizeBytes = int(max(params, 0.5) * 0.6 * gb)
    model = LocalModel(tag, sizeBytes, params)
    return needBytes(model, roleCtx)


#the order tiers are tried in for a quality, fast goes up from the minimum, best goes down from the top
def tierSequence(minTier, preferTier, quality):
    low = tierOrder.index(minTier)
    high = tierOrder.index(preferTier)
    if high < low:
        high = low
    allowed = list(tierOrder[low:])
    if quality == "fast":
        return allowed
    if quality == "best":
        allowed.reverse()
        return allowed
    #balanced starts at the preferred tier, goes down to the minimum, then up
    order = []
    i = high
    while i >= low:
        order.append(tierOrder[i])
        i -= 1
    i = high + 1
    while i < len(tierOrder):
        order.append(tierOrder[i])
        i += 1
    return order


#true when a tag may be used for a role, slow reasoning models only serve the slow roles
def allowedFor(tag, role, tiers):
    for part in tiers.get("slow", []):
        if part in tag and role not in tiers.get("slowRoles", []):
            return False
    return True


#the tiers a role is tried in, tiny quality starts at the tiny tier for the roles smallmode serves
def sequenceFor(role, cfg, tiers, quality):
    if quality == "tiny":
        if role in tiers.get("tinyRoles", []):
            return list(tierOrder)
        return tierSequence(cfg["min"], cfg["prefer"], "fast")
    return tierSequence(cfg["min"], cfg["prefer"], quality)


#the candidate tags of a role in the order they should be tried
def candidates(role, cfg, tiers, quality):
    if role == "embed":
        return list(tiers.get("embedding", []))
    found = []
    for tag in cfg.get("first", []):
        found.append(tag)
    for tier in sequenceFor(role, cfg, tiers, quality):
        for tag in tiers["tiers"].get(tier, []):
            if tag not in found:
                found.append(tag)
    return found


#one installed tag for a role that fits the free memory, None when nothing fits
#freeBytes None means the memory is unknown and fit is not checked
def pickModel(role, available, freeBytes, quality="balanced"):
    tiers = loadTiers()
    cfg = tiers["roles"].get(role)
    if cfg is None:
        print(f"Unknown role {role}")
        return None
    if quality not in qualities:
        quality = "balanced"
    installed = installedMap(available)
    for tag in candidates(role, cfg, tiers, quality):
        key = fullTag(tag)
        if key not in installed:
            continue
        if not allowedFor(tag, role, tiers):
            continue
        if freeBytes is not None and needOf(tag, installed[key], tiers) > freeBytes:
            continue
        #the name exactly as the installed list writes it
        for name in available or []:
            if fullTag(name) == key:
                return name
        return key
    return None


#the tier a tag belongs to, None when the tag is in no tier
def tierOf(tag):
    tiers = loadTiers()
    plain = tag.replace(":latest", "")
    for name in tierOrder:
        if plain in tiers["tiers"][name] or tag in tiers["tiers"][name]:
            return name
    return None


#true when a tag is in the tiny tier, only these are written to with smallmode
def isTiny(tag):
    return tierOf(tag) == "tiny"
