# MathBuzz contract (backend ⇄ frontend)

MathBuzz is a fork of Learn Anything. It adds a maths-only layer: an adaptive placement diagnostic over a
prerequisite skill graph (BKT), an ordered learning path, pre-built interactive slider lessons, SymPy-graded
tests and hints from a small local model. Desktop only, local only, English + Spanish.

## Data (backend/learnanything/mathbuzz/)

- `skills.json`: ~12 foundation-year skills. Each:
  `{id, title:{en,es}, idea:{en,es} (one sentence, <= 20 words), prereqs:[ids], widget:{kind, ...}, tasks:[...]}`
  Graph (prereq → skill): arithmetic → fractions → negatives → expressions → linear-equations →
  straight-lines → functions → quadratics → transformations; expressions → indices → exponentials;
  straight-lines → simultaneous-equations. (Adjust if needed, keep it a DAG.)
- `widget.kind` is one of:
  - `"function"`: `{expr:"m*x+c", params:[{name,min,max,value,step}], xmin, xmax, ymin, ymax, points?:["intercept","vertex","roots"]}`
  - `"fraction"`: `{num:3, den:4, maxDen:12}` (bar/area model)
  - `"numberline"`: `{min:-10, max:10, a:3, b:-5, op:"+"}` (jumps on a number line)
- `tasks`: live goals inside the widget, e.g. `{text:{en,es}, target:{param:"m", value:2}}` or
  `{text, target:{passesThrough:[2,5]}}`. The widget checks them itself.
- Questions (inside skills.json or `questions.json`): `{id, skill, difficulty 1-3, prompt:{en,es} (may contain $LaTeX$),
  answer:"sympy string", kind:"expr"|"number"|"equation", hint:{en,es} (canned fallback hint)}`. 4+ per skill.

## HTTP API (all JSON, under /api/mathbuzz, route module `learnanything.api.mathbuzz`)

- `GET  /api/mathbuzz/skills?lang=en` → `{skills:[{id,title,idea,prereqs,widget,tasks}]}` (localised strings)
- `POST /api/mathbuzz/diagnostic/start` `{goal: skillId|null, lang}` →
  `{sessionId, question:{id,skill,prompt,kind}, progress:{asked:0,max:15}}`
- `POST /api/mathbuzz/diagnostic/answer` `{sessionId, questionId, answer}` →
  `{correct, done, question?, progress, path?, mastery?}`; when `done`, `path` = ordered list
  `[{skill, title, p, status:"known"|"next"|"later"}]` (first item to learn first) and the state is saved.
- `GET  /api/mathbuzz/state?lang=en` → `{path, mastery:{skillId:p}, goal}` (empty path if no diagnostic yet)
- `GET  /api/mathbuzz/quiz/{skillId}?lang=en` → `{questions:[{id,skill,prompt,kind}]}` (3 questions, no answers)
- `POST /api/mathbuzz/check` `{questionId, answer}` → `{correct, mastery:{skillId:p}, path}` (BKT update, saved)
- `POST /api/mathbuzz/hint` `{questionId, answer, lang}` → `{hint, model, ms, source:"model"|"canned"}`
- `GET  /api/mathbuzz/answer/{questionId}` → `{answer}` (shown only after the learner gives up)

The diagnostic must work with no goal ("I don't know what I don't know"): it then places the learner over the
whole graph. With a goal it only tests the goal and its ancestors. 1 to 15 questions; it stops early when every
relevant skill is confidently known (p>=0.85) or unknown (p<=0.2). A correct answer raises belief in the skill and
its prerequisites; a wrong answer lowers belief in the skill and the skills that depend on it.

State persists in `data/mathbuzz.json` (one local learner).
