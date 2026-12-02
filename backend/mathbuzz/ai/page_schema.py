#the page contract served to the browser, the same fields as web/src/lib/module.ts, as json schema dicts
tones = ["good", "bad", "neutral", "start", "goal", "accent", ""]
icons = ["agent", "world", "data", "model", "person", "doc", "gear", ""]
visualKinds = ["cycle", "flow", "cards", "table", "sequence", "plot", "bars", "grid", "process", "code", "scene",
               "artifact"]
blockTypes = ["md", "equation", "worked", "check", "code", "note", "warn", "goal", "table", "visual", "exercise",
              "experience"]
sectionKinds = ["teach", "toolkit", "code", "connections", "cheatsheet", "quiz"]


#a text field, with a default when one is given
def text(default=None):
    part = {"type": "string"}
    if default is not None:
        part["default"] = default
    return part


#a number field, with a default when one is given
def number(default=None):
    part = {"type": "number"}
    if default is not None:
        part["default"] = default
    return part


#a field that may also be null, null by default
def nullable(part, withDefault=True):
    out = {"anyOf": [part, {"type": "null"}]}
    if withDefault:
        out["default"] = None
    return out


#a list field, empty by default
def listOf(part, withDefault=True):
    out = {"type": "array", "items": part}
    if withDefault:
        out["default"] = []
    return out


#one of a few texts
def choice(values, default=None):
    part = {"type": "string", "enum": values}
    if default is not None:
        part["default"] = default
    return part


#an object with its fields and the names that must be there
def objectOf(properties, required, title=None):
    out = {"type": "object", "properties": properties, "required": required}
    if title is not None:
        out["title"] = title
    return out


cardSchema = objectOf({"title": text(), "text": text()}, ["title", "text"])
cellSchema = objectOf({"text": text(""), "tone": choice(tones, "")}, [])
axisSchema = objectOf({"label": text(""), "min": nullable(number()), "max": nullable(number())}, [])


#a visual, its code stages hold smaller visuals one level down
def makeVisual(stageVisual):
    stage = objectOf({"lines": listOf({"type": "integer"}, False), "title": text(), "text": text(),
                      "visual": nullable(stageVisual)}, ["lines", "title", "text"])
    properties = {
        "kind": choice(visualKinds),
        "title": text(),
        "caption": text(""),
        "nodes": listOf(objectOf({"id": text(), "label": text(), "icon": choice(icons, ""), "tone": choice(tones, "")},
                                 ["id", "label"])),
        "edges": listOf(objectOf({"from": text(), "to": text(), "label": text("")}, ["from", "to"])),
        "direction": choice(["lr", "tb"], "lr"),
        "cards": listOf(cardSchema),
        "columns": listOf(text()),
        "rows": listOf(listOf(text(), False)),
        "items": listOf(objectOf({"text": text(), "group": text("")}, ["text"])),
        "x": nullable(axisSchema),
        "y": nullable(axisSchema),
        "series": listOf(objectOf({"label": text(), "expr": text()}, ["label", "expr"])),
        "params": listOf(objectOf({"name": text(), "label": text(), "min": number(), "max": number(), "step": number(),
                                   "value": number()}, ["name", "label", "min", "max", "step", "value"])),
        "readout": text(""),
        "bars": listOf(objectOf({"label": text(), "value": number()}, ["label", "value"])),
        "unit": text(""),
        "cells": listOf(listOf(cellSchema, False)),
        "steps": listOf(cardSchema),
        "lang": text(""),
        "code": text(""),
        "file": text(""),
        "stages": listOf(stage),
        #a designed scene from the kit, its recipe id and filled slots, checked by the recipes area
        "recipe": nullable(text()),
        "slots": nullable({"type": "object"}),
        #a picture made once by a local tool, its tool, action, template, params and stored files
        "tool": text(""),
        "action": text(""),
        "template": text(""),
        "toolParams": nullable({"type": "object"}),
        "artifact": nullable(objectOf({"hash": text(), "files": listOf(text())}, ["hash", "files"])),
    }
    return objectOf(properties, ["kind", "title"], "Visual")


visualSchema = makeVisual(makeVisual({"type": "object"}))

publicExerciseSchema = objectOf({
    "id": text(), "title": text(), "prompt": text(), "lang": text(), "starter": text(""),
    "runnable": {"type": "boolean", "default": False}, "test_names": listOf(text()),
    "has_hint": {"type": "boolean", "default": False}, "concept_id": text(""),
}, ["id", "title", "prompt", "lang"], "PublicExercise")

publicQuestionSchema = objectOf({
    "id": text(), "type": choice(["mcq", "numeric", "short"]), "prompt": text(), "options": listOf(text()),
    "bloom": text("understand"), "difficulty": nullable(text()), "has_hint": {"type": "boolean", "default": False},
    "concept_id": text(""),
}, ["id", "type", "prompt"], "PublicQuestion")

blockSchema = objectOf({
    "type": choice(blockTypes),
    "text": nullable(text()),
    "title": nullable(text()),
    "tex": nullable(text()),
    "say": nullable(text()),
    "terms": nullable(listOf(objectOf({"term": text(), "meaning": text()}, ["term", "meaning"]), False)),
    "question": nullable(publicQuestionSchema),
    "lang": nullable(text()),
    #the MathBuzz skill a mathbuzz-widget or mathbuzz-quiz block shows
    "skill": nullable(text()),
    "code": nullable(text()),
    "highlight": nullable(listOf({"type": "integer"}, False)),
    "notes": nullable(listOf(objectOf({"lines": listOf({"type": "integer"}, False), "text": text()},
                                      ["lines", "text"]), False)),
    "columns": nullable(listOf(text(), False)),
    "rows": nullable(listOf(listOf(text(), False), False)),
    "visual": nullable(visualSchema),
    "exercise": nullable(publicExerciseSchema),
    #an interactive widget, its spec is checked by experiences/registry.py
    "experience": nullable(objectOf({"kind": text(), "spec": {"type": "object"}, "ask": text("")}, ["kind", "spec"])),
}, ["type"], "Block")

stepSchema = objectOf({
    "id": text(),
    "level": choice(["simple", "building", "harder"]),
    "title": text(),
    "blocks": listOf(blockSchema, False),
    #kept on the server for check my explanation, removed before the page reaches the browser
    "key_ideas": listOf(text()),
    "concept_id": nullable(text()),
    #research marks, the sources a step cites and whether no source stands behind it
    "sources": listOf(objectOf({"id": text(""), "kind": text("document"), "title": text(""), "url": text(""),
                                "trust": text("uncertain")}, [])),
    "uncertain": nullable({"type": "boolean"}),
    "uncertainNote": nullable(text()),
}, ["id", "level", "title", "blocks"], "Step")

sectionSchema = objectOf({
    "id": text(),
    "nav": text(),
    "kind": choice(sectionKinds),
    "heading": text(),
    "lead": text(""),
    "source": nullable(objectOf({"label": text(), "document_id": nullable(text()),
                                 "page": nullable({"type": "integer"})}, ["label"])),
    "steps": listOf(stepSchema),
    "panel": nullable(visualSchema),
    "table": nullable(objectOf({"columns": listOf(text(), False), "rows": listOf(listOf(text(), False), False)},
                               ["columns", "rows"])),
    "questions": nullable(listOf(publicQuestionSchema, False)),
    #planned, writing, ready or failed, generating is only found in pages stored before 21 Nov
    "status": nullable(choice(["planned", "writing", "ready", "failed", "generating"])),
    "planned_steps": listOf(text()),
    "summary": text(""),
    "queue_position": nullable({"type": "integer"}),
    "error": nullable(text()),
    #extra depth past the core course, written after every core section
    "supplementary": nullable({"type": "boolean"}),
}, ["id", "nav", "kind", "heading"], "Section")

unitPageSchema = objectOf({
    "title": text(),
    "lead": text(),
    "tags": listOf(objectOf({"text": text(), "kind": choice(["source", "goal", "lab", "level"], "source")}, ["text"])),
    "sections": listOf(sectionSchema, False),
}, ["title", "lead", "sections"], "UnitPage")


#a copy without the keys whose value is None, slots are data and stay as they are
def dropNones(value):
    if isinstance(value, list):
        items = []
        for item in value:
            items.append(dropNones(item))
        return items
    if not isinstance(value, dict):
        return value
    out = {}
    for key in value:
        if value[key] is None:
            continue
        if key == "slots":
            out[key] = value[key]
        else:
            out[key] = dropNones(value[key])
    return out
