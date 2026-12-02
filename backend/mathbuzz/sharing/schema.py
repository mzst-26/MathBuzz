#json schemas of the manifest and of course.json, the page part is the page contract of the app
from ..ai.page_schema import choice
from ..ai.page_schema import listOf
from ..ai.page_schema import nullable
from ..ai.page_schema import number
from ..ai.page_schema import objectOf
from ..ai.page_schema import text
from ..ai.page_schema import unitPageSchema
from .common import formatName

localId = {"type": "string", "pattern": "^[A-Za-z0-9_-]{1,40}$"}
shaText = {"type": "string", "pattern": "^[0-9a-f]{64}$"}
uuidText = {"type": "string", "pattern": "^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"}
shortText = {"type": "string", "maxLength": 300}
longText = {"type": "string", "maxLength": 20000}

manifestSchema = objectOf({
    "format": {"const": formatName},
    "packageVersion": {"type": "integer", "minimum": 1},
    "schemaVersion": {"type": "integer", "minimum": 1},
    "courseId": uuidText,
    "title": {"type": "string", "maxLength": 200},
    "createdAt": number(),
    "createdWith": objectOf({"app": shortText, "version": shortText}, []),
    "counts": {"type": "object"},
    "warnings": listOf(shortText),
    "fingerprint": shaText,
    "files": {"type": "array", "maxItems": 2000, "items": objectOf({
        "path": {"type": "string", "maxLength": 120},
        "sha256": shaText,
        "size": {"type": "integer", "minimum": 0},
        "kind": {"enum": ["course", "asset"]},
    }, ["path", "sha256", "size", "kind"])},
}, ["format", "packageVersion", "schemaVersion", "courseId", "title", "files"])

artifactFile = objectOf({
    "name": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$"},
    "sha256": shaText,
    "size": {"type": "integer", "minimum": 0},
    "mime": shortText,
}, ["name", "sha256", "size"])

questionData = objectOf({
    "type": text(""), "prompt": text(""), "options": listOf({"type": "object"}), "correct_index": nullable(
        {"type": "integer"}), "answer": text(""), "tolerance": number(0), "rubric": listOf(text()),
    "hint": text(""), "explanation": text(""), "why_right": text(""), "bloom": text(""), "difficulty": text(""),
    "purpose": text(""), "unit_id": text(""), "section_id": text(""), "step_id": text(""),
}, [])

courseSchema = objectOf({
    "schemaVersion": {"type": "integer", "minimum": 1},
    "course": objectOf({
        "title": {"type": "string", "minLength": 1, "maxLength": 200},
        "description": {"type": "string", "maxLength": 2000, "default": ""},
        "subtitle": text(""), "lead": text(""), "subject": text(""),
        "level": choice(["beginner", "intermediate", "advanced", "unknown"], "unknown"),
        "codeLanguage": text(""),
    }, ["title"]),
    "units": {"type": "array", "maxItems": 500, "items": objectOf({
        "id": localId, "title": {"type": "string", "maxLength": 200}, "short": text(""), "kind": text("lesson"),
        "summary": text(""), "conceptIds": listOf(localId), "goalIds": listOf(localId),
        "page": unitPageSchema,
    }, ["id", "title", "page"])},
    "goals": listOf(objectOf({
        "id": localId, "title": {"type": "string", "maxLength": 200}, "kind": text("milestone"),
        "description": text(""), "weight": nullable(number()), "unitIds": listOf(localId),
    }, ["id", "title"])),
    "concepts": listOf(objectOf({
        "id": localId, "key": {"type": "string", "minLength": 1, "maxLength": 200}, "name": {"type": "string",
        "minLength": 1, "maxLength": 200}, "summary": text(""), "difficulty": number(0), "importance": number(0.5),
        "bloom": text("understand"), "origin": text("goal"), "position": {"type": "integer", "default": 0},
        "unitId": nullable(localId),
    }, ["id", "key", "name"])),
    "edges": listOf(objectOf({"from": localId, "to": localId, "kind": text("prereq"), "weight": number(1)},
                             ["from", "to"])),
    "questions": listOf(objectOf({
        "id": localId, "conceptId": localId, "type": {"type": "string", "maxLength": 20}, "prompt": text(""),
        "bloom": text("understand"), "difficulty": number(0), "data": questionData,
    }, ["id", "conceptId", "type"])),
    "exercises": listOf(objectOf({
        "id": localId, "unitId": nullable(localId), "conceptId": nullable(localId), "lang": {"type": "string",
        "maxLength": 30}, "title": {"type": "string", "maxLength": 300}, "prompt": longText, "starter": longText,
        "solution": longText, "tests": listOf(longText), "testNames": listOf(shortText), "rubric": listOf(shortText),
        "hint": longText, "explanation": longText,
    }, ["id", "lang", "title", "prompt"])),
    "sources": listOf(objectOf({
        "id": localId, "title": shortText, "filename": shortText, "kind": {"type": "string", "maxLength": 40},
        "pages": {"type": "integer", "minimum": 0, "default": 0},
        "refs": listOf(objectOf({"unitId": localId, "pageStart": nullable({"type": "integer"}),
                                 "pageEnd": nullable({"type": "integer"})}, ["unitId"])),
    }, ["id"])),
    "artifacts": listOf(objectOf({"id": shaText, "files": {"type": "array", "maxItems": 200, "items": artifactFile}},
                                 ["id", "files"])),
}, ["schemaVersion", "course", "units"])
