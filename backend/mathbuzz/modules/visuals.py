#the verify step for visuals, a draft visual becomes a contract visual or is dropped when it cannot be drawn
import math
import re

from ..ai.page_schema import dropNones
from ..ai.page_schema import visualSchema
from ..core.schema import errorText
from ..core.schema import validate
from .codelines import mapCodeLines
from .codelines import remapLines
from .codelines import tidyCode
from .expr import exprConstants
from .expr import exprFunctions
from .expr import plotExprOk

paramName = re.compile(r"[A-Za-z_][A-Za-z_0-9]{0,11}")


#a stripped text cut to n characters
def short(x, n):
    return (x or "").strip()[:n]


#title and text cards that have something in them
def cleanCards(cards, textLimit):
    out = []
    for card in cards:
        title = short(card.get("title"), 80)
        body = short(card.get("text"), textLimit)
        if title or body:
            out.append({"title": title, "text": body})
    return out


#nodes and edges of a cycle or flow, the visual is dropped below two nodes
def graphParts(v, kind, log):
    nodes = []
    seen = set()
    for node in v["nodes"]:
        nodeId = short(node["id"], 40)
        label = short(node["label"], 80)
        if nodeId and nodeId not in seen and label:
            seen.add(nodeId)
            nodes.append({"id": nodeId, "label": label, "icon": node.get("icon", ""), "tone": node.get("tone", "")})
    if kind == "cycle":
        nodes = nodes[:6]
        seen = set()
        for node in nodes:
            seen.add(node["id"])
    if len(nodes) < 2:
        log.append(f"{kind} visual dropped: fewer than 2 nodes")
        return None
    edges = []
    for edge in v["edges"]:
        source = edge["source"]
        target = edge["target"]
        if source in seen and target in seen and source != target:
            edges.append({"from": source, "to": target, "label": short(edge.get("label"), 80)})
        else:
            log.append(f"{kind} visual: dropped an edge {source!r} -> {target!r} (unknown node)")
    if not edges:
        #a cycle without edges is closed in node order, a flow is chained
        for i in range(len(nodes) - 1):
            edges.append({"from": nodes[i]["id"], "to": nodes[i + 1]["id"], "label": ""})
        if kind == "cycle":
            edges.append({"from": nodes[-1]["id"], "to": nodes[0]["id"], "label": ""})
    cards = cleanCards(v["cards"], 300)
    return {"nodes": nodes, "edges": edges[:24], "direction": v.get("direction", "lr"), "cards": cards[:6]}


#rows cut or padded to the columns
def padRow(row, width, limit):
    cells = []
    for i in range(width):
        if i < len(row):
            cells.append(short(row[i], limit))
        else:
            cells.append("")
    return cells


#the sliders of a plot, bad names and empty ranges are dropped
def plotParams(v, log):
    params = []
    names = []
    for p in v["params"][:4]:
        name = p["name"].strip()
        bad = not paramName.fullmatch(name) or name in names or name == "x"
        if bad or name in exprFunctions or name in exprConstants:
            log.append(f"plot: dropped parameter {name!r}")
            continue
        low = min(p["min"], p["max"])
        high = max(p["min"], p["max"])
        if low == high:
            continue
        step = p["step"]
        if not 0 < step <= high - low:
            step = (high - low) / 100
        names.append(name)
        params.append({"name": name, "label": short(p["label"], 40) or name, "min": low, "max": high, "step": step,
                       "value": min(high, max(low, p["value"]))})
    return params, names


#the axes, curves, sliders and readout of a plot, None when no curve is safe
def plotParts(v, log):
    params, names = plotParams(v, log)
    series = []
    for s in v["series"][:4]:
        if plotExprOk(s["expr"], names):
            series.append({"label": short(s["label"], 40) or s["expr"][:40], "expr": s["expr"].strip()})
        else:
            log.append(f"plot: dropped series with unsafe or invalid expression {s['expr'][:60]!r}")
    if not series:
        log.append("plot visual dropped: no valid series")
        return None
    xMin = 0.0
    xMax = 10.0
    if v["x_min"] < v["x_max"]:
        xMin = v["x_min"]
        xMax = v["x_max"]
    readout = short(v["readout"], 300)
    bad = "{" in re.sub(r"\{[^{}]*\}", "", readout)
    for part in re.findall(r"\{([^{}]*)\}", readout):
        if not plotExprOk(part, names):
            bad = True
    if bad:
        log.append("plot: dropped readout with an invalid expression")
        readout = ""
    yMin = None
    yMax = None
    if v["y_min"] < v["y_max"]:
        yMin = v["y_min"]
        yMax = v["y_max"]
    return {"x": {"label": short(v["x_label"], 60), "min": xMin, "max": xMax},
            "y": {"label": short(v["y_label"], 60), "min": yMin, "max": yMax},
            "series": series, "params": params, "readout": readout}


#the code and its stages, the code is tidied first and the stage lines follow it
def codeParts(v, caption, log):
    code, lineMap = tidyCode(v["code"], v["lang"])
    if not code.strip():
        log.append("code visual dropped: no code")
        return None
    n = len(code.splitlines())
    groups = []
    for stage in v["stages"][:6]:
        groups.append((remapLines(stage["lines"], lineMap), stage.get("match", "")))
    mapped = mapCodeLines(code, groups, log)
    stages = []
    for i in range(len(groups)):
        stage = v["stages"][i]
        lines = mapped[i]
        if not lines:
            log.append(f"code stage {stage['title'][:30]!r} dropped: line numbers outside the code")
            continue
        stages.append({"lines": lines, "title": short(stage["title"], 80) or f"Lines {lines[0]}-{lines[-1]}",
                       "text": short(stage["text"], 600), "visual": cleanVisual(stage["visual"], log, mini=True)})
    if not stages:
        allLines = list(range(1, n + 1))
        stages = [{"lines": allLines, "title": "The whole program", "text": caption, "visual": None}]
    return {"lang": short(v["lang"], 20).lower(), "code": code[:6000], "file": short(v["file"], 60), "stages": stages}


#the kind specific part of a visual, None when the visual cannot be drawn
def kindParts(v, kind, caption, log, mini):
    if kind in ("cycle", "flow"):
        return graphParts(v, kind, log)
    if kind == "cards":
        cards = cleanCards(v["cards"], 400)
        if not cards:
            return None
        return {"cards": cards[:8]}
    if kind == "table":
        columns = []
        for c in v["columns"][:8]:
            columns.append(short(c, 80))
        if not columns or not v["rows"]:
            log.append("table visual dropped: no columns or rows")
            return None
        rows = []
        for row in v["rows"][:30]:
            rows.append(padRow(row, len(columns), 200))
        return {"columns": columns, "rows": rows}
    if kind == "sequence":
        items = []
        for item in v["items"]:
            if short(item["text"], 80):
                items.append({"text": short(item["text"], 80), "group": short(item.get("group"), 30)})
        if not items:
            return None
        return {"items": items[:24]}
    if kind == "bars":
        bars = []
        for bar in v["bars"]:
            if math.isfinite(bar["value"]):
                bars.append({"label": short(bar["label"], 40), "value": float(bar["value"])})
        if not bars:
            return None
        return {"bars": bars[:16], "unit": short(v["unit"], 20)}
    if kind == "grid":
        return gridParts(v, log)
    if mini:
        return None
    if kind == "process":
        steps = cleanCards(v["steps"], 400)
        if len(steps) < 2:
            return None
        return {"steps": steps[:10]}
    if kind == "plot":
        return plotParts(v, log)
    if kind == "code":
        return codeParts(v, caption, log)
    return None


#the cells of a grid padded to a rectangle
def gridParts(v, log):
    rows = []
    for row in v["cells"][:12]:
        if not row:
            continue
        cells = []
        for cell in row[:12]:
            cells.append({"text": short(cell.get("text"), 24), "tone": cell.get("tone", "")})
        rows.append(cells)
    if not rows:
        log.append("grid visual dropped: no cells")
        return None
    width = 0
    for row in rows:
        width = max(width, len(row))
    padded = False
    for row in rows:
        while len(row) < width:
            row.append({"text": "", "tone": ""})
            padded = True
    if padded:
        log.append("grid visual: rows padded to a rectangle")
    return {"cells": rows}


#a draft visual as a contract visual dict, or None when it cannot be drawn
def cleanVisual(v, log, mini=False):
    kind = v["kind"]
    if kind == "none":
        return None
    if kind == "artifact":
        return artifactVisual(v, log)
    title = short(v["title"], 120) or short(v["caption"], 120) or kind.capitalize()
    caption = short(v["caption"], 400)
    out = {"kind": kind, "title": title, "caption": caption}
    parts = kindParts(v, kind, caption, log, mini)
    if parts is None:
        return None
    out.update(parts)
    return contractVisual(out, kind, log)


#a visual a tool made, kept only when the tool run gave stored files
def artifactVisual(v, log):
    made = v.get("made")
    if not isinstance(made, dict) or not made.get("artifact"):
        log.append("artifact visual dropped: no tool made it")
        return None
    caption = short(v.get("caption") or v.get("request") or "", 400)
    title = short(v.get("title") or "", 120) or caption[:120] or "Figure"
    out = {"kind": "artifact", "title": title, "caption": caption, "tool": made["tool"], "action": made["action"],
           "template": made["template"] or "", "toolParams": made.get("params") or {}, "artifact": made["artifact"]}
    return contractVisual(out, "artifact", log)


#check a visual against the contract, anything it rejects is dropped and never shown broken
def contractVisual(out, kind, log):
    clean, errors = validate(visualSchema, out)
    if errors:
        log.append(f"{kind} visual dropped: {errorText(errors)[:120]}")
        return None
    return dropNones(clean)


#everything wrong with the slots of a scene, the kit layout checks too when node is installed
def sceneIssues(recipeId, slots, layout=True):
    from ..orchestrator import recipes
    clean, issues = recipes.validateSlots(recipeId, slots)
    if clean is not None and not issues and layout:
        more = recipes.nodeCheck(recipeId, clean)
        if more:
            issues = more
    return clean, issues


#a checked scene as a contract visual of kind scene, None when the slots do not pass
def cleanScene(recipeId, slots, title, caption, log):
    clean, issues = sceneIssues(recipeId, slots, layout=False)
    if clean is None or issues:
        log.append(f"scene {recipeId!r} dropped: {'; '.join(issues[:3])[:200]}")
        return None
    out = {"kind": "scene", "title": short(title, 120) or "Picture", "caption": short(caption, 400),
           "recipe": recipeId, "slots": clean}
    return contractVisual(out, "scene", log)
