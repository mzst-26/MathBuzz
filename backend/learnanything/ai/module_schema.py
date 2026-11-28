#the api views of the module system as json schema dicts, they mirror web/src/lib/module.ts
from .page_schema import blockSchema
from .page_schema import choice
from .page_schema import listOf
from .page_schema import nullable
from .page_schema import number
from .page_schema import objectOf
from .page_schema import publicExerciseSchema
from .page_schema import publicQuestionSchema
from .page_schema import sectionSchema
from .page_schema import stepSchema
from .page_schema import text
from .page_schema import unitPageSchema
from .page_schema import visualSchema

boolean = {"type": "boolean"}
integer = {"type": "integer"}
verdicts = ["correct", "partly", "not_yet"]

#a loose mirror of NextStep in api.ts, the curriculum policy adds optional keys
nextStepSchema = objectOf({
    "kind": choice(["empty", "learn", "practise", "review", "remediate", "probe", "done"]),
    "reason": text(),
    "concept": nullable({"type": "object"}),
}, ["kind", "reason"], "NextStep")
nextStepSchema["additionalProperties"] = True

sectionBriefSchema = objectOf({"id": text(), "nav": text(), "kind": text(), "status": text()},
                              ["id", "nav", "kind", "status"], "SectionBrief")

queueItemSchema = objectOf({
    "unit_id": text(), "section_id": text(), "heading": text(), "nav": text(""), "kind": text("teach"),
    "unit_position": nullable(integer), "status": choice(["planned", "writing"]), "position": integer,
}, ["unit_id", "section_id", "heading", "status", "position"], "QueueItem")

#planned, outlined, ready or failed, generating is a unit interrupted before 21 Nov
unitSummaryProperties = {
    "id": text(), "position": integer, "title": text(), "short": text(),
    "kind": choice(["lesson", "lab", "project"]), "summary": text(),
    "status": choice(["planned", "outlined", "generating", "ready", "failed"]),
    "progress": number(), "studied": boolean, "mastery": number(),
    "concept_ids": listOf(text(), False), "goal_ids": listOf(text(), False), "document_ids": listOf(text(), False),
    "error": nullable(text()),
    "sections": listOf(sectionBriefSchema),
    "sections_total": {"type": "integer", "default": 0},
    "sections_ready": {"type": "integer", "default": 0},
}
unitSummaryRequired = ["id", "position", "title", "short", "kind", "summary", "status", "progress", "studied",
                       "mastery", "concept_ids", "goal_ids", "document_ids"]
unitSummarySchema = objectOf(unitSummaryProperties, unitSummaryRequired, "UnitSummary")

goalSchema = objectOf({
    "id": text(), "title": text(), "kind": choice(["assessment", "project", "exam", "milestone"]),
    "description": text(),
    "weight": nullable(number(), False), "due_at": nullable(number(), False),
    "status": choice(["open", "done"]), "unit_ids": listOf(text(), False),
}, ["id", "title", "kind", "description", "weight", "due_at", "status", "unit_ids"], "Goal")

deadlineSchema = objectOf({"goal_id": text(), "title": text(), "due_at": number()}, ["goal_id", "title", "due_at"],
                          "Deadline")

moduleStatsSchema = objectOf({
    "units_total": integer, "units_studied": integer, "concepts_total": integer, "concepts_mastered": integer,
    "reviews_due": integer, "struggles": integer, "next_deadline": nullable(deadlineSchema, False),
}, ["units_total", "units_studied", "concepts_total", "concepts_mastered", "reviews_due", "struggles",
    "next_deadline"], "ModuleStats")

buildCurrentSchema = objectOf({
    "unit_id": text(), "section_id": text(), "heading": text(), "unit_position": nullable(integer), "status": text(),
}, ["unit_id", "section_id", "heading", "status"], "BuildCurrent")

buildStateSchema = objectOf({
    "progress": number(), "message": text(),
    "phase": nullable(choice(["reading", "blueprint", "structure", "sections", "failed"])),
    "sections_ready": nullable(integer), "sections_total": nullable(integer), "units_outlined": nullable(integer),
    "units_total": nullable(integer), "current": nullable(buildCurrentSchema),
}, ["progress", "message"], "BuildState")

moduleViewSchema = objectOf({
    "id": text(), "title": text(), "subtitle": text(), "lead": text(), "goal": text(), "level": text(),
    "prefs": {"type": "object", "additionalProperties": text()},
    "status": choice(["building", "ready", "failed", "needs_context"]), "build": nullable(buildStateSchema, False),
    "questions": listOf(text()),
    "units": listOf(unitSummarySchema, False), "goals": listOf(goalSchema, False), "stats": moduleStatsSchema,
    "how_to": listOf(text(), False), "next": nullable(nextStepSchema, False),
}, ["id", "title", "subtitle", "lead", "goal", "level", "prefs", "status", "build", "units", "goals", "stats",
    "how_to", "next"], "Module")

#a card of the module list, legacy is a space from before modules that can be converted
moduleCardSchema = objectOf({
    "id": text(), "title": text(), "subtitle": text(), "lead": text(),
    "status": choice(["building", "ready", "failed", "legacy", "needs_context"]), "units_total": integer,
    "units_studied": integer,
    "concepts_total": integer, "concepts_mastered": integer, "next_deadline": nullable(deadlineSchema, False),
    "updated_at": number(), "created_at": nullable(number()), "documents": {"type": "integer", "default": 0},
}, ["id", "title", "subtitle", "lead", "status", "units_total", "units_studied", "concepts_total", "concepts_mastered",
    "next_deadline", "updated_at"], "ModuleCard")

graphSchema = objectOf({
    "units": listOf(objectOf({
        "id": text(), "short": text(), "title": text(), "colour": integer, "status": nullable(text()),
        "sections": listOf(sectionBriefSchema), "sections_total": {"type": "integer", "default": 0},
        "sections_ready": {"type": "integer", "default": 0},
    }, ["id", "short", "title", "colour"]), False),
    "concepts": listOf(objectOf({
        "id": text(), "name": text(), "summary": text(), "unit_id": nullable(text(), False),
        "also_units": listOf(text(), False), "state": text(), "mastery": number(),
    }, ["id", "name", "summary", "unit_id", "also_units", "state", "mastery"]), False),
    "edges": listOf(objectOf({"src": text(), "dst": text(), "kind": choice(["prereq", "related"]), "label": text("")},
                             ["src", "dst", "kind"]), False),
    "goals": listOf(objectOf({"id": text(), "title": text(), "concept_ids": listOf(text(), False),
                              "unit_ids": listOf(text(), False)}, ["id", "title", "concept_ids", "unit_ids"]), False),
    "documents": listOf(objectOf({"id": text(), "title": text(), "filename": text(), "unit_ids": listOf(text(), False),
                                  "pages": integer}, ["id", "title", "filename", "unit_ids", "pages"]), False),
}, ["units", "concepts", "edges", "goals", "documents"], "Graph")

learningItemSchema = objectOf({
    "unit_id": text(), "unit": text(), "section_id": nullable(text()), "step_id": nullable(text()), "title": text(),
    "reason": text(), "kind": text(),
}, ["unit_id", "unit", "title", "reason", "kind"], "LearningItem")

explanationSchema = objectOf({
    "unit_id": text(), "step_id": text(), "step": text(), "text": text(), "verdict": text(), "at": number(),
    "unsure": {"type": "boolean", "default": False}, "tip": text(""),
}, ["unit_id", "step_id", "step", "text", "verdict", "at"], "Explanation")

learningViewSchema = objectOf({
    "next": nullable(nextStepSchema, False),
    "due": listOf(objectOf({"concept_id": text(), "name": text(), "unit_id": nullable(text(), False),
                            "due_at": nullable(number(), False)}, ["concept_id", "name", "unit_id", "due_at"]), False),
    "struggles": listOf(learningItemSchema, False),
    "explanations": listOf(explanationSchema, False),
    "mastery_by_unit": listOf(objectOf({"unit_id": text(), "title": text(), "mastery": number(), "studied": boolean,
                                        "checks": integer, "correct": integer},
                                       ["unit_id", "title", "mastery", "studied", "checks", "correct"]), False),
    "not_started": listOf(objectOf({"unit_id": text(), "title": text()}, ["unit_id", "title"]), False),
    "coach": listOf(objectOf({"title": text(), "text": text()}, ["title", "text"]), False),
    "stats": moduleStatsSchema,
}, ["next", "due", "struggles", "explanations", "mastery_by_unit", "not_started", "coach", "stats"], "LearningView")

#the result of a step event, check my explanation fills most of it (orchestrator/explain_check.py)
stepEventResultSchema = objectOf({
    "ok": boolean, "verdict": nullable(choice(verdicts)), "feedback": nullable(text()),
    "key_ideas_found": nullable(listOf(text(), False)), "key_ideas_missing": nullable(listOf(text(), False)),
    "key_ideas_missing_count": nullable(integer), "key_ideas_hidden": nullable(boolean),
    "real_attempt": nullable(boolean), "uncertain": nullable(boolean), "key_ideas_total": nullable(integer),
    "right": nullable(text()), "missing": nullable(text()), "wrong": nullable(text()), "tip": nullable(text()),
    "offtopic": nullable(boolean), "tutor_unsure": nullable(boolean), "unsure_reason": nullable(text()),
    "model_verdict": nullable(choice(verdicts)), "key_verdict": nullable(choice(verdicts)),
    "misconception_recorded": nullable(boolean), "check_id": nullable(text()),
    "feedback_value": nullable(choice(["up", "down"])), "check_pending": nullable(boolean),
}, ["ok"], "StepEventResult")

exerciseResultSchema = objectOf({
    "attempt": integer, "passed": boolean, "ran": boolean,
    "tests": listOf(objectOf({"name": text(), "ok": boolean, "output": text()}, ["name", "ok", "output"]), False),
    "level": choice(["correct", "partial", "incorrect"]), "feedback": text(), "misconception": text(),
    "solution_available": boolean, "error": nullable(text()),
    #checked by reading, not by running
    "review_only": {"type": "boolean", "default": False},
}, ["attempt", "passed", "ran", "tests", "level", "feedback", "misconception", "solution_available"],
    "ExerciseResult")

unitDetailProperties = dict(unitSummaryProperties)
unitDetailProperties["page"] = nullable(unitPageSchema, False)
unitDetailProperties["step_ratings"] = {"type": "object", "additionalProperties": choice(["got", "shaky", "lost"])}
#earlier results so a reload shows them, question id to the stored answer, exercise id to the latest result
unitDetailProperties["answers"] = {"type": "object", "additionalProperties": {"type": "object"}, "default": {}}
unitDetailProperties["exercise_attempts"] = {"type": "object", "additionalProperties": exerciseResultSchema,
                                             "default": {}}
unitDetailProperties["explain_checks"] = {"type": "object", "additionalProperties": stepEventResultSchema,
                                          "default": {}}
unitDetailRequired = list(unitSummaryRequired)
unitDetailRequired.append("page")
unitDetailRequired.append("step_ratings")
unitDetailSchema = objectOf(unitDetailProperties, unitDetailRequired, "UnitDetail")
