#the draft schemas the models fill when a module is written, flat and small model friendly, no unions and no recursion
import copy

from ..core.schema import cleanValue
from .page_schema import choice
from .page_schema import listOf
from .page_schema import number
from .page_schema import objectOf
from .page_schema import text
from .roles import blooms

tones = ["good", "bad", "neutral", "start", "goal", "accent", ""]
draftVisualKinds = ["none", "cycle", "flow", "cards", "table", "sequence", "plot", "bars", "grid", "process", "code",
                    "artifact"]
miniKinds = ["none", "bars", "grid", "sequence", "cards", "table"]
sectionKinds = ["teach", "toolkit", "code", "connections", "cheatsheet", "quiz"]
teachingKinds = ("teach", "toolkit", "code", "connections")
blockTypes = ["md", "equation", "worked", "check", "code", "note", "warn", "goal", "table", "visual", "exercise",
              "experience"]
goalKinds = ["assessment", "project", "exam", "milestone"]


#a text field with a description for the model
def told(description, default=None):
    part = text(default)
    part["description"] = description
    return part


cardSchema = objectOf({"title": text(), "text": text()}, ["title", "text"])
itemSchema = objectOf({"text": text(), "group": text("")}, ["text"])
barSchema = objectOf({"label": text(), "value": number()}, ["label", "value"])
cellSchema = objectOf({"text": text(""), "tone": choice(tones, "")}, [])
rowsSchema = listOf(listOf(text(), False))

#a small picture of what some code lines do, shown inside a code stage
miniVisualSchema = objectOf({
    "kind": choice(miniKinds, "none"), "title": text(""), "caption": text(""), "bars": listOf(barSchema),
    "unit": text(""), "cells": listOf(listOf(cellSchema, False)), "items": listOf(itemSchema),
    "cards": listOf(cardSchema), "columns": listOf(text()), "rows": rowsSchema,
}, [])
#an empty picture with every field filled
miniVisualSchema["default"] = cleanValue(miniVisualSchema, {})

stageSchema = objectOf({
    "lines": {"type": "array", "items": {"type": "integer"},
              "description": "1-based line numbers of the code this stage highlights"},
    "match": told("exact text of the first code line this stage refers to", ""),
    "title": text(),
    "text": told("what these lines do and why, 1-3 sentences"),
    "visual": miniVisualSchema,
}, ["lines", "title", "text"])

#one figure or live instrument, only the fields its kind uses are filled
draftVisualSchema = objectOf({
    "kind": choice(draftVisualKinds, "none"),
    "title": text(""),
    "caption": text(""),
    "nodes": listOf(objectOf({"id": text(), "label": text(),
                              "icon": choice(["agent", "world", "data", "model", "person", "doc", "gear", ""], ""),
                              "tone": choice(tones, "")}, ["id", "label"])),
    "edges": listOf(objectOf({"source": told("id of the node the arrow starts at"),
                              "target": told("id of the node the arrow points to"), "label": text("")},
                             ["source", "target"])),
    "direction": choice(["lr", "tb"], "lr"),
    "cards": listOf(cardSchema),
    "columns": listOf(text()),
    "rows": rowsSchema,
    "items": listOf(itemSchema),
    "x_label": text(""),
    "x_min": number(0),
    "x_max": number(10),
    "y_label": text(""),
    "y_min": number(0),
    "y_max": number(0),
    "series": listOf(objectOf({"label": text(),
                               "expr": told("expression in x and the param names, e.g. 'w*x + b' or 'exp(-x^2/2)'")},
                              ["label", "expr"])),
    "params": listOf(objectOf({"name": told("short identifier used in expr, e.g. 'w'"), "label": text(),
                               "min": number(), "max": number(), "step": number(), "value": number()},
                              ["name", "label", "min", "max", "step", "value"])),
    "readout": told("text with {expression} parts evaluated live, e.g. 'y(3) = {w*3+b}'", ""),
    "request": told("artifact only: one line for a local tool to draw, e.g. '3D ball and stick model of methane'", ""),
    "bars": listOf(barSchema),
    "unit": text(""),
    "cells": listOf(listOf(cellSchema, False)),
    "steps": listOf(cardSchema),
    "lang": text(""),
    "code": text(""),
    "file": text(""),
    "stages": listOf(stageSchema),
}, [])
draftVisualSchema["default"] = cleanValue(draftVisualSchema, {})

#one block of a step, only the fields its type uses are filled
draftBlockSchema = objectOf({
    "type": choice(blockTypes),
    "text": text(""),
    "title": text(""),
    "tex": text(""),
    "say": text(""),
    "terms": listOf(objectOf({"term": text(), "meaning": text()}, ["term", "meaning"])),
    "expr": told("worked, numeric check, or MCQ with number options: plain arithmetic that computes the "
                 "result/correct value (numbers and + - * / ^ ( ) only)", ""),
    "result": told("worked: the final value as a number", ""),
    "check_type": choice(["mcq", "numeric", "short"], "mcq"),
    "prompt": text(""),
    "options": listOf(text()),
    "correct": {"type": "integer", "default": 0, "description": "mcq: 0-based index of the correct option"},
    "option_feedback": listOf(text()) | {"description": "mcq: one entry per option; for a wrong option, the "
                                                        "misconception behind it and why it is wrong"},
    "why_right": text(""),
    "hint": text(""),
    "answer": text(""),
    "rubric": listOf(text()),
    "bloom": choice(blooms, "understand"),
    "difficulty": choice(["easy", "medium", "hard"], "medium"),
    "lang": text(""),
    "code": text(""),
    #experience: kind is a widget name and spec its settings, see experiences/registry.py
    "experience": {"type": "object", "default": {}},
    "highlight": listOf({"type": "integer"}),
    "notes": listOf(objectOf({"lines": listOf({"type": "integer"}, False),
                              "match": told("exact text of the first code line this note refers to", ""),
                              "text": text()}, ["lines", "text"])),
    "columns": listOf(text()),
    "rows": rowsSchema,
    "visual": draftVisualSchema,
    "starter": text(""),
    "solution": text(""),
    "tests": listOf(text()) | {"description": "exercise (python): one test per entry, each a few lines of Python "
                                              "assert statements calling the student's function"},
    "test_names": listOf(text()) | {"description": "exercise: a short visible name per test"},
}, ["type"], "DBlock")

draftStepSchema = objectOf({
    "title": told("'Step n: ...' stating what this step builds"),
    "level": choice(["simple", "building", "harder"]),
    "concept": told("key of the concept this step teaches", ""),
    "key_ideas": listOf(text()) | {"minItems": 2, "maxItems": 5,
                                   "description": "2-5 short phrases a correct explanation mentions"},
    "blocks": {"type": "array", "items": draftBlockSchema, "minItems": 1, "maxItems": 10},
    "picture": told("at most one step per section: if an animated picture would really help, one sentence saying "
                    "what it should show; else empty", ""),
}, ["title", "level", "blocks"], "DStep")

sectionDraftSchema = objectOf({
    "summary": told("one sentence: what this section taught, so later sections can refer back to it", ""),
    "steps": {"type": "array", "items": draftStepSchema, "minItems": 1, "maxItems": 5},
    "panel": draftVisualSchema | {"description": "the live figure or instrument beside the steps"},
}, ["steps"], "SectionDraft")

#the step counts checkSection enforces per section kind, kinds not listed keep the schema default of 1-5
sectionStepBounds = {"teach": (2, 4), "toolkit": (2, 4)}


#a copy of the section schema whose step count matches what the checks accept for this kind
def sectionSchemaFor(kind):
    schema = copy.deepcopy(sectionDraftSchema)
    bounds = sectionStepBounds.get(kind)
    if bounds is not None:
        schema["properties"]["steps"]["minItems"] = bounds[0]
        schema["properties"]["steps"]["maxItems"] = bounds[1]
    return schema


cheatSheetDraftSchema = objectOf({
    "columns": {"type": "array", "items": text(), "minItems": 2, "maxItems": 4,
                "description": "e.g. Idea, Formula or fact, Use it when"},
    "rows": {"type": "array", "items": listOf(text(), False), "minItems": 3, "maxItems": 12},
}, ["columns", "rows"], "CheatSheetDraft")

outlineSectionSchema = objectOf({
    "id": told("short kebab-case anchor made from this section's topic"),
    "nav": told("2-4 word table-of-contents label"),
    "kind": choice(sectionKinds),
    "heading": told("a sentence that states this section's point (a claim, not a topic)"),
    "lead": told("one sentence: what this section builds and why", ""),
    "focus": told("what exactly to teach here, 1-2 sentences", ""),
    "concepts": listOf(text()) | {"description": "keys of the concepts taught"},
    "page_start": {"type": "integer", "default": 0,
                   "description": "first source page this section draws on (0 if none)"},
    "page_end": {"type": "integer", "default": 0},
    "visual_hint": told("which visual kind suits the panel and what it shows", ""),
    "steps": listOf(text()) | {"description": "2-4 planned step titles, simple to hard, each a short claim (empty for "
                                              "cheatsheet and quiz)"},
}, ["id", "nav", "kind", "heading"], "OutlineSection")

unitOutlineSchema = objectOf({
    "title": told("h1 in plain words"),
    "lead": told("2-3 sentences: what problem this solves and what the student will be able to do"),
    "tags": {"type": "array", "items": text(), "maxItems": 4, "default": []},
    "sections": {"type": "array", "items": outlineSectionSchema, "minItems": 3, "maxItems": 10},
}, ["title", "lead", "sections"], "UnitOutline")

conceptDraftSchema = objectOf({
    "key": told("short kebab-case id, unique in the module"),
    "name": text(),
    "summary": told("one sentence: what the learner will understand"),
    "prerequisites": listOf(text()) | {"description": "keys of concepts needed first"},
    "misconceptions": listOf(text()) | {"description": "1-3 concrete wrong beliefs learners hold"},
}, ["key", "name", "summary"], "BConcept")

goalDraftSchema = objectOf({
    "title": text(),
    "kind": choice(goalKinds, "milestone"),
    "description": text(""),
    "due": told("YYYY-MM-DD if the student gave a date, else empty", ""),
    "weight": {"type": "number", "default": 0, "description": "percentage of the module mark if stated, else 0"},
}, ["title"], "BGoal")

unitDraftSchema = objectOf({
    "title": text(),
    "short": told("2-4 word sidebar label"),
    "kind": choice(["lesson", "lab"], "lesson"),
    "summary": told("one sentence: what the unit covers"),
    "concepts": {"type": "array", "items": conceptDraftSchema, "minItems": 1, "maxItems": 8,
                 "description": "2-5 distinct concepts"},
    "goals": listOf({"type": "integer"}) | {"description": "indexes (0-based) of the goals this unit feeds"},
    "document": {"type": "integer", "default": -1, "description": "index of the source document this unit follows, "
                                                                  "-1 if none"},
    "page_start": {"type": "integer", "default": 0},
    "page_end": {"type": "integer", "default": 0},
}, ["title", "short", "summary", "concepts"], "BUnit")

moduleBlueprintSchema = objectOf({
    "title": told("module title, 2-6 words"),
    "subtitle": told("one line: from where to where"),
    "lead": told("2-3 sentences: what the student will be able to do and what it is built from"),
    "level": choice(["beginner", "intermediate", "advanced"], "intermediate"),
    "code_language": told("language for code examples ('python', 'matlab'...), empty if the subject has no code", ""),
    "subject": told("the subject area in 1-3 words, for example 'maths', 'organic chemistry', 'Spanish'", ""),
    "goals": {"type": "array", "items": goalDraftSchema, "maxItems": 4, "default": []},
    "units": {"type": "array", "items": unitDraftSchema, "minItems": 3, "maxItems": 10},
}, ["title", "subtitle", "lead", "units"], "ModuleBlueprint")

editActions = ["add_unit", "remove_unit", "update_unit", "regenerate_unit", "regenerate_section", "add_goal",
               "update_goal", "remove_goal", "set_pref", "rename_module", "answer"]
editPlanSchema = objectOf({
    "action": choice(editActions),
    "unit": {"type": "integer", "default": 0,
             "description": "1-based number of the unit the action targets (0 if none)"},
    "goal": {"type": "integer", "default": 0,
             "description": "1-based number of the goal the action targets (0 if none)"},
    "section": told("id or label of the section to regenerate", ""),
    "title": told("new unit, goal or module title", ""),
    "summary": told("add_unit: one sentence; add_goal: description", ""),
    "instructions": told("what to change, in the student's words, for regeneration", ""),
    "pref_key": choice(["", "code_language", "level"], ""),
    "pref_value": text(""),
    "goal_kind": choice(goalKinds, "milestone"),
    "goal_due": told("YYYY-MM-DD or empty", ""),
    "concepts": listOf(conceptDraftSchema) | {"description": "add_unit: 1-4 concepts the unit teaches"},
    "reply": told("1-3 sentences to the student saying what you will do (UK English)"),
}, ["action", "reply"], "EditPlan")
