#schemas and checks for the background improver, one pass looks at one written section and makes it better
#the kinds of improvement, in the order they are tried
passKinds = ("explain", "design", "checks", "code")
passLabel = {"explain": "Clearer explanation", "design": "Richer visuals", "code": "Better code",
             "checks": "Better checks", "restore": "Earlier version restored", "original": "First version",
             "snapshot": "Earlier version", "rewrite": "Written again"}
#the one line shown to the student when the model summary cannot be used, fixed text and never model output
passSummary = {"explain": "The explanation now builds the idea up more clearly.",
               "design": "The figures now show the idea more clearly.",
               "code": "The code and its notes are clearer.",
               "checks": "The checks now test the idea more clearly."}
#a section never grows past this many steps through improvement
maxSteps = 7
#nor past this size in json, unless it was already bigger
sectionMaxBytes = 40000
#block types each pass may write, every other block of an existing step must be kept with keep and ref
writable = {
    "explain": {"md", "equation", "worked", "note", "warn", "table", "goal"},
    "design": {"visual"},
    "code": {"code", "exercise", "md", "note", "warn"},
    "checks": {"check"},
}
blockTypes = ["md", "equation", "worked", "check", "code", "note", "warn", "goal", "table", "visual", "exercise"]
tones = ["good", "bad", "neutral", "start", "goal", "accent", ""]
icons = ["agent", "world", "data", "model", "person", "doc", "gear", ""]
visualKinds = ["none", "cycle", "flow", "cards", "table", "sequence", "plot", "bars", "grid", "process", "code"]
miniKinds = ["none", "bars", "grid", "sequence", "cards", "table"]
blooms = ["remember", "understand", "apply", "analyze", "evaluate", "create"]
#small pieces the visual and block schemas share
textField = {"type": "string", "default": ""}
textList = {"type": "array", "items": {"type": "string"}, "default": []}
rowList = {"type": "array", "items": {"type": "array", "items": {"type": "string"}}, "default": []}
lineList = {"type": "array", "items": {"type": "integer"}}
toneField = {"type": "string", "enum": tones, "default": ""}

nodeSchema = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "label": {"type": "string"},
        "icon": {"type": "string", "enum": icons, "default": ""},
        "tone": toneField,
    },
    "required": ["id", "label"],
}

edgeSchema = {
    "type": "object",
    "properties": {
        "source": {"type": "string", "description": "id of the node the arrow starts at"},
        "target": {"type": "string", "description": "id of the node the arrow points to"},
        "label": textField,
    },
    "required": ["source", "target"],
}

cardSchema = {
    "type": "object",
    "properties": {"title": {"type": "string"}, "text": {"type": "string"}},
    "required": ["title", "text"],
}

itemSchema = {
    "type": "object",
    "properties": {"text": {"type": "string"}, "group": textField},
    "required": ["text"],
}

seriesSchema = {
    "type": "object",
    "properties": {
        "label": {"type": "string"},
        "expr": {"type": "string",
                 "description": "expression in x and the param names, e.g. w*x + b or exp(-x^2/2)"},
    },
    "required": ["label", "expr"],
}

paramSchema = {
    "type": "object",
    "properties": {
        "name": {"type": "string", "description": "short identifier used in expr, e.g. w"},
        "label": {"type": "string"},
        "min": {"type": "number"},
        "max": {"type": "number"},
        "step": {"type": "number"},
        "value": {"type": "number"},
    },
    "required": ["name", "label", "min", "max", "step", "value"],
}

barSchema = {
    "type": "object",
    "properties": {"label": {"type": "string"}, "value": {"type": "number"}},
    "required": ["label", "value"],
}

cellSchema = {
    "type": "object",
    "properties": {"text": textField, "tone": toneField},
}

cellRows = {"type": "array", "items": {"type": "array", "items": cellSchema}, "default": []}

#a small picture of what some code lines do, shown inside a code stage
miniVisualSchema = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": miniKinds, "default": "none"},
        "title": textField,
        "caption": textField,
        "bars": {"type": "array", "items": barSchema, "default": []},
        "unit": textField,
        "cells": cellRows,
        "items": {"type": "array", "items": itemSchema, "default": []},
        "cards": {"type": "array", "items": cardSchema, "default": []},
        "columns": textList,
        "rows": rowList,
    },
}

stageSchema = {
    "type": "object",
    "properties": {
        "lines": {"type": "array", "items": {"type": "integer"},
                  "description": "1-based line numbers of the code this stage highlights"},
        "match": {"type": "string", "default": "", "description": "exact text of the first code line"},
        "title": {"type": "string"},
        "text": {"type": "string", "description": "what these lines do and why, 1-3 sentences"},
        "visual": {"anyOf": [miniVisualSchema], "default": {"kind": "none"}},
    },
    "required": ["lines", "title", "text"],
}

#one figure or live instrument, only the fields of its kind are filled
visualSchema = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": visualKinds, "default": "none"},
        "title": textField,
        "caption": textField,
        "nodes": {"type": "array", "items": nodeSchema, "default": []},
        "edges": {"type": "array", "items": edgeSchema, "default": []},
        "direction": {"type": "string", "enum": ["lr", "tb"], "default": "lr"},
        "cards": {"type": "array", "items": cardSchema, "default": []},
        "columns": textList,
        "rows": rowList,
        "items": {"type": "array", "items": itemSchema, "default": []},
        "x_label": textField,
        "x_min": {"type": "number", "default": 0},
        "x_max": {"type": "number", "default": 10},
        "y_label": textField,
        "y_min": {"type": "number", "default": 0},
        "y_max": {"type": "number", "default": 0},
        "series": {"type": "array", "items": seriesSchema, "default": []},
        "params": {"type": "array", "items": paramSchema, "default": []},
        "readout": {"type": "string", "default": "", "description": "text with {expression} parts evaluated live"},
        "bars": {"type": "array", "items": barSchema, "default": []},
        "unit": textField,
        "cells": cellRows,
        "steps": {"type": "array", "items": cardSchema, "default": []},
        "lang": textField,
        "code": textField,
        "file": textField,
        "stages": {"type": "array", "items": stageSchema, "default": []},
    },
}

termSchema = {
    "type": "object",
    "properties": {"term": {"type": "string"}, "meaning": {"type": "string"}},
    "required": ["term", "meaning"],
}

noteSchema = {
    "type": "object",
    "properties": {
        "lines": lineList,
        "match": {"type": "string", "default": "", "description": "exact text of the first code line"},
        "text": {"type": "string"},
    },
    "required": ["lines", "text"],
}

#a block of an improved step, a new block of any type the pass may write or keep with ref
patchBlockSchema = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": blockTypes + ["keep"]},
        "ref": {"type": "integer", "default": 0,
                "description": "keep: the number of the CURRENT block in this step that stays exactly as it is"},
        "text": textField,
        "title": textField,
        "tex": textField,
        "say": textField,
        "terms": {"type": "array", "items": termSchema, "default": []},
        "expr": {"type": "string", "default": "",
                 "description": "worked, numeric check, or MCQ with number options: plain arithmetic"},
        "result": {"type": "string", "default": "", "description": "worked: the final value as a number"},
        "check_type": {"type": "string", "enum": ["mcq", "numeric", "short"], "default": "mcq"},
        "prompt": textField,
        "options": textList,
        "correct": {"type": "integer", "default": 0, "description": "mcq: 0-based index of the correct option"},
        "option_feedback": {"type": "array", "items": {"type": "string"}, "default": [],
                            "description": "mcq: one entry per option, the misconception behind a wrong one"},
        "why_right": textField,
        "hint": textField,
        "answer": textField,
        "rubric": textList,
        "bloom": {"type": "string", "enum": blooms, "default": "understand"},
        "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"], "default": "medium"},
        "lang": textField,
        "code": textField,
        "highlight": {"type": "array", "items": {"type": "integer"}, "default": []},
        "notes": {"type": "array", "items": noteSchema, "default": []},
        "columns": textList,
        "rows": rowList,
        "visual": {"anyOf": [visualSchema], "default": {"kind": "none"}},
        "starter": textField,
        "solution": textField,
        "tests": {"type": "array", "items": {"type": "string"}, "default": [],
                  "description": "exercise (python): one test per entry, a few lines of assert statements"},
        "test_names": {"type": "array", "items": {"type": "string"}, "default": [],
                       "description": "exercise: a short visible name per test"},
    },
    "required": ["type"],
}

patchStepSchema = {
    "type": "object",
    "properties": {
        "step": {"type": "integer", "description": "number of the CURRENT step this replaces (1-based), 0 adds one"},
        "after": {"type": "integer", "default": 0,
                  "description": "new steps only: insert after this current step number (0 = first)"},
        "title": {"type": "string"},
        "level": {"type": "string", "enum": ["simple", "building", "harder"]},
        "key_ideas": {"type": "array", "items": {"type": "string"}, "default": [],
                      "description": "new steps only: 2-5 short phrases"},
        "blocks": {"type": "array", "items": patchBlockSchema, "minItems": 1, "maxItems": 12},
        "picture": {"type": "string", "default": "",
                    "description": "design pass: one sentence saying what an animated picture for this step "
                                   "should show, else empty"},
    },
    "required": ["step", "title", "level", "blocks"],
}

sectionPatchSchema = {
    "title": "SectionPatch",
    "type": "object",
    "properties": {
        "steps": {"type": "array", "items": patchStepSchema, "default": [], "maxItems": 6},
        "panel": {"anyOf": [visualSchema], "default": {"kind": "none"},
                  "description": "kind none keeps the current panel"},
        "summary": {"type": "string", "description": "one plain sentence for the student: what is better now"},
    },
    "required": ["summary"],
}

critiqueProblemSchema = {
    "type": "object",
    "properties": {
        "where": {"type": "string", "description": "which step and block, e.g. step 2, block 1 or panel"},
        "problem": {"type": "string", "description": "what is wrong, concretely"},
        "fix": {"type": "string", "description": "what the better version does instead"},
    },
    "required": ["where", "problem", "fix"],
}

refineCritiqueSchema = {
    "title": "RefineCritique",
    "type": "object",
    "properties": {
        "problems": {"type": "array", "items": critiqueProblemSchema, "default": [], "maxItems": 6},
        "worth_it": {"type": "boolean",
                     "description": "true only if fixing these would make a clear difference for the student"},
        "summary": {"type": "string",
                    "description": "one plain sentence for the student: what the better version does"},
    },
    "required": ["worth_it", "summary"],
}


#one rubric score from 1 to 5
def scoreField(text=""):
    field = {"type": "integer", "minimum": 1, "maximum": 5}
    if text:
        field["description"] = text
    return field


refineJudgeSchema = {
    "title": "RefineJudge",
    "type": "object",
    "properties": {
        "accuracy_a": scoreField("agrees with the sources, correct maths and code"),
        "accuracy_b": scoreField(),
        "clarity_a": scoreField("clear, linear, simple to hard, no jumps or undefined terms"),
        "clarity_b": scoreField(),
        "visuals_a": scoreField("visual richness: figures that show the idea"),
        "visuals_b": scoreField(),
        "code_a": {"type": "integer", "minimum": 0, "maximum": 5, "default": 0,
                   "description": "code quality, 0 when there is no code"},
        "code_b": {"type": "integer", "minimum": 0, "maximum": 5, "default": 0},
        "gives_away_a": {"type": "boolean", "default": False,
                         "description": "true if A states, hints at or contradicts the answer of any check "
                                        "(the answer keys are listed)"},
        "gives_away_b": {"type": "boolean", "default": False, "description": "the same for B"},
        "winner": {"type": "string", "enum": ["A", "B", "tie"]},
        "reason": {"type": "string", "default": "", "description": "one sentence"},
    },
    "required": ["accuracy_a", "accuracy_b", "clarity_a", "clarity_b", "visuals_a", "visuals_b", "winner"],
}


#what the checker needs to know about one current step, the block types and the numbers the student answered
class StepView:

    def __init__(self, blocks, protected):
        self.types = []
        for block in blocks:
            self.types.append(block.get("type", ""))
        #1-based block numbers the student already answered or attempted
        self.protected = protected


#checks a patch against what one pass may change, check is the callable the router uses
class PatchChecker:

    #blockCheck(block, where) gives a problem text for a new block, the modules area owns the block rules
    def __init__(self, kind, current, blockCheck, panelKind=None, exerciseOk=False, shown=None, maxStepCount=maxSteps):
        self.kind = kind
        self.current = current
        self.blockCheck = blockCheck
        self.panelKind = panelKind
        self.shown = shown
        self.maxStepCount = maxStepCount
        self.writableTypes = set(writable[kind])
        if not exerciseOk:
            self.writableTypes.discard("exercise")

    #a list with the first problem, or an empty list when the patch only changes what this pass may change
    def check(self, patch):
        problem = self.patchProblem(patch)
        if problem:
            return [problem]
        return []

    #the first problem of a patch as a text, an empty text when there is none
    def patchProblem(self, patch):
        adding = 0
        for step in patch["steps"]:
            if step["step"] == 0:
                adding += 1
        total = len(self.current)
        if adding and total + adding > self.maxStepCount:
            return (f"the section already has {total} steps and may have at most {self.maxStepCount}: improve the "
                    f"existing steps instead of adding {adding}")
        if not patch["steps"] and patch["panel"].get("kind", "none") == "none":
            return "the patch changes nothing: give at least one improved step or a new panel"
        seen = set()
        pictures = 0
        for i in range(len(patch["steps"])):
            step = patch["steps"][i]
            where = f"steps[{i}]"
            problem = self.stepProblem(step, where, seen)
            if problem:
                return problem
            seen.add(step["step"])
            if step["picture"].strip():
                pictures += 1
            problem = self.blocksProblem(step, where)
            if problem:
                return problem
        if pictures > 1:
            return "at most one step gets a new picture per pass"
        return self.panelProblem(patch["panel"])

    #a problem text for the step itself, tidies the key ideas of a new step
    def stepProblem(self, step, where, seen):
        total = len(self.current)
        if not step["title"].strip():
            return f"{where}: title must not be empty"
        if step["step"] < 0 or step["step"] > total:
            return f"{where}: step must be 0 (a new step) or 1-{total}"
        if step["step"] and step["step"] in seen:
            return f"{where}: step {step['step']} appears twice"
        if step["step"] and self.shown is not None and step["step"] not in self.shown:
            names = self.shownText()
            return (f"{where}: step {step['step']} was not shown to you in full, so it can't be changed; change only "
                    f"steps {names}")
        if step["picture"].strip() and self.kind != "design":
            return f"{where}: only the design pass adds pictures; leave picture empty"
        if step["step"] != 0:
            return ""
        if self.kind != "explain":
            return f"{where}: this pass does not add steps (step must be 1-{total})"
        if not 0 <= step["after"] <= total:
            return f"{where}: after must be 0-{total}"
        ideas = []
        for idea in step["key_ideas"]:
            if idea.strip():
                ideas.append(idea.strip())
        step["key_ideas"] = ideas[:5]
        if len(step["key_ideas"]) < 2:
            return f"{where}: a new step needs 2-5 key_ideas"
        return ""

    #the step numbers the writer saw in full as a text
    def shownText(self):
        names = []
        for number in sorted(self.shown):
            names.append(str(number))
        if not names:
            return "(none)"
        return ", ".join(names)

    #a problem text for one new block or kept block, collects the kept block numbers
    def newBlockProblem(self, block, w, view, kept, stepNumber):
        if block["type"] == "keep":
            if not 1 <= block["ref"] <= len(view.types):
                if stepNumber:
                    return (f"{w}: keep.ref must be a current block number 1-{len(view.types)} of step "
                            f"{stepNumber}")
                return f"{w}: a new step has no blocks to keep"
            if block["ref"] in kept:
                return f"{w}: block {block['ref']} is kept twice"
            kept.append(block["ref"])
            return ""
        if block["type"] not in self.writableTypes:
            allowed = ", ".join(sorted(self.writableTypes))
            return f"{w}: this pass may only write {allowed} blocks; keep the others with type 'keep' and ref"
        visualKind = (block.get("visual") or {}).get("kind", "none")
        if block["type"] == "visual" and visualKind == "code" and self.kind != "code":
            return f"{w}: a code visual belongs to the code pass"
        return self.blockCheck(block, w)

    #a problem text for the blocks of one step
    def blocksProblem(self, step, where):
        view = StepView([], set())
        if step["step"]:
            view = self.current[step["step"] - 1]
        kept = []
        for j in range(len(step["blocks"])):
            problem = self.newBlockProblem(step["blocks"][j], f"{where}.blocks[{j}]", view, kept, step["step"])
            if problem:
                return problem
        for ref in range(1, len(view.types) + 1):
            blockType = view.types[ref - 1]
            must = blockType not in self.writableTypes or ref in view.protected
            if must and ref not in kept:
                if ref in view.protected:
                    why = "the student already answered it"
                else:
                    why = f"this pass does not rewrite {blockType}"
                return (f"{where}: block {ref} of step {step['step']} ({blockType}) must be kept with "
                        f"{{\"type\": \"keep\", \"ref\": {ref}}} ({why})")
        if self.kind != "checks":
            return ""
        before = view.types.count("check")
        after = 0
        for block in step["blocks"]:
            if block["type"] == "check":
                after += 1
        for ref in kept:
            if view.types[ref - 1] == "check":
                after += 1
        if after < before:
            return f"{where}: step {step['step']} had {before} checks; keep or replace every one"
        return ""

    #a problem text when the panel may not change like this
    def panelProblem(self, panel):
        if panel["kind"] == "none":
            return ""
        if self.kind not in ("design", "code"):
            return "this pass keeps the panel: set panel.kind to 'none'"
        if self.kind == "design" and panel["kind"] == "code":
            return "the design pass does not write code panels"
        if self.kind == "code" and panel["kind"] not in ("code", "process"):
            return "the code pass may only write a code or process panel"
        if self.panelKind == "code" and self.kind == "design":
            return "this section's panel is a code walkthrough: leave it to the code pass"
        return ""
