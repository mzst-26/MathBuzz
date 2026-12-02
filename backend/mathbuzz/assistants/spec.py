#the json schema every assistant profile file must fit, and the names it may use
from .checks import checkKindTable
from .checks import verifyModes
from .toolref import toolIds

#the model roles a profile feeds
roleNames = ["blueprint", "outline", "section", "tutor", "video", "improver", "creator"]
#the section kinds of a unit page, from ai/module_roles.py SectionKind
sectionKinds = ["teach", "toolkit", "code", "connections", "cheatsheet", "quiz"]
#the visual kinds of a section, score is new for music
visualKinds = ["cycle", "flow", "cards", "table", "sequence", "plot", "bars", "grid", "process", "code", "scene",
               "score"]
#the teaching move a quick action asks the tutor for
strategies = ["simpler", "example", "quiz", "visual", "step", "check", "connect", "hint", "practice", "explain",
              "play", "critique", "plan", "mark", "context"]
#how strictly the tutor holds back a final answer
answerGates = ["two-attempts", "one-attempt", "hint-only", "open"]
idPattern = "^[a-z0-9][a-z0-9.-]{0,40}$"


#the list of check kind names for the schema enum
def checkKindNames():
    names = []
    for kind in checkKindTable:
        names.append(kind)
    return names


ruleSchema = {
    "type": "object",
    "properties": {
        "id": {"type": "string", "pattern": idPattern},
        "text": {"type": "string", "minLength": 10, "maxLength": 200},
        "roles": {"type": "array", "items": {"type": "string", "enum": roleNames}, "default": ["section"]},
        "sections": {"type": "array", "items": {"type": "string", "enum": sectionKinds}, "default": []},
        "priority": {"type": "integer", "minimum": 1, "maximum": 9, "default": 5},
        "lint": {"type": "string", "default": ""},
    },
    "required": ["id", "text"],
    "additionalProperties": False,
}

checkSchema = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": checkKindNames()},
        "verify": {"type": "string", "enum": verifyModes, "default": "auto"},
    },
    "required": ["kind"],
    "additionalProperties": False,
}

toolUseSchema = {
    "type": "object",
    "properties": {
        "tool": {"type": "string", "enum": toolIds()},
        "actions": {"type": "array", "items": {"type": "string"}, "default": []},
        "templates": {"type": "array", "items": {"type": "string"}, "maxItems": 12, "default": []},
        "roles": {"type": "array", "items": {"type": "string", "enum": roleNames}, "default": []},
    },
    "required": ["tool"],
    "additionalProperties": False,
}

quickActionSchema = {
    "type": "object",
    "properties": {
        "id": {"type": "string", "pattern": idPattern},
        "label": {"type": "string", "minLength": 3, "maxLength": 48},
        "strategy": {"type": "string", "enum": strategies},
        "tool": {"type": "string", "default": ""},
        "prompt": {"type": "string", "minLength": 10, "maxLength": 420},
    },
    "required": ["id", "label", "strategy", "prompt"],
    "additionalProperties": False,
}

workflowStepSchema = {
    "type": "object",
    "properties": {
        "step": {"type": "string", "pattern": idPattern},
        "label": {"type": "string", "minLength": 3, "maxLength": 90},
        "minutes": {"type": "integer", "minimum": 0, "maximum": 120, "default": 0},
    },
    "required": ["step", "label"],
    "additionalProperties": False,
}

misconceptionSchema = {
    "type": "object",
    "properties": {
        "id": {"type": "string", "pattern": idPattern},
        "text": {"type": "string", "minLength": 5, "maxLength": 120},
        "refute": {"type": "string", "minLength": 5, "maxLength": 240},
        "concepts": {"type": "array", "items": {"type": "string"}, "default": []},
    },
    "required": ["id", "text", "refute"],
    "additionalProperties": False,
}

detectSchema = {
    "type": "object",
    "properties": {
        "keywords": {"type": "object", "additionalProperties": {"type": "integer", "minimum": 1, "maximum": 8},
                     "default": {}},
        "negative": {"type": "array", "items": {"type": "string"}, "default": []},
        "minScore": {"type": "integer", "minimum": 1, "maximum": 40, "default": 6},
    },
    "additionalProperties": False,
    "default": {},
}

tutorSchema = {
    "type": "object",
    "properties": {
        "answerGate": {"type": "string", "enum": answerGates, "default": "two-attempts"},
        "maxHintLevel": {"type": "integer", "minimum": 1, "maximum": 5, "default": 3},
    },
    "additionalProperties": False,
    "default": {},
}

#the toolkit ids this subject reaches for first, and the plain ones it gives way on
toolkitSchema = {
    "type": "object",
    "properties": {
        "first": {"type": "array", "items": {"type": "string", "maxLength": 40}, "maxItems": 12, "default": []},
        "avoid": {"type": "array", "items": {"type": "string", "maxLength": 40}, "maxItems": 8, "default": []},
    },
    "additionalProperties": False,
    "default": {},
}

#one profile file, child profiles may leave out what they inherit
profileSchema = {
    "title": "AssistantProfile",
    "type": "object",
    "properties": {
        "id": {"type": "string", "pattern": idPattern},
        "name": {"type": "string", "minLength": 2, "maxLength": 40},
        "title": {"type": "string", "minLength": 2, "maxLength": 40},
        "summary": {"type": "string", "minLength": 10, "maxLength": 240},
        "kind": {"type": "string", "enum": ["subject", "overlay", "fallback"], "default": "subject"},
        "model": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9._:/-]{0,80}$"},
        "modelRoles": {"type": "array", "items": {"type": "string", "maxLength": 30}, "maxItems": 20},
        "extends": {"anyOf": [{"type": "string", "pattern": idPattern}, {"type": "null"}], "default": None},
        "version": {"type": "integer", "minimum": 1, "default": 1},
        "detect": detectSchema,
        "teaching": {"type": "array", "items": ruleSchema, "maxItems": 14, "default": []},
        "drop": {"type": "array", "items": {"type": "string"}, "default": []},
        "checks": {"type": "array", "items": checkSchema, "default": []},
        "visuals": {
            "type": "object",
            "properties": {
                "kinds": {"type": "array", "items": {"type": "string", "enum": visualKinds}, "default": []},
                "recipes": {"type": "array", "items": {"type": "string"}, "default": []},
            },
            "additionalProperties": False,
            "default": {},
        },
        "tools": {"type": "array", "items": toolUseSchema, "maxItems": 10, "default": []},
        "tutorQuickActions": {"type": "array", "items": quickActionSchema, "maxItems": 6, "default": []},
        "creatorHints": {"type": "array", "items": {"type": "string", "maxLength": 80}, "maxItems": 8, "default": []},
        "workflow": {"type": "array", "items": workflowStepSchema, "maxItems": 8, "default": []},
        "misconceptions": {"type": "array", "items": misconceptionSchema, "maxItems": 10, "default": []},
        "avoid": {"type": "array", "items": {"type": "string", "maxLength": 140}, "maxItems": 8, "default": []},
        "differences": {"type": "array", "items": {"type": "string", "maxLength": 140}, "maxItems": 5,
                        "default": []},
        "tutor": tutorSchema,
        "toolkit": toolkitSchema,
    },
    "required": ["id", "name", "title", "summary"],
    "additionalProperties": False,
}
