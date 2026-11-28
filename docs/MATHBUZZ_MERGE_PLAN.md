# One MathBuzz: merging the fundamentals course into the module platform

## Goal
One platform. The fixed fundamentals course becomes a normal module ("Maths fundamentals") in the same dashboard,
with the same units, study mode and progress as generated modules. The AI notices missing fundamentals and offers
them at the right moment ("This builds on straight lines and simultaneous equations. Take those first?").

## Today's state (facts)
- Fundamentals: `/`, `/diagnostic`, `/path`, `/learn/<skill>` (React in `web/src/mathbuzz/`, data in
  `backend/learnanything/mathbuzz/skills.json`, progress in `data/mathbuzz.json`).
- Generated modules: Learn Anything pipeline at `/m/<id>` (spaces, units, sections in the database), maths only,
  built by subject specialists.
- Two progress models, two home pages.

## Design
1. **Fundamentals as a module.** On startup the server creates or updates one built-in module, id `fundamentals`,
   from skills.json: one unit per skill in prerequisite order, each with four sections: The idea (rich explanation),
   Try it (the interactive widget as a new `mathbuzz-widget` block), Worked example (steps), Check yourself
   (`mathbuzz-quiz` block, SymPy graded). It is read-only (never regenerated), so it opens instantly and offline.
2. **One progress model.** BKT mastery from the placement check and quizzes drives the fundamentals module's unit
   status (known units shown done). Generated modules keep Learn Anything's mastery; both show on one dashboard.
3. **AI recommendation.** `GET /api/mathbuzz/recommend?moduleId=`: maps the module's request, unit titles and concept
   names to fundamentals skills (keyword map + the subject specialist profile), then keeps skills whose mastery is
   below 0.6 or never tested, in prerequisite order. The dashboard shows a gentle popup once per module: the skills,
   why ("eigenvectors use simultaneous equations"), "Take the fundamentals" (opens the first unit) or "Not now".
   If the learner never took the placement check, the popup offers the 1–15 question check first.
4. **One home.** MathBuzz home = "What do you want to learn?" (generative) + "Not sure where to start? Take the
   placement check" + one list of modules with Maths fundamentals pinned first.
5. **Better fundamentals content.** Per skill: a real-world hook, 3 short explanation steps, the most common
   misconception and how to avoid it, a worked example, all in English and Spanish, checked with SymPy.

## Tasks
| # | Task | Owner | Status |
|---|------|-------|--------|
| 1 | Built-in fundamentals module from skills.json + `mathbuzz-widget` / `mathbuzz-quiz` unit blocks | sonnet | |
| 2 | Recommendation endpoint + dashboard popup | sonnet | |
| 3 | Unified home: generative box, placement check, one module list with fundamentals pinned | haiku | |
| 4 | Richer fundamentals content (hook, steps, misconception) EN+ES | sonnet | |
| 5 | Review each, browser check, tests, push | orchestrator | |

## Risks
- Unit block format must match the existing renderer; reuse existing block types where possible.
- Recommendation keyword map is heuristic; it is explained to the learner and can be dismissed.
