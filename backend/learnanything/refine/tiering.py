#the smallest adequate model per pass kind from the tiers of the app, ai/tiers.py is read defensively
from .resources import modeMaxParams
from .resources import modelFits

#how much quality each mode asks of the tier choice
tierQuality = {"light": "fast", "balanced": "balanced", "thorough": "best"}
#the tier role of each pass kind
roleOfKind = {"explain": "refineExplain", "design": "refineDesign", "code": "refineCode", "checks": "checks"}


#the smallest adequate model for a role from the tiers of the app, None when there is no tiers file or no pick
def tierChoice(role, usable, plan, quality, cap):
    try:
        from ..ai.tiers import pickModel
    except ImportError:
        return None
    available = {}
    for model in usable:
        if modelFits(model, plan, cap):
            available[model.name] = model.size
    try:
        tag = pickModel(role, available, plan.budget, quality)
    except Exception:
        #a broken tiers file must never stop the improver, the current choice stays
        return None
    if tag in available and (tag in plan.needs):
        return tag
    return None


#send each pass kind to the smallest model its role allows, the judge stays a different model than its writer
def preferSmallest(plan, usable, mode):
    quality = tierQuality[mode]
    cap = modeMaxParams[mode]
    held = set()
    for model in usable:
        if model.loaded:
            held.add(model.name)
    changed = []
    for kind in roleOfKind:
        #a model that is in memory already costs nothing to use, so it is not swapped for a smaller one
        if plan.models.get(kind) in held:
            continue
        tag = tierChoice(roleOfKind[kind], usable, plan, quality, cap)
        if tag and tag != plan.models.get(kind):
            plan.models[kind] = tag
            changed.append(kind)
    if not changed:
        return
    judge = tierChoice("judge", usable, plan, quality, cap)
    for kind in roleOfKind:
        writer = plan.models.get(kind)
        if not writer:
            continue
        if judge and judge != writer:
            plan.models[f"judge:{writer}"] = judge
        elif plan.models.get(f"judge:{writer}") is None:
            plan.models[f"judge:{writer}"] = writer
    prose = plan.models.get("explain")
    if prose:
        plan.models["judge"] = plan.models.get(f"judge:{prose}") or prose
    plan.why.append("smallest adequate tier per pass: " + ", ".join(changed))
